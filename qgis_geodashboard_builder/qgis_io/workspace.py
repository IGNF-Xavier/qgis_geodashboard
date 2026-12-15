"""Dossier de travail : la configuration d'un dashboard avec ses données, pour le rouvrir et le modifier.

Contenu : `dashboard.geodashboard.json` (configuration, format 1), `donnees.gpkg` (couches complètes, tous
champs), `styles/` (style QGIS de chaque couche), `images/` et `travail.json` (quelle table pour quelle
source). Ce n'est pas un export : le dossier contient des données non diffusées et reste sur le poste.
Rien n'est supprimé : on écrit dans un dossier vide, ou dans le dossier de travail déjà ouvert."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer

from ..core import config, reuse
from ..core.model import Dashboard
from .layer_reader import FID_COLUMN

MANIFEST = "travail.json"
CONFIG = "dashboard.geodashboard.json"
DATA = "donnees.gpkg"
FORMAT = 1


class WorkspaceError(ValueError):
    pass


@dataclass
class Workspace:
    folder: Path
    dashboard: Dashboard
    layers: dict[str, QgsVectorLayer]          # identifiant de source → couche chargée du dossier
    missing: list[str]                          # couches annoncées mais illisibles


def _table_of(layer: QgsVectorLayer, gpkg: Path) -> str | None:
    """Table de `gpkg` que lit cette couche, sinon None."""
    path, _, rest = layer.source().partition("|")
    if not gpkg.is_file() or not os.path.isfile(path) or not os.path.samefile(path, gpkg):
        return None
    found = re.search(r"layername=([^|]*)", rest)
    return found.group(1) if found else None


def _table_name(name: str, used: set[str]) -> str:
    base = re.sub(r"[^\w\- ]+", "_", name).strip() or "couche"
    table, n = base, 2
    while table.lower() in used:
        table, n = f"{base}_{n}", n + 1
    used.add(table.lower())
    return table


def _write(layer: QgsVectorLayer, gpkg: Path, table: str, project: QgsProject) -> None:
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = table
    options.layerOptions = [f"FID={FID_COLUMN}"]       # un champ « fid » de la source reste intact
    if gpkg.exists():
        options.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(gpkg), project.transformContext(), options)
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        raise WorkspaceError(f"écriture de « {layer.name()} » impossible : {result[1]}")


def save(dashboard: Dashboard, layers: dict[str, QgsVectorLayer], folder: str | Path,
         project: QgsProject | None = None) -> Path:
    """Écrit le dossier de travail. `layers` : couche de chaque source du dashboard, par identifiant."""
    project = project or QgsProject.instance()
    folder = Path(folder)
    gpkg = folder / DATA
    main = layers[dashboard.sources[0].id]
    update = _table_of(main, gpkg) is not None and (folder / MANIFEST).is_file()
    if not update and folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise WorkspaceError("choisissez un dossier vide ou à créer : rien n'y est écrasé")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "styles").mkdir(exist_ok=True)

    tables: dict[str, str] = {}
    current = {s.id: _table_of(layers[s.id], gpkg) for s in dashboard.sources if s.id in layers}
    used = {t.lower() for t in current.values() if t}
    if update:                                           # ne pas réécrire une table encore lue ailleurs
        used |= {t.lower() for t in _manifest(folder)["layers"].values()}
    for source in dashboard.sources:
        layer = layers.get(source.id)
        if layer is None:
            raise WorkspaceError(f"couche de « {source.layer_name} » indisponible")
        table = current[source.id]
        if table is None:
            table = _table_name(source.layer_name, used)
            _write(layer, gpkg, table, project)
        tables[source.id] = table
        layer.saveNamedStyle(str(folder / "styles" / f"{source.id}.qml"))

    saved = copy.deepcopy(dashboard)
    _copy_images(saved, folder)
    config.save(saved, str(folder / CONFIG))
    manifest = {"format": FORMAT, "layers": tables}
    (folder / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return folder


def _copy_images(dashboard: Dashboard, folder: Path) -> None:
    for component in dashboard.components:
        file = component.options.get("file") if component.type == "image" else None
        if not file or not os.path.isfile(file):
            continue
        images = folder / "images"
        images.mkdir(exist_ok=True)
        source = Path(file)
        target, n = images / source.name, 2
        while target.exists() and target.read_bytes() != source.read_bytes():
            target, n = images / f"{source.stem}_{n}{source.suffix}", n + 1
        if not target.exists():
            shutil.copyfile(source, target)
        component.options["file"] = str(target.resolve())
    reuse.relative_images(dashboard.components, str(folder.resolve()))


def _manifest(folder: Path) -> dict:
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise WorkspaceError(f"dossier de travail illisible : {error}") from error
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT \
            or not isinstance(manifest.get("layers"), dict):
        raise WorkspaceError("dossier de travail d'un format inconnu")
    return manifest


def load(path: str | Path, project: QgsProject | None = None) -> Workspace:
    """Ouvre un dossier de travail (ou un fichier qu'il contient) et ajoute ses couches au projet."""
    project = project or QgsProject.instance()
    folder = Path(path)
    if folder.is_file():
        folder = folder.parent
    if not (folder / MANIFEST).is_file():
        raise WorkspaceError("ce dossier n'est pas un dossier de travail (travail.json absent)")
    manifest = _manifest(folder)
    dashboard = config.load(str(folder / CONFIG))
    gpkg = folder / DATA
    loaded: dict[str, QgsVectorLayer] = {}
    missing: list[str] = []
    for source in dashboard.sources:
        table = manifest["layers"].get(source.id)
        layer = next((x for x in project.mapLayers().values()          # déjà ouvert : ne pas doubler
                      if isinstance(x, QgsVectorLayer) and table and _table_of(x, gpkg) == table), None)
        if layer is None:
            layer = QgsVectorLayer(f"{gpkg}|layername={table}", source.layer_name, "ogr")
            if not table or not layer.isValid():
                missing.append(source.layer_name)
                continue
            style = folder / "styles" / f"{source.id}.qml"
            if style.is_file():
                layer.loadNamedStyle(str(style))
            project.addMapLayer(layer)
        loaded[source.id] = layer
    if not dashboard.sources or dashboard.sources[0].id not in loaded:
        raise WorkspaceError("la couche principale du dossier de travail est illisible")
    return Workspace(folder, dashboard, loaded, missing)
