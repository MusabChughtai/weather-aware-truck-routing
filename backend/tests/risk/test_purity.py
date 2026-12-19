"""The risk engine must stay pure: no Django, no network, no file or process I/O."""

import ast
from pathlib import Path

import routing.risk

RISK_DIR = Path(routing.risk.__file__).parent
FORBIDDEN = {"django", "rest_framework", "requests", "urllib", "http", "socket", "os", "subprocess"}


def imported_roots(source: str) -> set[str]:
    roots = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_risk_package_has_no_forbidden_imports():
    for path in RISK_DIR.glob("*.py"):
        bad = imported_roots(path.read_text(encoding="utf-8")) & FORBIDDEN
        assert not bad, f"{path.name} imports {sorted(bad)}"
