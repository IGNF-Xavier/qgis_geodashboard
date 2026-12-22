"""Rattachement d'un niveau au niveau supérieur par la géométrie, quand aucun champ ne porte le code parent.

Un point intérieur de chaque unité est cherché dans les contours du niveau au-dessus : un parent à cheval
sur une limite ne reçoit ainsi qu'un seul rattachement.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsGeometry,
    QgsSpatialIndex,
)

from ..core.hierarchy import geometry_links, parent_key


def parent_codes(children: Sequence[QgsGeometry], child_crs: QgsCoordinateReferenceSystem,
                 parents: Sequence[QgsGeometry], codes: Sequence,
                 parent_crs: QgsCoordinateReferenceSystem) -> list:
    """Pour chaque unité, le code du contour qui la contient (None si aucun)."""
    transform = None
    if child_crs != parent_crs:
        transform = QgsCoordinateTransform(parent_crs, child_crs, QgsCoordinateTransformContext())
    index, engines = QgsSpatialIndex(), {}
    for number, outline in enumerate(parents):
        if outline is None or outline.isEmpty():
            continue
        shape = QgsGeometry(outline)
        if transform is not None:
            shape.transform(transform)
        feature = QgsFeature(number)
        feature.setGeometry(shape)
        index.addFeature(feature)
        engine = QgsGeometry.createGeometryEngine(shape.constGet())
        engine.prepareGeometry()
        engines[number] = (engine, shape)
    out = []
    for child in children:
        found = None
        if child is not None and not child.isEmpty():
            point = child.pointOnSurface()
            if not point.isEmpty():
                for number in sorted(index.intersects(point.boundingBox())):
                    if engines[number][0].intersects(point.constGet()):
                        found = codes[number]
                        break
        out.append(found)
    return out


def add_geometry_parents(spec: Mapping, columns: dict, main: dict, outlines: Mapping[str, tuple],
                         main_outlines: tuple) -> None:
    """Ajoute à `columns` et `main` les codes parents calculés. `outlines` : par niveau, (contours, scr)."""
    levels = {x["id"]: x for x in spec["levels"]}
    for child, above in geometry_links(spec):
        shapes, crs = main_outlines if child is None else outlines[child]
        parents, parent_crs = outlines[above]
        target = main if child is None else columns[child]
        target[parent_key("@geometry", above)] = parent_codes(shapes, crs, parents,
                                                              columns[above][levels[above]["code"]],
                                                              parent_crs)
