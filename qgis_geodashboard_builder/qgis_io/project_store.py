"""Sauvegarde du dashboard dans le projet QGIS et recherche des couches référencées."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from qgis.core import QgsProject, QgsVectorLayer

from ..core import config
from ..core.model import Dashboard, Source

SCOPE = "geodashboard"
KEY = "dashboard"


def save_to_project(dashboard: Dashboard, project: QgsProject | None = None) -> None:
    project = project or QgsProject.instance()
    project.writeEntry(SCOPE, KEY, config.dumps(dashboard))
    project.setDirty(True)


def save_export_folder(folder: str, project: QgsProject | None = None) -> None:
    """Dernier dossier d'export, pour « Réexporter » ; hors de la configuration du dashboard."""
    project = project or QgsProject.instance()
    project.writeEntry(SCOPE, "export_folder", folder)
    project.setDirty(True)


def export_folder(project: QgsProject | None = None) -> str:
    project = project or QgsProject.instance()
    text, found = project.readEntry(SCOPE, "export_folder", "")
    return text if found else ""


def load_from_project(project: QgsProject | None = None) -> Dashboard | None:
    """Dashboard enregistré dans le projet, ou None. Lève `ConfigError` si illisible."""
    project = project or QgsProject.instance()
    text, found = project.readEntry(SCOPE, KEY, "")
    return config.loads(text) if found and text else None


def ignored_keys(project: QgsProject | None = None) -> list[str]:
    """Réglages du dashboard du projet que cette version ne connaît pas."""
    text, found = (project or QgsProject.instance()).readEntry(SCOPE, KEY, "")
    return config.ignored_keys(text) if found and text else []


FOUND, MISSING, AMBIGUOUS = "found", "missing", "ambiguous"


@dataclass(frozen=True)
class LayerMatch:
    status: str
    layer: QgsVectorLayer | None = None
    candidates: tuple[QgsVectorLayer, ...] = field(default=())


def find_layer(source: Source, project: QgsProject | None = None) -> LayerMatch:
    """Retrouve la couche d'une source par son nom, puis par son chemin si plusieurs conviennent."""
    project = project or QgsProject.instance()
    candidates = tuple(layer for layer in project.mapLayersByName(source.layer_name)
                       if isinstance(layer, QgsVectorLayer))
    if len(candidates) > 1 and source.path:
        wanted = os.path.basename(source.path.split("|")[0]).lower()
        narrowed = tuple(c for c in candidates if wanted and wanted in c.source().lower())
        candidates = narrowed or candidates
    if not candidates:
        return LayerMatch(MISSING)
    if len(candidates) == 1:
        return LayerMatch(FOUND, candidates[0], candidates)
    return LayerMatch(AMBIGUOUS, None, candidates)
