import datetime
from dataclasses import replace

import pytest
from qgis.core import NULL, QgsApplication, QgsVectorLayer
from qgis.PyQt.QtCore import QDate, QDateTime

from qgis_geodashboard_builder.core.model import Geometry
from qgis_geodashboard_builder.qgis_io import layer_reader
from qgis_geodashboard_builder.qgis_io.layer_reader import (
    LayerError,
    ReadColumnsTask,
    check_layer,
    describe_layer,
    read_columns,
    to_python,
)

ALL_TYPES = ("field=i:integer&field=l:long&field=d:double&field=s:string"
             "&field=b:boolean&field=dt:date&field=dtt:datetime")


def codes(info):
    return {issue.code for issue in check_layer(info)}


@pytest.mark.parametrize("geometry, expected", [
    ("Polygon", Geometry.POLYGON), ("Point", Geometry.POINT), ("LineString", Geometry.LINE),
    ("None", None),
])
def test_geometry_kinds(make_layer, geometry, expected):
    info = describe_layer(make_layer(geometry, "field=v:double", [[1.0]]))
    assert info.geometry is expected and info.valid and info.feature_count == 1
    assert info.crs_authid == ("" if geometry == "None" else "EPSG:2154")


def test_field_kinds(make_layer):
    info = describe_layer(make_layer("Polygon", ALL_TYPES))
    assert {f.name: f.kind for f in info.fields} == {
        "i": "int", "l": "int", "d": "float", "s": "text", "b": "bool", "dt": "date",
        "dtt": "datetime"}
    assert info.field("d").kind == "float" and info.field("absent") is None


def test_layer_checks(make_layer, tmp_path):
    assert codes(describe_layer(make_layer("Polygon", "field=v:double", [[1.0], [2.0], [3.0]]))) == set()
    assert "no_geometry" in codes(describe_layer(make_layer("None", "field=v:double", [[1.0]])))
    assert "lines_unsupported" in codes(describe_layer(make_layer("LineString", "field=v:double", [[1.0]])))
    assert "empty_layer" in codes(describe_layer(make_layer("Polygon", "field=v:double")))
    assert "no_crs" in codes(describe_layer(make_layer("Polygon", "field=v:double", [[1.0]], crs="")))
    broken = QgsVectorLayer(str(tmp_path / "absent.gpkg"), "cassée", "ogr")
    info = describe_layer(broken)
    assert not info.valid and codes(info) == {"invalid_layer"}


def test_describe_rejects_non_layers():
    with pytest.raises(LayerError):
        describe_layer("pas une couche")


def test_to_python_conversions():
    assert to_python(NULL) is None and to_python(None) is None
    assert to_python(0) == 0 and to_python(0.0) == 0.0
    assert to_python(False) is False
    assert to_python("") is None and to_python("  ") is None and to_python(" a ") == " a "
    assert to_python(QDate(2024, 1, 2)) == datetime.date(2024, 1, 2)
    assert to_python(QDateTime(2024, 1, 2, 3, 4, 5)) == datetime.datetime(2024, 1, 2, 3, 4, 5)
    assert to_python(QDate()) is None and to_python(QDateTime()) is None


def test_read_columns_values_and_nulls(make_layer):
    rows = [
        [1, 2**40, 1.5, "x", True, QDate(2024, 1, 2), QDateTime(2024, 1, 2, 3, 4, 5)],
        [None] * 7,
        [0, 0, 0.0, "", False, QDate(2025, 12, 31), QDateTime(2025, 12, 31, 0, 0, 0)],
    ]
    layer = make_layer("Polygon", ALL_TYPES, rows)
    columns = read_columns(layer, ["i", "l", "d", "s", "b", "dt", "dtt"])
    assert columns["i"] == [1, None, 0]
    assert columns["l"] == [2**40, None, 0]
    assert columns["d"] == [1.5, None, 0.0]
    assert columns["s"] == ["x", None, None]                # texte vide : une valeur absente
    assert columns["b"] == [True, None, False]
    assert columns["dt"] == [datetime.date(2024, 1, 2), None, datetime.date(2025, 12, 31)]
    assert columns["dtt"][0] == datetime.datetime(2024, 1, 2, 3, 4, 5) and columns["dtt"][1] is None


