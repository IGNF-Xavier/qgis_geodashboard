"""Actions du menu pour les couches statistiques décrites par un profil : normaliser, proposer un dashboard.

Les profils (JSON), la curation et la table de traductions sont des fichiers : voir `docs/profils.md`.
Dossier utilisateur : `<profil QGIS>/geodashboard/`
(`profiles/*.json`, `curation.json`, `curation_libelles.csv`)."""

from __future__ import annotations

from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsMessageLog

TAG = "GeoDashboard Builder"
MENU = "GeoDashboard Builder"


def _log(message: str, level=Qgis.MessageLevel.Warning) -> None:
    QgsMessageLog.logMessage(message, TAG, level)


class ProfileActions:
    def __init__(self, iface):
        self.iface = iface
        self.adapter_ids: list[str] = []
        self.actions: list = []
        self._dialog = None

    @staticmethod
    def user_dir() -> Path:
        return Path(QgsApplication.qgisSettingsDirPath()) / "geodashboard"

    @classmethod
    def user_profiles_dir(cls) -> Path:
        """Un fichier JSON par modèle de données (surcharge d'un profil livré ou nouveau modèle)."""
        return cls.user_dir() / "profiles"

    @classmethod
    def user_curation_path(cls) -> Path:
        """Curation par défaut ; `curation.json` dans le dossier de sortie a la priorité."""
        return cls.user_dir() / "curation.json"

    @classmethod
    def user_labels_path(cls) -> Path:
        return cls.user_dir() / "curation_libelles.csv"

    def profiles(self):
        from .profile import load_profiles

        profiles, problems = load_profiles(self.user_profiles_dir())
        for problem in problems:
            _log(problem)
        return profiles

    def recognised_layers(self, profiles) -> list:
        """Couches reconnues par un profil : dans la sélection, sinon (aucune) dans tout le projet."""
        from qgis.core import QgsProject, QgsVectorLayer

        from .normalise import pick_profile

        def keep(candidates):
            pairs = [(layer, pick_profile(layer, profiles)) for layer in candidates]
            return [(layer, profile) for layer, profile in pairs if profile is not None]

        selected = [
            layer
            for layer in self.iface.layerTreeView().selectedLayers()
            if isinstance(layer, QgsVectorLayer)
        ]
        found = keep(selected)
        if found:
            return found
        return keep(
            layer for layer in QgsProject.instance().mapLayers().values() if isinstance(layer, QgsVectorLayer)
        )

    def register(self) -> None:
        from ..adapters.registry import default_registry
        from .adapter import ProfileAdapter

        for identifier in self.adapter_ids:  # rechargement : les profils déposés sont repris
            default_registry.unregister(identifier)
        self.adapter_ids = []

        for profile in self.profiles().values():
            if profile.id not in default_registry.ids():
                default_registry.register(ProfileAdapter(profile))
                self.adapter_ids.append(profile.id)

    def add_actions(self) -> None:
        from qgis.PyQt.QtGui import QAction

        for text, tip, slot in (
            (
                "Normaliser des couches statistiques…",
                "Rend lisibles des couches statistiques décrites par un profil (un champ par statistique)",
                self.run_normalise,
            ),
            (
                "Proposer un dashboard à partir de couches statistiques…",
                "Normalise les couches reconnues par un profil, propose un dashboard "
                "et l'ouvre dans l'assistant",
                self.run_propose,
            ),
            (
                "Déposer des fichiers de profil, curation ou traductions…",
                "Valide puis copie des fichiers .json / .csv dans le dossier utilisateur de GeoDashboard",
                self.run_install,
            ),
            (
                "Copier le profil d'exemple…",
                "Enregistre un profil d'exemple à adapter pour décrire un nouveau modèle de données",
                self.run_export_example,
            ),
            (
                "Copier le jeu d'exemple (données fictives)…",
                "Enregistre des couches fictives, un profil, une curation et des traductions pour essayer",
                self.run_export_set,
            ),
            (
                "Ouvrir le dossier des profils et curations",
                "Ouvre dans l'explorateur le dossier où se trouvent les fichiers déposés",
                self.run_open_folder,
            ),
        ):
            action = QAction(text, self.iface.mainWindow())
            action.setToolTip(tip)
            action.triggered.connect(slot)
            self.iface.addPluginToMenu(MENU, action)
            self.actions.append(action)

    def run_propose(self) -> None:
        from qgis.core import QgsProject
        from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

        from .normalise import normalise, save
        from .propose import Table, build
        from .reader import humanize

        parent = self.iface.mainWindow()
        profiles = self.profiles()
        layers = self.recognised_layers(profiles)
        if not layers:
            QMessageBox.information(
                parent,
                TAG,
                "Aucune couche statistique reconnue par un profil dans la sélection ni dans le projet.",
            )
            return
        folder = QFileDialog.getExistingDirectory(parent, "Dossier de sortie (vide ou à créer)")
        if not folder:
            return
        folder = Path(folder)
        try:
            tables = []
            for position, (layer, profile) in enumerate(layers):
                result = normalise(layer, profile)
                stored = save(result, folder / "normalise.gpkg", position == 0)
                tables.append(
                    Table(
                        f"t{position + 1}",
                        humanize(layer.name()),
                        stored,
                        result.kind,
                        result.citations,
                        layer.name(),
                        result.full,
                    )
                )
            from .curation import load as load_curation

            labels = next(
                (c for c in (folder / "curation_libelles.csv", self.user_labels_path()) if c.is_file()), None
            )
            curation, problems = load_curation(
                next((c for c in (folder / "curation.json", self.user_curation_path()) if c.is_file()), None),
                labels,
            )
            for problem in problems:
                _log(problem)
            proposal = build(
                tables, folder / "derivees.gpkg", "Dashboard statistique", layers[0][1], curation
            )
            from .curation import write_labels

            write_labels(folder / "curation_libelles.csv", curation.pending(), curation.glossary)
            from ..qgis_io import workspace
            from ..ui.wizard_dialog import WizardDialog

            workspace.save(proposal.dashboard, proposal.layers, folder / "travail")
            dialog = WizardDialog(project=QgsProject.instance(), parent=parent)
            dialog.open_workspace(str(folder / "travail" / workspace.MANIFEST))
            dialog.show()
            self._dialog = dialog
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                parent,
                TAG,
                f"Proposition impossible : {error}\n\nCouches utilisées : "
                + ", ".join(layer.name() for layer, _profile in layers)
                + ".\nSélectionnez toutes les couches voulues, ou aucune pour prendre tout le projet.",
            )
            return
        if proposal.notes:
            self.iface.messageBar().pushInfo(TAG, " ".join(proposal.notes))

    def run_normalise(self) -> None:
        from qgis.core import QgsProject
        from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

        from .normalise import normalise, save

        profiles = self.profiles()
        layers = self.recognised_layers(profiles)
        if not layers:
            QMessageBox.information(
                self.iface.mainWindow(),
                TAG,
                "Aucune couche statistique reconnue par un profil dans la sélection ni dans le projet.",
            )
            return
        folder = QFileDialog.getExistingDirectory(self.iface.mainWindow(), "Dossier de sortie")
        if not folder:
            return
        path = Path(folder) / "normalise.gpkg"
        lines = []
        for position, (layer, profile) in enumerate(layers):
            try:
                result = normalise(layer, profile)
                stored = save(result, path, position == 0)
            except OSError as error:
                lines.append(f"{layer.name()} : {error}")
                continue
            stored.setName(f"{layer.name()} (lisible)")
            QgsProject.instance().addMapLayer(stored)
            lines.append(f"{layer.name()} : {' '.join(result.notes)}")
        QMessageBox.information(self.iface.mainWindow(), TAG, "\n".join(lines))

    def run_install(self) -> None:
        from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

        from .install import install

        parent = self.iface.mainWindow()
        files, _filter = QFileDialog.getOpenFileNames(
            parent,
            "Fichiers à déposer (profil, curation .json ; traductions .csv)",
            "",
            "Profils, curations et traductions (*.json *.csv)",
        )
        if not files:
            return
        results = install([Path(f) for f in files], self.user_dir())
        self.register()
        done = sum(1 for r in results if r.done)
        text = "\n\n".join(r.line() for r in results)
        if any(r.kind == "profile" and r.done for r in results):
            text += "\n\nLes profils sont pris en compte tout de suite (pas besoin de redémarrer QGIS)."
        box = QMessageBox.information if done == len(results) else QMessageBox.warning
        box(parent, TAG, f"{done} fichier(s) déposé(s) sur {len(results)}.\n\n{text}")

    def run_export_example(self) -> None:
        from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

        from .install import export_example

        parent = self.iface.mainWindow()
        target, _filter = QFileDialog.getSaveFileName(
            parent, "Enregistrer le profil d'exemple", "mon-modele.json", "Profil (*.json)"
        )
        if not target:
            return
        try:
            written = export_example(Path(target))
        except OSError as error:
            QMessageBox.warning(parent, TAG, f"Copie impossible : {error}")
            return
        QMessageBox.information(
            parent,
            TAG,
            f"Profil d'exemple enregistré : {written}\n\n"
            "Adaptez `id` et les noms de champs (docs/profils.md), puis déposez-le avec "
            "« Déposer des fichiers… ».",
        )

    def run_export_set(self) -> None:
        from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox

        from .install import export_example_set

        parent = self.iface.mainWindow()
        folder = QFileDialog.getExistingDirectory(parent, "Dossier où copier le jeu d'exemple")
        if not folder:
            return
        try:
            written = export_example_set(Path(folder) / "exemple_geodashboard")
        except OSError as error:
            QMessageBox.warning(parent, TAG, f"Copie impossible : {error}")
            return
        QMessageBox.information(
            parent, TAG, f"{len(written)} fichiers copiés dans {written[0].parent}.\nLisez LISEZMOI.txt."
        )

    def run_open_folder(self) -> None:
        from qgis.PyQt.QtCore import QUrl
        from qgis.PyQt.QtGui import QDesktopServices

        folder = self.user_dir()
        (folder / "profiles").mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def unload(self) -> None:
        for action in self.actions:
            self.iface.removePluginMenu(MENU, action)
            action.deleteLater()
        self.actions = []
        from ..adapters.registry import default_registry

        for identifier in self.adapter_ids:
            default_registry.unregister(identifier)
        self.adapter_ids = []
