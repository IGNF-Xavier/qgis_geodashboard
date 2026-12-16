"""Dossier des modèles de dashboard (`.geodashboard.json`), éventuellement partagé."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsApplication, QgsSettings

SETTING = "geodashboard/library_dir"


def library_folder() -> Path:
    saved = QgsSettings().value(SETTING, "", type=str)
    return Path(saved) if saved else Path(QgsApplication.qgisSettingsDirPath()) / "geodashboard" / "modeles"
