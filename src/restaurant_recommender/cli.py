"""Command-line entry point for project operations."""

import json
from pathlib import Path
from typing import Annotated

import typer

from restaurant_recommender import __version__
from restaurant_recommender.application.recommendation import (
    RecommendationService,
    normalized_request_summary,
)
from restaurant_recommender.domain.models import RecommendationRequest
from restaurant_recommender.domain.scoring import ScoringConfig, load_scoring_config
from restaurant_recommender.infrastructure.catalog import ParquetRestaurantCatalog
from restaurant_recommender.ingestion.artifact import (
    inspect_restaurant,
    load_active,
    validate_artifact,
)
from restaurant_recommender.ingestion.build_artifact import build_catalog
from restaurant_recommender.ingestion.profile import profile_dataset
from restaurant_recommender.ingestion.quality import evaluate_profile, load_thresholds
from restaurant_recommender.ingestion.source import acquire_source, load_source, verify_source
from restaurant_recommender.settings import Settings, load_settings

app = typer.Typer(no_args_is_help=True, help="Restaurant recommender project commands.")
data_app = typer.Typer(no_args_is_help=True, help="Dataset discovery and ingestion commands.")
catalog_app = typer.Typer(no_args_is_help=True, help="Catalog metadata commands.")
app.add_typer(data_app, name="data")
app.add_typer(catalog_app, name="catalog")


@app.callback()
def root() -> None:
    """Run project setup and operational commands."""


@app.command()
def status(
    show_paths: Annotated[
        bool,
        typer.Option(help="Show configured local catalog paths."),
    ] = False,
) -> None:
    """Display non-sensitive application configuration."""
    settings: Settings = load_settings()
    typer.echo(f"restaurant-recommender {__version__}")
    typer.echo(f"environment: {settings.app_env}")
    typer.echo(f"llm mode: {settings.llm_mode.value}")
    typer.echo(f"automatic relaxation: {settings.allow_automatic_relaxation}")
    if show_paths:
        typer.echo(f"catalog artifact: {settings.catalog_artifact_path}")
        typer.echo(f"catalog manifest: {settings.catalog_manifest_path}")
        typer.echo(f"active artifact pointer: {settings.active_artifact_pointer}")
        typer.echo(f"scoring config: {settings.scoring_config_path}")


def _load_catalog_and_scoring() -> tuple[ParquetRestaurantCatalog, ScoringConfig]:
    settings = load_settings()
    catalog = ParquetRestaurantCatalog.from_active_pointer(
        settings.active_artifact_pointer,
        settings.vocabulary_aliases_path,
    )
    scoring = load_scoring_config(settings.scoring_config_path)
    return catalog, scoring


@catalog_app.command("metadata")
def catalog_metadata_command() -> None:
    """Print active catalog metadata."""
    try:
        catalog, _ = _load_catalog_and_scoring()
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(catalog.metadata().model_dump_json(indent=2))


@catalog_app.command("locations")
def catalog_locations_command() -> None:
    """Print all valid catalog locations."""
    try:
        catalog, _ = _load_catalog_and_scoring()
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(json.dumps(catalog.locations(), indent=2))


@catalog_app.command("cuisines")
def catalog_cuisines_command(
    location: Annotated[
        str | None,
        typer.Option("--location", help="Limit cuisines to one resolved location."),
    ] = None,
) -> None:
    """Print valid catalog cuisines."""
    try:
        catalog, _ = _load_catalog_and_scoring()
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(json.dumps(catalog.cuisines(location), indent=2))


@catalog_app.command("restaurant-types")
def catalog_types_command() -> None:
    """Print valid restaurant-type tokens."""
    try:
        catalog, _ = _load_catalog_and_scoring()
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(json.dumps(catalog.restaurant_types(), indent=2))


@app.command("recommend")
def recommend_command(
    location: Annotated[str, typer.Option("--location", "-l", help="Required location.")],
    cuisines: Annotated[
        list[str],
        typer.Option("--cuisine", "-c", help="Requested cuisine; repeat for more."),
    ],
    max_cost_for_two_inr: Annotated[
        int,
        typer.Option("--max-cost", min=0, help="Maximum cost for two in INR."),
    ],
    min_rating: Annotated[
        float | None,
        typer.Option("--min-rating", min=0, max=5, help="Optional minimum rating."),
    ] = None,
    online_order: Annotated[
        bool | None,
        typer.Option("--online-order/--no-online-order", help="Require online-order status."),
    ] = None,
    book_table: Annotated[
        bool | None,
        typer.Option("--book-table/--no-book-table", help="Require table-booking status."),
    ] = None,
    restaurant_types: Annotated[
        list[str] | None,
        typer.Option("--restaurant-type", help="Requested restaurant type; repeat for more."),
    ] = None,
    free_text: Annotated[
        str | None,
        typer.Option("--free-text", help="Soft preferences used only for scoring evidence."),
    ] = None,
    count: Annotated[int, typer.Option("--count", min=1, max=20, help="Number of results.")] = 5,
) -> None:
    """Return deterministic, constraint-compliant recommendations."""
    try:
        catalog, scoring = _load_catalog_and_scoring()
        request = RecommendationRequest(
            location=location,
            cuisines=tuple(cuisines),
            max_cost_for_two_inr=max_cost_for_two_inr,
            min_rating=min_rating,
            online_order=online_order,
            book_table=book_table,
            restaurant_types=tuple(restaurant_types or ()),
            free_text=free_text,
            result_count=count,
        )
        response = RecommendationService(catalog=catalog, scoring=scoring).recommend(request)
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    payload = response.model_dump(mode="json")
    payload["normalized_request"] = normalized_request_summary(response)
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    if response.status == "invalid_request":
        raise typer.Exit(code=2)


