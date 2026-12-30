"""Rapport de qualité des données : lecture à l'écran et export (page HTML, tableur CSV)."""

from __future__ import annotations

from collections.abc import Sequence

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import files
from ..core.i18n import tr
from ..core.quality import HEADERS, SEVERITIES, Finding, Table, to_csv, to_html


class QualityDialog(QDialog):
    def __init__(self, findings: Sequence[Finding], tables: Sequence[Table], title: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowModality(Qt.WindowModality.WindowModal)       # QGIS reste utilisable
        self.findings, self.tables, self.title = list(findings), list(tables), title
        self.setWindowTitle(tr("Qualité des données"))
        self.resize(1100, 560)
        layout = QVBoxLayout(self)
        counts = ", ".join(f"{sum(f.severity == s for f in findings)} {s.lower()}(s)" for s in SEVERITIES)
        self.summary = QLabel(tr("{0} constat(s) sur {1} table(s) : {2}. Les données ne sont pas "
                                 "modifiées.").format(len(findings), len(tables), counts))
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.table = QTableWidget(len(findings), len(HEADERS))
        self.table.setHorizontalHeaderLabels(list(HEADERS))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        for row, finding in enumerate(findings):
            for column, value in enumerate(finding.row()):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
                self.table.setItem(row, column, item)
        header = self.table.horizontalHeader()
        for column, width in enumerate((50, 70, 120, 360, 140, 180, 180)):
            self.table.setColumnWidth(column, width)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.resizeRowsToContents()
        layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        self.html_button = QPushButton(tr("Exporter en page HTML…"))
        self.csv_button = QPushButton(tr("Exporter en CSV (tableur)…"))
        close = QPushButton(tr("Fermer"))
        for button in (self.html_button, self.csv_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.html_button.clicked.connect(lambda: self.save("html"))
        self.csv_button.clicked.connect(lambda: self.save("csv"))
        close.clicked.connect(self.accept)

    def save(self, kind: str, path: str | None = None) -> None:
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le rapport"),
                                        f"qualite_donnees.{kind}",
                                                  tr("Page HTML (*.html)") if kind == "html" else tr(
                                        "CSV (*.csv)"))
            if not path:
                return
        try:
            if kind == "html":
                files.write_bytes(path, to_html(self.findings, self.title, self.tables).encode("utf-8"))
            else:
                files.write_bytes(path, to_csv(self.findings).encode("utf-8-sig"))
        except OSError as error:
            self.summary.setText(tr("Rapport non enregistré : {0}").format(error))
            return
        self.summary.setText(tr("Rapport enregistré : {0}").format(path))
