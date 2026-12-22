"""Flux d'une table : diagramme de Sankey et matrice origine-destination."""

from qgis_geodashboard_builder.core.charts import (
    MAX_NODES,
    chart_fields,
    check_options,
    compute_chart,
)

OPTIONS = {"kind": "sankey", "origin": "de", "destination": "vers", "value": "n"}


def test_flows_are_summed_by_pair_and_ordered_by_weight():
    columns = {"de": ["A", "A", "B", "B", None, "C"], "vers": ["X", "X", "X", "Y", "Y", "Y"],
               "n": [1.0, 2.0, 10.0, 1.0, 4.0, -1.0]}
    data = compute_chart(OPTIONS, columns)
    assert data.categories == ["B", "A"] and data.series == ["X", "Y"]
    assert data.values == [[10, 1], [3, None]]
    assert "14" in data.note and "2 ligne" in data.warnings[0]
    assert compute_chart({**OPTIONS, "kind": "matrix"}, columns).values == data.values


def test_small_origins_are_gathered_and_fields_are_declared():
    columns = {"de": [f"o{k:02}" for k in range(20)], "vers": ["X"] * 20,
               "n": [float(20 - k) for k in range(20)]}
    data = compute_chart(OPTIONS, columns)
    assert len(data.categories) == MAX_NODES and data.categories[-1] == "Autres"
    assert sum(row[0] for row in data.values) == sum(columns["n"])
    assert chart_fields(OPTIONS) == ["de", "vers", "n"]
    assert not check_options(OPTIONS, set()) and check_options({"kind": "matrix"}, set())


def test_a_matrix_writes_a_total_and_percentages_have_none():
    columns = {"de": ["A", "B"], "vers": ["X", "X"], "n": [1.0, 2.0], "part %": [40.0, 60.0]}
    assert compute_chart(OPTIONS, columns).note == "Total des flux : 3"
    assert compute_chart({**OPTIONS, "kind": "matrix"}, columns).note == "Total : 3"
    assert compute_chart({**OPTIONS, "kind": "matrix", "value": "part %"}, columns).note == ""
    assert compute_chart({**OPTIONS, "kind": "matrix", "unit": "‰"}, columns).note == ""
