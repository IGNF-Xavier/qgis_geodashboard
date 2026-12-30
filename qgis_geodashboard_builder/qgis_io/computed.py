"""Évalue les champs calculés sur les couches, dans le fil principal.

Une expression QGIS peut lire d'autres couches (agrégats, relations) : évaluée dans un fil de travail, elle
bloque ou rend des vides. Les valeurs sont donc calculées ici, avant la lecture en tâche de fond, et
rattachées ensuite aux entités par leur identifiant."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from qgis.core import (
    Qgis,
    QgsDistanceArea,
    QgsExpression,
    QgsExpressionContext,
    QgsExpressionContextUtils,
    QgsFeatureRequest,
    QgsProject,
    QgsVectorLayer,
)

from ..core.computed import aggregate, is_total
from ..core.hierarchy import main_fields
from ..core.i18n import colon, tr
from ..core.model import Computed, Dashboard
from ..core.present import join_key
from ..core.templates import required_fields
from .layer_reader import FieldInfo, to_python

_PLAIN = (bool, int, float, str)


def _problem(spec: Computed, text: str) -> str:
    return tr("champ calculé « {0} »").format(spec.name) + colon() + text


def _value(raw: object) -> object:
    """Une valeur d'attribut ordinaire : une liste ou une géométrie s'écrit en texte."""
    value = to_python(raw)
    if value is None or isinstance(value, _PLAIN) or hasattr(value, "isoformat"):
        return value
    return str(value)


def related_layer(spec: Computed, layers: Mapping[str, QgsVectorLayer] | None,
                  project: QgsProject) -> QgsVectorLayer | None:
    """La couche d'un total : celle fournie, sinon la seule de ce nom qui a les champs voulus."""
    given = (layers or {}).get(spec.layer)
    if given is not None and given.isValid():
        return given
    named = [x for x in project.mapLayersByName(spec.layer) if isinstance(x, QgsVectorLayer) and x.isValid()]
    fitting = [x for x in named if x.fields().indexOf(spec.key) >= 0
               and (not spec.field or x.fields().indexOf(spec.field) >= 0)]
    return (fitting or named or [None])[0]


def _expression_values(layer: QgsVectorLayer, spec: Computed,
                       project: QgsProject) -> tuple[dict[int, object], str]:
    expression = QgsExpression(spec.expression)
    if expression.hasParserError():
        return {}, _problem(spec, tr("expression invalide : {0}").format(expression.parserErrorString()))
    known = set(layer.fields().names())
    absent = sorted(n for n in expression.referencedColumns()
                    if n != QgsFeatureRequest.ALL_ATTRIBUTES and n not in known)
    if absent:
        return {}, _problem(spec, tr("champ(s) absent(s) de la couche : {0}").format(", ".join(absent)))
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    area = QgsDistanceArea()                      # $area et $length : comme la calculatrice de champs
    area.setSourceCrs(layer.crs(), project.transformContext())
    area.setEllipsoid(project.ellipsoid())
    expression.setGeomCalculator(area)
    expression.setDistanceUnits(project.distanceUnits())
    expression.setAreaUnits(project.areaUnits())
    expression.prepare(context)
    values: dict[int, object] = {}
    error = ""
    for feature in layer.getFeatures():
        context.setFeature(feature)
        result = expression.evaluate(context)
        if expression.hasEvalError():
            error = error or expression.evalErrorString()
            continue
        values[feature.id()] = _value(result)
    if error and not any(v is not None for v in values.values()):
        return {}, _problem(spec, error)
    return values, ""


