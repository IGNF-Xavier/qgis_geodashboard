"""Géométries pour le navigateur : réparées, simplifiées, reprojetées en WGS 84, en GeoJSON."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsGeometry,
)

from ..core.i18n import tr
from ..core.seq import zip_strict
from ..exporters.manifest import ExportCancelled

DEFAULT_TOLERANCE_RATIO = 1 / 5000       # de la diagonale de l'emprise (P1 : ~200 m pour la France)
DECIMALS = 5                             # ~1 m en degrés


class GeometryExportError(ValueError):
    pass


@dataclass(frozen=True)
class GeometryResult:
    json_text: str                       # tableau JSON, une géométrie GeoJSON (ou null) par entité
    count: int
    empty: int
    repaired: int
    vertices: int
    simplified: bool
    warnings: tuple[str, ...] = field(default=())


_CHECK_STEP = 500


def _checkpoint(is_canceled, progress, done: int, total: int, low: int, high: int) -> None:
    if is_canceled():
        raise ExportCancelled()
    if progress:
        progress(low + (high - low) * done // total)


def _vertices(geometry: QgsGeometry) -> int:
    return sum(1 for _ in geometry.vertices())


def anchor_points(geometries: Sequence[QgsGeometry | None],
                  crs: QgsCoordinateReferenceSystem) -> list[list[float] | None]:
    """Un point par entité, à l'intérieur de sa surface, en [latitude, longitude] : où poser un
    symbole. None sans géométrie utilisable."""
    transform = QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem("EPSG:4326"),
                                       QgsCoordinateTransformContext())
    out: list[list[float] | None] = []
    for geometry in geometries:
        if geometry is None or geometry.isNull() or geometry.isEmpty():
            out.append(None)
            continue
        point = QgsGeometry(geometry).pointOnSurface()
        if point.isNull() or point.isEmpty():
            out.append(None)
            continue
        point.transform(transform)
        xy = point.asPoint()
        out.append([round(xy.y(), 6), round(xy.x(), 6)])
    return out


def prepare_geometries(geometries: Sequence[QgsGeometry | None], crs: QgsCoordinateReferenceSystem, *,
                       as_points: bool = False, tolerance_ratio: float = DEFAULT_TOLERANCE_RATIO,
                       decimals: int = DECIMALS, is_canceled: Callable[[], bool] = lambda: False,
                       progress: Callable[[int], None] | None = None) -> GeometryResult:
    if not crs.isValid():
        raise GeometryExportError(tr("système de coordonnées de la couche inconnu : reprojection "
                                     "impossible"))
    warnings: list[str] = []
    items: list[QgsGeometry | None] = []
    empty = repaired = 0
    total = max(1, len(geometries))
    for done, geometry in enumerate(geometries):
        if done % _CHECK_STEP == 0:
            _checkpoint(is_canceled, progress, done, total, 0, 40)
        if geometry is None or geometry.isNull() or geometry.isEmpty():
            items.append(None)
            empty += 1
            continue
        geometry = QgsGeometry(geometry)
        if not geometry.isGeosValid():
            geometry = geometry.makeValid()
            repaired += 1
            if geometry.isNull() or geometry.isEmpty():
                items.append(None)
                empty += 1
                continue
        items.append(geometry)
    if empty:
        warnings.append(tr("{0} entité(s) sans géométrie utilisable, absentes de la carte").format(
                            empty))
    if repaired:
        warnings.append(tr("{0} géométrie(s) invalide(s) réparée(s) dans l'export seulement").format(
                            repaired))

    simplified = False
    is_polygon = any(g.type() == Qgis.GeometryType.Polygon for g in items if g)
    present = [i for i, g in enumerate(items) if g is not None]
    if tolerance_ratio > 0 and is_polygon and not as_points and present:
        box = items[present[0]].boundingBox()
        for i in present[1:]:
            box.combineExtentWith(items[i].boundingBox())
        tolerance = math.hypot(box.width(), box.height()) * tolerance_ratio
        try:
            # la couverture se simplifie morceau par morceau (îles), puis chaque entité est recomposée
            pieces = [items[i].asGeometryCollection() for i in present]
            collection = QgsGeometry.collectGeometry([part for group in pieces for part in group])
            parts = collection.simplifyCoverageVW(tolerance, False).asGeometryCollection()
            if len(parts) != sum(len(group) for group in pieces):
                raise RuntimeError(tr("nombre de parties inattendu"))
            start = 0
            for i, group in zip_strict(present, pieces):
                part = parts[start:start + len(group)]
                items[i] = part[0] if len(part) == 1 else QgsGeometry.collectGeometry(part)
                start += len(group)
            simplified = True
        except Exception as error:  # noqa: BLE001 - repli sans simplification
            warnings.append(tr("simplification impossible ({0}) : géométries exportées telles "
                               "quelles").format(error))

    transform = QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem("EPSG:4326"),
                                       QgsCoordinateTransformContext())
    texts, vertices = [], 0
    if is_canceled():
        raise ExportCancelled()
    for done, geometry in enumerate(items):
        if done % _CHECK_STEP == 0:
            _checkpoint(is_canceled, progress, done, total, 40, 100)
        if geometry is None:
            texts.append("null")
            continue
        if as_points:
            geometry = geometry.pointOnSurface()
        geometry.transform(transform)
        vertices += _vertices(geometry)
        texts.append(geometry.asJson(decimals))
    return GeometryResult("[" + ",".join(texts) + "]", len(items), empty, repaired, vertices,
                          simplified, tuple(warnings))
