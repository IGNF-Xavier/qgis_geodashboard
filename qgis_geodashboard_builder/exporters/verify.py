"""Contrôle d'un dossier exporté : ce qui est écrit est exactement ce qui est annoncé."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from ..core.i18n import tr
from ..core.issues import ERROR, WARNING, Issue
from .html_folder import ENGINE_FILES, MANIFEST_NAME, VENDOR_FILES, WEB_ROOT

NETWORK = re.compile(r"https?://|(?<![:\w])//[\w.-]+\.\w|@import|\bwebsocket\b", re.IGNORECASE)
LOCAL_PATH = re.compile(r"\b[A-Za-z]:[\\/]{1,2}(?:Users|Documents|Windows)|/(?:Users|home)/\w+")
JS_LITERAL = re.compile(r"window\.GD=window\.GD\|\|\{\};window\.GD\.(\w+)=JSON\.parse\((.*)\);\n?$", re.S)
# Chaînes d'URL légitimes du moteur et de sa licence : écartées du contrôle réseau.
ENGINE_ALLOWED = ("www.w3.org", "leafletjs.com", "openstreetmap.org")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_data_file(path: Path) -> object:
    """Contenu JSON d'un fichier `data/*.js` écrit par l'export."""
    match = JS_LITERAL.match(path.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError(tr("{0} : format inattendu").format(path.name))
    return json.loads(json.loads(match.group(2)))


def _problem(code: str, message: str, where: str, severity: str = ERROR) -> Issue:
    return Issue(code, severity, message, where)


def verify_export(folder: Path) -> list[Issue]:
    folder = Path(folder)
    manifest_path = folder / MANIFEST_NAME
    if not manifest_path.is_file():
        return [_problem("no_manifest", tr("manifeste absent"), MANIFEST_NAME)]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except ValueError:
        return [_problem("bad_manifest", tr("manifeste illisible"), MANIFEST_NAME)]
    issues: list[Issue] = []
    hashes = manifest.get("sha256", {})

    on_disk = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} - {MANIFEST_NAME}
    for name in sorted(on_disk - set(hashes)):
        issues.append(_problem("unlisted_file", tr("fichier absent du manifeste"), name))
    for name, expected in hashes.items():
        path = folder / name
        if not path.is_file():
            issues.append(_problem("missing_file", tr("fichier annoncé mais absent"), name))
        elif sha256(path) != expected:
            issues.append(_problem("hash_mismatch", tr("contenu différent de celui du manifeste"), name))

    for name in VENDOR_FILES:
        shipped, packaged = folder / "assets" / "vendor" / name, WEB_ROOT / "vendor" / name
        if shipped.is_file() and sha256(shipped) != sha256(packaged):
            issues.append(_problem("vendor_modified", tr("bibliothèque différente de celle du plugin"), name))

    for name in ("index.html", *(f"assets/{n}" for n in ENGINE_FILES)):
        path = folder / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for match in NETWORK.finditer(text):
            around = text[match.start():match.start() + 60]
            if not any(allowed in around for allowed in ENGINE_ALLOWED):
                issues.append(_problem("network_reference", tr("référence réseau « {0} »").format(
                                                                match.group(0)), name))
                break
    index = folder / "index.html"
    if index.is_file() and "Content-Security-Policy" not in index.read_text(encoding="utf-8"):
        issues.append(_problem("no_csp", tr("politique de sécurité du contenu absente"), "index.html"))

    try:
        shared = read_data_file(folder / "data" / "attributes.js")
        if sorted(shared) != sorted(manifest.get("fields", [])):
            issues.append(_problem("fields_mismatch", tr("champs diffusés différents du manifeste"),
                                   "data/attributes.js"))
    except (OSError, ValueError) as error:
        issues.append(_problem("bad_data", str(error), "data/attributes.js"))
    tables_path = folder / "data" / "tables.js"
    if tables_path.is_file():
        try:
            tables = read_data_file(tables_path)
            listed = {k: sorted(v) for k, v in manifest.get("tables", {}).items()}
            if {k: sorted(v["columns"]) for k, v in tables.items()} != listed:
                issues.append(_problem("fields_mismatch", tr("champs des tables différents du manifeste"),
                                       "data/tables.js"))
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as error:
            issues.append(_problem("bad_data", str(error), "data/tables.js"))

    private = {str(folder.resolve().parent), str(Path.home())}
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and "vendor" not in p.parts):
        text = path.read_text(encoding="utf-8", errors="replace")
        leaked = LOCAL_PATH.search(text) or next((p for p in private if p and p in text), None)
        if leaked:
            severity = ERROR if path.suffix != ".js" or "data" not in path.parts else WARNING
            issues.append(_problem("local_path", tr("chemin local présent dans le fichier"),
                                   path.relative_to(folder).as_posix(), severity))
    return issues
