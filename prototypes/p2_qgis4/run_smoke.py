"""Prototype P2 : test de chargement sans interface graphique.

    python-qgis-ltr.bat run_smoke.py            (QGIS 3.44)
    python-qgis.bat run_smoke.py                (QGIS 4.4, OSGeo4W)

Charge le plugin avec une fausse interface, le décharge, puis le recharge.
Code de sortie 0 si tout passe.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # racine du dépôt

from qgis.core import Qgis, QgsApplication  # noqa: E402
from qgis.PyQt.QtCore import QT_VERSION_STR  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow  # noqa: E402


class FakeIface:
    """Juste ce que le squelette appelle ; consigne les ajouts et retraits."""

    def __init__(self):
        self.window = QMainWindow()
        self.menu, self.toolbar = [], []

    def mainWindow(self):  # noqa: N802
        return self.window

    def addPluginToMenu(self, name, action):  # noqa: N802
        self.menu.append(action)

    def removePluginMenu(self, name, action):  # noqa: N802
        self.menu.remove(action)

    def addToolBarIcon(self, action):  # noqa: N802
        self.toolbar.append(action)

    def removeToolBarIcon(self, action):  # noqa: N802
        self.toolbar.remove(action)


def main():
    app = QgsApplication([], True)
    app.initQgis()
    print("QGIS", Qgis.version(), "| Qt", QT_VERSION_STR, "| Python", sys.version.split()[0])
    import qgis_geodashboard_builder as package

    for cycle in (1, 2):
        iface = FakeIface()
        plugin = package.classFactory(iface)
        plugin.initGui()
        assert len(iface.menu) == 1 and len(iface.toolbar) == 1, "action non ajoutée"
        dialog = plugin.build_dialog(iface.mainWindow())
        assert dialog.findChild(type(dialog.layout().itemAt(0).widget())) is not None
        plugin.unload()
        assert not iface.menu and not iface.toolbar, "action non retirée"
        print(f"cycle {cycle} : chargement, dialogue, déchargement OK")
    app.exitQgis()


if __name__ == "__main__":
    main()
