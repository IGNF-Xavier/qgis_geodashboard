"""Sources citées sans doublon et nom du territoire à la place du champ technique « Entite »."""

import pytest
from test_html_export import CLASSES, COLUMNS, dashboard

from qgis_geodashboard_builder.core.model import FieldSpec
from qgis_geodashboard_builder.core.territory import territory_label
from qgis_geodashboard_builder.exporters.manifest import build_payload, field_labels, grouped_references


def test_each_citation_is_listed_once_with_its_layers():
    blocks = [{"name": "Territoires", "notes": ["S_1 : Institut. (2024). Annuaire.", "S_2 : Autre"]},
              {"name": "Âges", "notes": ["Institut. (2024). Annuaire."]},
              {"name": "Sans source"},
              {"name": "Emploi", "citations": ["Autre"], "notes": ["S_2 : Autre"]}]
    assert grouped_references(blocks) == [
        {"text": "S_1 : Institut. (2024). Annuaire.", "layers": ["Territoires", "Âges"]},
        {"text": "S_2 : Autre", "layers": ["Territoires", "Emploi"]}]


@pytest.mark.parametrize(("name", "label"), [
    ("Example Demography Governorates 2024", "Gouvernorat"),
    ("Admin_District_2023", "District"),
    ("communes-exemple", "Commune"),
    ("sous-districts", "Sous-district"),
    ("Régions", "Région"),
    ("Statistiques", "Entité"),
])
def test_territory_label(name, label):
    assert territory_label([name]) == label


def test_the_technical_field_name_is_never_shown():
    d = dashboard()
    d.sources[0].layer_name = "Gouvernorats 2024"
    d.components[2].options["field"] = "Entite"
    assert field_labels(d)["s1"]["Entite"] == "Gouvernorat"
    d.fields.append(FieldSpec("s1", "Entite", label="Mohafazah"))
    assert field_labels(d)["s1"]["Entite"] == "Mohafazah"
    other = dashboard()
    assert "Entite" not in str(build_payload(other, COLUMNS, 4, CLASSES)["dashboard"]["fieldLabels"])
