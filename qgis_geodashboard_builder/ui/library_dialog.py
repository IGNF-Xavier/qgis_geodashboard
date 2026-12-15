"""Bibliothèque de modèles : parcourir, appliquer, enregistrer et supprimer des modèles de dashboard."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..core import library

SETTING = "geodashboard/library_dir"


def library_folder() -> Path:
    saved = QgsSettings().value(SETTING, "", type=str)
    return Path(saved) if saved else Path(QgsApplication.qgisSettingsDirPath()) / "geodashboard" / "modeles"


class LibraryDialog(QDialog):
    """`selected()` donne le fichier à appliquer après « Appliquer le modèle »."""

    def __init__(self, parent=None, folder: Path | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bibliothèque de modèles")
        self.resize(580, 460)
        self.folder = folder or library_folder()
        self.applied: Path | None = None
        layout = QVBoxLayout(self)
        self.where = QLabel()
        self.where.setWordWrap(True)
        layout.addWidget(self.where)
        self.models = QListWidget()
        layout.addWidget(self.models, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        row = QHBoxLayout()
        self.apply_button = QPushButton("Appliquer le modèle")
        self.remove_button = QPushButton("Supprimer")
        self.folder_button = QPushButton("Changer de dossier…")
        self.close_button = QPushButton("Fermer")
        for button in (self.apply_button, self.remove_button, self.folder_button):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self.close_button)
        layout.addLayout(row)
        self.models.currentRowChanged.connect(self.show_detail)
        self.models.itemDoubleClicked.connect(lambda _item: self.apply())
        self.apply_button.clicked.connect(self.apply)
        self.remove_button.clicked.connect(self.remove)
        self.folder_button.clicked.connect(self.change_folder)
        self.close_button.clicked.connect(self.reject)
        self.refresh()

    def refresh(self) -> None:
        self.infos = library.list_models(self.folder)
        self.where.setText(f"Dossier : {self.folder}")
        self.models.clear()
        for info in self.infos:
            self.models.addItem(QListWidgetItem(info.name if info.readable else f"{info.name} (illisible)"))
        if self.infos:
            self.models.setCurrentRow(0)
        else:
            self.show_detail(-1)

    def show_detail(self, row: int) -> None:
        info = self.infos[row] if 0 <= row < len(self.infos) else None
        self.apply_button.setEnabled(info is not None and info.readable)
        self.remove_button.setEnabled(info is not None)
        if info is None:
            self.detail.setText("Aucun modèle. « Enregistrer dans la bibliothèque… » (section Export) "
                                "en ajoute.")
        elif not info.readable:
            self.detail.setText(f"Fichier illisible : {info.problem}")
        else:
            self.detail.setText(f"{info.description or '(sans description)'}<br>"
                                f"{info.pages} page(s), {info.components} composant(s) · {info.modified}")

    def selected(self) -> Path | None:
        row = self.models.currentRow()
        return self.infos[row].path if 0 <= row < len(self.infos) else None

    def apply(self) -> None:
        path = self.selected()
        if path is not None and self.apply_button.isEnabled():
            self.applied = path
            self.accept()

    def remove(self) -> None:
        path = self.selected()
        if path is None:
            return
        answer = QMessageBox.question(self, "Supprimer le modèle",
                                      f"Supprimer définitivement « {path.name} » de la bibliothèque ?")
        if answer == QMessageBox.StandardButton.Yes:
            library.remove(path, self.folder)
            self.refresh()

    def change_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier de la bibliothèque", str(self.folder))
        if folder:
            self.folder = Path(folder)
            QgsSettings().setValue(SETTING, folder)
            self.refresh()
