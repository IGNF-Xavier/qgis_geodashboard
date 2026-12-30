"""Pyramides affichées : même origine et même échelle sur toutes les lignes (navigateur sans fenêtre).

Ignoré si Node.js ou un navigateur Chromium (Chrome, Edge) est introuvable.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_html_export import CLASSES, COLUMNS, dashboard

from qgis_geodashboard_builder.core.model import Component, Source
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import build_payload

SCRIPT = Path(__file__).resolve().parents[1] / "e2e" / "pyramid_origins.mjs"
NODES = [r"C:\Program Files\nodejs\node.exe", "/usr/local/bin/node"]
# google-chrome avant chromium : sur les machines Ubuntu de GitHub, /usr/bin/chromium est une archive sans
# profil AppArmor, que son bac à sable empêche de démarrer.
BROWSERS = [os.environ.get("GD_BROWSER"), shutil.which("google-chrome"), shutil.which("chromium"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
FIREFOX = [shutil.which("firefox"), r"C:\Program Files\Mozilla Firefox\firefox.exe",
           "/Applications/Firefox.app/Contents/MacOS/firefox"]


def test_pyramid_bars_share_their_origin_and_scale(tmp_path):
    node = shutil.which("node") or next((p for p in NODES if Path(p).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    d = dashboard()
    d.sources.append(Source("s2", "pyramide", join_field="ZONE_T", join_to="ZONE"))
    d.components.append(Component("chart-2", "chart", {
        "kind": "pyramid", "category": "AGE", "left": "H", "right": "F", "dataset": "s2"}))
    d.pages = []                                             # disposition par défaut : tout est affiché
    # libellés et valeurs de longueurs très différentes : ce qui décalait les lignes
    table = {"AGE": ["0-4", "Personnes de soixante ans et plus, toutes nationalités confondues", "x"],
             "H": [9_876_543, 12, 4_000_000], "F": [5, 9_876_543, 123_456], "ZONE_T": ["A", "B", "A"]}
    target = tmp_path / "out"
    html_folder.write_export(target, build_payload(d, COLUMNS, 4, CLASSES, tables={"s2": table}),
                             "[null,null,null,null]")
    run = subprocess.run([node, "--experimental-websocket", str(SCRIPT), browser, str(target)],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    for width, pyramids in json.loads(run.stdout.strip().splitlines()[-1]).items():
        assert pyramids and pyramids[0]["rows"] == 3, width
        for pyramid in pyramids:
            assert pyramid["left"] < 0.5 and pyramid["right"] < 0.5, (width, pyramid)
            assert pyramid["scale"] < 0.01, (width, pyramid)
