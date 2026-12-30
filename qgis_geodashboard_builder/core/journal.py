"""Journal du plugin, à joindre à un signalement : ce qui a été fait et ce qui a échoué.

Jamais de valeur d'attribut ni de chemin de dossier. Le cœur ne connaît pas QGIS : `qgis_io/log.py`
branche la sortie sur le panneau « Messages ».
"""

from __future__ import annotations

import re
import traceback
from collections.abc import Callable
from pathlib import Path

LEVELS = ("info", "warning", "error")
MAX_LENGTH = 400
_PLUGIN = Path(__file__).resolve().parents[1]
# chemins Windows (lettre ou partage) et chemins absolus usuels : seul le dernier nom reste
_PATH = re.compile(r"""(?:[A-Za-z]:[\\/]|\\\\|/(?:home|Users|tmp|var|mnt|media)/)[^'"<>|:*?\n]*""")
_QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")
_sink: Callable[[str, str], None] | None = None
_last = ""


def set_sink(sink: Callable[[str, str], None] | None) -> None:
    """`sink(message, niveau)` ; None : le journal est muet."""
    global _sink, _last
    _sink, _last = sink, ""


def scrub(text: str) -> str:
    """Sans dossiers : « C:\\Users\\qui\\x\\a.json » devient « a.json »."""
    def name(match: re.Match) -> str:
        parts = [p for p in re.split(r"[\\/]+", match.group(0)) if p]
        return parts[-1] if len(parts) > 1 else "…"
    return _PATH.sub(name, text)


def note(message: str, level: str = "info") -> None:
    global _last
    if _sink is None:
        return
    line = scrub(message)[:MAX_LENGTH]
    if line != _last:                       # un dessin raté se répète à chaque rafraîchissement
        _last = line
        _sink(line, level)


def failure(where: str, error: BaseException, level: str = "error") -> None:
    """Type de l'erreur, message et endroit dans le plugin."""
    text = str(error)
    if type(error) in (ValueError, TypeError, KeyError):    # Python cite parfois la valeur fautive
        text = _QUOTED.sub("'…'", text)
    place = ""
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        path = Path(frame.filename)
        if _PLUGIN in path.parents:
            place = f" ({path.relative_to(_PLUGIN).as_posix()}:{frame.lineno})"
            break
    note(f"{where} : {type(error).__name__} : {text}{place}", level)
