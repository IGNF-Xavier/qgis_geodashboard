"""Bloc « carte » des représentations à symboles et des aplats bivariés (voir `core/thematic.py`)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from ..core import palettes
from ..core.classification import ClassificationResult, assign_class, class_counts
from ..core.i18n import colon, tr
from ..core.indicators import row_values
from ..core.model import Dashboard, Indicator
from ..core.seq import zip_strict
from ..core.thematic import (
    BAR_HEIGHT,
    BIVARIATE_COLORS,
    CARTOGRAM_TEMPLATES,
    FIXED_RADIUS,
    FLANNERY_EXPONENT,
    MAX_DOTS,
    MAX_PARTS,
    MAX_RADIUS,
    PIE_RADIUS,
    SERIES_TEMPLATES,
    SIZE_COLOR,
    min_series,
    nice_value,
)

SECOND = "map:color"             # clé de la classification de la seconde variable
BASE_FILL = "#F4F6F8"


class ThematicError(ValueError):
    pass


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def measure(columns: Mapping[str, Sequence], name: str, denominator: str | None) -> list[float | None]:
    if name not in columns or (denominator and denominator not in columns):
        raise ThematicError(tr("champ absent : {0}").format(
                                name if name not in columns else denominator))
    if denominator:
        return row_values(Indicator("m", "", "ratio", numerator=name, denominator=denominator), columns)
    return [_number(v) for v in columns[name]]


def _label(name: str, denominator: str | None) -> str:
    return f"{name} / {denominator}" if denominator else name


def primary(dashboard: Dashboard, columns: Mapping[str, Sequence]) -> list[float | None]:
    """Valeur principale : taille des cercles, points, ou première variable des aplats bivariés."""
    spec = dashboard.map
    if spec.indicator:
        indicator = next((i for i in dashboard.indicators if i.id == spec.indicator), None)
        if indicator is None:
            raise ThematicError(tr("indicateur de carte inconnu : {0}").format(spec.indicator))
        return row_values(indicator, columns)
    if not spec.field:
        raise ThematicError(tr("la carte n'a pas de variable"))
    return measure(columns, spec.field, None)


def needs(dashboard: Dashboard, columns: Mapping[str, Sequence]) -> dict[str, tuple[list, int]]:
    """Valeurs à classer : {clé: (valeurs, nombre de classes imposé, 0 si libre)}."""
    spec = dashboard.map
    if spec.template in SIZE_COLOR:
        return {"map": (measure(columns, spec.color, spec.color_denominator), 0)}
    if spec.template == "bivariate":
        return {"map": (primary(dashboard, columns), 3),
                SECOND: (measure(columns, spec.color, spec.color_denominator), 3)}
    return {}


def thematic_block(dashboard: Dashboard, columns: Mapping[str, Sequence],
                   results: Mapping[str, ClassificationResult]) -> dict:
    spec = dashboard.map
    template = spec.template
    block: dict = {"template": template, "noData": palettes.NO_DATA, "baseFill": BASE_FILL}
    if template in SERIES_TEMPLATES:
        names = [n for n in spec.series or [] if n][:MAX_PARTS]
        if len(names) < min_series(template):
            raise ThematicError(tr("au moins deux champs sont nécessaires") if min_series(template) > 1
                                else tr("au moins un champ est nécessaire"))
        series = [measure(columns, n, None) for n in names]
        parts, totals = [], []
        for row in zip_strict(*series):
            values = [v if v is not None and v > 0 else 0.0 for v in row]
            parts.append(values if any(values) else None)
            totals.append(math.fsum(values))
        colors = list(spec.series_colors or [])[:len(names)]
        colors += palettes.colors("qualitative", len(names))[len(colors):]
        size = spec.symbol_size
        title = {"pie": tr("Répartition"), "stacked": tr("Répartition"), "bars": tr("Comparaison"),
                 "text": tr("Valeurs")}
        block.update(series=names, colors=colors, parts=parts, totals=totals,
                     maxTotal=max(totals, default=0),
                     maxPart=max((v for p in parts if p for v in p), default=0),
                     fixed=bool(spec.fixed_size), radius=size / 2 if size else PIE_RADIUS,
                     fixedRadius=size / 2 if size else FIXED_RADIUS, height=size or BAR_HEIGHT,
                     label=f"{title[template]}{colon()}" + ", ".join(names))
        return block
    values = primary(dashboard, columns)
    name = spec.field
    if spec.indicator:
        name = next(i.label for i in dashboard.indicators if i.id == spec.indicator)
    if template == "dots":
        total = math.fsum(v for v in values if v is not None and v > 0)
        each = spec.dot_value or nice_value(total)
        dots = [round(v / each) if v is not None and v > 0 else 0 for v in values]
        if sum(dots) > MAX_DOTS:
            raise ThematicError(tr("{0} points : au plus {1} ; augmentez la valeur d'un point").format(
                                    sum(dots),
                                    MAX_DOTS))
        block.update(label=name, dotValue=each, dots=dots, color="#14365C")
        return block
    second = measure(columns, spec.color, spec.color_denominator)
    second_label = _label(spec.color, spec.color_denominator)
    first = results.get("map")
    if first is None:
        raise ThematicError(tr("aucune valeur à classer"))
    if template in CARTOGRAM_TEMPLATES:      # aplats sur les formes déformées : couleur = seconde variable
        shape = tr("des cercles") if template == "dorling" else tr("des territoires")
        block.update(label=tr("{0} (surface) et {1} (couleur)").format(name, second_label), sizeLabel=name,
                     colorLabel=second_label, values=second, sizeValues=values,
                     note=tr("Surface {0} proportionnelle à : {1}").format(shape, name),
                     ranges=[list(r) for r in first.ranges], counts=class_counts(first.ranges, second),
                     colors=palettes.colors(spec.palette or "sequential", len(first.ranges)))
        return block
    if template == "colored_symbols":
        present = [v for v in values if v is not None and v > 0]
        block.update(label=tr("{0} (taille) et {1} (couleur)").format(name, second_label), sizeLabel=name,
                     colorLabel=second_label, values=values, colorValues=second,
                     maxValue=max(present, default=0), maxRadius=MAX_RADIUS,
                     exponent=FLANNERY_EXPONENT if spec.flannery else 0.5,
                     ranges=[list(r) for r in first.ranges], counts=class_counts(first.ranges, second),
                     colors=palettes.colors(spec.palette or "sequential", len(first.ranges)))
        return block
    other = results.get(SECOND)
    if other is None:
        raise ThematicError(tr("aucune valeur à classer pour {0}").format(second_label))
    members = []
    for a, b in zip_strict(values, second):
        x, y = assign_class(first.ranges, a), assign_class(other.ranges, b)
        members.append(None if x is None or y is None else 3 * min(y, 2) + min(x, 2))
    block.update(label=f"{name} × {second_label}", values=members, colors=list(BIVARIATE_COLORS),
                 xLabel=name, yLabel=second_label, xRanges=[list(r) for r in first.ranges],
                 yRanges=[list(r) for r in other.ranges], missing=sum(m is None for m in members))
    return block
