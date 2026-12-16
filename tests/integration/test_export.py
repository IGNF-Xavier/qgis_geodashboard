import json
import re

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry

from qgis_geodashboard_builder.core.model import Indicator, MapSpec, Source
from qgis_geodashboard_builder.core.templates import territorial_dashboard
from qgis_geodashboard_builder.exporters.manifest import ExportCancelled, ExportError
from qgis_geodashboard_builder.qgis_io.exporter import ExportJob, export_dashboard
from qgis_geodashboard_builder.qgis_io.geometry_export import (
    GeometryExportError,
    prepare_geometries,
)

L93 = QgsCoordinateReferenceSystem("EPSG:2154")


def square(x, y, size=1000.0):
    return QgsGeometry.fromWkt(
        f"POLYGON(({x} {y},{x + size} {y},{x + size} {y + size},{x} {y + size},{x} {y}))")


def grid_layer(make_layer, count=6, secret=True):
    rows = []
    for i in range(count):
        population = 10.0 * (i + 1) if i != 2 else None
        rows.append([f"n{i}", "A" if i % 2 else "B", population, 100, 5 + i, "secret"])
    layer = make_layer("Polygon", "field=NOM:string&field=ZONE:string&field=POP:double"
                                  "&field=ACT:integer&field=CH:integer&field=SECRET:string", rows)
    layer.dataProvider().truncate()
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        feature.setGeometry(square(700000 + 1000 * i, 6600000))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def dash(template="choropleth"):
    spec = MapSpec(template, indicator="pop", classification="quantile", classes=3, palette="sequential")
    if template == "categorical":
        spec = MapSpec(template, field="ZONE", palette="qualitative")
    return territorial_dashboard(
        "Essai", Source("s1", "couche"), spec,
        [Indicator("pop", "Population", "sum", field="POP", unit="hab."),
         Indicator("rate", "Taux", "ratio", numerator="CH", denominator="ACT")],
        filter_field="ZONE", chart_category="ZONE", chart_indicator="pop", table_fields=["NOM", "POP"])


def load_js(path):
    text = path.read_text(encoding="utf-8")
    literal = re.match(r"window\.GD=window\.GD\|\|\{\};window\.GD\.\w+=JSON\.parse\((.*)\);\n$",
                       text, re.S).group(1)
    return json.loads(json.loads(literal))


def test_geometries_are_reprojected_to_wgs84_and_keep_order():
    result = prepare_geometries([square(700000, 6600000), None, square(702000, 6600000)], L93,
                                tolerance_ratio=0)
    items = json.loads(result.json_text)
    assert result.count == 3 and result.empty == 1 and items[1] is None
    lon, lat = items[0]["coordinates"][0][0]
    assert 1 < lon < 8 and 44 < lat < 50
    assert items[2]["coordinates"][0][0][0] > lon
    assert any("sans géométrie" in w for w in result.warnings)


def test_invalid_geometry_is_repaired_and_reported():
    bowtie = QgsGeometry.fromWkt("POLYGON((0 0,10 10,10 0,0 10,0 0))")
    crs = QgsCoordinateReferenceSystem("EPSG:4326")
    result = prepare_geometries([bowtie], crs, tolerance_ratio=0)
    assert result.repaired == 1 and json.loads(result.json_text)[0] is not None
    assert any("réparée" in w for w in result.warnings)


def test_simplification_keeps_one_geometry_per_feature_and_reduces_vertices():
    wavy = [QgsGeometry.fromWkt(
        "POLYGON((" + ",".join(f"{x * 10} {(x % 2) * 0.5 + (0 if x < 100 else 100)}" for x in range(100))
        + ",1000 100,0 100,0 0))") for _ in range(1)]
    plain = prepare_geometries(wavy, QgsCoordinateReferenceSystem("EPSG:3857"), tolerance_ratio=0)
    simple = prepare_geometries(wavy, QgsCoordinateReferenceSystem("EPSG:3857"), tolerance_ratio=0.05)
    assert simple.count == 1 and simple.simplified and simple.vertices < plain.vertices


