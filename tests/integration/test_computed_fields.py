"""Champs calculés (expressions QGIS) et totaux d'une table liée (1-N), jusqu'au dossier exporté."""

import json
import zipfile

import pytest
from qgis.core import (
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
    QgsRelation,
    QgsVectorLayer,
)

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.computed import aggregate
from qgis_geodashboard_builder.core.model import (
    Component,
    Computed,
    Dashboard,
    FieldSpec,
    Indicator,
    MapSpec,
    Role,
    Source,
)
from qgis_geodashboard_builder.qgis_io import workspace
from qgis_geodashboard_builder.qgis_io.computed import evaluate
from qgis_geodashboard_builder.qgis_io.exporter import ExportError, export_dashboard
from qgis_geodashboard_builder.qgis_io.series import SeriesJob


def layer(name, fields, rows, geometry="Polygon"):
    built = QgsVectorLayer(f"{geometry}?crs=EPSG:4326&" + "&".join(f"field={f}" for f in fields), name,
                           "memory")
    features = []
    for k, row in enumerate(rows):
        feature = QgsFeature(built.fields())
        if geometry == "Polygon":
            feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(k, 0, k + 0.9, 1)))
        feature.setAttributes(row)
        features.append(feature)
    built.dataProvider().addFeatures(features)
    assert built.featureCount() == len(rows)
    return built


@pytest.fixture
def project():
    project = QgsProject.instance()
    project.clear()
    zones = layer("zones", ["code:string(4)", "dep:string(4)", "pop:integer", "actifs:integer"],
                  [["a", "1", 100, 40], ["b", "1", 200, 90], ["c", "2", 300, 150]])
    schools = layer("ecoles", ["zone:string(4)", "eleves:integer"],
                    [["a", 30], ["a", 50], ["b", None], ["x", 99]], "NoGeometry")
    project.addMapLayers([zones, schools])
    yield project
    project.clear()


def zones_of(project):
    return project.mapLayersByName("zones")[0]


PART = Computed("part", '"actifs" / "pop" * 100')
NUMBER = Computed("nb_ecoles", layer="ecoles", key="zone", match="code", operation="count")
PUPILS = Computed("eleves", layer="ecoles", key="zone", match="code", operation="sum", field="eleves")


def ordered(found, layer_):
    order = {f["code"]: f.id() for f in layer_.getFeatures()}
    return {name: [values.get(order[c]) for c in "abc"] for name, values in found.items()}


def test_totals_of_a_related_table():
    rows = [("a", 30), ("a", 50), ("b", None), (None, 7), ("x", 99)]
    assert aggregate(rows, "count") == ({"a": 2, "b": 1, "x": 1}, 0)
    assert aggregate(rows, "sum") == ({"a": 80, "b": None, "x": 99}, 0)
    assert aggregate(rows, "mean") == ({"a": 40, "b": None, "x": 99}, None)
    assert aggregate(rows, "min")[0]["a"] == 30 and aggregate(rows, "max")[0]["a"] == 50


def test_expressions_and_totals_are_evaluated(project):
    zones = zones_of(project)
    specs = [PART, NUMBER, PUPILS, Computed("surface", "$area / 1000000"),
             Computed("part_totale", '"pop" / sum("pop")')]
    found, problems = evaluate(zones, specs, project=project)
    assert not problems
    values = ordered(found, zones)
    assert values["part"] == [40.0, 45.0, 50.0]
    assert values["nb_ecoles"] == [2, 1, 0]
    assert values["eleves"] == [80, None, 0]                    # sans école : zéro ; non renseigné : vide
    assert all(area > 100 for area in values["surface"])        # ellipsoïdale, comme la calculatrice
    assert values["part_totale"] == pytest.approx([1 / 6, 2 / 6, 3 / 6])
    assert zones.fields().names() == ["code", "dep", "pop", "actifs"]       # la couche n'est pas modifiée


def test_a_relation_of_the_project_is_readable_in_an_expression(project):
    zones, schools = zones_of(project), project.mapLayersByName("ecoles")[0]
    relation = QgsRelation()
    relation.setId("r")
    relation.setName("écoles")
    relation.setReferencingLayer(schools.id())
    relation.setReferencedLayer(zones.id())
    relation.addFieldPair("zone", "code")
    project.relationManager().addRelation(relation)
    found, problems = evaluate(zones, [Computed("n", "relation_aggregate('r', 'sum', \"eleves\")")],
                               project=project)
    assert not problems and ordered(found, zones)["n"][0] == 80


