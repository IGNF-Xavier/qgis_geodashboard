"""Règles de thèmes d'un profil appliquées par la proposition (Python de QGIS requis)."""

import pytest

pytest.importorskip("qgis.core")
from qgis_geodashboard_builder.profiles.profile import build  # noqa: E402


def test_theme_rules_come_from_the_profile():
    from qgis_geodashboard_builder.profiles.propose import _pyramid, split_groups

    profile, problems = build({"themes": {"separator": " | ", "totalWords": ["ensemble"], "minGroup": 3}})
    assert problems == []
    rows = [
        {"Libelle": f"Commerce | {n}", "Valeur": v, "Court": n, "Rang": i}
        for i, (n, v) in enumerate([("Ensemble", 90.0), ("Asie", 40.0), ("Europe", 30.0), ("Afrique", 20.0)])
    ]
    themes, totals = split_groups(rows, "Valeur", profile.themes)
    assert [h for h, _ in themes] == ["Commerce"] and [t["Court"] for t in totals] == ["Ensemble"]
    ages = [
        {"Libelle": f"{who} {a} ans", "Valeur": float(i), "Rang": n}
        for n, (who, a, i) in enumerate(
            (w, a, i) for a, i in (("0-9", 1), ("10-19", 2), ("20-29", 3)) for w in ("Hommes", "Femmes")
        )
    ]
    pairs, used, pair = _pyramid(ages, build({})[0].themes)
    assert (
        [p[0] for p in pairs] == ["0-9", "10-19", "20-29"]
        and len(used) == 6
        and pair.strip.endswith("ans\\s*$")
    )
