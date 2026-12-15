"""Installe le ZIP dans un dossier neuf et l'exécute, sans le code du dépôt."""

import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "package.py"
SCRIPT = r'''
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
plugins = sys.argv[1]
sys.path.insert(0, plugins)
from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsProject, QgsVectorLayer
from qgis.PyQt.QtWidgets import QMainWindow
app = QgsApplication([], True)
app.initQgis()
import qgis_geodashboard_builder as package
assert package.__file__.startswith(plugins), package.__file__

class Iface:
    def __init__(self): self.window = QMainWindow(); self.menu = []
    def mainWindow(self): return self.window
    def addPluginToMenu(self, n, a): self.menu.append(a)
    def removePluginMenu(self, n, a): self.menu.remove(a)
    def addToolBarIcon(self, a): pass
    def removeToolBarIcon(self, a): pass

iface = Iface()
plugin = package.classFactory(iface)
plugin.initGui()
layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=TAUX:double", "c", "memory")
features = []
for i in range(12):
    f = QgsFeature(layer.fields()); f.setAttributes([f"n{i}", 1.5 + i])
    x = 700000 + 1000 * i
    f.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({x} 6600000,{x+900} 6600000,{x+900} 6600900,{x} 6600000))"))
    features.append(f)
layer.dataProvider().addFeatures(features)
QgsProject.instance().addMapLayer(layer)
dialog = plugin.build_dialog(iface.window)
dialog.read_button.click()
dialog.task.waitForFinished(20000)
QgsApplication.processEvents()
assert dialog.table is not None
dialog.go(2)
dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
dialog.confirm_boxes["TAUX"].setChecked(True)
dialog.go(5)
dialog.folder_edit.setText(sys.argv[2])
dialog.export_button.click()
assert dialog.export_task.waitForFinished(30000)
QgsApplication.processEvents()
assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
plugin.unload()
assert iface.menu == []
app.exitQgis()
print("INSTALL-OK")
'''


def test_installed_zip_runs_the_whole_chain(tmp_path):
    spec = importlib.util.spec_from_file_location("package_tool", TOOL)
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    archive = package.build(tmp_path / "dist")
    plugins = tmp_path / "profile" / "plugins"
    with zipfile.ZipFile(archive) as z:
        z.extractall(plugins)
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(plugins), str(tmp_path / "export")],
        capture_output=True, text=True, cwd=tmp_path, timeout=180)
    assert "INSTALL-OK" in result.stdout, result.stdout + result.stderr[-2000:]
    assert (tmp_path / "export" / "index.html").is_file()
