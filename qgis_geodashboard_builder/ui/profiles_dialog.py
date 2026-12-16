"""Profils : la liste, ce que chacun contient, et ce qu'on peut en faire (importer, partager, dupliquer,
supprimer). Le choix et l'enregistrement pendant la construction sont dans la fenêtre principale."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsProject, QgsSettings
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .. import compat
from ..profiles.install import export_example, export_example_set
from ..profiles.store import ProfileStore, StoreError
from .library_folder import SETTING
from .reading_dialog import ReadingDialog

TITLE = "Gérer les profils"


class ProfilesDialog(QDialog):
    def __init__(self, store: ProfileStore, parent=None, project=None) -> None:
        super().__init__(parent)
        self.store, self.project = store, project or QgsProject.instance()
        self.entries: list = []
        self.setWindowTitle(TITLE)
        self.resize(680, 500)
        layout = QVBoxLayout(self)
        intro = QLabel("Un profil garde ce qu'on réutilise : règles de lecture de tables statistiques, "
                       "présentation d'un dashboard, curation, traductions. Il se choisit pendant la "
                       "construction, et s'enregistre depuis celle-ci.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.list = QListWidget()
        layout.addWidget(self.list, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        row = QHBoxLayout()
        self.import_button = QPushButton("Importer…")
        self.import_button.setToolTip("Fichiers .json / .csv, ou un profil exporté (.zip)")
        self.export_button = QPushButton("Exporter pour partager…")
        self.copy_button = QPushButton("Dupliquer")
        self.delete_button = QPushButton("Supprimer")
        for button in (self.import_button, self.export_button, self.copy_button, self.delete_button):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.new_button = QPushButton("Nouvelles règles de lecture…")
        self.new_button.setToolTip("Décrire la forme de vos tables statistiques à partir d'une couche")
        row.addWidget(self.new_button)
        row.addStretch(1)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.example_button = QPushButton("Exemple de règles de lecture…")
        self.set_button = QPushButton("Jeu d'exemple complet…")
        self.folder_button = QPushButton("Ouvrir le dossier")
        self.shared_button = QPushButton("Dossier de modèles partagé…")
        close = QPushButton("Fermer")
        for button in (self.example_button, self.set_button, self.folder_button, self.shared_button):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(close)
        layout.addLayout(row)
        self.list.currentRowChanged.connect(self.show_detail)
        self.new_button.clicked.connect(self.new_rules)
        self.import_button.clicked.connect(lambda: self.import_files())
        self.export_button.clicked.connect(lambda: self.export())
        self.copy_button.clicked.connect(self.duplicate)
        self.delete_button.clicked.connect(self.delete)
        self.example_button.clicked.connect(self.save_example)
        self.set_button.clicked.connect(self.save_example_set)
        self.folder_button.clicked.connect(self.open_folder)
        self.shared_button.clicked.connect(self.change_shared_folder)
        close.clicked.connect(self.accept)
        self.refresh()

    def refresh(self, select: str = "") -> None:
        self.entries = self.store.entries()
        self.list.clear()
        for entry in self.entries:
            mark = " (livré)" if entry.builtin else ""
            self.list.addItem(f"{entry.name}{mark} — {', '.join(entry.parts) or 'vide'}")
        row = next((i for i, e in enumerate(self.entries) if e.key == select), 0)
        self.list.setCurrentRow(row if self.entries else -1)
        self.show_detail(self.list.currentRow())

    def selected(self):
        row = self.list.currentRow()
        return self.entries[row] if 0 <= row < len(self.entries) else None

    def show_detail(self, row: int) -> None:
        entry = self.selected()
        for button in (self.export_button, self.copy_button):
            button.setEnabled(entry is not None)
        self.delete_button.setEnabled(entry is not None and not entry.builtin)
        self.detail.setText("" if entry is None else (entry.description or "(sans description)"))

    def new_rules(self) -> None:
        dialog = ReadingDialog(self.project, self.store, self)
        compat.exec_dialog(dialog)
        if dialog.saved is not None:
            self.refresh(dialog.saved.key)

    def import_files(self, paths: list[str] | None = None) -> None:
        if paths is None:
            paths, _ = QFileDialog.getOpenFileNames(self, "Importer un profil", "",
                                                    "Profil ou fichiers (*.zip *.json *.csv)")
        if not paths:
            return
        entry, messages = self.store.import_files(Path(p) for p in paths)
        self.refresh(entry.key if entry else "")
        head = f"Profil « {entry.name} » importé." if entry else "Rien n'a été importé."
        self.detail.setText("<br>".join([head, *messages]))

    def export(self, path: str | None = None) -> None:
        entry = self.selected()
        if entry is None:
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Exporter le profil", f"{entry.name}.zip",
                                                  "Profil exporté (*.zip)")
        if path:
            try:
                self.store.export(entry, Path(path))
            except OSError as error:
                self.detail.setText(f"Export impossible : {error}")
                return
            self.detail.setText(f"Profil exporté : {path}")

    def duplicate(self) -> None:
        entry = self.selected()
        if entry is None:
            return
        try:
            copy = self.store.duplicate(entry)
        except (StoreError, OSError) as error:
            self.detail.setText(f"Copie impossible : {error}")
            return
        self.refresh(copy.key)

    def delete(self) -> None:
        entry = self.selected()
        if entry is None or entry.builtin:
            return
        answer = QMessageBox.question(self, "Supprimer le profil",
                                      f"Supprimer définitivement le profil « {entry.name} » ?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.store.delete(entry)
        except (StoreError, OSError) as error:
            self.detail.setText(f"Suppression impossible : {error}")
            return
        self.refresh()

    def save_example(self) -> None:
        target, _ = QFileDialog.getSaveFileName(self, "Enregistrer le profil d'exemple", "mon-modele.json",
                                                "Profil (*.json)")
        if target:
            try:
                written = export_example(Path(target))
            except OSError as error:
                self.detail.setText(f"Copie impossible : {error}")
                return
            self.detail.setText(f"Exemple enregistré : {written}. Adaptez `id` et les noms de champs, puis "
                                "importez-le.")

    def save_example_set(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier où copier le jeu d'exemple")
        if folder:
            try:
                written = export_example_set(Path(folder) / "exemple_geodashboard")
            except OSError as error:
                self.detail.setText(f"Copie impossible : {error}")
                return
            self.detail.setText(f"{len(written)} fichiers copiés dans {written[0].parent}. "
                                "Lisez LISEZMOI.txt.")

    def open_folder(self) -> None:
        self.store.root.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.user_dir)))

    def change_shared_folder(self) -> None:
        """Dossier des modèles (`.geodashboard.json`) : le choisir sur un partage les met en commun."""
        current = str(self.store.library_dir or "")
        folder = QFileDialog.getExistingDirectory(self, "Dossier des modèles partagés", current)
        if folder:
            self.store.library_dir = Path(folder)
            QgsSettings().setValue(SETTING, folder)
            self.refresh()
