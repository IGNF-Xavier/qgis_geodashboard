"""Écriture du dossier HTML : index.html, assets/, data/. Aucune requête réseau."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Mapping
from pathlib import Path

from ..core.i18n import language, tr, web_texts

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
ENGINE_FILES = ("app.js", "a11y.js", "hierarchy.js", "style.css")
VENDOR_FILES = ("leaflet.js", "leaflet.css", "LICENSE-leaflet.txt")
MANIFEST_NAME = "geodashboard-export.json"


def generator_version() -> str:
    for line in (WEB_ROOT.parent / "metadata.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("version="):
            return line.split("=", 1)[1].strip()
    return "inconnue"


def js_assignment(name: str, json_text: str) -> str:
    """`JSON.parse` d'une chaîne : plus rapide qu'un littéral, et valable en file://.

    Les séquences pouvant fermer un `<script>` ou casser une chaîne sont échappées.
    """
    literal = json.dumps(json_text, ensure_ascii=False)
    for raw, safe in (("</", r"<\/"), ("<!--", r"<\!--"),
                      (chr(0x2028), "\\u2028"), (chr(0x2029), "\\u2029")):
        literal = literal.replace(raw, safe)
    return f"window.GD=window.GD||{{}};window.GD.{name}=JSON.parse({literal});\n"


def _escape_html(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def render_index(title: str) -> str:
    template = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    texts = web_texts()
    if texts:                                           # textes fixes de la page
        template = template.replace('<html lang="fr">', f'<html lang="{language()}">')
        for source, translated in texts.items():
            for before, after in ((">", "<"), ('title="', '"'), ('aria-label="', '"')):
                new = before + _escape_html(translated) + after
                template = template.replace(before + source + after, new)
    return template.replace("{{title}}", _escape_html(title))


def write_export(target: Path, payload: Mapping, geometry_json: str) -> list[Path]:
    """Écrit le dossier. Le dossier cible doit être vide ou absent : on n'écrase jamais."""
    target = Path(target)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise FileExistsError(tr("le dossier {0} existe et n'est pas vide").format(target))
    (target / "assets" / "vendor").mkdir(parents=True)
    (target / "data").mkdir()
    written: list[Path] = []

    def put(relative: str, text: str) -> None:
        path = target / relative
        path.write_bytes(text.encode("utf-8"))
        written.append(path)

    put("index.html", render_index(payload["dashboard"]["title"]))
    for name in ENGINE_FILES:
        put(f"assets/{name}", (WEB_ROOT / name).read_text(encoding="utf-8"))
    for name in VENDOR_FILES:
        shutil.copyfile(WEB_ROOT / "vendor" / name, target / "assets" / "vendor" / name)
        written.append(target / "assets" / "vendor" / name)
    for name in ("dashboard", "attributes"):
        put(f"data/{name}.js", js_assignment(name, json.dumps(payload[name], ensure_ascii=False)))
    put("data/geometry.js", js_assignment("geometry", geometry_json))
    for relative, source in payload.get("images", {}).items():       # contenu copié, nom remplacé
        (target / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target / relative)
        written.append(target / relative)
    for name, block in payload.get("chunks", {}).items():          # contours fins, chargés à la demande
        put(f"data/{name}.js", js_assignment(name, json.dumps(block, ensure_ascii=False,
                                                              separators=(",", ":"))))
    tables = payload.get("tables", {})
    put("data/tables.js", js_assignment("tables", json.dumps(tables, ensure_ascii=False)))
    names = sorted(p.relative_to(target).as_posix() for p in written)
    manifest = {
        "format": "geodashboard-export", "engine": payload["dashboard"]["engine"],
        "generator": {"name": "QGIS GeoDashboard Builder", "version": generator_version()},
        "count": payload["dashboard"]["count"], "fields": list(payload["attributes"]),
        "sources": [s["name"] for s in payload["dashboard"]["sources"]],
        "tables": {sid: list(t["columns"]) for sid, t in tables.items()},
        "files": names,
        "sha256": {n: hashlib.sha256((target / n).read_bytes()).hexdigest() for n in names},
    }
    put(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
    return written


def is_previous_export(folder: Path) -> bool:
    """Vrai si le dossier contient un export du plugin et rien d'autre : lui seul peut être remplacé."""
    folder = Path(folder)
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text(encoding="utf-8"))
        listed = set(manifest["files"]) | {MANIFEST_NAME}
        if manifest["format"] != "geodashboard-export":
            return False
        found = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return found <= listed
