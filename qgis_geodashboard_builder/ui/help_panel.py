"""Volet d'aide : le guide du plugin dans un panneau Qt natif (pas de vue web), suivant la section ouverte."""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QComboBox, QLineEdit, QTextBrowser, QVBoxLayout, QWidget

from ..core import help as guide
from ..core.i18n import tr


class HelpPanel(QWidget):
    """Sommaire, recherche et texte du chapitre. `show_section(n)` ouvre le chapitre de la section n."""

    def __init__(self, parent: QWidget | None = None, markdown: str | None = None) -> None:
        super().__init__(parent)
        self.markdown = markdown if markdown is not None else guide.read_guide()
        self.chapters = guide.chapters(self.markdown)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr("Chercher dans l'aide…"))
        self.search_edit.setClearButtonEnabled(True)
        self.contents = QComboBox()
        self.contents.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.contents.addItem(tr("Sommaire"), None)
        for number, chapter in enumerate(self.chapters):
            self.contents.addItem(("    " if chapter.level == 3 else "") + chapter.title, number)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(False)
        self.text.setReadOnly(True)
        for widget in (self.search_edit, self.contents, self.text):
            layout.addWidget(widget, 1 if widget is self.text else 0)
        self.search_edit.textChanged.connect(self.search)
        self.contents.activated.connect(self.choose)

    def show_markdown(self, markdown: str) -> None:
        self.text.setMarkdown(markdown)
        self.text.moveCursor(self.text.textCursor().MoveOperation.Start)

    def show_section(self, section: int) -> None:
        """Ouvre le chapitre de la section d'éditeur `section`, sauf si une recherche est en cours."""
        if self.search_edit.text().strip():
            return
        chapter = guide.for_section(self.markdown, section)
        if chapter is None:
            return
        index = self.chapters.index(chapter)
        self.contents.setCurrentIndex(index + 1)
        self.show_markdown(chapter.body)

    def choose(self, row: int) -> None:
        number = self.contents.itemData(row)
        self.search_edit.blockSignals(True)
        self.search_edit.clear()
        self.search_edit.blockSignals(False)
        if number is not None:
            self.show_markdown(self.chapters[number].body)

    def search(self, query: str) -> None:
        if not query.strip():
            return
        hits = guide.search(self.markdown, query)
        if not hits:
            self.text.setPlainText(tr("Aucun chapitre ne contient « {0} ».").format(query.strip()))
            return
        self.show_markdown("\n\n---\n\n".join(c.body for c in hits))


def toggle_text(visible: bool) -> str:
    return tr("Aide ▸") if visible else tr("◂ Aide")


def handle_text(visible: bool) -> str:
    """Poignée verticale sur le bord droit : une flèche et le mot « Aide » écrit en colonne."""
    return ("▸" if visible else "◂") + "\n\n" + "\n".join(tr("Aide"))

