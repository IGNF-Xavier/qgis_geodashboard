import json

import pytest
from qgis.core import QgsProject, QgsVectorLayer

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.model import Dashboard, FieldSpec, Role, Source
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.qgis_io.project_store import (
    AMBIGUOUS,
    FOUND,
    MISSING,
    find_layer,
    load_from_project,
    save_to_project,
)


def dashboard():
    return Dashboard(title="Essai", sources=[Source("s1", "communes")],
                     fields=[FieldSpec("s1", "POP", Role.COUNT, "habitants", True)])


def test_save_and_load_round_trip():
    project = QgsProject()
    assert load_from_project(project) is None
    save_to_project(dashboard(), project)
    assert load_from_project(project) == dashboard()
    assert project.isDirty()


def test_each_project_keeps_its_own_dashboard():
    first, second = QgsProject(), QgsProject()
    save_to_project(dashboard(), first)
    assert load_from_project(second) is None


def test_unreadable_entry_raises_a_config_error():
    project = QgsProject()
    project.writeEntry(project_store.SCOPE, project_store.KEY, "{pas du json")
    with pytest.raises(config.ConfigError):
        load_from_project(project)
    project.writeEntry(project_store.SCOPE, project_store.KEY, json.dumps({"format": "autre"}))
    with pytest.raises(config.ConfigError):
        load_from_project(project)


def add(project, layer):
    project.addMapLayer(layer, False)
    return layer


def test_find_layer_statuses(make_layer):
    project = QgsProject()
    source = Source("s1", "communes")
    assert find_layer(source, project).status == MISSING
    layer = add(project, make_layer("Polygon", "field=v:double", [[1.0]], name="communes"))
    match = find_layer(source, project)
    assert (match.status, match.layer) == (FOUND, layer)
    add(project, make_layer("Polygon", "field=v:double", [[1.0]], name="communes"))
    ambiguous = find_layer(source, project)
    assert ambiguous.status == AMBIGUOUS and ambiguous.layer is None
    assert len(ambiguous.candidates) == 2


def test_find_layer_uses_the_path_to_break_a_tie(tmp_path):
    point = '{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"v":1},' \
            '"geometry":{"type":"Point","coordinates":[0,0]}}]}'
    project = QgsProject()
    layers = {}
    for name in ("a_communes.geojson", "b_communes.geojson"):
        path = tmp_path / name
        path.write_text(point, encoding="utf-8")
        layers[name] = add(project, QgsVectorLayer(str(path), "communes", "ogr"))
        assert layers[name].isValid()
    wanted = Source("s1", "communes", "ogr", "data/b_communes.geojson")
    match = find_layer(wanted, project)
    assert match.status == FOUND and match.layer is layers["b_communes.geojson"]
    assert find_layer(Source("s1", "communes"), project).status == AMBIGUOUS
