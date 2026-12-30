"""Cliquer une valeur d'un graphique ou une ligne de tableau : le même filtre que la liste, un second clic
l'annule, au clavier aussi. Navigateur sans fenêtre ; ignoré s'il est absent."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_pyramid_render import BROWSERS, FIREFOX, NODES

from qgis_geodashboard_builder.core.charts import check_options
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
from qgis_geodashboard_builder.exporters.manifest import build_payload

PROBE = Path(__file__).resolve().parents[1] / "e2e" / "probe.mjs"
NAMES = [f"E{i}" for i in range(1, 9)]
COLUMNS = {"nom": NAMES, "quartier": ["Nord", "Nord", "Sud", "Sud", "Sud", "Est", "Est", None],
           "type": ["A", "B", "A", "B", "A", "B", "A", "B"], "h": [1, 2, 3, 4, 5, 6, 7, 8],
           "f": [8, 7, 6, 5, 4, 3, 2, 1], "vide": [None] * 8}


def series(*fields):
    return [{"label": f, "field": f} for f in fields]


CHARTS = {
    "barres": {"kind": "bar", "category": "quartier", "indicator": "n"},
    "groupes": {"kind": "grouped", "category": "type", "series": series("h")},
    "empile": {"kind": "stacked", "category": "type", "series": series("h", "f")},
    "pyramide": {"kind": "pyramid", "category": "quartier", "left": "h", "right": "f"},
    "parts": {"kind": "grouped", "category": "type", "series": series("h"), "display": "pie"},
    "courbe": {"kind": "grouped", "category": "quartier", "series": series("h"), "display": "line"},
    "boites": {"kind": "box", "x": "h", "category": "type"},
    "muet": {"kind": "grouped", "category": "type", "series": series("f"), "click": False},
}


def dashboard(filtered: bool):
    components = [Component("map", "map"), Component("n", "indicator", {"indicator": "n"}),
                  Component("table", "table", {"fields": ["nom", "quartier", "type"]})]
    components += [Component(cid, "chart", options) for cid, options in CHARTS.items()]
    interactions = [Interaction("map", "select", ["n", "table"])]
    if filtered:
        components.append(Component("filter", "filter", {"fields": ["quartier", "vide"]}))
        interactions.append(Interaction("filter", "filter", ["map", "n", "table", *CHARTS]))
    frames = {cid: Frame(6 * (k % 2), 14 + 8 * (k // 2), 6, 8) for k, cid in enumerate(CHARTS)}
    frames.update({"map": Frame(0, 0, 8, 8), "n": Frame(8, 0, 4, 2), "table": Frame(0, 8, 12, 6)})
    return Dashboard(
        "t", sources=[Source("s1", "zones")],
        fields=[FieldSpec("s1", "nom", Role.NAME), FieldSpec("s1", "quartier", Role.NOMINAL),
                FieldSpec("s1", "type", Role.NOMINAL), FieldSpec("s1", "h", Role.COUNT),
                FieldSpec("s1", "f", Role.COUNT), FieldSpec("s1", "vide", Role.NOMINAL)],
        indicators=[Indicator("n", "Entités", "count")], map=MapSpec("proportional_symbols", field="h"),
        components=components, interactions=interactions,
        pages=[Page("p", "Page", [c.id for c in components if c.id != "filter"], frames)])


SCRIPT = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 250));
  await wait();
  const card = () => document.querySelector("#tile-n b").textContent;
  const tile = (id) => document.querySelector("#tile-" + id);
  const marks = (id, category) =>
    [...tile(id).querySelectorAll(".tile-body [data-category][role=button]")]
    .filter((n) => category === undefined || n.dataset.category === category);
  const click = async (node) => {
    node.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await wait();
  };
  const out = { start: card(), buttons: {}, after: {} };
  for (const id of ["barres", "groupes", "empile", "pyramide", "parts", "courbe", "boites", "muet"]) {
    out.buttons[id] = marks(id).map((n) => n.dataset.category).sort();
  }
  for (const [id, value] of [["barres", "Sud"], ["groupes", "A"], ["empile", "A"], ["pyramide", "Sud"],
                             ["parts", "A"], ["courbe", "Sud"], ["boites", "A"]]) {
    await click(marks(id, value)[0]);
    const picked = marks(id).filter((n) => n.classList.contains("chosen"));
    const step = { card: card(), kept: marks(id).length, chosen: picked
      .map((n) => n.dataset.category), pressed: marks(id, value)[0].getAttribute("aria-pressed"),
      chips: [...tile(id).querySelectorAll(".click-chips button")].map((b) => b.textContent) };
    await click(marks(id, value)[0]);
    step.again = card();
    out.after[id] = step;
  }
  // deux valeurs cumulées, puis une pastille retirée, puis « Réinitialiser »
  await click(marks("barres", "Sud")[0]);
  await click(marks("barres", "Nord")[0]);
  out.two = card();
  const chips = [...tile("barres").querySelectorAll(".click-chips button")];
  await click(chips.find((b) => b.textContent.startsWith("Sud")));
  out.one = card();
  document.getElementById("reset").click();
  await wait();
  out.reset = [card(), tile("barres").querySelector(".click-chips").hidden];
  // la valeur absente se clique comme les autres
  await click(marks("barres", "(vide)")[0]);
  out.empty = card();
  document.getElementById("reset").click();
  await wait();
  // clavier : Entrée filtre et garde le focus sur la valeur
  const bar = marks("barres", "Est")[0];
  bar.focus();
  bar.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  await wait();
  out.keyboard = [card(), document.activeElement.dataset.category || ""];
  document.getElementById("reset").click();
  await wait();
  // vue en tableau d'un graphique
  tile("barres").querySelector(".chart-mode").click();
  await wait();
  await click(marks("barres", "Nord")[0]);
  out.asTable = card();
  document.getElementById("reset").click();
  await wait();
  // ligne du tableau : sélectionne l'entité, un second clic annule
  await click(document.querySelector("#table-body tr"));
  out.row = [card(), GDApp.state().selected, document.querySelectorAll("#table-body tr").length];
  await click(document.querySelector("#table-body tr"));
  out.rowAgain = [card(), GDApp.state().selected, document.querySelectorAll("#table-body tr").length];
  // liste de l'en-tête sur le même champ : la case suit le clic
  out.list = null;
  out.lists = [...document.querySelectorAll("#filters summary")].map((s) => s.textContent.split(" (")[0]);
  if (document.querySelector("#filters details")) {
    await click(marks("barres", "Nord")[0] || tile("barres").querySelector("[data-category=Nord]"));
    out.list = [...document.querySelectorAll("#filters input[type=checkbox]:checked")]
      .map((b) => b.parentNode.querySelector("span").textContent);
  }
  // impression : la carte est recadrée à la largeur du papier, puis rendue à l'écran comme avant
  const map = document.getElementById("map-tile"), wide = map.getBoundingClientRect().width;
  window.dispatchEvent(new Event("beforeprint"));
  out.print = [map.getBoundingClientRect().width < wide, map.style.height];
  window.dispatchEvent(new Event("afterprint"));
  out.screen = [map.style.width, map.style.height, map.getBoundingClientRect().width === wide];
  return out;
})()"""


