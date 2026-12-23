"""Anamorphoses : cercles de Dorling et anamorphose contiguë (Dougenik, Chrisman et Niemeyer, 1985).

Les calculs se font dans le plan de la carte affichée (Web Mercator), pour que les surfaces vues à l'écran
soient proportionnelles aux valeurs. Une entité est une liste de polygones, chacun une liste d'anneaux
(le contour puis les trous), chaque anneau une liste de points (x, y)."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from .i18n import tr
from .seq import zip_strict
from .thematic import CARTOGRAM_TEMPLATES  # noqa: F401 - réexporté

MAX_CARTOGRAM_ENTITIES = 1500
CIRCLE_POINTS = 48
ITERATIONS = 60
TARGET_ERROR = 1.05          # rapport moyen surface obtenue / surface voulue
MIN_SHARE = 0.02             # surface minimale, en fraction de la surface moyenne
DORLING_FILL = 0.55          # part de la surface des territoires couverte par les cercles
_RADIUS = 6378137.0


class CartogramError(ValueError):
    pass


def to_mercator(lon: float, lat: float) -> tuple[float, float]:
    lat = max(-85.0, min(85.0, lat))
    return (_RADIUS * math.radians(lon), _RADIUS * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def to_lonlat(x: float, y: float) -> tuple[float, float]:
    return (math.degrees(x / _RADIUS), math.degrees(2 * math.atan(math.exp(y / _RADIUS)) - math.pi / 2))


def _ring_area_centroid(ring) -> tuple[float, float, float]:
    """Surface signée et centre d'un anneau."""
    p = np.asarray(ring, dtype=float)
    origin = p[0]
    a = p - origin
    b = np.roll(a, -1, axis=0)
    cross = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    area = cross.sum() / 2
    if abs(area) < 1e-9:
        center = p.mean(axis=0)
        return 0.0, float(center[0]), float(center[1])
    center = ((a + b) * cross[:, None]).sum(axis=0) / (6 * area) + origin
    return float(area), float(center[0]), float(center[1])


def polygon_area_centroid(polygon) -> tuple[float, float, float]:
    """Surface (trous déduits) et centre d'un polygone."""
    total = sx = sy = 0.0
    for k, ring in enumerate(polygon):
        area, x, y = _ring_area_centroid(ring)
        area = abs(area) if k == 0 else -abs(area)
        total += area
        sx += area * x
        sy += area * y
    if total <= 0:
        _, x, y = _ring_area_centroid(polygon[0])
        return 0.0, x, y
    return total, sx / total, sy / total


