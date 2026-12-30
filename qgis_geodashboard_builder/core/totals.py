"""Totaux et sous-totaux : les repérer pour ne pas les mélanger avec leurs composantes.

Deux indices : le nom (« Total », « Ensemble », « Sous-total »…) et les valeurs (un champ égal à la somme
d'autres champs sur presque toutes les lignes). Rien n'est retiré d'office : l'éditeur signale, l'utilisateur
décide.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from itertools import combinations

from .seq import zip_strict

# mêmes mots dans web/app.js (isTotalLabel)
_TOTAL = re.compile(r"^(?:(?:grand|sous|sub)[ -]?)?(?:total|totale|totaux|totals)\b"
                    r"|\b(?:total|totale|totaux)$|^(?:ensemble|all|overall)$|\bensemble\)")
MAX_PAIR_FIELDS = 40          # au-delà, les paires ne sont plus toutes essayées
MAX_RUN = 12
MIN_ROWS = 3
TOLERANCE = 0.005


def _plain(text: object) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).lower()
                    .replace("_", " ").split())


def is_total_label(text: object) -> bool:
    """« Total », « Sous-total », « Population totale », « Ensemble » ; pas « Totalement » ni « All ages »."""
    return text is not None and bool(_TOTAL.search(_plain(text)))


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_sum(total: Sequence, parts: Sequence[Sequence]) -> bool:
    good = bad = nonzero = 0
    for row in zip_strict(total, *parts):
        if not all(_number(v) for v in row):
            continue
        expected, found = math.fsum(row[1:]), row[0]
        if abs(found - expected) <= max(abs(found) * TOLERANCE, 0.5 if float(found).is_integer() else 1e-9):
            good += 1
            nonzero += sum(1 for v in row[1:] if v) >= 2
        else:
            bad += 1
            if bad > 1 and bad > 0.02 * (good + bad):
                return False
    return nonzero >= MIN_ROWS and bad <= 0.02 * (good + bad)


def total_fields(columns: Mapping[str, Sequence], names: Sequence[str]) -> dict[str, list[str]]:
    """Champ total → ses composantes, d'après les valeurs : suite de champs voisins, sinon deux champs."""
    names = [n for n in names if n in columns]
    found: dict[str, list[str]] = {}
    order = sorted(names, key=lambda n: not is_total_label(n))
    for total in order:
        at = names.index(total)
        runs = [names[at + 1:at + 1 + size] for size in range(MAX_RUN, 2, -1)]
        runs += [names[max(0, at - size):at] for size in range(MAX_RUN, 2, -1)]
        parts = next((r for r in runs if len(r) >= 3 and not any(x in found for x in r)
                      and _is_sum(columns[total], [columns[n] for n in r])), None)
        if parts is None and len(names) <= MAX_PAIR_FIELDS:
            others = [n for n in names if n != total and n not in found]
            parts = next((list(p) for p in combinations(others, 2)
                          if _is_sum(columns[total], [columns[p[0]], columns[p[1]]])), None)
        if parts and not any(total in v for v in found.values()):
            found[total] = list(parts)
    return found


def chart_mix(options: Mapping, totals: Mapping[str, Sequence[str]],
              labels: Mapping[str, str] | None = None) -> list[str]:
    """Champs « total » montrés dans un graphique avec leurs composantes."""
    shown = [s.get("field") for s in options.get("series") or [] if isinstance(s, Mapping)]
    shown = [s for s in shown if isinstance(s, str)]
    if len(shown) < 2:
        return []
    labels = labels or {}
    mixed = [t for t in shown if set(totals.get(t, ())) & set(shown)]
    by_name = [t for t in shown if is_total_label(labels.get(t) or t)]
    if len(by_name) < len(shown):               # une série de totaux entre eux se compare très bien
        mixed += [t for t in by_name if t not in mixed]
    return mixed


def total_rows(columns: Mapping[str, Sequence], category: str | None) -> list[str]:
    """Modalités « Total » d'un champ de catégorie."""
    if not category or category not in columns:
        return []
    seen = dict.fromkeys(str(v) for v in columns[category] if v is not None)   # peu de modalités
    return [value for value in seen if is_total_label(value)]
