import math

import pytest

from qgis_geodashboard_builder.core import cartogram
from qgis_geodashboard_builder.core.seq import zip_strict


def square(i, j, side=1000.0):
    x, y = i * side, j * side
    return [[[(x, y), (x + side, y), (x + side, y + side), (x, y + side), (x, y)]]]


GRID = [square(i, j) for i in range(4) for j in range(4)]
VALUES = [1 + (i % 5) for i in range(16)]


def area(entity):
    return sum(cartogram.polygon_area_centroid(p)[0] for p in entity)


def test_contiguous_areas_follow_values_and_neighbours_stay_joined():
    out, error = cartogram.contiguous(GRID, VALUES)
    assert error < 1.1
    density = [area(e) / v for e, v in zip_strict(out, VALUES)]
    assert max(density) / min(density) < 1.5
    # un sommet commun à deux voisins reste commun
    first, second = ({(round(x, 3), round(y, 3)) for x, y in out[k][0][0]} for k in (0, 1))
    assert len(first & second) >= 2


def test_dorling_circles_are_proportional_and_do_not_overlap():
    values = [*VALUES[:-1], None]
    out = cartogram.dorling(GRID, values)
    assert out[-1] is None
    circles = []
    for entity in out[:-1]:
        ring = entity[0][0][:-1]
        x, y = (sum(p[k] for p in ring) / len(ring) for k in (0, 1))
        circles.append((x, y, math.dist((x, y), ring[0])))
    ratios = [r * r / v for (_, _, r), v in zip(circles, values)]
    assert max(ratios) == pytest.approx(min(ratios))
    for k, a in enumerate(circles):
        for b in circles[k + 1:]:
            assert math.dist(a[:2], b[:2]) > (a[2] + b[2]) * 0.98


def test_geojson_round_trip_and_refusals():
    geometry = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
    other = {"type": "Polygon", "coordinates": [[[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]]}
    out, notes = cartogram.distort_geojson("cartogram", [geometry, other, None], [1, 3, 5])
    assert out[2] is None and out[0]["type"] == "Polygon" and not notes
    out, notes = cartogram.distort_geojson("dorling", [{"type": "Point", "coordinates": [0, 0]}, geometry],
                                           [2, 0])
    assert out[0]["type"] == "Polygon" and out[1] is None and "sans cercle" in notes[0]
    with pytest.raises(cartogram.CartogramError, match="polygones"):
        cartogram.distort_geojson("cartogram", [{"type": "Point", "coordinates": [0, 0]}], [1])
    with pytest.raises(cartogram.CartogramError, match="deux surfaces"):
        cartogram.distort_geojson("cartogram", [geometry], [1])
