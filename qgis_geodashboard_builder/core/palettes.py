"""Palettes de couleurs, choisies pour rester lisibles par les personnes daltoniennes.

- séquentielle : viridis (9 repères), perceptuellement uniforme ;
- divergente : bleu et vermillon d'Okabe et Ito autour d'un gris clair ;
- qualitative : les huit couleurs d'Okabe et Ito, puis quatre variantes.

Au-delà de huit modalités, la palette qualitative distingue moins bien : c'est signalé
par les règles cartographiques.
"""

from __future__ import annotations

from .i18n import tr
from .model import PALETTES
from .seq import zip_strict

NO_DATA = "#BDBDBD"

_VIRIDIS = ["#440154", "#472D7B", "#3B528B", "#2C728E", "#21908C", "#27AD81", "#5DC863",
            "#AADC32", "#FDE725"]
_DIVERGING = ["#0072B2", "#F7F7F7", "#D55E00"]
_QUALITATIVE = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7",
                "#999999", "#7A5C00", "#2F6F8F", "#005F46", "#8C3A00"]
MAX_QUALITATIVE = len(_QUALITATIVE)
MAX_CLEAR_QUALITATIVE = 8


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _interpolate(stops: list[str], count: int) -> list[str]:
    if count == 1:
        return [stops[len(stops) // 2]]
    result = []
    for i in range(count):
        position = i / (count - 1) * (len(stops) - 1)
        low = min(int(position), len(stops) - 2)
        share = position - low
        a, b = _rgb(stops[low]), _rgb(stops[low + 1])
        result.append("#{:02X}{:02X}{:02X}".format(
            *(round(x + (y - x) * share) for x, y in zip_strict(a, b))))
    return result


def colors(kind: str, count: int) -> list[str]:
    """`count` couleurs de la palette `kind` (sequential, diverging ou qualitative)."""
    if kind not in PALETTES:
        raise ValueError(tr("palette inconnue : {0}").format(kind))
    if count < 1:
        raise ValueError(tr("au moins une couleur est demandée"))
    if kind == "qualitative":
        if count > MAX_QUALITATIVE:
            raise ValueError(tr("la palette qualitative ne compte que {0} couleurs").format(
                                 MAX_QUALITATIVE))
        return _QUALITATIVE[:count]
    return _interpolate(_VIRIDIS if kind == "sequential" else _DIVERGING, count)
