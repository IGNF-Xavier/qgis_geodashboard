"""Profils multiples : motif de champs, disposition par colonnes, fichiers utilisateur, règles de thèmes."""

import json
import random

from qgis_geodashboard_builder.profiles.profile import best_profile, build, load_profiles, slots_of
from qgis_geodashboard_builder.profiles.reader import read_rows

COMPACT = {
    "id": "compact",
    "fieldPattern": r"^S(?P<n>\d+)(?P<role>[LVP])$",
    "collectionField": "",
    "slotSuffixes": {
        "label": "L",
        "count": "V",
        "percent": "P",
        "source": "Z",
        "estimate": "Y",
        "citation": "X",
    },
    "minSlots": 2,
    "nameFields": ["NOM"],
    "missingNumbers": [-1],
}


def test_field_pattern_reads_any_naming_in_any_order():
    profile, problems = build(COMPACT)
    assert problems == []
    names = ["S10L", "S2V", "S1L", "S1V", "S1P", "S2L", "S10V", "NOM", "AUTRE", "S3V"]
    random.Random(4).shuffle(names)
    slots = slots_of(profile, tuple(names))
    assert [s.order for s in slots] == [1, 2, 10]  # numéros, pas position ; S3V sans libellé ignoré
    values = {
        "S1L": "Habitants",
        "S1V": 5.0,
        "S1P": -1.0,
        "S2L": "Taux",
        "S2V": None,
        "S10L": "Autre",
        "S10V": 7.0,
        "S3V": 9.0,
    }
    rows = read_rows(names, lambda n: values.get(n), profile)
    assert [(r.order, r.label, r.value) for r in rows] == [(1, "Habitants", 5.0), (10, "Autre", 7.0)]


def test_new_fields_and_codes_are_tolerated():
    profile, _ = build({})
    names = ("META_SERIES", "ITEM_LBL", "ITEM_COUNT", "ITEM_NOUVEAU", "ITEM_31_LBL", "ITEM_31_COUNT")
    assert [s.order for s in slots_of(profile, names)] == [1, 31]
    rows = read_rows(
        names, {"ITEM_LBL": "x", "ITEM_COUNT": -9999.0, "ITEM_31_LBL": "y", "ITEM_31_COUNT": 3.0}.get, profile
    )
    assert [r.label for r in rows] == ["y"]  # -9999 : code manquant du profil


def test_invalid_pattern_without_role_group_is_ignored():
    profile, problems = build({"fieldPattern": r"^S(?P<n>\d+)$"})
    assert profile.field_pattern == "" and any("fieldPattern" in p for p in problems)
    assert build({"fieldPattern": "("})[1]


def test_columns_layout_turns_numeric_fields_into_statistics():
    profile, problems = build(
        {
            "id": "cols",
            "layout": "columns",
            "collectionField": "",
            "nameFields": ["NOM"],
            "columns": {"exclude": ["^CODE"], "minColumns": 2},
        }
    )
    assert problems == []
    names = ["NOM", "OBJECTID", "CODE_INSEE", "POP_2020", "CHOM_PCT", "AGE_MOY"]
    assert profile.score(names) == 0.5 and profile.score(["NOM", "A"]) == 0.0
    aliases = {"POP_2020": "Population 2020", "CHOM_PCT": "Chômage"}
    row = {"POP_2020": 10.0, "CHOM_PCT": 7.5, "AGE_MOY": None, "CODE_INSEE": 33.0}
    rows = read_rows(names, row.get, profile, aliases)
    assert [(r.label, r.value, r.percent) for r in rows] == [
        ("Population 2020", 10.0, None),
        ("Chômage", None, 7.5),
    ]


def test_user_directory_adds_models_and_overrides_by_identifier(tmp_path):
    (tmp_path / "compact.json").write_text(json.dumps(COMPACT), encoding="utf-8")
    (tmp_path / "example-statistics.json").write_text(
        json.dumps({"id": "example-statistics", "maxFields": 20}), encoding="utf-8"
    )
    (tmp_path / "casse.json").write_text("pas du json", encoding="utf-8")
    profiles, problems = load_profiles(tmp_path)
    assert (
        set(profiles) == {"example-statistics", "compact"} and profiles["example-statistics"].max_fields == 20
    )
    assert (
        profiles["example-statistics"].suffix("percent") == "PERCENT"
    )  # le reste du profil livré est conservé
    assert any("casse.json" in p for p in problems)
    best, score = best_profile(profiles, ["S1L", "S1V", "S2L", "S2V", "NOM"])
    assert best.id == "compact" and score == 1.0
    stat_names = [
        "META_SERIES",
        *[f"ITEM{s}_{k}" for s in ("", "_2", "_3", "_4", "_5") for k in ("LBL", "COUNT")],
    ]
    assert best_profile(profiles, stat_names)[0].id == "example-statistics"
    assert best_profile(profiles, ["A", "B"])[0] is None
