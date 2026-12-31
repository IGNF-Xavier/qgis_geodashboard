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
from dataclasses import dataclass
from pathlib import Path

from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer

from ..core import config, files, reuse
from ..core.i18n import tr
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
    base = re.sub(r"[^\w\- ]+", "_", name).strip() or tr("couche")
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
        raise WorkspaceError(tr("écriture de « {0} » impossible : {1}").format(
                                 layer.name(),
                                 result[1]))


def save(dashboard: Dashboard, layers: dict[str, QgsVectorLayer], folder: str | Path,
         project: QgsProject | None = None, *, partial: bool = False) -> Path:
    """Écrit le dossier de travail. `layers` : couche de chaque source du dashboard, par identifiant.

    `partial` : une couche absente autre que la principale n'arrête rien (dernière chance d'enregistrer
    quand le projet se ferme) ; un dossier déjà écrit garde alors la table qu'il avait pour elle."""
    project = project or QgsProject.instance()
    folder = Path(folder)
    gpkg = folder / DATA
    main = layers[dashboard.sources[0].id]
    update = _table_of(main, gpkg) is not None and (folder / MANIFEST).is_file()
    if not update and folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise WorkspaceError(tr("choisissez un dossier vide ou à créer : rien n'y est écrasé"))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "styles").mkdir(exist_ok=True)

    kept = _tables_by_name(folder) if update and partial else {}
    tables: dict[str, str] = {}
    entries = _entries(dashboard)
    current = {key: _table_of(layers[key], gpkg) for key, _name in entries if key in layers}
    used = {t.lower() for t in current.values() if t}
    if update:                                           # ne pas réécrire une table encore lue ailleurs
        used |= {t.lower() for t in _manifest(folder)["layers"].values()}
    for key, name in entries:
        layer = layers.get(key)
        if layer is None:
            if not partial:
                raise WorkspaceError(tr("couche de « {0} » indisponible").format(name))
            if name in kept:
                tables[key] = kept[name]
            continue
        table = current[key]
        if table is None:
            table = _table_name(name, used)
            _write(layer, gpkg, table, project)
        tables[key] = table
        with files.replacing(folder / "styles" / f"{key}.qml") as temporary:
            if not layer.saveNamedStyle(str(temporary))[1]:
                temporary.unlink(missing_ok=True)       # style non écrit : l'ancien reste

    saved = copy.deepcopy(dashboard)
    _copy_images(saved, folder)
    config.save(saved, str(folder / CONFIG))
    manifest = {"format": FORMAT, "layers": tables}
    files.write_text(folder / MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1))
    return folder


def _entries(dashboard: Dashboard) -> list[tuple[str, str]]:
    """Couches à garder avec le dashboard : ses sources, puis les couches superposées à la carte."""
    levels = (dashboard.hierarchy or {}).get("levels", [])
    return [(s.id, s.layer_name) for s in dashboard.sources] \
        + [(o.id, o.layer_name) for o in dashboard.overlays] \
        + [(f"level-{x['id']}", x["layerName"]) for x in levels] \
        + [(f"computed-{k}", name) for k, name in enumerate(related_names(dashboard))]


def absent(dashboard: Dashboard, layers: dict[str, QgsVectorLayer]) -> list[str]:
    """Noms des couches à garder avec le dashboard qui ne sont pas fournies."""
    return list(dict.fromkeys(name for key, name in _entries(dashboard) if key not in layers))


def _tables_by_name(folder: Path) -> dict[str, str]:
    """La table de chaque couche d'un dossier déjà écrit."""
    tables = _manifest(folder)["layers"]
    written = config.load(str(folder / CONFIG))
    return {name: tables[key] for key, name in _entries(written) if key in tables}


def related_names(dashboard: Dashboard) -> list[str]:
    """Couches liées des champs calculés (totaux), une fois chacune."""
    return list(dict.fromkeys(c.layer for c in dashboard.computed if c.layer))


def _copy_images(dashboard: Dashboard, folder: Path) -> None:
    holders = [(c.options, "file") for c in dashboard.components if c.type == "image"]
    if dashboard.metadata.get("header"):
        dashboard.metadata["header"] = dict(dashboard.metadata["header"])
        holders.append((dashboard.metadata["header"], "logo"))
    for options, key in holders:
        file = options.get(key)
        if not file or not os.path.isfile(file):
            continue
        images = folder / "images"
        images.mkdir(exist_ok=True)
        source = Path(file)
        target, n = images / source.name, 2
        while target.exists() and target.read_bytes() != source.read_bytes():
            target, n = images / f"{source.stem}_{n}{source.suffix}", n + 1
        if not target.exists():
            files.copy(source, target)
        options[key] = str(target.resolve())
    reuse.relative_images(dashboard.components, str(folder.resolve()), dashboard.metadata)


def _manifest(folder: Path) -> dict:
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise WorkspaceError(tr("dossier de travail illisible : son fichier « travail.json » est abîmé ou "
                                "absent. Enregistrez de nouveau le dossier de travail depuis le projet "
                                "d'origine (détail technique : {0})").format(error)) from error
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT \
            or not isinstance(manifest.get("layers"), dict):
        raise WorkspaceError(tr("dossier de travail d'un format inconnu"))
    return manifest


def load(path: str | Path, project: QgsProject | None = None) -> Workspace:
    """Ouvre un dossier de travail (ou un fichier qu'il contient) et ajoute ses couches au projet."""
    project = project or QgsProject.instance()
    folder = Path(path)
    if folder.is_file():
        folder = folder.parent
    if not (folder / MANIFEST).is_file():
        raise WorkspaceError(tr("ce dossier n'est pas un dossier de travail (travail.json absent)"))
    manifest = _manifest(folder)
    dashboard = config.load(str(folder / CONFIG))
    gpkg = folder / DATA
    loaded: dict[str, QgsVectorLayer] = {}
    missing: list[str] = []
    for key, name in _entries(dashboard):
        table = manifest["layers"].get(key)
        layer = next((x for x in project.mapLayers().values()          # déjà ouvert : ne pas doubler
                      if isinstance(x, QgsVectorLayer) and table and _table_of(x, gpkg) == table), None)
        if layer is None:
            layer = QgsVectorLayer(f"{gpkg}|layername={table}", name, "ogr")
            if not table or not layer.isValid():
                missing.append(name)
                continue
            style = folder / "styles" / f"{key}.qml"
            if style.is_file():
                layer.loadNamedStyle(str(style))
            project.addMapLayer(layer)
        loaded[key] = layer
    if not dashboard.sources or dashboard.sources[0].id not in loaded:
        raise WorkspaceError(tr("la couche principale du dossier de travail est illisible"))
    return Workspace(folder, dashboard, loaded, missing)
