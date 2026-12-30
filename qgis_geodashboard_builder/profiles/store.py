"""Profils nommés : une seule notion pour ce qu'on réutilise d'un dashboard à l'autre (sans QGIS).

Un profil réunit, au choix :
- des **règles de lecture** des tables statistiques (`lecture.json`) ;
- une **présentation** reprise de l'éditeur : titres, onglets, cartes, graphiques, réglages, mise en page et
  libellés (`presentation.geodashboard.json`) ;
- une **curation** de la proposition automatique (`curation.json`) et des **traductions** (`libelles.csv`).

Chaque profil créé ou importé est un dossier de `<profil QGIS>/geodashboard/profils/`.
Les fichiers déposés par les versions précédentes (profils de lecture, curation unique, modèles de la
bibliothèque) restent listés."""

from __future__ import annotations

import json
import shutil
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from ..core import config, library
from ..core import files as safe_files
from ..core.i18n import colon, tr
from .install import classify
from .profile import PROFILES_DIR
from .profile import build as build_reading

META = "profil.json"
READING, CURATION, LABELS, PRESENTATION = ("lecture.json", "curation.json", "libelles.csv",
                                           "presentation.geodashboard.json")
PARTS = {"reading": READING, "curation": CURATION, "labels": LABELS, "presentation": PRESENTATION}
PART_LABELS = {"reading": tr("lecture des données"), "presentation": tr("présentation"),
               "curation": "curation",
               "labels": "traductions"}
MAX_ARCHIVE_BYTES = 20_000_000
MAX_DESCRIPTION = 500


class StoreError(ValueError):
    pass


@dataclass(frozen=True)
class Entry:
    key: str                    # « profil:<dossier> », « lecture:<fichier> », « modele:<fichier> »…
    name: str
    description: str = ""
    reading: Path | None = None
    curation: Path | None = None
    labels: Path | None = None
    presentation: Path | None = None
    builtin: bool = False

    @property
    def parts(self) -> list[str]:
        return [PART_LABELS[p] for p in PARTS if getattr(self, p) is not None]

    @property
    def folder(self) -> Path | None:
        if not self.key.startswith("profil:"):
            return None
        return next(getattr(self, p).parent for p in PARTS if getattr(self, p) is not None) \
            if self.parts else None


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


