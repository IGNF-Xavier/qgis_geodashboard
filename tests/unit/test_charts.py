import pytest

from qgis_geodashboard_builder.core import config, wizard
from qgis_geodashboard_builder.core.charts import (
    chart_fields,
    chart_problem,
    check_options,
    compute_chart,
    default_title,
)
from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.core.profiler import profile_table
from qgis_geodashboard_builder.core.seq import zip_strict
from qgis_geodashboard_builder.core.templates import required_fields

COLUMNS = {
    "ZONE": ["A", "A", "B", None],
    "AGE": ["0-9", "10-19", "0-9", "10-19"],
    "H": [10, 20, 30, None],
    "F": [12, 18, 28, 5],
    "AGRI": [1, 2, 3, 4],
    "INDUS": [4, 3, 2, 1],
    "H_0": [5, 5, 5, 5],
    "F_0": [6, 6, 6, 6],
}


def test_fields_distribution_sums_each_field_and_can_give_shares():
    options = {"kind": "fields", "series": [{"label": "Agriculture", "field": "AGRI"},
                                            {"label": "Industrie", "field": "INDUS"}]}
    data = compute_chart(options, COLUMNS)
    assert data.categories == ["Agriculture", "Industrie"] and data.values == [[10.0], [10.0]]
    shares = compute_chart({**options, "percent": True}, COLUMNS, rows=[0, 1])
    assert shares.values == [[pytest.approx(30.0)], [pytest.approx(70.0)]]


def test_stacked_and_grouped_split_each_category_by_field():
    options = {"kind": "stacked", "category": "ZONE",
               "series": [{"label": "Hommes", "field": "H"}, {"label": "Femmes", "field": "F"}]}
    data = compute_chart(options, COLUMNS)
    assert data.categories == ["A", "B", "(vide)"]
    assert data.values == [[30.0, 30.0], [30.0, 28.0], [None, 5.0]]
    per_bar = compute_chart({**options, "percent": True}, COLUMNS)
    assert per_bar.values[0] == [50.0, 50.0] and per_bar.values[2] == [None, 100.0]


def test_pyramid_long_and_wide_formats():
    long = {"kind": "pyramid", "category": "AGE", "left": "H", "right": "F",
            "leftLabel": "Hommes", "rightLabel": "Femmes"}
    data = compute_chart(long, COLUMNS)
    assert data.series == ["Hommes", "Femmes"]
    assert data.values == [[40.0, 40.0], [20.0, 23.0]]
    wide = {"kind": "pyramid", "bands": [{"label": "0-4", "left": "H_0", "right": "F_0"}]}
    assert compute_chart(wide, COLUMNS, rows=[0, 1]).values == [[10.0, 12.0]]
    assert chart_fields(wide) == ["H_0", "F_0"]


def test_bar_uses_the_indicator_on_each_group():
    data = compute_chart({"kind": "bar", "category": "ZONE", "indicator": "x"}, COLUMNS,
                         indicator_value=lambda rows: float(sum(COLUMNS["AGRI"][i] for i in rows)))
    assert dict(zip_strict(data.categories, [v[0] for v in data.values])) == {
        "A": 3.0, "B": 3.0, "(vide)": 4.0}


@pytest.mark.parametrize("options", [
    {"kind": "camembert"},
    {"kind": "fields", "series": []},
    {"kind": "fields", "series": [{"label": "x"}]},
    {"kind": "stacked", "series": [{"label": "x", "field": "H"}]},
    {"kind": "pyramid", "category": "AGE", "left": "H"},
    {"kind": "pyramid", "bands": [{"label": "a", "left": "H"}]},
    {"kind": "bar", "category": "ZONE", "indicator": "inconnu"},
    {"kind": "fields", "series": [{"label": "x", "field": "H"}], "percent": "oui"},
    {"kind": "fields", "series": [{"label": "x", "field": "H"}], "decimals": 9},
])
def test_inconsistent_options_are_reported(options):
    assert check_options(options, {"pop"})


def test_chart_problem_names_non_numeric_fields_and_bad_categories():
    numeric, categories = {"H", "F"}, {"AGE"}
    ok = {"kind": "pyramid", "category": "AGE", "left": "H", "right": "F"}
    assert chart_problem(ok, numeric, categories, set()) == ""
    assert "ZONE" in chart_problem({**ok, "category": "ZONE"}, numeric, categories, set())
    assert "AGE" in chart_problem({"kind": "fields", "series": [{"label": "a", "field": "AGE"}]},
                                  numeric, categories, set())
    assert default_title(ok) == "Pyramide" and default_title({**ok, "title": "Âges"}) == "Âges"


