"""Streamlit entrypoint for the restaurant recommender deployment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from tempfile import gettempdir
from typing import Any

import streamlit as st
from pydantic import ValidationError
from streamlit.errors import StreamlitSecretNotFoundError

from restaurant_recommender.application.fallback import (
    FallbackOutcome,
    FallbackPolicy,
    load_fallback_policy,
    recommend_with_fallback,
)
from restaurant_recommender.application.llm import LLMAssistanceResult, assist_recommendations
from restaurant_recommender.domain.models import RecommendationRequest
from restaurant_recommender.domain.scoring import ScoringConfig, load_scoring_config
from restaurant_recommender.infrastructure.catalog import ParquetRestaurantCatalog
from restaurant_recommender.infrastructure.llm import build_llm_client
from restaurant_recommender.ingestion.artifact import load_active, validate_artifact
from restaurant_recommender.ingestion.build_artifact import build_catalog
from restaurant_recommender.ingestion.source import acquire_source, load_source
from restaurant_recommender.settings import Settings, load_settings

STREAMLIT_SECRET_KEYS = (
    "APP_ENV",
    "ACTIVE_ARTIFACT_POINTER",
    "SCORING_CONFIG_PATH",
    "VOCABULARY_ALIASES_PATH",
    "FALLBACK_POLICY_PATH",
    "LLM_MODE",
    "GROQ_MODEL",
    "GROQ_API_KEY",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_CANDIDATES",
    "MAX_FREE_TEXT_LENGTH",
    "MAX_RESULT_COUNT",
    "ALLOW_AUTOMATIC_RELAXATION",
    "LOG_LEVEL",
    "STREAMLIT_CATALOG_MODE",
    "STREAMLIT_RUNTIME_DATA_DIR",
)
DEFAULT_ACTIVE_ARTIFACT_POINTER = Path("data/processed/active.json")
DEMO_ACTIVE_ARTIFACT_POINTER = Path("data/streamlit-demo/active.json")
HUGGINGFACE_CATALOG_MODES = {"huggingface", "hf", "full"}
DEMO_CATALOG_MODES = {"demo", "sample"}


@dataclass(frozen=True)
class Runtime:
    """Cached runtime dependencies for the Streamlit app."""

    settings: Settings
    catalog: ParquetRestaurantCatalog
    scoring: ScoringConfig
    fallback_policy: FallbackPolicy
    catalog_mode: str


def _secret_value(key: str) -> str | None:
    """Read a flat or nested Streamlit secret without raising on missing keys."""
    try:
        if key in st.secrets:
            return str(st.secrets[key])
        settings_section = st.secrets.get("settings", {})
    except StreamlitSecretNotFoundError:
        return None
    if isinstance(settings_section, dict) and key in settings_section:
        return str(settings_section[key])
    return None


def apply_streamlit_secrets() -> None:
    """Expose Streamlit secrets through the existing pydantic-settings path."""
    for key in STREAMLIT_SECRET_KEYS:
        value = _secret_value(key)
        if value is not None and key not in os.environ:
            os.environ[key] = value


def artifact_pointer_is_valid(active_pointer: Path) -> bool:
    """Return whether a pointer references a readable, checksum-valid artifact."""
    try:
        active = load_active(active_pointer)
        return validate_artifact(active_pointer.parent / active.manifest_file).valid
    except (OSError, ValueError, ValidationError):
        return False


def runtime_data_dir() -> Path:
    """Return the writable runtime directory used for public Streamlit catalog builds."""
    configured = os.environ.get("STREAMLIT_RUNTIME_DATA_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path(gettempdir()) / "foodrecommendation"


def ensure_huggingface_catalog(settings: Settings) -> Path:
    """Download and build the pinned Hugging Face catalog in writable runtime storage."""
    root = runtime_data_dir()
    raw_dir = root / "raw"
    processed_dir = root / "processed"
    active_pointer = processed_dir / "active.json"
    if active_pointer.exists() and artifact_pointer_is_valid(active_pointer):
        return active_pointer

    source = load_source(settings.dataset_source_config_path)
    raw_path = raw_dir / source.filename
    acquire_source(source, raw_path)
    build_catalog(
        source_config_path=settings.dataset_source_config_path,
        source_path=raw_path,
        quality_thresholds_path=settings.quality_thresholds_path,
        artifact_schema_path=settings.artifact_schema_path,
        processed_dir=processed_dir,
        active_pointer=active_pointer,
    )
    if not artifact_pointer_is_valid(active_pointer):
        raise ValueError("runtime Hugging Face catalog build did not produce a valid artifact")
    return active_pointer


def resolve_active_artifact_pointer(settings: Settings) -> tuple[Path, str]:
    """Use a full artifact when available, otherwise build it or fall back to demo mode."""
    requested_mode = os.environ.get("STREAMLIT_CATALOG_MODE", "auto").strip().casefold()
    if requested_mode in DEMO_CATALOG_MODES:
        return DEMO_ACTIVE_ARTIFACT_POINTER, "demo"

    if requested_mode in HUGGINGFACE_CATALOG_MODES:
        return ensure_huggingface_catalog(settings), "huggingface"

    if requested_mode not in {"", "auto"}:
        raise ValueError("STREAMLIT_CATALOG_MODE must be one of: auto, demo, huggingface, hf, full")

    if settings.active_artifact_pointer.exists():
        return settings.active_artifact_pointer, "configured"

    if (
        requested_mode in {"", "auto"}
        and settings.active_artifact_pointer == DEFAULT_ACTIVE_ARTIFACT_POINTER
    ):
        return ensure_huggingface_catalog(settings), "huggingface"

    if (
        settings.active_artifact_pointer == DEFAULT_ACTIVE_ARTIFACT_POINTER
        and DEMO_ACTIVE_ARTIFACT_POINTER.exists()
    ):
        return DEMO_ACTIVE_ARTIFACT_POINTER, "demo"
    return settings.active_artifact_pointer, "configured"


@st.cache_resource(show_spinner="Loading catalog and scoring configuration...")
def load_runtime() -> Runtime:
    """Load and cache validated catalog dependencies."""
    apply_streamlit_secrets()
    settings = load_settings()
    active_artifact_pointer, catalog_mode = resolve_active_artifact_pointer(settings)
    catalog = ParquetRestaurantCatalog.from_active_pointer(
        active_artifact_pointer,
        settings.vocabulary_aliases_path,
    )
    scoring = load_scoring_config(settings.scoring_config_path)
    fallback_policy = load_fallback_policy(settings.fallback_policy_path)
    return Runtime(
        settings=settings,
        catalog=catalog,
        scoring=scoring,
        fallback_policy=fallback_policy,
        catalog_mode=catalog_mode,
    )


def normalized(value: str) -> str:
    """Return text normalized for case-insensitive select matching."""
    return value.strip().casefold()


def coerce_optional_bool(value: str) -> bool | None:
    """Convert Streamlit select labels to optional booleans."""
    if value == "Must be available":
        return True
    if value == "Must be unavailable":
        return False
    return None


def show_catalog_status(runtime: Runtime) -> None:
    """Render non-sensitive catalog and runtime metadata."""
    metadata = runtime.catalog.metadata()
    with st.sidebar:
        st.subheader("Catalog")
        st.caption(f"Artifact: `{metadata.artifact_version}`")
        st.caption(f"Schema: `{metadata.artifact_schema_version}`")
        st.caption(f"Restaurants: {metadata.served_restaurants:,}")
        st.caption(f"Catalog mode: `{runtime.catalog_mode}`")
        st.caption(f"LLM mode: `{runtime.settings.llm_mode.value}`")
        st.caption("Facts come from a static historical dataset.")


def choose_location(runtime: Runtime) -> str:
    """Render location controls."""
    locations = runtime.catalog.locations()
    default_index = locations.index("Indiranagar") if "Indiranagar" in locations else 0
    selected = st.selectbox("Location", locations, index=default_index)
    typed = st.text_input(
        "Or type a location to test unknown-value suggestions",
        value="",
        help="Typed value overrides the dropdown.",
    )
    return typed.strip() or selected


def choose_cuisines(runtime: Runtime, location: str) -> tuple[str, ...]:
    """Render cuisine controls, filtered by selected location where possible."""
    cuisines = runtime.catalog.cuisines(location)
    default = ["Italian"] if "Italian" in cuisines else cuisines[:1]
    selected = st.multiselect("Cuisines", cuisines, default=default)
    typed = st.text_input(
        "Or type comma-separated cuisines",
        value="",
        help="Typed cuisines override the dropdown.",
    )
    if typed.strip():
        return tuple(item.strip() for item in typed.split(",") if item.strip())
    return tuple(selected)


def build_request(runtime: Runtime) -> tuple[RecommendationRequest, bool]:
    """Render the request form and return a validated domain request."""
    location = choose_location(runtime)
    cuisines = choose_cuisines(runtime, location)
    restaurant_types = runtime.catalog.restaurant_types()

    col_a, col_b = st.columns(2)
    with col_a:
        max_cost = st.number_input(
            "Maximum approximate cost for two people (INR)",
            min_value=0,
            max_value=100_000,
            value=1200,
            step=50,
        )
        online_order = coerce_optional_bool(
            st.selectbox(
                "Online-order requirement",
                ("No preference", "Must be available", "Must be unavailable"),
            )
        )
    with col_b:
        min_rating_enabled = st.checkbox("Set a minimum rating")
        min_rating = (
            st.slider("Minimum rating", min_value=0.0, max_value=5.0, value=4.0, step=0.1)
            if min_rating_enabled
            else None
        )
        book_table = coerce_optional_bool(
            st.selectbox(
                "Table-booking requirement",
                ("No preference", "Must be available", "Must be unavailable"),
            )
        )

    selected_types = st.multiselect("Restaurant types (optional)", restaurant_types)
    result_count = st.slider("Requested result count", min_value=1, max_value=20, value=5)
    allow_relaxation = st.checkbox("Allow policy-approved constraint relaxation")
    free_text = st.text_area(
        "Optional soft preferences",
        max_chars=runtime.settings.max_free_text_length,
        placeholder="Example: quiet Italian place for a date",
        help="Soft preferences may affect explanation or ordering only.",
    )

    request = RecommendationRequest(
        location=location,
        cuisines=cuisines,
        max_cost_for_two_inr=int(max_cost),
        min_rating=min_rating,
        online_order=online_order,
        book_table=book_table,
        restaurant_types=tuple(selected_types),
        free_text=free_text.strip() or None,
        result_count=int(result_count),
    )
    return request, allow_relaxation


def run_recommendation(
    runtime: Runtime,
    request: RecommendationRequest,
    *,
    allow_relaxation: bool,
) -> tuple[FallbackOutcome, LLMAssistanceResult]:
    """Run deterministic fallback orchestration and optional LLM assistance."""
    outcome = recommend_with_fallback(
        request,
        allow_relaxation=allow_relaxation,
        catalog=runtime.catalog,
        scoring=runtime.scoring,
        policy=runtime.fallback_policy,
    )
    client = build_llm_client(runtime.settings)
    assistance = assist_recommendations(
        client=client,
        response=outcome.effective_response,
        request=outcome.effective_request,
        available_restaurant_types=runtime.catalog.restaurant_types(),
    )
    return outcome, assistance


def render_request_summary(outcome: FallbackOutcome) -> None:
    """Show original and effective request summaries."""
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Original request")
        st.json(outcome.original_request.model_dump(mode="json"), expanded=False)
    with col_b:
        st.subheader("Effective request")
        st.json(outcome.effective_request.model_dump(mode="json"), expanded=False)


def render_relaxations(outcome: FallbackOutcome) -> None:
    """Render applied and suggested relaxations."""
    if outcome.applied_relaxations:
        st.subheader("Applied relaxations")
        for item in outcome.applied_relaxations:
            st.success(f"{item.step}. {item.disclosure} ({item.reason_code})")
    if outcome.unapplied_suggestions:
        st.subheader("Suggested changes")
        for item in outcome.unapplied_suggestions:
            st.info(
                f"{item.step}. {item.disclosure} Proposed value: {item.proposed_value}. "
                "Enable relaxation or change the form to test this."
            )


def assisted_by_id(assistance: LLMAssistanceResult) -> dict[str, Any]:
    """Index validated assisted recommendations by restaurant ID."""
    return {item.restaurant_id: item for item in assistance.recommendations}


def render_recommendations(outcome: FallbackOutcome, assistance: LLMAssistanceResult) -> None:
    """Render recommendation cards with authoritative facts."""
    recommendations = outcome.effective_response.recommendations
    if not recommendations:
        st.warning("No restaurants were returned for this response.")
        return

    assisted = assisted_by_id(assistance) if assistance.used else {}
    for item in recommendations:
        assisted_item = assisted.get(item.restaurant_id)
        explanation = assisted_item.explanation if assisted_item is not None else item.explanation
        trade_offs = assisted_item.trade_offs if assisted_item is not None else item.trade_offs
        with st.container(border=True):
            st.subheader(f"{item.rank}. {item.name}")
            st.write(explanation)
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("Location", item.location)
            col_b.metric("Rating", "Unknown" if item.rating is None else f"{item.rating:.1f}")
            col_c.metric(
                "Cost for two",
                "Unknown" if item.cost_for_two_inr is None else f"INR {item.cost_for_two_inr}",
            )
            st.write("Cuisines: " + ", ".join(item.cuisines))
            st.caption("Reason codes: " + ", ".join(item.reason_codes))
            if trade_offs:
                st.write("Trade-offs and unknowns:")
                for trade_off in trade_offs:
                    st.write(f"- {trade_off}")


def render_metadata(outcome: FallbackOutcome, assistance: LLMAssistanceResult) -> None:
    """Render traceability metadata."""
    metadata = outcome.effective_response.metadata
    scoring = outcome.effective_response.scoring
    with st.expander("Traceability metadata", expanded=False):
        st.write(
            {
                "response_mode": outcome.mode,
                "artifact_version": metadata.artifact_version,
                "artifact_schema_version": metadata.artifact_schema_version,
                "scoring_version": scoring.scoring_version,
                "exact_candidate_count": outcome.original_response.exact_candidate_count,
                "bounded_candidate_count": outcome.effective_response.bounded_candidate_count,
                "llm_provider": assistance.provider,
                "llm_model": assistance.model,
                "prompt_version": assistance.prompt_version,
                "llm_used": assistance.used,
                "llm_validation_status": assistance.validation_status,
                "llm_fallback_reason": assistance.fallback_reason,
            }
        )


def render_response(outcome: FallbackOutcome, assistance: LLMAssistanceResult) -> None:
    """Render the complete recommendation response."""
    mode_to_status = {
        "exact": st.success,
        "relaxed": st.warning,
        "suggestions": st.info,
        "no_match": st.error,
    }
    mode_to_status.get(outcome.mode, st.info)(f"Response mode: {outcome.mode}")
    st.warning(outcome.effective_response.static_dataset_warning)
    if outcome.mode == "suggestions":
        st.info("No exact matches were found. Review the suggested changes below.")
    elif outcome.mode == "no_match":
        st.error("No policy-safe relaxation produced matching restaurants.")

    render_request_summary(outcome)
    render_relaxations(outcome)
    render_recommendations(outcome, assistance)
    render_metadata(outcome, assistance)


def main() -> None:
    """Run the Streamlit app."""
    st.set_page_config(
        page_title="Restaurant Recommender", page_icon=":fork_and_knife:", layout="wide"
    )
    st.title("Restaurant Recommender")
    st.caption("Grounded recommendations from a static historical Bangalore restaurant dataset.")

    try:
        runtime = load_runtime()
    except (OSError, ValueError, ValidationError) as error:
        st.error("The catalog could not be loaded. Check artifact files and configuration.")
        st.caption(error.__class__.__name__)
        st.stop()

    show_catalog_status(runtime)

    with st.form("recommendation-form"):
        try:
            request, allow_relaxation = build_request(runtime)
        except ValidationError as error:
            st.error("Request fields are invalid.")
            st.json(error.errors(), expanded=False)
            st.stop()
        submitted = st.form_submit_button("Find recommendations", type="primary")

    if not submitted:
        st.info("Submit a request to see recommendations.")
        st.stop()

    try:
        outcome, assistance = run_recommendation(
            runtime,
            request,
            allow_relaxation=allow_relaxation,
        )
    except (OSError, ValueError, ValidationError) as error:
        st.error("Recommendation failed. Check configuration and artifact integrity.")
        st.caption(error.__class__.__name__)
        st.stop()

    if outcome.mode == "invalid_request":
        st.error(outcome.effective_response.no_match_reason or "Invalid request")
        for resolution in outcome.effective_response.resolution_errors:
            st.write(f"Unresolved value: {resolution.input_value}")
            if resolution.suggestions:
                st.write("Suggestions: " + ", ".join(resolution.suggestions))
        st.stop()

    render_response(outcome, assistance)


if __name__ == "__main__":
    main()
