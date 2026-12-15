"""Le cœur ne dépend ni de QGIS, ni de Qt, ni de la couche d'adaptation."""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "qgis_geodashboard_builder" / "core"
FORBIDDEN_ROOTS = {"qgis", "PyQt5", "PyQt6", "sip"}


def _imports(path: Path) -> list[str]:
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names.append("." * node.level + (node.module or ""))
    return names


def test_core_modules_exist():
    assert len(list(CORE.glob("*.py"))) >= 6


def test_core_has_no_qgis_or_qt_import_and_does_not_reach_outside_core():
    offenders = []
    for path in CORE.glob("*.py"):
        for name in _imports(path):
            if name.startswith("..") or name.lstrip(".").split(".")[0] in FORBIDDEN_ROOTS:
                offenders.append(f"{path.name}: {name}")
    assert offenders == []


QGIS_IO = CORE.parent / "qgis_io"
UI_ROOTS = {"PyQt5.QtWidgets", "PyQt6.QtWidgets", "qgis.PyQt.QtWidgets", "qgis.gui"}


def test_qgis_io_has_no_widgets_and_does_not_import_the_ui():
    offenders = []
    for path in QGIS_IO.glob("*.py"):
        for name in _imports(path):
            if name in UI_ROOTS or name.lstrip(".").split(".")[0] == "ui" or name.startswith("..ui"):
                offenders.append(f"{path.name}: {name}")
    assert offenders == []


def test_exporters_do_not_import_qgis():
    offenders = []
    for path in (CORE.parent / "exporters").glob("*.py"):
        for name in _imports(path):
            if name.lstrip(".").split(".")[0] in FORBIDDEN_ROOTS:
                offenders.append(f"{path.name}: {name}")
    assert offenders == []
