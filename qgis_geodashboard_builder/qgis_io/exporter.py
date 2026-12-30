"""Export d'un dashboard : lit la couche (sans la modifier), classe, écrit le dossier HTML."""

from __future__ import annotations

import datetime
import json
import shutil
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import Qgis, QgsProject, QgsTask, QgsVectorLayer

from ..core import config
from ..core.cartogram import CartogramError, distort_geojson
from ..core.classification import ClassificationResult
from ..core.cleaning import Cleaning, apply_cleaning
from ..core.decor import image_problem
from ..core.explain import in_words
from ..core.header import header_of, logo_problem
from ..core.hierarchy import CHUNK_ABOVE, build_tree, geometry_links, level_fields, main_fields
from ..core.i18n import colon, tr
from ..core.issues import errors
from ..core.maps import MAIN_MAP, extra_maps
from ..core.model import Dashboard, Geometry
from ..core.rules import DEFAULT_RULES
from ..core.seq import zip_strict
from ..core.templates import required_fields
from ..core.thematic import ANCHORED, CARTOGRAM_TEMPLATES, THEMATIC_TEMPLATES, geometry_points
from ..exporters.hierarchy import hierarchy_block, shared_fields, split_geometry
from ..exporters.html_folder import is_previous_export, write_export
from ..exporters.manifest import (
    ExportCancelled,
    ExportError,
    build_payload,
    classification_needs,
    distinct_citations,
    overlay_block,
)
from ..exporters.verify import verify_export
from ..exporters.zip_export import zip_folder
from .classification import classify_values
from .computed import evaluate, needed
from .geometry_export import (
    DEFAULT_TOLERANCE_RATIO,
    GeometryExportError,
    GeometryResult,
    anchor_points,
    prepare_geometries,
)
from .layer_reader import (
    check_layer,
    describe_layer,
    feature_source,
    read_features_from,
    volume_message,
)
from .layer_style import read_layer_style
from .spatial_parents import add_geometry_parents

FAILURES = (ExportError, FileExistsError, GeometryExportError, ValueError, OSError)


@dataclass(frozen=True)
class ExportReport:
    target: Path
    count: int
    fields: tuple[str, ...]
    size_bytes: int
    simplified: bool
    warnings: tuple[str, ...] = field(default=())
    zip_path: Path | None = None