def test_click_option_is_a_boolean():
    assert not check_options({"kind": "bar", "category": "c", "indicator": "n", "click": False}, {"n"})
    assert check_options({"kind": "bar", "category": "c", "indicator": "n", "click": "non"}, {"n"})


@pytest.mark.parametrize("engines", [BROWSERS, FIREFOX], ids=["chromium", "firefox"])
@pytest.mark.parametrize("filtered", [False, True], ids=["sans-liste", "avec-liste"])
def test_clicking_a_value_filters_and_a_second_click_undoes_it(tmp_path, filtered, engines):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in engines if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    payload = build_payload(dashboard(filtered), COLUMNS, len(NAMES), None)
    points = [{"type": "Point", "coordinates": [i * 0.03, 0.02 * (i % 2)]} for i in range(len(NAMES))]
    target = tmp_path / "out"
    html_folder.write_export(target, payload, json.dumps(points))
    script = tmp_path / "probe.js"
    script.write_text(SCRIPT, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]
    assert seen["start"] == "8"
    assert seen["buttons"]["barres"] == ["(vide)", "Est", "Nord", "Sud"]
    assert seen["buttons"]["muet"] == []                       # réglage « click » décoché
    for chart in ("groupes", "empile", "parts", "boites"):
        assert seen["buttons"][chart] == ["A", "B"], chart
    expected = {"barres": ("3", "Sud", 4), "groupes": ("4", "A", 2), "empile": ("4", "A", 2),
                "pyramide": ("3", "Sud", 4), "parts": ("4", "A", 2), "courbe": ("3", "Sud", 4),
                "boites": ("4", "A", 2)}
    for chart, (count, value, kept) in expected.items():
        step = seen["after"][chart]
        assert step["card"] == count and step["again"] == "8", (chart, step)
        assert step["kept"] == kept and step["chosen"] == [value], (chart, step)     # rien ne disparaît
        assert step["pressed"] == "true" and step["chips"] == [value + " ×"], (chart, step)
    assert (seen["two"], seen["one"], seen["reset"]) == ("5", "2", ["8", True])
    assert seen["empty"] == "1"
    assert seen["keyboard"] == ["2", "Est"]
    assert seen["asTable"] == "2"
    assert seen["row"][0] == "1" and seen["row"][1] >= 0 and seen["row"][2] == 1
    assert seen["rowAgain"] == ["8", -1, 8]
    assert seen["list"] == (["Nord"] if filtered else None)
    assert seen["print"] == [True, "120mm"] and seen["screen"] == ["", "", True]
    assert seen["lists"] == (["quartier"] if filtered else [])     # « vide » : rien à choisir, pas de filtre


