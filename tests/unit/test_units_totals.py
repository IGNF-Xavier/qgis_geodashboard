"""Unités et années saisies ; totaux repérés et écartés seulement si l'utilisateur le veut."""

import pytest
from test_html_export import CLASSES, COLUMNS, dashboard

from qgis_geodashboard_builder.core import config, wizard
from qgis_geodashboard_builder.core.charts import compute_chart
from qgis_geodashboard_builder.core.model import Component, FieldSpec
from qgis_geodashboard_builder.core.totals import chart_mix, is_total_label, total_fields, total_rows
from qgis_geodashboard_builder.core.units import titled
from qgis_geodashboard_builder.exporters.manifest import build_payload


@pytest.mark.parametrize(("text", "expected"), [
    ("Total", True), ("Sous-total", True), ("Population totale", True), ("Grand total", True),
    ("Ensemble", True), ("Taux de chômage (ensemble)", True), ("All", True), ("total_2024", True),
    ("18-59 years old (all nationalities)", False), ("Totalement vacant", False), ("Hommes", False),
    (None, False)])
def test_total_labels(text, expected):
    assert is_total_label(text) is expected


def test_totals_are_found_from_the_values():
    columns = {"H": [1, 5, 7, 2], "F": [3, 4, 9, 1], "T": [4, 9, 16, 3], "X": [10, 2, 3, 8],
               "A": [1, 1, 1, 1], "B": [2, 2, 2, 2], "C": [3, 3, 3, 3], "S": [6, 6, 6, 6]}
    found = total_fields(columns, ["H", "F", "T", "X", "S", "A", "B", "C"])
    assert found == {"T": ["H", "F"], "S": ["A", "B", "C"]}
    assert total_fields({"a": [0, 0, 0], "b": [0, 0, 0], "c": [0, 0, 0]}, ["a", "b", "c"]) == {}


def test_a_total_next_to_its_parts_is_flagged_but_totals_alone_are_not():
    series = {"series": [{"field": "H"}, {"field": "T"}]}
    assert chart_mix(series, {"T": ["H", "F"]}) == ["T"]
    assert chart_mix({"series": [{"field": "a"}, {"field": "b"}]}, {}, {"a": "Total 2019"}) == ["a"]
    both = {"series": [{"field": "a"}, {"field": "b"}]}
    assert chart_mix(both, {}, {"a": "Total H", "b": "Total F"}) == []


def test_total_rows_are_skipped_only_on_request():
    columns = {"C": ["a", "b", "Total"], "V": [1, 2, 3]}
    assert total_rows(columns, "C") == ["Total"]
    options = {"kind": "grouped", "category": "C", "series": [{"label": "v", "field": "V"}]}
    assert compute_chart(options, columns).categories == ["a", "b", "Total"]
    assert compute_chart(dict(options, skipTotals=True), columns).categories == ["a", "b"]


def test_units_and_years_reach_cards_map_charts_and_table_headers():
    d = dashboard()
    d.fields = [FieldSpec("s1", "POP", unit="hab.", year="2024")]
    d.components.append(Component("chart", "chart", {
        "kind": "grouped", "category": "ZONE", "series": [{"label": "Pop", "field": "POP"}]}))
    saved = config.loads(config.dumps(d))
    assert (saved.fields[0].unit, saved.fields[0].year) == ("hab.", "2024")
    assert wizard.restore(saved).years == {"POP": "2024"}
    payload = build_payload(saved, COLUMNS, 4, CLASSES)["dashboard"]
    card = payload["indicators"][0]
    assert (card["label"], card["unit"]) == ("Population (2024)", "hab.")
    assert payload["map"]["label"] == "Population (hab., 2024)"
    assert next(c for c in payload["components"] if c["id"] == "chart")["options"]["period"] == "hab., 2024"
    assert payload["fieldNotes"] == {"s1": {"POP": "hab., 2024"}}
    assert titled("Population 2024 (hab.)", "hab.", "2024") == "Population 2024 (hab.)"
