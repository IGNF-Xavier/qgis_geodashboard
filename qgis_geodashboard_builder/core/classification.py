"""Attribution d'une classe à une valeur, selon la règle du rendu gradué de QGIS.

Établie par le prototype P3 (QGIS 3.44 et 4.4) : la valeur reçoit la **première**
classe telle que `bas <= valeur <= haut`. Une valeur égale à une borne commune va donc
dans la classe inférieure. Les bornes sont calculées par QGIS, jamais ici.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .i18n import tr

Range = tuple[float, float]


class ClassificationError(ValueError):
    pass


def validate_ranges(ranges: Sequence[Range]) -> list[Range]:
    """Contrôle les bornes reçues de QGIS (NaN, infini, ordre) et les normalise."""
    if not ranges:
        raise ClassificationError(tr("aucune classe calculée"))
    checked: list[Range] = []
    for index, (low, high) in enumerate(ranges):
        if not (math.isfinite(low) and math.isfinite(high)):
            raise ClassificationError(tr("bornes non finies pour la classe {0}").format(index))
        if low > high:
            raise ClassificationError(tr("classe {0} : borne basse supérieure à la borne haute").format(
                                          index))
        checked.append((float(low), float(high)))
    return checked


def non_null(values: Iterable[float | None]) -> list[float]:
    """Valeurs à fournir à QGIS : QGIS compte les NULL comme des zéros (quantiles, Jenks)."""
    return [v for v in values if v is not None and not math.isnan(v)]


def assign_class(ranges: Sequence[Range], value: float | None) -> int | None:
    """Indice de classe, ou None si la valeur est absente ou hors de toute classe."""
    if value is None or math.isnan(value):
        return None
    for index, (low, high) in enumerate(ranges):
        if low <= value <= high:
            return index
    return None


def class_counts(ranges: Sequence[Range], values: Iterable[float | None]) -> list[int]:
    """Effectif par classe ; le dernier élément compte les valeurs « sans donnée »."""
    counts = [0] * (len(ranges) + 1)
    for value in values:
        index = assign_class(ranges, value)
        counts[len(ranges) if index is None else index] += 1
    return counts


@dataclass(frozen=True)
class ClassificationResult:
    """Classes retenues, effectif par classe (dernier élément : sans donnée), avertissements."""

    method: str
    requested: int
    ranges: list[Range]
    counts: list[int]
    warnings: tuple[str, ...] = ()


def describe_ranges(ranges: Sequence[Range], counts: Sequence[int], requested: int | None) -> tuple[str, ...]:
    """Particularités constatées sur QGIS (prototype P3) à signaler à l'utilisateur."""
    warnings = []
    if requested is not None and len(ranges) < requested:
        warnings.append(tr("{0} classes calculées sur {1} demandées").format(len(ranges), requested))
    empty = [str(i + 1) for i, count in enumerate(counts[:-1]) if count == 0]
    if empty:
        warnings.append(tr("classe(s) vide(s) : {0}").format(', '.join(empty)))
    if any(low == high for low, high in ranges):
        warnings.append(tr("classe(s) de largeur nulle : valeurs trop répétées ou trop peu nombreuses"))
    if counts and counts[-1]:
        warnings.append(tr("{0} entité(s) sans donnée, affichées dans une classe à part").format(
                            counts[-1]))
    return tuple(warnings)