OPEN_LOW = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 300));
  await wait();
  const box = document.querySelector("#tile-bas details");
  const main = document.querySelector("main");
  main.scrollTop = main.scrollHeight;
  await wait();
  box.querySelector("summary").click();
  await wait();
  const panel = box.querySelector(".filter-panel"), r = panel.getBoundingClientRect();
  return { up: panel.classList.contains("up"), top: r.top, bottom: r.bottom, high: window.innerHeight };
})()"""


def test_a_list_opened_near_the_bottom_opens_upwards(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    names = [f"N{i:02d}" for i in range(80)]
    components = [Component("table", "table", {"fields": ["nom"]}),
                  Component("bas", "filter", {"fields": ["nom"]})]
    d = Dashboard("t", sources=[Source("s1", "zones")], fields=[FieldSpec("s1", "nom", Role.NOMINAL)],
                  components=components, interactions=[Interaction("filter", "filter", ["table"])],
                  pages=[Page("p", "Page", ["table", "bas"],
                              {"table": Frame(0, 0, 12, 20), "bas": Frame(0, 20, 4, 1)})])
    target = tmp_path / "out"
    html_folder.write_export(target, build_payload(d, {"nom": names}, len(names), None), "[null]")
    script = tmp_path / "probe.js"
    script.write_text(OPEN_LOW, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]
    assert seen["up"] and seen["top"] >= 0 and seen["bottom"] <= seen["high"], seen


ALONE = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 250));
  await wait();
  const out = {};
  for (const tab of [...document.querySelectorAll("#tabs button")]) {
    tab.click();
    await wait();
    for (const tile of document.querySelectorAll("main .tile")) {
      if (tile.hidden || !tile.querySelector(".tile-body.chart")) continue;
      out[tile.id.slice(5)] = tile.querySelectorAll("[data-category][role=button]").length;
    }
  }
  return out;
})()"""


def test_a_click_that_would_change_nothing_else_is_not_offered(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    on_main = {"kind": "bar", "category": "quartier", "indicator": "n"}
    on_table = {"kind": "grouped", "category": "annee", "series": series("v"), "dataset": "s2"}
    components = [Component("seul", "chart", dict(on_main)), Component("avec", "chart", dict(on_main)),
                  Component("n", "indicator", {"indicator": "n"}),
                  Component("table-seule", "chart", dict(on_table)),
                  Component("m", "indicator", {"indicator": "n"}),
                  Component("paire-a", "chart", dict(on_table)),
                  Component("paire-b", "chart", dict(on_table))]
    places = {"p1": ["seul"], "p2": ["avec", "n"], "p3": ["table-seule", "m"], "p4": ["paire-a", "paire-b"]}
    d = Dashboard(
        "t", sources=[Source("s1", "zones"), Source("s2", "annees")],
        fields=[FieldSpec("s1", "quartier", Role.NOMINAL), FieldSpec("s2", "annee", Role.NOMINAL),
                FieldSpec("s2", "v", Role.COUNT)],
        indicators=[Indicator("n", "Entités", "count")], components=components,
        pages=[Page(pid, pid, cids) for pid, cids in places.items()])
    payload = build_payload(d, {"quartier": COLUMNS["quartier"]}, len(NAMES), None,
                            tables={"s2": {"annee": ["2014", "2024"], "v": [1, 2]}})
    target = tmp_path / "out"
    html_folder.write_export(target, payload, "[]")
    script = tmp_path / "probe.js"
    script.write_text(ALONE, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]
    assert seen["seul"] == 0 and seen["table-seule"] == 0, seen      # rien d'autre ne changerait
    assert seen["avec"] == 4 and seen["paire-a"] == 2 and seen["paire-b"] == 2, seen
