import json
import zipfile

import pytest

from qgis_geodashboard_builder.core.classification import ClassificationResult
from qgis_geodashboard_builder.core.issues import errors
from qgis_geodashboard_builder.core.model import Indicator, MapSpec, Source
from qgis_geodashboard_builder.core.templates import territorial_dashboard
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import build_payload, plan_export
from qgis_geodashboard_builder.exporters.verify import read_data_file, sha256, verify_export
from qgis_geodashboard_builder.exporters.zip_export import zip_folder

COLUMNS = {"POP": [10, 20, 30, 40], "ZONE": ["A", "B", "A", "B"], "NOM": list("abcd"), "SECRET": list("wxyz")}
CLASSES = ClassificationResult("quantile", 2, [(10.0, 25.0), (25.0, 40.0)], [2, 2, 0], ())


@pytest.fixture
def dash():
    return territorial_dashboard(
        "T", Source("s1", "communes"),
        MapSpec("choropleth", indicator="pop", classification="quantile", classes=2, palette="sequential"),
        [Indicator("pop", "Population", "sum", field="POP")], filter_field="ZONE",
        table_fields=["NOM", "POP"])


@pytest.fixture
def export(tmp_path, dash):
    target = tmp_path / "out"
    html_folder.write_export(target, build_payload(dash, COLUMNS, 4, CLASSES), "[null,null,null,null]")
    return target


def codes(folder):
    return {i.code for i in verify_export(folder)}


def test_a_fresh_export_is_clean(export):
    assert verify_export(export) == []


def test_manifest_lists_hashes_without_local_paths(export, tmp_path):
    manifest = json.loads((export / "geodashboard-export.json").read_text(encoding="utf-8"))
    assert manifest["generator"]["name"] and manifest["generator"]["version"]
    assert manifest["sources"] == ["communes"] and set(manifest["sha256"]) == set(manifest["files"])
    assert manifest["sha256"]["index.html"] == sha256(export / "index.html")
    assert str(tmp_path) not in json.dumps(manifest)


def test_tampered_file_is_detected(export):
    (export / "assets" / "app.js").write_text("alert(1)", encoding="utf-8")
    assert "hash_mismatch" in codes(export)


def test_extra_and_missing_files_are_detected(export):
    (export / "extra.txt").write_text("x", encoding="utf-8")
    (export / "data" / "geometry.js").unlink()
    assert {"unlisted_file", "missing_file"} <= codes(export)


def test_network_reference_in_engine_is_an_error(export):
    path = export / "assets" / "app.js"
    text = path.read_text(encoding="utf-8")
    path.write_text(text + "\nfetch('https://exemple.org/x');\n", encoding="utf-8")
    manifest_path = export / "geodashboard-export.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"]["assets/app.js"] = sha256(path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert codes(export) == {"network_reference"}


def test_missing_csp_is_detected(export):
    path = export / "index.html"
    text = path.read_text(encoding="utf-8").replace("Content-Security-Policy", "X")
    path.write_text(text, encoding="utf-8")
    assert "no_csp" in codes(export)


def test_modified_vendor_library_is_detected(export):
    (export / "assets" / "vendor" / "leaflet.js").write_text("evil()", encoding="utf-8")
    assert "vendor_modified" in codes(export)


def test_undeclared_field_in_attributes_is_detected(export):
    path = export / "data" / "attributes.js"
    shared = read_data_file(path)
    shared["SECRET"] = COLUMNS["SECRET"]
    path.write_text(html_folder.js_assignment("attributes", json.dumps(shared)), encoding="utf-8")
    assert "fields_mismatch" in codes(export)


def test_local_path_in_a_file_is_reported(export):
    path = export / "index.html"
    path.write_text(path.read_text(encoding="utf-8") + "<!-- C:\\Users\\moi\\donnees -->", encoding="utf-8")
    assert "local_path" in codes(export)


def test_missing_manifest(tmp_path):
    assert codes(tmp_path) == {"no_manifest"}
    (tmp_path / "geodashboard-export.json").write_text("{", encoding="utf-8")
    assert codes(tmp_path) == {"bad_manifest"}
    assert errors(verify_export(tmp_path))


def test_plan_names_shared_and_kept_fields(dash):
    plan = plan_export(dash, COLUMNS, 4)
    assert plan.fields == ("POP", "ZONE", "NOM") and plan.not_shared == ("SECRET",)
    assert plan.attribute_bytes > 0 and plan.count == 4


def test_zip_copy(export, tmp_path):
    archive = zip_folder(export)
    assert archive == tmp_path / "out.zip"
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
    assert "out/index.html" in names and "out/geodashboard-export.json" in names
    with pytest.raises(FileExistsError):
        zip_folder(export)
