import json

from qgis_geodashboard_builder.adapters.base import FieldSchema, LayerSchema
from qgis_geodashboard_builder.adapters.registry import AdapterRegistry
from qgis_geodashboard_builder.core.model import Geometry, Role
from qgis_geodashboard_builder.profiles.adapter import ProfileAdapter
from qgis_geodashboard_builder.profiles.profile import DEFAULT_PATH, Profile, build, load_profile


def schema_of(*names):
    return LayerSchema("c", Geometry.POLYGON, tuple(FieldSchema(n, "text") for n in names))


def test_shipped_profile_loads_without_problem_and_matches_the_specification():
    profile, problems = load_profile()
    assert problems == [] and DEFAULT_PATH.is_file()
    assert profile.missing_numbers == (-999999.0, -32768.0) and profile.suggested_numbers == (-998.0, -999.0)
    assert "No data" in profile.missing_texts and profile.suffix("percent") == "PERCENT"
    assert "META_A" in profile.metadata_fields and profile.slot_prefix == "ITEM"


def test_user_file_overrides_only_the_keys_it_contains(tmp_path):
    user = tmp_path / "example-statistics.json"
    user.write_text(
        json.dumps({"missingNumbers": [-1, -2], "slotSuffixes": {"count": "VAL"}, "percentMax": 120}),
        encoding="utf-8",
    )
    profile, problems = load_profile(user)
    assert problems == [] and profile.missing_numbers == (-1.0, -2.0) and profile.percent_max == 120.0
    assert profile.suffix("count") == "VAL" and profile.suffix("label") == "LBL"  # le reste est conservé
    assert profile.suggested_numbers == (-998.0, -999.0)


def test_invalid_keys_are_ignored_with_a_message_never_an_exception(tmp_path):
    profile, problems = build(
        {
            "missingNumbers": ["a"],
            "minSlots": 0,
            "bogus": 1,
            "slotSuffixes": {"x": "Y"},
            "nameFields": [""],
            "percentMax": -3,
        }
    )
    assert profile == Profile()
    assert len(problems) == 6 and any("bogus" in p for p in problems)
    broken = tmp_path / "example-statistics.json"
    broken.write_text("{ pas du json", encoding="utf-8")
    profile, problems = load_profile(broken)
    assert profile.missing_numbers == (-999999.0, -32768.0) and "illisible" in problems[0]
    broken.write_text("[1, 2]", encoding="utf-8")
    assert "illisible" in load_profile(broken)[1][0]
    assert load_profile(tmp_path / "absent.json")[1] == []


def test_adapter_follows_a_changed_model():
    profile, _ = build(
        {
            "slotPrefix": "STAT",
            "slotSuffixes": {"label": "LIB", "count": "VAL", "percent": "PCT"},
            "collectionField": "COLL",
            "minSlots": 2,
            "nameFields": ["NOM"],
            "metadataFields": ["META"],
            "metadataPrefixes": ["COLL"],
            "missingTexts": ["ND"],
            "missingNumbers": [-5],
        }
    )
    adapter = ProfileAdapter(profile)
    names = ["NOM", "META", "COLL", "STAT_LIB", "STAT_VAL", "STAT_PCT", "STAT_2_LIB", "STAT_2_VAL"]
    schema = schema_of(*names)
    assert adapter.matches(schema) == 1.0
    old_model = schema_of("ITEM_LBL", "ITEM_COUNT")
    assert adapter.matches(old_model) == 0.0  # l'ancien modèle ne passe plus
    columns = {
        "STAT_LIB": ["ND", "Habitants"],
        "STAT_VAL": [1.0, 2.0],
        "STAT_PCT": [None, None],
        "STAT_2_LIB": ["Autre"] * 2,
        "STAT_2_VAL": [None, None],
    }
    hints = {h.name: h for h in adapter.field_hints(schema, columns)}
    assert hints["NOM"].role is Role.NAME and hints["META"].role is Role.UNKNOWN
    assert hints["STAT_VAL"].role is Role.COUNT and hints["STAT_VAL"].label == "Habitants"
    assert hints["STAT_2_VAL"].role is Role.UNKNOWN
    assert [i.field for i in adapter.indicators(schema, columns)] == ["STAT_VAL"]
    assert adapter.missing_spec(schema).official == (-5.0,)
    assert adapter.missing_spec(schema).official_texts == ("ND",)


def test_registry_exposes_the_missing_codes_of_the_best_adapter_only():
    registry = AdapterRegistry()
    assert registry.cleaning_spec(schema_of("A")) is None
    registry.register(ProfileAdapter())
    names = ["META_SERIES"] + [
        f"ITEM{s}_{k}" for s in ("", "_2", "_3", "_4", "_5") for k in ("LBL", "COUNT", "PERCENT")
    ]
    spec = registry.cleaning_spec(schema_of(*names))
    assert spec.official == (-999999.0, -32768.0) and spec.suggested == (-998.0, -999.0)
    assert registry.cleaning_spec(schema_of("A", "B")) is None
