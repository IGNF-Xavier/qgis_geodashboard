"""Rien ne sort de sa tuile : cercles proportionnels au bord de la carte, valeurs des barres groupées
étroites. Navigateur sans fenêtre ; ignoré s'il est absent."""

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
    MapSpec,
    Role,
    Source,
)
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import build_payload

PROBE = Path(__file__).resolve().parents[1] / "e2e" / "probe.mjs"

SCRIPT = """(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 700));
  await wait();
  let map = null;
  const fit = L.Map.prototype.fitBounds;
  L.Map.prototype.fitBounds = function (...args) { map = this; return fit.apply(this, args); };
  [...document.querySelectorAll("button")].find((b) => b.textContent === "Recentrer").click();
  await wait();
  const size = map.getSize(), out = { circles: 0, clipped: 0, values: 0, outside: [] };
  map.eachLayer((l) => {
    if (!l.getRadius || !l.getLatLng || l.options.fillOpacity === 0) return;
    const p = map.latLngToContainerPoint(l.getLatLng()), r = l.getRadius();
    out.circles++;
    if (p.x - r < -1 || p.x + r > size.x + 1 || p.y - r < -1 || p.y + r > size.y + 1) out.clipped++;
  });
  document.querySelector(".group-bars").closest(".tile").style.width = "240px";    // tuile d'une tablette
  await wait();
  for (const value of document.querySelectorAll(".group-bars .bar small")) {
    const r = value.getBoundingClientRect(), tile = value.closest(".tile").getBoundingClientRect();
    out.values++;
    if (r.right > tile.right - 2 || r.left < tile.left) out.outside.push(value.textContent);
  }
  return out;
})()"""


def test_edge_circles_and_long_values_stay_inside(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    names = ["A", "B", "C", "D", "E", "F"]
    columns = {"nom": names, "solde": [987654321, -1000, 500000000, 700000000, -5, 987654321]}
    columns["pop"] = [abs(v) for v in columns["solde"]]
    dashboard = Dashboard(
        "t", sources=[Source("s1", "zones")],
        fields=[FieldSpec("s1", "nom", Role.NAME), FieldSpec("s1", "pop", Role.COUNT),
                FieldSpec("s1", "solde", Role.MEASURE)],
        map=MapSpec("proportional_symbols", field="pop"),
        components=[Component("map", "map"),
                    Component("chart", "chart", {"kind": "grouped", "category": "nom",
                                                 "series": [{"label": "solde", "field": "solde"}]})])
    payload = build_payload(dashboard, columns, len(names), None)
    points = [{"type": "Point", "coordinates": [i * 0.03, 0.02 * (i % 2)]} for i in range(len(names))]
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
    assert seen["circles"] == 6 and seen["clipped"] == 0, seen
    assert seen["values"] == 6 and not seen["outside"], seen


def test_an_incomplete_folder_says_so(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    dashboard = Dashboard("t", sources=[Source("s1", "zones")], fields=[FieldSpec("s1", "nom", Role.NAME)],
                          components=[Component("table", "table", {"fields": ["nom"]})])
    payload = build_payload(dashboard, {"nom": ["A"]}, 1, None)
    target = tmp_path / "out"
    html_folder.write_export(target, payload, "[null]")
    script = tmp_path / "probe.js"
    script.write_text('({ note: document.getElementById("load-error")?.textContent || "" })',
                      encoding="utf-8")

    def shown():
        command = [node, "--experimental-websocket", str(PROBE), browser, str(target), str(script)]
        run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=180)
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout.strip().splitlines()[-1])["value"]["note"]

    assert shown() == ""
    for file in (target / "data").iterdir():
        file.unlink()
    assert "index.html" in shown()
