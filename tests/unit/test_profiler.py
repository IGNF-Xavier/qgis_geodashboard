import datetime
import math

import pytest

from qgis_geodashboard_builder.core.issues import ERROR, WARNING
from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.core.profiler import (
    Kind,
    diagnose,
    profile_column,
    profile_table,
    propose_role,
)


def role_of(name, values):
    return propose_role(profile_column(name, values))


def test_numeric_statistics():
    p = profile_column("v", [1, 2, 3, 4, 100, None, float("nan"), ""])
    assert p.kind is Kind.NUMERIC
    assert (p.count, p.nulls, p.distinct) == (8, 3, 5)
    assert (p.minimum, p.maximum, p.median) == (1.0, 100.0, 3.0)
    assert p.outliers == 1
    assert p.all_integers


def test_empty_string_and_nan_are_missing():
    p = profile_column("t", ["a", " ", None, "b"])
    assert (p.nulls, p.non_null) == (2, 2)


def test_all_missing_column():
    p = profile_column("v", [None, "", float("nan")])
    assert p.kind is Kind.EMPTY
    assert propose_role(p).role is Role.UNKNOWN
    assert [i.code for i in diagnose(p)] == ["all_missing"]


def test_infinite_values_are_treated_as_missing_and_reported():
    p = profile_column("v", [1.0, 2.0, float("inf")])
    assert p.non_finite == 1 and p.nulls == 1
    assert "non_finite" in {i.code for i in diagnose(p)}


def test_mixed_types_become_text_with_warning():
    p = profile_column("v", [1, "deux", 3.0])
    assert p.kind is Kind.TEXT and p.mixed_types
    assert any(i.severity == WARNING and i.code == "mixed_types" for i in diagnose(p))


def test_iso_dates_in_text_and_real_dates_are_temporal():
    assert role_of("d", ["2024-01-31", "2024-02-29"]).role is Role.TEMPORAL
    assert role_of("d", [datetime.date(2024, 1, 1), datetime.datetime(2024, 1, 2)]).role is Role.TEMPORAL


def test_leading_zero_digits_are_a_code_not_a_number():
    proposal = role_of("dep", ["01", "02", "2A", "03", "01", "04"])
    assert proposal.role is Role.CODE and not proposal.needs_confirmation


def test_numeric_identifier_is_never_proposed_as_a_measure():
    assert role_of("ID_ZONE", [101, 102, 103]).role is Role.IDENTIFIER
    assert role_of("fid", list(range(1, 51))).role is Role.IDENTIFIER
    sequential = role_of("numero", list(range(1, 51)))
    assert sequential.role is Role.IDENTIFIER and sequential.needs_confirmation


def test_distinct_integers_without_hint_are_left_unknown():
    proposal = role_of("valeur", [12, 845, 3, 5120, 77, 9001])
    assert proposal.role is Role.UNKNOWN and proposal.needs_confirmation


def test_name_hints_give_count_and_rate_but_always_ask_for_confirmation():
    count = role_of("POPULATION", [12, 845, 3, 5120, 77, 9001])
    rate = role_of("taux_chomage", [5.1, 7.2, 6.3, 9.9])
    assert count.role is Role.COUNT and count.needs_confirmation
    assert rate.role is Role.RATE and rate.needs_confirmation
    assert any("unité" in reason for reason in rate.reasons)


def test_decimal_values_are_a_measure_and_never_get_a_unit():
    proposal = role_of("REVENU_MEDIAN", [21000.5, 23000.1, 19000.9])
    assert proposal.role is Role.MEASURE
    assert not hasattr(profile_column("x", [1.5, 2.5]), "unit")


def test_few_repeated_integers_look_like_coded_categories():
    values = [1, 2, 3, 1, 2, 3] * 10
    proposal = role_of("classe", values)
    assert proposal.role is Role.NOMINAL and proposal.needs_confirmation


def test_text_roles():
    assert role_of("NOM_COM", [f"Ville {i}" for i in range(30)]).role is Role.NAME
    assert role_of("type", ["urbain", "rural", "urbain", "rural"] * 5).role is Role.NOMINAL
    assert role_of("x", [f"valeur {i}" for i in range(30)]).role is Role.NAME
    assert role_of("zone_code", ["Z1", "Z2", "Z3"]).role is Role.CODE


def test_booleans_are_nominal():
    assert role_of("actif", [True, False, True]).role is Role.NOMINAL


def test_diagnostics():
    cols = {
        "id": profile_column("id", [1, 1, 2]),
        "gros_vide": profile_column("gros_vide", [1.0] + [None] * 9),
        "constante": profile_column("constante", [7, 7, 7]),
        "negatif": profile_column("negatif", [-1, 2, 3, 4]),
    }
    assert any(i.code == "duplicate_identifier" and i.severity == ERROR
               for i in diagnose(cols["id"], Role.IDENTIFIER))
    assert "many_missing" in {i.code for i in diagnose(cols["gros_vide"])}
    assert "constant" in {i.code for i in diagnose(cols["constante"])}
    assert "negative_count" in {i.code for i in diagnose(cols["negatif"], Role.COUNT)}
    assert "negative_rate" in {i.code for i in diagnose(cols["negatif"], Role.RATE)}


def test_profile_table_lets_the_user_override_a_role():
    table = profile_table({"a": [1, 2, 3, 4], "b": ["x", "y", "x", "y"]}, {"a": Role.COUNT})
    assert table.roles["a"].role is Role.COUNT and not table.roles["a"].needs_confirmation
    assert table.roles["b"].role is Role.NOMINAL
    assert [c.name for c in table.columns] == ["a", "b"]


def test_profile_does_not_modify_its_input():
    values = [3, None, 1, 2]
    profile_column("v", values)
    assert values == [3, None, 1, 2]


def test_zero_rows():
    p = profile_column("v", [])
    assert p.kind is Kind.EMPTY and math.isclose(p.null_share, 0.0)


def test_accented_field_names_are_read_like_plain_ones():
    cases = {"Densité": [12.5, 80.1, 3.3], "Ménages": [10, 250, 31], "Libellé": ["a", "b", "c"]}
    roles = {name: propose_role(profile_column(name, values)).role for name, values in cases.items()}
    assert roles == {"Densité": Role.RATE, "Ménages": Role.COUNT, "Libellé": Role.NAME}


@pytest.mark.parametrize("name, values, role", [
    ("Población", [1200, 800, 950], Role.COUNT),
    ("população_total", [1200, 800, 950], Role.COUNT),
    ("Einwohner", [1200, 800, 950], Role.COUNT),
    ("tasa_paro", [8.5, 9.1, 10.2], Role.RATE),
    ("Bevölkerungsdichte_dichte", [85.5, 91.1, 10.2], Role.RATE),
    ("codigo_municipio", [28001, 28002, 28003], Role.CODE),
    ("Kennziffer", [1, 5, 9], Role.CODE),
    ("nombre", ["Ávila", "Burgos", "Cáceres"], Role.NAME),
    ("Bezeichnung", ["A", "B", "C"], Role.NAME),
])
def test_spanish_portuguese_and_german_names_propose_a_role(name, values, role):
    proposal = propose_role(profile_column(name, values))
    assert proposal.role is role


def test_the_field_alias_is_read_like_the_name():
    column = profile_column("V1", [1200, 800, 950])
    assert propose_role(column).role is not Role.COUNT
    assert propose_role(column, "Population 2021").role is Role.COUNT
    table = profile_table({"V1": [1200, 800, 950]}, labels={"V1": "Habitantes"})
    assert table.roles["V1"].role is Role.COUNT
