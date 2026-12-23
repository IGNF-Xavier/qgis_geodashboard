import json
import re
from pathlib import Path

import pytest

from qgis_geodashboard_builder.core.classification import ClassificationResult
from qgis_geodashboard_builder.core.model import Component, Indicator, MapSpec, Source
from qgis_geodashboard_builder.core.templates import territorial_dashboard
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import ExportError, build_payload

COLUMNS = {
    "POP": [10, 20, None, 40], "ZONE": ["A", "B", "A", None], "NOM": ["a", "b", "</script><b>c", "d"],
    "SECRET": ["x", "y", "z", "w"],
}
CLASSES = ClassificationResult("quantile", 2, [(10.0, 20.0), (20.0, 40.0)], [2, 1, 1], ())


def dashboard(template="choropleth", **kwargs):
    spec = MapSpec(template, indicator="pop", classification="quantile", classes=2, palette="sequential")
    if template == "categorical":
        spec = MapSpec(template, field="ZONE", palette="qualitative")
    return territorial_dashboard("Titre <i>", Source("s1", "communes"), spec,
                                 [Indicator("pop", "Population", "sum", field="POP")],
                                 filter_field="ZONE", table_fields=["NOM", "POP"], **kwargs)


def test_only_declared_fields_are_shared():
    payload = build_payload(dashboard(), COLUMNS, 4, CLASSES)
    assert set(payload["attributes"]) == {"POP", "ZONE", "NOM"}
    assert "SECRET" not in json.dumps(payload)


def test_choropleth_block():
    block = build_payload(dashboard(), COLUMNS, 4, CLASSES)["dashboard"]["map"]
    assert block["values"] == [10.0, 20.0, None, 40.0]
    assert block["ranges"] == [[10.0, 20.0], [20.0, 40.0]] and len(block["colors"]) == 2
    assert block["counts"] == [2, 1, 1]


def test_categorical_block_and_too_many_categories():
    block = build_payload(dashboard("categorical"), COLUMNS, 4)["dashboard"]["map"]
    assert block["categories"] == ["A", "B"] and block["values"][3] is None
    many = {**COLUMNS, "ZONE": [str(i) for i in range(13)] * 1}
    with pytest.raises(ExportError, match="modalités"):
        build_payload(dashboard("categorical"), {k: v[:1] * 13 if k != "ZONE" else many["ZONE"]
                                                 for k, v in COLUMNS.items()}, 13)


def test_proportional_block_has_a_maximum():
    block = build_payload(dashboard("proportional_symbols"), COLUMNS, 4)["dashboard"]["map"]
    assert block["maxValue"] == 40.0 and block["maxRadius"] > 0


def test_errors():
    with pytest.raises(ExportError, match="classification"):
        build_payload(dashboard(), COLUMNS, 4, None)
    with pytest.raises(ExportError, match="absent"):
        build_payload(dashboard(), {"POP": [1]}, 1, CLASSES)
    with pytest.raises(ExportError, match="valeurs pour"):
        build_payload(dashboard(), COLUMNS, 5, CLASSES)


def test_non_finite_numbers_and_dates_become_json_safe():
    import datetime
    columns = {**COLUMNS, "POP": [float("nan"), float("inf"), 1.5, datetime.date(2024, 1, 2)]}
    shared = build_payload(dashboard(), columns, 4, CLASSES)["attributes"]["POP"]
    assert shared == [None, None, 1.5, "2024-01-02"]
    json.dumps(shared, allow_nan=False)


def test_js_assignment_cannot_break_out_of_a_script():
    hostile = json.dumps(["</script><script>alert(1)</script>", "<!-- x", "a\u2028b\u2029c"])
    text = html_folder.js_assignment("x", hostile)
    assert "</" not in text and "<!--" not in text and "\u2028" not in text and "\u2029" not in text
    assert text.startswith("window.GD=window.GD||{};window.GD.x=JSON.parse(") and text.endswith(");\n")


