"""Éditeur de dashboard : quatre sections accessibles dans n'importe quel ordre, état conservé."""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

from qgis.core import QgsApplication, QgsProject, QgsProviderRegistry, QgsSettings, QgsVectorLayer
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QRect, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon, QKeySequence, QPainter, QShortcut
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import compat
from ..adapters.base import FieldSchema, LayerSchema
from ..adapters.registry import apply_hints, default_registry
from ..core import catalogue, config, library, reuse, wizard
from ..core.cartogram import CartogramError, distort
from ..core.charts import (
    CHART_KINDS,
    CLICKABLE,
    DEFAULT_BINS,
    DISPLAY_KINDS,
    DISPLAYS,
    DISTRIBUTIONS,
    EXCLUDABLE,
    FLOWS,
    MAX_BANDS,
    MAX_BINS,
    MAX_CHARTS,
    MAX_EXCLUDED,
    MIN_BINS,
    OWN_DRAWING,
    PERIODS,
    chart_problem,
    compute_chart,
    default_title,
    row_label,
)
from ..core.classification import ClassificationError
from ..core.cleaning import (
    Cleaning,
    analyze,
    apply_cleaning,
    carry_over,
    parse_codes,
    parse_texts,
)
from ..core.config import MAX_NOTES, PRINT_ORIENTATIONS, PRINT_SIZES, ConfigError
from ..core.explain import in_words
from ..core.header import LOGO_TYPES, MAX_ALT, MAX_BRAND, logo_problem
from ..core.i18n import colon, tr
from ..core.indicators import compute
from ..core.journal import failure as log_failure
from ..core.journal import note as log_note
from ..core.maps import MAIN_MAP
from ..core.model import Component, Dashboard, Geometry, Indicator, Page, Role, Source
from ..core.present import format_number
from ..core.profiler import Kind, RoleProposal, profile_table
from ..core.quality import Table as QualityTable
from ..core.quality import report as quality_report
from ..core.templates import DEFAULT_PAGE_TITLES, MAX_CARDS, MAX_FILTERS, required_fields
from ..core.territory import ENTITY_FIELD, territory_label
from ..core.thematic import (
    CARTOGRAM_TEMPLATES,
    CIRCLE_TEMPLATES,
    MAX_PARTS,
    SERIES_TEMPLATES,
    SIZE_COLOR,
    THEMATIC_LABELS,
    THEMATIC_TEMPLATES,
    min_series,
)
from ..core.units import MAX_UNIT, MAX_YEAR, earlier_field, evolution_line
from ..exporters.html_folder import is_previous_export
from ..exporters.manifest import ExportError, extra_map_blocks, map_block, plan_export
from ..profiles.actions import ProfileActions
from ..profiles.install import export_example_set
from ..profiles.normalise import pick_profile
from ..profiles.store import StoreError
from ..qgis_io import layer_metadata, project_store, workspace
from ..qgis_io.exporter import ExportJob, ExportTask, classify_maps
from ..qgis_io.geometry_check import geometry_stats
from ..qgis_io.geometry_export import GeometryExportError
from ..qgis_io.layer_diagram import diagram_problem, has_diagram, read_layer_diagram
from ..qgis_io.layer_reader import (
    LayerError,
    ReadColumnsTask,
    ReadShapesTask,
    check_layer,
    describe_layer,
    field_aliases,
    field_names,
)
from ..qgis_io.layer_style import StyleError, has_custom_style, read_layer_style, style_problem
from ..qgis_io.series import MAX_SERIES, SeriesJob, SeriesTask, previous_series
from .catalogue_dialog import CatalogueDialog, user_catalogue_path
from .computed_dialog import ComputedActions
from .descriptions import DescriptionActions, gone
from .editor_actions import ELEMENT_PANEL, EditorActions
from .field_list import FieldList
from .help_panel import HelpPanel, handle_text, toggle_text
from .home_page import HomePage, StatisticsPage
from .layout_canvas import Content, LayoutCanvas, entity_of, path_of, shape_of
from .levels import LevelActions
from .library_folder import library_folder
from .overlays import OverlayActions
from .profiles_dialog import ProfilesDialog
from .project_watch import ProjectWatch
from .quality_dialog import QualityDialog
from .structure_panel import StructurePanel

TITLE = "GeoDashboard Builder"
MAX_FIELDS = 60
ROLE_LABELS = {
    Role.IDENTIFIER: tr("Identifiant"), Role.CODE: "Code", Role.NAME: tr("Nom"), Role.NOMINAL: tr(
                                        "Catégorie"),
    Role.COUNT: tr("Effectif"), Role.RATE: tr("Taux"), Role.MEASURE: tr("Mesure"), Role.TEMPORAL: tr("Date"),
    Role.UNKNOWN: tr("Ignorer"),
}
TEMPLATE_LABELS = {"choropleth": tr("Carte choroplèthe"), "proportional_symbols": tr(
                                        "Symboles proportionnels"),
                   "categorical": tr("Carte par catégories"),
                   "qgis": tr("Style de la couche QGIS"), "qgis_diagram": tr("Diagrammes de la couche QGIS")}
THEMATIC_ADVICE = {
    "dorling": tr("chaque territoire devient un cercle dont la surface suit la variable ; les cercles "
                  "s'écartent sans se chevaucher. Compare bien les poids, mais perd les formes."),
    "cartogram": tr("les territoires sont déformés pour que leur surface suive la variable, en restant "
                    "voisins. Le résultat est approché quand les contrastes sont forts."),
    "colored_symbols": tr("la surface du cercle montre un effectif, sa couleur les classes d'un taux."),
    "pie": tr("la répartition entre plusieurs champs par entité ; au-delà de quelques secteurs, les "
              "angles se comparent mal."),
    "stacked": tr("les champs empilés par entité : la hauteur montre le total, les tranches la "
                  "répartition."),
    "text": tr("les valeurs elles-mêmes, écrites sur la carte ; lisible avec peu d'entités et peu de "
               "champs."),
    "bars": tr("les champs côte à côte par entité, plus faciles à comparer que des secteurs."),
    "dots": tr("un point pour une quantité donnée, placé au hasard dans l'entité : la position d'un "
               "point n'a pas de sens."),
    "bivariate": tr("deux variables croisées en trois classes chacune (neuf couleurs)."),
}
VERDICT_LABELS = {"recommended": tr("recommandé"), "possible": "possible", "discouraged": tr("déconseillé"),
                  "impossible": "impossible"}
CLASSIFICATION_LABELS = {"quantile": tr("Quantiles"), "equal_interval": tr("Intervalles égaux"),
                         "jenks": tr("Seuils naturels (Jenks)"), "manual": tr("Seuils saisis à la main")}
SECTIONS = (tr("Données"), tr("Champs et nettoyage"), tr("Composer le dashboard"), tr("Exporter"))
SIDEBAR_PAGES = (0, 1, 5, 6)             # page ouverte par chaque étape
CANVAS_SECTIONS = (2, 3, 4, 5, 7)       # structure à gauche, aperçu au centre, réglages à droite
PANEL_WIDTH = 430
THUMBS = Path(__file__).resolve().parent / "thumbs"
PANEL_TITLES = (tr("Les données"), tr("Les champs"), tr("Réglages de la carte"), tr("Réglages du chiffre"),
                tr("Réglages du graphique"), tr("Réglages du dashboard entier"), tr("Export"), tr(
                                        "Réglages de l'élément"))
# Deux niveaux bien distincts : le bandeau du projet de dashboard, et les zones de travail encadrées.
LOOK = """
QFrame#projectBar {{ background: palette(base); border: 1px solid palette(mid); border-radius: 6px; }}
QFrame#workZone {{ border: 1px solid palette(mid); border-radius: 6px; }}
QLabel#zoneTitle {{ background: palette(midlight); padding: 5px 8px; font-weight: bold; border: none; }}
QLabel#projectCaption {{ color: palette(highlight); font-weight: bold; }}
QFrame#dashboardHeader {{ background: #1f4e8c; border-radius: 4px; }}
QFrame#dashboardHeader QLabel {{ color: white; font-weight: bold; }}
QPushButton, QToolButton, QComboBox, QLabel, QLineEdit, QCheckBox, QGroupBox, QListWidget, QTableWidget,
QPlainTextEdit, QSpinBox, QDoubleSpinBox, QHeaderView {{ font-size: {size}pt; }}
"""
SHORT_LABELS = {"qgis": tr("Style QGIS"), "qgis_diagram": tr("Diagrammes QGIS"), "no_map": tr("Sans carte")}
MAX_PREVIEW_DISTORTED = 500
CHARTS = 4
LAYOUT = 5
EXPORT = 6
HOME, STATISTICS, EDITOR = 0, 1, 2
SIMPLE_EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "communes_exemple.gpkg"
FAILURES = (ExportError, FileExistsError, ClassificationError, GeometryExportError, LayerError, OSError)


def _combo(parent: QWidget | None = None) -> QComboBox:
    return QComboBox(parent)


class _Heading(QLabel):
    """Titre sur une ligne, terminé par « … » quand la place manque (l'infobulle le donne en entier)."""

    def shown(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())

    def paintEvent(self, _event) -> None:    # noqa: N802
        painter = QPainter(self)
        painter.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter), self.shown())


