"""Proposition de dashboard à partir de couches normalisées (Python de QGIS requis)."""

import pytest

pytest.importorskip("qgis.core")
from qgis.core import QgsFeature, QgsField, QgsGeometry, QgsPointXY, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtCore import QMetaType  # noqa: E402

from qgis_geodashboard_builder.profiles.normalise import Result, normalise, save  # noqa: E402
from qgis_geodashboard_builder.profiles.profile import load_profile  # noqa: E402
from qgis_geodashboard_builder.profiles.propose import Table, build, split_groups  # noqa: E402
from qgis_geodashboard_builder.profiles.reader import humanize  # noqa: E402

PROFILE = load_profile()[0]


def stat_layer(name, labels, count, geometry):
    """Couche statistique synthétique : `labels` = [(libellé, valeur ou None, pourcentage ou None)]."""
    names = ["AREA_NAME", "META_SERIES"]
    for k in range(1, len(labels) + 1):
        prefix = "ITEM" if k == 1 else f"ITEM_{k}"
        names += [f"{prefix}_LBL", f"{prefix}_COUNT", f"{prefix}_PERCENT"]
    layer = QgsVectorLayer("Polygon?crs=EPSG:4326" if geometry else "None", name, "memory")
    layer.dataProvider().addAttributes(
        [
            QgsField(
                n, QMetaType.Type.QString if n.endswith(("LBL", "SERIES", "NAME")) else QMetaType.Type.Double
            )
            for n in names
        ]
    )
    layer.updateFields()
    for i in range(count):
        feature = QgsFeature(layer.fields())
        row = [f"Zone {i}", "Stats"]
        for label, value, percent in labels:
            row += [label, None if value is None else value + i, -999999.0 if percent is None else percent]
        feature.setAttributes([*row[:2], *[x if x is not None else -999999.0 for x in row[2:]]])
        if geometry:
            feature.setGeometry(
                QgsGeometry.fromPolygonXY(
                    [[QgsPointXY(i, 0), QgsPointXY(i + 1, 0), QgsPointXY(i + 1, 1), QgsPointXY(i, 0)]]
                )
            )
        layer.dataProvider().addFeatures([feature])
    return layer


def test_groups_split_by_theme_and_totals_are_set_aside():
    rows = [
        {"Libelle": f"Imports by region: {n}", "Valeur": v, "Pourcentage": None, "Court": n, "Rang": i}
        for i, (n, v) in enumerate(
            [("Total imports by region", 100.0), ("Asia", 40.0), ("Europe", 35.0), ("Africa", 25.0)]
        )
    ]
    themes, totals = split_groups(rows, "Valeur")
    assert [h for h, _ in themes] == ["Imports by region"] and len(themes[0][1]) == 3
    assert [t["Court"] for t in totals] == ["Total imports by region"]


def test_humanize():
    assert humanize("ZI170S_3_LaborMarketCountry2019") == "Labor Market Country 2019"


def test_proposal_has_map_charts_landmarks_and_sources(tmp_path):
    territories = stat_layer(
        "Zones", [("Total population", 100.0, None), ("Share of women", None, 48.0)], 5, True
    )
    country = stat_layer(
        "Pays",
        [
            ("Total population", 1000.0, None),
            ("Male 0-9 years old", 10.0, None),
            ("Male 10-19 years old", 12.0, None),
            ("Male 20-29 years old", 9.0, None),
            ("Female 0-9 years old", 11.0, None),
            ("Female 10-19 years old", 13.0, None),
            ("Female 20-29 years old", 8.0, None),
        ],
        1,
        False,
    )
    tables = []
    for position, layer in enumerate((territories, country)):
        result = normalise(layer, PROFILE)
        stored = save(result, tmp_path / "n.gpkg", position == 0)
        tables.append(Table(f"t{position + 1}", layer.name(), stored, result.kind, {}))
    proposal = build(tables, tmp_path / "d.gpkg", "Essai")
    ids = {c.id: c for c in proposal.dashboard.components}
    assert [p.title for p in proposal.dashboard.pages][:2] == ["Accueil", "Territoires"]
    assert "about-text" in ids and "Territoire : 5 entités" in ids["about-facts"].options["text"]
    assert any(c.options.get("kind") == "pyramid" for c in ids.values())
    assert "reperes" in proposal.layers and proposal.layers["reperes"].featureCount() == 1
    assert proposal.dashboard.pages[-1].title == "Sources"
    assert proposal.layers["s1"].featureCount() == 5
    assert Result  # import conservé pour les futures vérifications
