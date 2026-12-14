from pathlib import Path
import re


def test_learning_browser_assets_use_only_learning_api_routes():
    module_root = Path(__file__).resolve().parents[1]
    assets = module_root / "assets" / "ui"
    scripts = sorted(assets.glob("*.js"))
    assert scripts, "Learning must ship its own browser assets."

    route_pattern = re.compile(r"""["'`](/api/[^"'\` ]+)""")
    routes = {
        route
        for script in scripts
        for route in route_pattern.findall(script.read_text(encoding="utf-8"))
    }

    assert routes, "Learning browser assets must declare their API routes."
    assert all(route.startswith("/api/learning/") for route in routes), sorted(routes)
    assert not any(route.startswith("/api/tasks") for route in routes)


def test_learning_browser_assets_are_owned_by_the_module():
    module_root = Path(__file__).resolve().parents[1]
    assets = module_root / "assets" / "ui"
    assert (assets / "learning.js").is_file()
    assert (assets / "learning-candidates.js").is_file()


def test_learning_candidate_ui_owns_its_browser_adapters():
    module_root = Path(__file__).resolve().parents[1]
    script = (module_root / "assets" / "ui" / "learning-candidates.js").read_text(encoding="utf-8")
    assert "window.dashboardCore" not in script
    assert "const el = id => document.getElementById(id)" in script
    assert "await fetch(path" in script
    assert 'credentials: "same-origin"' in script
