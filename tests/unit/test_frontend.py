"""Static checks for the Phase 7 manual frontend."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def test_frontend_artifacts_exist() -> None:
    assert (FRONTEND / "index.html").exists()
    assert (FRONTEND / "styles.css").exists()
    assert (FRONTEND / "app.js").exists()
    assert (FRONTEND / "README.md").exists()


def test_frontend_uses_safe_text_rendering_and_no_telemetry() -> None:
    script = read("app.js")

    assert ".innerHTML" not in script
    assert "insertAdjacentHTML" not in script
    assert "textContent" in script
    assert "analytics" not in script.casefold()
    assert "gtag" not in script.casefold()
    assert "free_text" in script


def test_frontend_has_accessible_controls_and_live_regions() -> None:
    html = read("index.html")

    for control_id in [
        "apiBase",
        "locationSelect",
        "locationText",
        "cuisineSelect",
        "cuisineText",
        "budget",
        "minRating",
        "onlineOrder",
        "bookTable",
        "typeSelect",
        "resultCount",
        "allowRelaxation",
        "freeText",
    ]:
        assert f'for="{control_id}"' in html

    assert 'aria-live="polite"' in html
    assert 'role="alert"' in html
    assert "Skip to results" in html
