"""Représentations cartographiques à symboles et aplats bivariés : constantes et calculs communs à
l'export et au canevas de l'éditeur (Python pur).

- `colored_symbols` : cercles proportionnels à une valeur, colorés par les classes d'une autre ;
- `pie`, `bars`     : camemberts (proportionnels au total ou de taille fixe) ou barres par entité ;
- `stacked`, `text` : barres empilées, ou diagramme texte (les valeurs écrites sur la carte) ;
- `dots`            : densité de points, un point pour `dot_value` unités ;
- `bivariate`       : aplats croisant deux variables en trois classes chacune (neuf couleurs)."""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from .i18n import tr
from .seq import zip_strict

THEMATIC_TEMPLATES = ("colored_symbols", "pie", "bars", "stacked", "text", "dots", "bivariate",
                      "dorling", "cartogram")
CARTOGRAM_TEMPLATES = ("dorling", "cartogram")    # géométries remplacées à l'export
# une variable pour la taille, une seconde pour la couleur
SIZE_COLOR = ("colored_symbols", *CARTOGRAM_TEMPLATES)
SERIES_TEMPLATES = ("pie", "bars", "stacked", "text")   # plusieurs champs par entité
ANCHORED = ("colored_symbols", *SERIES_TEMPLATES)      # un symbole posé à un point de l'entité
THEMATIC_LABELS = {"dorling": tr("Cercles de Dorling"), "cartogram": tr("Anamorphose contiguë"),
                   "colored_symbols": tr("Cercles proportionnels colorés par un taux"), "pie": tr(
                                        "Camemberts"),
                   "bars": tr("Barres sur la carte"), "stacked": tr("Barres empilées sur la carte"),
                   "text": tr("Diagramme texte"), "dots": tr("Densité de points"),
                   "bivariate": tr("Aplats bivariés (deux variables)")}
MAX_PARTS = 8
MAX_DOTS = 20000
TARGET_DOTS = 2000
MAX_RADIUS = 28
# compensation de Flannery : le rayon croît un peu plus vite que la racine carrée, car l'œil
# sous-estime la surface des grands cercles
FLANNERY_EXPONENT = 0.5716
CIRCLE_TEMPLATES = ("proportional_symbols", "colored_symbols")
PIE_RADIUS, FIXED_RADIUS = 24, 12
BAR_WIDTH, BAR_HEIGHT = 6, 40
STACK_WIDTH = 12
TEXT_WIDTH, TEXT_LINE = 44, 12
MIN_SIZE, MAX_SIZE = 8, 160           # taille d'un symbole reprise d'une couche, en pixels


def min_series(template: str) -> int:
    return 1 if template == "text" else 2
# trois classes par variable : indice = 3 × classe verticale + classe horizontale (J. Stevens)
BIVARIATE_COLORS = ("#E8E8E8", "#ACE4E4", "#5AC8C8", "#DFB0D6", "#A5ADD3", "#5698B9",
                    "#BE64AC", "#8C62AA", "#3B4994")


def nice_value(total: float, target: int = TARGET_DOTS) -> float:
    """Valeur d'un point « ronde » (1, 2 ou 5 × 10^k) donnant au plus `target` points environ."""
    if total <= 0:
        return 1.0
    raw = total / target
    power = 10 ** math.floor(math.log10(raw))
    for step in (1, 2, 5, 10):
        if step * power >= raw:
            return float(max(step * power, 1e-9))
    return float(10 * power)


def scatter_points(count: int, bounds: tuple[float, float, float, float],
                   contains: Callable[[float, float], bool], seed: int) -> list[tuple[float, float]]:
    """`count` points tirés dans une surface, toujours les mêmes pour une même graine."""
    x0, y0, x1, y1 = bounds
    generator = random.Random(seed)
    points: list[tuple[float, float]] = []
    for _ in range(count * 30):                       # surfaces très allongées : on abandonne
        if len(points) >= count:
            break
        x, y = generator.uniform(x0, x1), generator.uniform(y0, y1)
        if contains(x, y):
            points.append((x, y))
    return points


def inside_rings(rings: list, x: float, y: float) -> bool:
    """Règle pair-impair sur les anneaux d'un polygone (extérieur et trous)."""
    inside = False
    for ring in rings:
        j = len(ring) - 1
        for i in range(len(ring)):
            xi, yi = ring[i][0], ring[i][1]
            xj, yj = ring[j][0], ring[j][1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
    return inside


def geometry_points(geometry: dict | None, count: int, seed: int) -> list[list[float]]:
    """Points dans une géométrie GeoJSON surfacique, répartis entre ses parties selon leur étendue."""
    if not geometry or count <= 0:
        return []
    if geometry["type"] == "Polygon":
        parts = [geometry["coordinates"]]
    elif geometry["type"] == "MultiPolygon":
        parts = geometry["coordinates"]
    else:
        return []
    areas = []
    for rings in parts:
        outer = rings[0]
        areas.append(abs(sum(outer[i - 1][0] * outer[i][1] - outer[i][0] * outer[i - 1][1]
                             for i in range(len(outer)))) / 2)
    total = sum(areas)
    if not total:
        return []
    points: list[list[float]] = []
    share = 0.0
    done = 0
    for part, (rings, area) in enumerate(zip_strict(parts, areas)):
        share += area
        wanted = round(count * share / total) - done
        done += wanted
        xs, ys = [p[0] for p in rings[0]], [p[1] for p in rings[0]]
        found = scatter_points(wanted, (min(xs), min(ys), max(xs), max(ys)),
                               lambda x, y, rings=rings: inside_rings(rings, x, y), seed * 1000 + part)
        points += [[round(x, 6), round(y, 6)] for x, y in found]
    return points
