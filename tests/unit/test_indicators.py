import math

import pytest

from qgis_geodashboard_builder.core.indicators import compute
from qgis_geodashboard_builder.core.model import Indicator

COLUMNS = {
    "pop": [100, 200, 300, None, 400],
    "area": [10.0, 20.0, 0.0, 5.0, 40.0],
    "label": ["a", "b", "c", "d", "e"],
}


def indicator(kind, **kwargs):
    return Indicator("i", "indicateur", kind, **kwargs)


@pytest.mark.parametrize("kind, expected", [
    ("sum", 1000.0), ("mean", 250.0), ("median", 250.0), ("min", 100.0), ("max", 400.0),
])
def test_aggregations_ignore_missing_values(kind, expected):
    result = compute(indicator(kind, field="pop"), COLUMNS)
    assert result.value == expected
    assert (result.used, result.skipped) == (4, 1)


def test_count_counts_rows():
    assert compute(indicator("count"), COLUMNS).value == 5.0


def test_mask_restricts_the_calculation():
    mask = [True, True, False, False, False]
    assert compute(indicator("sum", field="pop"), COLUMNS, mask).value == 300.0
    assert compute(indicator("count"), COLUMNS, mask).value == 2.0


def test_empty_selection_gives_no_value():
    result = compute(indicator("mean", field="pop"), COLUMNS, [False] * 5)
    assert result.value is None and result.warnings


def test_ratio_is_a_ratio_of_sums_not_a_mean_of_rates():
    result = compute(indicator("ratio", numerator="pop", denominator="area"), COLUMNS)
    # lignes utilisées : 0, 1, 2 et 4 (la ligne 3 n'a pas de population)
    assert math.isclose(result.value, (100 + 200 + 300 + 400) / (10 + 20 + 0 + 40))
    assert (result.used, result.skipped) == (4, 1)
    mean_of_rates = (100 / 10 + 200 / 20 + 400 / 40) / 3
    assert not math.isclose(result.value, mean_of_rates)


def test_ratio_with_zero_denominator_gives_no_value():
    result = compute(indicator("ratio", numerator="pop", denominator="area"), COLUMNS,
                     [False, False, True, False, False])
    assert result.value is None and result.warnings


def test_non_numeric_values_are_skipped():
    columns = {"v": [1, "x", 3, True, float("inf")]}
    result = compute(indicator("sum", field="v"), columns)
    assert result.value == 4.0 and result.skipped == 3


def test_mask_length_is_checked():
    with pytest.raises(ValueError):
        compute(indicator("count"), COLUMNS, [True])
