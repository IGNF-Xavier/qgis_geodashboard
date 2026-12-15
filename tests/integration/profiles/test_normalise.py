"""Normalisation d'une couche statistique en couche large ou table longue (Python de QGIS requis)."""

import pytest

pytest.importorskip("qgis.core")
from qgis.core import (  # noqa: E402
    NULL,
    QgsFeature,
    QgsField,  # noqa: E402
    QgsGeometry,
    QgsPointXY,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QMetaType  # noqa: E402

from qgis_geodashboard_builder.profiles.normalise import is_profile_layer, normalise, save  # noqa: E402
from qgis_geodashboard_builder.profiles.profile import load_profile  # noqa: E402
from tests.unit.profiles.test_adapter import build_columns  # noqa: E402

PROFILE = load_profile()[0]


def stat_layer(count=12, with_geometry=True):
    columns = build_columns()
    columns["ITEM_SRC_TEXT"] = ["Source A"] * count
    # des noms de champ de type ITEM_LBL plantent l'analyse d'une URI mémoire : champs ajoutés ensuite
    layer = QgsVectorLayer("Polygon?crs=EPSG:4326" if with_geometry else "None", "Gouvernorats", "memory")
    layer.dataProvider().addAttributes(
        [
            QgsField(n, QMetaType.Type.Double if n.endswith(("COUNT", "PERCENT")) else QMetaType.Type.QString)
            for n in columns
        ]
    )
    layer.updateFields()
    features = []
    for i in range(count):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([columns[n][i] for n in columns])
        if with_geometry:
            feature.setGeometry(
                QgsGeometry.fromPolygonXY(
                    [[QgsPointXY(i, 0), QgsPointXY(i + 1, 0), QgsPointXY(i + 1, 1), QgsPointXY(i, 0)]]
                )
            )
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def test_is_profile_layer():
    assert is_profile_layer(stat_layer(), PROFILE)
    other = QgsVectorLayer("Point?field=a:int", "x", "memory")
    assert not is_profile_layer(other, PROFILE)


def test_territories_become_a_wide_layer_with_geometry(tmp_path):
    result = normalise(stat_layer(), PROFILE)
    assert result.kind == "large" and result.layer.featureCount() == 12
    names = [f.name() for f in result.layer.fields()]
    assert names == [
        "Entite",
        "Male 00-09 years old",
        "Total unemployment rate (%)",
        "Female 00-09 years old",
    ]
    stored = save(result, tmp_path / "n.gpkg", True)
    assert stored.isValid() and stored.featureCount() == 12 and stored.geometryType() == 2
    first = next(stored.getFeatures())
    assert first["Entite"] == "District 0" and first["Male 00-09 years old"] == 100.0


def test_single_entity_becomes_a_long_table():
    result = normalise(stat_layer(count=1), PROFILE)
    assert result.kind == "longue"
    rows = [f.attributes() for f in result.layer.getFeatures()]
    assert [r[0] for r in rows] == [
        "Male 00-09 years old",
        "Total unemployment rate",
        "Female 00-09 years old",
    ]
    assert rows[1][1] == NULL and rows[1][2] == 3.0  # pourcentage seul conservé


def test_citation_is_kept_by_source_identifier():
    result = normalise(stat_layer(), PROFILE)
    assert result.citations == {"SRC_001": "Source A"}


def test_citation_is_found_through_the_source_registry():
    layer = stat_layer(count=3)
    layer.dataProvider().addAttributes(
        [QgsField("SRC_ID", QMetaType.Type.QString), QgsField("SRC_TEXT", QMetaType.Type.QString)]
    )
    layer.updateFields()
    layer.startEditing()
    for feature in layer.getFeatures():
        layer.changeAttributeValue(feature.id(), layer.fields().indexOf("SRC_ID"), "SRC_001")
        layer.changeAttributeValue(feature.id(), layer.fields().indexOf("SRC_TEXT"), "Registre")
    layer.commitChanges()
    assert normalise(layer, PROFILE).citations["SRC_001"] in ("Registre", "Source A")