def test_write_export_layout_and_manifest(tmp_path):
    payload = build_payload(dashboard(), COLUMNS, 4, CLASSES)
    target = tmp_path / "out"
    html_folder.write_export(target, payload, '[null,null,null,null]')
    files = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    assert files == {"index.html", "assets/app.js", "assets/a11y.js", "assets/hierarchy.js",
                     "assets/style.css",
                     "assets/vendor/leaflet.js",
                     "assets/vendor/leaflet.css", "assets/vendor/LICENSE-leaflet.txt",
                     "data/dashboard.js", "data/attributes.js", "data/geometry.js", "data/tables.js",
                     "geodashboard-export.json"}
    manifest = json.loads((target / "geodashboard-export.json").read_text(encoding="utf-8"))
    assert manifest["fields"] == ["POP", "ZONE", "NOM"] and manifest["count"] == 4
    assert set(manifest["files"]) == files - {"geodashboard-export.json"}
    index = (target / "index.html").read_text(encoding="utf-8")
    assert "<title>Titre &lt;i&gt;</title>" in index
    assert "SECRET" not in "".join(p.read_text(encoding="utf-8") for p in target.rglob("*.js")
                                   if "vendor" not in p.parts)


def test_export_makes_no_network_reference(tmp_path):
    payload = build_payload(dashboard(), COLUMNS, 4, CLASSES)
    html_folder.write_export(tmp_path / "o", payload, "[null,null,null,null]")
    own = [tmp_path / "o" / "index.html", tmp_path / "o" / "assets" / "app.js",
           tmp_path / "o" / "assets" / "style.css"]
    for path in own:
        assert not re.search(r"https?://|//cdn|@import", path.read_text(encoding="utf-8")), path.name


def test_existing_non_empty_folder_is_never_overwritten(tmp_path):
    payload = build_payload(dashboard(), COLUMNS, 4, CLASSES)
    (tmp_path / "keep.txt").write_text("à garder", encoding="utf-8")
    with pytest.raises(FileExistsError):
        html_folder.write_export(tmp_path, payload, "[]")
    assert (tmp_path / "keep.txt").read_text(encoding="utf-8") == "à garder"
    html_folder.write_export(tmp_path / "new", payload, "[]")


def test_web_engine_files_exist():
    root = Path(html_folder.WEB_ROOT)
    for name in ("index.html", "app.js", "style.css", "vendor/leaflet.js"):
        assert (root / name).is_file()


def test_distinct_citations_are_cleaned_ordered_and_bounded():
    from qgis_geodashboard_builder.exporters.manifest import (
        MAX_CITATION_CHARS,
        MAX_CITATIONS,
        distinct_citations,
    )

    assert distinct_citations(["  A  b ", None, "", "A b", "C", 5]) == ["A b", "C", "5"]
    many = [f"s{i}" for i in range(MAX_CITATIONS + 20)]
    assert len(distinct_citations(many)) == MAX_CITATIONS
    assert len(distinct_citations(["x" * 2000])[0]) == MAX_CITATION_CHARS


def test_volume_thresholds_are_the_documented_ones():
    from qgis_geodashboard_builder.core.rules import DEFAULT_RULES

    assert (DEFAULT_RULES.max_entities, DEFAULT_RULES.max_vertices) == (10_000, 500_000)


