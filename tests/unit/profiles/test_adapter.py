import pytest

from qgis_geodashboard_builder.adapters.base import FieldSchema, LayerSchema
from qgis_geodashboard_builder.adapters.registry import AdapterRegistry, apply_hints
from qgis_geodashboard_builder.core.cleaning import analyze, apply_cleaning
from qgis_geodashboard_builder.core.model import Geometry, Role
from qgis_geodashboard_builder.core.profiler import profile_table
from qgis_geodashboard_builder.profiles.adapter import ProfileAdapter

SENTINEL = -999999.0
N = 12


def slot(prefix):
    return [f"{prefix}_LBL", f"{prefix}_COUNT", f"{prefix}_PERCENT", f"{prefix}_ESTIMATE", f"{prefix}_SRC_ID"]


def prefixes(count=6):
    return ["ITEM"] + [f"ITEM_{i}" for i in range(2, count + 1)]


def build_columns():
    """Couche type à emplacements : 6 emplacements (effectif, pourcentage, vide, sans libellé, 2 autres)."""
    columns = {
        "OBJECTID": list(range(1, N + 1)),
        "META_A": ["2026"] * N,
        "AREA_NAME": [f"District {i}" for i in range(N)],
        "META_SERIES": ["Demographic statistics"] * N,
        "META_UNIT": ["person"] * N,
    }
    p = prefixes()
    for name in (c for prefix in p for c in slot(prefix)):
        columns[name] = [None] * N
    for prefix, label, scv, spe in (
        (p[0], "Male 00-09 years old", [100.0 + i for i in range(N)], [SENTINEL] * N),
        (p[1], "Total unemployment rate", [SENTINEL] * N, [3.0 + i / 10 for i in range(N)]),
        (p[2], "Described but empty", [SENTINEL] * N, [SENTINEL] * N),
        (p[3], "No data", [SENTINEL] * N, [SENTINEL] * N),
        (p[4], "Female 00-09 years old", [90.0 + i for i in range(N)], [SENTINEL] * N),
    ):
        columns[f"{prefix}_LBL"] = [label] * N
        columns[f"{prefix}_COUNT"], columns[f"{prefix}_PERCENT"] = scv, spe
        columns[f"{prefix}_ESTIMATE"] = ["No data"] * N
        columns[f"{prefix}_SRC_ID"] = ["SRC_001"] * N
    return columns


def schema_of(columns):
    return LayerSchema("couche", Geometry.POLYGON, tuple(FieldSchema(n, "text") for n in columns))


@pytest.fixture
def cleaned():
    raw = build_columns()
    return apply_cleaning(raw, analyze(raw).default())[0]


def test_matches_the_slots_structure_only():
    adapter = ProfileAdapter()
    assert adapter.matches(schema_of(build_columns())) == 1.0
    assert adapter.matches(schema_of({"A": [1], "B": [2]})) == 0.0
    few = {"ITEM_LBL": [], "ITEM_COUNT": []}
    assert adapter.matches(schema_of(few)) == 0.6


def test_hints_without_data_cover_only_metadata():
    hints = {h.name: h for h in ProfileAdapter().field_hints(schema_of(build_columns()))}
    assert hints["AREA_NAME"].role is Role.NAME and hints["OBJECTID"].role is Role.IDENTIFIER
    assert hints["META_UNIT"].role is Role.UNKNOWN and "ITEM_COUNT" not in hints


def test_hints_use_labels_and_only_slots_with_data(cleaned):
    hints = {h.name: h for h in ProfileAdapter().field_hints(schema_of(cleaned), cleaned)}
    assert hints["ITEM_COUNT"].role is Role.COUNT
    assert hints["ITEM_COUNT"].label == "Male 00-09 years old"
    assert hints["ITEM_2_PERCENT"].role is Role.RATE and hints["ITEM_2_PERCENT"].label.endswith("(%)")
    assert hints["ITEM_PERCENT"].role is Role.UNKNOWN  # que des codes, nettoyés
    assert hints["ITEM_3_COUNT"].role is Role.UNKNOWN  # décrit mais vide
    assert hints["ITEM_4_COUNT"].role is Role.UNKNOWN  # « No data »
    assert all(h.unit is None for h in hints.values())  # l'unité d'un modèle n'est jamais reprise


def test_without_cleaning_the_codes_would_count_as_data():
    raw = build_columns()
    hints = {h.name: h for h in ProfileAdapter().field_hints(schema_of(raw), raw)}
    assert hints["ITEM_PERCENT"].role is Role.RATE  # preuve de l'intérêt du nettoyage


def test_indicators_are_totals_never_average_rates(cleaned):
    indicators = ProfileAdapter().indicators(schema_of(cleaned), cleaned)
    assert [i.field for i in indicators] == ["ITEM_COUNT", "ITEM_5_COUNT"]
    assert {i.type for i in indicators} == {"sum"} and indicators[0].label == "Male 00-09 years old (total)"
    assert ProfileAdapter().indicators(schema_of(cleaned)) == []


def test_registry_applies_roles_to_the_profile_and_keeps_them_to_confirm(cleaned):
    registry = AdapterRegistry()
    registry.register(ProfileAdapter())
    suggestion = registry.suggest(schema_of(cleaned), columns=cleaned)
    assert suggestion.adapter_id == "example-statistics" and len(suggestion.indicators) == 2
    table = profile_table(cleaned)
    apply_hints(table, suggestion)
    roles = {n: p.role for n, p in table.roles.items()}
    assert roles["ITEM_COUNT"] is Role.COUNT and roles["ITEM_2_PERCENT"] is Role.RATE
    assert roles["ITEM_LBL"] is Role.UNKNOWN and roles["META_A"] is Role.UNKNOWN
    assert table.roles["ITEM_COUNT"].needs_confirmation
    nominal = [n for n, r in roles.items() if r is Role.NOMINAL]
    assert len(nominal) < 3  # fini les 241 « catégories »


def test_validate_flags_odd_percentages_and_empty_slots(cleaned):
    odd = [150.0, 5.0, -2.0] + [1.0] * (N - 3)
    issues = ProfileAdapter().validate({**cleaned, "ITEM_2_PERCENT": odd})
    assert {i.code for i in issues} == {"percent_out_of_range", "empty_slot"}
    assert next(i for i in issues if i.code == "percent_out_of_range").message.startswith("2 ")
    assert [i.code for i in ProfileAdapter().validate({"A": [1]})] == []
