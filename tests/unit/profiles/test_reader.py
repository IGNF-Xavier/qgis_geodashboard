"""Lecteur à emplacements (sans QGIS) : lignes, pourcentages seuls, disposition large, noms lisibles."""

from qgis_geodashboard_builder.profiles.profile import load_profile, slots_of
from qgis_geodashboard_builder.profiles.reader import (
    MAX_FIELDS,
    Row,
    short_label,
    to_wide,
    values_of,
)
from tests.unit.profiles.test_adapter import build_columns

PROFILE = load_profile()[0]


def test_slots_found_in_order():
    assert [s.order for s in slots_of(PROFILE, tuple(build_columns()))] == [1, 2, 3, 4, 5, 6]


def test_rows_keep_percent_only_and_drop_empty_or_undescribed():
    entities = values_of(build_columns(), PROFILE)
    rows = entities[0]
    assert [r.order for r in rows] == [1, 2, 5]  # 3 : décrit sans valeur, 4 : « No data »
    assert rows[0].value == 100.0 and rows[0].percent is None
    assert rows[1].value is None and rows[1].percent == 3.0  # taux : pourcentage seul
    assert rows[0].source == "SRC_001"


def test_extra_missing_code_is_dropped():
    columns = {"ITEM_LBL": ["Total"], "ITEM_COUNT": [-9999.0], "ITEM_PERCENT": [4.0]}
    (rows,) = values_of(columns, PROFILE)
    assert rows == [Row(1, "Total", None, 4.0, "")]


def test_wide_layout_has_one_readable_column_per_statistic():
    wide = to_wide(values_of(build_columns(), PROFILE))
    assert [c for c, *_ in wide.columns] == [
        "Male 00-09 years old",
        "Total unemployment rate (%)",
        "Female 00-09 years old",
    ]
    assert wide.records[3]["Total unemployment rate (%)"] == 3.3
    assert wide.sources[1] == "SRC_001"


def test_duplicate_labels_stay_unique_and_no_label_is_ever_truncated():
    long_text = (
        "Population of Eastern Orthodox; Ethnic European (e.g. Greek, Russian) and Arabic Orthodox, "
        "Old Believer, Paulician/Bogomil, True Orthodox. The number one is X"
    )
    entities = [[Row(1, "Same", 1.0, None), Row(2, "Same", 2.0, None), Row(3, long_text, 3.0, None)]]
    names = [c for c, *_ in to_wide(entities).columns]
    assert len(set(names)) == 3 and names[1].endswith("[2]")
    assert names[2] == long_text and "…" not in "".join(names)  # ni coupé en phrase, ni abrégé
    assert short_label("  a   b  ") == "a b" and short_label(long_text) == long_text
    assert short_label(long_text, 20).endswith("…")  # seule une limite explicite coupe


def test_field_limit_is_respected_and_reported():
    entities = [[Row(k, f"Statistique {k}", float(k), float(k)) for k in range(1, 31)]]
    wide = to_wide(entities)
    assert len(wide.columns) == MAX_FIELDS and len(wide.dropped) == 60 - MAX_FIELDS
