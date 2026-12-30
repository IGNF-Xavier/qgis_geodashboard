"""Point d'entrée du plugin : une seule entrée de menu, une fenêtre, un déchargement propre.

Les modèles de données (profils JSON) sont enregistrés comme adaptateurs au chargement ;
voir `profiles/` et docs/profils.md."""

from qgis.PyQt.QtGui import QAction  # à vérifier sur QGIS 3.44 : voir README

from . import compat
from .profiles.actions import ProfileActions
from .qgis_io import log
from .ui.wizard_dialog import WizardDialog

MENU = "GeoDashboard Builder"


class GeoDashboardPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.profile_actions = ProfileActions(iface)

    def initGui(self):  # noqa: N802 - nom imposé par QGIS
        log.install()
        self.action = QAction("GeoDashboard Builder", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(MENU, self.action)
        self.iface.addToolBarIcon(self.action)
        self.profile_actions.register()

    def unload(self):
        self.profile_actions.unregister()
        if self.action is not None:
            self.iface.removePluginMenu(MENU, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.triggered.disconnect(self.run)
            self.action.deleteLater()
            self.action = None

    def build_dialog(self, parent=None):
        dialog = WizardDialog(parent)
        dialog.profile_actions = self.profile_actions     # les couches sélectionnées comptent
        return dialog

    def run(self):
        dialog = self.build_dialog(self.iface.mainWindow())
        compat.exec_dialog(dialog)
        if not dialog.busy():       # sinon la tâche en cours doit encore lui répondre
            dialog.deleteLater()    # fermée : ne pas la garder, avec ses données, jusqu'à la fin