@pytest.mark.parametrize("spec, word", [
    (Computed("x", '"pop" +'), "invalide"),
    (Computed("x", '"inconnu" * 2'), "inconnu"),
    (Computed("pop", '"actifs"'), "déjà"),
    (Computed("x", layer="absente", key="zone", match="code", operation="count"), "introuvable"),
    (Computed("x", layer="ecoles", key="zone", match="code", operation="sum", field="zone"), "nombres"),
    (Computed("x", layer="ecoles", key="nulle", match="code", operation="count"), "nulle"),
])
def test_a_field_that_cannot_be_computed_is_explained(project, spec, word):
    found, problems = evaluate(zones_of(project), [spec], project=project)
    assert not found and len(problems) == 1 and word in problems[0] and spec.name in problems[0]


def dashboard(*computed):
    return Dashboard(
        "t", sources=[Source("s1", "zones")],
        fields=[FieldSpec("s1", "code", Role.NAME), FieldSpec("s1", "part", Role.RATE),
                FieldSpec("s1", "eleves", Role.COUNT)],
        indicators=[Indicator("n", "Élèves", "sum", "eleves")],
        map=MapSpec("choropleth", field="part", classification="quantile", classes=2),
        components=[Component("map", "map"), Component("n", "indicator", {"indicator": "n"}),
                    Component("table", "table", {"fields": ["code", "part", "eleves"]})],
        computed=list(computed))


def data(folder, name):
    text = (folder / "data" / f"{name}.js").read_text(encoding="utf-8")
    literal = text[text.index("JSON.parse(") + len("JSON.parse("):]
    return json.loads(json.JSONDecoder().raw_decode(literal)[0])


def test_computed_fields_reach_the_exported_folder(project, tmp_path):
    export_dashboard(dashboard(PART, PUPILS), zones_of(project), tmp_path / "out", project=project)
    columns = data(tmp_path / "out", "attributes")
    rows = dict(zip(columns["code"], zip(columns["part"], columns["eleves"], strict=True), strict=True))
    assert rows == {"a": (40.0, 80), "b": (45.0, None), "c": (50.0, 0)}


def test_export_stops_on_a_field_that_cannot_be_computed(project, tmp_path):
    with pytest.raises(ExportError, match="part"):
        export_dashboard(dashboard(Computed("part", '"rien"'), PUPILS), zones_of(project),
                         tmp_path / "out", project=project)
    assert not (tmp_path / "out").exists()


def test_the_configuration_keeps_computed_fields():
    text = config.dumps(dashboard(PART, NUMBER, PUPILS))
    assert config.loads(text).computed == [PART, NUMBER, PUPILS]
    assert config.ignored_keys(text) == []
    raw = json.loads(text)
    raw["computed"][0]["layerName"] = "ecoles"
    with pytest.raises(config.ConfigError):
        config.loads(json.dumps(raw))


def test_a_series_computes_on_the_whole_layer(project, tmp_path):
    share = Computed("part", '"pop" / sum("pop") * 100')
    SeriesJob(dashboard(share, PUPILS), zones_of(project), "dep", tmp_path / "out", project=project).run()
    first, second = data(tmp_path / "out" / "1", "attributes"), data(tmp_path / "out" / "2", "attributes")
    assert dict(zip(first["code"], first["eleves"], strict=True)) == {"a": 80, "b": None}
    assert second["code"] == ["c"] and second["part"] == [50.0]  # sa part du total général, pas 100 %


def test_the_working_folder_takes_the_related_table_along(project, tmp_path):
    zones, schools = zones_of(project), project.mapLayersByName("ecoles")[0]
    saved = dashboard(PART, PUPILS)
    workspace.save(saved, {"s1": zones, "computed-0": schools}, tmp_path / "travail", project)
    project.clear()
    opened = workspace.load(tmp_path / "travail", project)
    assert not opened.missing and opened.dashboard.computed == [PART, PUPILS]
    found, problems = evaluate(opened.layers["s1"], opened.dashboard.computed, project=project)
    assert not problems and ordered(found, opened.layers["s1"])["eleves"] == [80, None, 0]


def test_zip_of_the_series_is_readable(project, tmp_path):
    job = SeriesJob(dashboard(PART, PUPILS), zones_of(project), "dep", tmp_path / "out", make_zip=True,
                    project=project)
    with zipfile.ZipFile(job.run().zip_path) as archive:
        assert "out/index.html" in archive.namelist()
