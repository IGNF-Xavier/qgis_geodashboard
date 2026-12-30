"""Champs calculés de la couche principale : une expression QGIS, ou le total d'une table liée (1-N).

Ce module ne connaît pas QGIS : ce qui les évalue sur les couches est dans `qgis_io/computed.py`."""

from __future__ import annotations

import math
from collections.abc import Iterable

from .i18n import tr
from .model import Computed

OPERATIONS = {"count": tr("Nombre de lignes"), "sum": tr("Somme"), "mean": tr("Moyenne"),
              "min": tr("Minimum"), "max": tr("Maximum")}
MAX_COMPUTED = 30
MAX_NAME = 60


def is_total(spec: Computed) -> bool:
    return bool(spec.layer)


def describe(spec: Computed) -> str:
    """Ce que calcule un champ, en une ligne."""
    if not is_total(spec):
        return spec.expression
    what = OPERATIONS.get(spec.operation, spec.operation)
    if spec.operation != "count":
        what += f" ({spec.field})"
    return tr("{0} de « {1} », où {2} = {3}").format(what, spec.layer, spec.key, spec.match)


def aggregate(rows: Iterable[tuple[str | None, object]], operation: str) -> tuple[dict[str, object], object]:
    """`rows` : (clé de jointure, valeur) des lignes de la table liée. Retourne le total par clé, et celui
    d'une entité qui n'a aucune ligne : zéro pour un nombre ou une somme, rien pour les autres."""
    grouped: dict[str, list] = {}
    for key, value in rows:
        if key is None:
            continue
        values = grouped.setdefault(key, [])
        if operation == "count":
            values.append(1)
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            values.append(value)
    reduce = {"count": len, "sum": sum, "mean": lambda v: sum(v) / len(v), "min": min, "max": max}[operation]
    totals = {key: reduce(values) if values else None for key, values in grouped.items()}
    return totals, 0 if operation in ("count", "sum") else None
