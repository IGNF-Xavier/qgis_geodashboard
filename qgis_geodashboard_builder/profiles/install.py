"""Dépôt guidé des fichiers de profil, de curation et de traductions dans le dossier utilisateur (sans QGIS).

Un fichier est reconnu à son contenu, validé, puis copié sous le bon nom :
- profil (JSON avec `id`, `layout`, `slotPrefix`…) -> `profiles/<id>.json` ;
- curation (JSON avec `tabs`, `charts`, `cards`…) -> `curation.json` ;
- traductions (CSV `Texte d'origine;Traduction`) -> `curation_libelles.csv`.
Un fichier invalide n'est jamais copié ; une clé inconnue ou invalide est signalée sans bloquer le dépôt.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ..core import files as safe_files
from ..core.i18n import colon, tr
from .curation import parse as parse_curation
from .curation import read_labels
from .profile import DEFAULT_PATH
from .profile import build as build_profile

PROFILE_MARKERS = {"id", "layout", "slotPrefix", "slotSuffixes", "fieldPattern", "columns", "sources"}
CURATION_MARKERS = {"tabs", "charts", "cards", "glossary", "words", "layers", "drop", "keep", "intro", "map"}
LABELS_NAME = "curation_libelles.csv"
CURATION_NAME = "curation.json"


@dataclass
class Outcome:
    source: str
    kind: str = ""  # "profile" | "curation" | "labels" | ""
    done: bool = False
    destination: Path | None = None
    messages: list[str] = field(default_factory=list)
    replaced: bool = False

    def line(self) -> str:
        names = {"profile": "profil", "curation": "curation", "labels": "traductions"}
        head = f"{self.source}{colon()}" + (
            tr("{0} déposé").format(names[self.kind]) + (tr(
                                        " (remplace l'existant, copie .bak)") if self.replaced else "")
            if self.done
            else tr("refusé")
        )
        return "\n".join([head, *[f"    - {m}" for m in self.messages]])


def _safe_id(identifier: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", identifier).strip("-.") or "profil"


def classify(path: Path) -> tuple[str, dict | None, str]:
    """(type, contenu JSON ou None, message d'erreur)."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "labels", None, ""
    if suffix != ".json":
        return "", None, tr("extension non prise en charge (attendu : .json ou .csv)")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as error:
        return "", None, tr("illisible ({0})").format(error)
    except json.JSONDecodeError as error:
        return "", None, tr("JSON invalide (ligne {0}, colonne {1} : {2})").format(
                             error.lineno,
                             error.colno,
                             error.msg)
    if not isinstance(data, dict):
        return "", None, tr("un objet JSON est attendu")
    keys = set(data)
    if keys & PROFILE_MARKERS and not (keys & CURATION_MARKERS - PROFILE_MARKERS):
        return "profile", data, ""
    if keys & CURATION_MARKERS:
        return "curation", data, ""
    return "", None, tr("ni profil (clés `id`, `slotPrefix`…) ni curation (clés `tabs`, `charts`…)")


def _put(source: Path, target: Path, outcome: Outcome) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        safe_files.copy(target, target.with_name(target.name + ".bak"))
        outcome.replaced = True
    safe_files.copy(source, target)
    outcome.destination, outcome.done = target, True


def install(paths: Iterable[Path], user_dir: Path) -> list[Outcome]:
    """Dépose chaque fichier dans `user_dir` (`<profil QGIS>/geodashboard`). Ne lève jamais."""
    results = []
    for raw in paths:
        path = Path(raw)
        outcome = Outcome(path.name)
        results.append(outcome)
        kind, data, error = classify(path)
        if not kind:
            outcome.messages.append(error)
            continue
        outcome.kind = kind
        try:
            if kind == "profile":
                profile, problems = build_profile(data)
                outcome.messages += problems
                if "id" not in data:
                    outcome.messages.append(tr("pas de clé `id` : le nom du fichier sert d'identifiant"))
                    identifier = _safe_id(path.stem)
                else:
                    identifier = _safe_id(profile.id)
                if not (profile.slot_prefix or profile.field_pattern or profile.layout == "columns"):
                    outcome.messages.append(tr("profil sans motif de champs : il ne reconnaîtra aucune "
                                               "couche"))
                _put(path, user_dir / "profiles" / f"{identifier}.json", outcome)
            elif kind == "curation":
                _curation, problems = parse_curation(data)
                outcome.messages += problems
                _put(path, user_dir / CURATION_NAME, outcome)
            else:
                pairs, problems = read_labels(path)
                outcome.messages += problems
                if not pairs:
                    outcome.messages.append(tr("aucune ligne « texte d'origine ; traduction » renseignée"))
                    continue
                outcome.messages.append(tr("{0} traduction(s)").format(len(pairs)))
                _put(path, user_dir / LABELS_NAME, outcome)
        except OSError as error:
            outcome.done = False
            outcome.messages.append(tr("copie impossible ({0})").format(error))
    return results


def export_example(destination: Path) -> Path:
    """Copie le profil d'exemple (point de départ d'un nouveau modèle)."""
    destination = Path(destination)
    if destination.is_dir():
        destination = destination / "mon-modele.json"
    safe_files.copy(DEFAULT_PATH, destination)
    return destination


EXAMPLE_DIR = DEFAULT_PATH.parents[1] / "example"


def export_example_set(folder: Path) -> list[Path]:
    """Copie le jeu d'exemple complet (données fictives, curation, traductions, mode d'emploi) + profil."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for source in sorted(EXAMPLE_DIR.iterdir()):
        if source.is_file():
            safe_files.copy(source, folder / source.name)
            written.append(folder / source.name)
    safe_files.copy(DEFAULT_PATH, folder / "profil_exemple.json")
    return [*written, folder / "profil_exemple.json"]
