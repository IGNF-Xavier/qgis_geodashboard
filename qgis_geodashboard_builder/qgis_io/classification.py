"""Calcul des classes par QGIS, sur les seules valeurs non nulles.

QGIS compte les NULL comme des zéros pour les quantiles et Jenks (prototype P3, vérifié
sur 3.44.16 et 4.4.0). On lui fournit donc une couche mémoire sans géométrie ne contenant
que les valeurs présentes, et jamais la couche de l'utilisateur.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer

from ..core.classification import (
    ClassificationError,
    ClassificationResult,
    Range,
    class_counts,
    describe_ranges,
    non_null,
    validate_ranges,
)
from ..core.i18n import tr

QGIS_METHODS = {"quantile": "Quantile", "equal_interval": "EqualInterval", "jenks": "Jenks"}
MIN_CLASSES, MAX_CLASSES = 2, 9


def classify_values(values: Sequence[float | None], method: str, classes: int,
                    thresholds: Sequence[float] | None = None) -> ClassificationResult:
    """Classes de `values`. `method` : quantile, equal_interval, jenks ou manual."""
    present = non_null(values)
    if not present:
        raise ClassificationError(tr("aucune valeur renseignée à classer"))
    if method == "manual":
        ranges = _manual_ranges(present, thresholds)
        requested = len(ranges)
    else:
        if method not in QGIS_METHODS:
            raise ClassificationError(tr("méthode « {0} » inconnue").format(method))
        if not MIN_CLASSES <= classes <= MAX_CLASSES:
            raise ClassificationError(tr("le nombre de classes doit être entre {0} et {1}").format(
                                          MIN_CLASSES,
                                          MAX_CLASSES))
        ranges = _qgis_ranges(present, QGIS_METHODS[method], classes)
        requested = classes
    counts = class_counts(ranges, values)
    return ClassificationResult(method, requested, ranges, counts,
                                describe_ranges(ranges, counts, requested))


def _qgis_ranges(present: list[float], method_id: str, classes: int) -> list[Range]:
    layer = QgsVectorLayer("None?field=v:double", "classes", "memory")
    features = []
    for value in present:
        feature = QgsFeature(layer.fields())
        feature.setAttributes([float(value)])
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    method = QgsApplication.classificationMethodRegistry().method(method_id)
    result, error = method.classesV2(layer, "v", classes)
    if error:
        raise ClassificationError(tr("QGIS n'a pas pu calculer les classes : {0}").format(error))
    return validate_ranges([(c.lowerBound(), c.upperBound()) for c in result])


def _manual_ranges(present: list[float], thresholds: Sequence[float] | None) -> list[Range]:
    if not thresholds:
        raise ClassificationError(tr("au moins un seuil est nécessaire"))
    cuts = list(thresholds)
    if not all(math.isfinite(t) for t in cuts):
        raise ClassificationError(tr("seuils non finis"))
    if cuts != sorted(set(cuts)):
        raise ClassificationError(tr("les seuils doivent être strictement croissants"))
    low, high = min(present), max(present)
    edges = [low, *cuts, high]
    ranges = [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]
    return validate_ranges([(a, b) if a <= b else (b, b) for a, b in ranges])