def test_complementary_tables_are_written_with_only_the_fields_used(tmp_path):

    from qgis_geodashboard_builder.exporters.verify import read_data_file, verify_export
    d = dashboard()
    d.sources.append(Source("s2", "pyramide", join_field="ZONE_T", join_to="ZONE"))
    d.indicators.append(Indicator("hab", "Habitants", "sum", field="H", dataset="s2"))
    d.components.append(Component("chart-2", "chart", {
        "kind": "pyramid", "category": "AGE", "left": "H", "right": "F", "dataset": "s2"}))
    table = {"AGE": ["0-9", "10-19"], "H": [1, 2], "F": [3, 4], "ZONE_T": ["A", "B"], "SECRET": ["x", "y"]}
    payload = build_payload(d, COLUMNS, 4, CLASSES, tables={"s2": table})
    assert payload["tables"]["s2"]["count"] == 2
    assert set(payload["tables"]["s2"]["columns"]) == {"H", "AGE", "F", "ZONE_T"}
    assert "H" not in payload["attributes"] and "ZONE" in payload["attributes"]
    target = tmp_path / "out"
    html_folder.write_export(target, payload, "[null,null,null,null]")
    assert verify_export(target) == []
    assert "SECRET" not in (target / "data" / "tables.js").read_text(encoding="utf-8")
    tables = read_data_file(target / "data" / "tables.js")
    assert tables["s2"]["columns"]["AGE"] == ["0-9", "10-19"]
    source = payload["dashboard"]["sources"][1]
    assert source == {"id": "s2", "name": "pyramide", "join": {"field": "ZONE_T", "to": "ZONE"}}
    with pytest.raises(ExportError, match="non lue"):
        build_payload(d, COLUMNS, 4, CLASSES)


def test_text_and_image_tiles_are_exported_without_the_local_path(tmp_path):
    from qgis_geodashboard_builder.core import config
    from qgis_geodashboard_builder.core.decor import image_problem
    from qgis_geodashboard_builder.core.model import Frame
    from qgis_geodashboard_builder.exporters.verify import read_data_file, verify_export
    logo = tmp_path / "secret-dir" / "logo-mairie.png"
    logo.parent.mkdir()
    logo.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    d = dashboard()
    title = {"style": "title", "text": "Bilan <b>2026</b>", "align": "center"}
    d.components += [Component("text-1", "text", title),
                     Component("image-1", "image", {"file": str(logo), "alt": "Logo"})]
    d.pages[0].components += ["text-1", "image-1"]
    d.pages[0].frames = {"text-1": Frame(0, 0, 12, 1, locked=True)}
    again = config.loads(config.dumps(d))
    assert again.pages[0].frames["text-1"].locked
    assert image_problem(str(logo)) == "" and "introuvable" in image_problem(str(tmp_path / "x.png"))
    assert "format" in image_problem(str(tmp_path / "x.exe"))
    payload = build_payload(d, COLUMNS, 4, CLASSES)
    target = tmp_path / "out"
    html_folder.write_export(target, payload, "[null,null,null,null]")
    assert verify_export(target) == []
    assert (target / "assets" / "img" / "1.png").read_bytes() == logo.read_bytes()
    text = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert "secret-dir" not in text and "logo-mairie" not in text
    components = read_data_file(target / "data" / "dashboard.js")["components"]
    image = next(c for c in components if c["id"] == "image-1")
    assert image["options"] == {"src": "assets/img/1.png", "alt": "Logo"}


def test_filter_tiles_are_exported_with_their_targets_and_fields_shared():
    from qgis_geodashboard_builder.core import config, wizard
    from qgis_geodashboard_builder.core.templates import required_fields
    d = dashboard()
    d.components.append(Component("filter-1", "filter", {"fields": ["NOM"], "targets": ["map"]}))
    d.pages[0].components.append("filter-1")
    again = config.loads(config.dumps(d))
    assert "NOM" in required_fields(again)
    payload = build_payload(again, COLUMNS, 4, CLASSES)
    tile = next(c for c in payload["dashboard"]["components"] if c["id"] == "filter-1")
    assert tile["options"] == {"fields": ["NOM"], "targets": ["map"]}
    assert "filter-1" in payload["dashboard"]["pages"][0]["frames"]
    saved = wizard.restore(again)
    assert [x["id"] for x in saved.decor] == ["filter-1"] and saved.decor[0]["page"] == d.pages[0].id
