from qgis_geodashboard_builder.core.charts import default_title


def test_automatic_title_uses_field_labels():
    names = {"REGION": "Région", "TAUX": "Taux de chômage"}
    assert default_title({"kind": "bar", "category": "REGION"}, "Entités", names) == "Entités par Région"
    assert default_title({"kind": "histogram", "x": "TAUX"}, None, names) == "Distribution de Taux de chômage"
    assert default_title({"kind": "scatter", "x": "A", "y": "TAUX"}, None, names) == "Taux de chômage selon A"
