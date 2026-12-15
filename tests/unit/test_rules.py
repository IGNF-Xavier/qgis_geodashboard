import pytest

from qgis_geodashboard_builder.core.model import Geometry, Role
from qgis_geodashboard_builder.core.profiler import profile_column
from qgis_geodashboard_builder.core.rules import (
    DISCOURAGED,
    DIVERGING,
    IMPOSSIBLE,
    POSSIBLE,
    QUALITATIVE,
    RECOMMENDED,
    SEQUENTIAL,
    RuleConfig,
    recommend,
)

NUMBERS = [float(i) for i in range(1, 41)]


def verdicts(values, role, geometry=Geometry.POLYGON, **kwargs):
    profile = profile_column("v", values)
    return {r.template: r for r in recommend(profile, role, geometry, **kwargs)}


def test_three_templates_are_always_returned_best_first():
    result = recommend(profile_column("v", NUMBERS), Role.RATE, Geometry.POLYGON)
    assert {r.template for r in result} == {"choropleth", "proportional_symbols", "categorical"}
    order = ["recommended", "possible", "discouraged", "impossible"]
    ranks = [order.index(r.verdict) for r in result]
    assert ranks == sorted(ranks)


def test_raw_counts_discourage_choropleth_and_recommend_symbols():
    r = verdicts(NUMBERS, Role.COUNT)
    assert r["choropleth"].verdict == DISCOURAGED
    assert r["choropleth"].transformations
    assert r["proportional_symbols"].verdict == RECOMMENDED
    assert r["categorical"].verdict == IMPOSSIBLE


def test_rate_favours_choropleth_and_asks_for_the_denominator():
    without = verdicts(NUMBERS, Role.RATE)["choropleth"]
    with_den = verdicts(NUMBERS, Role.RATE, denominator="POP")["choropleth"]
    assert without.verdict == with_den.verdict == RECOMMENDED
    assert any("dénominateur" in limit for limit in without.limits)
    assert not any("dénominateur" in limit for limit in with_den.limits)
    assert "POP" in with_den.variables


def test_rate_with_proportional_symbols_on_polygons_is_discouraged():
    assert verdicts(NUMBERS, Role.RATE)["proportional_symbols"].verdict == DISCOURAGED


def test_nominal_variable_never_gets_a_continuous_palette():
    r = verdicts(["a", "b", "c"] * 10, Role.NOMINAL)
    assert r["categorical"].verdict == RECOMMENDED
    assert r["categorical"].palette_kind == QUALITATIVE
    assert r["choropleth"].verdict == r["proportional_symbols"].verdict == IMPOSSIBLE


def test_too_many_categories_is_possible_with_a_limit():
    values = [f"c{i}" for i in range(30)] * 2
    r = verdicts(values, Role.NOMINAL, config=RuleConfig(max_categories=12))["categorical"]
    assert r.verdict == POSSIBLE and any("indiscernables" in x for x in r.limits)


@pytest.mark.parametrize("role", [Role.IDENTIFIER, Role.NAME, Role.TEMPORAL, Role.UNKNOWN])
def test_non_statistical_roles_get_no_thematic_map(role):
    assert {r.verdict for r in verdicts(NUMBERS, role).values()} == {IMPOSSIBLE}


def test_code_with_few_values_can_be_mapped_by_category_only():
    r = verdicts(["01", "02", "03"] * 5, Role.CODE)
    assert r["categorical"].verdict == POSSIBLE
    assert r["choropleth"].verdict == IMPOSSIBLE


def test_points_have_no_choropleth():
    r = verdicts(NUMBERS, Role.COUNT, Geometry.POINT)
    assert r["choropleth"].verdict == IMPOSSIBLE
    assert r["proportional_symbols"].verdict == RECOMMENDED


def test_lines_are_out_of_scope():
    assert {r.verdict for r in verdicts(NUMBERS, Role.COUNT, Geometry.LINE).values()} == {IMPOSSIBLE}


def test_negative_values_forbid_proportional_symbols_and_suggest_diverging_palette():
    values = [float(i) for i in range(-20, 21)]
    r = verdicts(values, Role.MEASURE)
    assert r["proportional_symbols"].verdict == IMPOSSIBLE
    assert r["choropleth"].palette_kind == DIVERGING
    assert verdicts(NUMBERS, Role.MEASURE)["choropleth"].palette_kind == SEQUENTIAL


def test_constant_values_cannot_be_mapped():
    r = verdicts([5.0] * 10, Role.MEASURE)
    assert r["choropleth"].verdict == r["proportional_symbols"].verdict == IMPOSSIBLE


def test_missing_values_and_outliers_are_reported_as_limits():
    values = NUMBERS[:20] + [None] * 10 + [10_000.0]
    limits = " ".join(verdicts(values, Role.MEASURE)["choropleth"].limits)
    assert "manquantes" in limits and "extrêmes" in limits


def test_few_distinct_values_warn_about_empty_classes():
    limits = " ".join(verdicts([1.0, 2.0, 3.0] * 10, Role.MEASURE)["choropleth"].limits)
    assert "3 valeurs distinctes" in limits


def test_all_missing_is_impossible():
    assert {r.verdict for r in verdicts([None] * 5, Role.MEASURE).values()} == {IMPOSSIBLE}


def test_every_recommendation_explains_itself():
    for role in Role:
        for rec in verdicts(NUMBERS, role).values():
            assert rec.why and rec.variables


@pytest.mark.parametrize("count", [1, 2])
def test_one_or_two_entities_discourage_every_possible_map_without_forbidding_them(count):
    for role in (Role.RATE, Role.COUNT):
        result = verdicts([float(10 * (i + 1)) for i in range(count)], role)
        for template in ("choropleth", "proportional_symbols"):
            r = result[template]
            if r.verdict != IMPOSSIBLE:                      # ex. : symboles pour un taux, déjà impossible
                assert r.verdict == DISCOURAGED and f"{count} entité(s) seulement" in r.why
    counts = verdicts([float(10 * (i + 1)) for i in range(count)], Role.COUNT)
    expected = IMPOSSIBLE if count == 1 else DISCOURAGED     # une seule valeur est constante
    assert counts["proportional_symbols"].verdict == expected
    if count == 2:                                          # déjà déconseillée : la mention s'ajoute
        assert "entité(s) seulement" in counts["choropleth"].why


def test_one_entity_with_a_constant_value_stays_impossible():
    assert verdicts([5.0], Role.RATE)["choropleth"].verdict == IMPOSSIBLE


def test_three_entities_are_enough_and_the_threshold_is_configurable():
    values = [1.0, 2.0, 3.0]
    assert verdicts(values, Role.RATE)["choropleth"].verdict == RECOMMENDED
    strict = verdicts(values, Role.RATE, config=RuleConfig(min_entities=4))
    assert strict["choropleth"].verdict == DISCOURAGED
    lax = verdicts([1.0, 2.0], Role.RATE, config=RuleConfig(min_entities=1))
    assert lax["choropleth"].verdict == RECOMMENDED


def test_impossible_verdicts_are_not_rewritten_for_small_layers():
    result = verdicts([1.0, 2.0], Role.NOMINAL)
    assert result["choropleth"].verdict == IMPOSSIBLE
    assert "entité(s) seulement" not in result["choropleth"].why