def test_points_for_proportional_symbols():
    result = prepare_geometries([square(700000, 6600000)], L93, as_points=True)
    assert json.loads(result.json_text)[0]["type"] == "Point"


def test_unknown_crs_is_refused():
    with pytest.raises(GeometryExportError):
        prepare_geometries([square(0, 0)], QgsCoordinateReferenceSystem())


@pytest.mark.parametrize("template", ["choropleth", "categorical"])
def test_full_export(make_layer, tmp_path, template):
    layer = grid_layer(make_layer)
    before = (layer.featureCount(), layer.fields().names(), [f["SECRET"] for f in layer.getFeatures()])
    report = export_dashboard(dash(template), layer, tmp_path / "out")
    assert report.count == 6 and report.size_bytes > 0
    out = tmp_path / "out"
    attributes = load_js(out / "data" / "attributes.js")
    assert set(attributes) == {"POP", "CH", "ACT", "ZONE", "NOM"} and "SECRET" not in attributes
    assert attributes["NOM"] == [f"n{i}" for i in range(6)] and attributes["POP"][2] is None
    descriptor = load_js(out / "data" / "dashboard.js")
    assert descriptor["count"] == 6 and descriptor["map"]["template"] == template
    assert len(load_js(out / "data" / "geometry.js")) == 6
    if template == "choropleth":
        assert descriptor["map"]["counts"][-1] == 1 and len(descriptor["map"]["ranges"]) == 3
    assert "secret" not in "".join(p.read_text(encoding="utf-8") for p in out.rglob("*.js")
                                   if "vendor" not in p.parts)
    after = (layer.featureCount(), layer.fields().names(), [f["SECRET"] for f in layer.getFeatures()])
    assert before == after


def test_proportional_export_uses_points(make_layer, tmp_path):
    export_dashboard(dash("proportional_symbols"), grid_layer(make_layer), tmp_path / "o")
    geometry = load_js(tmp_path / "o" / "data" / "geometry.js")
    assert {g["type"] for g in geometry} == {"Point"}


