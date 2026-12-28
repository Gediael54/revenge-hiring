"""Static check of the modular monolith rules (docs/architecture.md, principle 5).

1. A module imports another module only through its package (``app.modules.jobs``), never its internals.
2. ``app.shared`` never imports from ``app.modules``.
3. Only the robot imports ``app.robot``: it needs packages the deployed API does not have.
"""

import ast
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent / "app"
MODULES = "app.modules"
EXPECTED_MODULES = {"collection", "content", "enrichment", "jobs", "matching", "profiles", "resumes", "rules"}


def imported_modules(source: str) -> list[str]:
    """Module paths a file imports; ``from app.modules import jobs`` counts as ``app.modules.jobs``."""
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if node.module == MODULES:
                names.extend(f"{MODULES}.{alias.name}" for alias in node.names)
            else:
                names.append(node.module)
    return names


def violations(owner: str, source: str) -> list[str]:
    """Imports in a file of ``owner`` (a module name, or "shared") that break the rules."""
    found = []
    for name in imported_modules(source):
        parts = name.split(".")
        if parts[:2] != ["app", "modules"] or len(parts) < 3:
            continue
        if owner == "shared" or (parts[2] != owner and len(parts) > 3):
            # app.modules.<other> is the public interface; anything deeper is an internal
            found.append(name)
    return found


def owner_of(path: Path) -> str | None:
    parts = path.relative_to(APP_DIR).parts
    if parts[0] == "shared":
        return "shared"
    if parts[0] == "modules" and len(parts) > 2:
        return parts[1]
    return None


def test_every_module_of_the_architecture_exists() -> None:
    present = {path.name for path in (APP_DIR / "modules").iterdir() if (path / "__init__.py").exists()}
    assert present == EXPECTED_MODULES


def test_the_app_respects_the_boundaries() -> None:
    broken = {}
    for path in APP_DIR.rglob("*.py"):
        owner = owner_of(path)
        if owner is not None:
            found = violations(owner, path.read_text(encoding="utf-8"))
            if found:
                broken[str(path.relative_to(APP_DIR))] = found
    assert broken == {}


def test_only_the_robot_imports_the_robot() -> None:
    outside = [path for path in APP_DIR.rglob("*.py") if "robot" not in path.relative_to(APP_DIR).parts]
    assert outside
    for path in outside:
        names = imported_modules(path.read_text(encoding="utf-8"))
        assert not [name for name in names if name.startswith("app.robot")], path


@pytest.mark.parametrize(
    ("owner", "source", "expected"),
    [
        ("jobs", "from app.modules.rules import tracks", []),
        ("jobs", "import app.modules.rules", []),
        ("jobs", "from app.modules.rules.repository import load", ["app.modules.rules.repository"]),
        ("jobs", "import app.modules.rules.repository", ["app.modules.rules.repository"]),
        ("jobs", "from app.modules.jobs.repository import load", []),
        ("jobs", "from app.shared.auth import CurrentUser", []),
        ("jobs", "from .repository import load", []),
        ("jobs", "from app import modules", []),
        ("shared", "from app.modules.jobs import search", ["app.modules.jobs"]),
        ("shared", "from app.modules import jobs", ["app.modules.jobs"]),
        ("jobs", "from app.modules import rules", []),
        ("shared", "from app.shared.settings import Settings", []),
    ],
)
def test_the_checker(owner: str, source: str, expected: list[str]) -> None:
    assert violations(owner, source) == expected
