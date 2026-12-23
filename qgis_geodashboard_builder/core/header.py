"""Logo et marque de l'en-tête du dashboard (`metadata["header"]` : logo, alt, brand).

Le plugin ne fournit aucun logo : l'image est un fichier du poste, copié dans l'export sous un numéro
(voir `core.decor.image_src`), jamais son chemin.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .i18n import tr

KEY = "header"
LOGO_TYPES = (".png", ".jpg", ".jpeg", ".svg")
MAX_LOGO_BYTES = 500_000
MAX_ALT = 200
MAX_BRAND = 80


def header_of(metadata: Mapping) -> dict:
    header = metadata.get(KEY)
    return dict(header) if isinstance(header, Mapping) else {}


def check_header(header: object) -> list[tuple[str, str]]:
    if not isinstance(header, Mapping):
        return [("", tr("objet attendu"))]
    problems = [(key, tr("clé inconnue")) for key in header if key not in ("logo", "alt", "brand")]
    logo = header.get("logo")
    if logo is not None and (not isinstance(logo, str) or Path(logo).suffix.lower() not in LOGO_TYPES):
        problems.append(("logo", tr("image PNG, JPG ou SVG attendue")))
    for key, limit in (("alt", MAX_ALT), ("brand", MAX_BRAND)):
        value = header.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            problems.append((key, tr("texte de {0} caractères au plus attendu").format(limit)))
    return problems


def logo_problem(file: str) -> str:
    """Avant l'export ou au choix du fichier : il existe, son format et sa taille sont acceptés."""
    path = Path(file)
    if path.suffix.lower() not in LOGO_TYPES:
        return tr("format non accepté ({0}) : PNG, JPG ou SVG").format(
                   path.suffix or tr("sans extension"))
    if not path.is_file():
        return tr("fichier introuvable : {0}").format(path.name)
    size = path.stat().st_size
    if size > MAX_LOGO_BYTES:
        return (tr("logo trop lourd ({0:.0f} Ko, {1:.0f} Ko au plus) : réduisez l'image").format(
                    size / 1000,
                    MAX_LOGO_BYTES / 1000))
    return ""
