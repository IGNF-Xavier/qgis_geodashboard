"""Génération en série : un dashboard par valeur d'un champ (par département…), et une page qui les liste.

Chaque dossier est un export complet et autonome : seules les entités de la valeur, et les lignes des tables
jointes qui s'y rattachent, y sont écrites. Comme pour l'export simple, les lectures de couches se font dans
le fil principal (`SeriesJob`), l'écriture peut se faire en tâche de fond (`run`).
"""

from __future__ import annotations

import datetime
import html
import json
import re
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from qgis.core import QgsExpression, QgsFeatureRequest, QgsProject, QgsTask, QgsVectorLayer

from ..core import files
from ..core.i18n import language, tr
from ..core.model import Dashboard
from ..core.present import join_key
from ..core.seq import zip_strict
from ..exporters.html_folder import is_previous_export
from ..exporters.zip_export import zip_folder
from .computed import evaluate, needed
from .exporter import FAILURES, ExportCancelled, ExportError, ExportJob
from .layer_reader import to_python

MAX_SERIES = 200
SERIES_MANIFEST = "geodashboard-series.json"
RESERVED = {"con", "prn", "aux", "nul", *(f"{port}{k}" for port in ("com", "lpt") for k in range(1, 10))}


@dataclass
class SeriesReport:
    target: Path
    folders: tuple[tuple[str, str, int], ...]        # (valeur, dossier, nombre d'entités)
    warnings: tuple[str, ...] = ()
    zip_path: Path | None = None


def _key(value: object) -> str | None:
    """La même écriture d'une valeur que dans la page (1.0 et 1 se rejoignent)."""
    value = to_python(value)
    return None if value is None else join_key(value)


def series_values(layer: QgsVectorLayer, name: str) -> list[object]:
    """Valeurs distinctes et non vides du champ, dans l'ordre de lecture d'un index."""
    index = layer.fields().indexOf(name)
    if index < 0:
        raise ExportError(tr("champ(s) absent(s) de la couche : {0}").format(name))
    found = {}
    for value in layer.uniqueValues(index):
        key = _key(value)
        if key is not None:
            found[key] = value

    def order(item):
        key = item[0]
        return (0, float(key), "") if re.fullmatch(r"-?\d+(\.\d+)?", key) else (1, 0.0, key.casefold())

    return [value for _key_, value in sorted(found.items(), key=order)]


def folder_name(value: str, taken: set[str]) -> str:
    """Nom de dossier sûr sous Windows, macOS et Linux ; deux valeurs n'en partagent jamais un."""
    name = re.sub(r'[<>:"/\\|?*#%\x00-\x1f]+', "-", value).strip(" .-")[:60].strip(" .-") or "sans-nom"
    if name.casefold() in RESERVED:
        name += "-1"
    unique, number = name, 1
    while unique.casefold() in taken:
        number += 1
        unique = f"{name}-{number}"
    taken.add(unique.casefold())
    return unique


