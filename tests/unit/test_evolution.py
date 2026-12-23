"""Chiffres avec évolution : calcul, libellé, valeur proposée d'office et aller-retour du fichier."""

import pytest

from qgis_geodashboard_builder.core import config, units, wizard
from qgis_geodashboard_builder.core.indicators import compute, evolution
from qgis_geodashboard_builder.core.model import FieldSpec, Indicator, Role
from qgis_geodashboard_builder.core.profiler import profile_table

COLUMNS = {
    "POP_2014": [100, 200, None, 400],
    "POP_2024": [110, 220, 999, 380],
    "CHOM_2014": [10, 20, 30, 40],
    "CHOM_2024": [8, 22, 30, 40],
}


def card(kind="sum", **kwargs):
    return Indicator("i", "Population", kind, **kwargs)


def test_only_rows_known_at_both_dates_are_compared():
    population = card(field="POP_2024", previous="POP_2014")
    assert evolution(population, COLUMNS) == pytest.approx((710 - 700) / 700 * 100)
    assert compute(population, COLUMNS).value == 1709          # la valeur, elle, garde toutes les lignes
    assert evolution(population, COLUMNS, [True, False, True, False]) == pytest.approx(10.0)


def test_ratio_evolution_and_points():
    rate = card("ratio", numerator="CHOM_2024", denominator="POP_2024", previous="CHOM_2014",
                previous_denominator="POP_2014")
    now, before = 70 / 710, 70 / 700
    assert evolution(rate, COLUMNS, points=True) == pytest.approx(now - before)


def test_nothing_to_compare():
    assert evolution(card(field="POP_2024"), COLUMNS) is None
    assert evolution(card("count", previous="POP_2014"), COLUMNS) is None
    assert evolution(card(field="POP_2024", previous="POP_2014"), COLUMNS, [False] * 4) is None


@pytest.mark.parametrize("name, expected", [
    ("POP_2024", "POP_2014"), ("Population 2024", "Population 2019"), ("POP_2014", None),
    ("POP", None), ("P2019_2024", None),
])
def test_the_previous_field_is_the_same_name_an_earlier_year(name, expected):
    names = ["POP_2014", "POP_2024", "Population 2009", "Population 2019", "EMPLOI_2014", "POP"]
    assert units.earlier_field(name, names) == expected


def test_text_says_since_when():
    number = "{:.1f}".format
    assert units.evolution_text(4.74, False, "2014", "POP_2014", number) == "▲ +4.7 % depuis 2014"
    text = units.evolution_text(-0.4, True, "", "Ancien taux", number)
    assert text == "▼ −0.4 pt par rapport à Ancien taux"
    assert units.evolution_text(0.01, False, "2014", "", number) == "stable depuis 2014"


def test_default_cards_compare_and_survive_the_file():
    columns = {"NOM": [f"C{i}" for i in range(30)],
               "POP_2014": [100 + i for i in range(30)], "POP_2024": [110 + 2 * i for i in range(30)]}
    table = profile_table(columns)
    roles = {"NOM": Role.NAME, "POP_2014": Role.COUNT, "POP_2024": Role.COUNT}
    cards = {c.id: c for c in wizard.default_cards(table, roles)}
    assert cards["sum-POP_2024"].previous == "POP_2014" and cards["sum-POP_2014"].previous is None
    no_map = wizard.MapChoice(None, wizard.NO_MAP)
    dashboard = wizard.build_dashboard("T", "couche", table, roles, set(), no_map)
    again = config.loads(config.dumps(dashboard))
    assert [i.previous for i in again.indicators] == [i.previous for i in dashboard.indicators]


def test_a_rate_moves_in_points():
    dashboard = config.Dashboard("T", sources=[config.Source("s1", "c")],
                                 fields=[FieldSpec("s1", "TAUX", Role.RATE)])
    assert units.in_points(dashboard, card("mean", field="TAUX"))
    assert not units.in_points(dashboard, card("mean", field="AUTRE"))
