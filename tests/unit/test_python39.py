"""Le plugin doit rester exécutable avec Python 3.9 (QGIS de certains macOS).

Contrôle statique : il protège même quand aucun interpréteur 3.9 n'est disponible.
"""

import ast
from pathlib import Path

import pytest

from qgis_geodashboard_builder.core.seq import zip_strict

PACKAGE = Path(__file__).resolve().parents[2] / "qgis_geodashboard_builder"
SOURCES = sorted(PACKAGE.rglob("*.py"))


def _annotations(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation:
            yield node.annotation
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            yield node.returns
        elif isinstance(node, ast.AnnAssign):
            yield node.annotation


def _problems(source: str) -> list:
    tree = ast.parse(source, feature_version=(3, 9))        # refuse « match »
    found = []
    postponed = any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in tree.body)
    if not postponed:
        found += [f"ligne {a.lineno} : « X | Y » en annotation sans « from __future__ import annotations »"
                  for a in _annotations(tree)
                  if any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr) for n in ast.walk(a))]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "itertools":
            found += [f"ligne {node.lineno} : itertools.{a.name}" for a in node.names if a.name == "pairwise"]
        if isinstance(node, ast.Attribute) and node.attr in ("pairwise", "bit_count"):
            found.append(f"ligne {node.lineno} : .{node.attr}")
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
        keywords = {k.arg for k in node.keywords}
        if name == "zip" and "strict" in keywords:
            found.append(f"ligne {node.lineno} : zip(strict=), utiliser core.seq.zip_strict")
        if name == "write_text" and "newline" in keywords:
            found.append(f"ligne {node.lineno} : write_text(newline=), utiliser write_bytes")
        if name == "dataclass" and keywords & {"slots", "kw_only", "match_args"}:
            found.append(f"ligne {node.lineno} : dataclass(slots/kw_only)")
        if name in ("isinstance", "issubclass") and len(node.args) == 2 \
                and isinstance(node.args[1], ast.BinOp):
            found.append(f"ligne {node.lineno} : isinstance(x, A | B)")
    return found


def test_sources_are_compatible_with_python_39():
    assert SOURCES
    problems = [f"{path.relative_to(PACKAGE)} {problem}"
                for path in SOURCES for problem in _problems(path.read_text(encoding="utf-8"))]
    assert problems == []


@pytest.mark.parametrize("source", [
    "list(zip(a, b, strict=True))",
    "path.write_text(x, newline='\\n')",
    "def f(x: int | None): pass",
    "from itertools import pairwise",
    "isinstance(x, int | float)",
])
def test_the_check_detects_newer_constructs(source):
    assert _problems(source)


def test_zip_strict():
    assert list(zip_strict([1, 2], [3, 4])) == [(1, 3), (2, 4)]
    with pytest.raises(ValueError):
        list(zip_strict([1, 2], [3]))