def _positive(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def _anchor(entity) -> tuple[float, float]:
    """Centre du plus grand polygone, ou le point."""
    best = max(entity, key=lambda polygon: polygon_area_centroid(polygon)[0])
    _, x, y = polygon_area_centroid(best)
    return x, y


def dorling(entities: Sequence, values: Sequence) -> list:
    """Un cercle par entité, de surface proportionnelle à sa valeur, écarté des autres ; None quand
    l'entité n'a pas de géométrie ou pas de valeur positive."""
    keep = [i for i, (e, v) in enumerate(zip_strict(entities, values)) if e and _positive(v)]
    if len(keep) > MAX_CARTOGRAM_ENTITIES:
        raise CartogramError(tr("{0} entités : au plus {1} en anamorphose").format(
                                 len(keep),
                                 MAX_CARTOGRAM_ENTITIES))
    out: list = [None] * len(values)
    if not keep:
        return out
    origin = np.array([_anchor(entities[i]) for i in keep])
    weight = np.array([float(values[i]) for i in keep])
    surface = sum(polygon_area_centroid(p)[0] for e in entities if e for p in e)
    if surface <= 0:                                    # des points : d'après leur emprise
        span = origin.max(axis=0) - origin.min(axis=0)
        surface = 0.4 * max(float(span[0]), 1000.0) * max(float(span[1]), 1000.0)
    radius = np.sqrt(DORLING_FILL * surface * weight / weight.sum() / math.pi)
    at = origin.copy()
    rounds = 400
    for step in range(rounds):
        delta = at[:, None, :] - at[None, :, :]
        distance = np.hypot(delta[:, :, 0], delta[:, :, 1])
        overlap = radius[:, None] + radius[None, :] - distance
        np.fill_diagonal(overlap, 0)
        overlap = np.clip(overlap, 0, None)
        if step >= rounds // 2 and overlap.max() < 0.01 * radius.min():
            break
        same = distance < 1e-6                          # centres confondus : direction arbitraire
        angle = np.subtract.outer(np.arange(len(at)), np.arange(len(at))) * 2.399963
        ux = np.where(same, np.cos(angle), delta[:, :, 0] / np.where(same, 1, distance))
        uy = np.where(same, np.sin(angle), delta[:, :, 1] / np.where(same, 1, distance))
        # le plus petit des deux cercles cède le plus de terrain
        share = radius[None, :] ** 2 / (radius[:, None] ** 2 + radius[None, :] ** 2)
        move = overlap * share
        at[:, 0] += (move * ux).sum(axis=1) * 0.5
        at[:, 1] += (move * uy).sum(axis=1) * 0.5
        if step < rounds // 2:                          # rappel vers la position d'origine
            at += (origin - at) * 0.02
    turn = np.linspace(0, 2 * math.pi, CIRCLE_POINTS + 1)
    for k, i in enumerate(keep):
        ring = [(float(at[k, 0] + radius[k] * math.cos(t)), float(at[k, 1] + radius[k] * math.sin(t)))
                for t in turn[:-1]]
        out[i] = [[[*ring, ring[0]]]]
    return out


def _densify(ring, step: float) -> list:
    out = []
    for a, b in zip(ring, ring[1:]):
        n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        out.extend((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n))
    return out


def contiguous(entities: Sequence, values: Sequence, iterations: int = ITERATIONS) -> tuple[list, float]:
    """Déforme les polygones pour que leur surface suive la valeur, sans séparer les voisins.
    Une entité sans valeur positive garde une surface neutre. Rend (entités, erreur moyenne de surface)."""
    present = [i for i, e in enumerate(entities) if e]
    if len(present) > MAX_CARTOGRAM_ENTITIES:
        raise CartogramError(tr("{0} entités : au plus {1} en anamorphose").format(
                                 len(present),
                                 MAX_CARTOGRAM_ENTITIES))
    areas = {i: sum(polygon_area_centroid(p)[0] for p in entities[i]) for i in present}
    valued = [i for i in present if _positive(values[i]) and areas[i] > 0]
    if len(valued) < 2:
        raise CartogramError(tr("au moins deux surfaces avec une valeur positive sont nécessaires"))
    density = sum(values[i] for i in valued) / sum(areas[i] for i in valued)
    weight = {i: float(values[i]) if i in valued else areas[i] * density for i in present}

    points = np.array([p for i in present for polygon in entities[i] for ring in polygon for p in ring])
    span = points.max(axis=0) - points.min(axis=0)
    step = math.hypot(float(span[0]), float(span[1])) / 120
    shape = []                     # par polygone : (entité, part de la valeur, bornes de ses anneaux)
    vertices: list = []
    for i in present:
        for polygon in entities[i]:
            rings = []
            for ring in polygon:
                dense = _densify(ring, step)
                rings.append((len(vertices), len(vertices) + len(dense)))
                vertices.extend(dense)
            share = polygon_area_centroid(polygon)[0] / areas[i] if areas[i] > 0 else 0.0
            shape.append((i, share, rings))
    xy = np.array(vertices)
    total_area = sum(areas.values())
    total_weight = sum(weight.values())
    goal = np.array([total_area * weight[i] * share / total_weight for i, share, _ in shape])
    goal = np.maximum(goal, MIN_SHARE * total_area / len(shape))

    def measure():
        found = [polygon_area_centroid([xy[a:b] for a, b in rings]) for _, _, rings in shape]
        table = np.array(found)
        return np.maximum(table[:, 0], 1e-9), table[:, 1:]

    best, best_error = xy.copy(), math.inf
    for _ in range(iterations + 1):
        current, centers = measure()
        goal_now = goal * current.sum() / goal.sum()
        ratio = np.maximum(current, goal_now) / np.minimum(current, goal_now)
        error = float((ratio * goal_now).sum() / goal_now.sum())
        if error < best_error:
            best, best_error = xy.copy(), error
        if error < TARGET_ERROR:
            break
        radius = np.sqrt(current / math.pi)
        mass = np.sqrt(goal_now / math.pi) - radius
        damping = 1 / (1 + float(ratio.mean()))
        moved = xy.copy()
        for start in range(0, len(xy), 4096):
            block = xy[start:start + 4096]
            delta = block[:, None, :] - centers[None, :, :]
            distance = np.hypot(delta[:, :, 0], delta[:, :, 1])
            scaled = distance / radius[None, :]
            force = np.where(scaled > 1, mass[None, :] / np.maximum(scaled, 1),
                             mass[None, :] * scaled ** 2 * (4 - 3 * scaled))
            unit = delta / np.maximum(distance, 1e-9)[:, :, None]
            moved[start:start + 4096] += damping * (force[:, :, None] * unit).sum(axis=1)
        xy = moved
    xy = best

    out: list = [None] * len(entities)
    for i, _, rings in shape:
        polygon = []
        for a, b in rings:
            ring = [(float(x), float(y)) for x, y in xy[a:b]]
            polygon.append([*ring, ring[0]])
        if out[i] is None:
            out[i] = []
        out[i].append(polygon)
    return out, best_error


# ---- GeoJSON (WGS 84) ----

def _entity(geometry: dict | None) -> list | None:
    if not geometry:
        return None
    kind, c = geometry.get("type"), geometry.get("coordinates")
    if not c:
        return None
    if kind == "Polygon":
        return [[[to_mercator(*p[:2]) for p in ring] for ring in c]]
    if kind == "MultiPolygon":
        return [[[to_mercator(*p[:2]) for p in ring] for ring in polygon] for polygon in c]
    if kind == "Point":
        return [[[to_mercator(*c[:2])]]]
    if kind == "MultiPoint":
        return [[[to_mercator(*c[0][:2])]]]
    return None


def _geojson(entity: list | None, decimals: int) -> dict | None:
    if not entity:
        return None
    polygons = [[[[round(v, decimals) for v in to_lonlat(*p)] for p in ring] for ring in polygon]
                for polygon in entity]
    if len(polygons) == 1:
        return {"type": "Polygon", "coordinates": polygons[0]}
    return {"type": "MultiPolygon", "coordinates": polygons}


def distort(kind: str, entities: Sequence, values: Sequence) -> tuple[list, list[str]]:
    """Anamorphose d'entités déjà en plan : (entités déformées, remarques)."""
    notes = []
    missing = sum(1 for e, v in zip_strict(entities, values) if e and not _positive(v))
    if kind == "dorling":
        out = dorling(entities, values)
        if missing:
            notes.append(tr("{0} entité(s) sans valeur positive, sans cercle sur la carte").format(
                             missing))
    else:
        if any(e and len(e[0][0]) < 3 for e in entities):
            raise CartogramError(tr("l'anamorphose contiguë demande des polygones"))
        out, error = contiguous(entities, values)
        if error > 1.2:
            notes.append(tr("anamorphose approchée : écart moyen de surface de {0} % par rapport aux "
                            "valeurs (forts contrastes entre voisins)").format(
                             round((error - 1) * 100)))
        if missing:
            notes.append(tr("{0} entité(s) sans valeur positive, de surface neutre").format(missing))
    return out, notes


def distort_geojson(kind: str, geometries: Sequence, values: Sequence,
                    decimals: int = 5) -> tuple[list, list[str]]:
    out, notes = distort(kind, [_entity(g) for g in geometries], values)
    return [_geojson(e, decimals) for e in out], notes
