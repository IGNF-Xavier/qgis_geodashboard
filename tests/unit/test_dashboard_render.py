"""Dashboard affiché : territoire, cartes comparées, légendes, lignes écartées, libellés et hauteurs
(navigateur sans fenêtre). Ignoré si Node.js ou un navigateur Chromium (Chrome, Edge) est introuvable."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_pyramid_render import BROWSERS, NODES

from qgis_geodashboard_builder.core.charts import compute_chart
from qgis_geodashboard_builder.core.hierarchy import build_tree
from qgis_geodashboard_builder.core.model import (
    Component,
    Dashboard,
    FieldSpec,
    Frame,
    Indicator,
    Interaction,
    MapSpec,
    Page,
    Role,
    Source,
)
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.hierarchy import hierarchy_block
from qgis_geodashboard_builder.exporters.manifest import build_payload

PROBE = Path(__file__).resolve().parents[1] / "e2e" / "probe.mjs"
LONG = "Équipement des petites collectivités éloignées"
SPEC = {"rootLabel": "Pays", "finest": {"label": "Commune", "name": "NOM"},
        "levels": [{"id": "reg", "label": "Région", "layerName": "r", "code": "code", "name": "nom"}],
        "paths": [{"id": "admin", "finestParent": "reg", "steps": [{"level": "reg"}]}]}
LEVELS = {"reg": {"code": ["N", "S"], "nom": ["Nord", "Sud"]}}
MAIN = {"NOM": ["a", "b", "c", "d"], "REG": ["N", "N", "S", "S"], "reg": ["N", "N", "S", "S"],
        "POP": [10, 20, 30, 40], "SURF": [1.0, 2.0, 3.0, 4.0]}
TABLE = {"CAT": [LONG, "Santé", "Total"], "PART": [75.0, 25.0, 100.0],
         "AN": ["2018", "2015", "2017"], "DE": ["Fonds A", "Fonds A", "Fonds B"],
         "VERS": [LONG, "Santé", LONG]}


def square(x, y):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]]}


def series(field):
    return [{"label": field, "field": field}]


def dashboard():
    charts = {
        "pie": {"kind": "grouped", "category": "CAT", "series": series("PART"), "display": "pie",
                "exclude": ["Total"]},
        "line": {"kind": "grouped", "category": "AN", "series": series("PART"), "display": "line"},
        "sankey": {"kind": "sankey", "origin": "DE", "destination": "VERS", "value": "PART"},
        "matrix": {"kind": "matrix", "origin": "DE", "destination": "VERS", "value": "PART"},
        "bars": {"kind": "grouped", "category": "CAT", "series": series("PART"), "exclude": ["Total"]},
    }
    components = [Component("map", "map", {}), Component("legend", "legend", {}),
                  Component("map-2", "map", {"field": "SURF", "shared": False, "title": "Surface"})]
    components += [Component(cid, "chart", {**o, "dataset": "t"}) for cid, o in charts.items()]
    d = Dashboard("t", sources=[Source("s1", "communes"), Source("t", "national")],
                  map=MapSpec("choropleth", field="POP", classification="quantile", classes=2,
                              palette="sequential"),
                  components=components, indicators=[Indicator("n", "N", "count")], hierarchy=SPEC)
    frames = {"pie": Frame(0, 0, 6, 14), "bars": Frame(6, 0, 6, 14), "line": Frame(0, 14, 12, 7),
              "sankey": Frame(0, 21, 6, 8), "matrix": Frame(6, 21, 6, 8)}
    d.pages = [Page("carte", "Carte", ["map", "legend", "map-2"]),
               Page("national", "National", list(charts), frames=frames)]
    return d


SCRIPT = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 400));
  const bar = () => !document.getElementById("territory").hidden;
  const legends = () => [...document.querySelectorAll("#legend, .extra-map .legend-content")]
    .map((l) => [...l.querySelectorAll(".key span")].map((s) => s.textContent));
  const out = { territory: bar(), maps: GDApp.mapsState(), legends: legends(),
                svg: (geodashboardMapSvg().match(/<path/g) || []).length };
  GDLevels.go([0]); await wait();
  out.north = { maps: GDApp.mapsState(), legends: legends() };
  GDApp.showPage(1); await wait();
  out.national = bar();
  const tile = (id) => document.getElementById("tile-" + id);
  out.pie = [...tile("pie").querySelectorAll(".pie-legend div")].map((d) => d.textContent);
  out.bars = [...tile("bars").querySelectorAll(".group-label")].map((d) => d.textContent);
  out.line = [...tile("line").querySelectorAll("text.value")].map((t) => t.textContent);
  out.sankey = [...tile("sankey").querySelectorAll("svg > text")].map((t) => t.textContent).join(" ");
  out.matrix = tile("matrix").querySelector("th").textContent;
  const rows = (id) => Number(tile(id).style.getPropertyValue("--h"));
  out.rows = { pie: rows("pie"), bars: rows("bars") };
  out.scroll = ["pie", "bars", "sankey", "matrix"].filter((id) => {
    const body = tile(id).querySelector(".tile-body");
    return body.scrollHeight > body.clientHeight + 1;
  });
  // accessibilité : ordre de la page = ordre à l'écran, tableaux et dessins nommés, navigation entre pages
  GDApp.showPage(1); await wait();
  const boxes = [...document.querySelectorAll("main .tile")].filter((t) => !t.hidden)
    .map((t) => t.getBoundingClientRect());
  out.a11y = {
    ordered: boxes.every((b, k) => !k || b.top > boxes[k - 1].top + 5 || b.left > boxes[k - 1].left),
    scopes: [...tile("matrix").querySelectorAll("th")].every((th) => th.getAttribute("scope")),
    table: tile("matrix").querySelector("table").getAttribute("aria-labelledby"),
    drawing: tile("pie").querySelector("svg").getAttribute("aria-label"),
    current: [...document.querySelectorAll("#tabs button")].map((b) => b.getAttribute("aria-current")),
    heading: document.getElementById("page-title").textContent,
  };
  // menu des exports : fermé, ouvert au premier choix, refermé par Échap avec le focus rendu au bouton
  const more = tile("pie").querySelector(".menu-button"), list = tile("pie").querySelector(".menu-list");
  more.click(); await wait();
  out.menu = { open: !list.hidden && more.getAttribute("aria-expanded") === "true",
    choices: [...list.querySelectorAll("button")].map((b) => b.textContent),
    first: document.activeElement === list.querySelector("button") };
  list.querySelector("button").dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  out.menu.closed = list.hidden && document.activeElement === more;
  // molette au-dessus de la carte : la page défile ; Ctrl + molette ou carte agrandie : zoom
  GDApp.showPage(0); await wait();
  const wheel = async (init) => {
    const e = new WheelEvent("wheel", Object.assign({ deltaY: -300, bubbles: true, cancelable: true }, init));
    document.querySelector("#map .leaflet-map-pane").dispatchEvent(e); await wait();
    return { zoom: GDApp.mapsState()[0].zoom, kept: e.defaultPrevented };
  };
  out.wheel = { start: GDApp.mapsState()[0].zoom, plain: await wheel({}) };
  out.wheel.hint = document.querySelector("#map .wheel-hint").classList.contains("shown");
  out.wheel.ctrl = await wheel({ ctrlKey: true });
  document.querySelector("#map-tile .expand").click(); await wait();
  const grown = GDApp.mapsState()[0].zoom;
  out.wheel.expanded = await wheel({});
  out.wheel.grown = grown;
  document.querySelector("#map-tile .expand").click(); await wait();
  // infobulle sans la souris : la liste l'ouvre et la fait lire
  GDLevels.go([]); await wait();
  const reader = document.querySelector("#map-tile select.reader");
  out.reader = { names: [...reader.options].map((o) => o.textContent) };
  reader.value = "0"; reader.dispatchEvent(new Event("change")); await wait();
  out.reader.shown = [...document.querySelectorAll("#map .leaflet-tooltip b")].map((b) => b.textContent);
  out.reader.read = document.getElementById("tooltip-read").textContent;
  // motifs : graphiques et pastilles hachurés, image de la carte sans motif de canevas, retour aux couleurs
  const toggle = document.getElementById("patterns");
  const marks = () => ({ pressed: toggle.getAttribute("aria-pressed"),
    shapes: document.querySelectorAll('main [fill^="url(#gd-p-"]').length,
    swatches: document.querySelectorAll("main [data-gd-css]").length,
    patterns: document.querySelectorAll(".gd-defs pattern").length });
  toggle.click(); await wait();
  GDApp.showPage(1); await wait(); out.marked = marks();
  GDApp.showPage(0); await wait(); out.markedSvg = geodashboardMapSvg();
  GDApp.showPage(1); toggle.click(); await wait(); out.plain = marks();
  return out;
})()"""


