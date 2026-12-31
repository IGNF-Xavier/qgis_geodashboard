"""Fermer l'éditeur : un travail non enregistré n'est jamais abandonné sans question."""

import pytest
from qgis.core import QgsApplication, QgsGeometry
from qgis.PyQt.QtCore import QPointF, QRect, Qt
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QAbstractButton, QApplication, QMainWindow, QMessageBox
from test_wizard_ui import project, read  # noqa: F401 - projet de quarante communes

from qgis_geodashboard_builder.plugin import GeoDashboardPlugin, _QuitGuard
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.ui import wizard_dialog
from qgis_geodashboard_builder.ui.layout_canvas import shape_of
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

BUTTONS = QMessageBox.StandardButton


def opened(layers, monkeypatch, answer):
    asked = []

    def question(*args):
        asked.append(args[1])
        return answer

    monkeypatch.setattr(wizard_dialog.QMessageBox, "question", question)
    dialog = WizardDialog(project=layers)
    dialog.show()
    read(dialog)
    return dialog, asked


def test_closing_without_change_asks_nothing(project, monkeypatch):  # noqa: F811
    dialog, asked = opened(project, monkeypatch, BUTTONS.Cancel)
    for section in range(dialog.pages.count()):          # visiter n'est pas modifier
        dialog.go(section)
        QgsApplication.processEvents()
    dialog.reject()
    assert not asked and not dialog.isVisible()


def test_escape_keeps_the_editor_when_the_user_cancels(project, monkeypatch):  # noqa: F811
    dialog, asked = opened(project, monkeypatch, BUTTONS.Cancel)
    dialog.title_edit.setText("Travail en cours")
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    assert asked and dialog.isVisible()
    dialog.close()                                       # la croix et « Fermer » : même question
    assert len(asked) == 2 and dialog.isVisible()
    assert dialog.title_edit.text() == "Travail en cours"
    monkeypatch.setattr(wizard_dialog.QMessageBox, "question", lambda *a: BUTTONS.Discard)
    dialog.close()
    assert not dialog.isVisible()
    assert project_store.load_from_project(project) is None


def test_save_on_close_writes_the_dashboard_in_the_project(project, monkeypatch):  # noqa: F811
    dialog, asked = opened(project, monkeypatch, BUTTONS.Save)
    dialog.title_edit.setText("Gardé à la fermeture")
    dialog.reject()
    assert asked and not dialog.isVisible()
    assert project_store.load_from_project(project).title == "Gardé à la fermeture"


def test_nothing_is_asked_after_saving(project, monkeypatch):  # noqa: F811
    dialog, asked = opened(project, monkeypatch, BUTTONS.Cancel)
    dialog.title_edit.setText("Enregistré")
    assert dialog.save_project()
    dialog.reject()
    assert not asked and not dialog.isVisible()


class Iface:
    def __init__(self):
        self.window = QMainWindow()

    def mainWindow(self):  # noqa: N802 - interface QGIS
        return self.window


def editors():
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, WizardDialog) and w.isVisible()]


def flush():
    QgsApplication.processEvents()
    QgsApplication.sendPostedEvents(None, 52)            # QEvent.Type.DeferredDelete
    QgsApplication.processEvents()


@pytest.fixture
def plugin(project, monkeypatch):  # noqa: F811
    monkeypatch.setattr(wizard_dialog.QgsProject, "instance", staticmethod(lambda: project))
    built = GeoDashboardPlugin(Iface())
    yield built
    if built.dialog is not None:
        built.dialog.release()
        built.dialog.hide()
    flush()


def test_the_editor_does_not_block_qgis_and_is_opened_once(plugin):
    plugin.run()                                         # revient tout de suite
    first = plugin.dialog
    assert first.isVisible() and not first.isModal() and first.parentWidget() is None
    first.showMinimized()
    plugin.run()
    assert plugin.dialog is first and not first.isMinimized() and editors() == [first]
    first.showMaximized()                                # agrandi puis réduit : il revient agrandi
    first.showMinimized()
    plugin.run()
    assert first.isMaximized() and not first.isMinimized()
    first.showNormal()                                   # la taille retenue sert aux essais suivants
    first.showMinimized()                                # non agrandi : il revient comme il était
    plugin.run()
    assert not first.isMaximized() and not first.isMinimized()
    first.reject()
    flush()
    assert plugin.dialog is None and not plugin.closed_dialogs and editors() == []


