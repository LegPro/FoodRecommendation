"""FastAPI application factory for the versioned recommendation API."""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from restaurant_recommender import __version__
from restaurant_recommender.api.schemas import (
    ApiError,
    CatalogMetadataResponse,
    CatalogValuesResponse,
    ErrorResponse,
    FilterStepResponse,
    HealthResponse,
    MetricsResponse,
    NormalizedRequestResponse,
    RecommendationItemResponse,
    RecommendationMetadataResponse,
    RecommendationRequestBody,
    RecommendationResponseBody,
    RelaxationRecordResponse,
    ResponseMode,
)
from restaurant_recommender.application.fallback import (
    FallbackOutcome,
    FallbackPolicy,
    load_fallback_policy,
    recommend_with_fallback,
)
from restaurant_recommender.application.llm import (
    DisabledLLMClient,
    LLMAssistanceResult,
    LLMClient,
    assist_recommendations,
)
from restaurant_recommender.domain.models import RecommendationRequest
from restaurant_recommender.domain.repository import RestaurantCatalog
from restaurant_recommender.domain.scoring import ScoringConfig, load_scoring_config
from restaurant_recommender.infrastructure.catalog import ParquetRestaurantCatalog
from restaurant_recommender.infrastructure.llm import build_llm_client
from restaurant_recommender.settings import Settings, load_settings

logger = logging.getLogger("restaurant_recommender.api")


