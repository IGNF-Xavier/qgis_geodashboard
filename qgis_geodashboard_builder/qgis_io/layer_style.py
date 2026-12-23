"""Lecture du style d'une couche : quel rendu, quelles classes, et dans quelle classe QGIS dessine
chaque entité. QGIS fait lui-même l'affectation (`legendKeysForFeature`) : gradué, catégorisé,
ensemble de règles et symbole unique sont repris sans recalcul.

À appeler dans le fil principal (le rendu appartient à la couche)."""

from __future__ import annotations

from qgis.core import (
    QgsExpressionContextUtils,
    QgsFeatureRenderer,
    QgsRenderContext,
    QgsSymbol,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import Qt

from ..core.i18n import tr
from ..core.style import MAX_STYLE_CLASSES, LayerStyle, StyleClass

CUSTOM_RENDERERS = ("graduatedSymbol", "categorizedSymbol", "RuleRenderer")
_PX_PER_MM = 96 / 25.4


class StyleError(ValueError):
    pass


def _renderer(layer: QgsVectorLayer) -> QgsFeatureRenderer | None:
    renderer = layer.renderer()
    while renderer is not None and renderer.embeddedRenderer() is not None:
        renderer = renderer.embeddedRenderer()          # polygones inversés, regroupement de points
    return renderer


def style_problem(layer: QgsVectorLayer) -> str:
    """Pourquoi le style de cette couche ne peut pas être repris ; chaîne vide s'il peut l'être."""
    renderer = _renderer(layer)
    if renderer is None:
        return tr("la couche n'a pas de style")
    items = [i for i in renderer.legendSymbolItems() if i.symbol() is not None]
    if not items:
        return tr("ce type de rendu ({0}) n'a pas de classes à reprendre").format(renderer.type())
    if len(items) > MAX_STYLE_CLASSES:
        return tr("{0} classes : au plus {1}").format(len(items), MAX_STYLE_CLASSES)
    return ""


def has_custom_style(layer: QgsVectorLayer) -> bool:
    """Vrai quand l'utilisateur a classé sa couche (gradué, catégories, règles)."""
    renderer = _renderer(layer)
    return renderer is not None and renderer.type() in CUSTOM_RENDERERS and not style_problem(layer)


def _hex(color) -> str:
    return color.name().upper()


def _millimetres(value: float, unit) -> float | None:
    """Longueur de symbole en pixels, si son unité est indépendante de l'échelle de la carte."""
    name = getattr(unit, "name", str(unit))
    factor = {"Millimeters": _PX_PER_MM, "RenderMillimeters": _PX_PER_MM, "Pixels": 1.0,
              "RenderPixels": 1.0, "Points": 96 / 72, "RenderPoints": 96 / 72}.get(name)
    return None if factor is None else value * factor


def _class_of(label: str, symbol: QgsSymbol, layer_opacity: float, points: bool) -> StyleClass:
    color = symbol.color()
    fill_opacity = color.alphaF() * symbol.opacity() * layer_opacity
    stroke, width = None, 0.5
    for k in range(symbol.symbolLayerCount()):
        part = symbol.symbolLayer(k)
        brush = getattr(part, "brushStyle", None)
        if k == 0 and brush is not None and brush() == Qt.BrushStyle.NoBrush:
            fill_opacity = 0.0
        pen = getattr(part, "strokeStyle", None)
        if pen is not None and pen() == Qt.PenStyle.NoPen:
            continue
        line = getattr(part, "strokeColor", None)
        candidate = line() if line is not None else None
        if stroke is not None or candidate is None or not candidate.isValid() or candidate.alpha() == 0:
            continue
        stroke = _hex(candidate)
        if hasattr(part, "strokeWidth") and hasattr(part, "strokeWidthUnit"):
            pixels = _millimetres(part.strokeWidth(), part.strokeWidthUnit())
            if pixels is not None:
                width = round(min(6.0, max(0.3, pixels)), 2)
    radius = None
    if points and hasattr(symbol, "size"):
        pixels = _millimetres(symbol.size(), symbol.sizeUnit())
        if pixels is not None:
            radius = round(min(40.0, max(2.0, pixels / 2)), 2)
    return StyleClass(label, _hex(color), round(fill_opacity, 3), stroke, width, radius)


def read_layer_style(layer: QgsVectorLayer) -> LayerStyle:
    """Classes du style et classe de chaque entité, dans l'ordre de lecture des attributs."""
    problem = style_problem(layer)
    if problem:
        raise StyleError(problem)
    renderer = _renderer(layer).clone()
    items = [i for i in renderer.legendSymbolItems() if i.symbol() is not None]
    points = layer.geometryType().name in ("Point", "PointGeometry")
    name = layer.name()
    classes = tuple(_class_of(item.label() or name, item.symbol(), layer.opacity(), points)
                    for item in items)
    checkable = renderer.legendSymbolItemsCheckable()
    rank = {item.ruleKey(): k for k, item in enumerate(items)
            if not checkable or renderer.legendSymbolItemChecked(item.ruleKey())}

    context = QgsRenderContext()
    context.expressionContext().appendScopes(
        QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    renderer.startRender(context, layer.fields())
    members = []
    try:
        for feature in layer.getFeatures():
            context.expressionContext().setFeature(feature)
            keys = renderer.legendKeysForFeature(feature, context)
            # plusieurs règles : la dernière est dessinée par-dessus les autres
            found = max((rank[k] for k in keys if k in rank), default=None)
            members.append(found)
    finally:
        renderer.stopRender(context)
    attribute = ""
    if hasattr(renderer, "classAttribute"):
        attribute = renderer.classAttribute()
    warnings = []
    missing = sum(m is None for m in members)
    if missing:
        warnings.append(tr("{0} entité(s) hors des classes du style, grisées").format(missing))
    title = f"{name} — {attribute}" if attribute else name
    ranges = ()
    if renderer.type() == "graduatedSymbol" and len(renderer.ranges()) == len(classes):
        ranges = tuple((r.lowerValue(), r.upperValue()) for r in renderer.ranges())
    return LayerStyle(title, classes, tuple(members), tuple(warnings), ranges)