class ExportJob:
    """Un export en deux temps. Le constructeur travaille dans le fil principal (contrôles, source des
    entités, système de coordonnées) ; `run` ne touche plus à la couche et peut tourner dans un fil de
    travail. Rien n'est écrit avant la dernière étape : une annulation ne laisse aucun fichier."""

    def __init__(self, dashboard: Dashboard, layer: QgsVectorLayer, target: str | Path, *,
                 tolerance_ratio: float = DEFAULT_TOLERANCE_RATIO, make_zip: bool = False,
                 tables: Mapping[str, QgsVectorLayer] | None = None,
                 overlays: Mapping[str, QgsVectorLayer] | None = None,
                 levels: Mapping[str, QgsVectorLayer] | None = None,
                 replace: bool = False, project: QgsProject | None = None,
                 computed: Mapping[str, Mapping[int, object]] | None = None,
                 related: Mapping[str, QgsVectorLayer] | None = None) -> None:
        problems = errors(config.validate(config.to_dict(dashboard)))
        if problems:
            raise ExportError("; ".join(f"{p.where}: {p.message}" for p in problems))
        info = describe_layer(layer)
        blocking = errors(check_layer(info))
        if blocking:
            raise ExportError("; ".join(p.message for p in blocking))
        if dashboard.map is not None and info.geometry is None:
            raise ExportError(tr("une carte demande une couche avec géométrie : choisissez « Pas de "
                                 "carte »"))
        self.target = Path(target)
        self.replace = replace and is_previous_export(self.target)
        if not self.replace and self.target.exists() and (
                not self.target.is_dir() or any(self.target.iterdir())):
            raise FileExistsError(
                tr("le dossier {0} existe et n'est pas vide").format(self.target)
                + (tr(" (export précédent : cochez « Remplacer l'export précédent »)")
                   if is_previous_export(self.target) else ""))
        if computed is None:            # champs calculés : évalués ici, dans le fil principal
            computed, problems = evaluate(layer, needed(dashboard), related, project)
            if problems:
                raise ExportError("; ".join(problems))
        self.computed = computed
        names = required_fields(dashboard)
        unknown = [n for n in names if info.field(n) is None and n not in computed]
        if unknown:
            raise ExportError(tr("champ(s) absent(s) de la couche : {0}").format(', '.join(unknown)))
        citation_field = dashboard.sources[0].citation_field
        if citation_field and info.field(citation_field) is None and citation_field not in computed:
            raise ExportError(tr("champ de citation absent de la couche : {0}").format(
                                  citation_field))
        self.style = None
        if dashboard.map is not None and dashboard.map.template == "qgis":
            try:
                self.style = read_layer_style(layer)          # dans le fil principal
            except ValueError as error:
                raise ExportError(tr("style de la couche : {0}").format(error)) from error
        self.dashboard = dashboard
        self.info = info
        self.names = names
        self.citation_field = citation_field
        self.extra = [citation_field] if citation_field and citation_field not in names else []
        self.tolerance_ratio = tolerance_ratio
        self.make_zip = make_zip
        self.total = int(layer.featureCount())
        self.fields = layer.fields()
        self.crs = layer.crs()
        self.source = feature_source(layer)
        for component in dashboard.components:
            if component.type == "image":
                problem = image_problem(component.options.get("file", ""))
                if problem:
                    raise ExportError(tr("image : {0}").format(problem))
        logo = header_of(dashboard.metadata).get("logo")
        if logo and logo_problem(logo):
            raise ExportError(tr("logo de l'en-tête : {0}").format(logo_problem(logo)))
        self.tables = []                     # (identifiant, nom, source des entités, champs, nombre)
        for source in dashboard.sources[1:]:
            table = (tables or {}).get(source.id)
            if table is None or not table.isValid():
                raise ExportError(tr("table complémentaire « {0} » introuvable").format(
                                      source.layer_name))
            wanted = required_fields(dashboard, source.id)
            absent = [n for n in wanted if table.fields().indexOf(n) < 0]
            if absent:
                raise ExportError(tr("table « {0} » : champ(s) absent(s) : {1}").format(
                                      source.layer_name,
                                      ', '.join(absent)))
            self.tables.append((source.id, source.layer_name, feature_source(table), table.fields(), wanted,
                                int(table.featureCount())))

        self.levels = []                     # (niveau, source, champs, champs lus, nombre, scr)
        self.hierarchy_extra: list[str] = []
        if dashboard.hierarchy:
            spec = dashboard.hierarchy
            missing = [n for n in main_fields(spec) if info.field(n) is None and n not in computed]
            if missing:
                raise ExportError(tr("niveaux géographiques : champ(s) absent(s) de la couche : {0}").format(
                                      ', '.join(missing)))
            self.hierarchy_extra = [n for n in main_fields(spec) if n not in names + self.extra]
            for declared in spec["levels"]:
                extra = (levels or {}).get(declared["id"])
                if extra is None or not extra.isValid():
                    raise ExportError(tr("couche du niveau « {0} » introuvable").format(
                                          declared['label']))
                wanted = level_fields(spec, declared["id"])
                absent = [n for n in wanted if extra.fields().indexOf(n) < 0]
                if absent:
                    raise ExportError(tr("niveau « {0} » : champ(s) absent(s) : ").format(
                                          declared['label'])
                                      + ", ".join(absent))
                wanted += [n for n in shared_fields(dashboard)
                           if extra.fields().indexOf(n) >= 0 and n not in wanted]
                self.levels.append((declared["id"], feature_source(extra), extra.fields(), wanted,
                                    int(extra.featureCount()), extra.crs()))
        self.overlays = []                   # (couche déclarée, source des entités, champs, nombre, scr)
        for overlay in dashboard.overlays if dashboard.map is not None else []:
            extra = (overlays or {}).get(overlay.id)
            if extra is None or not extra.isValid() or not extra.isSpatial():
                raise ExportError(tr("couche superposée « {0} » introuvable").format(
                                      overlay.layer_name))
            wanted = list(dict.fromkeys([f for f in [overlay.name_field, *overlay.fields] if f]))
            absent = [n for n in wanted if extra.fields().indexOf(n) < 0]
            if absent:
                raise ExportError(tr("couche superposée « {0} » : champ(s) absent(s) : ").format(
                                      overlay.layer_name)
                                  + ", ".join(absent))
            self.overlays.append((overlay, feature_source(extra), extra.fields(), wanted,
                                  int(extra.featureCount()), extra.crs()))

    def _add_hierarchy(self, payload: dict, columns: dict, links: dict, geometry_text: str,
                       notes: list, is_canceled: Callable[[], bool], contours: list) -> str:
        """Lit les niveaux, construit l'arbre et découpe les contours fins s'ils sont nombreux."""
        dashboard = self.dashboard
        spec = dashboard.hierarchy
        read, shapes, outlines = {}, {}, {}
        for level, source, fields, wanted, total, crs in self.levels:
            data, geometries = read_features_from(source, fields, wanted, total, is_canceled)
            read[level] = data
            outlines[level] = (geometries, crs)
            if dashboard.map is not None:
                prepared = prepare_geometries(geometries, crs, tolerance_ratio=self.tolerance_ratio,
                                              is_canceled=is_canceled)
                shapes[level] = json.loads(prepared.json_text)
        main = {**columns, **links}
        add_geometry_parents(spec, read, main, outlines, (contours, self.crs))
        tree = build_tree(spec, read, main)
        payload["dashboard"]["hierarchy"] = hierarchy_block(dashboard, tree, main, read, shapes,
                                                            classify_values)
        notes += tree.warnings
        if dashboard.map is None or payload["dashboard"]["count"] <= CHUNK_ABOVE:
            return geometry_text
        if extra_maps(dashboard):
            raise ExportError(tr("au-delà de {0} unités avec des niveaux géographiques, les cartes à "
                                 "comparer ne sont pas disponibles : retirez-les").format(
                                  CHUNK_ABOVE))
        parts = split_geometry(json.loads(geometry_text), tree.rows[0][-1])
        payload["chunks"] = parts
        payload["dashboard"]["hierarchy"]["chunked"] = True
        return "[]"

    def run(self, is_canceled: Callable[[], bool] = lambda: False,
            progress: Callable[[int], None] | None = None) -> ExportReport:
        """Lève ExportError, ExportCancelled ou une erreur de géométrie."""
        dashboard, info = self.dashboard, self.info

        def report(percent: float) -> None:
            if progress:
                progress(int(percent))

        columns, geometries = read_features_from(
            self.source, self.fields, self.names + self.extra + self.hierarchy_extra, self.total, is_canceled,
            lambda p: report(p * 0.3), computed=self.computed,
            with_geometry=dashboard.map is not None or bool(
                dashboard.hierarchy and any(a is None for a, _b in geometry_links(dashboard.hierarchy))))
        citations = distinct_citations(columns[self.citation_field]) if self.citation_field else []
        cleaning = Cleaning(tuple(dashboard.missing_values), tuple(dashboard.numeric_text),
                            tuple(dashboard.missing_texts), tuple(dashboard.humanize), dashboard.value_labels)
        tables = {}
        for sid, _name, source, fields, wanted, total in self.tables:
            read, _ = read_features_from(source, fields, wanted, total, is_canceled, with_geometry=False)
            tables[sid], _report = apply_cleaning(read, cleaning)
        links = {k: columns[k] for k in main_fields(dashboard.hierarchy)} if dashboard.hierarchy else {}
        columns = {k: v for k, v in columns.items() if k not in self.extra + self.hierarchy_extra}
        columns, cleaning_report = apply_cleaning(columns, cleaning)
        report(32)
        if is_canceled():
            raise ExportCancelled()

        spec = dashboard.map
        results = classify_maps(dashboard, columns, self.style)
        classification: ClassificationResult | None = results.get(MAIN_MAP)

        as_points = (spec is not None and spec.template == "proportional_symbols"
                     and info.geometry is Geometry.POLYGON)
        if spec is None:             # sans carte : aucune géométrie ne quitte le poste
            rows = len(next(iter(columns.values()))) if columns else self.total
            geometry_result = GeometryResult("[]", rows, 0, 0, 0, False)
        else:
            geometry_result = prepare_geometries(
                geometries, self.crs, as_points=as_points, tolerance_ratio=self.tolerance_ratio,
                is_canceled=is_canceled, progress=lambda p: report(32 + p * 0.55))
        payload = build_payload(
            dashboard, columns, geometry_result.count, classification,
            environment={"generatedAt": datetime.date.today().isoformat(),
                         "qgis": Qgis.version().split("-")[0]},
            citations=citations, tables=tables, style=self.style, own=results)
        main_block = payload["dashboard"]["map"]
        if main_block and main_block["template"] in ANCHORED:       # où poser chaque symbole
            main_block["anchors"] = anchor_points(geometries, self.crs)
        if main_block and main_block["template"] == "dots":
            shapes = json.loads(geometry_result.json_text)
            main_block["points"] = [geometry_points(shape, count, i)
                                    for i, (shape, count)
                                     in enumerate(zip_strict(shapes, main_block["dots"]))]
        overlay_notes = []
        payload["dashboard"]["overlays"] = []
        for overlay, source, fields, wanted, total, crs in self.overlays:
            read, shapes = read_features_from(source, fields, wanted, total, is_canceled)
            prepared = prepare_geometries(shapes, crs, tolerance_ratio=self.tolerance_ratio,
                                          is_canceled=is_canceled)
            payload["dashboard"]["overlays"].append(overlay_block(overlay, read, prepared.json_text))
            overlay_notes += [f"{overlay.layer_name}{colon()}{w}" for w in prepared.warnings]
        geometry_text, shape_notes = geometry_result.json_text, []
        if dashboard.hierarchy:
            geometry_text = self._add_hierarchy(payload, columns, links, geometry_text, shape_notes,
                                                is_canceled, geometries)
        if main_block and main_block["template"] in CARTOGRAM_TEMPLATES:    # formes déformées
            try:
                shapes, shape_notes = distort_geojson(main_block["template"], json.loads(geometry_text),
                                                      main_block["sizeValues"])
            except CartogramError as error:
                raise ExportError(tr("anamorphose : {0}").format(error)) from error
            geometry_text = json.dumps(shapes, separators=(",", ":"))
        if is_canceled():
            raise ExportCancelled()
        report(90)
        # un remplacement s'écrit à côté, et ne prend la place de l'ancien qu'une fois contrôlé
        target = self.target
        if self.replace:
            target = Path(tempfile.mkdtemp(prefix=self.target.name + ".nouveau-", dir=self.target.parent))
        written = write_export(target, payload, geometry_text)      # point de non-retour
        findings = verify_export(target)
        blocking = errors(findings)
        if blocking:
            _remove_written(target, written)
            raise ExportError(tr("contrôle de l'export en échec : ")
                              + "; ".join(f"{p.where}: {p.message}" for p in blocking))
        warnings = ([f"{p.where}: {p.message}" for p in findings] + cleaning_report.messages()
                    + list(geometry_result.warnings) + volume_warnings(geometry_result) + shape_notes
                    + overlay_notes)
        if self.replace:
            written = _swap(target, self.target, written)
            target = self.target
        zip_path = zip_folder(target) if self.make_zip else None
        if classification is not None:
            warnings += classification.warnings
        report(100)
        return ExportReport(target, geometry_result.count, tuple(payload["attributes"]),
                            sum(p.stat().st_size for p in written), geometry_result.simplified,
                            tuple(warnings), zip_path)


