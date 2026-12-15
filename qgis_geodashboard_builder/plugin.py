"""Point d'entrée du plugin : une action, un dialogue, un déchargement propre.

Les modèles de données (profils JSON) sont enregistrés comme adaptateurs au chargement ;
voir `profiles/` et docs/profils.md."""

from qgis.PyQt.QtGui import QAction  # à vérifier sur QGIS 3.44 : voir README
from qgis.PyQt.QtWidgets import QDialog, QVBoxLayout

from . import compat
from .profiles.actions import ProfileActions
from .ui.help_panel import HelpPanel
from .ui.wizard_dialog import WizardDialog

MENU = "GeoDashboard Builder"


class GeoDashboardPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.help_action = None
        self.profile_actions = ProfileActions(iface)

    def initGui(self):  # noqa: N802 - nom imposé par QGIS
        self.action = QAction("GeoDashboard Builder", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(MENU, self.action)
        self.iface.addToolBarIcon(self.action)
        self.help_action = QAction("Aide de GeoDashboard Builder", self.iface.mainWindow())
        self.help_action.triggered.connect(self.show_help)
        self.iface.addPluginToMenu(MENU, self.help_action)
        self.profile_actions.register()
        self.profile_actions.add_actions()

    def unload(self):
        self.profile_actions.unload()
        if self.action is not None:
            self.iface.removePluginMenu(MENU, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.triggered.disconnect(self.run)
            self.action.deleteLater()
            self.action = None
        if self.help_action is not None:
            self.iface.removePluginMenu(MENU, self.help_action)
            self.help_action.triggered.disconnect(self.show_help)
            self.help_action.deleteLater()
            self.help_action = None

    def show_help(self):
        dialog = QDialog(self.iface.mainWindow())
        dialog.setWindowTitle("Aide de GeoDashboard Builder")
        dialog.resize(720, 640)
        layout = QVBoxLayout(dialog)
        layout.addWidget(HelpPanel(dialog))
        compat.exec_dialog(dialog)

    def build_dialog(self, parent=None):
        return WizardDialog(parent)

    def run(self):
        compat.exec_dialog(self.build_dialog(self.iface.mainWindow()))