class ProfileStore:
    def __init__(self, user_dir: Path, library_dir: Path | None = None) -> None:
        self.user_dir = Path(user_dir)
        self.library_dir = Path(library_dir) if library_dir else None
        self.root = self.user_dir / "profils"

    # ---- liste
    def entries(self) -> list[Entry]:
        out: list[Entry] = []
        if self.root.is_dir():
            for folder in sorted(p for p in self.root.iterdir() if p.is_dir()):
                meta = _read_json(folder / META)
                files = {k: folder / n for k, n in PARTS.items() if (folder / n).is_file()}
                out.append(Entry(f"profil:{folder.name}", str(meta.get("name") or folder.name),
                                 str(meta.get("description", "")), **files))
        for folder, builtin in ((self.user_dir / "profiles", False), (PROFILES_DIR, True)):
            if not folder.is_dir():
                continue
            for path in sorted(folder.glob("*.json")):
                data = _read_json(path)
                out.append(Entry(f"lecture:{'livre:' if builtin else ''}{path.stem}",
                                 str(data.get("id") or path.stem),
                                 str(data.get("description", ""))[:MAX_DESCRIPTION], reading=path,
                                 builtin=builtin))
        curation, labels = self.user_dir / CURATION, self.user_dir / "curation_libelles.csv"
        if curation.is_file() or labels.is_file():
            out.append(Entry("curation", tr("Curation déposée"), tr("Appliquée par défaut à la proposition."),
                             curation=curation if curation.is_file() else None,
                             labels=labels if labels.is_file() else None))
        if self.library_dir is not None:
            for model in library.list_models(self.library_dir):
                if model.readable:
                    out.append(Entry(f"modele:{model.path.name}", model.name, model.description,
                                     presentation=model.path))
        return out

    def get(self, key: str) -> Entry | None:
        return next((e for e in self.entries() if e.key == key), None)

    def names(self) -> set[str]:
        return {e.name.casefold() for e in self.entries()}

    def free_name(self, wanted: str) -> str:
        taken, name, n = self.names(), wanted, 2
        while name.casefold() in taken:
            name, n = f"{wanted} ({n})", n + 1
        return name

    # ---- écriture
    def _folder(self, name: str) -> Path:
        try:
            return self.root / library.slug(name)
        except library.LibraryError as error:
            raise StoreError(tr("donnez un nom au profil")) from error

    def save(self, name: str, description: str = "", *, dashboard=None,
             files: dict[str, Path] | None = None, replace: bool = False) -> Entry:
        """Crée ou complète un profil. `files` : parties à copier (clés de `PARTS`) ; `dashboard` :
        présentation tirée de l'éditeur."""
        folder = self._folder(name)
        if folder.exists() and not replace:
            raise StoreError(tr("un profil « {0} » existe déjà").format(name.strip()))
        folder.mkdir(parents=True, exist_ok=True)
        safe_files.write_text(folder / META, json.dumps(
            {"name": name.strip(), "description": description.strip()[:MAX_DESCRIPTION]},
            ensure_ascii=False, indent=2))
        for part, source in (files or {}).items():
            target = folder / PARTS[part]
            if Path(source).resolve() != target.resolve():
                safe_files.copy(source, target)
        if dashboard is not None:
            config.save(dashboard, folder / PRESENTATION)
        return self.get(f"profil:{folder.name}")

    def import_files(self, paths: Iterable[Path], name: str = "") -> tuple[Entry | None, list[str]]:
        """Importe des fichiers (.json, .csv) comme un nouveau profil, ou un profil exporté (.zip).
        Un fichier non reconnu ou invalide n'est pas copié ; la raison est dans les messages."""
        paths = [Path(p) for p in paths]
        if len(paths) == 1 and paths[0].suffix.lower() == ".zip":
            return self._import_zip(paths[0])
        files: dict[str, Path] = {}
        messages: list[str] = []
        label = name
        for path in paths:
            data = _read_json(path) if path.suffix.lower() == ".json" else {}
            if data.get("format") == "geodashboard-config":
                problems = [p for p in config.validate(data) if p.severity == "error"]
                if problems:
                    messages.append(tr("{0} : modèle invalide ({1})").format(
                                        path.name,
                                        problems[0].message))
                    continue
                files["presentation"] = path
                label = label or str(data.get("metadata", {}).get("model_name")
                                     or data.get("title") or path.stem)
                continue
            kind, content, error = classify(path)
            if not kind:
                messages.append(f"{path.name}{colon()}{error}")
                continue
            part = {"profile": "reading", "curation": "curation", "labels": "labels"}[kind]
            if part == "reading":
                _profile, problems = build_reading(content)
                messages += [f"{path.name}{colon()}{p}" for p in problems]
                label = label or str(content.get("id") or path.stem)
            files[part] = path
        if not files:
            return None, messages
        entry = self.save(self.free_name(label or paths[0].stem), files=files)
        return entry, messages

    def _import_zip(self, archive: Path) -> tuple[Entry | None, list[str]]:
        allowed = {META, *PARTS.values()}
        try:
            with zipfile.ZipFile(archive) as zipped:
                infos = [i for i in zipped.infolist() if i.filename in allowed]   # aucun chemin accepté
                if not any(i.filename != META for i in infos):
                    return None, [tr("{0} : ce n'est pas un profil exporté").format(archive.name)]
                if sum(i.file_size for i in infos) > MAX_ARCHIVE_BYTES:
                    return None, [tr("{0} : archive trop volumineuse").format(archive.name)]
                meta = json.loads(zipped.read(META)) if META in zipped.namelist() else {}
                name = self.free_name(str(meta.get("name") or archive.stem))
                folder = self._folder(name)
                folder.mkdir(parents=True, exist_ok=True)
                for info in infos:
                    safe_files.write_bytes(folder / info.filename, zipped.read(info))
                entry = self.save(name, str(meta.get("description", "")), replace=True)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            return None, [tr("{0} : illisible ({1})").format(archive.name, error)]
        return entry, []

    def export(self, entry: Entry, target: Path) -> Path:
        with safe_files.replacing(target) as temporary, \
                zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as zipped:
            zipped.writestr(META, json.dumps({"name": entry.name, "description": entry.description},
                                             ensure_ascii=False))
            for part, filename in PARTS.items():
                if getattr(entry, part) is not None:
                    zipped.write(getattr(entry, part), filename)
        return Path(target)

    def duplicate(self, entry: Entry, name: str = "") -> Entry:
        files = {part: getattr(entry, part) for part in PARTS if getattr(entry, part) is not None}
        return self.save(name or self.free_name(tr("{0} (copie)").format(entry.name)),
                         entry.description, files=files)

    def delete(self, entry: Entry) -> None:
        """Supprime un profil de l'utilisateur ; jamais un profil livré, ni hors de ses dossiers."""
        if entry.builtin:
            raise StoreError(tr("un profil livré avec l'extension ne se supprime pas"))
        if entry.key.startswith("profil:"):
            folder = (self.root / entry.key.split(":", 1)[1]).resolve()
            if folder.parent != self.root.resolve():
                raise StoreError(tr("ce dossier n'est pas un profil"))
            shutil.rmtree(folder)
            return
        for part in PARTS:
            path = getattr(entry, part)
            if path is not None:
                path.unlink(missing_ok=True)

    # ---- pour la lecture des données
    def reading_files(self) -> list[Path]:
        """Règles de lecture des profils nommés, à charger en plus des anciens fichiers."""
        return sorted(self.root.glob(f"*/{READING}")) if self.root.is_dir() else []