def test_export_refuses_bad_inputs(make_layer, tmp_path):
    layer = grid_layer(make_layer)
    (tmp_path / "busy").mkdir()
    (tmp_path / "busy" / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(FileExistsError):
        export_dashboard(dash(), layer, tmp_path / "busy")
    wrong = dash()
    wrong.indicators[0].field = "INCONNU"
    with pytest.raises(ExportError, match="absent"):
        export_dashboard(wrong, layer, tmp_path / "o1")
    empty = make_layer("Polygon", "field=POP:double")
    with pytest.raises(ExportError, match="sans entité"):
        export_dashboard(dash(), empty, tmp_path / "o2")
    assert not (tmp_path / "o1").exists() and not (tmp_path / "o2").exists()


def test_hostile_attribute_text_stays_data(make_layer, tmp_path):
    layer = grid_layer(make_layer, count=3)
    layer.startEditing()
    fid = [f.id() for f in layer.getFeatures()][1]
    hostile = "</script><img src=x onerror=alert(1)>"
    layer.changeAttributeValue(fid, layer.fields().indexOf("NOM"), hostile)
    layer.commitChanges()
    export_dashboard(dash(), layer, tmp_path / "o")
    for path in (tmp_path / "o").rglob("*.js"):
        if "vendor" not in path.parts:
            assert "</script" not in path.read_text(encoding="utf-8")
    assert load_js(tmp_path / "o" / "data" / "attributes.js")["NOM"][1].startswith("</script>")


def test_failed_verification_removes_what_was_written(make_layer, tmp_path, monkeypatch):
    from qgis_geodashboard_builder.core.issues import ERROR, Issue
    from qgis_geodashboard_builder.qgis_io import exporter

    monkeypatch.setattr(exporter, "verify_export", lambda folder: [Issue("x", ERROR, "panne", "index.html")])
    target = tmp_path / "o"
    with pytest.raises(ExportError, match="contrôle"):
        export_dashboard(dash(), grid_layer(make_layer), target)
    assert not target.exists() or not any(target.rglob("*"))


def test_export_with_zip_copy(make_layer, tmp_path):
    report = export_dashboard(dash(), grid_layer(make_layer), tmp_path / "o", make_zip=True)
    assert report.zip_path == tmp_path / "o.zip" and report.zip_path.is_file()
    assert not any("SECRET" in w for w in report.warnings)


def test_export_applies_the_saved_cleaning_and_reports_it(make_layer, tmp_path):
    rows = [[f"n{i}", "AB"[i % 2], -999999.0 if i % 3 == 0 else 10.0 * i, 100, 5, "s"] for i in range(9)]
    layer = make_layer("Polygon", "field=NOM:string&field=ZONE:string&field=POP:double"
                                  "&field=ACT:integer&field=CH:integer&field=SECRET:string", rows)
    layer.dataProvider().truncate()
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        feature.setGeometry(square(700000 + 1000 * i, 6600000))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    dashboard = dash()
    dashboard.missing_values = [-999999.0]
    report = export_dashboard(dashboard, layer, tmp_path / "o")
    attributes = load_js(tmp_path / "o" / "data" / "attributes.js")
    assert -999999.0 not in attributes["POP"] and attributes["POP"].count(None) == 3
    assert any("-999999" in w and "manquante" in w for w in report.warnings)
    ranges = load_js(tmp_path / "o" / "data" / "dashboard.js")["map"]["ranges"]
    assert ranges[0][0] > 0                                  # les bornes ignorent le code
    assert [f["POP"] for f in layer.getFeatures()][0] == -999999.0     # couche source intacte


def test_export_converts_numeric_text_fields(make_layer, tmp_path):
    rows = [[f"n{i}", "AB"[i % 2], str(10 * (i + 1)), 100, 5, "s"] for i in range(8)]
    layer = make_layer("Polygon", "field=NOM:string&field=ZONE:string&field=POP:string"
                                  "&field=ACT:integer&field=CH:integer&field=SECRET:string", rows)
    layer.dataProvider().truncate()
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        feature.setGeometry(square(700000 + 1000 * i, 6600000))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    dashboard = dash()
    dashboard.numeric_text = ["POP"]
    export_dashboard(dashboard, layer, tmp_path / "o")
    assert load_js(tmp_path / "o" / "data" / "attributes.js")["POP"][:2] == [10.0, 20.0]


def test_export_blanks_missing_texts_and_reports_them(make_layer, tmp_path):
    zones = ["A", "noInformation", "B", "No Information", "A", "B", "A", "noInformation", "B"]
    rows = [[f"n{i}", zones[i], 10.0 * (i + 1), 100, 5, "s"] for i in range(9)]
    layer = make_layer("Polygon", "field=NOM:string&field=ZONE:string&field=POP:double"
                                  "&field=ACT:integer&field=CH:integer&field=SECRET:string", rows)
    layer.dataProvider().truncate()
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        feature.setGeometry(square(700000 + 1000 * i, 6600000))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    dashboard = dash()
    dashboard.missing_texts = ["noInformation"]
    report = export_dashboard(dashboard, layer, tmp_path / "o")
    attributes = load_js(tmp_path / "o" / "data" / "attributes.js")
    assert attributes["ZONE"].count(None) == 3 and "noInformation" not in attributes["ZONE"]
    assert any("noInformation" in w and "texte" in w for w in report.warnings)
    assert [f["ZONE"] for f in layer.getFeatures()][1] == "noInformation"     # couche source intacte


@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize("template", ["choropleth", "proportional_symbols", "categorical"])
def test_layers_with_one_or_two_entities_still_export_valid_folders(make_layer, tmp_path, count, template):
    layer = grid_layer(make_layer, count=count)
    dashboard = dash(template if template != "proportional_symbols" else "choropleth")
    if template == "proportional_symbols":
        dashboard.map = MapSpec("proportional_symbols", indicator="pop", palette="sequential")
    report = export_dashboard(dashboard, layer, tmp_path / "o")
    assert (tmp_path / "o" / "index.html").is_file()
    attributes = load_js(tmp_path / "o" / "data" / "attributes.js")
    assert len(attributes["NOM"]) == count
    assert not [w for w in report.warnings if "erreur" in w.lower()]


def test_export_writes_readable_labels_for_chosen_fields_only(make_layer, tmp_path):
    zones = ["manufacturingProcessing", "utilities", "resourceExtraction"] * 3
    rows = [[f"n{i}", zones[i], 10.0 * (i + 1), 100, 5, "s"] for i in range(9)]
    layer = make_layer("Polygon", "field=NOM:string&field=ZONE:string&field=POP:double"
                                  "&field=ACT:integer&field=CH:integer&field=SECRET:string", rows)
    layer.dataProvider().truncate()
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        feature.setGeometry(square(700000 + 1000 * i, 6600000))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    dashboard = dash("categorical")
    dashboard.humanize = ["ZONE"]
    report = export_dashboard(dashboard, layer, tmp_path / "o")
    attributes = load_js(tmp_path / "o" / "data" / "attributes.js")
    assert set(attributes["ZONE"]) == {"Manufacturing processing", "Utilities", "Resource extraction"}
    assert attributes["NOM"][0] == "n0"                                   # champ non choisi : intact
    assert any("camelCase" in w for w in report.warnings)
    assert [f["ZONE"] for f in layer.getFeatures()][0] == "manufacturingProcessing"
    categories = load_js(tmp_path / "o" / "data" / "dashboard.js")["map"]["categories"]
    assert "Manufacturing processing" in [c["label"] if isinstance(c, dict) else c for c in categories]


def test_export_writes_the_sources_page_data_without_sharing_the_citation_field(make_layer, tmp_path):
    layer = grid_layer(make_layer)
    dashboard = dash()
    dashboard.sources[0].notes = ["Producteur : mairie", "Édition 2026"]
    dashboard.sources[0].citation_field = "SECRET"
    export_dashboard(dashboard, layer, tmp_path / "o")
    descriptor = load_js(tmp_path / "o" / "data" / "dashboard.js")
    source = descriptor["sources"][0]
    assert source["notes"] == ["Producteur : mairie", "Édition 2026"]
    assert source["citations"] == ["secret"]
    assert "SECRET" not in load_js(tmp_path / "o" / "data" / "attributes.js")     # non diffusé
    html = (tmp_path / "o" / "index.html").read_text(encoding="utf-8")
    assert 'id="tabs"' in html and 'id="sources-box"' in html
    assert [p["id"] for p in descriptor["pages"]] == ["main", "sources"]
    assert descriptor["pages"][1]["components"] == ["sources"]


def test_export_without_notes_keeps_only_the_layer_name_and_refuses_unknown_citation_field(make_layer,
                                                                                         tmp_path):
    layer = grid_layer(make_layer)
    export_dashboard(dash(), layer, tmp_path / "a")
    assert load_js(tmp_path / "a" / "data" / "dashboard.js")["sources"] == [{"id": "s1", "name": "couche"}]
    dashboard = dash()
    dashboard.sources[0].citation_field = "ABSENT"
    with pytest.raises(ExportError, match="citation"):
        export_dashboard(dashboard, layer, tmp_path / "b")
    assert not (tmp_path / "b").exists()


def test_export_reports_volume_above_thresholds(make_layer, tmp_path, monkeypatch):
    from qgis_geodashboard_builder.core import rules

    monkeypatch.setattr(rules, "DEFAULT_RULES", rules.RuleConfig(max_entities=3, max_vertices=10))
    monkeypatch.setattr("qgis_geodashboard_builder.qgis_io.exporter.DEFAULT_RULES", rules.DEFAULT_RULES)
    monkeypatch.setattr("qgis_geodashboard_builder.qgis_io.layer_reader.DEFAULT_RULES", rules.DEFAULT_RULES)
    report = export_dashboard(dash(), grid_layer(make_layer), tmp_path / "o")
    assert any("entités : au-delà de 3" in w for w in report.warnings), report.warnings
    assert any("sommets exportés" in w for w in report.warnings), report.warnings


@pytest.mark.parametrize("cancel_after", [0, 2, 3])
def test_cancelled_job_writes_nothing_and_reports_progress(make_layer, tmp_path, cancel_after):
    layer = grid_layer(make_layer)
    job = ExportJob(dash(), layer, tmp_path / "o")
    calls = []

    def canceled():
        calls.append(1)
        return len(calls) > cancel_after

    with pytest.raises(ExportCancelled):
        job.run(canceled)
    assert not (tmp_path / "o").exists()


def test_job_reports_increasing_progress_up_to_100(make_layer, tmp_path):
    seen = []
    ExportJob(dash(), grid_layer(make_layer), tmp_path / "o").run(progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 100 and len(seen) >= 3


def test_job_checks_the_layer_before_running(make_layer, tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "f.txt").write_text("a", encoding="utf-8")
    with pytest.raises(FileExistsError):
        ExportJob(dash(), grid_layer(make_layer), tmp_path / "x")


def test_export_writes_the_pages_and_the_tab_bar_markup(make_layer, tmp_path):
    layer = grid_layer(make_layer)
    dashboard = territorial_dashboard(
        "Essai", Source("s1", "couche"),
        MapSpec("choropleth", indicator="pop", classification="quantile", classes=3, palette="sequential"),
        [Indicator("pop", "Population", "sum", field="POP", unit="hab.")],
        filter_field="ZONE", chart_category="ZONE", chart_indicator="pop", table_fields=["NOM", "POP"],
        layout="tabs", page_titles={"map": "Géographie"})
    export_dashboard(dashboard, layer, tmp_path / "o")
    pages = load_js(tmp_path / "o" / "data" / "dashboard.js")["pages"]
    assert [(p["id"], p["title"]) for p in pages] == [
        ("map", "Géographie"), ("analysis", "Analyse"), ("sources", "Sources")]
    assert pages[1]["components"] == ["chart", "table"]
    app = (tmp_path / "o" / "assets" / "app.js").read_text(encoding="utf-8")
    assert "showPage" in app and "role" in app


def no_map_dashboard():
    return territorial_dashboard(
        "Sans carte", Source("s1", "table"), None,
        [Indicator("pop", "Population", "sum", field="POP", unit="hab.")],
        filter_field="ZONE", chart_category="ZONE", chart_indicator="pop", table_fields=["NOM", "POP"],
        layout="tabs")


def test_a_table_without_geometry_exports_a_dashboard_without_map(make_layer, tmp_path):
    rows = [[f"n{i}", "AB"[i % 2], 10.0 * (i + 1)] for i in range(5)]
    table = make_layer("None", "field=NOM:string&field=ZONE:string&field=POP:double", rows)
    report = export_dashboard(no_map_dashboard(), table, tmp_path / "out")
    assert report.count == 5
    descriptor = load_js(tmp_path / "out" / "data" / "dashboard.js")
    assert descriptor["map"] is None and descriptor["count"] == 5
    assert load_js(tmp_path / "out" / "data" / "geometry.js") == []
    assert [p["id"] for p in descriptor["pages"]] == ["main", "analysis", "sources"]


def test_a_spatial_layer_without_map_exports_no_geometry(make_layer, tmp_path):
    export_dashboard(no_map_dashboard(), grid_layer(make_layer), tmp_path / "out")
    assert load_js(tmp_path / "out" / "data" / "geometry.js") == []


def test_a_map_on_a_table_without_geometry_is_refused(make_layer, tmp_path):
    table = make_layer("None", "field=NOM:string&field=ZONE:string&field=POP:double&field=CH:integer"
                               "&field=ACT:integer", [["a", "A", 1.0, 1, 2]])
    with pytest.raises(ExportError, match="Pas de carte"):
        export_dashboard(dash(), table, tmp_path / "out")


def test_a_complementary_table_is_exported_beside_the_map_layer(make_layer, tmp_path):
    layer = grid_layer(make_layer)
    rows = [[age, zone, 10 + k, 12 + k, "secret"] for k, age in enumerate(["0-9", "10-19"]) for zone in "AB"]
    table = make_layer("None", "field=AGE:string&field=ZONE_T:string&field=H:integer&field=F:integer"
                               "&field=SECRET:string", rows, name="pyramide")
    d = dash()
    d.sources.append(Source("s2", "pyramide", join_field="ZONE_T", join_to="ZONE"))
    d.indicators.append(Indicator("hab", "Hommes", "sum", field="H", dataset="s2"))
    from qgis_geodashboard_builder.core.model import Component
    d.components.append(Component("chart-2", "chart", {"kind": "pyramid", "category": "AGE", "left": "H",
                                                       "right": "F", "dataset": "s2"}))
    report = export_dashboard(d, layer, tmp_path / "out", tables={"s2": table})
    assert report.count == 6
    tables = load_js(tmp_path / "out" / "data" / "tables.js")
    assert tables["s2"]["count"] == 4 and set(tables["s2"]["columns"]) == {"H", "AGE", "F", "ZONE_T"}
    assert "secret" not in (tmp_path / "out" / "data" / "tables.js").read_text(encoding="utf-8")
    with pytest.raises(ExportError, match="introuvable"):
        export_dashboard(d, layer, tmp_path / "out2")
    assert not (tmp_path / "out2").exists()


@pytest.mark.parametrize("spec", [
    MapSpec("colored_symbols", field="POP", color="CH", classes=3),
    MapSpec("pie", series=["ACT", "CH"]), MapSpec("bars", series=["ACT", "CH"]),
    MapSpec("dots", field="ACT", dot_value=20), MapSpec("bivariate", field="ACT", color="CH"),
], ids=lambda s: s.template)
def test_symbol_and_bivariate_maps_are_exported(make_layer, tmp_path, spec):
    dashboard = dash()
    dashboard.map = spec
    export_dashboard(dashboard, grid_layer(make_layer), tmp_path / "out")
    block = load_js(tmp_path / "out" / "data" / "dashboard.js")["map"]
    assert block["template"] == spec.template
    if spec.template in ("colored_symbols", "pie", "bars"):
        assert len(block["anchors"]) == 6 and 40 < block["anchors"][0][0] < 52      # latitude
    if spec.template == "dots":
        assert [len(p) for p in block["points"]] == [5] * 6


def test_simplification_copes_with_multipart_features():
    """Une commune avec une île ne doit pas faire renoncer à simplifier toute la couche."""
    wavy = ",".join(f"{x * 10} {(x % 2) * 0.5}" for x in range(101))
    mainland = f"(({wavy},1000 100,0 100,0 0))"
    island = "((2000 0,2100 0,2100 100,2000 100,2000 0))"
    shapes = [QgsGeometry.fromWkt(f"MULTIPOLYGON({mainland},{island})"),
              QgsGeometry.fromWkt("POLYGON((0 100,1000 100,1000 200,0 200,0 100))")]
    crs = QgsCoordinateReferenceSystem("EPSG:3857")
    plain = prepare_geometries(shapes, crs, tolerance_ratio=0)
    simple = prepare_geometries(shapes, crs, tolerance_ratio=0.02)
    assert simple.simplified and not simple.warnings and simple.vertices < plain.vertices
    items = json.loads(simple.json_text)
    assert items[0]["type"] == "MultiPolygon" and len(items[0]["coordinates"]) == 2
    assert items[1]["type"] == "Polygon"
