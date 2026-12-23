"""Tuiles de présentation : titre, texte, image ou logo, posées sur la grille comme les autres.

Le texte est affiché sans HTML : seules quelques marques simples sont reconnues (style « texte mis en
forme »). L'image est un fichier du poste : seul
son contenu est copié dans l'export (`assets/img/`), jamais son chemin.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .i18n import tr

TEXT_STYLES = {"title": tr("Titre"), "text": tr("Texte"), "markdown": tr("Texte mis en forme"),
               "facts": tr("Informations clés")}
ALIGNS = ("left", "center", "right")
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
MAX_TEXT = 6000
MAX_ALT = 200
MAX_IMAGE_BYTES = 2_000_000
TEXT_KEYS = {"style", "text", "align"}
IMAGE_KEYS = {"file", "alt"}


def check_text(options: Mapping) -> list[tuple[str, str]]:
    problems = []
    if options.get("style", "text") not in TEXT_STYLES:
        problems.append(("style", tr("« title », « text », « markdown » ou « facts » attendu")))
    text = options.get("text", "")
    if not isinstance(text, str) or len(text) > MAX_TEXT:
        problems.append(("text", tr("texte de {0} caractères au plus attendu").format(MAX_TEXT)))
    if options.get("align", "left") not in ALIGNS:
        problems.append(("align", tr("left, center ou right attendu")))
    return problems


def check_image(options: Mapping) -> list[tuple[str, str]]:
    problems = []
    file = options.get("file")
    if not isinstance(file, str) or not file:
        problems.append(("file", tr("fichier image attendu")))
    elif Path(file).suffix.lower() not in IMAGE_TYPES:
        problems.append(("file", tr("format accepté : ") + ", ".join(IMAGE_TYPES)))
    alt = options.get("alt", "")
    if not isinstance(alt, str) or len(alt) > MAX_ALT:
        problems.append(("alt", tr("texte de {0} caractères au plus attendu").format(MAX_ALT)))
    return problems


def image_problem(file: str) -> str:
    """Avant l'export : le fichier existe, a un format accepté et une taille raisonnable."""
    path = Path(file)
    if path.suffix.lower() not in IMAGE_TYPES:
        return tr("format non accepté ({0})").format(path.suffix or tr("sans extension"))
    if not path.is_file():
        return tr("fichier introuvable : {0}").format(path.name)
    if path.stat().st_size > MAX_IMAGE_BYTES:
        size = path.stat().st_size / 1e6
        return tr("image trop lourde ({0:.1f} Mo, {1:.0f} Mo au plus)").format(
                   size,
                   MAX_IMAGE_BYTES / 1e6)
    return ""


def image_src(index: int, file: str) -> str:
    """Chemin de l'image dans le dossier exporté : un numéro, jamais le nom d'origine."""
    return f"assets/img/{index + 1}{Path(file).suffix.lower()}"
