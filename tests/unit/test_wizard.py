import pytest

from qgis_geodashboard_builder.core import config, wizard
from qgis_geodashboard_builder.core.model import Geometry, Indicator, Role
from qgis_geodashboard_builder.core.profiler import profile_table

COLUMNS = {
    "ID": list(range(1, 41)),
    "NOM": [f"Commune {i}" for i in range(40)],
    "ZONE": ["A", "B", "C", "D"] * 10,
    "POP": [100 + 37 * i for i in range(40)],
    "SUPERFICIE": [5.0 + (i % 7) for i in range(40)],
    "TAUX_CHOM": [round(4 + (i % 9) * 0.7, 2) for i in range(40)],
}


@pytest.fixture
def table():
    return profile_table(COLUMNS)


@pytest.fixture
def roles(table):
    return {n: p.role for n, p in table.roles.items()}


def test_identifiers_and_names_are_never_map_variables(table, roles):
    variables = wizard.map_variables(table, roles)
    assert "ID" not in variables and "NOM" not in variables and "POP" in variables


def test_denominators_only_for_counts_and_measures(table, roles):
    roles = {**roles, "POP": Role.COUNT, "SUPERFICIE": Role.MEASURE}
    assert wizard.denominator_candidates(table, roles, "POP") == ["SUPERFICIE"]
    assert wizard.denominator_candidates(table, roles, "TAUX_CHOM") == []


def test_denominator_turns_a_count_into_a_rate_recommendation(table, roles):
    roles = {**roles, "POP": Role.COUNT, "SUPERFICIE": Role.MEASURE}
    raw = wizard.recommendations(table, roles, Geometry.POLYGON, "POP")
    ratio = wizard.recommendations(table, roles, Geometry.POLYGON, "POP", "SUPERFICIE")
    assert next(r for r in raw if r.template == "choropleth").verdict == "discouraged"
    assert next(r for r in ratio if r.template == "choropleth").verdict == "recommended"


def test_points_cannot_be_choropleth(table, roles):
    items = wizard.recommendations(table, roles, Geometry.POINT, "TAUX_CHOM")
    assert "choropleth" not in wizard.usable_templates(items)


def test_build_dashboard_with_ratio_is_valid_and_uses_a_ratio_of_sums(table, roles):
    roles = {**roles, "POP": Role.COUNT, "SUPERFICIE": Role.MEASURE}
    choice = wizard.MapChoice("POP", "choropleth", "SUPERFICIE", classes=4)
    dashboard = wizard.build_dashboard("T", "communes", table, roles, {"POP"}, choice,
                                       filter_field="ZONE", chart_category="ZONE")
    assert config.validate(config.to_dict(dashboard)) == []
    assert dashboard.map.indicator == "map-ratio" and dashboard.map.field is None
    assert any(i.type == "ratio" and i.numerator == "POP" for i in dashboard.indicators)
    assert not any(i.type == "mean" for i in dashboard.indicators)
    assert next(f for f in dashboard.fields if f.name == "POP").confirmed_by_user
    assert config.loads(config.dumps(dashboard)) == dashboard


def test_build_dashboard_for_a_rate_has_no_average_of_rates(table, roles):
    roles = {**roles, "TAUX_CHOM": Role.RATE}
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(),
                                       wizard.MapChoice("TAUX_CHOM", "choropleth"))
    assert dashboard.map.field == "TAUX_CHOM"
    assert {i.type for i in dashboard.indicators} <= {"count", "sum"}


def test_nominal_variable_gives_a_categorical_map(table, roles):
    roles = {**roles, "ZONE": Role.NOMINAL}
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(), wizard.MapChoice("ZONE", "choropleth"))
    assert dashboard.map.template == "categorical" and dashboard.map.classification is None
    assert wizard.nominal_fields(table, roles) == ["ZONE"]


def test_proportional_symbols_carry_no_classification(table, roles):
    roles = {**roles, "POP": Role.COUNT}
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(),
                                       wizard.MapChoice("POP", "proportional_symbols"))
    assert dashboard.map.classification is None and dashboard.map.classes is None
    assert config.validate(config.to_dict(dashboard)) == []


def test_restore_is_the_inverse_of_build_dashboard(table, roles):
    from qgis_geodashboard_builder.core.cleaning import Cleaning

    choice = wizard.MapChoice("POP", "choropleth", "SUPERFICIE", "jenks", 4, "sequential")
    cleaning = Cleaning((-999999.0,), ("POP",), ("inconnu",), ("ZONE",))
    dashboard = wizard.build_dashboard(
        "Titre", "couche", table, roles, {"POP", "ZONE"}, choice, filter_field="ZONE",
        chart_category="ZONE", cleaning=cleaning, layout="tabs", page_titles={"map": "Géographie"})
    dashboard.sources[0].notes = ["Producteur"]
    dashboard.sources[0].citation_field = "NOM"
    saved = wizard.restore(config.loads(config.dumps(dashboard)))
    assert (saved.title, saved.layer_name) == ("Titre", "couche")
    assert (saved.choice.variable, saved.choice.denominator, saved.choice.template) == (
        "POP", "SUPERFICIE", "choropleth")
    assert (saved.choice.classification, saved.choice.classes) == ("jenks", 4)
    assert (saved.filter_field, saved.chart_category, saved.layout) == ("ZONE", "ZONE", "tabs")
    assert saved.page_titles == {"map": "Géographie"}
    assert saved.notes == ["Producteur"] and saved.citation_field == "NOM"
    assert saved.cleaning == cleaning
    assert saved.roles == roles and saved.confirmed == {"POP", "ZONE"}


