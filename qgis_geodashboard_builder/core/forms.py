"""Forme à proposer pour un graphique, d'après ses données (propositions automatiques).

Prudence voulue : un camembert n'est proposé que si les valeurs forment visiblement un tout (parts qui
font 100, ou effectifs dont la somme est un total connu), jamais pour une liste partielle (« les dix
premiers ») ; une courbe que pour des années ; un diagramme de flux que pour des colonnes d'origine et de
destination. Sinon des barres.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Sequence

PIE_MAX = 6                 # au-delà, les parts d'un camembert ne se lisent plus
LINE_MIN = 4                # années à partir desquelles une évolution se dessine en courbe
_YEAR = re.compile(r"\s*(?:19|20)\d\d(?:\.0)?\s*")
_YEAR_WORDS = ("an", "ans", "annee", "annees", "year", "years", "millesime")
_ORIGIN = ("origine", "origin", "orig", "depart", "provenance", "from", "emetteur")
_DESTINATION = ("destination", "dest", "arrivee", "arrival", "to", "cible", "target", "recepteur")


def is_years(labels: Sequence[object]) -> bool:
    """Des années toutes différentes, assez nombreuses pour une courbe."""
    texts = [str(x) for x in labels]
    return len(texts) >= LINE_MIN and len(set(texts)) == len(texts) and all(map(_YEAR.fullmatch, texts))


def is_year_column(name: str, values: Sequence[object]) -> bool:
    """Une colonne d'années : son nom le dit et ses valeurs en sont (au moins quatre différentes). Le nom est
    exigé pour ne pas prendre pour des années des effectifs qui tomberaient entre 1900 et 2099."""
    present = [v for v in values if v is not None]
    return bool(_words(name) & set(_YEAR_WORDS)) and is_years(list(dict.fromkeys(map(str, present))))


def is_whole(values: Sequence[float | None], percent: bool = False, totals: Sequence[float] = ()) -> bool:
    """Les valeurs sont-elles les parts d'un tout, peu nombreuses et toutes présentes ?"""
    if not 2 <= len(values) <= PIE_MAX or any(v is None or v < 0 for v in values):
        return False
    total = math.fsum(values)
    if total <= 0:
        return False
    if percent:
        return abs(total - 100) <= 1
    return any(t and abs(total - t) <= 0.005 * abs(t) for t in totals)


def display_for(labels: Sequence[object], values: Sequence[float | None], percent: bool = False,
                totals: Sequence[float] = ()) -> str:
    """Affichage proposé pour une série : « line », « pie » ou « bars »."""
    if is_years(labels):
        return "line"
    return "pie" if is_whole(values, percent, totals) else "bars"


def _words(name: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return set(re.split(r"[^a-z]+", plain))


def flow_fields(names: Sequence[str]) -> tuple[str, str] | None:
    """Colonnes d'origine et de destination d'une table de flux, reconnues à leur nom."""
    origin = next((n for n in names if _words(n) & set(_ORIGIN)), None)
    destination = next((n for n in names if n != origin and _words(n) & set(_DESTINATION)), None)
    return (origin, destination) if origin and destination else None