@data_app.command("source-info")
def source_info() -> None:
    """Display the pinned non-sensitive dataset source metadata."""
    settings = load_settings()
    source = load_source(settings.dataset_source_config_path)
    typer.echo(source.model_dump_json(indent=2))


@data_app.command("verify-source")
def verify_source_command(
    input_path: Annotated[
        Path | None,
        typer.Option("--input", help="Override the configured local CSV path."),
    ] = None,
) -> None:
    """Verify the local source file against its pinned size and SHA-256."""
    settings = load_settings()
    source = load_source(settings.dataset_source_config_path)
    result = verify_source(source, input_path or settings.raw_dataset_path)
    typer.echo(result.model_dump_json(indent=2))
    if not result.valid:
        raise typer.Exit(code=1)


@data_app.command("acquire")
def acquire_source_command(
    output_path: Annotated[
        Path | None,
        typer.Option("--output", help="Override the configured local CSV destination."),
    ] = None,
    force: Annotated[
        bool,
        typer.Option(help="Replace an existing invalid destination after verification."),
    ] = False,
) -> None:
    """Download and atomically verify the pinned source revision."""
    settings = load_settings()
    source = load_source(settings.dataset_source_config_path)
    destination = output_path or settings.raw_dataset_path
    try:
        result = acquire_source(source, destination, overwrite=force)
    except (FileExistsError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(result.model_dump_json(indent=2))


@data_app.command("profile")
def profile_command(
    input_path: Annotated[
        Path | None,
        typer.Option("--input", help="Override the configured local CSV path."),
    ] = None,
    output_path: Annotated[
        Path | None,
        typer.Option("--output", help="Write the sanitized profile to this JSON file."),
    ] = None,
) -> None:
    """Profile the complete source without printing reviews or phone numbers."""
    settings = load_settings()
    source = load_source(settings.dataset_source_config_path)
    source_path = input_path or settings.raw_dataset_path
    verification = verify_source(source, source_path)
    if not verification.valid:
        typer.echo(verification.model_dump_json(indent=2), err=True)
        raise typer.Exit(code=1)
    try:
        profile = profile_dataset(source_path, source)
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    quality = evaluate_profile(profile, load_thresholds(settings.quality_thresholds_path))
    payload = {
        "profile": profile.model_dump(mode="json"),
        "quality": quality.model_dump(mode="json"),
    }
    rendered = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote sanitized profile to {output_path}")
    else:
        typer.echo(rendered, nl=False)
    if not quality.passed:
        raise typer.Exit(code=2)


@data_app.command("build")
def build_command() -> None:
    """Build, validate, and activate the normalized Parquet catalog."""
    settings = load_settings()
    try:
        result = build_catalog(
            source_config_path=settings.dataset_source_config_path,
            source_path=settings.raw_dataset_path,
            quality_thresholds_path=settings.quality_thresholds_path,
            artifact_schema_path=settings.artifact_schema_path,
            processed_dir=settings.processed_data_dir,
            active_pointer=settings.active_artifact_pointer,
        )
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(result.model_dump_json(indent=2))


@data_app.command("validate")
def validate_command(
    manifest_path: Annotated[
        Path | None,
        typer.Option("--manifest", help="Validate a specific manifest instead of the active one."),
    ] = None,
    artifact_path: Annotated[
        Path | None,
        typer.Option("--artifact", help="Override the artifact path referenced by the manifest."),
    ] = None,
) -> None:
    """Validate artifact compatibility, checksum, schema, and value ranges."""
    settings = load_settings()
    try:
        if manifest_path is None:
            active = load_active(settings.active_artifact_pointer)
            manifest_path = settings.active_artifact_pointer.parent / active.manifest_file
        result = validate_artifact(manifest_path, artifact_path)
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(result.model_dump_json(indent=2))
    if not result.valid:
        raise typer.Exit(code=1)


@data_app.command("inspect")
def inspect_command(
    restaurant_id: Annotated[str, typer.Argument(help="Stable restaurant ID to inspect.")],
) -> None:
    """Print one active serving record without excluded source fields."""
    settings = load_settings()
    try:
        active = load_active(settings.active_artifact_pointer)
        artifact_path = settings.active_artifact_pointer.parent / active.artifact_file
        restaurant = inspect_restaurant(artifact_path, restaurant_id)
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    if restaurant is None:
        typer.echo(f"restaurant not found: {restaurant_id}", err=True)
        raise typer.Exit(code=1)
    typer.echo(restaurant.model_dump_json(indent=2))


def main() -> None:
    """Run the Typer application."""
    app()


if __name__ == "__main__":
    main()