def test_restore_handles_plain_and_categorical_maps(table, roles):
    plain = wizard.build_dashboard("T", "c", table, roles, set(),
                                   wizard.MapChoice("POP", "proportional_symbols"))
    saved = wizard.restore(plain)
    assert saved.choice.variable == "POP" and saved.choice.denominator is None
    assert saved.layout == "single" and saved.filter_field is None and saved.page_titles == {}
    categorical = wizard.restore(wizard.build_dashboard("T", "c", table, roles, set(),
                                                        wizard.MapChoice("ZONE", "categorical")))
    assert categorical.choice.variable == "ZONE" and categorical.choice.template == "categorical"


def test_default_cards_and_custom_cards_reach_the_dashboard(table, roles):
    roles = {**roles, "POP": Role.COUNT, "SUPERFICIE": Role.MEASURE}
    choice = wizard.MapChoice("POP", "choropleth", "SUPERFICIE", classes=4)
    defaults = wizard.default_cards(table, roles, "POP", "SUPERFICIE")
    assert [c.type for c in defaults] == ["count", "sum", "sum", "ratio"]
    mine = [Indicator("card-1", "Population moyenne", "mean", field="POP", unit="hab.", decimals=0,
                      subtitle="par commune", source="INSEE")]
    dashboard = wizard.build_dashboard("T", "communes", table, roles, set(), choice, cards=mine,
                                       chart_category="ZONE")
    assert config.validate(config.to_dict(dashboard)) == []
    saved = wizard.restore(dashboard)
    assert saved.cards == mine                       # seule la carte demandée, pas l'indicateur de la carte
    assert saved.choice.denominator == "SUPERFICIE"
    assert config.loads(config.dumps(dashboard)) == dashboard
    shown = [c for c in dashboard.components if c.type == "indicator"]
    assert len(shown) == 1


def test_no_card_at_all_still_builds_a_chart_indicator(table, roles):
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(),
                                       wizard.MapChoice("ZONE", "categorical"), cards=[],
                                       chart_category="ZONE")
    assert config.validate(config.to_dict(dashboard)) == []
    assert not [c for c in dashboard.components if c.type == "indicator"]


def test_card_problem_names_the_missing_piece(table, roles):
    roles = {**roles, "POP": Role.COUNT}
    ok = Indicator("c", "Pop", "sum", field="POP")
    assert wizard.card_problem(ok, table, roles) == ""
    assert "titre" in wizard.card_problem(Indicator("c", " ", "count"), table, roles)
    assert "ZONE" in wizard.card_problem(Indicator("c", "x", "sum", field="ZONE"), table, roles)
    assert "dénominateur" in wizard.card_problem(
        Indicator("c", "x", "ratio", numerator="POP", denominator=None), table, roles)
    assert wizard.card_problem(Indicator("c", "n", "count"), table, roles) == ""


def test_filter_candidates_include_categories_and_numbers_but_not_identifiers(table, roles):
    roles = {**roles, "POP": Role.COUNT, "TAUX_CHOM": Role.RATE}
    candidates = wizard.filter_candidates(table, roles)
    assert "ZONE" in candidates and "POP" in candidates and "TAUX_CHOM" in candidates
    assert "ID" not in candidates
    assert candidates[0] == "ZONE" and candidates[-1] == "NOM"            # les longues listes en dernier


def test_several_filters_are_kept_in_the_dashboard_and_restored(table, roles):
    roles = {**roles, "POP": Role.COUNT, "TAUX_CHOM": Role.RATE}
    dashboard = wizard.build_dashboard(
        "T", "c", table, roles, set(), wizard.MapChoice("TAUX_CHOM", "choropleth"),
        filter_fields=["ZONE", "POP"])
    flt = next(c for c in dashboard.components if c.type == "filter")
    assert flt.options == {"field": "ZONE", "fields": ["ZONE", "POP"]}
    assert config.validate(config.to_dict(dashboard)) == []
    saved = wizard.restore(dashboard)
    assert saved.filter_fields == ["ZONE", "POP"] and saved.filter_field == "ZONE"
    assert "POP" in dashboard_required(dashboard)


def dashboard_required(dashboard):
    from qgis_geodashboard_builder.core.templates import required_fields
    return required_fields(dashboard)


def test_a_single_filter_keeps_the_original_format(table, roles):
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(),
                                       wizard.MapChoice("ZONE", "categorical"), filter_field="ZONE")
    flt = next(c for c in dashboard.components if c.type == "filter")
    assert flt.options == {"field": "ZONE"}