def test_only_requested_columns_are_returned_in_requested_order(make_layer):
    layer = make_layer("Polygon", "field=a:integer&field=b:integer", [[1, 2], [3, 4]])
    assert list(read_columns(layer, ["b", "a"])) == ["b", "a"]
    assert read_columns(layer, ["b"]) == {"b": [2, 4]}


def test_unknown_field_and_invalid_layer_are_refused(make_layer, tmp_path):
    layer = make_layer("Polygon", "field=a:integer", [[1]])
    with pytest.raises(LayerError, match="inconnu"):
        read_columns(layer, ["a", "zzz"])
    with pytest.raises(LayerError, match="inconnu"):
        ReadColumnsTask(layer, ["zzz"])
    with pytest.raises(LayerError):
        read_columns(QgsVectorLayer(str(tmp_path / "absent.gpkg"), "x", "ogr"), ["a"])


def test_reading_leaves_the_source_layer_untouched(make_layer):
    layer = make_layer("Polygon", "field=a:integer", [[1], [2], [3]])
    layer.selectByIds([2])
    before = (layer.featureCount(), layer.subsetString(), layer.isEditable(),
              list(layer.selectedFeatureIds()), layer.fields().names())
    read_columns(layer, ["a"])
    after = (layer.featureCount(), layer.subsetString(), layer.isEditable(),
             list(layer.selectedFeatureIds()), layer.fields().names())
    assert before == after
    assert [f["a"] for f in layer.getFeatures()] == [1, 2, 3]


def run_task(task):
    QgsApplication.taskManager().addTask(task)
    assert task.waitForFinished(20000)
    QgsApplication.processEvents()      # livre les rappels `finished` du fil principal


def test_task_reads_in_the_background_and_calls_back(make_layer):
    layer = make_layer("Polygon", "field=a:integer&field=s:string", [[i, f"n{i}"] for i in range(50)])
    received = []
    task = ReadColumnsTask(layer, ["a", "s"], on_done=received.append)
    run_task(task)
    assert len(received) == 1
    assert received[0]["a"] == list(range(50)) and received[0]["s"][3] == "n3"
    assert received[0] == read_columns(layer, ["a", "s"])


def test_task_reports_errors_instead_of_raising(make_layer, monkeypatch):
    layer = make_layer("Polygon", "field=a:integer", [[1]])

    def boom(*args, **kwargs):
        raise RuntimeError("panne")

    monkeypatch.setattr(layer_reader, "_collect", boom)
    errors, done = [], []
    task = ReadColumnsTask(layer, ["a"], on_done=done.append, on_error=errors.append)
    run_task(task)
    assert done == [] and errors == ["RuntimeError: panne"]


def test_task_can_be_canceled(make_layer):
    rows = [[i] for i in range(5000)]
    layer = make_layer("Polygon", "field=a:integer", rows)
    done = []
    task = ReadColumnsTask(layer, ["a"], on_done=done.append)
    task.cancel()
    task.run()
    assert task.columns is None and done == []


@pytest.mark.parametrize("count, expected", [(1, True), (2, True), (3, False)])
def test_layers_with_one_or_two_entities_get_a_warning_not_an_error(make_layer, count, expected):
    layer = make_layer("Polygon", "field=v:double", [[float(i)] for i in range(count)])
    info = describe_layer(layer)
    assert ("few_entities" in codes(info)) is expected
    assert not [i for i in check_layer(info) if i.severity == "error"]


def test_volume_warning_is_given_above_the_threshold_only_and_never_blocks():
    from qgis_geodashboard_builder.core.rules import DEFAULT_RULES

    limit = DEFAULT_RULES.max_entities
    base = describe_layer(
        QgsVectorLayer("Polygon?crs=EPSG:2154&field=v:double", "x", "memory"))
    for count, expected in ((limit, False), (limit + 1, True)):
        info = replace(base, feature_count=count)
        issues = check_layer(info)
        assert ("large_layer" in {i.code for i in issues}) is expected
        assert not [i for i in issues if i.severity == "error"]
    message = next(i.message for i in check_layer(replace(base, feature_count=12345))
                   if i.code == "large_layer")
    assert "12 345" in message and "10 000" in message