def test_charts_reach_the_dashboard_config_and_required_fields():
    table = profile_table(COLUMNS)
    roles = {n: p.role for n, p in table.roles.items()} | {"H": Role.COUNT, "F": Role.COUNT}
    charts = [{"kind": "pyramid", "category": "AGE", "left": "H", "right": "F", "percent": True},
              {"kind": "fields", "series": [{"label": "Agri", "field": "AGRI"},
                                            {"label": "Indus", "field": "INDUS"}]}]
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(), wizard.MapChoice(None, wizard.NO_MAP),
                                       charts=charts, layout="tabs")
    assert config.validate(config.to_dict(dashboard)) == []
    ids = [c.id for c in dashboard.components if c.type == "chart"]
    assert ids == ["chart", "chart-2"]
    assert {"AGE", "H", "F", "AGRI", "INDUS"} <= set(required_fields(dashboard))
    assert set(ids) <= set(next(p for p in dashboard.pages if p.id == "analysis").components)
    saved = wizard.restore(config.loads(config.dumps(dashboard)))
    assert [c["kind"] for c in saved.charts] == ["pyramid", "fields"]


def test_bad_chart_options_in_a_file_are_errors():
    raw = config.to_dict(wizard.build_dashboard(
        "T", "c", profile_table(COLUMNS), {"ZONE": Role.NOMINAL}, set(),
        wizard.MapChoice(None, wizard.NO_MAP), charts=[{"kind": "fields",
                                                        "series": [{"label": "a", "field": "AGRI"}]}]))
    raw["components"][-2]["options"]["kind"] = "radar"
    assert any(i.severity == "error" for i in config.validate(raw))


def test_pie_and_line_displays_are_checked_against_the_kind():
    from qgis_geodashboard_builder.core.charts import check_options
    pie = {"kind": "fields", "series": [{"label": "A", "field": "A"}], "display": "pie"}
    assert check_options(pie, set()) == []
    assert check_options({**pie, "display": "line"}, set()) == []
    stacked = {"kind": "stacked", "category": "C", "series": [{"label": "A", "field": "A"}]}
    assert [k for k, _ in check_options({**stacked, "display": "pie"}, set())] == ["display"]
    assert [k for k, _ in check_options({**stacked, "display": "radar"}, set())] == ["display"]


def test_a_scatter_plot_has_one_point_per_entity_with_both_values():
    columns = {"X": [1, 2, None, 4], "Y": [10, 20, 30, 40], "NOM": ["a", "b", "c", "d"]}
    options = {"kind": "scatter", "x": "X", "y": "Y", "label": "NOM"}
    assert check_options(options, set()) == []
    assert chart_fields(options) == ["X", "Y", "NOM"]
    data = compute_chart(options, columns)
    assert data.categories == ["a", "b", "d"] and data.values == [[1.0, 10.0], [2.0, 20.0], [4.0, 40.0]]
    assert data.series == ["X", "Y"]
    assert compute_chart(options, columns, rows=[1]).values == [[2.0, 20.0]]
    assert chart_problem(options, {"X", "Y"}, {"NOM"}, set()) == ""
    assert "non numérique" in chart_problem({**options, "y": "NOM"}, {"X", "Y"}, {"NOM"}, set())
    assert default_title(options) == "Y selon X"


def test_a_time_series_counts_per_period_in_time_order():
    import datetime
    columns = {"D": ["2025-03-02", datetime.date(2024, 5, 1), "2025-01-15T10:00:00", None, "2024-05-20"],
               "V": [1, 2, 3, 4, 5]}
    options = {"kind": "time", "date": "D", "indicator": "n", "period": "month"}
    assert check_options(options, {"n"}) == []
    data = compute_chart(options, columns)
    assert data.categories == ["2024-05", "2025-01", "2025-03"] and data.values == [[2.0], [1.0], [1.0]]
    data = compute_chart({**options, "period": "year"}, columns,
                         indicator_value=lambda rows: float(sum(columns["V"][i] for i in rows)))
    assert data.categories == ["2024", "2025"] and data.values == [[7.0], [4.0]]
    assert check_options({**options, "period": "week"}, {"n"})[0][0] == "period"
    assert chart_problem(options, set(), set(), {"n"}, temporal={"D"}) == ""
    assert "dates" in chart_problem(options, set(), set(), {"n"}, temporal=set())