def test_the_exported_dashboard_behaves(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    d = dashboard()
    columns = {k: MAIN[k] for k in ("NOM", "POP", "SURF")}
    from qgis_geodashboard_builder.core.classification import ClassificationResult

    def classes(values):
        return ClassificationResult("quantile", 2, [(values[0], values[1]), (values[1], values[2])],
                                    [2, 2, 0], ())

    payload = build_payload(d, columns, 4, classes([10.0, 25.0, 40.0]), tables={"t": TABLE},
                            own={"map-2": classes([1.0, 2.5, 4.0])})
    tree = build_tree(SPEC, LEVELS, MAIN)
    shapes = {"reg": [square(0, 0), square(2, 0)]}
    payload["dashboard"]["hierarchy"] = hierarchy_block(
        d, tree, MAIN, LEVELS, shapes, lambda v, m, w, t: classes([min(v), sum(v) / len(v), max(v)]))
    target = tmp_path / "out"
    html_folder.write_export(target, payload, json.dumps([square(x, 0) for x in (0, 1, 2, 3)]))
    script = tmp_path / "probe.js"
    script.write_text(SCRIPT, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]

    # territoire : proposé avec les cartes, pas avec les seules données nationales
    assert seen["territory"] and not seen["national"]
    # la carte comparée suit le niveau affiché, puis le territoire choisi
    assert [m["units"] for m in seen["maps"]] == [2, 2]
    assert [(m["units"], m["layers"]) for m in seen["north"]["maps"]] == [(0, 2), (0, 2)]
    assert seen["svg"] >= 2                                       # l'export SVG dessine les unités
    # effectifs de légende : ceux du territoire
    for legend in seen["north"]["legends"]:
        counts = [int(text.rsplit("(", 1)[1].rstrip(")")) for text in legend]
        assert sum(counts) == 2, seen["north"]["legends"]

    # lignes écartées : même résultat que le calcul de référence
    for cid in ("pie", "bars"):
        expected = compute_chart(d.components[[c.id for c in d.components].index(cid)].options, TABLE)
        assert expected.categories == [LONG, "Santé"]
    assert seen["bars"] == [LONG, "Santé"]
    assert seen["pie"] == [f"{LONG} : 75", "Santé : 25"]          # pas de « 75 (75 %) »
    assert len(seen["line"]) == 3, seen["line"]                   # une valeur par point
    assert "…" not in seen["sankey"] and "éloignées" in seen["sankey"]
    assert seen["matrix"] == "DE \\ VERS"
    # hauteur : les tuiles hautes de 14 rangées prennent celle de leur contenu, sans défilement
    assert seen["rows"]["pie"] == seen["rows"]["bars"] < 14, seen["rows"]
    assert not seen["scroll"]
    a11y = seen["a11y"]
    assert a11y["ordered"] and a11y["scopes"] and a11y["table"], a11y
    assert "Tableau" in a11y["drawing"] and a11y["heading"] == "National"
    assert a11y["current"] == [None, "page"]
    menu = seen["menu"]
    assert menu["open"] and menu["first"] and menu["closed"], menu
    assert menu["choices"] == ["Données (CSV, tableur)", "Image vectorielle (SVG)", "Image (PNG)"]
    wheel = seen["wheel"]
    assert wheel["plain"] == {"zoom": wheel["start"], "kept": False} and wheel["hint"], wheel
    assert wheel["ctrl"]["zoom"] > wheel["start"] and wheel["ctrl"]["kept"], wheel
    assert wheel["expanded"]["zoom"] > wheel["grown"], wheel
    reader = seen["reader"]
    assert reader["names"] == ["Infobulle…", "Nord", "Sud"], reader
    assert reader["shown"] == ["Nord"] and reader["read"].startswith("Nord"), reader
    assert seen["marked"]["pressed"] == "true" and seen["marked"]["shapes"] >= 2, seen["marked"]
    assert seen["marked"]["swatches"] >= 2 and seen["marked"]["patterns"] >= 1, seen["marked"]
    assert "object" not in seen["markedSvg"] and "<path" in seen["markedSvg"]
    assert seen["plain"] == {"pressed": "false", "shapes": 0, "swatches": 0,
                             "patterns": seen["marked"]["patterns"]}, seen["plain"]


PICKER = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 300));
  const picker = () => document.querySelector(".entity-picker");
  const change = () => picker().dispatchEvent(new Event("change"));
  const choose = async (v) => { picker().value = v; change(); await wait(); };
  const status = () => document.getElementById("status").textContent;
  const seen = () => ({ selected: GDApp.state().selected, value: picker().value, status: status(),
    tile: picker().closest(".tile").id });
  const out = { options: [...picker().options].map((o) => o.textContent), start: seen() };
  await choose("2"); out.chosen = seen(); out.card = document.querySelector(".card b").textContent;
  GDApp.clickLayer(0); await wait(); out.clicked = seen();
  GDApp.showPage(1); await wait(); out.other = document.getElementById("status").textContent;
  GDApp.showPage(0); await wait(); await choose(""); out.cleared = seen();
  return out;
})()"""


def test_an_entity_can_be_chosen_without_the_mouse(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    d = Dashboard("t", sources=[Source("s1", "communes")],
                  fields=[FieldSpec("s1", "NOM", Role.NAME)],
                  map=MapSpec("choropleth", field="POP", classification="quantile", classes=2,
                              palette="sequential"),
                  components=[Component("map", "map", {}), Component("legend", "legend", {}),
                              Component("n", "indicator", {"indicator": "total"}),
                              Component("table", "table", {"fields": ["NOM", "POP"]})],
                  interactions=[Interaction("map", "select", ["n", "table"])],
                  indicators=[Indicator("total", "Population", "sum", field="POP")])
    d.pages = [Page("carte", "Carte", ["map", "legend", "n"]), Page("liste", "Liste", ["table"])]
    from qgis_geodashboard_builder.core.classification import ClassificationResult

    columns = {"NOM": ["Zulu", "Alpha", "Mike", "Alpha"], "POP": [10, 20, 30, 40]}
    classes = ClassificationResult("quantile", 2, [(10.0, 25.0), (25.0, 40.0)], [2, 2, 0], ())
    payload = build_payload(d, columns, 4, classes)
    assert payload["dashboard"]["nameField"] == "NOM"
    target = tmp_path / "out"
    html_folder.write_export(target, payload, json.dumps([square(x, 0) for x in (0, 1, 2, 3)]))
    script = tmp_path / "picker.js"
    script.write_text(PICKER, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]
    # homonymes numérotés
    assert seen["options"] == ["Toutes les entités", "Alpha", "Alpha (2)", "Mike", "Zulu"]
    assert seen["start"]["selected"] == -1 and seen["start"]["tile"] == "map-tile"
    assert seen["chosen"]["selected"] == 2 and "1 entité" in seen["chosen"]["status"] and seen["card"] == "30"
    assert seen["clicked"]["selected"] == 0 and seen["clicked"]["value"] == "0"    # la liste suit le clic
    assert "1 entité" not in seen["other"]                                         # propre à l'onglet
    assert seen["cleared"]["selected"] == -1 and "4 / 4" in seen["cleared"]["status"]
