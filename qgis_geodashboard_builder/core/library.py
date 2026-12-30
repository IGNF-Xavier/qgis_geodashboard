"""Bibliothèque de modèles : un dossier de modèles `.geodashboard.json`, avec nom, description et contenu.

Le dossier est celui de l'utilisateur (ou un dossier partagé choisi par lui). Rien n'est jamais écrasé sans
que l'appelant l'ait décidé : `save` refuse un nom déjà pris sauf `replace=True`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config
from .explain import in_words
from .i18n import tr
from .model import Dashboard

SUFFIX = ".geodashboard.json"
MAX_MODELS = 500
MAX_DESCRIPTION = 500


class LibraryError(ValueError):
    pass


@dataclass(frozen=True)
class ModelInfo:
    path: Path
    name: str
    description: str
    components: int
    pages: int
    modified: str
    readable: bool = True
    problem: str = ""


def slug(name: str) -> str:
    text = re.sub(r"[^\w\- ]+", "", name.strip(), flags=re.UNICODE).strip().replace(" ", "-")
    if not text:
        raise LibraryError(tr("nom de modèle vide"))
    return text[:80]


def list_models(folder: str | Path) -> list[ModelInfo]:
    """Modèles du dossier, du plus récent au plus ancien ; un fichier illisible est listé avec sa cause."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    out = []
    files = sorted(folder.glob(f"*{SUFFIX}"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files[:MAX_MODELS]:
        modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        stem = path.name[: -len(SUFFIX)]
        try:
            dashboard = config.load(path)
        except (config.ConfigError, OSError, ValueError) as error:
            out.append(ModelInfo(path, stem, "", 0, 0, modified, False, in_words(error)))
            continue
        meta = dashboard.metadata
        out.append(ModelInfo(path, str(meta.get("model_name") or dashboard.title or stem),
                             str(meta.get("model_description", "")), len(dashboard.components),
                             len(dashboard.pages), modified))
    return out


def save(dashboard: Dashboard, folder: str | Path, name: str, description: str = "",
         replace: bool = False) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{slug(name)}{SUFFIX}"
    if target.exists() and not replace:
        raise LibraryError(tr("un modèle « {0} » existe déjà").format(name))
    dashboard.metadata = {**dashboard.metadata, "model_name": name.strip(),
                          "model_description": description.strip()[:MAX_DESCRIPTION]}
    config.save(dashboard, target)
    return target


def remove(path: str | Path, folder: str | Path) -> None:
    """Supprime un modèle de la bibliothèque (jamais un fichier hors du dossier)."""
    path, folder = Path(path).resolve(), Path(folder).resolve()
    if path.parent != folder or not path.name.endswith(SUFFIX):
        raise LibraryError(tr("ce fichier n'est pas dans la bibliothèque"))
    path.unlink()
