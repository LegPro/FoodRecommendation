"""Typed application configuration with secure defaults."""

from enum import StrEnum
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMMode(StrEnum):
    """Supported LLM operating modes."""

    DISABLED = "disabled"
    GROQ = "groq"
    PROVIDER = "provider"


class LogLevel(StrEnum):
    """Supported application log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Settings(BaseSettings):
    """Environment-backed settings shared by CLI and future API processes."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_env: str = "development"
    catalog_artifact_path: Path = Path("data/processed/catalog.parquet")
    catalog_manifest_path: Path = Path("data/processed/catalog.manifest.json")
    scoring_config_path: Path = Path("config/scoring.v1.json")
    vocabulary_aliases_path: Path = Path("config/vocabulary-aliases.v1.json")
    fallback_policy_path: Path = Path("config/fallback-policy.v1.json")
    dataset_source_config_path: Path = Path("config/dataset-source.json")
    raw_dataset_path: Path = Path("data/raw/zomato-5738e9e.csv")
    quality_thresholds_path: Path = Path("config/quality-thresholds.v1.json")
    artifact_schema_path: Path = Path("config/artifact-schema.v1.json")
    processed_data_dir: Path = Path("data/processed")
    active_artifact_pointer: Path = Path("data/processed/active.json")

    llm_mode: LLMMode = LLMMode.DISABLED
    llm_model: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GROQ_MODEL", "LLM_MODEL", "llm_model"),
    )
    llm_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("GROQ_API_KEY", "LLM_API_KEY", "llm_api_key"),
    )
    llm_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    llm_max_candidates: int = Field(default=20, ge=1, le=50)

    max_free_text_length: int = Field(default=1000, ge=1, le=10_000)
    max_result_count: int = Field(default=10, ge=1, le=50)
    api_body_limit_bytes: int = Field(default=32_768, ge=1_024, le=1_048_576)
    cors_allowed_origins: tuple[str, ...] = ("http://localhost:3000", "http://127.0.0.1:3000")
    allow_automatic_relaxation: bool = False
    log_level: LogLevel = LogLevel.INFO

    @field_validator("llm_mode", mode="before")
    @classmethod
    def normalize_llm_mode(cls, value: object) -> object:
        """Accept legacy provider/enabled values while preferring explicit Groq mode."""
        if isinstance(value, str) and value.casefold() == "enabled":
            return LLMMode.GROQ
        return value

    @model_validator(mode="after")
    def validate_llm_configuration(self) -> "Settings":
        """Require provider details only when external LLM mode is enabled."""
        if self.llm_mode in {LLMMode.GROQ, LLMMode.PROVIDER}:
            missing: list[str] = []
            if not self.llm_model:
                missing.append("GROQ_MODEL")
            if self.llm_api_key is None or not self.llm_api_key.get_secret_value():
                missing.append("GROQ_API_KEY")
            if missing:
                names = ", ".join(missing)
                raise ValueError(f"Groq LLM mode requires: {names}")
        return self


def load_settings() -> Settings:
    """Load settings from environment variables and an optional local `.env`."""
    return Settings()
