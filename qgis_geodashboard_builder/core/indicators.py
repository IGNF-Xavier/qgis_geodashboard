"""Calcul des indicateurs sur des colonnes, avec un filtre éventuel."""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from .i18n import tr
from .model import Indicator
from .seq import zip_strict


@dataclass(frozen=True)
class IndicatorResult:
    value: float | None
    used: int                                  # lignes entrées dans le calcul
    skipped: int                               # lignes écartées (manquantes, dénominateur nul)
    warnings: tuple[str, ...] = field(default=())


def _valid(value: object) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def compute(indicator: Indicator, columns: Mapping[str, Sequence[object]],
            mask: Sequence[bool] | None = None) -> IndicatorResult:
    """Évalue un indicateur. `mask` limite le calcul aux lignes vraies (filtre, sélection)."""
    size = len(next(iter(columns.values()))) if columns else 0
    if mask is not None and len(mask) != size:
        raise ValueError(tr("le masque n'a pas la longueur des colonnes"))
    rows = [i for i in range(size) if mask is None or mask[i]]

    if indicator.type == "count":
        return IndicatorResult(float(len(rows)), len(rows), 0)
    if indicator.type == "ratio":
        return _ratio(indicator, columns, rows)

    column = columns[indicator.field]
    values = [column[i] for i in rows if _valid(column[i])]
    skipped = len(rows) - len(values)
    if not values:
        return IndicatorResult(None, 0, skipped, (tr("aucune valeur utilisable"),))
    functions = {"sum": math.fsum, "mean": statistics.fmean, "median": statistics.median,
                 "min": min, "max": max}
    return IndicatorResult(float(functions[indicator.type](values)), len(values), skipped)


def _ratio(indicator: Indicator, columns: Mapping[str, Sequence[object]],
           rows: list[int]) -> IndicatorResult:
    """Somme du numérateur sur somme du dénominateur, jamais moyenne de taux."""
    numerator, denominator = columns[indicator.numerator], columns[indicator.denominator]
    used = [i for i in rows if _valid(numerator[i]) and _valid(denominator[i])]
    skipped = len(rows) - len(used)
    total = math.fsum(denominator[i] for i in used)
    if not used or total == 0:
        return IndicatorResult(None, len(used), skipped, (tr("dénominateur nul ou absent"),))
    return IndicatorResult(math.fsum(numerator[i] for i in used) / total, len(used), skipped)


def previous_of(indicator: Indicator) -> Indicator | None:
    """Le même calcul sur la période antérieure ; None quand la carte ne compare rien."""
    if not indicator.previous or indicator.type == "count":
        return None
    if indicator.type == "ratio":
        return replace(indicator, numerator=indicator.previous, previous=None,
                       denominator=indicator.previous_denominator or indicator.denominator)
    return replace(indicator, field=indicator.previous, previous=None)


def evolution(indicator: Indicator, columns: Mapping[str, Sequence[object]],
              mask: Sequence[bool] | None = None, points: bool = False) -> float | None:
    """Écart avec la période antérieure, en % ou en points (taux). Calculé sur les seules lignes renseignées
    aux deux périodes, pour ne pas comparer des ensembles différents."""
    before = previous_of(indicator)
    if before is None:
        return None
    names = [n for i in (indicator, before)
             for n in ((i.numerator, i.denominator) if i.type == "ratio" else (i.field,))]
    size = len(next(iter(columns.values()))) if columns else 0
    both = [(mask is None or mask[k]) and all(_valid(columns[n][k]) for n in names) for k in range(size)]
    now, then = compute(indicator, columns, both).value, compute(before, columns, both).value
    if now is None or then is None:
        return None
    if points:
        return now - then
    return (now - then) / abs(then) * 100 if then else None


def row_values(indicator: Indicator, columns: Mapping[str, Sequence[object]]) -> list[float | None]:
    """Valeur de l'indicateur pour chaque ligne (pour colorer une carte). None si inutilisable."""
    if indicator.type == "count":
        raise ValueError(tr("un indicateur « nombre » n'a pas de valeur par entité"))
    if indicator.type == "ratio":
        numerator, denominator = columns[indicator.numerator], columns[indicator.denominator]
        return [
            n / d if _valid(n) and _valid(d) and d != 0 else None
            for n, d in zip_strict(numerator, denominator)
        ]
    return [float(v) if _valid(v) else None for v in columns[indicator.field]]