def export_dashboard(dashboard: Dashboard, layer: QgsVectorLayer, target: str | Path, *,
                     tolerance_ratio: float = DEFAULT_TOLERANCE_RATIO,
                     make_zip: bool = False,
                     tables: Mapping[str, QgsVectorLayer] | None = None,
                     overlays: Mapping[str, QgsVectorLayer] | None = None,
                     levels: Mapping[str, QgsVectorLayer] | None = None,
                     project: QgsProject | None = None) -> ExportReport:
    """Écrit le dossier `target` (vide ou absent). Lève ExportError ou FileExistsError."""
    return ExportJob(dashboard, layer, target, tolerance_ratio=tolerance_ratio, make_zip=make_zip,
                     tables=tables, overlays=overlays, levels=levels, project=project).run()


class ExportTask(QgsTask):
    """Export en arrière-plan. `on_done(report)` et `on_error(message)` sont appelés dans le fil
    principal ; `on_cancel()` aussi, sans qu'aucun fichier n'ait été écrit."""

    def __init__(self, job: ExportJob, on_done: Callable[[ExportReport], None] | None = None,
                 on_error: Callable[[str], None] | None = None,
                 on_cancel: Callable[[], None] | None = None) -> None:
        super().__init__(tr("Export du dashboard"), QgsTask.Flag.CanCancel)
        self._job = job
        self._on_done, self._on_error, self._on_cancel = on_done, on_error, on_cancel
        self.report: ExportReport | None = None
        self.error: str | None = None

    def run(self) -> bool:
        try:
            self.report = self._job.run(self.isCanceled, lambda percent: self.setProgress(percent))
        except ExportCancelled:
            return False
        except Exception as error:  # noqa: BLE001 - une tâche ne doit jamais lever
            known = isinstance(error, FAILURES)
            self.error = in_words(error) if known else f"{type(error).__name__}: {error}"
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


