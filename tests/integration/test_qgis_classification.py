import random

import pytest
from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer

from qgis_geodashboard_builder.core.classification import ClassificationError
from qgis_geodashboard_builder.qgis_io.classification import classify_values

SAMPLE = [1, 2, 2, 2, 3, 4, 5, 5, 5, 5, 6, 7, 8, 9, 10]
EXPECTED = {
    "quantile": [(1.0, 2.5), (2.5, 5.0), (5.0, 6.5), (6.5, 10.0)],
    "equal_interval": [(1.0, 3.25), (3.25, 5.5), (5.5, 7.75), (7.75, 10.0)],
    "jenks": [(1.0, 3.0), (3.0, 5.0), (5.0, 8.0), (8.0, 10.0)],
}


@pytest.mark.parametrize("method", EXPECTED)
def test_classes_match_the_values_checked_in_prototype_p3(method):
    result = classify_values(SAMPLE, method, 4)
    assert result.ranges == EXPECTED[method]
    assert sum(result.counts) == len(SAMPLE) and result.counts[-1] == 0


@pytest.mark.parametrize("method", EXPECTED)
def test_nulls_do_not_move_the_bounds(method):
    with_nulls = classify_values(SAMPLE + [None] * 6, method, 4)
    assert with_nulls.ranges == classify_values(SAMPLE, method, 4).ranges
    assert with_nulls.counts[-1] == 6
    assert any("sans donnée" in w for w in with_nulls.warnings)


def test_qgis_counts_nulls_as_zeros_canary():
    """Constat du prototype P3. Si ce test échoue, QGIS a corrigé : revoir la décision D12."""
    layer = QgsVectorLayer("None?field=v:double", "v", "memory")
    features = []
    for value in [*SAMPLE, None, None, None]:
        feature = QgsFeature(layer.fields())
        feature.setAttributes([value])
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    method = QgsApplication.classificationMethodRegistry().method("Quantile")
    ranges, _ = method.classesV2(layer, "v", 4)
    assert ranges[0].lowerBound() == 0.0          # et non 1.0


def test_manual_thresholds_follow_the_qgis_bound_rule():
    result = classify_values([1, 5, 5, 9, None], "manual", 0, thresholds=[5])
    assert result.ranges == [(1.0, 5.0), (5.0, 9.0)]
    assert result.counts == [3, 1, 1]        # 5 appartient à la classe inférieure


def test_manual_thresholds_outside_the_data_give_empty_class_warnings():
    result = classify_values([1, 2, 3], "manual", 0, thresholds=[10])
    assert result.counts[:-1].count(0) == 1
    assert any("vide" in w for w in result.warnings)


@pytest.mark.parametrize("thresholds", [None, [], [3, 2], [2, 2], [float("nan")]])
def test_invalid_thresholds_are_refused(thresholds):
    with pytest.raises(ClassificationError):
        classify_values([1, 2, 3], "manual", 0, thresholds=thresholds)


@pytest.mark.parametrize("values, method, classes", [
    ([], "quantile", 4), ([None, None], "jenks", 4), (SAMPLE, "magique", 4),
    (SAMPLE, "quantile", 1), (SAMPLE, "quantile", 10),
])
def test_invalid_requests_are_refused(values, method, classes):
    with pytest.raises(ClassificationError):
        classify_values(values, method, classes)


@pytest.mark.parametrize("method", EXPECTED)
def test_constant_values_do_not_crash_and_are_reported(method):
    result = classify_values([7.0] * 20, method, 4)
    assert sum(result.counts) == 20 and result.warnings


@pytest.mark.parametrize("method", EXPECTED)
@pytest.mark.parametrize("classes", [3, 5, 7])
def test_every_present_value_gets_a_class(method, classes):
    rng = random.Random(5)
    values = [rng.lognormvariate(3, 1.1) if rng.random() > 0.1 else None for _ in range(1500)]
    result = classify_values(values, method, classes)
    present = [v for v in values if v is not None]
    assert result.ranges[0][0] == min(present) and result.ranges[-1][1] == max(present)
    assert result.counts[-1] == len(values) - len(present)
    assert sum(result.counts) == len(values)


def test_few_distinct_values_report_empty_classes():
    result = classify_values([1, 1, 2, 2, 3, 3] * 5, "quantile", 7)
    assert result.warnings
