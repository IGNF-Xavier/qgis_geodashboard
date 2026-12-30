"""Valeurs et noms de champs qui portent un nom réservé en JavaScript (« constructor », « toString »…) :
la page exportée doit les traiter comme des textes. Navigateur sans fenêtre ; ignoré s'il est absent."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_pyramid_render import BROWSERS, NODES

from qgis_geodashboard_builder.core.model import (
    Component,
    Dashboard,
    FieldSpec,
    Indicator,
    Interaction,
    MapSpec,
    Role,
    Source,
)
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import build_payload

PROBE = Path(__file__).resolve().parents[1] / "e2e" / "probe.mjs"
WORDS = ["constructor", "toString", "__proto__", "hasOwnProperty", "constructor", "Autre"]

SCRIPT = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 300));
  await wait();
  const text = (e) => e.textContent.replace(/\\s+/g, " ").trim();
  const rows = () => document.querySelectorAll("table tbody tr, table tr:not(:first-child)").length;
  const out = { filters: GDApp.filters(), heads: [...document.querySelectorAll("table th")].map(text),
    picker: [...document.querySelectorAll(".entity-picker option")].map(text), rows: rows(),
    total: document.querySelector(".card b").textContent };
  GDApp.setFilter("constructor");
  await wait();
  out.kept = rows(); out.filtered = document.querySelector(".card b").textContent;
  return out;
})()"""


def test_reserved_javascript_names_stay_plain_text(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    columns = {"nom": WORDS, "constructor": WORDS, "pop": [1, 2, 4, 8, 16, 32]}
    dashboard = Dashboard(
        "t", sources=[Source("s1", "zones")],
        fields=[FieldSpec("s1", "nom", Role.NAME), FieldSpec("s1", "constructor", Role.NOMINAL),
                FieldSpec("s1", "pop", Role.COUNT)],
        indicators=[Indicator("total", "Total", "sum", field="pop")],
        map=MapSpec("proportional_symbols", field="pop"),
        components=[Component("map", "map"), Component("card", "indicator", {"indicator": "total"}),
                    Component("filter", "filter", {"fields": ["constructor"]}),
                    Component("chart", "chart", {"kind": "grouped", "category": "constructor",
                                                 "series": [{"label": "pop", "field": "pop"}]}),
                    Component("table", "table", {"fields": ["nom", "constructor", "pop"]})],
        interactions=[Interaction("filter", "filter", ["map", "card", "chart", "table"])])
    payload = build_payload(dashboard, columns, len(WORDS), None)
    square = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}
    target = tmp_path / "out"
    html_folder.write_export(target, payload, json.dumps([square] * len(WORDS)))
    script = tmp_path / "probe.js"
    script.write_text(SCRIPT, encoding="utf-8")
    run = subprocess.run([node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout.strip().splitlines()[-1])
    assert not found["errors"], found["errors"]
    seen = found["value"]
    values = sorted(seen["filters"][0]["values"])
    assert values == sorted(["constructor:2", "toString:1", "__proto__:1", "hasOwnProperty:1", "Autre:1"])
    assert seen["heads"] == ["nom", "constructor", "pop"]
    assert not any("function" in name for name in seen["picker"]), seen["picker"]
    assert (seen["rows"], seen["total"]) == (6, "63")
    assert (seen["kept"], seen["filtered"]) == (2, "17")          # les deux « constructor » : 1 + 16
