"""Point d'entrée du plugin : une seule entrée de menu, une fenêtre, un déchargement propre.

Les modèles de données (profils JSON) sont enregistrés comme adaptateurs au chargement ;
voir `profiles/` et docs/profils.md."""

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QEvent, QObject, QTimer
from qgis.PyQt.QtGui import QAction  # à vérifier sur QGIS 3.44 : voir README

from .profiles.actions import ProfileActions
from .qgis_io import log
from .ui.wizard_dialog import WizardDialog

MENU = "GeoDashboard Builder"


class _QuitGuard(QObject):
    """QGIS se ferme : un dashboard non enregistré dans l'éditeur n'est pas abandonné sans question."""

    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def eventFilter(self, watched, event):  # noqa: N802 - nom imposé par Qt
        dialog = self.plugin.dialog
        if event.type() == QEvent.Type.Close and dialog is not None and dialog.isVisible():
            dialog.bring_forward()
            if not dialog.may_close():
                event.ignore()
                return True
            dialog.saved_state = dialog.current_state()
            dialog.hide()               # si la fermeture de QGIS est annulée ensuite, rien n'est perdu
        return False


class GeoDashboardPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None              # l'éditeur ouvert : une seule fenêtre
        self.closed_dialogs = []        # fermées, mais qu'une tâche de fond doit encore joindre
        self.guard = None
        self.profile_actions = ProfileActions(iface)

    def initGui(self):  # noqa: N802 - nom imposé par QGIS
        log.install()
        self.action = QAction("GeoDashboard Builder", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(MENU, self.action)
        self.iface.addToolBarIcon(self.action)
        self.profile_actions.register()
        self.guard = _QuitGuard(self)
        self.iface.mainWindow().installEventFilter(self.guard)

    def unload(self):
        if self.guard is not None:
            self.iface.mainWindow().removeEventFilter(self.guard)
            self.guard = None
        if self.dialog is not None:
            dialog, self.dialog = self.dialog, None
            dialog.release()
            dialog.hide()
            self.closed_dialogs.append(dialog)
            self.sweep()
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
        """Ouvre l'éditeur, ou le ramène devant. Il ne bloque pas QGIS et peut passer derrière."""
        if self.dialog is not None:
            self.dialog.bring_forward()
            return
        self.sweep()
        dialog = self.build_dialog()           # sans parent : une fenêtre à part, avec sa place au bureau
        main = self.iface.mainWindow()
        dialog.setWindowIcon(main.windowIcon())
        if not QgsSettings().value("geodashboard/window"):
            dialog.move(main.frameGeometry().center() - dialog.rect().center())
            dialog.fit_screen()
        dialog.finished.connect(lambda _result, d=dialog: self.closed(d))
        self.dialog = dialog
        dialog.show()

    def closed(self, dialog):
        if self.dialog is dialog:
            self.dialog = None
        self.closed_dialogs.append(dialog)
        QTimer.singleShot(0, self.sweep)

    def sweep(self):
        """Ne pas garder une fenêtre fermée, avec ses données, jusqu'à la fin de la session."""
        for dialog in list(self.closed_dialogs):
            if not dialog.busy():       # sinon la tâche en cours doit encore lui répondre
                self.closed_dialogs.remove(dialog)
                dialog.deleteLater()
