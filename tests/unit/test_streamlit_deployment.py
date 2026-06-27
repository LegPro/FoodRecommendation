"""Static checks for Streamlit deployment artifacts."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_streamlit_entrypoint_uses_application_services_directly() -> None:
    app = read("streamlit_app.py")

    assert "recommend_with_fallback" in app
    assert "ParquetRestaurantCatalog.from_active_pointer" in app
    assert "assist_recommendations" in app
    assert "StreamlitSecretNotFoundError" in app
    assert "STREAMLIT_CATALOG_MODE" in app
    assert "ensure_huggingface_catalog" in app
    assert "@st.cache_resource" in app
    assert "unsafe_allow_html=True" not in app


def test_streamlit_requirements_and_secrets_templates_exist() -> None:
    requirements = read("requirements.txt")
    secrets = read(".streamlit/secrets.example.toml")
    config = read(".streamlit/config.toml")
    runtime = read("runtime.txt")

    assert "-r requirements.lock" in requirements
    assert "-e ." in requirements
    assert "streamlit>=1.40,<2" in requirements
    assert runtime.strip() == "python-3.12"
    assert "GROQ_API_KEY" in secrets
    assert 'STREAMLIT_CATALOG_MODE = "huggingface"' in secrets
    assert 'ACTIVE_ARTIFACT_POINTER = "data/streamlit-demo/active.json"' in secrets
    assert "gatherUsageStats = false" in config


def test_streamlit_demo_artifact_is_committed() -> None:
    app = read("streamlit_app.py")

    assert 'DEMO_ACTIVE_ARTIFACT_POINTER = Path("data/streamlit-demo/active.json")' in app
    assert (ROOT / "data/streamlit-demo/active.json").exists()


def test_streamlit_real_secrets_are_ignored() -> None:
    gitignore = read(".gitignore")

    assert ".streamlit/secrets.toml" in gitignore
