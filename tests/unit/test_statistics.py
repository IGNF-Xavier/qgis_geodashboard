"""Triangle, courbe de Lorenz, rang-taille et pyramides comparées."""

import pytest

from qgis_geodashboard_builder.core.charts import (
    chart_fields,
    check_options,
    compute_chart,
    gini,
)

COLUMNS = {"a": [50.0, 1.0, None, 0.0], "b": [30.0, 1.0, 2.0, 0.0], "c": [20.0, 2.0, 2.0, 0.0],
           "zone": ["n", "s", "n", "s"], "age": ["0-9", "0-9", "10-19", "10-19"],
           "nom": ["A", "B", "C", "D"], "pop": [1.0, 1.0, 1.0, 1.0]}
SERIES = [{"label": "Primaire", "field": "a"}, {"label": "Industrie", "field": "b"},
          {"label": "Services", "field": "c"}]


def test_ternary_shares_and_skipped_entities():
    data = compute_chart({"kind": "ternary", "series": SERIES, "category": "zone", "label": "nom"}, COLUMNS)
    assert data.values == [[50, 30, 20], [25, 25, 50]] and data.groups == ["n", "s"]
    assert data.categories == ["A", "B"] and "2 entité" in data.warnings[0]
    assert check_options({"kind": "ternary", "series": SERIES[:2]}, set())


def test_lorenz_and_gini():
    assert gini([(1.0, 1.0)]) == pytest.approx(0)
    equal = compute_chart({"kind": "lorenz", "x": "pop"}, COLUMNS)
    assert "0,000" in equal.note
    one = compute_chart({"kind": "lorenz", "x": "v"}, {"v": [0.0, 0.0, 0.0, 10.0]})
    assert "0,750" in one.note and one.values[-1] == [100, 100] and one.values[0] == [0, 0]
    weighted = compute_chart({"kind": "lorenz", "x": "v", "denominator": "w"},
                             {"v": [10.0, 30.0], "w": [1.0, 3.0]})
    assert "0,000" in weighted.note                     # même taux partout : aucune concentration


def test_rank_size_is_sorted_with_its_slope():
    columns = {"v": [25.0, 100.0, 0.0, 50.0, None], "nom": list("ABCDE")}
    data = compute_chart({"kind": "rank", "x": "v", "label": "nom"}, columns)
    assert data.categories == ["B", "D", "A"] and data.values == [[1, 100], [2, 50], [3, 25]]
    zipf = compute_chart({"kind": "rank", "x": "v"}, {"v": [100.0 / k for k in range(1, 20)]})
    assert "-1,00" in zipf.note


def test_two_pyramids_from_two_values_or_two_pairs_of_fields():
    base = {"kind": "pyramid", "category": "age", "left": "b", "right": "c"}
    data = compute_chart({**base, "split": "zone", "splitValues": ["n", "s"]}, COLUMNS)
    assert data.categories == ["0-9", "10-19"] and len(data.series) == 4 and "(n)" in data.series[0]
    assert data.values == [[30, 20, 1, 2], [2, 2, 0, 0]]
    other = compute_chart({**base, "left2": "a", "right2": "pop", "percent": True}, COLUMNS)
    assert sum(row[2] + row[3] for row in other.values) == pytest.approx(100)   # part de sa pyramide
    assert set(chart_fields({**base, "split": "zone"})) == {"age", "b", "c", "zone"}
    assert check_options({**base, "split": "zone", "splitValues": ["n", "n"]}, set())
    assert not check_options({**base, "left2": "a", "right2": "pop"}, set())