def previous_series(folder: Path) -> list[str]:
    """Dossiers d'une série précédente ; vide si ce dossier n'en contient pas."""
    try:
        data = json.loads((Path(folder) / SERIES_MANIFEST).read_text(encoding="utf-8"))
        if data["format"] != "geodashboard-series":
            return []
        return [str(name) for name in data["folders"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _part(layer: QgsVectorLayer, request: QgsFeatureRequest) -> QgsVectorLayer:
    part = layer.materialize(request)
    part.setName(layer.name())
    return part


class SeriesJob:
    def __init__(self, dashboard: Dashboard, layer: QgsVectorLayer, field: str, target: str | Path, *,
                 tables: Mapping[str, QgsVectorLayer] | None = None,
                 overlays: Mapping[str, QgsVectorLayer] | None = None,
                 make_zip: bool = False, replace_previous: bool = False,
                 project: QgsProject | None = None) -> None:
        if dashboard.hierarchy:
            raise ExportError(tr("la série n'est pas disponible avec des niveaux géographiques"))
        values = series_values(layer, field)
        if not values:
            raise ExportError(tr("le champ « {0} » ne contient aucune valeur").format(field))
        if len(values) > MAX_SERIES:
            raise ExportError(tr("{0} valeurs : au plus {1} dashboards par série").format(
                                  len(values), MAX_SERIES))
        self.target = Path(target)
        before = previous_series(self.target) if replace_previous else []
        if self.target.exists() and not before and (not self.target.is_dir() or any(self.target.iterdir())):
            raise FileExistsError(tr("le dossier {0} existe et n'est pas vide").format(self.target))
        self.title, self.field, self.make_zip = dashboard.title, field, make_zip
        self.stale = []
        self.jobs: list[tuple[str, str, bool, ExportJob]] = []   # (valeur, dossier, nouveau, export)
        taken: set[str] = set()
        # calculés une fois sur la couche entière : chaque dashboard de la série a les mêmes chiffres
        computed, problems = evaluate(layer, needed(dashboard), project=project)
        if problems:
            raise ExportError("; ".join(problems))
        for value in values:
            key = _key(value)
            name = folder_name(key, taken)
            expression = QgsExpression.createFieldEqualityExpression(field, value)
            request = QgsFeatureRequest().setFilterExpression(expression).addOrderBy("$id")
            part = _part(layer, request)
            own = {}
            if computed:            # les mêmes entités, sous les identifiants de la copie
                pairs = list(zip_strict([f.id() for f in layer.getFeatures(request)],
                                        sorted(f.id() for f in part.getFeatures())))
                own = {name: {new: found.get(old) for old, new in pairs} for name, found in computed.items()}
            if dashboard.map is not None and dashboard.map.template == "qgis":
                part.setRenderer(layer.renderer().clone())
            joined = dict(tables or {})
            for source in dashboard.sources[1:]:
                table = joined.get(source.id)
                if table is None or not source.join_field:
                    continue
                keys = {_key(f[source.join_to]) for f in part.getFeatures()}
                rows = [f.id() for f in table.getFeatures() if _key(f[source.join_field]) in keys]
                joined[source.id] = _part(table, QgsFeatureRequest().setFilterFids(rows))
            folder = self.target / name
            new = not folder.exists()
            job = ExportJob(replace(dashboard, title=f"{dashboard.title} — {key}"), part, folder,
                            tables=joined, overlays=overlays, replace=name in before, computed=own)
            self.jobs.append((key, name, new, job))
        kept = {name for _v, name, _n, _j in self.jobs}
        self.stale = [name for name in before if name not in kept and is_previous_export(self.target / name)]

    def run(self, is_canceled: Callable[[], bool] = lambda: False,
            progress: Callable[[int], None] | None = None) -> SeriesReport:
        """En cas d'arrêt, les dossiers créés par cette série sont retirés : pas de série à moitié écrite."""
        self.target.mkdir(parents=True, exist_ok=True)
        done, warnings, created = [], [], []
        total = len(self.jobs)
        try:
            for k, (value, name, new, job) in enumerate(self.jobs):
                if is_canceled():
                    raise ExportCancelled()
                if new:
                    created.append(self.target / name)
                report = job.run(is_canceled, lambda p, k=k: progress(int((k * 100 + p) / total))
                                 if progress else None)
                done.append((value, name, report.count))
                warnings += [f"{value} — {w}" for w in report.warnings]
        except BaseException:
            for folder in created:
                shutil.rmtree(folder, ignore_errors=True)
            raise
        if self.stale:
            warnings.append(tr("dossiers d'une série précédente, qui ne sont plus listés : {0}").format(
                                ", ".join(self.stale)))
        files.write_bytes(self.target / "index.html", index_page(self.title, done).encode("utf-8"))
        listing = {"format": "geodashboard-series", "version": 1, "field": self.field,
                   "folders": [name for _v, name, _c in done]}
        text = json.dumps(listing, ensure_ascii=False, indent=2) + "\n"
        files.write_bytes(self.target / SERIES_MANIFEST, text.encode("utf-8"))
        zip_path = zip_folder(self.target) if self.make_zip else None
        return SeriesReport(self.target, tuple(done), tuple(warnings), zip_path)


def index_page(title: str, done: list[tuple[str, str, int]]) -> str:
    """La page d'entrée d'une série : une liste de liens, sans script."""
    rows = "\n".join(
        f'<li><a href="{html.escape(name, quote=True)}/index.html">{html.escape(value)}</a> '
        f"<span>{html.escape(tr('{0} entité(s)').format(count))}</span></li>"
        for value, name, count in done)
    return f"""<!DOCTYPE html>
<html lang="{language()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{html.escape(title)}</title>
<style>
body {{ font: 15px/1.5 system-ui, sans-serif; margin: 0; background: #eef1f5; color: #1d2430; }}
header {{ background: #1f4e8c; color: #fff; padding: 14px 20px; }}
h1 {{ font-size: 20px; margin: 0; }}
main {{ max-width: 900px; margin: 0 auto; padding: 16px; }}
ul {{ list-style: none; padding: 0; display: grid; gap: 8px;
     grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }}
li {{ background: #fff; border-radius: 8px; padding: 10px 12px; box-shadow: 0 1px 3px rgba(20,30,50,.12); }}
a {{ display: block; font-weight: 600; color: #1f4e8c; }}
span, p {{ color: #5b6472; font-size: 13px; }}
</style>
</head>
<body>
<header><h1>{html.escape(title)}</h1></header>
<main>
<ul>
{rows}
</ul>
<p>{html.escape(tr('Généré le {0}').format(datetime.date.today().isoformat()))}</p>
</main>
</body>
</html>
"""


class SeriesTask(QgsTask):
    """La série en arrière-plan ; mêmes rappels que `ExportTask`."""

    def __init__(self, job: SeriesJob, on_done=None, on_error=None, on_cancel=None) -> None:
        super().__init__(tr("Export d'une série de dashboards"), QgsTask.Flag.CanCancel)
        self._job = job
        self._on_done, self._on_error, self._on_cancel = on_done, on_error, on_cancel
        self.report: SeriesReport | None = None
        self.error: str | None = None

    def run(self) -> bool:
        try:
            self.report = self._job.run(self.isCanceled, self.setProgress)
        except ExportCancelled:
            return False
        except Exception as error:  # noqa: BLE001 - une tâche ne doit jamais lever
            self.error = str(error) if isinstance(error, FAILURES) else f"{type(error).__name__}: {error}"
            return False
        return True

    def finished(self, result: bool) -> None:
        if result and self.report is not None:
            if self._on_done:
                self._on_done(self.report)
        elif self.error:
            if self._on_error:
                self._on_error(self.error)
        elif self._on_cancel:
            self._on_cancel()
