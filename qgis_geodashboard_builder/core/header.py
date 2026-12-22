"""Logo et marque de l'en-tête du dashboard (`metadata["header"]` : logo, alt, brand).

Le plugin ne fournit aucun logo : l'image est un fichier du poste, copié dans l'export sous un numéro
(voir `core.decor.image_src`), jamais son chemin.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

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
        return [("", "objet attendu")]
    problems = [(key, "clé inconnue") for key in header if key not in ("logo", "alt", "brand")]
    logo = header.get("logo")
    if logo is not None and (not isinstance(logo, str) or Path(logo).suffix.lower() not in LOGO_TYPES):
        problems.append(("logo", "image PNG, JPG ou SVG attendue"))
    for key, limit in (("alt", MAX_ALT), ("brand", MAX_BRAND)):
        value = header.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            problems.append((key, f"texte de {limit} caractères au plus attendu"))
    return problems


def logo_problem(file: str) -> str:
    """Avant l'export ou au choix du fichier : il existe, son format et sa taille sont acceptés."""
    path = Path(file)
    if path.suffix.lower() not in LOGO_TYPES:
        return f"format non accepté ({path.suffix or 'sans extension'}) : PNG, JPG ou SVG"
    if not path.is_file():
        return f"fichier introuvable : {path.name}"
    size = path.stat().st_size
    if size > MAX_LOGO_BYTES:
        return (f"logo trop lourd ({size / 1000:.0f} Ko, {MAX_LOGO_BYTES / 1000:.0f} Ko au plus) : "
                "réduisez l'image")
    return ""