def classify_maps(dashboard: Dashboard, columns: Mapping, style=None) -> dict[str, ClassificationResult]:
    """Classes calculées par QGIS pour chaque carte qui en a besoin."""
    spec = dashboard.map
    if spec is None:
        return {}
    main = spec.template == "choropleth"
    method, classes = (spec.classification, spec.classes) if main else (None, None)
    if spec.template in THEMATIC_TEMPLATES:         # bivarié : trois classes ; taux des cercles : au choix
        method = spec.classification
        classes = 3 if spec.template == "bivariate" else spec.classes

    out = {}
    for key, values in classification_needs(dashboard, columns, style).items():
        if not any(v is not None for v in values):
            continue
        # des seuils saisis pour la carte principale ne valent pas pour une carte à sa propre échelle
        own = key != MAIN_MAP and method == "manual"
        out[key] = classify_values(values, "quantile" if own else method or "quantile", classes or 5,
                                   spec.thresholds if main and not own else None)
    return out


def volume_warnings(result) -> list[str]:
    """Avertit quand le dossier risque d'être lent : trop d'entités ou de sommets exportés."""
    notes = []
    if result.count > DEFAULT_RULES.max_entities:
        notes.append(volume_message(result.count))
    if result.vertices > DEFAULT_RULES.max_vertices:
        notes.append(tr("{0:,} sommets exportés").format(result.vertices).replace(",", " ")
                     + tr(" : au-delà de {0:,}").format(DEFAULT_RULES.max_vertices).replace(",", " ")
                     + tr(", la carte peut être lente ; réduisez la couche (sélection, emprise)"))
    return notes


def _swap(new: Path, old: Path, written: list[Path]) -> list[Path]:
    """Met le nouvel export à la place de l'ancien ; l'ancien n'est effacé qu'ensuite."""
    aside = Path(tempfile.mkdtemp(prefix=old.name + ".ancien-", dir=old.parent))
    aside.rmdir()
    old.rename(aside)
    try:
        new.rename(old)
    except OSError:
        aside.rename(old)
        raise
    shutil.rmtree(aside, ignore_errors=True)
    return [old / path.relative_to(new) for path in written]


def _remove_written(target: Path, written: list[Path]) -> None:
    """Retire ce que cet export vient d'écrire, rien d'autre : le dossier était vide ou absent."""
    for path in written:
        path.unlink(missing_ok=True)
    for folder in sorted({p.parent for p in written}, key=lambda p: len(p.parts), reverse=True):
        try:
            folder.rmdir()
        except OSError:
            pass
