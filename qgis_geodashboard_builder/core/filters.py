"""Filtres de la page : listes à cocher (avec effectifs) et intervalles pour les champs numériques.

Mêmes règles que `web/app.js` : un champ numérique de plus de 12 valeurs distinctes devient un
intervalle ; sinon une liste. Une liste sans case cochée ne filtre rien. Les effectifs d'une liste
tiennent compte des autres filtres, pas du sien. Un champ de dates (objets date ou textes ISO)
devient une plage de dates, comparées au jour près.
"""

from __future__ import annotations

import datetime
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

NULL_KEY = "\u0000vide"
MAX_LIST = 12


def _valid(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def key_of(value: object) -> str:
    """Clé d'une valeur, comme `String(v)` en JavaScript (3.0 → « 3 »)."""
    if value is None:
        return NULL_KEY
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def label_of(key: str) -> str:
    return "(vide)" if key == NULL_KEY else key


@dataclass
class Filter:
    name: str
    column: Sequence
    kind: str                                   # list | range | dates
    keys: list[str] = field(default_factory=list)
    chosen: set[str] = field(default_factory=set)
    minimum: float = 0.0
    maximum: float = 0.0
    low: float = 0.0
    high: float = 0.0
    integer: bool = False
    first: str = ""                             # dates : jour AAAA-MM-JJ le plus ancien, le plus récent
    last: str = ""
    start: str = ""
    end: str = ""

    @property
    def active(self) -> bool:
        if self.kind == "dates":
            return self.start > self.first or self.end < self.last
        if self.kind == "range":
            return self.low > self.minimum or self.high < self.maximum
        return bool(self.chosen)

    def passes(self, i: int) -> bool:
        value = self.column[i]
        if self.kind == "dates":
            day = day_of(value)
            return not self.active or (day is not None and self.start <= day <= self.end)
        if self.kind == "range":
            return not self.active or (_valid(value) and self.low <= value <= self.high)
        return not self.chosen or key_of(value) in self.chosen

    def reset(self) -> None:
        self.chosen = set()
        self.low, self.high = self.minimum, self.maximum
        self.start, self.end = self.first, self.last


_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def day_of(value: object) -> str | None:
    """Jour AAAA-MM-JJ d'une date (objet ou texte ISO), sinon None."""
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()[:10]
    if isinstance(value, str) and _DAY.match(value):
        return value[:10]
    return None


def build_filter(name: str, column: Sequence) -> Filter:
    keys = list(dict.fromkeys(key_of(v) for v in column))
    present = [v for v in column if v is not None]
    days = [day_of(v) for v in present]
    if present and all(days) and len(set(days)) > 1:            # filtre temporel : plage de dates
        first, last = min(days), max(days)
        return Filter(name, column, "dates", first=first, last=last, start=first, end=last)
    numeric = all(_valid(v) for v in present)
    if numeric and present and len(keys) > MAX_LIST and max(present) > min(present):
        low, high = float(min(present)), float(max(present))
        return Filter(name, column, "range", minimum=low, maximum=high, low=low, high=high,
                      integer=all(float(v).is_integer() for v in present))

    def order(key: str):
        if key == NULL_KEY:
            return (2, 0.0, "")
        return (0, float(key), "") if numeric else (1, 0.0, key.casefold())

    return Filter(name, column, "list", sorted(keys, key=order))


def build_filters(names: Sequence[str], columns: Mapping[str, Sequence]) -> list[Filter]:
    """Un champ sans aucune valeur ne donne pas de filtre : il n'y aurait rien à choisir."""
    return [build_filter(n, columns[n]) for n in names
            if n in columns and any(v is not None for v in columns[n])]


def visible(filters: Sequence[Filter], count: int, skip: Filter | None = None) -> list[bool]:
    """Lignes retenues par tous les filtres (sauf `skip`)."""
    active = [f for f in filters if f is not skip and f.active]
    return [all(f.passes(i) for f in active) for i in range(count)]


def counts(target: Filter, filters: Sequence[Filter], count: int) -> dict[str, int]:
    """Effectifs de chaque valeur d'une liste, les autres filtres appliqués."""
    out: dict[str, int] = {}
    for i, on in enumerate(visible(filters, count, skip=target)):
        if on:
            key = key_of(target.column[i])
            out[key] = out.get(key, 0) + 1
    return out
