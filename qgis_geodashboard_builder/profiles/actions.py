"""Couches statistiques décrites par un profil, au service de la fenêtre du plugin : reconnaître, préparer,
proposer un dashboard. Aucune boîte de dialogue ici.

Dossier utilisateur : `<profil QGIS>/geodashboard/` (voir `store.py` et `docs/profils.md`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsProject, QgsVectorLayer

from ..core.i18n import colon, tr
from .store import Entry, ProfileStore

TAG = "GeoDashboard Builder"


def _log(message: str, level=Qgis.MessageLevel.Warning) -> None:
    QgsMessageLog.logMessage(message, TAG, level)


@dataclass
class Prepared:
    lines: list[str] = field(default_factory=list)     # ce qui a été fait, couche par couche
    manifest: str = ""                                 # dossier de travail de la proposition
    notes: list[str] = field(default_factory=list)


class ProfileActions:
    def __init__(self, iface=None):
        self.iface = iface
        self.adapter_ids: list[str] = []

    @staticmethod
    def user_dir() -> Path:
        return Path(QgsApplication.qgisSettingsDirPath()) / "geodashboard"

    @classmethod
    def user_profiles_dir(cls) -> Path:
        return cls.user_dir() / "profiles"

    def store(self, library_dir: Path | None = None) -> ProfileStore:
        return ProfileStore(self.user_dir(), library_dir)

    def profiles(self):
        """Règles de lecture disponibles : livrées, déposées, et celles des profils nommés."""
        from .profile import load_profiles

        profiles, problems = load_profiles(self.user_profiles_dir(), extra_files=self.store().reading_files())
        for problem in problems:
            _log(problem)
        return profiles

    def recognised_layers(self, profiles=None, project: QgsProject | None = None) -> list:
        """(couche, profil de lecture) : dans la sélection, sinon (aucune) dans tout le projet."""
        from .normalise import pick_profile

        profiles = self.profiles() if profiles is None else profiles

        def keep(candidates):
            pairs = [(layer, pick_profile(layer, profiles)) for layer in candidates]
            return [(layer, profile) for layer, profile in pairs if profile is not None]

        selected = [layer for layer in self.iface.layerTreeView().selectedLayers()
                    if isinstance(layer, QgsVectorLayer)] if self.iface is not None else []
        found = keep(selected)
        if found:
            return found
        layers = (project or QgsProject.instance()).mapLayers().values()
        return keep(layer for layer in layers if isinstance(layer, QgsVectorLayer))

    def register(self) -> None:
        from ..adapters.registry import default_registry
        from .adapter import ProfileAdapter

        self.unregister()                       # rechargement : les profils déposés sont repris
        for profile in self.profiles().values():
            if profile.id not in default_registry.ids():
                default_registry.register(ProfileAdapter(profile))
                self.adapter_ids.append(profile.id)

    def unregister(self) -> None:
        from ..adapters.registry import default_registry

        for identifier in self.adapter_ids:
            default_registry.unregister(identifier)
        self.adapter_ids = []

    def normalise_into(self, folder: Path, layers: list, project: QgsProject | None = None) -> Prepared:
        """Écrit des couches lisibles (un champ par statistique) et les ajoute au projet."""
        from .normalise import normalise, save

        project = project or QgsProject.instance()
        done, path = Prepared(), Path(folder) / "normalise.gpkg"
        for position, (layer, profile) in enumerate(layers):
            try:
                result = normalise(layer, profile)
                stored = save(result, path, position == 0)
            except OSError as error:
                done.lines.append(f"{layer.name()}{colon()}{error}")
                continue
            stored.setName(tr("{0} (lisible)").format(layer.name()))
            project.addMapLayer(stored)
            done.lines.append(f"{layer.name()}{colon()}{' '.join(result.notes)}")
        return done

    def propose_into(self, folder: Path, layers: list, entry: Entry | None = None) -> Prepared:
        """Propose un dashboard et l'enregistre comme dossier de travail. `entry` : le profil nommé choisi,
        dont la curation et les traductions priment sur les fichiers déposés. Lève OSError ou ValueError."""
        from ..qgis_io import workspace
        from .curation import load as load_curation
        from .curation import write_labels
        from .normalise import normalise, save
        from .propose import Table, build
        from .reader import humanize

        folder = Path(folder)
        tables = []
        for position, (layer, profile) in enumerate(layers):
            result = normalise(layer, profile)
            stored = save(result, folder / "normalise.gpkg", position == 0)
            tables.append(Table(f"t{position + 1}", humanize(layer.name()), stored, result.kind,
                                result.citations, layer.name(), result.full))

        def first(*candidates):
            return next((c for c in candidates if c is not None and Path(c).is_file()), None)

        labels = first(folder / "curation_libelles.csv", entry.labels if entry else None,
                       self.user_dir() / "curation_libelles.csv")
        curation, problems = load_curation(
            first(folder / "curation.json", entry.curation if entry else None,
                  self.user_dir() / "curation.json"), labels)
        for problem in problems:
            _log(problem)
        proposal = build(tables, folder / "derivees.gpkg", tr("Dashboard statistique"), layers[0][1],
                         curation)
        write_labels(folder / "curation_libelles.csv", curation.pending(), curation.glossary)
        workspace.save(proposal.dashboard, proposal.layers, folder / "travail")
        return Prepared(manifest=str(folder / "travail" / workspace.MANIFEST), notes=list(proposal.notes))
