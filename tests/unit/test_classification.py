import math

import pytest

from qgis_geodashboard_builder.core.classification import (
    ClassificationError,
    assign_class,
    class_counts,
    non_null,
    validate_ranges,
)

# Classes calculées par QGIS 3.44 et 4.4 (quantiles de 1, 2, 2, 2, 3, 4, 5, 5, 5, 5, 6, 7, 8, 9, 10).
RANGES = [(1.0, 2.5), (2.5, 5.0), (5.0, 6.5), (6.5, 10.0)]


def test_value_on_a_shared_bound_goes_to_the_lower_class():
    assert assign_class(RANGES, 5.0) == 1
    assert assign_class(RANGES, 2.5) == 0
    assert assign_class(RANGES, 6.5) == 2


def test_extreme_bounds_are_inclusive():
    assert assign_class(RANGES, 1.0) == 0
    assert assign_class(RANGES, 10.0) == 3


def test_values_outside_or_missing_have_no_class():
    assert assign_class(RANGES, 0.99) is None
    assert assign_class(RANGES, 10.01) is None
    assert assign_class(RANGES, None) is None
    assert assign_class(RANGES, math.nan) is None


def test_first_matching_class_wins_with_zero_width_classes():
    ranges = [(0.0, 0.0), (0.0, 0.0), (0.0, 3.0)]
    assert assign_class(ranges, 0.0) == 0
    assert assign_class(ranges, 1.0) == 2


def test_class_counts_include_the_no_data_bucket():
    values = [1, 2, 2, 2, 3, 4, 5, 5, 5, 5, 6, 7, 8, 9, 10, None]
    assert class_counts(RANGES, values) == [4, 6, 1, 4, 1]


def test_non_null_drops_none_and_nan_only():
    assert non_null([0, None, 1.5, math.nan, -2]) == [0, 1.5, -2]


def test_non_finite_bounds_are_refused():
    with pytest.raises(ClassificationError):
        validate_ranges([(0.0, math.nan)])
    with pytest.raises(ClassificationError):
        validate_ranges([(0.0, math.inf)])


def test_inverted_or_empty_ranges_are_refused():
    with pytest.raises(ClassificationError):
        validate_ranges([(2.0, 1.0)])
    with pytest.raises(ClassificationError):
        validate_ranges([])


def test_valid_ranges_are_returned_as_floats():
    assert validate_ranges([(0, 1), (1, 2)]) == [(0.0, 1.0), (1.0, 2.0)]


def test_bounds_must_not_be_rounded():
    """P3 : arrondir les bornes à 6 décimales déplace des valeurs de classe."""
    bound = 0.1234567891
    ranges = [(0.0, bound), (bound, 1.0)]
    rounded = [(0.0, round(bound, 6)), (round(bound, 6), 1.0)]
    value = 0.1234569  # entre la vraie borne et la borne arrondie
    assert assign_class(ranges, value) == 1
    assert assign_class(rounded, value) == 0
