"""Langue des textes affichés. Le français est la langue source ; l'anglais vient de `i18n/en.json`.

`tr("texte")` rend le texte dans la langue courante. La langue est celle de QGIS, fixée au chargement du
plugin ; la variable d'environnement `GEODASHBOARD_LANGUAGE` (fr ou en) l'emporte, pour les essais."""

from __future__ import annotations

import json
import os
from functools import cache
from pathlib import Path

LANGUAGES = ("fr", "en")
OVERRIDE = "GEODASHBOARD_LANGUAGE"
SETTING = "geodashboard/language"      # « fr », « en » ou vide : la langue de QGIS
_DIRECTORY = Path(__file__).resolve().parents[1] / "i18n"


def from_locale(locale: str) -> str:
    """Français pour une interface en français, anglais sinon."""
    return "fr" if str(locale or "").lower().startswith("fr") else "en"


_current = from_locale(os.environ.get(OVERRIDE) or "fr")


def set_language(locale: str) -> None:
    global _current
    _current = from_locale(os.environ.get(OVERRIDE) or locale)


def language() -> str:
    return _current


@cache
def catalogue(name: str) -> dict[str, str]:
    try:
        return json.loads((_DIRECTORY / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tr(text: str, context: str = "") -> str:
    """`context` distingue un mot français à deux sens : « Annuler » un export ou une action."""
    if _current == "fr":
        return text
    return catalogue(_current).get(f"{text}|{context}" if context else text, text)


def colon() -> str:
    """Deux-points d'un « libellé : valeur » : précédé d'une espace en français seulement."""
    return " : " if _current == "fr" else ": "


def web_texts() -> dict[str, str]:
    """Textes de la page exportée dans la langue courante (vide en français : la source)."""
    return {} if _current == "fr" else dict(catalogue(f"web_{_current}"))