class WizardDialog(EditorActions, OverlayActions, LevelActions, DescriptionActions, ComputedActions,
                   ProjectWatch, QDialog):
    canvas_sections = CANVAS_SECTIONS

    def __init__(self, parent: QWidget | None = None, project: QgsProject | None = None) -> None:
        super().__init__(parent)
        self.project = project or QgsProject.instance()
        self.watch_project()
        self.setWindowTitle(TITLE)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        self.setSizeGripEnabled(True)
        self.resize(1320, 780)
        saved = QgsSettings().value("geodashboard/window")      # taille et position de la dernière fois
        if saved:
            self.restoreGeometry(saved)
        self.fit_screen()
        self.layer: QgsVectorLayer | None = None
        self.table = None
        self.roles: dict[str, Role] = {}
        self.confirmed: set[str] = set()
        self.held_roles: dict[str, tuple[RoleProposal, Kind]] = {}   # rôles à garder à la relecture
        self.user_labels: dict[str, str] = {}           # libellés saisis à l'étape « Champs et nettoyage »
        self.user_units: dict[str, str] = {}            # unité et année saisies au même endroit
        self.user_years: dict[str, str] = {}
        self.recommendation_items: list = []
        self.task: ReadColumnsTask | None = None
        self.exported: Path | None = None
        self.export_task: ExportTask | None = None
        self.export_dashboard_built: Dashboard | None = None

        self.proposal = None
        self.charts: list[dict] = []
        self.layout_frames: dict = {}       # page → composant → cadre (section Mise en page)
        self.decor: list[dict] = []         # titres, textes, images posés dans la section Mise en page
        self.tabs: list[dict] | None = None   # onglets de la section Mise en page (sinon préréglage)
        self.unplaced: set[str] = set()       # éléments retirés de tout onglet
        self.shapes: list | None = None     # géométries de l'aperçu natif, et leur couche
        self.shapes_layer: str | None = None
        self.shapes_task = None
        self.geometries: list = []
        self.distorted: tuple | None = None
        self.preview_block: dict | None = None
        self.extra: list[dict] = []        # tables complémentaires : id, couche, colonnes, profil, jointure
        self.extra_tasks: list = []
        self.reading = False                      # lecture de la couche principale en cours
        self.cards: list[Indicator] | None = None      # None : cartes proposées, qui suivent la carte
        self.cleaning: Cleaning | None = None
        self.pending_saved: wizard.Saved | None = None
        self.saved_dashboard: Dashboard | None = None
        self.saved_layer: QgsVectorLayer | None = None
        self.profile_actions = ProfileActions()
        self.then_show: int | None = None          # section à montrer après la reprise en cours
        self.pending_export: str | None = None     # réexport demandé depuis l'accueil
        self.pending_example = False
        self.snapshot = ""                # dashboard tel que lu ou tel que le profil l'a posé
        self.saved_state = ""             # dashboard tel qu'enregistré : sinon, fermer le demande
        self.rendered = ""                # dashboard que montre l'aperçu
        self.refreshing = False
        self.propose_after_read = False    # parcours « à partir d'une couche » : montrer tout de suite
        self.map_notes: list[str] = []
        self.export_mode = "export"
        self.message_label: QLabel | None = None
        self.preview_dirs: list[Path] = []
        self._keep: dict | None = None
        self.table_columns: list[str] | None = None   # colonnes du tableau, si reprises d'un dashboard
        self.opened_layers: dict[str, QgsVectorLayer] = {}   # dossier de travail ouvert : couche par source
        self.computed: list = []                  # champs calculés de la couche lue (model.Computed)
        self.computed_added: set[str] = set()     # leurs noms, parmi les colonnes lues
        self.computed_problems: list[str] = []
        self.related_opened: dict[str, QgsVectorLayer] = {}  # tables liées d'un dossier de travail ouvert
        self.read_fids: list[int] = []            # identifiants des entités, dans l'ordre des colonnes

        outer = QHBoxLayout(self)
        self.screens = QStackedWidget()
        outer.addWidget(self.screens, 1)
        self.home, self.statistics = HomePage(), StatisticsPage()
        self.editor = QWidget()
        self.screens.addWidget(self._scrolling(self.home))
        self.screens.addWidget(self.statistics)
        self.screens.addWidget(self.editor)
        editor_layout = QVBoxLayout(self.editor)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.addWidget(self._profile_bar())
        editor_layout.addWidget(self._stale_bar())
        editor_layout.addWidget(self._gone_bar())
        root = QHBoxLayout()
        editor_layout.addLayout(root, 1)
        self.sidebar = QListWidget()
        self.sidebar.setWordWrap(True)
        self.sidebar.setSpacing(2)
        for name in SECTIONS:
            self.sidebar.addItem(QListWidgetItem(name))
        self.structure = StructurePanel()
        self.left_column = QWidget()
        self.left_column.setFixedWidth(300)      # les noms des éléments ne sont plus coupés au début
        left = QVBoxLayout(self.left_column)
        left.setContentsMargins(0, 0, 0, 0)
        left.addWidget(self.sidebar)
        left.addWidget(self.structure, 1)
        self.field_list = FieldList()
        left.addWidget(self.field_list)
        left.addStretch(0)
        root.addWidget(self.left_column)
        body = QVBoxLayout()
        root.addLayout(body, 1)
        self.pages = QStackedWidget()
        self.splitter = QSplitter()
        self.splitter.setChildrenCollapsible(False)
        body.addWidget(self.splitter, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        self.cancel_button = QPushButton(tr("Annuler l'export"))
        self.cancel_button.setVisible(False)
        for build in (self._page_data, self._page_fields, self._page_map, self._page_cards,
                      self._page_charts, self._page_layout, self._page_export, self._page_element):
            self.pages.addWidget(self._scrolling(build()))
        for row in (*self.dashboard_rows, self.thematic_rows[tr("Filtres du dashboard")], self.card_reset,
                    self.print_row):                            # réglages du dashboard entier
            self.dashboard_layout.addWidget(row)
        self.dashboard_layout.addStretch(1)
        self.canvas_box, _title = self._zone(tr("Aperçu — cliquez un élément pour le régler à droite"),
                                             self.layout_canvas)
        self.panel_box, self.panel_title = self._zone(PANEL_TITLES[0], self.pages)
        for box in self.pages.findChildren(QComboBox):       # un libellé long ne doit pas élargir le panneau
            box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(12)
        self.splitter.addWidget(self.canvas_box)
        self.splitter.addWidget(self.panel_box)
        points = max(self.sidebar.font().pointSizeF(), self.font().pointSizeF(), 9.0)
        self.setStyleSheet(LOOK.format(size=round(points, 1)))
        self.splitter.setStretchFactor(0, 1)
        self.layout_canvas.selection_changed.connect(self.tile_selected)
        self.layout_canvas.page_changed.connect(self.page_shown)
        self.layout_canvas.changed.connect(self.sync_structure)
        self.layout_canvas.delete_requested.connect(lambda: self.delete_elements(self.selected_cids()))
        self.structure.add.connect(self.add_element)
        self.structure.chosen.connect(self.structure_chosen)
        self.structure.act.connect(self.structure_action)
        self.structure.move_to.connect(self.move_selection)
        self.field_list.chosen.connect(self.field_menu)
        self.layout_canvas.field_dropped.connect(self.field_dropped)
        self.live = QTimer(self)                  # l'aperçu suit les réglages, sans à-coups
        self.live.setSingleShot(True)
        self.live.setInterval(300)
        self.live.timeout.connect(self.refresh_if_changed)
        for signal in (self.classes_spin.valueChanged, self.dot_spin.valueChanged, self.fixed_check.toggled,
                       self.flannery_check.toggled, self.color_box.activated, self.print_size.activated):
            signal.connect(lambda _value: self.live.start())
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        body.addWidget(self.status_label)
        buttons = QHBoxLayout()
        self.home_button = QPushButton(tr("Accueil"))
        self.preview_button = QPushButton(tr("Aperçu"))
        self.preview_button.setToolTip(tr("Ouvre le dashboard dans le navigateur, sans l'enregistrer"))
        self.back_button, self.next_button = QPushButton(tr("Précédent")), QPushButton(tr("Suivant"))
        self.close_button = QPushButton(tr("Fermer"))
        buttons.addWidget(self.progress, 1)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        for button in (self.back_button, self.next_button, self.close_button):
            buttons.addWidget(button)
        body.addLayout(buttons)
        self.help_button = QPushButton()
        self.help_button.setToolTip(tr("Aide : le guide, au chapitre de la section ouverte (F1)."))
        self.export_go_button = QPushButton(tr("Exporter…"))
        self.export_go_button.clicked.connect(lambda: self.go(EXPORT))
        for button in (self.preview_button, self.export_go_button, self.help_button, self.home_button):
            self.top_row.addWidget(button)
        self.title_edit.textChanged.connect(self.heading.setText)
        self.title_edit.textChanged.connect(self.heading.setToolTip)
        self.help_panel = HelpPanel()
        self.help_panel.setMinimumWidth(280)
        self.help_panel.setMaximumWidth(460)
        outer.addWidget(self.help_panel)
        self.help_handle = QToolButton()
        self.help_handle.setAutoRaise(True)
        self.help_handle.setFixedWidth(24)
        self.help_handle.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.help_handle.setToolTip(tr("Déplier ou replier l'aide (F1)"))
        outer.addWidget(self.help_handle)
        self.help_handle.clicked.connect(lambda: self.show_help(self.help_panel.isHidden()))
        self.help_button.clicked.connect(lambda: self.show_help(self.help_panel.isHidden()))
        QShortcut(QKeySequence("F1"), self, activated=lambda: self.show_help(self.help_panel.isHidden()))
        screen = QApplication.primaryScreen().availableGeometry().width()
        narrow = 1024 <= screen < 1500                  # portable : l'aide, repliée, laisse la fenêtre tenir
        self.show_help(QgsSettings().value("geodashboard/help_open", not narrow, type=bool))
        self.sidebar.currentRowChanged.connect(self.sidebar_row)
        self.back_button.clicked.connect(lambda: self.go(self.pages.currentIndex() - 1))
        self.next_button.clicked.connect(lambda: self.go(self.pages.currentIndex() + 1))
        self.close_button.clicked.connect(self.close)
        self.preview_button.clicked.connect(self.preview)
        self.home_button.clicked.connect(self.show_home)
        self.connect_home()
        self.fill_layers()
        self.check_saved()
        self.fill_profiles()
        self.go(0)
        self.show_home()

    # ---- accueil et parcours
    def connect_home(self) -> None:
        home, stats = self.home, self.statistics
        home.help_button.clicked.connect(lambda: self.show_help(self.help_panel.isHidden()))
        home.from_layer.connect(self.start_from_layer)
        home.from_statistics.connect(self.show_statistics)
        home.example.connect(self.open_example)
        home.open_saved.connect(self.resume)
        home.export_again.connect(self.export_again)
        home.open_other.connect(self.open_workspace)
        home.manage_profiles.connect(self.manage_profiles)
        stats.back.connect(self.show_home)
        stats.propose.connect(self.propose_statistics)
        stats.prepare.connect(self.prepare_statistics)
        stats.manage_profiles.connect(self.manage_profiles)

    def show_home(self) -> None:
        self.check_saved()
        self.screens.setCurrentIndex(HOME)

    def start_from_layer(self) -> None:
        self.propose_after_read = True
        if self.layer is None:
            self.fill_layers()
        self.go(0)

    def show_statistics(self) -> None:
        actions = self.profile_actions
        entries = [e for e in actions.store(library_folder()).entries() if e.curation or e.labels]
        self.statistics.fill(self.project, actions.profiles(), entries)
        self.screens.setCurrentIndex(STATISTICS)

    def manage_profiles(self) -> None:
        dialog = ProfilesDialog(self.profile_actions.store(library_folder()), self, self.project)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)       # QGIS reste utilisable
        compat.exec_dialog(dialog)
        self.profiles_changed()

    def profiles_changed(self) -> None:
        self.profile_actions.register()
        self.fill_profiles()
        if self.screens.currentIndex() == STATISTICS:
            self.show_statistics()

    # ---- profil choisi pendant la construction
    def _profile_bar(self) -> QWidget:
        self.profile_bar = QFrame()
        self.profile_bar.setObjectName("projectBar")
        row = self.top_row = QHBoxLayout(self.profile_bar)
        caption = QLabel(tr("Projet"))
        caption.setObjectName("projectCaption")
        row.addWidget(caption)
        self.heading = _Heading()
        font = self.heading.font()
        font.setBold(True)
        self.heading.setFont(font)
        self.heading.setMaximumWidth(60 * self.heading.fontMetrics().averageCharWidth())   # suit la police
        self.heading.setMinimumWidth(40)     # un titre long se tronque au lieu d'élargir la fenêtre
        row.addWidget(self.heading)
        row.addSpacing(16)
        row.addWidget(QLabel(tr("Profil")))
        self.profile_box = _combo()
        self.profile_box.setToolTip(tr("Reprend la présentation enregistrée dans un profil ; ceux qui "
                                       "correspondent à vos données sont en tête."))
        row.addWidget(self.profile_box, 1)
        self.profile_save_button = QPushButton(tr("Enregistrer"))
        self.profile_save_as_button = QPushButton(tr("Enregistrer sous…"))
        self.profile_manage_button = QPushButton(tr("Gérer…"))
        for button in (self.profile_save_button, self.profile_save_as_button, self.profile_manage_button):
            row.addWidget(button)
        self.profile_box.activated.connect(self.choose_profile)
        self.profile_save_button.clicked.connect(self.save_profile)
        self.profile_save_as_button.clicked.connect(lambda: self.save_profile_as())
        self.profile_manage_button.clicked.connect(self.manage_profiles)
        return self.profile_bar

    def fill_profiles(self, select: str | None = None) -> None:
        """Les profils qui ont une présentation ; « reconnu » : tout ce qu'il demande est dans les données."""
        keep = select if select is not None else self.profile_box.currentData()
        entries = []
        if self.table is not None:
            for entry in self.profile_actions.store(library_folder()).entries():
                if entry.presentation is not None:
                    fit = self.profile_fits(entry.presentation)
                    if fit is not None:
                        entries.append((not fit, entry.name.casefold(), entry))
        self.profile_box.blockSignals(True)
        self.profile_box.clear()
        self.profile_box.addItem(tr("(aucun)"), "")
        for partial, _name, entry in sorted(entries, key=lambda item: item[:2]):
            self.profile_box.addItem(entry.name + ("" if partial else tr("  ✓ reconnu")), entry.key)
        self.profile_box.setCurrentIndex(max(0, self.profile_box.findData(keep or "")))
        self.profile_box.blockSignals(False)
        ready = self.table is not None
        self.profile_save_button.setEnabled(ready)
        self.profile_save_as_button.setEnabled(ready)

    def profile_fits(self, path: Path) -> bool | None:
        """True : tout s'applique ; False : en partie ; None : fichier illisible."""
        try:
            saved = wizard.restore(config.load(path))
        except (ConfigError, OSError, ValueError) as error:
            log_failure("modèle proposé", error, "warning")
            return None
        available: dict = {None: set(self.raw_columns)}
        for table in saved.tables:
            layer = self.table_layer(table)
            available[table["id"]] = None if layer is None else set(field_names(layer))
        return not reuse.adapt(saved, available)[1]

    def current_state(self) -> str:
        if self.table is None:
            return ""
        try:
            return config.dumps(self.build())
        except (*FAILURES, ConfigError, ValueError) as error:
            log_failure("état du dashboard", error, "warning")
            return ""

    def choose_profile(self, index: int) -> None:
        entry = self.profile_actions.store(library_folder()).get(self.profile_box.itemData(index) or "")
        if entry is None or entry.presentation is None:
            return
        if self.current_state() != self.snapshot and QMessageBox.question(
                self, tr("Appliquer le profil"),
                tr("Appliquer « {0} » remplacera vos réglages en cours. Continuer ?").format(
                    entry.name)
        ) != QMessageBox.StandardButton.Yes:
            self.profile_box.setCurrentIndex(0)
            return
        self.apply_model(str(entry.presentation))
        self.status_label.setText(self.model_report.text())
        self.snapshot = self.current_state()

    def save_profile(self) -> None:
        """Met à jour le profil choisi ; s'il n'y en a pas qu'on puisse modifier, en crée un."""
        store = self.profile_actions.store(library_folder())
        entry = store.get(self.profile_box.currentData() or "")
        if entry is None or not entry.key.startswith("profil:"):
            self.save_profile_as()
            return
        self.save_profile_as(entry.name, replace_it=True)

    def save_profile_as(self, name: str | None = None, replace_it: bool = False) -> None:
        if self.table is None:
            return
        store = self.profile_actions.store(library_folder())
        base = store.get(self.profile_box.currentData() or "")
        if name is None:
            name, ok = QInputDialog.getText(self, tr("Enregistrer le profil"), tr("Nom du profil :"),
                                            text=self.title_edit.text())
            if not ok or not name.strip():
                return
            if name.strip().casefold() in store.names():
                question = tr("« {0} » existe déjà. Le remplacer ?").format(name.strip())
                answer = QMessageBox.question(self, tr("Profil existant"), question)
                if answer != QMessageBox.StandardButton.Yes:
                    return
                replace_it = True
        parts = ("reading", "curation", "labels")
        files = {} if base is None else {p: getattr(base, p) for p in parts if getattr(base, p) is not None}
        try:
            dashboard = self.build()
            reuse.relative_images(dashboard.components, str(store.root / library.slug(name)),
                                  dashboard.metadata)
            entry = store.save(name, base.description if base else "", dashboard=dashboard, files=files,
                               replace=replace_it)
        except (*FAILURES, ConfigError, StoreError, library.LibraryError, OSError) as error:
            self.status_label.setText(tr("Profil non enregistré : {0}").format(error))
            return
        self.snapshot = self.saved_state = self.current_state()
        if entry.reading is not None:
            self.profile_actions.register()
        self.fill_profiles(entry.key)
        self.status_label.setText(tr("Profil « {0} » enregistré.").format(entry.name))

    def prepare_statistics(self, layers: list, folder: str) -> None:
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            done = self.profile_actions.normalise_into(Path(folder), layers, self.project)
        except OSError as error:
            self.statistics.message.setText(tr("Préparation impossible : {0}").format(error))
            return
        self.fill_layers()
        self.statistics.message.setText("<br>".join(done.lines))

    def propose_statistics(self, layers: list, folder: str, entry=None) -> None:
        self.statistics.message.setText(tr("Proposition en cours…"))
        QApplication.processEvents()
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            done = self.profile_actions.propose_into(Path(folder), layers, entry)
        except (OSError, ValueError) as error:
            self.statistics.message.setText(tr("Proposition impossible : {0}").format(error))
            return
        self.then_show = LAYOUT
        self.open_workspace(done.manifest)

    def open_example(self, kind: str) -> None:
        """Charge un jeu fictif livré avec l'extension et ouvre un dashboard prêt à modifier."""
        base = self.profile_actions.user_dir() / "exemples"
        base.mkdir(parents=True, exist_ok=True)
        self.home.message.setText(tr("Préparation de l'exemple…"))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents()
        try:
            folder = Path(tempfile.mkdtemp(prefix=f"{kind}-", dir=base))
            if kind == "simple":
                self.open_simple_example(folder)
            else:
                self.open_statistical_example(folder)
            self.home.message.setText("")
        except (OSError, ValueError) as error:
            self.home.message.setText(tr("Exemple impossible à ouvrir : {0}").format(error))
        finally:
            QApplication.restoreOverrideCursor()

    def open_simple_example(self, folder: Path) -> None:
        source = folder / SIMPLE_EXAMPLE.name
        shutil.copy2(SIMPLE_EXAMPLE, source)
        layer = QgsVectorLayer(f"{source}|layername=communes_exemple", tr("Communes (exemple fictif)"), "ogr")
        if not layer.isValid():
            raise ValueError(tr("couche d'exemple illisible"))
        self.project.addMapLayer(layer)
        self.fill_layers()
        self.layer_combo.setCurrentIndex(self.layer_combo.findData(layer.id()))
        self.forget_dashboard()
        self.pending_example = True
        self.screens.setCurrentIndex(EDITOR)
        self.read_data()

    def forget_dashboard(self) -> None:
        """L'exemple est un dashboard neuf : rien ne reste de celui qui était à l'écran."""
        self.layer = None                          # la lecture repart des choix par défaut
        self.pending_saved = None
        self.cards, self.charts, self.decor = None, [], []
        self.filter_list.clear()
        for edit in (self.about_edit, self.about_facts_edit, self.about_title_edit, self.notes_edit,
                     *self.page_title_edits.values()):
            edit.clear()
        self.layout_box.setCurrentIndex(0)
        self.set_header({})

    def show_example(self) -> None:
        """Après la lecture des communes fictives : variable choisie et confirmée, dashboard affiché."""
        self.go(2)
        self.title_edit.setText(tr("Communes fictives : emploi et population"))
        self.variable_box.setCurrentIndex(max(0, self.variable_box.findData("TAUX_CHOMAGE")))
        if "TAUX_CHOMAGE" in self.confirm_boxes:
            self.confirm_boxes["TAUX_CHOMAGE"].setChecked(True)
        self.go(LAYOUT)
        self.status_label.setText(tr("Exemple fictif prêt : essayez, rien de réel n'est en jeu."))

    def open_statistical_example(self, folder: Path) -> None:
        export_example_set(folder)
        layers = []
        data = folder / "donnees_exemple.gpkg"
        for name in QgsProviderRegistry.instance().providerMetadata("ogr").querySublayers(str(data)):
            layer = QgsVectorLayer(f"{data}|layername={name.name()}", name.name(), "ogr")
            if layer.isValid():
                self.project.addMapLayer(layer)
                layers.append(layer)
        profiles = self.profile_actions.profiles()
        pairs = [(layer, rule) for layer in layers if (rule := pick_profile(layer, profiles)) is not None]
        if not pairs:
            raise ValueError(tr("aucune couche d'exemple reconnue"))
        done = self.profile_actions.propose_into(folder, pairs)
        self.then_show = LAYOUT
        self.open_workspace(done.manifest)

    def export_again(self) -> None:
        """Réexport en un clic : reprendre, puis écrire à la place de l'export précédent."""
        folder = project_store.export_folder(self.project)
        if not folder or not is_previous_export(Path(folder)):
            return
        self.pending_export = folder
        self.resume()

    def run_pending_export(self) -> None:
        if self.pending_export is None:
            return
        if any(e["table"] is None for e in self.extra):       # tables complémentaires encore en lecture
            QTimer.singleShot(100, self.run_pending_export)
            return
        folder, self.pending_export = self.pending_export, None
        self.go(EXPORT)
        self.folder_edit.setText(folder)
        self.replace_box.setChecked(True)
        self.export()

    # ---- navigation
    def go(self, index: int) -> None:
        self.screens.setCurrentIndex(EDITOR)
        index = max(0, min(index, self.pages.count() - 1))
        if index == 3:
            self.fill_cards(max(0, self.card_list.currentRow()))
        if index == CHARTS:
            self.fill_charts(max(0, self.chart_list.currentRow()))
        if index == EXPORT:
            self.show_plan()
        self.show_panel(index)
        canvas = index in CANVAS_SECTIONS
        if index == LAYOUT or (canvas and self.current_state() != self.rendered):
            self.refresh_layout()
        if canvas:
            self.element_tab = None
            self.tab_row.setVisible(False)
            self.select_for_panel(index)
            self.sync_structure()
            QTimer.singleShot(0, self.layout_canvas.fit)     # une fois la place connue

    def show_panel(self, index: int) -> None:
        """Change le panneau de droite sans reconstruire l'aperçu."""
        self.pages.setCurrentIndex(index)
        canvas = index in CANVAS_SECTIONS
        self.canvas_box.setVisible(canvas)
        self.structure.setVisible(canvas)
        self.field_list.setVisible(canvas)
        self.fit_sidebar(canvas)
        self.panel_title.setText(PANEL_TITLES[index])
        self.panel_box.setMaximumWidth(PANEL_WIDTH if canvas else 16777215)
        self.panel_box.setMinimumWidth(360 if canvas else 0)
        for button in (self.back_button, self.next_button):
            button.setVisible(index < 2)
        self.help_panel.show_section(LAYOUT if index >= ELEMENT_PANEL else index)
        self.back_button.setEnabled(index > 0)
        self.update_buttons()

    def show_help(self, visible: bool) -> None:
        """Ouvre ou ferme le volet d'aide à droite ; le choix est gardé d'une session à l'autre."""
        self.help_panel.setVisible(visible)
        self.help_button.setText(toggle_text(visible))
        self.help_handle.setText(handle_text(visible))
        if visible:
            index = self.pages.currentIndex()
            self.help_panel.show_section(LAYOUT if index >= ELEMENT_PANEL else index)
        QgsSettings().setValue("geodashboard/help_open", visible)

    # ---- écran de travail
    @staticmethod
    def _zone(title: str, content: QWidget) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("workZone")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        head = QLabel(title)
        head.setObjectName("zoneTitle")
        head.setWordWrap(True)
        layout.addWidget(head)
        layout.addWidget(content, 1)
        return frame, head

    def page_shown(self) -> None:
        if not self.refreshing:
            self.sync_structure()

    def refresh_if_changed(self) -> None:
        if (self.table is not None and not gone(self.layer) and self.screens.currentIndex() == EDITOR
                and self.pages.currentIndex() in CANVAS_SECTIONS and self.current_state() != self.rendered):
            self.refresh_layout()

    def sidebar_row(self, row: int) -> None:
        if row < 0:
            return
        page = SIDEBAR_PAGES[row]
        in_editor = page == LAYOUT and self.pages.currentIndex() in CANVAS_SECTIONS
        if page != self.pages.currentIndex() and not in_editor:
            self.go(page)

    def update_buttons(self) -> None:
        index = self.pages.currentIndex()
        ready = {0: self.table is not None, 1: self.table is not None, 2: self.map_problem() == "",
                 3: self.map_problem() == "", CHARTS: self.map_problem() == "",
                 LAYOUT: self.map_problem() == "", EXPORT: False, ELEMENT_PANEL: False}[index]
        self.next_button.setEnabled(ready)
        self.preview_button.setEnabled(self.export_task is None and self.table is not None
                                       and self.map_problem() == "")
        self.update_sidebar()

    def section_summaries(self) -> list[str]:
        if self.table is None:
            return [tr("aucune donnée lue"), "", "", ""]
        total = len(self.table.columns)
        fields = tr("{0} champ(s) confirmé(s) sur {1}").format(len(self.confirmed), total)
        if self.cleaning is not None and not self.cleaning.is_empty:
            fields += tr(", nettoyage actif")
        problem = self.map_problem()
        composed = tr("{0} chiffre(s), {1} graphique(s)").format(
                       len(self.current_cards()),
                       len(self.charts))
        if self.cards_problem() or self.charts_problem():
            composed += tr(" · à corriger")
        if self.layout_frames:
            composed += tr(" · disposition personnalisée")
        exported = tr("exporté") if self.exported is not None else tr("prêt à exporter")
        return [tr("{0} · {1} entité(s)").format(self.layer.name(), self.layer.featureCount()), fields,
                composed,
                exported if not problem else tr("à corriger avant l'export")]

    def update_sidebar(self) -> None:
        """Résumé de chaque étape ; une étape dont les prérequis manquent est grisée, avec la raison."""
        ready = self.table is not None
        if hasattr(self, "live"):
            self.live.start()
        if hasattr(self, "structure"):
            self.structure.setEnabled(ready)
        problem = self.map_problem() if ready else tr("Lisez d'abord les données.")
        later = ready and problem in ("", self.cards_problem(), self.charts_problem())
        enabled = (True, ready, later, ready and problem == "")
        summaries = self.section_summaries()
        for row, name in enumerate(SECTIONS):
            item = self.sidebar.item(row)
            detail = f"\n     {summaries[row]}" if summaries[row] else ""
            item.setText(f"{row + 1}. {name}{detail}")
            flags = item.flags()
            flag = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            item.setFlags(flags | flag if enabled[row] else flags & ~flag)
            item.setToolTip("" if enabled[row] else problem)
        index = self.pages.currentIndex()
        self.sidebar.blockSignals(True)
        self.sidebar.setCurrentRow(2 if index in CANVAS_SECTIONS else
                                   SIDEBAR_PAGES.index(index) if index in SIDEBAR_PAGES else 0)
        self.sidebar.blockSignals(False)
        self.fit_sidebar(index in CANVAS_SECTIONS)

    def fit_sidebar(self, compact: bool) -> None:
        """À côté de la structure, la liste des étapes prend juste sa hauteur."""
        if not compact or not hasattr(self, "sidebar"):
            self.sidebar.setMaximumHeight(16777215)
            self.sidebar.setMinimumHeight(0)
            return
        self.sidebar.doItemsLayout()
        last = self.sidebar.visualItemRect(self.sidebar.item(self.sidebar.count() - 1))
        height = last.bottom() + self.sidebar.verticalScrollBar().value() + self.sidebar.spacing() \
            + 2 * self.sidebar.frameWidth() + 2
        self.sidebar.setMinimumHeight(height)
        self.sidebar.setMaximumHeight(height)

    # ---- page 1 : données
    def _page_data(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(tr("Choisissez la couche à présenter (polygones ou points).")))
        self.layer_combo = _combo()
        layout.addWidget(self.layer_combo)
        self.layer_info = QLabel()
        self.layer_info.setWordWrap(True)
        layout.addWidget(self.layer_info)
        layout.addWidget(self._description_box())
        self.read_button = QPushButton(tr("Lire les données"))
        layout.addWidget(self.read_button)
        self.read_status = QLabel()
        self.read_status.setWordWrap(True)
        layout.addWidget(self.read_status)
        self.saved_label = QLabel()
        self.saved_label.setWordWrap(True)
        layout.addWidget(self.saved_label)
        self.resume_button = QPushButton(tr("Reprendre le dashboard enregistré"))
        self.resume_button.setVisible(False)
        layout.addWidget(self.resume_button)
        self.resume_button.clicked.connect(self.resume)
        self.workspace_open_button = QPushButton(tr("Ouvrir un dashboard…"))
        self.workspace_open_button.setToolTip(tr("Recharge les données et la configuration d'un dossier "
                                                 "de travail, pour revoir ou modifier un dashboard déjà "
                                                 "fait."))
        layout.addWidget(self.workspace_open_button)
        self.workspace_open_button.clicked.connect(lambda: self.open_workspace())
        self.model_report = QLabel()
        self.model_report.setWordWrap(True)
        layout.addWidget(self.model_report)
        extra_title = QLabel(tr("<b>Tables complémentaires</b> (facultatif) : une table sans carte, par "
                                "exemple une pyramide des âges par région, lue à côté de la couche "
                                "principale. Avec une jointure, ses graphiques suivent le filtre et la "
                                "sélection de la carte."))
        extra_title.setWordWrap(True)
        layout.addWidget(extra_title)
        self.extra_list = QListWidget()
        self.extra_list.setMaximumHeight(80)
        layout.addWidget(self.extra_list)
        self.extra_layer, self.extra_join, self.extra_join_to = _combo(), _combo(), _combo()
        for label, widget in ((tr("Table"), self.extra_layer), (tr("Champ de jointure de la table"),
                                        self.extra_join),
                              (tr("…correspond au champ de la couche"), self.extra_join_to)):
            row = QHBoxLayout()
            row.addWidget(QLabel(label), 1)
            row.addWidget(widget, 2)
            layout.addLayout(row)
        buttons = QHBoxLayout()
        self.extra_add, self.extra_remove = QPushButton(tr("Ajouter la table")), QPushButton(tr(
                                        "Retirer la table"))
        buttons.addWidget(self.extra_add)
        buttons.addWidget(self.extra_remove)
        layout.addLayout(buttons)
        self.extra_note = QLabel()
        self.extra_note.setWordWrap(True)
        layout.addWidget(self.extra_note)
        layout.addWidget(QLabel(tr("Sources de la table choisie (page « Sources », une mention par "
                                   "ligne) :")))
        self.extra_notes_edit = QPlainTextEdit()
        self.extra_notes_edit.setMaximumHeight(70)
        self.extra_notes_edit.setEnabled(False)
        layout.addWidget(self.extra_notes_edit)
        self.extra_list.currentRowChanged.connect(self.show_extra_notes)
        self.extra_notes_edit.textChanged.connect(self.store_extra_notes)
        self.extra_layer.currentIndexChanged.connect(self.fill_extra_join)
        self.extra_add.clicked.connect(self.add_extra)
        self.extra_remove.clicked.connect(self.remove_extra)
        layout.addWidget(self._levels_box())
        layout.addStretch(1)
        self.layer_combo.currentIndexChanged.connect(self.on_layer_changed)
        self.read_button.clicked.connect(self.read_data)
        return page

    def fill_layers(self) -> None:
        self.layer_combo.clear()
        for layer in self.project.mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.isValid():
                self.layer_combo.addItem(layer.name(), layer.id())
        self.on_layer_changed()

    # ---- tables complémentaires
    def fill_extra_choices(self) -> None:
        main = self.current_layer()
        self.extra_layer.blockSignals(True)
        self.extra_layer.clear()
        used = {e["layer"].id() for e in self.extra}
        for layer in self.project.mapLayers().values():
            if (isinstance(layer, QgsVectorLayer) and layer.isValid() and layer is not main
                    and layer.id() not in used):
                self.extra_layer.addItem(layer.name(), layer.id())
        self.extra_layer.blockSignals(False)
        self.extra_join_to.clear()
        self.extra_join_to.addItem(tr("(sans jointure)"), "")
        if main is not None:
            for name in field_names(main):
                self.extra_join_to.addItem(name, name)
        self.fill_extra_join()
        self.extra_add.setEnabled(self.layer is not None and self.extra_layer.count() > 0)
        self.extra_remove.setEnabled(bool(self.extra))

    def fill_extra_join(self) -> None:
        self.extra_join.clear()
        self.extra_join.addItem(tr("(sans jointure)"), "")
        layer_id = self.extra_layer.currentData()
        layer = self.project.mapLayer(layer_id) if layer_id else None
        if layer is not None:
            for name in field_names(layer):
                self.extra_join.addItem(name, name)

    def add_extra(self, *_args, layer: QgsVectorLayer | None = None, join_field: str | None = None,
                  join_to: str | None = None, source_id: str | None = None,
                  notes: list[str] | None = None) -> None:
        if layer is None:
            layer_id = self.extra_layer.currentData()
            layer = self.project.mapLayer(layer_id) if layer_id else None
            join_field = self.extra_join.currentData() or None
            join_to = self.extra_join_to.currentData() or None
        if layer is None:
            return
        if bool(join_field) != bool(join_to):
            self.extra_note.setText(tr("Jointure incomplète : choisissez les deux champs, ou aucun."))
            return
        used = {e["id"] for e in self.extra}
        sid = source_id or next(f"s{n}" for n in range(2, 100) if f"s{n}" not in used)
        entry = {"id": sid, "layer": layer, "name": layer.name(), "columns": None, "table": None,
                 "raw": None, "roles": {}, "join_field": join_field, "join_to": join_to,
                 "notes": list(notes or [])}
        self.extra.append(entry)
        self.read_extra(entry)
        self.extra_note.setText(tr("Lecture de « {0} »…").format(layer.name()))
        self.fill_extra_list()
        self.fill_extra_choices()
        self.show_reading()

    def extra_read(self, entry: dict, columns: dict) -> None:
        if entry not in self.extra:
            return
        entry["raw"] = columns
        self.refresh_description_values()
        self.profile_extra(entry)
        cleaned = entry["columns"]
        rows = len(next(iter(cleaned.values()))) if cleaned else 0
        self.extra_note.setText(tr("« {0} » lue : {1} ligne(s), {2} champ(s). Choisissez-la comme « "
                                   "Données » d'une carte de chiffres ou d'un graphique.").format(
                                    entry['name'],
                                    rows,
                                    len(cleaned)))
        self.refresh_description()
        self.fill_extra_list()
        self.refresh_extra_users()
        self.redraw_when_tables_read()

    def extra_failed(self, entry: dict, message: str) -> None:
        if entry in self.extra:
            self.extra.remove(entry)
        self.extra_note.setText(tr("Échec de la lecture de « {0} » : {1}").format(
                                    entry['name'],
                                    message))
        self.fill_extra_list()
        self.fill_extra_choices()
        self.redraw_when_tables_read()

    def redraw_when_tables_read(self) -> None:
        """Un dashboard repris est dessiné avant la lecture de ses tables : on le redessine ensuite.

        Le contenu du dashboard ne change pas à la lecture : ``refresh_if_changed`` ne suffit pas.
        """
        self.show_reading()
        if any(e["table"] is None for e in self.extra):
            return
        self.rendered = None
        self.refresh_if_changed()

    def remove_extra(self) -> None:
        row = self.extra_list.currentRow()
        if row < 0:
            row = len(self.extra) - 1
        if 0 <= row < len(self.extra):
            entry = self.extra.pop(row)
            self.extra_note.setText(tr("« {0} » retirée. Les graphiques et cartes qui l'utilisaient "
                                       "sont à corriger.").format(entry['name']))
        self.fill_extra_list()
        self.fill_extra_choices()
        self.refresh_description()
        self.refresh_extra_users()

    def show_extra_notes(self, row: int) -> None:
        self.extra_notes_edit.blockSignals(True)
        entry = self.extra[row] if 0 <= row < len(self.extra) else None
        self.extra_notes_edit.setEnabled(entry is not None)
        self.extra_notes_edit.setPlainText("\n".join(entry["notes"]) if entry else "")
        self.extra_notes_edit.blockSignals(False)

    def store_extra_notes(self) -> None:
        row = self.extra_list.currentRow()
        if 0 <= row < len(self.extra):
            lines = [line.strip() for line in self.extra_notes_edit.toPlainText().splitlines()]
            self.extra[row]["notes"] = [line for line in lines if line][:MAX_NOTES]

    def fill_extra_list(self) -> None:
        keep = self.extra_list.currentRow()
        self.extra_list.blockSignals(True)
        self.extra_list.clear()
        for e in self.extra:
            join = (tr(" · jointure {0} = {1}").format(e['join_field'], e['join_to']) if e["join_field"]
                    else tr(" · sans jointure"))
            state = "" if e["table"] is not None else tr(" (lecture…)")
            self.extra_list.addItem(f"{e['name']}{join}{state}")
        if 0 <= keep < self.extra_list.count():
            self.extra_list.setCurrentRow(keep)
        self.extra_list.blockSignals(False)
        self.show_extra_notes(self.extra_list.currentRow())

    def refresh_extra_users(self) -> None:
        self.fill_cards(max(0, self.card_list.currentRow()))
        self.fill_charts(max(0, self.chart_list.currentRow()))
        self.fill_map_page()
        self.update_buttons()

    def datasets(self) -> list[tuple[str | None, str]]:
        names = [(None, self.layer.name() if self.layer else tr("Couche principale"))]
        return names + [(e["id"], e["name"]) for e in self.extra if e["table"] is not None]

    def data_of(self, dataset: str | None):
        """(profil, rôles, colonnes) de la couche principale ou d'une table complémentaire lue."""
        if not dataset:
            return self.table, self.roles, self.columns
        entry = next((e for e in self.extra if e["id"] == dataset and e["table"] is not None), None)
        if entry is None:
            return None, {}, {}
        return entry["table"], entry["roles"], entry["columns"]

    def check_saved(self) -> None:
        """Un dashboard enregistré dans le projet peut être repris pour être modifié."""
        self.saved_dashboard, self.saved_layer = None, None
        self.resume_button.setVisible(False)
        self.saved_label.setText("")
        try:
            dashboard = project_store.load_from_project(self.project)
        except ConfigError as error:
            self.saved_label.setText(tr("Le dashboard enregistré dans le projet est illisible : {0}").format(
                                         in_words(error)))
            self.home.set_saved(self.saved_label.text(), False, "")
            return
        if dashboard is None or not dashboard.sources:
            self.home.set_saved("", False, "")
            return
        match = project_store.find_layer(dashboard.sources[0], self.project)
        name = dashboard.sources[0].layer_name
        self.saved_dashboard = dashboard
        if match.status == project_store.MISSING:
            self.saved_label.setText(tr("Dashboard enregistré « {0} » : sa couche « {1} » est "
                                        "introuvable dans ce projet.").format(dashboard.title, name))
            self.home.set_saved(self.saved_label.text(), False, "")
            return
        if match.layer is not None and not match.layer.isValid():
            self.saved_label.setText(tr("Dashboard enregistré « {0} » : sa couche « {1} » est illisible "
                                        "(fichier déplacé, renommé ou supprimé ?). Rétablissez sa source "
                                        "dans QGIS, puis rouvrez l'éditeur.").format(dashboard.title, name))
            self.home.set_saved(self.saved_label.text(), False, "")
            return
        self.saved_layer = match.layer
        suffix = "" if match.layer is not None else tr(" Plusieurs couches portent ce nom : choisissez "
                                                       "la bonne.")
        self.saved_label.setText(tr(
            "Dashboard enregistré dans le projet : « {0} » (couche « {1} »).{2}").format(
            dashboard.title,
                                     name,
                                     suffix))
        unknown = project_store.ignored_keys(self.project)
        if unknown:
            self.saved_label.setText(self.saved_label.text() + " " + self.ignored_text(unknown))
        self.resume_button.setVisible(True)
        folder = project_store.export_folder(self.project)
        folder = folder if folder and is_previous_export(Path(folder)) else ""
        if folder and not self.folder_edit.text():
            self.folder_edit.setText(folder)
        self.home.set_saved(self.saved_label.text(), True, folder)

    def read_extra(self, entry: dict) -> None:
        """Lit (ou relit) une table complémentaire en tâche de fond."""
        layer = entry["layer"]
        entry["table"] = entry["raw"] = None

        def done(columns, e=entry):
            if any(x is e for x in self.extra):          # retirée entre-temps : rien à faire
                self.extra_read(e, columns)

        def failed(message, e=entry):
            if any(x is e for x in self.extra):
                self.extra_failed(e, message)

        task = ReadColumnsTask(layer, field_names(layer)[:MAX_FIELDS], on_done=done, on_error=failed,
                               description=tr("Lecture d'une table complémentaire"))
        self.extra_tasks.append(task)
        QgsApplication.taskManager().addTask(task)

    def resume(self) -> None:
        self.opened_layers, self.related_opened = {}, {}
        if self.saved_dashboard is None:
            return
        layer = self.saved_layer or self.namesake(self.saved_dashboard.sources[0].layer_name)
        index = -1 if layer is None else self.layer_combo.findData(layer.id())
        if index < 0:                    # jamais sur une autre couche que celle du dashboard
            return
        self.layer_combo.setCurrentIndex(index)
        self.pending_saved = wizard.restore(self.saved_dashboard)
        self.screens.setCurrentIndex(EDITOR)
        self.read_data()

    def namesake(self, name: str) -> QgsVectorLayer | None:
        """Plusieurs couches de ce nom : celle choisie dans la liste si c'en est une, sinon la première."""
        current = self.current_layer()
        if current is not None and current.name() == name:
            return current
        return next((x for x in self.project.mapLayersByName(name)
                     if isinstance(x, QgsVectorLayer) and x.isValid()), None)

    def current_layer(self) -> QgsVectorLayer | None:
        layer_id = self.layer_combo.currentData()
        return self.project.mapLayer(layer_id) if layer_id else None

    def on_layer_changed(self) -> None:
        self.table, self.layer = None, None
        layer = self.current_layer()
        self.read_button.setEnabled(False)
        self.read_status.setText("")
        if layer is None:
            self.layer_info.setText(tr("Aucune couche vectorielle dans le projet."))
            self.update_buttons()
            return
        info = describe_layer(layer)
        problems = check_layer(info)
        crs = info.crs_authid or tr("SCR inconnu")
        text = tr("{0} entité(s), {1} champ(s), {2}.").format(
                   info.feature_count,
                   len(info.fields),
                   crs)
        if len(info.fields) > MAX_FIELDS:
            text += tr(" Seuls les {0} premiers champs seront lus.").format(MAX_FIELDS)
        self.layer_info.setText(text + "".join(f"\n{p.severity}{colon()}{p.message}" for p in problems))
        self.read_button.setEnabled(not any(p.severity == "error" for p in problems))
        self.update_buttons()

    def read_data(self) -> None:
        layer = self.current_layer()
        if layer is None:
            return
        names = field_names(layer)[:MAX_FIELDS]
        self.read_button.setEnabled(False)
        self.read_status.setText(tr("Lecture en cours…"))
        self.reading = True
        self.show_reading()
        log_note(f"Lecture d'une couche ({layer.providerType()}) : {layer.featureCount()} entité(s), "
                 f"{len(names)} champ(s)")
        self.task = ReadColumnsTask(
            layer,
            names,
            on_done=lambda c: self._if_layer_alive(layer, self.data_read, c),
            on_error=self.read_failed,
        )
        QgsApplication.taskManager().addTask(self.task)

    @staticmethod
    def _scrolling(page: QWidget) -> QScrollArea:
        """Une page plus haute que l'écran défile au lieu d'agrandir la fenêtre."""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidget(page)
        return area

    def _if_layer_alive(self, layer: QgsVectorLayer, callback, payload, failed=None) -> None:
        """Une lecture en tâche peut finir après que la couche a quitté le projet : on n'y touche plus."""
        try:
            layer.id()
        except RuntimeError:
            (failed or self.read_failed)(tr("la couche a été retirée du projet pendant la lecture."))
            return
        callback(layer, payload)

    def read_failed(self, message: str) -> None:
        self.reading = False
        self.show_reading()
        log_note(f"Lecture impossible : {message}", "error")
        self.read_status.setText(tr("Échec de la lecture : {0}").format(message))
        self.read_button.setEnabled(True)

    def show_reading(self) -> None:
        """Une lecture en cours se voit : barre d'attente sous l'éditeur."""
        if self.export_task is not None:
            return
        busy = self.reading or any(e["table"] is None for e in self.extra)
        self.progress.setRange(0, 0 if busy else 100)
        self.progress.setVisible(busy)

    def data_read(self, layer: QgsVectorLayer, columns: dict) -> None:
        same = (self.layer is not None and self.layer.id() == layer.id() and self.proposal is not None
                and self.cleaning is not None)
        before = (self.proposal, self.cleaning, set(self.confirmed), dict(self.roles)) if same else None
        self.layer = layer
        # relire la même couche : un rôle en place le reste, même si les valeurs lues en suggèrent un autre
        self.held_roles = {c.name: (self.table.roles[c.name], c.kind) for c in self.table.columns
                           if c.name in self.table.roles} if same else {}
        fresh = self.task is not None and self.task.columns is columns     # lues à l'instant
        if fresh:
            self.read_fids = self.task.fids
        kept_state = (self.saved_state, self.snapshot) if same and self.pending_saved is None else None
        if self.pending_saved is not None:
            self.computed = list(self.pending_saved.computed)
        elif not same:
            self.computed, self.related_opened = [], {}
        columns, computed_fields = self.with_computed(layer, columns)
        self.raw_columns = columns
        self.reading = False
        info = describe_layer(layer)
        described = [*info.fields, *computed_fields]
        self.schema = LayerSchema(info.name, info.geometry,
                                  tuple(FieldSchema(f.name, f.kind) for f in described))
        spec = default_registry.cleaning_spec(self.schema)
        found = self.read_descriptions(layer, columns)
        codes, texts = self.split_missing(found.missing)
        maybe_codes, maybe_texts = self.split_missing(found.suggested)
        self.proposal = analyze(
            columns, (*(spec.official if spec else ()), *codes),
            (*(spec.suggested if spec else ()), *maybe_codes),
            (*(spec.official_texts if spec else ()), *texts),
            (*(spec.suggested_texts if spec else ()), *maybe_texts))
        if before is not None:       # relecture de la même couche : on garde les choix déjà faits
            old_proposal, old_cleaning, confirmed, roles = before
            cleaning = carry_over(old_proposal, old_cleaning, self.proposal)
            self.cleaning = Cleaning(
                tuple(dict.fromkeys([*cleaning.missing_values, *self.manual_codes])), cleaning.numeric_text,
                tuple(dict.fromkeys([*cleaning.missing_texts, *self.manual_texts])), cleaning.humanize)
            self.confirmed = {n for n in confirmed if n in columns}
            self.roles = {n: r for n, r in roles.items() if n in columns}
        else:
            self.extra = []
            self.table_columns = None
            self.layout_frames = {}
            self.tabs, self.unplaced = None, set()
            self.fill_extra_list()
            self.manual_codes = ()
            self.manual_texts = ()
            self.manual_edit.setText("")
            self.manual_texts_edit.setText("")
            self.manual_note.setText("")
            self.cleaning = self.proposal.default()
            self.confirmed = set()
            self.roles = {}
            self.user_labels = {}
            self.user_units, self.user_years = {}, {}
            self.overlays = []
            self.saved_value_labels = {}
            self.clear_levels()
        self.recompute()
        self.fill_overlays()
        self.fill_level_fields()
        self.read_status.setText(
            tr("{0} champ(s) analysé(s).{1} Les sections se consultent dans l'ordre que vous voulez ; "
               "vos choix sont conservés.").format(len(columns), self.adapter_note))
        self.read_button.setEnabled(True)
        self.fill_cleaning()
        self.fill_fields_page()
        self.fill_computed_row()
        self.fill_citation_choices()
        self.fill_map_page()
        pending, self.pending_saved = self.pending_saved, None
        self.fill_extra_choices()
        if pending is not None:
            self.apply_saved(pending)
            self.restore_tables(pending.tables)
            section, self.then_show = self.then_show, None
            self.go(2 if section is None else section)
            self.status_label.setText(tr("Dashboard « {0} » repris : modifiez ce que vous voulez.").format(
                                          pending.title))
            self.run_pending_export()
        elif self.propose_after_read:
            self.propose_after_read = False
            self.go(2)
        if self.pending_example:
            self.pending_example = False
            self.show_example()
        self.fill_profiles()
        if kept_state is None:
            self.snapshot = self.saved_state = self.current_state()
        else:                               # une relecture n'enregistre rien
            self.saved_state, self.snapshot = kept_state
        if fresh:
            self.watch_layers()
        self.update_buttons()
        self.show_reading()

    def restore_tables(self, tables: list[dict]) -> None:
        for table in tables:
            layer = self.table_layer(table)
            if layer is None:
                self.extra_note.setText(tr("Table « {0} » introuvable dans le projet.").format(
                                            table['name']))
                continue
            self.add_extra(layer=layer, join_field=table.get("join_field"),
                           join_to=table.get("join_to"), source_id=table["id"],
                           notes=table.get("notes"))

    def table_layer(self, table: dict) -> QgsVectorLayer | None:
        opened = self.opened_layers.get(table["id"])
        if opened is not None and opened.name() == table["name"]:
            return opened
        return project_store.find_layer(Source(table["id"], table["name"]), self.project).layer

    # ---- dossiers de travail : rouvrir un dashboard avec ses données
    def fill_about(self) -> None:
        """Pré-remplit le texte d'accueil d'après les métadonnées de la couche (sans rien écraser)."""
        if self.layer is None:
            self.status_label.setText(tr("Choisissez d'abord une couche."))
            return
        abstract, facts = layer_metadata.parts(self.layer)
        abstract = abstract or self.data_plan.description
        if not abstract and not facts:
            self.status_label.setText(tr("Cette couche n'a pas de métadonnées à reprendre."))
            return
        current = self.about_edit.toPlainText().strip()
        if abstract and abstract not in current:
            self.about_edit.setPlainText(f"{current}\n\n{abstract}" if current else abstract)
        known = self.about_facts_edit.toPlainText().strip()
        lines = [f"{label} : {value}" for label, value in facts if f"{label} :" not in known]
        if lines:
            self.about_facts_edit.setPlainText("\n".join(filter(None, [known, *lines])))

    def save_workspace(self, path: str | None = None, *, partial: bool = False) -> list[str] | None:
        """Écrit le dossier de travail. Rend les couches dont les données n'ont pas pu y être écrites
        (seulement avec `partial`), ou None si rien n'est enregistré."""
        if self.table is None:
            return None
        if path is None:
            path = QFileDialog.getExistingDirectory(self, tr("Dossier de travail (vide ou déjà ouvert)"))
            if not path:
                return None
        try:
            dashboard = self.build()
            layers = {dashboard.sources[0].id: self.layer, **self.extra_layers(), **self.overlay_map(),
                      **{f"level-{k}": v for k, v in self.level_layers().items()},
                      **self.computed_layers(dashboard)}
            folder = workspace.save(dashboard, layers, path, self.project, partial=partial)
        except (*FAILURES, ConfigError, workspace.WorkspaceError) as error:
            self.result_label.setText(tr("Dossier de travail non enregistré : {0}").format(error))
            return None
        self.saved_state = self.current_state()
        self.result_label.setText(
            tr("Dossier de travail enregistré : {0}. Rouvrez-le depuis l'accueil (« Ouvrir un dossier "
               "de travail… »). Il contient toutes les données des couches, champs non diffusés compris "
               ": ne le publiez pas.").format(folder))
        return workspace.absent(dashboard, layers)

    def open_workspace(self, path: str | None = None) -> None:
        """Charge les couches d'un dossier de travail dans le projet et reprend sa configuration."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("Ouvrir un dashboard"), "",
                                                  tr("Dossier de travail ({0})").format(
                                                      workspace.MANIFEST))
            if not path:
                return
        try:
            opened = workspace.load(path, self.project)
        except (workspace.WorkspaceError, ConfigError, OSError, ValueError) as error:
            self.model_report.setText(tr("Ouverture impossible : {0}").format(in_words(error)))
            return
        saved = wizard.restore(opened.dashboard)
        decor, gaps = reuse.locate_images(saved.decor, str(opened.folder), os.path.isfile)
        self.opened_layers = opened.layers
        self.related_opened = {name: opened.layers[f"computed-{k}"]
                               for k, name in enumerate(workspace.related_names(opened.dashboard))
                               if f"computed-{k}" in opened.layers}
        self.fill_layers()
        main = opened.layers[opened.dashboard.sources[0].id]
        self.layer_combo.setCurrentIndex(max(0, self.layer_combo.findData(main.id())))
        self.layer = None                       # repartir de la configuration ouverte, pas de l'écran
        header, missing = reuse.locate_logo(saved.header, str(opened.folder), os.path.isfile)
        gaps += missing
        self.pending_saved = replace(saved, decor=decor, header=header)
        lost = [tr("couche « {0} » illisible").format(name) for name in opened.missing] + [str(
                                        g) for g in gaps]
        lost += [note for note in [self.ignored_note(opened.folder / workspace.CONFIG)] if note]
        self.model_report.setText(tr("Dossier de travail ouvert : {0}").format(opened.folder)
                                  + "".join(f"<br>• {text}" for text in lost))
        self.screens.setCurrentIndex(EDITOR)       # la lecture et sa barre d'attente se voient
        self.read_data()

    # ---- modèles réutilisables
    def save_model(self, path: str | None = None) -> None:
        """Enregistre la configuration dans un fichier, pour l'appliquer à d'autres données."""
        if self.table is None:
            return
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer comme modèle"), "",
                                                  tr("Modèle GeoDashboard (*.geodashboard.json)"))
            if not path:
                return
            if not path.endswith(".json"):
                path += ".geodashboard.json"
        try:
            dashboard = self.build()
            reuse.relative_images(dashboard.components, os.path.dirname(os.path.abspath(path)),
                                  dashboard.metadata)
            config.save(dashboard, path)
        except (*FAILURES, ConfigError) as error:
            self.result_label.setText(tr("Enregistrement du modèle impossible : {0}").format(in_words(error)))
            return
        self.saved_state = self.current_state()
        self.result_label.setText(tr("Modèle enregistré : {0}. Appliquez-le à d'autres données de même "
                                     "structure depuis l'accueil.").format(path))

    def ignored_note(self, path: str | Path) -> str:
        """Phrase à afficher quand un fichier contient des réglages inconnus de cette version."""
        keys = config.ignored_keys(Path(path).read_text(encoding="utf-8"))
        return self.ignored_text(keys) if keys else ""

    @staticmethod
    def ignored_text(keys: list[str]) -> str:
        return tr("Réglages inconnus de cette version du plugin, ignorés : {0}. Ils viennent sans doute "
                  "d'une version plus récente : enregistrer les effacerait.").format(", ".join(keys[:8]))

    def apply_model(self, path: str | None = None) -> None:
        """Applique un modèle aux données lues : ce qui manque est retiré et listé."""
        if self.table is None:
            return
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("Appliquer un modèle"), "",
                                                  tr("Modèle GeoDashboard (*.json)"))
            if not path:
                return
        try:
            saved = wizard.restore(config.load(path))
        except (ConfigError, OSError, ValueError) as error:
            self.model_report.setText(tr("Modèle illisible : {0}").format(in_words(error)))
            return
        if saved.computed:                  # les champs calculés du modèle, en plus de ceux d'ici
            names = {c.name for c in saved.computed}
            self.set_computed([*(c for c in self.computed if c.name not in names), *saved.computed])
        saved = replace(saved, computed=list(self.computed))
        available: dict = {None: set(self.raw_columns)}
        for table in saved.tables:
            layer = self.table_layer(table)
            available[table["id"]] = None if layer is None else set(field_names(layer))
        adapted, gaps = reuse.adapt(saved, available)
        decor, missing = reuse.locate_images(adapted.decor, os.path.dirname(os.path.abspath(path)),
                                             os.path.isfile)
        gaps += missing
        header, missing = reuse.locate_logo(adapted.header, os.path.dirname(os.path.abspath(path)),
                                            os.path.isfile)
        adapted = replace(adapted, decor=decor, header=header)
        gaps += missing
        self.extra = []
        self.fill_extra_list()
        self.apply_saved(adapted)
        self.restore_tables(adapted.tables)
        self.fill_extra_choices()
        self.model_report.setText(tr("<b>Modèle « {0} » appliqué.</b> ").format(saved.title)
                                  + reuse.summary(gaps).replace("\n", "<br>")
                                  + "".join(f"<br>• {note}" for note in [self.ignored_note(path)] if note))
        self.update_buttons()

    def apply_saved(self, saved: wizard.Saved) -> None:
        """Remet dans l'éditeur le nettoyage, les rôles et les choix d'un dashboard enregistré."""
        known_codes = {f.code for f in self.proposal.sentinels}
        known_texts = {f.text for f in self.proposal.texts}
        self.manual_codes = tuple(c for c in saved.cleaning.missing_values if c not in known_codes)
        self.manual_texts = tuple(x for x in saved.cleaning.missing_texts if x not in known_texts)
        self.manual_edit.setText(", ".join(f"{c:g}" for c in self.manual_codes))
        self.manual_texts_edit.setText("; ".join(self.manual_texts))
        self.manual_note.setText("")
        self.saved_value_labels = dict(saved.cleaning.value_labels)
        self.cleaning = replace(saved.cleaning, value_labels={})
        self.roles = {n: r for n, r in saved.roles.items() if n in self.raw_columns}
        self.confirmed = {n for n in saved.confirmed if n in self.raw_columns}
        self.user_labels = {n: t for n, t in saved.labels.items() if n in self.raw_columns}
        self.user_units = {n: t for n, t in saved.units.items() if n in self.raw_columns}
        self.user_years = {n: t for n, t in saved.years.items() if n in self.raw_columns}
        self.hold_saved_roles(saved.roles)
        self.recompute()
        adopted = wizard.adopted_measures(saved.cards or [], self.table, self.confirmed)
        if adopted:
            self.roles.update(adopted)
            self.confirmed |= set(adopted)
            self.recompute()
        self.fill_cleaning()
        self.fill_fields_page()
        self.fill_citation_choices()
        self.fill_map_page()
        self.title_edit.setText(saved.title)
        choice = saved.choice
        if choice is not None and choice.template == wizard.NO_MAP:
            self._keep = {"template": wizard.NO_MAP}
            self.on_variable_changed()
        elif choice is not None:
            self.variable_box.blockSignals(True)
            self.variable_box.setCurrentIndex(max(0, self.variable_box.findData(choice.variable)))
            self.variable_box.blockSignals(False)
            template = wizard.QGIS_DIAGRAM if choice.from_layer else choice.template
            self._keep = {"denominator": choice.denominator, "template": template}
            self.on_variable_changed()
            self.method_box.setCurrentIndex(max(0, self.method_box.findData(choice.classification)))
            self.classes_spin.setValue(choice.classes)
            self.thresholds_edit.setText(wizard.format_thresholds(choice.thresholds))
            self.fill_thematic(choice.color, choice.color_denominator or "", choice.series or [])
            self.dot_spin.setValue(choice.dot_value or 0)
            self.fixed_check.setChecked(choice.fixed_size)
            self.flannery_check.setChecked(choice.flannery)
            self.show_advice()
        self.set_filter_choices(wizard.filter_candidates(self.table, self.roles, saved.filter_fields),
                                saved.filter_fields)
        self.charts = [dict(c) for c in saved.charts]
        self.fill_charts()
        self.layout_frames = {pid: dict(frames) for pid, frames in saved.frames.items()}
        self.decor = [dict(item) for item in saved.decor]
        self.about_edit.setPlainText(saved.description)
        self.about_facts_edit.setPlainText(saved.about_facts)
        self.about_title_edit.setText("" if saved.about_title == wizard.ABOUT_TITLE else saved.about_title)
        size = saved.print_format.get("size", "A4")
        self.print_size.setCurrentIndex(max(0, self.print_size.findData(size)))
        self.print_orientation.setCurrentIndex(
            max(0, self.print_orientation.findData(saved.print_format.get("orientation", "portrait"))))
        self.set_header(saved.header)
        lost = self.restore_overlays(saved.overlays)
        missing = self.restore_levels(saved.hierarchy)
        if missing:
            self.map_notes.append(tr("Niveau(x) géographique(s) introuvable(s) : ") + ", ".join(
                                        missing) + ".")
        if lost:
            self.map_notes.append(tr("Couche(s) superposée(s) introuvable(s) : ") + ", ".join(lost) + ".")
        self.layout_box.setCurrentIndex(max(0, self.layout_box.findData(saved.layout)))
        for key, edit in self.page_title_edits.items():
            edit.setText(saved.page_titles.get(key, ""))
        self.tabs = [dict(t) for t in saved.tabs] or None
        self.unplaced = set(saved.unplaced)
        self.cards = None
        defaults = self.current_cards()
        self.cards = None if saved.cards in (None, defaults) else list(saved.cards)
        self.fill_cards()
        self.notes_edit.setPlainText("\n".join(saved.notes))
        self.citation_box.setCurrentIndex(max(0, self.citation_box.findData(saved.citation_field or "")))
        self.keep_table_columns(saved.table_fields)

    def keep_table_columns(self, wanted: list[str]) -> None:
        """Garde les colonnes d'un tableau choisies autrement que par l'assistant."""
        self.table_columns = None
        wanted = [name for name in wanted if name in self.columns]
        if not wanted:
            return
        try:
            proposed = next((c.options["fields"] for c in self.build().components if c.id == "table"), [])
        except (*FAILURES, ValueError):
            proposed = []
        if wanted != proposed:
            self.table_columns = wanted

    def hold_saved_roles(self, roles: dict[str, Role]) -> None:
        """Les rôles d'un dashboard repris priment sur ce que suggèrent les données lues aujourd'hui."""
        self.held_roles = {}
        for column in self.table.columns:
            role = roles.get(column.name)
            if role is not None:
                fresh = self.table.roles[column.name]
                proposal = fresh if role is fresh.role else RoleProposal(
                    role, "medium", (tr("rôle enregistré avec le dashboard"),))
                self.held_roles[column.name] = (proposal, column.kind)

    def recompute(self) -> None:
        """Nettoie les colonnes selon les choix en cours, puis refait le profil et les rôles."""
        self.refresh_description_values()
        self.columns, self.cleaning_report = apply_cleaning(self.raw_columns, self.effective_cleaning())
        for entry in self.extra:
            if entry["raw"] is not None:
                self.profile_extra(entry)
        kept = {n: self.roles[n] for n in self.confirmed if n in self.roles}
        self.table = profile_table(self.columns, kept, field_aliases(self.layer))
        self.apply_description_roles(self.table, self.data_plan, kept)
        self.adapter_note = ""
        suggestion = default_registry.suggest(self.schema, columns=self.columns)
        self.labels = {}
        if suggestion is not None and suggestion.hints:
            self.labels = {h.name: h.label for h in suggestion.hints if h.label}
            free = tuple(h for h in suggestion.hints if h.name not in kept)
            apply_hints(self.table, replace(suggestion, hints=free))
            self.adapter_note = tr(" Rôles suggérés par l'adaptateur « {0} », à confirmer.").format(
                                    suggestion.adapter_id)
        for column in self.table.columns:       # un nombre devenu texte (ou l'inverse) se propose à neuf
            held, kind = self.held_roles.get(column.name, (None, None))
            if held is not None and column.name not in kept and column.kind is kind \
                    and (held.role not in wizard.NUMERIC_ROLES or kind is Kind.NUMERIC):
                self.table.roles[column.name] = held
        self.roles = {name: proposal.role for name, proposal in self.table.roles.items()}
        self.totals_cache: dict = {}
        self.refresh_description()

    def display(self, name: str) -> str:
        """Nom du champ, précédé de son libellé quand un adaptateur en fournit un."""
        label = self.effective_labels().get(name, "")
        return f"{label} [{name}]" if label and label != name else name

    def layer_alias(self, name: str) -> str:
        """Alias que la couche QGIS donne au champ (vide s'il n'en a pas)."""
        if self.layer is None:
            return ""
        index = self.layer.fields().indexOf(name)
        return self.layer.fields()[index].alias() if index >= 0 else ""

    def effective_labels(self) -> dict[str, str]:
        """Libellé d'un champ : celui saisi ici, sinon celui de l'adaptateur, sinon l'alias de la couche."""
        labels = {n: self.layer_alias(n) for n in getattr(self, "raw_columns", {}) if self.layer_alias(n)}
        labels.update(getattr(self, "cached_labels", {}))
        labels.update(getattr(self, "labels", {}))
        labels.update({n: v for n, v in self.user_labels.items() if v})
        if ENTITY_FIELD in getattr(self, "raw_columns", {}):
            layer = getattr(self, "layer", None)
            labels.setdefault(ENTITY_FIELD, territory_label([layer.name() if layer else ""]))
        return labels

    def fill_cleaning(self) -> None:
        while self.cleaning_layout.count():
            item = self.cleaning_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cleaning_checks: dict[object, QCheckBox] = {}
        for finding in self.proposal.sentinels:
            origin = {"official": tr(" — code documenté par l'adaptateur"),
                      "suggested": tr(" — possible, à vérifier")}.get(finding.origin, "")
            check = QCheckBox(
                tr("Traiter {0:g} comme valeur manquante ({1} valeur(s) dans {2} champ(s)){3}").format(
                    finding.code,
                    finding.count,
                    len(finding.columns),
                    origin))
            check.setChecked(finding.code in self.cleaning.missing_values)
            check.toggled.connect(self.cleaning_changed)
            self.cleaning_checks[finding.code] = check
            self.cleaning_layout.addWidget(check)
        for finding in self.proposal.texts:
            origin = {"official": tr(" — texte documenté par l'adaptateur"),
                      "suggested": tr(" — possible, à vérifier")}.get(finding.origin, "")
            check = QCheckBox(
                tr("Traiter « {0} » comme valeur manquante ({1} valeur(s) dans {2} champ(s)){3}").format(
                    finding.text,
                    finding.count,
                    len(finding.columns),
                    origin))
            check.setChecked(finding.text in self.cleaning.missing_texts)
            check.toggled.connect(self.cleaning_changed)
            self.cleaning_checks[("text", finding.text)] = check
            self.cleaning_layout.addWidget(check)
        if self.proposal.numeric_text:
            check = QCheckBox(tr("Convertir en nombres {0} champ(s) texte qui ne contiennent que des "
                                 "nombres").format(len(self.proposal.numeric_text)))
            check.setChecked(bool(self.cleaning.numeric_text))
            check.toggled.connect(self.cleaning_changed)
            self.cleaning_checks["numeric_text"] = check
            self.cleaning_layout.addWidget(check)
        if self.proposal.humanize:
            examples = ", ".join(f"{v} → {label}" for v, label in self.proposal.humanize_examples)
            check = QCheckBox(tr("Rendre lisibles les libellés de {0} champ(s) (ex. {1})").format(
                                  len(self.proposal.humanize),
                                  examples))
            check.setChecked(bool(self.cleaning.humanize))
            check.toggled.connect(self.cleaning_changed)
            self.cleaning_checks["humanize"] = check
            self.cleaning_layout.addWidget(check)
        if self.proposal.ambiguous:
            note = QLabel(tr("Laissés en texte (séparateur décimal ambigu) : ")
                          + ", ".join(self.proposal.ambiguous[:5]))
            note.setWordWrap(True)
            self.cleaning_layout.addWidget(note)
        self.cleaning_box.setVisible(self.cleaning_layout.count() > 0)

    def cleaning_changed(self) -> None:
        checked = [f.code for f in self.proposal.sentinels if self.cleaning_checks[f.code].isChecked()]
        codes = tuple(dict.fromkeys([*checked, *self.manual_codes]))
        texts = tuple(dict.fromkeys(
            [t.text for t in self.proposal.texts if self.cleaning_checks[("text", t.text)].isChecked()]
            + list(self.manual_texts)))
        box = self.cleaning_checks.get("numeric_text")
        chosen = self.proposal.numeric_text if box is not None and box.isChecked() else ()
        hbox = self.cleaning_checks.get("humanize")
        humanize = self.proposal.humanize if hbox is not None and hbox.isChecked() else ()
        self.cleaning = Cleaning(codes, chosen, texts, humanize)
        self.recompute()
        self.fill_fields_page()
        self.fill_map_page()
        self.update_buttons()

    def manual_texts_changed(self) -> None:
        self.manual_texts = parse_texts(self.manual_texts_edit.text())
        self.cleaning_changed()

    def manual_changed(self) -> None:
        codes, refused = parse_codes(self.manual_edit.text())
        self.manual_codes = codes
        self.manual_note.setText(tr("Refusé (nombre attendu) : ") + ", ".join(refused) if refused else "")
        self.cleaning_changed()

    # ---- page 2 : champs
    def _page_fields(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(tr("Vérifiez le rôle de chaque champ. Les lignes « à confirmer » "
                                   "demandent votre avis. Aucune unité ni année n'est devinée : "
                                   "saisissez-les pour qu'elles s'affichent dans les titres, les "
                                   "chiffres et les tableaux.")))
        self.cleaning_box = QWidget()
        self.cleaning_layout = QVBoxLayout(self.cleaning_box)
        self.cleaning_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.cleaning_box)
        self.cleaning_box.setVisible(False)
        self.manual_codes: tuple[float, ...] = ()
        self.manual_edit = QLineEdit()
        self.manual_edit.setPlaceholderText(tr("Autres codes à traiter comme manquants, ex. -9999, 99999"))
        self.manual_edit.editingFinished.connect(self.manual_changed)
        self.manual_texts: tuple[str, ...] = ()
        self.manual_texts_edit = QLineEdit()
        self.manual_texts_edit.setPlaceholderText(
            tr("Textes à traiter comme manquants, séparés par « ; », ex. inconnu; non renseigné"))
        self.manual_texts_edit.editingFinished.connect(self.manual_texts_changed)
        self.manual_note = QLabel("")
        layout.addWidget(self.manual_edit)
        layout.addWidget(self.manual_texts_edit)
        layout.addWidget(self.manual_note)
        layout.addWidget(self._computed_row())
        self.fields_table = QTableWidget(0, 9)
        self.fields_table.setHorizontalHeaderLabels(
            [tr("Champ"), tr("Alias existant"), tr("Libellé du dashboard"), tr("Rôle"), tr("Confirmé"),
                tr("Pourquoi"),
             tr("Signalements"), tr("Unité"), tr("Année")])
        header = self.fields_table.horizontalHeader()
        header.moveSection(7, 3)                       # unité et année à côté du libellé
        header.moveSection(8, 4)
        self.fields_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                          | QAbstractItemView.EditTrigger.EditKeyPressed
                                          | QAbstractItemView.EditTrigger.AnyKeyPressed)
        for k in (0, 1, 2, 3, 4, 7, 8):                # en-têtes entiers ; « Pourquoi » prend le reste
            header.setSectionResizeMode(k, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.fields_table.setColumnWidth(6, 220)
        self.fields_table.itemChanged.connect(self.label_edited)
        self.fields_table.verticalHeader().setVisible(False)
        layout.addWidget(self.fields_table)
        self.quality_button = QPushButton(tr("Rapport de qualité des données…"))
        self.quality_button.setToolTip(tr("Valeurs manquantes, codes d'absence, totaux, pourcentages, "
                                          "doublons, géométries, sources, unités et années ; exportable."))
        self.quality_button.clicked.connect(lambda: self.show_quality_report())
        layout.addWidget(self.quality_button)
        return page

    # ---- rapport de qualité
    def quality_tables(self) -> list[QualityTable]:
        """La couche principale et les tables lues, telles qu'elles sont (avant nettoyage)."""
        if self.table is None or self.layer is None:
            return []
        notes = [*self.source_notes(), *self.metadata_sources(self.layer)]
        citation = self.citation_box.currentData()
        if citation:
            notes += [str(v) for v in self.raw_columns.get(citation, []) if v]
        tables = [QualityTable(self.layer.name(), self.raw_columns, self.roles, self.user_units,
                               self.user_years, self.effective_labels(), notes,
                               geometry_stats(self.layer))]
        for entry in self.extra:
            if entry["columns"] is None:
                continue
            _profile, roles, _columns = self.data_of(entry["id"])
            tables.append(QualityTable(entry["name"], entry["columns"], roles,
                                       sources=[*entry.get("notes", []),
                                                *self.metadata_sources(entry["layer"])],
                                       geometry=geometry_stats(entry["layer"])))
        return tables

    @staticmethod
    def metadata_sources(layer: QgsVectorLayer) -> list[str]:
        """Ce que les métadonnées QGIS de la couche disent de son origine."""
        meta = layer.metadata()
        people = [c.organization or c.name for c in meta.contacts()]
        return [t for t in [*meta.rights(), *meta.history(), *[x.url for x in meta.links()], *people] if t]

    def show_quality_report(self, *, show: bool = True) -> QualityDialog | None:
        """En un clic : contrôle toutes les couches lues ; `show` : faux pour les tests."""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            tables = self.quality_tables()
            findings = quality_report(tables)
        finally:
            QApplication.restoreOverrideCursor()
        if not tables:
            return None
        dialog = QualityDialog(findings, tables, self.title_edit.text() or self.layer.name(), self)
        if show:
            compat.exec_dialog(dialog)
        return dialog

    def fill_fields_page(self) -> None:
        self.fields_table.blockSignals(True)
        self.fields_table.setRowCount(0)
        self.role_boxes: dict[str, QComboBox] = {}
        self.confirm_boxes: dict[str, QCheckBox] = {}
        if self.table is None:
            return
        issues: dict[str, list[str]] = {}
        for issue in self.table.issues:
            issues.setdefault(issue.where, []).append(issue.message)
        for row, column in enumerate(self.table.columns):
            proposal = self.table.roles[column.name]
            self.fields_table.insertRow(row)
            name_item = QTableWidgetItem(column.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            name_item.setData(Qt.ItemDataRole.UserRole, column.name)
            self.fields_table.setItem(row, 0, name_item)
            alias_item = QTableWidgetItem(self.layer_alias(column.name))
            alias_item.setFlags(alias_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.fields_table.setItem(row, 1, alias_item)
            shown = self.effective_labels().get(column.name, "")
            self.fields_table.setItem(row, 2, QTableWidgetItem(shown))
            box = _combo()
            for role, label in ROLE_LABELS.items():
                box.addItem(label, role.value)
            box.setCurrentIndex(list(ROLE_LABELS).index(self.roles[column.name]))
            box.currentIndexChanged.connect(lambda _i, n=column.name, b=box: self.role_changed(n, b))
            self.role_boxes[column.name] = box
            self.fields_table.setCellWidget(row, 3, box)
            check = QCheckBox()
            check.setChecked(column.name in self.confirmed)
            check.toggled.connect(lambda on, n=column.name: self.confirm_changed(n, on))
            self.confirm_boxes[column.name] = check
            self.fields_table.setCellWidget(row, 4, check)
            reason = "; ".join(proposal.reasons)
            if proposal.needs_confirmation:
                reason = tr("à confirmer — ") + reason
            self.fields_table.setItem(row, 5, QTableWidgetItem(reason))
            flagged = issues.get(column.name, []) + self.total_note(column.name)
            self.fields_table.setItem(row, 6, QTableWidgetItem(" ; ".join(flagged)))
            self.fields_table.setItem(row, 7, QTableWidgetItem(self.effective_units().get(column.name, "")))
            self.fields_table.setItem(row, 8, QTableWidgetItem(self.user_years.get(column.name, "")))
            for k in (0, 1, 2, 5, 6):                     # le texte entier au survol
                self.fields_table.item(row, k).setToolTip(self.fields_table.item(row, k).text())
        self.fields_table.blockSignals(False)

    def label_edited(self, item: QTableWidgetItem) -> None:
        """Libellé saisi : il remplace le nom du champ dans l'éditeur, l'aperçu et le dashboard exporté."""
        if item.column() not in (2, 7, 8):
            return
        name = self.fields_table.item(item.row(), 0).data(Qt.ItemDataRole.UserRole)
        if item.column() != 2:
            values, limit = ((self.user_units, MAX_UNIT) if item.column() == 7
                             else (self.user_years, MAX_YEAR))
            text = item.text().strip()[:limit]
            if text and not (item.column() == 7 and text == self.cached_units.get(name)):
                values[name] = text
            else:
                values.pop(name, None)
            self.update_buttons()
            return
        text = item.text().strip()
        base = self.labels.get(name, "") or self.cached_labels.get(name, "") or self.layer_alias(name)
        if text and text != base and not (text == name and not base):
            self.user_labels[name] = text
        else:
            self.user_labels.pop(name, None)
        self.fill_map_page()
        self.update_buttons()

    def role_changed(self, name: str, box: QComboBox) -> None:
        self.roles[name] = Role(box.currentData())
        self.confirm_boxes[name].setChecked(True)
        self.confirm_changed(name, True)

    def confirm_changed(self, name: str, on: bool) -> None:
        if on:
            self.confirmed.add(name)
        else:
            self.confirmed.discard(name)
        self.totals_cache = {}                       # les champs numériques ont pu changer
        self.fill_map_page()
        self.update_buttons()

    def needs_confirmation(self, name: str) -> bool:
        return name not in self.confirmed and self.table.roles[name].needs_confirmation

    @staticmethod
    def _row(label: str, widget: QWidget) -> QWidget:
        """Libellé au-dessus du champ : lisible dans un panneau étroit."""
        holder = QWidget()
        row = QVBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        if label:
            text = QLabel(label)
            text.setWordWrap(True)
            row.addWidget(text)
        row.addWidget(widget)
        return holder

    def _template_grid(self) -> QListWidget:
        grid = QListWidget()
        grid.setViewMode(QListWidget.ViewMode.IconMode)
        grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        grid.setMovement(QListWidget.Movement.Static)
        grid.setIconSize(QSize(112, 84))
        grid.setWordWrap(True)
        grid.setSpacing(4)
        grid.setMinimumHeight(260)
        grid.currentRowChanged.connect(self.thumbnail_chosen)
        return grid

    def fill_template_grid(self) -> None:
        """Les vignettes reprennent la liste des représentations possibles, dans le même ordre."""
        grid = self.template_grid
        grid.blockSignals(True)
        grid.clear()
        for index in range(self.template_box.count()):
            key, text = self.template_box.itemData(index), self.template_box.itemText(index)
            short = SHORT_LABELS.get(key) or text.split(" (")[0]
            item = QListWidgetItem(QIcon(str(THUMBS / f"{key}.png")), short)
            item.setToolTip(text)
            item.setSizeHint(QSize(124, 124))
            grid.addItem(item)
        grid.setCurrentRow(self.template_box.currentIndex())
        grid.blockSignals(False)

    def thumbnail_chosen(self, row: int) -> None:
        if row >= 0:
            self.template_box.setCurrentIndex(row)

    def confirm_variable(self) -> None:
        name = self.variable_box.currentData()
        if name in self.confirm_boxes:
            self.confirm_boxes[name].setChecked(True)

    # ---- page 3 : carte
    def _page_map(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.title_edit = QLineEdit()
        self.about_edit = QPlainTextEdit()
        self.about_edit.setMaximumHeight(120)
        self.about_edit.setPlaceholderText(tr("Le projet en quelques mots : contexte, objectifs, "
                                              "méthode, chiffres clés… (onglet d'accueil, texte affiché "
                                              "tel quel)"))
        self.about_facts_edit = QPlainTextEdit()
        self.about_facts_edit.setMaximumHeight(90)
        self.about_facts_edit.setPlaceholderText(
            tr("Informations clés, une par ligne : « Territoire : 129 districts », « Période : "
               "2009-2024 »…"))
        self.about_facts_edit.textChanged.connect(self.update_sidebar)
        self.about_title_edit = QLineEdit()
        self.about_title_edit.setPlaceholderText(wizard.ABOUT_TITLE)
        self.about_title_edit.textChanged.connect(self.update_sidebar)
        self.about_fill_button = QPushButton(tr("Pré-remplir d'après les métadonnées de la couche"))
        self.about_fill_button.setToolTip(tr("Reprend le résumé, les mots-clés, le producteur, la "
                                             "licence, la date et le nombre d'entités de la couche ; à "
                                             "retoucher ensuite."))
        self.about_fill_button.clicked.connect(self.fill_about)
        self.about_edit.textChanged.connect(self.update_sidebar)
        self.variable_box, self.denominator_box = _combo(), _combo()
        self.template_box, self.method_box = _combo(), _combo()
        self.classes_spin = QSpinBox()
        self.classes_spin.setRange(2, 9)
        self.classes_spin.setValue(5)
        self.thresholds_edit = QLineEdit()
        self.thresholds_edit.setPlaceholderText(tr("ex. 10 ; 20 ; 30 — limites entre les classes"))
        self.thresholds_edit.setToolTip(tr("Limites entre les classes, du plus petit au plus grand ; la "
                                           "première classe part du minimum des données, la dernière va "
                                           "jusqu'au maximum."))
        self.thresholds_edit.textChanged.connect(lambda _t: self.thresholds_changed())
        self.method_box.currentIndexChanged.connect(lambda _i: self.thresholds_changed())
        self.filter_list = QListWidget()
        self.filter_list.setMaximumHeight(96)
        self.filter_list.setToolTip(tr("Cochez les champs proposés en filtre dans le dashboard (5 au "
                                       "plus) : liste à cocher pour une catégorie, curseur pour un "
                                       "nombre."))
        self.filter_list.itemChanged.connect(self.filters_changed)
        self.color_box, self.color_denom_box = _combo(), _combo()
        self.series_list = QListWidget()
        self.series_list.setMaximumHeight(96)
        self.dot_spin = QDoubleSpinBox()
        self.dot_spin.setRange(0, 1e9)
        self.dot_spin.setDecimals(0)
        self.dot_spin.setSpecialValueText(tr("Automatique"))
        self.fixed_check = QCheckBox(tr("Symboles de même taille"))
        self.flannery_check = QCheckBox(tr("Compensation de Flannery (tailles perçues)"))
        self.thematic_rows: dict[str, QWidget] = {}
        self.dashboard_rows: list[QWidget] = []
        self.advanced_box = QgsCollapsibleGroupBox(tr("Réglages avancés"))
        self.advanced_box.setSaveCollapsedState(False)
        self.advanced_box.setCollapsed(True)
        advanced = QVBoxLayout(self.advanced_box)
        for label, widget in ((tr("Titre"), self.title_edit),
                              (tr("Onglet d'accueil : intitulé"), self.about_title_edit),
                              (tr("Onglet d'accueil : informations clés"), self.about_facts_edit),
                              (tr("Onglet d'accueil : texte (mise en forme : # titre, **gras**, - liste)"),
                               self.about_edit),
                              ("", self.about_fill_button)):
            self.dashboard_rows.append(self._row(label, widget))
        self.template_grid = self._template_grid()
        self.confirm_variable_button = QPushButton()
        self.confirm_variable_button.setVisible(False)
        self.confirm_variable_button.clicked.connect(self.confirm_variable)
        for label, widget, fine in (
                (tr("Variable à cartographier"), self.variable_box, False),
                (tr("Représentation"), self.template_box, False),
                (tr("Couleur selon (seconde variable)"), self.color_box, False),
                (tr("Champs représentés (8 au plus)"), self.series_list, False),
                (tr("Rapporter à (dénominateur)"), self.denominator_box, True),
                (tr("Classification"), self.method_box, True),
                (tr("Nombre de classes"), self.classes_spin, True),
                (tr("Seuils (saisie manuelle)"), self.thresholds_edit, True),
                (tr("Couleur : rapporter à"), self.color_denom_box, True),
                (tr("Un point représente"), self.dot_spin, True), ("", self.fixed_check, True),
                (tr("Cercles"), self.flannery_check, True),
                (tr("Filtres du dashboard"), self.filter_list, False)):
            holder = self._row(label, widget)
            (advanced if fine else layout).addWidget(holder)
            self.thematic_rows[label] = holder
            if widget is self.template_box:
                holder.layout().addWidget(self.template_grid)
                self.template_box.setVisible(False)          # les vignettes le remplacent à l'écran
        layout.insertWidget(layout.indexOf(self.thematic_rows[tr("Représentation")]) + 1,
                            self.confirm_variable_button)
        layout.addWidget(self._row(tr("Couches superposées (camps, sites…)"), self._overlay_widget()))
        layout.addWidget(self.advanced_box)
        self.color_box.activated.connect(self.show_advice)
        self.color_denom_box.activated.connect(self.show_advice)
        self.series_list.itemChanged.connect(self.show_advice)
        self.flannery_check.toggled.connect(self.show_advice)
        for key, label in CLASSIFICATION_LABELS.items():
            self.method_box.addItem(label, key)
        self.dashboard_rows.insert(1, self._row(tr("En-tête : logo et marque"), self._header_widget()))
        self.layout_box = _combo()
        self.layout_box.addItem(tr("Une seule page, plus l'onglet Sources"), "single")
        self.layout_box.addItem(tr("Onglets : Carte, Analyse, Sources"), "tabs")
        self.dashboard_rows.append(self._row(tr("Disposition"), self.layout_box))
        self.page_title_edits: dict[str, QLineEdit] = {}
        self.page_title_rows: dict[str, QWidget] = {}
        for key, default in DEFAULT_PAGE_TITLES.items():
            edit = QLineEdit()
            edit.setPlaceholderText(default)
            edit.setMaxLength(60)
            holder = self._row(tr("Nom de l'onglet « {0} »").format(default), edit)
            self.page_title_edits[key], self.page_title_rows[key] = edit, holder
        self.layout_box.currentIndexChanged.connect(self.layout_changed)
        self.layout_box.activated.connect(self.reset_tabs)
        self.layout_box.setToolTip(tr("Onglets de départ ; la structure, à gauche, permet d'en ajouter, "
                                      "de les renommer et d'y ranger les éléments."))
        self.layout_changed()
        self.advice = QLabel()
        self.advice.setWordWrap(True)
        layout.addWidget(self.advice, 1)
        self.variable_box.currentIndexChanged.connect(self.on_variable_changed)
        self.denominator_box.currentIndexChanged.connect(self.refresh_advice)
        self.template_box.currentIndexChanged.connect(self.show_advice)
        return page

    # ---- en-tête du dashboard : logo et marque
    def _header_widget(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.logo_button = QPushButton(tr("Choisir un logo…"))
        self.logo_button.setToolTip(tr("PNG, JPG ou SVG, 500 Ko au plus. Copié dans le dashboard "
                                       "exporté."))
        self.logo_remove = QPushButton(tr("Retirer"))
        row.addWidget(self.logo_button, 1)
        row.addWidget(self.logo_remove)
        layout.addLayout(row)
        self.logo_label = QLabel()
        self.logo_label.setWordWrap(True)
        layout.addWidget(self.logo_label)
        self.logo_alt, self.brand_edit = QLineEdit(), QLineEdit()
        self.logo_alt.setPlaceholderText(tr("Texte alternatif du logo (lu par les lecteurs d'écran)"))
        self.logo_alt.setMaxLength(MAX_ALT)
        self.brand_edit.setPlaceholderText(tr("Nom de marque affiché à côté (facultatif)"))
        self.brand_edit.setMaxLength(MAX_BRAND)
        layout.addWidget(self.logo_alt)
        layout.addWidget(self.brand_edit)
        self.logo_file = ""
        self.logo_button.clicked.connect(lambda: self.choose_logo())
        self.logo_remove.clicked.connect(lambda: self.set_header(
            {k: v for k, v in self.header_settings().items() if k != "logo"}))
        for edit in (self.logo_alt, self.brand_edit):
            edit.textEdited.connect(lambda _t: self.live.start())
        self.logo_remove.setEnabled(False)
        return box

    def choose_logo(self, file: str | None = None) -> None:
        if file is None:
            patterns = " ".join(f"*{e}" for e in LOGO_TYPES)
            filter_ = tr("Images (") + patterns + ")"
            file, _ = QFileDialog.getOpenFileName(self, tr("Logo de l'en-tête"), "", filter_)
            if not file:
                return
        problem = logo_problem(file)
        if problem:
            self.logo_label.setText(tr("Logo refusé : {0}.").format(problem))
            return
        self.set_header(dict(self.header_settings(), logo=file))

    def set_header(self, header: dict) -> None:
        self.logo_file = header.get("logo", "")
        self.logo_alt.setText(header.get("alt", ""))
        self.brand_edit.setText(header.get("brand", ""))
        self.logo_label.setText(Path(self.logo_file).name)
        self.logo_label.setToolTip(self.logo_file)
        self.logo_remove.setEnabled(bool(self.logo_file))
        self.live.start()

    def header_settings(self) -> dict:
        header = {"logo": self.logo_file, "brand": self.brand_edit.text().strip(),
                  "alt": self.logo_alt.text().strip()}
        if not header["logo"]:
            header["alt"] = ""
        return {k: v for k, v in header.items() if v}

    def fill_map_page(self) -> None:
        """Remplit les listes de la page carte. Les choix déjà faits sont gardés tant qu'ils restent
        possibles ; sinon une note l'explique, au lieu de les remplacer en silence."""
        if self.table is None:
            return
        boxes = (self.variable_box, self.denominator_box)
        previous = {box: box.currentData() for box in boxes}
        filters_before = self.checked_filters()
        template_before = self.template_box.currentData()
        for box in boxes:
            box.blockSignals(True)
            box.clear()
        if not self.title_edit.text():
            self.title_edit.setText(self.layer.name())
        for name in wizard.map_variables(self.table, self.roles):
            self.variable_box.addItem(self.display(name), name)
        self.fill_thematic()
        candidates = wizard.filter_candidates(self.table, self.roles, filters_before)
        self.set_filter_choices(candidates, filters_before)
        notes = [tr("Le filtre « {0} » n'est plus possible (rôle ou données modifiés).").format(
                     name)
                 for name in filters_before if name not in candidates]
        notes += [tr("Graphique « {0} » : {1}.").format(self.chart_label(c), problem) for c in self.charts
                  if (problem := self.chart_problem(c))]
        for box, what in ((self.variable_box, tr("La variable")),):
            wanted = previous[box]
            if not wanted:
                continue
            index = box.findData(wanted)
            if index >= 0:
                box.setCurrentIndex(index)
            else:
                notes.append(tr("{0} « {1} » n'est plus possible (rôle ou données modifiés) : "
                                "choisissez-en un autre.").format(what, wanted))
        for box in boxes:
            box.blockSignals(False)
        self.map_notes = notes
        self._keep = {"denominator": previous[self.denominator_box], "template": template_before}
        self.on_variable_changed()

    def fill_thematic(self, color=None, denominator=None, series=None) -> None:
        """Listes de la seconde variable et des champs représentés ; les choix déjà faits sont gardés."""
        color = color or self.color_box.currentData()
        denominator = denominator if denominator is not None else self.color_denom_box.currentData()
        series = self.checked_series() if series is None else series
        numeric = wizard.numeric_fields(self.table, self.roles)
        for box, wanted, empty in ((self.color_box, color, None),
                                   (self.color_denom_box, denominator, tr("(aucun)"))):
            box.blockSignals(True)
            self._fill_combo(box, numeric, wanted, empty)
            box.blockSignals(False)
        self.series_list.blockSignals(True)
        self.series_list.clear()
        for name in numeric:
            item = QListWidgetItem(self.display(name))
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in series else Qt.CheckState.Unchecked)
            self.series_list.addItem(item)
        self.series_list.blockSignals(False)

    def checked_series(self) -> list[str]:
        items = [self.series_list.item(i) for i in range(self.series_list.count())]
        return [i.data(Qt.ItemDataRole.UserRole) for i in items if i.checkState() == Qt.CheckState.Checked]

    def thematic_template(self) -> str | None:
        template = self.template_box.currentData()
        return template if template in THEMATIC_TEMPLATES else None

    def thematic_problem(self) -> str:
        template = self.thematic_template()
        if template in SERIES_TEMPLATES:
            least = min_series(template)
            if not least <= len(self.checked_series()) <= MAX_PARTS:
                return tr("Cochez de {0} à {1} champs à représenter.").format(least, MAX_PARTS)
        elif not self.variable_box.currentData():
            return tr("Choisissez la variable à cartographier.")
        elif self.variable_box.currentData() not in wizard.numeric_fields(self.table, self.roles):
            return tr("Choisissez une variable numérique à cartographier.")
        elif template in (*SIZE_COLOR, "bivariate") and not self.color_box.currentData():
            return tr("Choisissez la seconde variable.")
        return ""

    def checked_filters(self) -> list[str]:
        items = [self.filter_list.item(i) for i in range(self.filter_list.count())]
        return [item.data(Qt.ItemDataRole.UserRole) for item in items
                if item.checkState() == Qt.CheckState.Checked]

    def set_filter_choices(self, candidates: list[str], checked: list[str]) -> None:
        self.filter_list.blockSignals(True)
        self.filter_list.clear()
        for name in candidates:
            item = QListWidgetItem(self.display(name))
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in checked else Qt.CheckState.Unchecked)
            self.filter_list.addItem(item)
        self.filter_list.blockSignals(False)

    def filters_changed(self, item: QListWidgetItem) -> None:
        if len(self.checked_filters()) > MAX_FILTERS:
            self.filter_list.blockSignals(True)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.filter_list.blockSignals(False)
            self.status_label.setText(tr("Au plus {0} filtres.").format(MAX_FILTERS))

    def on_variable_changed(self) -> None:
        self.denominator_box.blockSignals(True)
        self.denominator_box.clear()
        self.denominator_box.addItem(tr("(aucun)"), "")
        variable = self.variable_box.currentData()
        if variable:
            for name in wizard.denominator_candidates(self.table, self.roles, variable):
                self.denominator_box.addItem(self.display(name), name)
        if self._keep and self._keep.get("denominator"):
            index = self.denominator_box.findData(self._keep["denominator"])
            if index >= 0:
                self.denominator_box.setCurrentIndex(index)
        self.denominator_box.blockSignals(False)
        self.refresh_advice()

    def geometry(self) -> Geometry | None:
        return describe_layer(self.layer).geometry

    def qgis_style(self) -> bool:
        return self.template_box.currentData() == wizard.QGIS_STYLE

    def qgis_diagram(self) -> bool:
        return self.template_box.currentData() == wizard.QGIS_DIAGRAM

    def no_map(self) -> bool:
        return self.template_box.currentData() == wizard.NO_MAP

    def refresh_advice(self) -> None:
        variable = self.variable_box.currentData()
        self.template_box.blockSignals(True)
        self.template_box.clear()
        self.recommendation_items = []
        if variable and self.geometry() is not None:
            denominator = self.denominator_box.currentData() or None
            self.recommendation_items = wizard.recommendations(
                self.table, self.roles, self.geometry(), variable, denominator)
            for item in self.recommendation_items:
                if item.verdict != "impossible":
                    self.template_box.addItem(
                        f"{TEMPLATE_LABELS[item.template]} ({VERDICT_LABELS[item.verdict]})", item.template)
        if self.geometry() is not None and not style_problem(self.layer):
            # couche classée par l'utilisateur : son style est proposé d'abord
            at = 0 if has_custom_style(self.layer) else self.template_box.count()
            self.template_box.insertItem(at, TEMPLATE_LABELS["qgis"], wizard.QGIS_STYLE)
        if self.geometry() is not None and has_diagram(self.layer):
            self.template_box.insertItem(0, TEMPLATE_LABELS["qgis_diagram"], wizard.QGIS_DIAGRAM)
        geometry = self.geometry()
        if geometry is not None and self.table is not None and wizard.numeric_fields(self.table, self.roles):
            for key in THEMATIC_TEMPLATES:          # densité et aplats : des surfaces seulement
                if (key not in ("dots", "bivariate", "cartogram") or geometry is Geometry.POLYGON) and (
                        key != "dorling" or geometry is not Geometry.LINE):
                    self.template_box.addItem(THEMATIC_LABELS[key], key)
        self.template_box.addItem(tr("Pas de carte (chiffres, graphiques, tableau)"), wizard.NO_MAP)
        self.template_box.setCurrentIndex(0)
        if self._keep and self._keep.get("template"):
            index = self.template_box.findData(self._keep["template"])
            if index >= 0:
                self.template_box.setCurrentIndex(index)
        self._keep = None
        self.template_box.blockSignals(False)
        self.fill_template_grid()
        self.show_advice()
        self.update_buttons()

    def selected_recommendation(self):
        template = self.template_box.currentData()
        return next((r for r in self.recommendation_items if r.template == template), None)

    def show_advice(self) -> None:
        variable = self.variable_box.currentData()
        self.template_grid.blockSignals(True)
        self.template_grid.setCurrentRow(self.template_box.currentIndex())
        self.template_grid.blockSignals(False)
        unconfirmed = bool(variable) and self.needs_confirmation(variable)
        self.confirm_variable_button.setText(tr("Confirmer « {0} » comme mesure").format(variable))
        self.confirm_variable_button.setVisible(unconfirmed and tr("Confirmez") in self.map_problem())
        lines = list(self.map_notes)
        problem = self.map_problem()
        if problem:
            lines.append(f"<b>{problem}</b>")
        item = self.selected_recommendation()
        if item is not None:
            lines.append(f"<b>{TEMPLATE_LABELS[item.template]}</b> : {item.why}.")
            lines += [tr("Limite : {0}.").format(x) for x in item.limits]
            if item.alternatives:
                names = [TEMPLATE_LABELS.get(a, a) for a in item.alternatives if a]
                if names:
                    lines.append(tr("Alternatives : ") + ", ".join(names))
            lines += [tr("Piste : {0}.").format(x) for x in item.transformations]
        elif self.qgis_style():
            lines.append(tr("<b>Style de la couche QGIS</b> : les classes, couleurs, contours et "
                            "libellés réglés dans QGIS sont repris tels quels (relus à chaque export)."))
            lines.append(tr("Limite : motifs, dégradés et symboles composés sont réduits à une couleur "
                            "de remplissage et un contour."))
        elif self.qgis_diagram():
            problem = diagram_problem(self.layer)
            if not problem:
                diagram = read_layer_diagram(self.layer)
                kind = THEMATIC_LABELS[diagram.template].lower()
                lines.append(tr("<b>Diagrammes de la couche</b> : {0} ; champs : {1}. Champs, couleurs "
                                "et taille sont relus dans la couche à chaque export.").format(
                                 kind,
                                 ', '.join(self.display(n) for n in diagram.fields)))
        elif self.thematic_template():
            lines.append(f"<b>{THEMATIC_LABELS[self.thematic_template()]}</b> : "
                         f"{THEMATIC_ADVICE[self.thematic_template()]}")
        elif self.no_map():
            lines.append(tr("<b>Pas de carte</b> : le dashboard montre les chiffres, graphiques et "
                            "tableau ; aucune géométrie n'est exportée."))
            if self.geometry() is None:
                lines.append(tr("La couche n'a pas de géométrie : c'est la seule possibilité."))
        elif variable:
            lines.append(tr("Aucune représentation possible pour cette variable."))
        for item in self.recommendation_items:
            if item.verdict == "impossible" and item is not self.selected_recommendation():
                lines.append(tr("{0} impossible : {1}.").format(
                                 TEMPLATE_LABELS[item.template],
                                 item.why))
        self.advice.setText("<br>".join(lines))
        template = self.thematic_template()
        classified = self.template_box.currentData() == "choropleth" or \
            template in (*SIZE_COLOR, "bivariate")
        from_layer = self.qgis_style() or self.qgis_diagram()
        self.denominator_box.setEnabled(not self.no_map() and not from_layer
                                        and template in (None, "bivariate"))
        self.method_box.setEnabled(classified)
        shown = {tr("Couleur selon (seconde variable)"): template in (*SIZE_COLOR, "bivariate"),
                 tr("Couleur : rapporter à"): template in (*SIZE_COLOR, "bivariate"),
                 tr("Champs représentés (8 au plus)"): template in SERIES_TEMPLATES,
                 tr("Un point représente"): template == "dots", "": template in ("pie", "stacked"),
                 tr("Cercles"): self.template_box.currentData() in CIRCLE_TEMPLATES}
        for label, visible in shown.items():
            self.thematic_rows[label].setVisible(visible)
        self.thresholds_changed()

    def thresholds_changed(self) -> None:
        if not hasattr(self, "next_button"):            # pendant la construction de l'éditeur
            return
        template = self.template_box.currentData()
        is_choropleth = template == "choropleth" and not self.no_map()
        manual = is_choropleth and self.method_box.currentData() == "manual"
        self.classes_spin.setEnabled((is_choropleth and not manual) or template in SIZE_COLOR)
        self.thresholds_edit.setEnabled(manual)
        self.update_buttons()

    @staticmethod
    def confirmation_problem(variable: str) -> str:
        return tr("Confirmez d'abord le rôle de « {0} » (bouton ci-dessous ou section Champs).").format(
                   variable)

    def map_problem(self) -> str:
        if self.table is None:
            return tr("Lisez d'abord les données.")
        if self.hierarchy_problem():
            return self.hierarchy_problem()
        variable = self.variable_box.currentData()
        if self.no_map() or self.qgis_style():
            return self.cards_problem() or self.charts_problem()
        if self.qgis_diagram():
            problem = diagram_problem(self.layer)
            if problem:
                problem = tr("Diagramme de la couche non repris : {0}.").format(problem)
            return problem or self.cards_problem() or self.charts_problem()
        if self.thematic_template():
            problem = self.thematic_problem()
            if not problem and self.method_box.currentData() == "manual":
                problem = tr("Seuils manuels : réservés à la carte choroplèthe ; choisissez une méthode.")
            return problem or self.cards_problem() or self.charts_problem()
        if not variable:
            return tr("Aucun champ cartographiable : confirmez au moins un champ numérique (section "
                      "Champs).")
        if self.needs_confirmation(variable):
            return self.confirmation_problem(variable)
        if self.template_box.currentData() is None:
            return tr("Aucune représentation possible.")
        if self.template_box.currentData() == "choropleth" and self.method_box.currentData() == "manual":
            problem = wizard.parse_thresholds(self.thresholds_edit.text())[1]
            if problem:
                return problem
        return self.cards_problem() or self.charts_problem()

    def current_cards(self) -> list[Indicator]:
        if self.cards is not None:
            return self.cards
        if self.table is None:
            return []
        if self.no_map():
            return wizard.default_cards(self.table, self.roles, labels=self.effective_labels())
        return wizard.default_cards(self.table, self.roles, self.variable_box.currentData(),
                                    self.denominator_box.currentData() or None, self.effective_labels())

    def cards_problem(self) -> str:
        if self.table is None:
            return ""
        for card in self.current_cards():
            problem = self.card_problem(card)
            if problem:
                return tr("Carte « {0} » : {1} (section Chiffres).").format(
                           card.label or '?',
                           problem)
        return ""

    # ---- page : cartes d'indicateurs
    def _page_cards(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)          # liste au-dessus, réglages dessous
        left = QVBoxLayout()
        outer.addLayout(left)
        self.card_list = QListWidget()               # chiffre réglé ; choisi dans la structure
        self.card_list.setVisible(False)
        left.addWidget(self.card_list)
        self.card_add, self.card_remove = QPushButton(tr("Ajouter une carte")), QPushButton(tr("Supprimer"))
        self.card_reset = QPushButton(tr("Revenir aux cartes proposées"))
        self.card_catalogue = QPushButton(tr("Catalogue d'indicateurs…"))
        self.card_keep = QPushButton(tr("Garder cette carte dans mon catalogue"))
        for button in (self.card_add, self.card_catalogue, self.card_remove):
            button.setVisible(False)                 # « Ajouter » et « Supprimer » de la structure
            left.addWidget(button)
        form = QVBoxLayout()
        outer.addLayout(form, 1)
        intro = QLabel(tr("Un chiffre du tableau de bord, recalculé quand on filtre ou qu'on "
                          "sélectionne une entité. Les valeurs absentes sont écartées du calcul."))
        intro.setWordWrap(True)
        form.addWidget(intro)
        self.card_title, self.card_unit = QLineEdit(), QLineEdit()
        self.card_subtitle, self.card_source = QLineEdit(), QLineEdit()
        self.card_year = QLineEdit()
        self.card_year.setMaxLength(MAX_YEAR)
        self.card_year.setPlaceholderText(tr("celle du champ"))
        self.card_calc, self.card_field, self.card_denominator = _combo(), _combo(), _combo()
        self.card_dataset = _combo()
        self.card_decimals = _combo()
        self.card_decimals.addItem(tr("Automatique"), None)
        for digits in range(0, 5):
            self.card_decimals.addItem(tr("{0} décimale(s)").format(digits), digits)
        for key, label in wizard.CARD_CALCS.items():
            self.card_calc.addItem(label, key)
        self.card_field_label, self.card_denominator_label = QLabel(tr("Champ")), QLabel(tr("Divisé par"))
        self.card_previous, self.card_below = _combo(), _combo()
        self.card_previous.setToolTip(tr("La même grandeur à une date antérieure : la carte montre alors "
                                         "l'évolution (en points pour un taux)."))
        self.card_previous_label = QLabel(tr("Comparer à (avant)"))
        self.card_below_label = QLabel(tr("Divisé par (avant)"))
        for label, widget in ((tr("Titre"), self.card_title), (tr("Données"), self.card_dataset),
                              (tr("Calcul"), self.card_calc),
                              (self.card_field_label, self.card_field),
                              (self.card_denominator_label, self.card_denominator),
                              (self.card_previous_label, self.card_previous),
                              (self.card_below_label, self.card_below),
                              (tr("Unité"), self.card_unit), (tr("Année ou période"), self.card_year),
                              (tr("Décimales"), self.card_decimals),
                              (tr("Sous-titre"), self.card_subtitle), (tr("Source affichée"),
                                        self.card_source)):
            row = QHBoxLayout()
            row.addWidget(label if isinstance(label, QLabel) else QLabel(label))
            row.addWidget(widget)
            form.addLayout(row)
        self.card_value = QLabel()
        self.card_value.setWordWrap(True)
        form.addWidget(self.card_value)
        form.addWidget(self.card_keep)
        form.addStretch(1)
        self.card_list.currentRowChanged.connect(self.load_card)
        self.card_add.clicked.connect(self.add_card)
        self.card_remove.clicked.connect(self.remove_card)
        self.card_reset.clicked.connect(self.reset_cards)
        self.card_catalogue.clicked.connect(self.open_catalogue)
        self.card_keep.clicked.connect(self.keep_card)
        for edit in (self.card_title, self.card_unit, self.card_subtitle, self.card_source, self.card_year):
            edit.textEdited.connect(self.card_edited)
        self.card_field.activated.connect(self.suggest_previous)        # avant card_edited : il le lit
        for box in (self.card_calc, self.card_field, self.card_denominator, self.card_decimals,
                    self.card_previous, self.card_below):
            box.activated.connect(self.card_edited)
        self.card_dataset.activated.connect(self.card_dataset_changed)
        return page

    def card_problem(self, card: Indicator) -> str:
        table, roles, _columns = self.data_of(card.dataset)
        if table is None:
            return tr("table complémentaire retirée ou pas encore lue")
        return wizard.card_problem(card, table, roles)

    def card_label(self, card: Indicator) -> str:
        problem = self.card_problem(card) if self.table is not None else ""
        return f"⚠ {card.label or tr('(sans titre)')}" if problem else card.label

    def fill_cards(self, select: int = 0) -> None:
        if self.table is None:
            return
        cards = self.current_cards()
        self.card_list.blockSignals(True)
        self.card_list.clear()
        for card in cards:
            self.card_list.addItem(self.card_label(card))
        self.card_list.blockSignals(False)
        self.card_remove.setEnabled(bool(cards))
        self.card_reset.setEnabled(self.cards is not None)
        if cards:
            self.card_list.setCurrentRow(min(select, len(cards) - 1))
        else:
            self.load_card(-1)

    def load_card(self, row: int) -> None:
        cards = self.current_cards()
        widgets = (self.card_title, self.card_unit, self.card_year, self.card_subtitle, self.card_source,
                   self.card_calc,
                   self.card_field, self.card_denominator, self.card_decimals, self.card_dataset,
                   self.card_previous, self.card_below)
        enabled = 0 <= row < len(cards)
        for widget in widgets:
            widget.setEnabled(enabled)
            widget.blockSignals(True)
        dataset = cards[row].dataset if enabled else None
        self.card_dataset.clear()
        for key, name in self.datasets():
            self.card_dataset.addItem(name, key or "")
        if dataset and self.card_dataset.findData(dataset) < 0:
            self.card_dataset.addItem(tr("(table retirée : {0})").format(dataset), dataset)
        self.card_dataset.setCurrentIndex(max(0, self.card_dataset.findData(dataset or "")))
        table, roles, _columns = self.data_of(dataset)
        numeric = wizard.numeric_fields(table, roles) if table is not None else []
        for box in (self.card_field, self.card_denominator):
            box.clear()
            for name in numeric:
                box.addItem(self.display(name), name)
        if enabled:
            card = cards[row]
            self.card_title.setText(card.label)
            self.card_unit.setText(card.unit or "")
            self.card_year.setText(card.year)
            self.card_subtitle.setText(card.subtitle)
            self.card_source.setText(card.source)
            self.card_calc.setCurrentIndex(max(0, self.card_calc.findData(card.type)))
            self.card_field.setCurrentIndex(max(0, self.card_field.findData(
                card.numerator if card.type == "ratio" else card.field)))
            self.card_denominator.setCurrentIndex(max(0, self.card_denominator.findData(card.denominator)))
            self.card_decimals.setCurrentIndex(max(0, self.card_decimals.findData(card.decimals)))
        self.fill_previous()
        if enabled:
            self.card_previous.setCurrentIndex(max(0, self.card_previous.findData(card.previous or "")))
            self.card_below.setCurrentIndex(max(0, self.card_below.findData(card.previous_denominator or "")))
        for widget in widgets:
            widget.blockSignals(False)
        self.show_card_kind()
        self.show_card_value()

    def show_card_kind(self) -> None:
        kind = self.card_calc.currentData()
        self.card_field.setVisible(kind != "count")
        self.card_field_label.setVisible(kind != "count")
        self.card_field_label.setText(tr("Numérateur") if kind == "ratio" else tr("Champ"))
        self.card_denominator.setVisible(kind == "ratio")
        self.card_denominator_label.setVisible(kind == "ratio")
        compared = kind != "count"
        self.card_previous.setVisible(compared)
        self.card_previous_label.setVisible(compared)
        below = kind == "ratio" and bool(self.card_previous.currentData())
        self.card_below.setVisible(below)
        self.card_below_label.setVisible(below)

    def fill_previous(self, *_args) -> None:
        """Listes « avant » : les nombres, sans le champ lui-même qu'on ne compare pas à lui."""
        numbers = [(self.card_field.itemData(k), self.card_field.itemText(k))
                   for k in range(self.card_field.count())]
        for box, own, nothing in ((self.card_previous, self.card_field, tr("(pas d'évolution)")),
                                  (self.card_below, self.card_denominator, tr("(le même)"))):
            chosen, blocked = box.currentData(), box.blockSignals(True)
            box.clear()
            box.addItem(nothing, "")
            for name, text in numbers:
                if name != own.currentData():
                    box.addItem(text, name)
            box.setCurrentIndex(max(0, box.findData(chosen or "")))
            box.blockSignals(blocked)

    def suggest_previous(self, *_args) -> None:
        """Champ changé : la période antérieure proposée suit (« POP_2024 » → « POP_2014 »)."""
        self.fill_previous()
        names = [self.card_previous.itemData(k) for k in range(1, self.card_previous.count())]
        before = earlier_field(self.card_field.currentData(), names)
        self.card_previous.setCurrentIndex(max(0, self.card_previous.findData(before or "")))
        self.card_below.setCurrentIndex(0)

    def card_from_form(self, card: Indicator) -> Indicator:
        kind = self.card_calc.currentData()
        field = self.card_field.currentData()
        return Indicator(
            card.id, self.card_title.text().strip(), kind,
            field=field if kind not in ("count", "ratio") else None,
            numerator=field if kind == "ratio" else None,
            denominator=self.card_denominator.currentData() if kind == "ratio" else None,
            unit=self.card_unit.text().strip() or None, description=card.description,
            decimals=self.card_decimals.currentData(), subtitle=self.card_subtitle.text().strip(),
            source=self.card_source.text().strip(), dataset=self.card_dataset.currentData() or None,
            year=self.card_year.text().strip(),
            previous=(self.card_previous.currentData() or None) if kind != "count" else None,
            previous_denominator=(self.card_below.currentData() or None)
            if kind == "ratio" and self.card_previous.currentData() else None)

    def card_dataset_changed(self, *_args) -> None:
        self.card_edited()
        self.load_card(self.card_list.currentRow())

    def card_edited(self, *_args) -> None:
        row = self.card_list.currentRow()
        cards = list(self.current_cards())
        if not 0 <= row < len(cards):
            return
        cards[row] = self.card_from_form(cards[row])
        self.cards = cards
        self.card_list.item(row).setText(self.card_label(cards[row]))
        self.card_reset.setEnabled(True)
        self.show_card_kind()
        self.show_card_value()
        self.update_buttons()

    def show_card_value(self) -> None:
        cards = self.current_cards()
        row = self.card_list.currentRow()
        if not 0 <= row < len(cards) or self.table is None:
            self.card_value.setText("")
            return
        card = cards[row]
        problem = self.card_problem(card)
        if problem:
            self.card_value.setText(tr("<b>À corriger</b> : {0}.").format(problem))
            return
        value = compute(card, self.data_of(card.dataset)[2]).value
        if value is None:
            self.card_value.setText(tr("Valeur actuelle : aucune valeur utilisable."))
            return
        digits = card.decimals if card.decimals is not None else (0 if float(value).is_integer() else 1)
        text = tr("Valeur actuelle sur toutes les entités : <b>{0}</b>").format(
            format_number(value, card.unit, digits))
        trend = self.card_trend(card)
        self.card_value.setText(text + (f"<br>{trend}" if trend else ""))

    def card_trend(self, card: Indicator) -> str:
        if not card.previous:
            return ""
        try:
            dashboard = self.build()
        except (*FAILURES, ValueError):
            return ""                                 # dashboard encore incomplet : la valeur suffit
        return evolution_line(dashboard, card, self.data_of(card.dataset)[2], None,
                              lambda v: format_number(v, None, 1))

    def add_card(self) -> None:
        if self.table is None:
            return
        cards = list(self.current_cards())
        if len(cards) >= MAX_CARDS:
            self.status_label.setText(tr("Au plus {0} cartes.").format(MAX_CARDS))
            return
        used = {c.id for c in cards}
        number = next(n for n in range(1, 100) if f"card-{n}" not in used)
        cards.append(self.default_card(cards, f"card-{number}"))
        self.cards = cards
        self.fill_cards(len(cards) - 1)
        self.card_title.setFocus()
        self.update_buttons()

    def remove_card(self) -> None:
        row = self.card_list.currentRow()
        cards = list(self.current_cards())
        if not 0 <= row < len(cards):
            return
        del cards[row]
        self.cards = cards
        self.fill_cards(row)
        self.update_buttons()

    def open_catalogue(self) -> None:
        """Ajoute aux cartes des indicateurs du catalogue (intégrés selon les champs, ou personnels)."""
        dataset = self.card_dataset.currentData() or None
        table, roles, _columns = self.data_of(dataset)
        if table is None:
            return
        numeric = wizard.numeric_fields(table, roles)
        counts = [n for n in numeric if roles.get(n) == Role.COUNT]
        cards = list(self.current_cards())
        dialog = CatalogueDialog(numeric, counts, {c.id for c in cards}, self)
        if not compat.exec_dialog(dialog):
            return
        added = 0
        for entry in dialog.chosen():
            if len(cards) >= MAX_CARDS:
                self.status_label.setText(tr("Au plus {0} cartes.").format(MAX_CARDS))
                break
            cards.append(replace(catalogue.to_card(entry, {c.id for c in cards}), dataset=dataset))
            added += 1
        if added:
            self.cards = cards
            self.fill_cards(len(cards) - 1)
            self.update_buttons()
            self.status_label.setText(tr("{0} carte(s) ajoutée(s) depuis le catalogue.").format(
                                          added))

    def keep_card(self) -> None:
        """Enregistre la carte choisie dans le catalogue personnel, pour les prochains dashboards."""
        row = self.card_list.currentRow()
        cards = self.current_cards()
        if not 0 <= row < len(cards):
            return
        path = user_catalogue_path()
        try:
            entries = catalogue.load_file(path)
            entry = catalogue.from_card(cards[row])
            entries = [e for e in entries if e.key != entry.key] + [entry]
            catalogue.save_file(path, entries)
        except (catalogue.CatalogueError, OSError) as error:
            self.status_label.setText(tr("Catalogue personnel inchangé : {0}").format(error))
            return
        self.status_label.setText(tr("« {0} » est gardée dans votre catalogue ({1}).").format(
                                      entry.label,
                                      path))

    def reset_cards(self) -> None:
        self.cards = None
        self.fill_cards()
        self.update_buttons()

    def current_choice(self) -> wizard.MapChoice:
        item = self.selected_recommendation()
        if self.no_map():
            return wizard.MapChoice(None, wizard.NO_MAP)
        if self.qgis_style():
            return wizard.MapChoice(self.variable_box.currentData(), wizard.QGIS_STYLE)
        if self.qgis_diagram() and not diagram_problem(self.layer):
            diagram = read_layer_diagram(self.layer)
            return wizard.MapChoice(
                self.variable_box.currentData(), diagram.template, series=list(diagram.fields),
                fixed_size=diagram.fixed, series_colors=list(diagram.colors), symbol_size=diagram.size,
                from_layer=True)
        if self.thematic_template():
            return wizard.MapChoice(
                self.variable_box.currentData(), self.thematic_template(),
                (self.denominator_box.currentData() or None) if self.thematic_template() == "bivariate"
                else None, self.method_box.currentData(), self.classes_spin.value(),
                color=self.color_box.currentData(),
                color_denominator=self.color_denom_box.currentData() or None,
                series=self.checked_series(), dot_value=self.dot_spin.value() or None,
                fixed_size=self.fixed_check.isChecked(),
                flannery=self.flannery_check.isChecked())
        return wizard.MapChoice(
            self.variable_box.currentData(), self.template_box.currentData(),
            self.denominator_box.currentData() or None, self.method_box.currentData(),
            self.classes_spin.value(), item.palette_kind if item else None,
            wizard.parse_thresholds(self.thresholds_edit.text())[0]
            if self.method_box.currentData() == "manual" else None,
            flannery=self.flannery_check.isChecked())

    # ---- page : graphiques
    def _page_charts(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)          # liste au-dessus, réglages dessous
        left = QVBoxLayout()
        outer.addLayout(left)
        self.chart_list = QListWidget()              # graphique réglé ; choisi dans la structure
        self.chart_list.setVisible(False)
        left.addWidget(self.chart_list)
        self.chart_add, self.chart_remove = QPushButton(tr("Ajouter un graphique")), QPushButton(tr(
                                        "Supprimer"))
        for button in (self.chart_add, self.chart_remove):
            button.setVisible(False)
            left.addWidget(button)
        form = QVBoxLayout()
        outer.addLayout(form, 1)
        intro = QLabel(tr("Un graphique n'a pas besoin de carte : pyramide des âges, répartition "
                          "d'activités, comparaison de catégories. Il est recalculé (somme des lignes "
                          "visibles) quand on filtre ou qu'on sélectionne."))
        intro.setWordWrap(True)
        form.addWidget(intro)
        self.chart_title, self.chart_unit, self.chart_source = QLineEdit(), QLineEdit(), QLineEdit()
        self.chart_left_label, self.chart_right_label = QLineEdit(), QLineEdit()
        self.chart_kind, self.chart_category, self.chart_indicator = _combo(), _combo(), _combo()
        self.chart_dataset = _combo()
        self.chart_left, self.chart_right, self.chart_format = _combo(), _combo(), _combo()
        self.chart_x, self.chart_y, self.chart_point = _combo(), _combo(), _combo()
        self.chart_date, self.chart_period = _combo(), _combo()
        self.chart_denom = _combo()
        self.chart_split, self.chart_split_a, self.chart_split_b = _combo(), _combo(), _combo()
        self.chart_left2, self.chart_right2 = _combo(), _combo()
        self.chart_origin, self.chart_destination, self.chart_value = _combo(), _combo(), _combo()
        self.chart_bins = QSpinBox()
        self.chart_bins.setRange(MIN_BINS, MAX_BINS)
        self.chart_bins.setValue(DEFAULT_BINS)
        for key, label in PERIODS.items():
            self.chart_period.addItem(label, key)
        self.chart_format.addItem(tr("Une ligne par classe (champ de classe)"), "long")
        self.chart_format.addItem(tr("Un couple de champs par classe"), "wide")
        for key, label in CHART_KINDS.items():
            self.chart_kind.addItem(label, key)
        self.chart_series = QListWidget()
        self.chart_series.setMaximumHeight(120)
        self.chart_lines = QListWidget()              # valeurs tracées : décocher pour en écarter
        self.chart_lines.setMaximumHeight(150)
        self.chart_bands = QTableWidget(0, 3)
        self.chart_bands.setHorizontalHeaderLabels([tr("Classe"), tr("Côté gauche"), tr("Côté droit")])
        self.chart_bands.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.chart_bands.setMaximumHeight(160)
        self.band_add, self.band_remove = QPushButton(tr("Ajouter une classe")), QPushButton(tr(
                                        "Retirer la classe"))
        bands_buttons = QWidget()
        bands_row = QHBoxLayout(bands_buttons)
        bands_row.setContentsMargins(0, 0, 0, 0)
        bands_row.addWidget(self.band_add)
        bands_row.addWidget(self.band_remove)
        self.chart_percent = QCheckBox(tr("Afficher en part du total (%)"))
        self.chart_display = _combo()
        self.chart_display.setToolTip(tr("Camembert : parts d'un tout (une seule série). Courbe : "
                                         "catégories dans leur ordre (années, classes…)."))
        self.chart_decimals = _combo()
        self.chart_decimals.addItem(tr("Automatique"), None)
        for digits in range(0, 5):
            self.chart_decimals.addItem(tr("{0} décimale(s)").format(digits), digits)
        self.chart_rows: dict[str, QWidget] = {}
        for key, label, widget in (
                ("title", tr("Titre"), self.chart_title), ("dataset", tr("Données"), self.chart_dataset),
                ("kind", tr("Type"), self.chart_kind), ("display", tr("Affichage"), self.chart_display),
                ("format", tr("Données de la pyramide"), self.chart_format),
                ("category", tr("Catégorie (ou classe)"), self.chart_category),
                ("x", tr("Axe horizontal"), self.chart_x), ("y", tr("Axe vertical"), self.chart_y),
                ("denominator", tr("Rapporté à (taux)"), self.chart_denom),
                ("bins", tr("Nombre de classes"), self.chart_bins),
                ("label", tr("Nom des points"), self.chart_point),
                ("date", tr("Champ de dates"), self.chart_date), ("period", tr("Période"), self.chart_period),
                ("indicator", tr("Valeur"), self.chart_indicator),
                ("series", tr("Champs (séries)"), self.chart_series),
                ("left", tr("Côté gauche"), self.chart_left), ("right", tr("Côté droit"), self.chart_right),
                ("bands", tr("Classes"), self.chart_bands), ("bandbuttons", "", bands_buttons),
                ("origin", tr("Origine"), self.chart_origin),
                ("destination", tr("Destination"), self.chart_destination),
                ("value", tr("Valeur du flux"), self.chart_value),
                ("split", tr("Comparer deux valeurs de"), self.chart_split),
                ("splitA", tr("Première valeur"), self.chart_split_a),
                ("splitB", tr("Seconde valeur (en contour)"), self.chart_split_b),
                ("exclude", tr("Lignes tracées (décochez pour en écarter)"), self.chart_lines),
                ("left2", tr("ou seconde pyramide : gauche"), self.chart_left2),
                ("right2", tr("seconde pyramide : droite"), self.chart_right2),
                ("leftLabel", tr("Libellé gauche"), self.chart_left_label),
                ("rightLabel", tr("Libellé droit"), self.chart_right_label),
                ("percent", "", self.chart_percent), ("unit", tr("Unité"), self.chart_unit),
                ("decimals", tr("Décimales"), self.chart_decimals),
                ("source", tr("Source affichée"), self.chart_source)):
            holder = QWidget()
            row = QVBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(QLabel(label))
            row.addWidget(widget)
            form.addWidget(holder)
            self.chart_rows[key] = holder
        self.chart_click = QCheckBox(tr("Cliquer une valeur filtre l'onglet"))
        form.addWidget(self.chart_click)
        self.chart_status = QLabel()
        self.chart_status.setWordWrap(True)
        form.addWidget(self.chart_status)
        self.chart_skip_totals = QCheckBox(tr("Écarter les lignes « Total » (sous-totaux, ensemble)"))
        form.addWidget(self.chart_skip_totals)
        self.chart_total_note = QLabel()
        self.chart_total_note.setWordWrap(True)
        form.addWidget(self.chart_total_note)
        self.chart_drop_total = QPushButton(tr("Retirer le total des séries"))
        form.addWidget(self.chart_drop_total)
        self.chart_skip_totals.toggled.connect(self.chart_edited)
        self.chart_click.toggled.connect(self.chart_edited)
        self.chart_drop_total.clicked.connect(self.drop_chart_totals)
        form.addStretch(1)
        self.chart_list.currentRowChanged.connect(self.load_chart)
        self.chart_add.clicked.connect(self.add_chart)
        self.chart_remove.clicked.connect(self.remove_chart)
        self.band_add.clicked.connect(self.add_band)
        self.band_remove.clicked.connect(self.remove_band)
        for edit in (self.chart_title, self.chart_unit, self.chart_source, self.chart_left_label,
                     self.chart_right_label):
            edit.textEdited.connect(self.chart_edited)
        for box in (self.chart_kind, self.chart_category, self.chart_indicator, self.chart_left,
                    self.chart_right, self.chart_format, self.chart_decimals, self.chart_x, self.chart_y,
                    self.chart_point, self.chart_date, self.chart_period):
            box.activated.connect(self.chart_edited)
        self.chart_percent.toggled.connect(self.chart_edited)
        self.chart_denom.activated.connect(self.chart_edited)
        self.chart_bins.valueChanged.connect(self.chart_edited)
        for box in (self.chart_split_a, self.chart_split_b, self.chart_left2, self.chart_right2,
                    self.chart_origin, self.chart_destination, self.chart_value):
            box.activated.connect(self.chart_edited)
        self.chart_split.activated.connect(self.chart_split_changed)
        self.chart_kind.activated.connect(lambda _i: self.load_chart(self.chart_list.currentRow()))
        self.chart_display.currentIndexChanged.connect(lambda _i: self.chart_edited())
        self.chart_dataset.activated.connect(self.chart_dataset_changed)
        self.chart_series.itemChanged.connect(self.chart_edited)
        self.chart_lines.itemChanged.connect(self.chart_edited)
        self.chart_bands.cellChanged.connect(self.chart_edited)
        return page

    def chart_sets(self, dataset: str | None = None,
                   kept=()) -> tuple[set[str], set[str], set[str], set[str]]:
        table, roles, _columns = self.data_of(dataset)
        numeric = set(wizard.numeric_fields(table, roles))
        categories = set(wizard.chart_categories(table, roles, kept=kept))
        indicators = {c.id for c in self.current_cards() if (c.dataset or None) == (dataset or None)}
        return numeric, categories, indicators | ({"n"} if not dataset else set()), \
            set(wizard.temporal_fields(table, roles))

    def chart_problem(self, options: dict) -> str:
        if self.table is None:
            return ""
        if self.data_of(options.get("dataset"))[0] is None:
            return tr("table complémentaire retirée ou pas encore lue")
        kept = (options.get("category"), options.get("split"))
        return chart_problem(options, *self.chart_sets(options.get("dataset"), kept))

    def charts_problem(self) -> str:
        for options in self.charts:
            problem = self.chart_problem(options)
            if problem:
                return tr("Graphique « {0} » : {1} (réglages du graphique).").format(
                           self.chart_label(options),
                           problem)
        return ""

    def chart_label(self, options: dict) -> str:
        cards = {c.id: c.label for c in self.current_cards()} | {"n": tr("Entités")}
        names = {} if options.get("dataset") else self.effective_labels()
        return default_title(options, cards.get(options.get("indicator")), names)

    def fill_charts(self, select: int = 0) -> None:
        if self.table is None:
            return
        self.chart_list.blockSignals(True)
        self.chart_list.clear()
        for options in self.charts:
            mark = "⚠ " if self.chart_problem(options) else ""
            self.chart_list.addItem(f"{mark}{self.chart_label(options)}")
        self.chart_list.blockSignals(False)
        self.chart_remove.setEnabled(bool(self.charts))
        self.chart_add.setEnabled(len(self.charts) < MAX_CHARTS)
        if self.charts:
            self.chart_list.setCurrentRow(min(select, len(self.charts) - 1))
        else:
            self.load_chart(-1)

    def _fill_combo(self, box: QComboBox, names: list[str], wanted: object, empty: str | None = None) -> None:
        box.clear()
        if empty is not None:
            box.addItem(empty, "")
        for name in names:
            box.addItem(self.display(name), name)
        box.setCurrentIndex(max(0, box.findData(wanted)))

    def load_chart(self, row: int) -> None:
        enabled = 0 <= row < len(self.charts) and self.table is not None
        widgets = (self.chart_title, self.chart_unit, self.chart_source, self.chart_left_label,
                   self.chart_right_label, self.chart_kind, self.chart_category, self.chart_indicator,
                   self.chart_left, self.chart_right, self.chart_format, self.chart_decimals,
                   self.chart_percent, self.chart_skip_totals, self.chart_click, self.chart_series,
                   self.chart_lines,
                   self.chart_bands,
                   self.band_add,
                   self.band_remove,
                   self.chart_dataset, self.chart_display, self.chart_x, self.chart_y, self.chart_point,
                   self.chart_date, self.chart_period, self.chart_denom, self.chart_bins,
                   self.chart_split, self.chart_split_a, self.chart_split_b, self.chart_left2,
                   self.chart_right2, self.chart_origin, self.chart_destination, self.chart_value)
        for widget in widgets:
            widget.setEnabled(enabled)
            widget.blockSignals(True)
        if enabled:
            o = self.charts[row]
            dataset = o.get("dataset")
            self.chart_dataset.clear()
            for key, name in self.datasets():
                self.chart_dataset.addItem(name, key or "")
            if dataset and self.chart_dataset.findData(dataset) < 0:
                self.chart_dataset.addItem(tr("(table retirée : {0})").format(dataset), dataset)
            self.chart_dataset.setCurrentIndex(max(0, self.chart_dataset.findData(dataset or "")))
            table, roles, _columns = self.data_of(dataset)
            if table is None:
                table, roles = self.table, {}
            numeric = wizard.numeric_fields(table, roles)
            self.chart_title.setText(o.get("title", ""))
            self.chart_unit.setText(o.get("unit", ""))
            self.chart_source.setText(o.get("source", ""))
            self.chart_left_label.setText(o.get("leftLabel", ""))
            self.chart_right_label.setText(o.get("rightLabel", ""))
            self.chart_kind.setCurrentIndex(max(0, self.chart_kind.findData(o.get("kind", "bar"))))
            chosen = wizard.chart_categories(table, roles, kept=(o.get("category"),))
            self._fill_combo(self.chart_category, chosen, o.get("category"),
                             {"box": tr("(aucune : une seule boîte)"),
                              "ternary": tr("(aucune couleur par catégorie)")}.get(o.get("kind")))
            every = [c.name for c in table.columns]
            self._fill_combo(self.chart_origin, every, o.get("origin"))
            self._fill_combo(self.chart_destination, every, o.get("destination") or (every[1:2] or [None])[0])
            self._fill_combo(self.chart_value, numeric, o.get("value"))
            compared = wizard.chart_categories(table, roles, kept=(o.get("split"),))
            self._fill_combo(self.chart_split, compared, o.get("split"),
                             tr("(pas de comparaison)"))
            self._fill_split_values(dataset, o.get("split"), o.get("splitValues") or [])
            self._fill_combo(self.chart_left2, numeric, o.get("left2"), tr("(aucun)"))
            self._fill_combo(self.chart_right2, numeric, o.get("right2"), tr("(aucun)"))
            self._fill_combo(self.chart_denom, numeric, o.get("denominator"), tr("(aucun)"))
            self.chart_bins.setValue(o.get("bins", DEFAULT_BINS))
            self.chart_indicator.clear()
            for card in self.current_cards():
                if (card.dataset or None) == (dataset or None):
                    self.chart_indicator.addItem(card.label, card.id)
            if not dataset and self.chart_indicator.findData("n") < 0:
                self.chart_indicator.addItem(tr("Nombre d'entités"), "n")
            self.chart_indicator.setCurrentIndex(max(0, self.chart_indicator.findData(o.get("indicator"))))
            self._fill_combo(self.chart_x, numeric, o.get("x"))
            self._fill_combo(self.chart_y, numeric, o.get("y") or (numeric[1:2] or [None])[0])
            self._fill_combo(self.chart_point, [c.name for c in table.columns], o.get("label"), tr(
                                        "(numéro)"))
            self._fill_combo(self.chart_date, wizard.temporal_fields(table, roles), o.get("date"))
            self.chart_period.setCurrentIndex(max(0, self.chart_period.findData(o.get("period", "year"))))
            self._fill_combo(self.chart_left, numeric, o.get("left"))
            self._fill_combo(self.chart_right, numeric, o.get("right"))
            self.chart_format.setCurrentIndex(1 if o.get("bands") else 0)
            self.chart_decimals.setCurrentIndex(max(0, self.chart_decimals.findData(o.get("decimals"))))
            self.chart_percent.setChecked(bool(o.get("percent")))
            self.chart_skip_totals.setChecked(bool(o.get("skipTotals")))
            self.chart_click.setChecked(o.get("click", True))
            self.fill_displays(o.get("kind") or "bar", o.get("display", "bars"))
            chosen = [s.get("field") for s in o.get("series", [])]
            self.chart_series.clear()
            for name in numeric:
                item = QListWidgetItem(self.display(name))
                item.setData(Qt.ItemDataRole.UserRole, name)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if name in chosen else Qt.CheckState.Unchecked)
                self.chart_series.addItem(item)
            self.chart_bands.setRowCount(0)
            for band in o.get("bands", []):
                self._add_band_row(band.get("label", ""), band.get("left"), band.get("right"))
            self.fill_chart_lines(o)
        for widget in widgets:
            widget.blockSignals(False)
        self.show_chart_kind()
        self.show_chart_status()

    def _fill_split_values(self, dataset: str | None, name: str | None, chosen: list) -> None:
        columns = self.data_of(dataset)[2] or {}
        values = sorted({str(v) for v in columns.get(name, []) if v is not None}) if name else []
        values = values[:wizard.MAX_CATEGORIES]
        for k, box in enumerate((self.chart_split_a, self.chart_split_b)):
            box.clear()
            for value in values:
                box.addItem(value, value)
            wanted = box.findData(chosen[k]) if len(chosen) > k else -1
            box.setCurrentIndex(wanted if wanted >= 0 else min(k, len(values) - 1))

    def chart_split_changed(self, *_args) -> None:
        self._fill_split_values(self.chart_dataset.currentData() or None,
                                self.chart_split.currentData() or None, [])
        self.chart_edited()

    def line_fields(self, options: dict) -> list[str]:
        """Champs dont les valeurs sont les lignes du graphique (catégorie, ou origine et destination)."""
        kind = options.get("kind") or "bar"
        if kind not in EXCLUDABLE or options.get("bands"):
            return []
        keys = ("origin", "destination") if kind in FLOWS else ("category",)
        return [options[k] for k in keys if options.get(k)]

    def line_values(self, options: dict) -> list[str]:
        columns = self.data_of(options.get("dataset"))[2] or {}
        values = dict.fromkeys(row_label(v) for name in self.line_fields(options)
                               for v in columns.get(name, []))
        return list(values) if len(values) <= MAX_EXCLUDED else []

    def lines_key(self, options: dict) -> str:
        return "\x1f".join([options.get("dataset") or "", *self.line_fields(options)])

    def fill_chart_lines(self, options: dict) -> None:
        excluded = set(options.get("exclude") or ())
        blocked = self.chart_lines.blockSignals(True)
        self.chart_lines.clear()
        for value in self.line_values(options):
            item = QListWidgetItem(value)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked if value in excluded else Qt.CheckState.Checked)
            self.chart_lines.addItem(item)
        self.chart_lines.setProperty("key", self.lines_key(options))
        self.chart_lines.blockSignals(blocked)

    def excluded_lines(self, options: dict) -> list[str]:
        """Lignes décochées ; celles d'une autre catégorie ne sont pas reportées."""
        row = self.chart_list.currentRow()
        before = self.charts[row] if 0 <= row < len(self.charts) else {}
        if not self.line_fields(options) or self.lines_key(options) != self.lines_key(before):
            return []
        items = [self.chart_lines.item(i) for i in range(self.chart_lines.count())]
        if not items:                                        # trop de valeurs pour être listées
            return before.get("exclude", [])
        return [i.text() for i in items if i.checkState() == Qt.CheckState.Unchecked]

    def _add_band_row(self, label: str, left: object, right: object) -> None:
        table, roles, _columns = self.data_of(self.chart_dataset.currentData() or None)
        numeric = wizard.numeric_fields(table, roles) if table is not None else []
        row = self.chart_bands.rowCount()
        self.chart_bands.insertRow(row)
        self.chart_bands.setItem(row, 0, QTableWidgetItem(label))
        for column, wanted in ((1, left), (2, right)):
            box = _combo()
            self._fill_combo(box, numeric, wanted)
            box.activated.connect(self.chart_edited)
            self.chart_bands.setCellWidget(row, column, box)

    def add_band(self) -> None:
        if self.chart_bands.rowCount() >= MAX_BANDS:
            return
        self.chart_bands.blockSignals(True)
        self._add_band_row(tr("Classe {0}").format(self.chart_bands.rowCount() + 1), None, None)
        self.chart_bands.blockSignals(False)
        self.chart_edited()

    def remove_band(self) -> None:
        row = self.chart_bands.currentRow()
        if row < 0:
            row = self.chart_bands.rowCount() - 1
        if row >= 0:
            self.chart_bands.removeRow(row)
            self.chart_edited()

    def show_chart_kind(self) -> None:
        kind = self.chart_kind.currentData()
        wide = kind == "pyramid" and self.chart_format.currentData() == "wide"
        shown = {
            "format": kind == "pyramid",
            "category": kind in ("bar", "stacked", "grouped", "box", "ternary")
            or (kind == "pyramid" and not wide),
            "denominator": kind in (*DISTRIBUTIONS, "lorenz"), "bins": kind == "histogram",
            "origin": kind in FLOWS, "destination": kind in FLOWS, "value": kind in FLOWS,
            "split": kind == "pyramid",
            "splitA": kind == "pyramid" and bool(self.chart_split.currentData()),
            "splitB": kind == "pyramid" and bool(self.chart_split.currentData()),
            "left2": kind == "pyramid" and not wide and not self.chart_split.currentData(),
            "right2": kind == "pyramid" and not wide and not self.chart_split.currentData(),
            "exclude": kind in EXCLUDABLE and not wide and self.chart_lines.count() > 1,
            "indicator": kind in ("bar", "time"),
            "x": kind in ("scatter", "lorenz", "rank", *DISTRIBUTIONS), "y": kind == "scatter",
            "label": kind in ("scatter", "box", "ternary", "rank"),
            "date": kind == "time", "period": kind == "time",
            "display": kind not in OWN_DRAWING,
            "series": kind in ("fields", "stacked", "grouped", "ternary"),
            "left": kind == "pyramid" and not wide, "right": kind == "pyramid" and not wide,
            "bands": wide, "bandbuttons": wide,
            "leftLabel": kind == "pyramid", "rightLabel": kind == "pyramid",
            "percent": kind not in ("bar", "scatter", "box", "ternary", "lorenz", "rank", *FLOWS),
            "unit": kind not in ("bar", "time", "ternary", "lorenz"),
            "decimals": kind not in ("bar", "time"),
        }
        if self.chart_display.count() != sum(kind in k for k in DISPLAY_KINDS.values()):
            self.fill_displays(kind, self.chart_display.currentData())
        for key, holder in self.chart_rows.items():
            holder.setVisible(shown.get(key, True))
        self.chart_click.setVisible(kind in CLICKABLE and not wide)

    def chart_from_form(self) -> dict:
        kind = self.chart_kind.currentData()
        o: dict = {"kind": kind, "dataset": self.chart_dataset.currentData() or None}
        if self.chart_title.text().strip():
            o["title"] = self.chart_title.text().strip()
        if kind == "bar":
            o["category"] = self.chart_category.currentData()
            o["indicator"] = self.chart_indicator.currentData()
        elif kind == "scatter":
            o.update(x=self.chart_x.currentData(), y=self.chart_y.currentData(),
                     label=self.chart_point.currentData() or None)
        elif kind in FLOWS:
            o.update(origin=self.chart_origin.currentData(),
                     destination=self.chart_destination.currentData(), value=self.chart_value.currentData())
        elif kind == "ternary":
            items = [self.chart_series.item(i) for i in range(self.chart_series.count())]
            o["series"] = [{"label": self.display(i.data(Qt.ItemDataRole.UserRole)).split(" [")[0],
                            "field": i.data(Qt.ItemDataRole.UserRole)}
                           for i in items if i.checkState() == Qt.CheckState.Checked]
            o.update(category=self.chart_category.currentData() or None,
                     label=self.chart_point.currentData() or None)
        elif kind == "lorenz":
            o.update(x=self.chart_x.currentData(), denominator=self.chart_denom.currentData() or None)
        elif kind == "rank":
            o.update(x=self.chart_x.currentData(), label=self.chart_point.currentData() or None)
        elif kind in DISTRIBUTIONS:
            o.update(x=self.chart_x.currentData(), denominator=self.chart_denom.currentData() or None)
            if kind == "histogram":
                o["bins"] = self.chart_bins.value()
            else:
                o.update(category=self.chart_category.currentData() or None,
                         label=self.chart_point.currentData() or None)
        elif kind == "time":
            o.update(date=self.chart_date.currentData(), period=self.chart_period.currentData(),
                     indicator=self.chart_indicator.currentData())
        elif kind in ("fields", "stacked", "grouped"):
            if kind != "fields":
                o["category"] = self.chart_category.currentData()
            items = [self.chart_series.item(i) for i in range(self.chart_series.count())]
            o["series"] = [{"label": self.display(i.data(Qt.ItemDataRole.UserRole)).split(" [")[0],
                            "field": i.data(Qt.ItemDataRole.UserRole)}
                           for i in items if i.checkState() == Qt.CheckState.Checked]
        else:
            if self.chart_format.currentData() == "wide":
                o["bands"] = []
                for row in range(self.chart_bands.rowCount()):
                    label = self.chart_bands.item(row, 0)
                    o["bands"].append({
                        "label": (label.text() if label else "").strip(),
                        "left": self.chart_bands.cellWidget(row, 1).currentData(),
                        "right": self.chart_bands.cellWidget(row, 2).currentData()})
            else:
                o["category"] = self.chart_category.currentData()
                o["left"] = self.chart_left.currentData()
                o["right"] = self.chart_right.currentData()
            split = self.chart_split.currentData()
            if split:
                o.update(split=split, splitValues=[self.chart_split_a.currentData(),
                                                   self.chart_split_b.currentData()])
            elif self.chart_format.currentData() != "wide" and self.chart_left2.currentData():
                o.update(left2=self.chart_left2.currentData(), right2=self.chart_right2.currentData())
            for key, edit in (("leftLabel", self.chart_left_label), ("rightLabel", self.chart_right_label)):
                if edit.text().strip():
                    o[key] = edit.text().strip()
        if kind == "time" and self.chart_percent.isChecked():
            o["percent"] = True
        if kind not in ("bar", "time"):
            if self.chart_percent.isChecked() and kind not in ("scatter", "box", "ternary", "lorenz",
                                                              "rank", *FLOWS):
                o["percent"] = True
            if self.chart_unit.text().strip():
                o["unit"] = self.chart_unit.text().strip()
            if self.chart_decimals.currentData() is not None:
                o["decimals"] = self.chart_decimals.currentData()
        if self.chart_source.text().strip():
            o["source"] = self.chart_source.text().strip()
        display = self.chart_display.currentData()
        if display and display != "bars" and kind in DISPLAY_KINDS[display]:
            o["display"] = display
        if self.chart_skip_totals.isChecked():
            o["skipTotals"] = True
        if not self.chart_click.isChecked() and kind in CLICKABLE:
            o["click"] = False
        excluded = self.excluded_lines(o)
        if excluded:
            o["exclude"] = excluded
        return {k: v for k, v in o.items() if v not in (None, "")}

    def fill_displays(self, kind: str, wanted: str | None) -> None:
        self.chart_display.blockSignals(True)
        self.chart_display.clear()
        for key, label in DISPLAYS.items():
            if kind in DISPLAY_KINDS[key]:
                self.chart_display.addItem(label, key)
        self.chart_display.setCurrentIndex(max(0, self.chart_display.findData(wanted)))
        self.chart_display.blockSignals(False)

    def chart_edited(self, *_args) -> None:
        row = self.chart_list.currentRow()
        if not 0 <= row < len(self.charts):
            return
        self.charts[row] = self.chart_from_form()
        if self.chart_lines.property("key") != self.lines_key(self.charts[row]):
            self.fill_chart_lines(self.charts[row])
        mark = "⚠ " if self.chart_problem(self.charts[row]) else ""
        self.chart_list.item(row).setText(f"{mark}{self.chart_label(self.charts[row])}")
        self.show_chart_kind()
        self.show_chart_status()
        self.update_buttons()

    def show_chart_status(self) -> None:
        self.show_chart_totals()
        row = self.chart_list.currentRow()
        if not 0 <= row < len(self.charts) or self.table is None:
            self.chart_status.setText("" if self.charts else tr("Aucun graphique : « Ajouter un "
                                                                "graphique »."))
            return
        options = self.charts[row]
        problem = self.chart_problem(options)
        if problem:
            self.chart_status.setText(tr("<b>À corriger</b> : {0}.").format(problem))
            return
        if options.get("kind") == "scatter":
            data = compute_chart(options, self.data_of(options.get("dataset"))[2])
            self.chart_status.setText(" ".join([tr("{0} point(s) : une entité par point, si ses deux "
                                                   "valeurs sont présentes.").format(
                                                    len(data.values)), *data.warnings]))
            return
        if options.get("kind") == "time":
            self.chart_status.setText(tr("Une valeur par période, dans l'ordre du temps, dessinée en "
                                         "courbe ; les entités sans date sont écartées."))
            return
        if options.get("kind") in ("ternary", "lorenz", "rank", *FLOWS):
            data = compute_chart(options, self.data_of(options.get("dataset"))[2])
            text = data.note or tr("{0} point(s).").format(len(data.values))
            self.chart_status.setText(" ".join([text, *data.warnings]))
            return
        if options.get("kind") in DISTRIBUTIONS:
            data = compute_chart(options, self.data_of(options.get("dataset"))[2])
            if options["kind"] == "histogram":
                text = (tr("{0:.0f} valeur(s) en {1} classes de même largeur ; l'axe reste fixe quand "
                           "on filtre.").format(
                            sum(row[0] or 0 for row in data.values),
                            len(data.categories)))
                if options.get("percent"):
                    text = tr("Part des entités dans chacune des {0} classes (%).").format(
                               len(data.categories))
            else:
                extremes = sum(len(x) for x in data.outliers)
                text = (tr("{0} boîte(s), {1} valeur(s) extrême(s) au-delà de 1,5 écart "
                           "interquartile.").format(
                            len(data.categories),
                            extremes))
            self.chart_status.setText(" ".join([text, *data.warnings]))
            return
        if options.get("kind", "bar") == "bar":
            self.chart_status.setText(tr("Barres triées de la plus grande à la plus petite (15 au plus)."))
            return
        data = compute_chart(options, self.data_of(options.get("dataset"))[2])
        lines = [tr("{0} catégorie(s) × {1} série(s).").format(
                     len(data.categories),
                     len(data.series))]
        if any(v is None for row_values in data.values for v in row_values):
            lines.append(tr("Certaines valeurs sont absentes (cellules vides)."))
        lines += data.warnings
        self.chart_status.setText(" ".join(lines))

    def chart_dataset_changed(self, *_args) -> None:
        self.chart_edited()
        self.load_chart(self.chart_list.currentRow())

    def add_chart(self) -> None:
        if self.table is None or len(self.charts) >= MAX_CHARTS:
            return
        self.charts.append(self.default_chart())
        self.fill_charts(len(self.charts) - 1)
        self.update_buttons()

    def remove_chart(self) -> None:
        row = self.chart_list.currentRow()
        if 0 <= row < len(self.charts):
            del self.charts[row]
            self.fill_charts(row)
            self.update_buttons()

    # ---- page 4 : export
    def _page_layout(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel(tr("Aucun élément choisi : ces réglages valent pour tout le dashboard. Dans "
                          "l'aperçu, déplacez et redimensionnez les tuiles ; « Mode consultation » "
                          "essaie carte et filtres."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.layout_canvas = LayoutCanvas()          # placé au centre de l'écran de travail
        self.layout_canvas.changed.connect(self.frames_changed)
        self.dashboard_layout = layout
        return page

    def refresh_layout(self) -> None:
        """Reconstruit l'aperçu natif à partir des choix des autres sections."""
        self.rendered = self.current_state()
        selected = self.selected_cids()
        self.refreshing = True
        try:
            self.draw_layout()
            if self.pages.currentIndex() != LAYOUT:
                self.select_tiles(selected)
        finally:
            self.refreshing = False
        self.layout_canvas.show_props()
        self.sync_structure()

    def draw_layout(self) -> None:
        # un rôle seulement à confirmer : l'aperçu reste entier, avec le message ; l'export attend
        variable = self.variable_box.currentData()
        waiting = self.table is not None and variable and self.map_problem() == self.confirmation_problem(
                      variable)
        if self.table is None or (self.map_problem() and not waiting):
            self.layout_canvas.set_content(None)
            problem = self.map_problem() or tr("Lisez d'abord les données.")
            if self.reading or any(e["table"] is None for e in self.extra):
                problem = tr("Lecture des données…")
            self.layout_canvas.status.setText(problem)
            return
        try:
            dashboard = self.build()
        except (*FAILURES, ValueError) as error:
            log_failure("aperçu", error)
            self.layout_canvas.set_content(None)
            self.layout_canvas.status.setText(tr("Aperçu impossible : {0}").format(error))
            return
        # la variable au rôle non confirmé n'est pas dessinée : la tuile de la carte dit pourquoi
        def other_maps(current: Dashboard) -> tuple[None, dict]:
            return None, self.map_blocks(current)[1]

        remap = other_maps if waiting else self.map_blocks
        block, others, note = None, {}, ""
        if dashboard.map is not None:
            try:
                block, others = remap(dashboard)
            except (ExportError, ClassificationError, StyleError, KeyError) as error:
                log_failure("carte de l'aperçu", error, "warning")
                note = tr(" Carte non dessinée : {0}").format(error)
        tables = {e["id"]: e["columns"] for e in self.extra if e["columns"] is not None}
        shapes = self.shapes if self.shapes_layer == self.layer.id() else None
        self.preview_block = block
        if shapes is not None:
            shapes = self.preview_shapes(block)
        suggestions = {None: self.field_suggestions(None)}
        suggestions.update({e["id"]: self.field_suggestions(e["id"]) for e in self.extra
                            if e["columns"] is not None})
        self.layout_canvas.set_content(Content(dashboard, self.columns, tables, block, shapes, others,
                                               remap, suggestions, self.overlay_shapes(),
                                               tr("Confirmez le rôle de « {0} » pour dessiner la carte.")
                                               .format(variable) if waiting else ""))
        if note:
            self.layout_canvas.status.setText(self.layout_canvas.status.text() + note)
        if dashboard.map is not None and shapes is None:
            self.read_shapes()
        if waiting:
            self.layout_canvas.status.setText(self.confirmation_problem(variable))
        self.layout_canvas.fit()

    def map_blocks(self, dashboard: Dashboard) -> tuple[dict | None, dict]:
        """Carte principale et cartes supplémentaires de l'aperçu, calculées comme à l'export."""
        if dashboard.map is None:
            return None, {}
        style = read_layer_style(self.layer) if dashboard.map.template == wizard.QGIS_STYLE else None
        results = classify_maps(dashboard, self.columns, style)
        block = map_block(dashboard, self.columns, results.get(MAIN_MAP), style, results)
        return block, extra_map_blocks(dashboard, self.columns, block, results, style)

    def preview_shapes(self, block: dict | None) -> list:
        """Formes dessinées par la mise en page : déformées comme à l'export pour les anamorphoses."""
        if not block or block["template"] not in CARTOGRAM_TEMPLATES:
            return self.shapes
        if len(self.shapes) > MAX_PREVIEW_DISTORTED:    # calcul trop long pour l'éditeur
            self.layout_canvas.status.setText(tr("Aperçu sans déformation (trop d'entités) : "
                                                 "l'anamorphose est calculée à l'export."))
            return self.shapes
        key = (self.shapes_layer, block["template"], tuple(block["sizeValues"]))
        if self.distorted is None or self.distorted[0] != key:
            try:
                entities, _notes = distort(block["template"], [entity_of(g) for g in self.geometries],
                                           block["sizeValues"])
            except CartogramError as error:
                self.layout_canvas.status.setText(tr("Anamorphose impossible : {0}").format(error))
                return self.shapes
            self.distorted = key, [path_of(e) for e in entities]
        return self.distorted[1]

    def read_shapes(self) -> None:
        if self.shapes_task is not None:
            return
        layer = self.layer
        self.shapes_task = ReadShapesTask(
            layer,
            on_done=lambda g: self._if_layer_alive(layer, self.shapes_read, g, self.shapes_failed),
            on_error=self.shapes_failed,
        )
        QgsApplication.taskManager().addTask(self.shapes_task)

    def shapes_read(self, layer: QgsVectorLayer, geometries: list) -> None:
        self.shapes_task = None
        if self.layer is None or layer.id() != self.layer.id():
            return
        if len(geometries) != len(next(iter(self.columns.values()), [])):
            self.shapes_failed(tr("nombre de géométries différent du nombre de lignes lues"))
            return
        self.shapes, self.shapes_layer = [shape_of(g) for g in geometries], layer.id()
        self.geometries, self.distorted = geometries, None
        self.layout_canvas.set_shapes(self.preview_shapes(self.preview_block))

    def shapes_failed(self, message: str) -> None:
        self.shapes_task = None
        self.layout_canvas.status.setText(tr("Géométries non lues : {0}").format(message))

    def frames_changed(self) -> None:
        self.layout_frames = {pid: dict(frames) for pid, frames in self.layout_canvas.frames.items()}
        home = (wizard.ABOUT_TEXT, wizard.ABOUT_FACTS)
        self.decor = [d for d in self.layout_canvas.decor() if d["id"] not in home]
        self.tabs = self.layout_canvas.tabs() or None
        self.unplaced = {c.id for c in self.layout_canvas.unplaced()}
        self.rendered = self.current_state()     # l'aperçu vient de le montrer : ne pas le reconstruire
        self.update_sidebar()

    def _page_export(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(tr("Dossier de destination (vide ou à créer). Rien n'est écrasé.")))
        row = QHBoxLayout()
        self.folder_edit = QLineEdit()
        browse = QPushButton(tr("Parcourir…"))
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)
        layout.addWidget(QLabel(tr("Page « Sources » du dashboard : une mention par ligne (producteur, "
                                   "date, adresse…).")))
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(70)
        layout.addWidget(self.notes_edit)
        layout.addWidget(QLabel(tr("Lister aussi les valeurs distinctes d'un champ de citation (ce "
                                   "champ n'est pas diffusé) :")))
        self.citation_box = QComboBox()
        layout.addWidget(self.citation_box)
        self.plan_label = QLabel()
        self.plan_label.setWordWrap(True)
        layout.addWidget(self.plan_label)
        self.replace_box = QCheckBox(tr("Remplacer l'export précédent contenu dans ce dossier"))
        self.replace_box.setVisible(False)
        layout.addWidget(self.replace_box)
        self.folder_edit.textChanged.connect(self.folder_changed)
        self.zip_box = QCheckBox(tr("Créer aussi une copie ZIP"))
        layout.addWidget(self.zip_box)
        self.series_box = QComboBox()
        self.series_box.addItem(tr("(un seul dashboard)"), "")
        self.series_box.setToolTip(tr("Un dossier complet par valeur du champ choisi (par département, par "
                                      "région…), et une page qui les liste."))
        self.series_row = self._row(tr("Générer en série : un dashboard par"), self.series_box)
        layout.addWidget(self.series_row)
        self.series_label = QLabel()
        self.series_label.setWordWrap(True)
        self.series_label.setVisible(False)
        layout.addWidget(self.series_label)
        self.series_box.activated.connect(self.series_chosen)
        self.print_size, self.print_orientation = QComboBox(), QComboBox()
        for key, label in PRINT_SIZES.items():
            self.print_size.addItem(label, key)
        for key, label in PRINT_ORIENTATIONS.items():
            self.print_orientation.addItem(label, key)
        sizes = QWidget()
        print_row = QHBoxLayout(sizes)
        print_row.setContentsMargins(0, 0, 0, 0)
        print_row.addWidget(self.print_size)
        print_row.addWidget(self.print_orientation)
        print_row.addStretch(1)
        self.print_row = self._row(tr("Impression (bouton « Imprimer » du dashboard) : format et "
                                      "orientation"),
                                   sizes)
        self.export_button = QPushButton(tr("Exporter"))
        self.save_button = QPushButton(tr("Enregistrer dans le projet sans exporter"))
        self.open_button = QPushButton(tr("Ouvrir dans le navigateur"))
        self.open_button.setEnabled(False)
        layout.addWidget(self.export_button)
        layout.addWidget(self.open_button)
        layout.addWidget(self.save_button)
        self.workspace_save_button = QPushButton(tr("Enregistrer le dossier de travail…"))
        self.workspace_save_button.setToolTip(tr("Données complètes et configuration, pour rouvrir ce "
                                                 "dashboard et le modifier. Ne pas publier."))
        layout.addWidget(self.workspace_save_button)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label, 1)
        browse.clicked.connect(self.browse)
        self.export_button.clicked.connect(self.export)
        self.cancel_button.clicked.connect(self.cancel_export)
        self.save_button.clicked.connect(self.save_project)
        self.workspace_save_button.clicked.connect(lambda: self.save_workspace())
        self.open_button.clicked.connect(self.open_export)
        return page

    def fill_citation_choices(self) -> None:
        self.citation_box.clear()
        self.citation_box.addItem(tr("(aucun)"), "")
        for column in self.table.columns:
            self.citation_box.addItem(self.display(column.name), column.name)

    def reset_tabs(self, *_args) -> None:
        """Nouveau préréglage choisi : les onglets définis à la main sont remplacés."""
        self.tabs, self.unplaced = None, set()

    def layout_changed(self) -> None:
        for holder in self.page_title_rows.values():
            holder.setVisible(False)          # les onglets se renomment dans la structure

    def page_titles(self) -> dict[str, str]:
        return {k: e.text().strip() for k, e in self.page_title_edits.items() if e.text().strip()}

    def source_notes(self) -> list[str]:
        lines = [line.strip() for line in self.notes_edit.toPlainText().splitlines()]
        return [line for line in lines if line][:MAX_NOTES]

    def build(self) -> Dashboard:
        dashboard = wizard.build_dashboard(
            self.title_edit.text() or self.layer.name(), self.layer.name(), self.table, self.roles,
            self.confirmed, self.current_choice(), filter_fields=self.checked_filters(),
            charts=[dict(c) for c in self.charts], cleaning=self.effective_cleaning(),
            layout=self.layout_box.currentData(), page_titles=self.page_titles(),
            cards=self.current_cards(), labels=self.effective_labels(), units=self.effective_units(),
            years=self.user_years)
        if self.table_columns:                  # colonnes reprises, plus les champs de la carte choisie
            for component in dashboard.components:
                if component.id == "table":
                    component.options["fields"] = list(dict.fromkeys(
                        [*self.table_columns, *component.options["fields"]]))
        dashboard.sources[0].notes = self.source_notes()
        dashboard.sources[0].citation_field = self.citation_box.currentData() or None
        dashboard.sources += [Source(e["id"], e["name"], join_field=e["join_field"], join_to=e["join_to"],
                                     notes=list(e.get("notes", [])))
                              for e in self.extra]
        pages = {p.id: p for p in dashboard.pages}
        for item in self.decor:
            if item["type"] == "map" and (dashboard.map is None or any(
                    item["options"].get(k) and item["options"][k] not in self.columns
                    for k in ("field", "denominator"))):
                continue                      # plus de carte principale, ou champ disparu
            page = pages.get(item["page"]) or dashboard.pages[0]
            dashboard.components.append(Component(item["id"], item["type"], dict(item["options"])))
            page.components.append(item["id"])
        wizard.add_about(dashboard, self.about_edit.toPlainText(),
                         self.about_title_edit.text().strip() or wizard.ABOUT_TITLE,
                         self.about_facts_edit.toPlainText())
        printing = {"size": self.print_size.currentData(),
                    "orientation": self.print_orientation.currentData()}
        if printing != {"size": "A4", "orientation": "portrait"}:
            dashboard.metadata["print"] = printing
        if dashboard.map is not None:
            dashboard.overlays = self.overlay_specs()
        dashboard.hierarchy = self.hierarchy_spec() if not self.hierarchy_problem() else None
        dashboard.computed = list(self.computed)
        header = self.header_settings()
        if header:
            dashboard.metadata["header"] = header
        if self.tabs:
            self.apply_tabs(dashboard)
        for page in dashboard.pages:
            saved = self.layout_frames.get(page.id)
            if saved is not None or page.id != wizard.ABOUT_PAGE:
                page.frames = {c: f for c, f in (saved or {}).items() if c in page.components}
        return dashboard

    def apply_tabs(self, dashboard: Dashboard) -> None:
        """Onglets choisis dans la section Mise en page ; un élément nouveau va dans le premier onglet."""
        ids = [c.id for c in dashboard.components if c.id != "filter"]     # « filter » : en-tête
        pages = [Page(t["id"], t["title"], [c for c in t["components"] if c in ids]) for t in self.tabs]
        placed = {c for p in pages for c in p.components}
        for cid in ids:
            if cid in placed or cid in self.unplaced:
                continue
            about = cid in (wizard.ABOUT_TEXT, wizard.ABOUT_FACTS)
            if about and not any(p.id == wizard.ABOUT_PAGE for p in pages):
                title = self.about_title_edit.text().strip() or wizard.ABOUT_TITLE
                pages.insert(0, Page(wizard.ABOUT_PAGE, title, [cid]))
            elif about:
                next(p for p in pages if p.id == wizard.ABOUT_PAGE).components.append(cid)
            elif cid == "sources" and any(p.id == "sources" for p in pages):
                next(p for p in pages if p.id == "sources").components.append(cid)
            else:
                pages[0].components.append(cid)
        typed = self.about_title_edit.text().strip()
        for page in pages:
            if page.id == wizard.ABOUT_PAGE and typed:
                page.title = typed
        dashboard.pages = pages

    def extra_layers(self) -> dict:
        return {e["id"]: e["layer"] for e in self.extra}

    def fill_series_choices(self) -> None:
        """Champs qui découpent la couche en quelques groupes (ni mesures, ni valeurs toutes différentes)."""
        chosen = self.series_box.currentData()
        self.series_box.clear()
        self.series_box.addItem(tr("(un seul dashboard)"), "")
        if self.table is not None and not self.hierarchy_spec():
            size = len(next(iter(self.columns.values()), []))
            for column in self.table.columns:
                if (column.name not in self.computed_added
                        and self.roles.get(column.name) not in (Role.COUNT, Role.MEASURE, Role.RATE)
                        and 1 < column.distinct <= MAX_SERIES and column.distinct < size):
                    self.series_box.addItem(self.display(column.name), column.name)
        self.series_box.setCurrentIndex(max(0, self.series_box.findData(chosen)))
        self.series_row.setVisible(self.series_box.count() > 1)
        self.series_chosen()

    def series_chosen(self, *_args) -> None:
        field = self.series_box.currentData()
        self.series_label.setVisible(bool(field))
        if field:
            count = len({v for v in self.raw_columns.get(field, []) if v not in (None, "")})
            self.series_label.setText(tr("{0} dashboards seront créés, un sous-dossier chacun, avec une page "
                                         "index.html qui les liste.").format(count))

    def show_plan(self) -> None:
        """Avant l'export : ce qui sera diffusé et ce qui restera sur le poste."""
        self.fill_series_choices()
        try:
            plan = plan_export(self.build(), self.columns, self.layer.featureCount())
        except FAILURES as error:
            self.plan_label.setText(tr("Plan impossible : {0}").format(error))
            return
        kept = ", ".join(plan.not_shared) or tr("aucun")
        dashboard = self.build()
        extra = "".join(
            tr("<br><b>Table « {0} »</b> : {1} (seuls ces champs sont diffusés).").format(
                e['name'],
                ', '.join(required_fields(dashboard, e['id'])) or tr("aucun champ"))
            for e in self.extra)
        self.plan_label.setText(
            tr("<b>Champs diffusés ({0})</b> : {1}.{2}<br><b>Restent sur ce poste</b> : {3}.<br>Volume "
               "des attributs : {4:.2f} Mo (les géométries s'ajoutent à l'export).").format(
                len(plan.fields),
                ', '.join(plan.fields),
                extra,
                kept,
                plan.attribute_bytes / 1e6))
        problem = self.map_problem()
        if problem:
            self.plan_label.setText(tr("<b>À corriger avant l'export</b> : {0}<br>").format(problem)
                                    + self.plan_label.text())

    def folder_changed(self, text: str) -> None:
        """La case de remplacement n'apparaît que pour un dossier contenant un export, et rien d'autre."""
        previous = bool(text.strip()) and (is_previous_export(Path(text.strip()))
                                           or bool(previous_series(Path(text.strip()))))
        self.replace_box.setVisible(previous)
        if not previous:
            self.replace_box.setChecked(False)

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Dossier de destination"))
        if folder:
            self.folder_edit.setText(folder)

    def export(self) -> None:
        problem = self.map_problem() if self.table is not None else ""
        if problem:                      # « Exporter… » mène ici même quand la section est grisée
            self.result_label.setText(tr("Export impossible : {0}").format(problem))
            self.reveal_result()
            return
        self.start(self.folder_edit.text().strip(), self.zip_box.isChecked(), preview=False)

    def preview(self) -> None:
        """Exporte dans un dossier temporaire et l'ouvre dans le navigateur : voir avant de décider."""
        if self.export_task is not None:
            return
        problem = self.map_problem()
        if problem:
            self.status_label.setText(problem)
            return
        self.drop_previews()
        folder = Path(tempfile.mkdtemp(prefix="geodashboard-apercu-"))
        self.preview_dirs.append(folder)
        self.start(str(folder / "apercu"), False, preview=True)

    def drop_previews(self) -> None:
        for folder in self.preview_dirs:
            shutil.rmtree(folder, ignore_errors=True)
        self.preview_dirs = []

    def start(self, target: str, make_zip: bool, *, preview: bool) -> None:
        if self.export_task is not None:
            return
        self.export_mode = "preview" if preview else "export"
        self.message_label = self.status_label if preview else self.result_label
        if not preview:
            self.exported = None
            self.open_button.setEnabled(False)
        if not target:
            self.message_label.setText(tr("Indiquez un dossier de destination."))
            return
        series = "" if preview else self.series_box.currentData()
        try:
            self.export_dashboard_built = self.build()
            if series:
                self.export_mode = "series"
                self.run_task(SeriesTask(
                    SeriesJob(self.export_dashboard_built, self.layer, series, target, make_zip=make_zip,
                              tables=self.extra_layers(), overlays=self.overlay_map(),
                              replace_previous=self.replace_box.isChecked(), project=self.project),
                    on_done=self.series_done, on_error=self.export_failed, on_cancel=self.export_cancelled),
                    tr("Série en cours… la couche n'est pas modifiée."))
                return
            job = ExportJob(self.export_dashboard_built, self.layer, target, make_zip=make_zip,
                            project=self.project, related=self.related_opened,
                            tables=self.extra_layers(), overlays=self.overlay_map(),
                            levels=self.level_layers(),
                            replace=not preview and self.replace_box.isChecked())
        except FAILURES as error:
            self.message_label.setText(tr("{0} impossible : {1}").format(
                                           tr("Aperçu") if preview else tr("Export"),
                                           in_words(error)))
            return
        self.run_task(ExportTask(job, on_done=self.export_done, on_error=self.export_failed,
                                 on_cancel=self.export_cancelled),
                      tr("Préparation de l'aperçu…") if preview
                      else tr("Export en cours… la couche n'est pas modifiée."))

    def run_task(self, task, message: str) -> None:
        self.export_task = task
        task.progressChanged.connect(lambda value: self.progress.setValue(int(value)))
        self.set_exporting(True)
        self.message_label.setText(message)
        QgsApplication.taskManager().addTask(task)

    def series_done(self, report) -> None:
        self.set_exporting(False)
        try:
            project_store.save_to_project(self.export_dashboard_built, self.project)
            self.saved_state = self.current_state()
        except FAILURES as error:
            self.status_label.setText(tr("Enregistrement impossible : {0}").format(in_words(error)))
        notes = "".join(f"<br>• {w}" for w in report.warnings[:20])
        self.result_label.setText(
            tr("{0} dashboards créés dans {1}.").format(len(report.folders), report.target) + notes
            + (tr("<br>Copie ZIP : {0}").format(report.zip_path) if report.zip_path else ""))
        self.exported = report.target
        self.open_button.setEnabled(True)
        self.folder_changed(self.folder_edit.text())
        self.update_buttons()
        self.reveal_result()

    def reveal_result(self) -> None:
        """Le compte rendu est sous les boutons : sur un petit écran, on y fait défiler la page."""
        area = self.result_label.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is not None:
            QTimer.singleShot(0, lambda: area.ensureWidgetVisible(self.result_label))

    def set_exporting(self, running: bool) -> None:
        """Pendant l'export : pas de second export, pas de navigation, annulation possible."""
        self.progress.setValue(0)
        self.progress.setVisible(running)
        self.cancel_button.setVisible(running)
        self.cancel_button.setEnabled(running)
        for widget in (self.export_button, self.back_button, self.next_button, self.preview_button,
                       self.save_button, self.profile_bar,
                       self.workspace_save_button, self.workspace_open_button, self.sidebar,
                       self.folder_edit, self.zip_box,
                       self.notes_edit, self.citation_box, self.series_box):
            widget.setEnabled(not running)
        if not running:
            self.export_task = None
            self.back_button.setEnabled(self.pages.currentIndex() > 0)
            self.update_buttons()

    def cancel_export(self) -> None:
        if self.export_task is not None:
            self.cancel_button.setEnabled(False)
            self.message_label.setText(tr("Annulation en cours…"))
            self.export_task.cancel()

    def export_cancelled(self) -> None:
        log_note("Export annulé")
        self.set_exporting(False)
        messages = {"export": tr("Export annulé : aucun fichier n'a été écrit."),
                    "series": tr("Série annulée : les dossiers qu'elle avait créés sont retirés.")}
        self.message_label.setText(messages.get(self.export_mode, tr("Aperçu annulé.")))

    def export_failed(self, message: str) -> None:
        log_note(f"Export impossible : {message}", "error")
        self.set_exporting(False)
        self.message_label.setText(tr("{0} impossible : {1}").format(
                                       tr("Aperçu") if self.export_mode == 'preview' else tr("Export"),
                                       message))
        self.reveal_result()

    def export_done(self, report) -> None:
        log_note(f"Export terminé : {report.count} entité(s), {report.size_bytes / 1e6:.1f} Mo, "
                 f"{len(report.warnings)} avertissement(s)")
        self.set_exporting(False)
        if self.export_mode == "preview":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(report.target / "index.html")))
            self.status_label.setText(
                tr("Aperçu ouvert dans le navigateur : {0} entité(s), {1:.1f} Mo (dossier temporaire, "
                   "supprimé au prochain aperçu ou à la fermeture).").format(
                    report.count,
                    report.size_bytes / 1e6))
            return
        try:
            project_store.save_to_project(self.export_dashboard_built, self.project)
        except FAILURES as error:
            self.result_label.setText(tr("Export terminé, mais l'enregistrement dans le projet a échoué "
                                         ": {0}").format(in_words(error)))
        else:
            self.saved_state = self.current_state()
            notes = "".join(f"<br>• {w}" for w in report.warnings)
            self.result_label.setText(
                tr("Export terminé : {0} entité(s), {1:.1f} Mo, champs diffusés : {2}.{3}<br>Le "
                   "dashboard est aussi enregistré dans le projet.").format(
                    report.count,
                    report.size_bytes / 1e6,
                    ', '.join(report.fields) or tr("aucun champ d'attribut"),
                    notes)
                + (tr("<br>Copie ZIP : {0}").format(report.zip_path) if report.zip_path else ""))
        self.exported = report.target
        self.open_button.setEnabled(True)
        project_store.save_export_folder(str(report.target), self.project)
        self.folder_changed(self.folder_edit.text())
        self.update_buttons()
        self.reveal_result()

    def save_project(self) -> bool:
        """Enregistre la configuration dans le projet, sans exporter : on pourra la reprendre."""
        if self.table is None:
            return False
        try:
            dashboard = self.build()
            project_store.save_to_project(dashboard, self.project)
        except (*FAILURES, ConfigError) as error:
            self.result_label.setText(tr("Enregistrement impossible : {0}").format(in_words(error)))
            return False
        self.saved_state = self.current_state()
        self.result_label.setText(tr("Dashboard enregistré dans le projet. Enregistrez le projet QGIS "
                                     "pour le conserver ; il pourra être repris depuis l'accueil."))
        return True

    def may_close(self) -> bool:
        """Des réglages non enregistrés : les enregistrer, les abandonner, ou rester."""
        if not self.isVisible() or self.table is None or self.current_state() == self.saved_state:
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, tr("Fermer l'éditeur"),
            tr("Des réglages ne sont pas enregistrés et seront perdus. Les enregistrer dans le projet "
               "avant de fermer ?"),
            buttons.Save | buttons.Discard | buttons.Cancel, buttons.Save)
        if answer == buttons.Save:
            return self.save_project()
        return answer == buttons.Discard

    def reject(self) -> None:                   # Échap, bouton « Fermer » et croix de la fenêtre
        if self.may_close():
            super().reject()

    def done(self, result: int) -> None:
        self.release()
        super().done(result)

    def closeEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        super().closeEvent(event)
        if event.isAccepted():
            self.release()

    def fit_screen(self, available: QRect | None = None) -> None:
        """Toute la fenêtre à l'écran : un portable à 150 % n'offre que 1280 × 672 points."""
        if self.isMaximized():
            return
        area = available or (self.parentWidget() or self).screen().availableGeometry()
        frame = 40                                       # barre de titre et bordures, pas encore connues
        width, height = min(self.width(), area.width()), min(self.height(), area.height() - frame)
        if (width, height) == (self.width(), self.height()):
            return                                       # elle tient : on ne la déplace pas
        self.resize(width, height)
        self.move(area.x() + (area.width() - width) // 2, area.y())

    def release(self) -> None:
        """À la fermeture : place de la fenêtre retenue, export arrêté, aperçus effacés."""
        QgsSettings().setValue("geodashboard/window", self.saveGeometry())
        self.unwatch_project()
        if self.export_task is not None:
            self.export_task.cancel()
        else:
            self.drop_previews()

    def busy(self) -> bool:
        """Une tâche de fond doit encore répondre à cette fenêtre."""
        return (self.reading or self.export_task is not None or self.shapes_task is not None
                or any(entry["table"] is None for entry in self.extra))

    def open_export(self) -> None:
        if self.exported is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.exported / "index.html")))