def test_quitting_qgis_asks_about_unsaved_work(plugin, monkeypatch):
    plugin.guard = _QuitGuard(plugin)
    plugin.iface.window.installEventFilter(plugin.guard)
    plugin.run()
    read(plugin.dialog)
    plugin.dialog.title_edit.setText("Travail en cours")
    monkeypatch.setattr(wizard_dialog.QMessageBox, "question", lambda *a: BUTTONS.Cancel)
    plugin.iface.window.show()
    assert not plugin.iface.window.close() and plugin.dialog.isVisible()       # QGIS reste ouvert
    monkeypatch.setattr(wizard_dialog.QMessageBox, "question", lambda *a: BUTTONS.Discard)
    assert plugin.iface.window.close() and not plugin.dialog.isVisible()
    plugin.iface.window.removeEventFilter(plugin.guard)


def test_export_refuses_what_the_preview_refuses(project, monkeypatch, tmp_path):  # noqa: F811
    dialog, _asked = opened(project, monkeypatch, BUTTONS.Discard)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    assert "TAUX" in dialog.map_problem()                # rôle pas encore confirmé
    dialog.export_go_button.click()                      # « Exporter… », toujours disponible
    assert "TAUX" in dialog.plan_label.text()
    dialog.folder_edit.setText(str(tmp_path / "refuse"))
    dialog.export_button.click()
    assert dialog.export_task is None and not (tmp_path / "refuse").exists()
    assert "TAUX" in dialog.result_label.text()
    dialog.reject()


def test_preview_shapes_keep_holes_parts_and_arcs():
    shape = shape_of(QgsGeometry.fromWkt(
        "MULTIPOLYGON(((0 0,10 0,10 10,0 10,0 0),(2 2,4 2,4 4,2 4,2 2)),((20 0,21 0,21 1,20 0)))"))
    assert shape.boundingRect().getRect() == (0.0, 0.0, 21.0, 10.0)
    assert not shape.contains(QPointF(3, 3)) and shape.contains(QPointF(8, 8))      # le trou reste vide
    arc = shape_of(QgsGeometry.fromWkt("CURVEPOLYGON(CIRCULARSTRING(0 0,5 5,10 0,5 -5,0 0))"))
    assert arc.contains(QPointF(1.6, 3.3))           # hors du losange des points de contrôle, dans le cercle


def test_the_editor_fits_a_small_screen(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    dialog.resize(1320, 780)
    dialog.fit_screen(QRect(0, 0, 1280, 672))              # 1920 × 1080 à 150 %
    assert dialog.width() <= 1280 and dialog.height() <= 672 - 40
    assert dialog.x() >= 0 and dialog.y() >= 0
    dialog.resize(1100, 600)
    dialog.move(70, 30)
    dialog.fit_screen(QRect(0, 0, 1280, 672))
    assert (dialog.width(), dialog.height(), dialog.x(), dialog.y()) == (1100, 600, 70, 30)


def press(dialog, text):
    button = next(w for w in dialog.findChildren(QAbstractButton)
                  if w.isVisible() and text in (w.accessibleName() + w.text()).replace("&", ""))
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    QgsApplication.processEvents()


def test_after_reading_the_preview_shows_the_top_of_the_page(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    dialog.resize(1283, 663)                              # portable à 150 %
    dialog.show()
    QgsApplication.processEvents()
    press(dialog, "partir d'une couche")                  # le vrai parcours : accueil puis lecture
    press(dialog, "Lire les données")
    assert dialog.task.waitForFinished(20000)
    for _ in range(20):                                   # mise en page puis mise à l'échelle différées
        QTest.qWait(50)
    bar = dialog.layout_canvas.view.verticalScrollBar()
    assert bar.value() == bar.minimum(), (bar.value(), bar.minimum(), bar.maximum())
    dialog.saved_state = dialog.current_state()
    dialog.close()


def test_an_unconfirmed_map_variable_keeps_the_rest_of_the_preview(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    measure = next(dialog.variable_box.itemData(i) for i in range(dialog.variable_box.count())
                   if dialog.needs_confirmation(dialog.variable_box.itemData(i)))
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData(measure))
    QgsApplication.processEvents()
    dialog.refresh_layout()
    canvas = dialog.layout_canvas
    assert canvas.content is not None and "map" in canvas.tiles and len(canvas.tiles) > 2
    assert measure in canvas.status.text() and measure in dialog.map_problem()   # toujours à confirmer
    content = canvas.content                        # la variable n'est pas dessinée, la tuile dit pourquoi
    assert content.map_block is None and measure in content.map_message
    canvas.refresh_maps()
    assert canvas.content.map_block is None
    dialog.saved_state = dialog.current_state()