def test_too_many_filters_are_refused(table, roles):
    with pytest.raises(ValueError):
        wizard.build_dashboard("T", "c", table, roles, set(), wizard.MapChoice("ZONE", "categorical"),
                               filter_fields=["a", "b", "c", "d", "e", "f"])


def test_a_dashboard_without_map_has_no_map_legend_or_selection(table, roles):
    roles = {**roles, "POP": Role.COUNT}
    dashboard = wizard.build_dashboard("T", "c", table, roles, set(), wizard.MapChoice(None, wizard.NO_MAP),
                                       chart_category="ZONE", layout="tabs")
    types = {c.type for c in dashboard.components}
    assert dashboard.map is None and "map" not in types and "legend" not in types
    assert not any(x.event == "select" for x in dashboard.interactions)
    assert [p.id for p in dashboard.pages] == ["main", "analysis", "sources"]
    assert config.validate(config.to_dict(dashboard)) == []
    saved = wizard.restore(config.loads(config.dumps(dashboard)))
    assert saved.choice.template == wizard.NO_MAP and saved.layout == "tabs"


def test_thresholds_typed_by_hand():
    from qgis_geodashboard_builder.core.wizard import format_thresholds, parse_thresholds
    assert parse_thresholds("10 ; 20,5 ; 30") == ([10.0, 20.5, 30.0], "")
    assert parse_thresholds("1.5 2") == ([1.5, 2.0], "")
    assert "au moins" in parse_thresholds("  ")[1]
    assert "illisible" in parse_thresholds("10 ; abc")[1]
    assert "croissants" in parse_thresholds("20 ; 10")[1]
    assert "croissants" in parse_thresholds("10 ; 10")[1]
    assert format_thresholds([10.0, 20.5]) == "10 ; 20,5"


def test_home_page_first_titled_and_restored():
    from qgis_geodashboard_builder.core import config, wizard
    from qgis_geodashboard_builder.core.model import Dashboard, Page, Source
    d = Dashboard("T", sources=[Source("s1", "couche")],
                  pages=[Page("main", "Tableau de bord"), Page("sources", "Sources", ["sources"])])
    from qgis_geodashboard_builder.core.model import Component
    d.components = [Component("sources", "sources", {})]
    wizard.add_about(d, "  ")
    assert [p.id for p in d.pages] == ["main", "sources"]
    wizard.add_about(d, "Projet <b>pilote</b>\nDeuxième ligne")
    assert [p.id for p in d.pages] == ["about", "main", "sources"] and d.pages[0].title == "Accueil"
    again = config.loads(config.dumps(d))
    saved = wizard.restore(again)
    assert saved.description == "Projet <b>pilote</b>\nDeuxième ligne" and saved.decor == []
    assert saved.about_title == "Accueil"


def test_home_facts_and_table_notes_round_trip():
    from qgis_geodashboard_builder.core import config, wizard
    from qgis_geodashboard_builder.core.model import Component, Dashboard, Page, Source
    d = Dashboard("T", sources=[Source("s1", "couche"), Source("s2", "table", notes=["Belstat 2025"])],
                  pages=[Page("main", "Tableau de bord"), Page("sources", "Sources", ["sources"])])
    d.components = [Component("sources", "sources", {})]
    wizard.add_about(d, "# Projet\n**gras**", "Présentation",
                     "Territoire : 129 districts\nPériode : 2009-2024")
    assert [p.id for p in d.pages][0] == "about" and d.pages[0].components == ["about-facts", "about-text"]
    assert d.pages[0].frames["about-text"].y == d.pages[0].frames["about-facts"].h
    saved = wizard.restore(config.loads(config.dumps(d)))
    assert saved.about_facts == "Territoire : 129 districts\nPériode : 2009-2024"
    assert saved.description.startswith("# Projet") and saved.about_title == "Présentation"
    assert saved.tables[0]["notes"] == ["Belstat 2025"] and saved.decor == []


def test_a_thousand_names_stay_usable_as_filter_and_chart_category():
    from types import SimpleNamespace

    column = SimpleNamespace
    table = column(columns=[column(name="COMMUNE", distinct=890), column(name="RUE", distinct=1500)])
    roles = {"COMMUNE": Role.NAME, "RUE": Role.NAME}
    assert wizard.filter_candidates(table, roles) == ["COMMUNE"]
    assert wizard.chart_categories(table, roles) == ["COMMUNE"]


def test_a_number_already_computed_by_a_saved_card_comes_back_as_a_measure():
    big = profile_table({"NOM": ["a", "b", "c"], "Urbaine_x100": [9210000.0, 22690000.0, 478320000.0]})
    assert big.roles["Urbaine_x100"].role == Role.UNKNOWN
    card = Indicator("urban", "Part urbaine", "ratio", numerator="Urbaine_x100", denominator="NOM")
    assert wizard.adopted_measures([card], big, set()) == {"Urbaine_x100": Role.MEASURE}
    assert wizard.adopted_measures([card], big, {"Urbaine_x100"}) == {}      # rôle confirmé : respecté
    assert wizard.adopted_measures([], big, set()) == {}
