"""Contrôle des géométries d'une couche pour le rapport de qualité (lecture seule)."""

from __future__ import annotations

from qgis.core import QgsFeatureRequest, QgsVectorLayer


def geometry_stats(layer: QgsVectorLayer) -> dict[str, int] | None:
    """Entités sans géométrie, non valides et identiques ; None pour une table."""
    if not layer.isValid() or not layer.isSpatial():
        return None
    empty = invalid = duplicate = 0
    seen: set[bytes] = set()
    for feature in layer.getFeatures(QgsFeatureRequest().setNoAttributes()):
        geometry = feature.geometry()
        if geometry.isNull() or geometry.isEmpty():
            empty += 1
            continue
        if not geometry.isGeosValid():
            invalid += 1
        key = bytes(geometry.asWkb())
        if key in seen:
            duplicate += 1
        seen.add(key)
    return {"empty": empty, "invalid": invalid, "duplicate": duplicate,
            "no_crs": 0 if layer.crs().isValid() else 1}
