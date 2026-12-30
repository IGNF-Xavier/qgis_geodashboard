"""Présentation commune à l'éditeur natif et à la page HTML (même règles que `web/app.js`).

Couleur et rayon d'une entité sur la carte, format des nombres, lignes d'une table jointe concernées
par la sélection ou le filtre. Le navigateur applique les mêmes règles en JavaScript.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from .i18n import language
from .model import Dashboard


def _valid(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def color_of(block: Mapping, i: int) -> str:
    """Couleur de remplissage de l'entité `i` selon le bloc carte de l'export."""
    value = block["values"][i]
    if value is None:
        return block["noData"]
    if block["template"] == "proportional_symbols":
        return block["colors"][0]
    if block["template"] in ("qgis", "bivariate"):
        return block["colors"][value]
    if block["template"] == "categorical":
        categories = block["categories"]
        return block["colors"][categories.index(value)] if value in categories else block["noData"]
    for k, (low, high) in enumerate(block["ranges"]):
        if low <= value <= high:
            return block["colors"][k]
    return block["noData"]


def radius_of(block: Mapping, i: int) -> float:
    """Rayon (px) d'un symbole proportionnel ; 0 : pas de symbole."""
    value = block["values"][i]
    if not _valid(value) or value <= 0 or not block.get("maxValue"):
        return 0.0
    return max(2.0, block["maxRadius"] * (value / block["maxValue"]) ** block.get("exponent", 0.5))


def format_number(value: object, unit: str | None = None, decimals: int | None = None) -> str:
    """Nombre dans la langue courante : en français, espace fine insécable pour les milliers et virgule
    décimale ; en anglais, virgule pour les milliers et point décimal."""
    if value is None:
        return "—"
    if not _valid(value):
        return str(value)
    digits = 1 if decimals is None else decimals
    text = f"{value:,.{digits}f}"
    if decimals is None and "." in text:
        text = text.rstrip("0").rstrip(".")
    if language() == "fr":
        text = text.replace(",", " ").replace(".", ",")
    if text in ("-0", "-0,0", "-0.0"):
        text = text[1:]
    return f"{text} {unit}" if unit else text


def join_key(value: object) -> str:
    """Une clé de jointure écrite comme dans la page exportée : 1.0 et 1 se rejoignent."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def rows_for(dashboard: Dashboard, dataset: str | None, main_rows: Sequence[int], main_count: int,
             main_columns: Mapping[str, Sequence], table_columns: Mapping[str, Sequence],
             selected: bool = False) -> list[int]:
    """Lignes d'une table complémentaire concernées : par la jointure si la couche est restreinte."""
    main = dashboard.sources[0].id if dashboard.sources else None
    if not dataset or dataset == main:
        return list(main_rows)
    count = len(next(iter(table_columns.values()))) if table_columns else 0
    source = next((s for s in dashboard.sources if s.id == dataset), None)
    every = list(range(count))
    if source is None or not source.join_field or (not selected and len(main_rows) == main_count):
        return every
    keys = {join_key(main_columns[source.join_to][i]) for i in main_rows
            if main_columns[source.join_to][i] is not None}
    column = table_columns[source.join_field]
    return [r for r in every if column[r] is not None and join_key(column[r]) in keys]