def _total_values(layer: QgsVectorLayer, spec: Computed, layers: Mapping[str, QgsVectorLayer] | None,
                  project: QgsProject) -> tuple[dict[int, object], str]:
    child = related_layer(spec, layers, project)
    if child is None:
        return {}, _problem(spec, tr("couche « {0} » introuvable dans le projet").format(spec.layer))
    key = child.fields().indexOf(spec.key)
    wanted = -1 if spec.operation == "count" else child.fields().indexOf(spec.field)
    match = layer.fields().indexOf(spec.match)
    absent = [name for name, index in ((spec.key, key), (spec.match, match)) if index < 0]
    if spec.operation != "count" and wanted < 0:
        absent.append(spec.field)
    if absent:
        return {}, _problem(spec, tr("champ(s) absent(s) : {0}").format(", ".join(absent)))
    if wanted >= 0 and not child.fields()[wanted].isNumeric():
        return {}, _problem(spec, tr("« {0} » n'est pas un champ de nombres").format(spec.field))
    request = QgsFeatureRequest().setFlags(Qgis.FeatureRequestFlag.NoGeometry)
    request.setSubsetOfAttributes([i for i in (key, wanted) if i >= 0])

    def joined(value: object) -> str | None:
        value = to_python(value)
        return None if value is None else join_key(value)

    rows = ((joined(f[key]), None if wanted < 0 else to_python(f[wanted]))
            for f in child.getFeatures(request))
    totals, none = aggregate(rows, spec.operation)
    request = QgsFeatureRequest().setFlags(Qgis.FeatureRequestFlag.NoGeometry)
    request.setSubsetOfAttributes([match])
    values = {}
    for feature in layer.getFeatures(request):
        own = joined(feature[match])
        values[feature.id()] = None if own is None else totals.get(own, none)
    return values, ""


def evaluate(layer: QgsVectorLayer, specs: Sequence[Computed],
             layers: Mapping[str, QgsVectorLayer] | None = None,
             project: QgsProject | None = None) -> tuple[dict[str, dict[int, object]], list[str]]:
    """Valeurs de chaque champ calculé, par identifiant d'entité, et ce qui n'a pas pu être calculé.

    `layers` : couches liées par nom, quand elles ne sont pas à chercher dans le projet."""
    project = project or QgsProject.instance()
    values: dict[str, dict[int, object]] = {}
    problems: list[str] = []
    for spec in specs:
        if layer.fields().indexOf(spec.name) >= 0:
            problems.append(_problem(spec, tr("la couche a déjà un champ de ce nom")))
            continue
        if is_total(spec):
            found, problem = _total_values(layer, spec, layers, project)
        else:
            found, problem = _expression_values(layer, spec, project)
        if problem:
            problems.append(problem)
        else:
            values[spec.name] = found
    return values, problems


def needed(dashboard: Dashboard) -> list[Computed]:
    """Les champs calculés que l'export lit : un champ inutilisé n'arrête rien."""
    used = set(required_fields(dashboard))
    if dashboard.sources and dashboard.sources[0].citation_field:
        used.add(dashboard.sources[0].citation_field)
    if dashboard.hierarchy:
        used |= set(main_fields(dashboard.hierarchy))
    return [spec for spec in dashboard.computed if spec.name in used]


def field_info(name: str, values: Mapping[int, object]) -> FieldInfo:
    """Type d'un champ calculé, d'après ses valeurs."""
    present = [v for v in values.values() if v is not None]
    if present and all(isinstance(v, bool) for v in present):
        kind = "bool"
    elif present and all(isinstance(v, int) and not isinstance(v, bool) for v in present):
        kind = "int"
    elif present and all(isinstance(v, (int, float)) for v in present):
        kind = "float"
    elif present and all(hasattr(v, "hour") and hasattr(v, "year") for v in present):
        kind = "datetime"
    elif present and all(hasattr(v, "year") for v in present):
        kind = "date"
    else:
        kind = "text"
    return FieldInfo(name, kind)


def columns_for(values: Mapping[str, Mapping[int, object]], fids: Sequence[int]) -> dict[str, list]:
    """Les champs calculés dans l'ordre des entités lues."""
    return {name: [found.get(fid) for fid in fids] for name, found in values.items()}