class ApiMetrics:
    """Thread-safe coarse counters for release smoke tests and local observability."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.request_count = 0
        self.error_count = 0
        self.recommendation_count = 0
        self.response_modes: dict[str, int] = {}
        self.llm_validation_statuses: dict[str, int] = {}
        self.last_artifact_version: str | None = None
        self.last_scoring_version: str | None = None

    def record_request(self, status_code: int) -> None:
        with self._lock:
            self.request_count += 1
            if status_code >= 400:
                self.error_count += 1

    def record_recommendation(
        self,
        *,
        mode: str,
        llm_validation_status: str,
        artifact_version: str,
        scoring_version: str,
    ) -> None:
        with self._lock:
            self.recommendation_count += 1
            self.response_modes[mode] = self.response_modes.get(mode, 0) + 1
            self.llm_validation_statuses[llm_validation_status] = (
                self.llm_validation_statuses.get(llm_validation_status, 0) + 1
            )
            self.last_artifact_version = artifact_version
            self.last_scoring_version = scoring_version

    def snapshot(self) -> MetricsResponse:
        with self._lock:
            return MetricsResponse(
                request_count=self.request_count,
                error_count=self.error_count,
                recommendation_count=self.recommendation_count,
                response_modes=dict(sorted(self.response_modes.items())),
                llm_validation_statuses=dict(sorted(self.llm_validation_statuses.items())),
                last_artifact_version=self.last_artifact_version,
                last_scoring_version=self.last_scoring_version,
            )


class ApiState:
    """Loaded dependencies and startup status."""

    def __init__(self) -> None:
        self.catalog: RestaurantCatalog | None = None
        self.scoring: ScoringConfig | None = None
        self.fallback_policy: FallbackPolicy | None = None
        self.llm_client: LLMClient = DisabledLLMClient()
        self.metrics = ApiMetrics()
        self.startup_error: str | None = None

    @property
    def ready(self) -> bool:
        return (
            self.catalog is not None
            and self.scoring is not None
            and self.fallback_policy is not None
            and self.startup_error is None
        )


def request_id(request: Request) -> str:
    """Return the request ID attached by middleware."""
    value = getattr(request.state, "request_id", None)
    return str(value) if value else str(uuid.uuid4())


def error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: dict[str, object] | None = None,
) -> JSONResponse:
    """Build a stable public error response."""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            error=ApiError(
                code=code,
                message=message,
                request_id=request_id,
                details=details or {},
            )
        ).model_dump(mode="json"),
    )


def get_state(request: Request) -> ApiState:
    return request.app.state.api_state  # type: ignore[no-any-return]


def require_ready(request: Request) -> tuple[RestaurantCatalog, ScoringConfig, FallbackPolicy]:
    """Return dependencies or raise a stable unavailable error."""
    state = get_state(request)
    if (
        not state.ready
        or state.catalog is None
        or state.scoring is None
        or state.fallback_policy is None
    ):
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CATALOG_UNAVAILABLE",
                "message": "Catalog is not ready.",
            },
        )
    return state.catalog, state.scoring, state.fallback_policy


def health_payload(request: Request, *, readiness: bool) -> HealthResponse:
    """Build liveness/readiness payload."""
    state = get_state(request)
    if state.ready and state.catalog is not None and state.scoring is not None:
        metadata = state.catalog.metadata()
        return HealthResponse(
            status="ok",
            ready=True,
            request_id=request_id(request),
            artifact_version=metadata.artifact_version,
            artifact_schema_version=metadata.artifact_schema_version,
            scoring_version=state.scoring.version,
            served_restaurants=metadata.served_restaurants,
            llm_available=state.llm_client.available,
        )
    return HealthResponse(
        status="ok" if not readiness else "unready",
        ready=False,
        request_id=request_id(request),
        llm_available=state.llm_client.available,
    )


def _request_summary(request: RecommendationRequest) -> NormalizedRequestResponse:
    return NormalizedRequestResponse(
        location=normalize_or_empty(request.location),
        cuisines=[normalize_or_empty(value) for value in request.cuisines],
        max_cost_for_two_inr=request.max_cost_for_two_inr,
        min_rating=request.min_rating,
        online_order=request.online_order,
        book_table=request.book_table,
        restaurant_types=[normalize_or_empty(value) for value in request.restaurant_types],
    )


def normalize_or_empty(value: str) -> str:
    from restaurant_recommender.ingestion.parsing import normalize_key

    return normalize_key(value) or ""


def _relaxation_record(proposal: Any) -> RelaxationRecordResponse:
    return RelaxationRecordResponse(
        step=proposal.step,
        constraint=proposal.constraint,
        original_value=proposal.original_value,
        proposed_value=proposal.proposed_value,
        reason_code=proposal.reason_code,
        materiality=proposal.materiality,
        disclosure=proposal.disclosure,
        auto_apply=proposal.auto_apply,
    )


def _base_recommendation_item(item: Any) -> RecommendationItemResponse:
    return RecommendationItemResponse(
        restaurant_id=item.restaurant_id,
        rank=item.rank,
        name=item.name,
        location=item.location,
        cuisines=list(item.cuisines),
        rating=item.rating,
        votes=item.votes,
        cost_for_two_inr=item.cost_for_two_inr,
        reason_codes=list(item.reason_codes),
        explanation=item.explanation,
        trade_offs=list(item.trade_offs),
    )


def _recommendation_items(
    outcome: FallbackOutcome,
    assistance: LLMAssistanceResult | None,
) -> list[RecommendationItemResponse]:
    base_by_id = {item.restaurant_id: item for item in outcome.effective_response.recommendations}
    if assistance is None or not assistance.used:
        return [
            _base_recommendation_item(item) for item in outcome.effective_response.recommendations
        ]
    rendered: list[RecommendationItemResponse] = []
    for assisted in assistance.recommendations:
        original = base_by_id[assisted.restaurant_id]
        rendered.append(
            RecommendationItemResponse(
                restaurant_id=original.restaurant_id,
                rank=assisted.rank,
                name=original.name,
                location=original.location,
                cuisines=list(original.cuisines),
                rating=original.rating,
                votes=original.votes,
                cost_for_two_inr=original.cost_for_two_inr,
                reason_codes=list(assisted.reason_codes),
                explanation=assisted.explanation,
                trade_offs=list(assisted.trade_offs),
            )
        )
    return rendered


def to_fallback_api_response(
    outcome: FallbackOutcome,
    *,
    request_id_value: str,
    assistance: LLMAssistanceResult | None = None,
) -> RecommendationResponseBody:
    response = outcome.effective_response
    metadata = response.metadata
    scoring = response.scoring
    resolved = response.resolved_constraints
    effective_summary = (
        NormalizedRequestResponse(
            location=resolved.normalized_location,
            cuisines=list(resolved.normalized_cuisines),
            max_cost_for_two_inr=resolved.max_cost_for_two_inr,
            min_rating=resolved.min_rating,
            online_order=resolved.online_order,
            book_table=resolved.book_table,
            restaurant_types=list(resolved.normalized_restaurant_types),
        )
        if resolved is not None
        else _request_summary(outcome.effective_request)
    )
    guidance = None
    if outcome.mode == "suggestions":
        guidance = "No exact matches were found. Review the suggested changes and resubmit."
    elif outcome.mode == "no_match":
        guidance = "No policy-safe relaxation produced matching restaurants."
    elif outcome.mode == "relaxed":
        guidance = "Results use the effective request after disclosed relaxations."
    status: ResponseMode = outcome.mode if outcome.mode != "invalid_request" else "no_match"
    return RecommendationResponseBody(
        status=status,
        original_request=_request_summary(outcome.original_request),
        effective_request=effective_summary,
        normalized_request=effective_summary,
        recommendations=_recommendation_items(outcome, assistance),
        filter_trace=[
            FilterStepResponse(stage=step.stage, count=step.count) for step in response.filter_trace
        ],
        warnings=[response.static_dataset_warning],
        guidance=guidance,
        applied_relaxations=[_relaxation_record(item) for item in outcome.applied_relaxations],
        unapplied_suggestions=[_relaxation_record(item) for item in outcome.unapplied_suggestions],
        relaxation_disclosures=[item.disclosure for item in outcome.applied_relaxations],
        metadata=RecommendationMetadataResponse(
            request_id=request_id_value,
            artifact_version=metadata.artifact_version,
            artifact_schema_version=metadata.artifact_schema_version,
            scoring_version=scoring.scoring_version,
            exact_candidate_count=outcome.original_response.exact_candidate_count,
            relaxed_candidate_count=(
                response.exact_candidate_count if outcome.mode == "relaxed" else 0
            ),
            bounded_candidate_count=response.bounded_candidate_count,
            llm_available=assistance.enabled if assistance is not None else False,
            llm_used=assistance.used if assistance is not None else False,
            llm_provider=assistance.provider if assistance is not None else None,
            llm_model=assistance.model if assistance is not None else None,
            prompt_version=assistance.prompt_version if assistance is not None else None,
            llm_latency_ms=assistance.latency_ms if assistance is not None else None,
            llm_validation_status=(
                assistance.validation_status if assistance is not None else "disabled"
            ),
            llm_fallback_reason=assistance.fallback_reason if assistance is not None else None,
            llm_token_usage=assistance.token_usage if assistance is not None else {},
        ),
    )


def create_app(
    *,
    settings: Settings | None = None,
    catalog: RestaurantCatalog | None = None,
    scoring: ScoringConfig | None = None,
    llm_client: LLMClient | None = None,
) -> FastAPI:
    """Create the versioned FastAPI app with injectable dependencies."""
    resolved_settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        state = fastapi_app.state.api_state
        try:
            state.catalog = catalog or ParquetRestaurantCatalog.from_active_pointer(
                resolved_settings.active_artifact_pointer,
                resolved_settings.vocabulary_aliases_path,
            )
            state.scoring = scoring or load_scoring_config(resolved_settings.scoring_config_path)
            state.fallback_policy = load_fallback_policy(resolved_settings.fallback_policy_path)
            state.llm_client = llm_client or build_llm_client(resolved_settings)
            state.startup_error = None
        except (OSError, ValueError, ValidationError) as error:
            state.catalog = None
            state.scoring = None
            state.fallback_policy = None
            state.llm_client = DisabledLLMClient()
            state.startup_error = error.__class__.__name__
            logger.error("catalog_startup_failed", extra={"error_type": state.startup_error})
        yield

    app = FastAPI(
        title="Restaurant Recommender API",
        version=__version__,
        debug=False,
        lifespan=lifespan,
    )
    app.state.api_state = ApiState()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["content-type", "x-request-id"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next: Any) -> Response:
        request_id_value = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id_value
        content_length = request.headers.get("content-length")
        if (
            content_length is not None
            and int(content_length) > resolved_settings.api_body_limit_bytes
        ):
            too_large_response = error_response(
                status_code=413,
                code="INVALID_REQUEST",
                message="Request body is too large.",
                request_id=request_id_value,
            )
            too_large_response.headers["x-request-id"] = request_id_value
            return too_large_response
        started = time.perf_counter()
        response: Response = await call_next(request)
        response.headers["x-request-id"] = request_id_value
        logger.info(
            "api_request",
            extra={
                "request_id": request_id_value,
                "path": request.url.path,
                "method": request.method,
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            },
        )
        get_state(request).metrics.record_request(response.status_code)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return error_response(
            status_code=422,
            code="INVALID_REQUEST",
            message="Request validation failed.",
            request_id=request_id(request),
            details={"errors": exc.errors()},
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
        code = "INTERNAL_ERROR"
        message = "Request failed."
        details: dict[str, object] = {}
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", code))
            message = str(exc.detail.get("message", message))
            raw_details = exc.detail.get("details")
            if isinstance(raw_details, dict):
                details = raw_details
        elif isinstance(exc.detail, str):
            message = exc.detail
        return error_response(
            status_code=exc.status_code,
            code=code,
            message=message,
            request_id=request_id(request),
            details=details,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("api_unexpected_error", extra={"request_id": request_id(request)})
        return error_response(
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
            request_id=request_id(request),
        )

    @app.get("/api/v1/health", response_model=HealthResponse, summary="Liveness check")
    async def health(request: Request) -> HealthResponse:
        return health_payload(request, readiness=False)

    @app.get("/api/v1/ready", response_model=HealthResponse, summary="Readiness check")
    async def ready(request: Request) -> HealthResponse:
        payload = health_payload(request, readiness=True)
        if not payload.ready:
            raise HTTPException(
                status_code=503,
                detail={"code": "CATALOG_UNAVAILABLE", "message": "Catalog is not ready."},
            )
        return payload

    @app.get("/api/v1/metrics", response_model=MetricsResponse, summary="Release smoke metrics")
    async def metrics(request: Request) -> MetricsResponse:
        return get_state(request).metrics.snapshot()

    @app.get(
        "/api/v1/catalog/metadata",
        response_model=CatalogMetadataResponse,
        summary="Active catalog metadata",
    )
    async def catalog_metadata(request: Request) -> CatalogMetadataResponse:
        catalog_dependency, scoring_dependency, _ = require_ready(request)
        metadata = catalog_dependency.metadata()
        return CatalogMetadataResponse(
            request_id=request_id(request),
            artifact_version=metadata.artifact_version,
            artifact_schema_version=metadata.artifact_schema_version,
            scoring_version=scoring_dependency.version,
            alias_version=metadata.alias_version,
            served_restaurants=metadata.served_restaurants,
            mean_rating=metadata.mean_rating,
            p95_votes=metadata.p95_votes,
            llm_available=get_state(request).llm_client.available,
        )

    @app.get(
        "/api/v1/catalog/locations",
        response_model=CatalogValuesResponse,
        summary="Valid catalog locations",
    )
    async def catalog_locations(request: Request) -> CatalogValuesResponse:
        catalog_dependency, _, _ = require_ready(request)
        return CatalogValuesResponse(
            request_id=request_id(request),
            artifact_version=catalog_dependency.metadata().artifact_version,
            values=catalog_dependency.locations(),
        )

    @app.get(
        "/api/v1/catalog/cuisines",
        response_model=CatalogValuesResponse,
        summary="Valid catalog cuisines",
    )
    async def catalog_cuisines(
        request: Request,
        location: str | None = None,
    ) -> CatalogValuesResponse:
        catalog_dependency, _, _ = require_ready(request)
        return CatalogValuesResponse(
            request_id=request_id(request),
            artifact_version=catalog_dependency.metadata().artifact_version,
            values=catalog_dependency.cuisines(location),
        )

    @app.get(
        "/api/v1/catalog/restaurant-types",
        response_model=CatalogValuesResponse,
        summary="Valid restaurant types",
    )
    async def catalog_restaurant_types(request: Request) -> CatalogValuesResponse:
        catalog_dependency, _, _ = require_ready(request)
        return CatalogValuesResponse(
            request_id=request_id(request),
            artifact_version=catalog_dependency.metadata().artifact_version,
            values=catalog_dependency.restaurant_types(),
        )

    @app.post(
        "/api/v1/recommendations",
        response_model=RecommendationResponseBody,
        responses={
            400: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
        summary="Create deterministic recommendations",
    )
    async def recommend(
        request: Request,
        body: RecommendationRequestBody,
    ) -> RecommendationResponseBody:
        catalog_dependency, scoring_dependency, fallback_policy = require_ready(request)
        request_id_value = request_id(request)
        domain_request = RecommendationRequest(
            location=body.location,
            cuisines=tuple(body.cuisines),
            max_cost_for_two_inr=body.max_cost_for_two_inr,
            min_rating=body.min_rating,
            online_order=body.online_order,
            book_table=body.book_table,
            restaurant_types=tuple(body.restaurant_types),
            free_text=body.free_text,
            result_count=body.result_count,
        )
        outcome = recommend_with_fallback(
            domain_request,
            allow_relaxation=body.allow_relaxation,
            catalog=catalog_dependency,
            scoring=scoring_dependency,
            policy=fallback_policy,
        )
        if outcome.mode == "invalid_request":
            first = (
                outcome.effective_response.resolution_errors[0]
                if outcome.effective_response.resolution_errors
                else None
            )
            raise HTTPException(
                status_code=400,
                detail={
                    "code": outcome.effective_response.no_match_reason or "INVALID_REQUEST",
                    "message": "Request vocabulary could not be resolved.",
                    "details": {
                        "unresolved": [
                            resolution.model_dump(mode="json")
                            for resolution in outcome.effective_response.resolution_errors
                        ],
                        "suggestions": list(first.suggestions) if first is not None else [],
                    },
                },
            )
        logger.info(
            "recommendation_served",
            extra={
                "request_id": request_id_value,
                "artifact_version": outcome.effective_response.metadata.artifact_version,
                "scoring_version": outcome.effective_response.scoring.scoring_version,
                "response_mode": outcome.mode,
                "exact_candidate_count": outcome.original_response.exact_candidate_count,
                "relaxed_candidate_count": outcome.effective_response.exact_candidate_count
                if outcome.mode == "relaxed"
                else 0,
                "bounded_candidate_count": outcome.effective_response.bounded_candidate_count,
                "result_count": len(outcome.effective_response.recommendations),
                "free_text_length": len(body.free_text or ""),
            },
        )
        assistance = assist_recommendations(
            client=get_state(request).llm_client,
            response=outcome.effective_response,
            request=outcome.effective_request,
            available_restaurant_types=catalog_dependency.restaurant_types(),
        )
        logger.info(
            "llm_assistance",
            extra={
                "request_id": request_id_value,
                "provider": assistance.provider,
                "model": assistance.model,
                "prompt_version": assistance.prompt_version,
                "validation_status": assistance.validation_status,
                "fallback_reason": assistance.fallback_reason,
                "latency_ms": assistance.latency_ms,
                "used": assistance.used,
            },
        )
        get_state(request).metrics.record_recommendation(
            mode=outcome.mode,
            llm_validation_status=assistance.validation_status,
            artifact_version=outcome.effective_response.metadata.artifact_version,
            scoring_version=outcome.effective_response.scoring.scoring_version,
        )
        return to_fallback_api_response(
            outcome,
            request_id_value=request_id_value,
            assistance=assistance,
        )

    return app
