"""Lecture des diagrammes réglés dans une couche (propriétés « Diagrammes ») : type, champs, couleurs
et taille.

Repris : camembert, histogramme, barres empilées et diagramme texte, sur des champs de la couche. Les
attributs calculés par expression ne le sont pas. Avec une taille proportionnelle, la taille maximale est
reprise et la proportion est recalculée sur les champs représentés."""

from __future__ import annotations

from dataclasses import dataclass

from qgis.core import QgsVectorLayer

from ..core.i18n import tr
from ..core.thematic import MAX_PARTS, MAX_SIZE, MIN_SIZE, min_series
from .layer_style import _millimetres

KINDS = {"Pie": "pie", "Histogram": "bars", "Stacked": "stacked", "Text": "text"}


class DiagramError(ValueError):
    pass


@dataclass(frozen=True)
class LayerDiagram:
    template: str
    fields: tuple[str, ...]
    colors: tuple[str, ...]
    size: float | None  # diamètre ou hauteur maximale en pixels (None : valeur par défaut)
    fixed: bool  # tous les symboles de même taille


def has_diagram(layer: QgsVectorLayer) -> bool:
    renderer = layer.diagramRenderer()
    return renderer is not None and any(s.enabled for s in renderer.diagramSettings())


def _field(layer: QgsVectorLayer, expression: str) -> str:
    name = expression.strip()
    if len(name) > 1 and name.startswith('"') and name.endswith('"'):
        name = name[1:-1].replace('""', '"')
    if layer.fields().indexOf(name) < 0:
        raise DiagramError(tr("« {0} » n'est pas un champ de la couche (expression non reprise)").format(
                               expression))
    return name


def read_layer_diagram(layer: QgsVectorLayer) -> LayerDiagram:
    if not has_diagram(layer):
        raise DiagramError(tr("la couche n'a pas de diagramme"))
    renderer = layer.diagramRenderer()
    kind = renderer.diagram().diagramName()
    if kind not in KINDS:
        raise DiagramError(tr("type de diagramme non repris ({0})").format(kind))
    template = KINDS[kind]
    settings = renderer.diagramSettings()[0]
    fields = tuple(_field(layer, a) for a in settings.categoryAttributes)
    if not min_series(template) <= len(fields) <= MAX_PARTS:
        raise DiagramError(
            tr("le diagramme doit porter de {0} à {1} champs ({2} ici)").format(
                min_series(template),
                MAX_PARTS,
                len(fields))
        )
    colors = tuple(c.name().upper() for c in settings.categoryColors)
    fixed = renderer.rendererName() != "LinearlyInterpolated"
    size = settings.size if fixed else renderer.upperSize()
    # le camembert se mesure par son diamètre, les barres par leur hauteur
    pixels = _millimetres(size.height() if template != "pie" else size.width(), settings.sizeType)
    if pixels is not None:
        pixels = round(min(MAX_SIZE, max(MIN_SIZE, pixels)), 1)
    return LayerDiagram(template, fields, colors, pixels, fixed and template in ("pie", "stacked"))


def diagram_problem(layer: QgsVectorLayer) -> str:
    """Pourquoi le diagramme de cette couche ne peut pas être repris ; chaîne vide s'il peut l'être."""
    try:
        read_layer_diagram(layer)
    except DiagramError as error:
        return str(error)
    return ""
