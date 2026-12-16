import json

import pytest
from qgis.core import (
    QgsApplication,
    QgsDiagramSettings,
    QgsHistogramDiagram,
    QgsLinearlyInterpolatedDiagramRenderer,
    QgsPieDiagram,
    QgsSingleCategoryDiagramRenderer,
    QgsStackedBarDiagram,
    QgsTextDiagram,
)
from qgis.PyQt.QtCore import QSizeF
from qgis.PyQt.QtGui import QColor

from qgis_geodashboard_builder.core import wizard
from qgis_geodashboard_builder.qgis_io.layer_diagram import (
    diagram_problem,
    has_diagram,
    read_layer_diagram,
)
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog
from tests.integration.test_wizard_ui import project, read, run_export  # noqa: F401


def diagram(layer, kind=QgsPieDiagram, fields=('"POP"', "TAUX"), proportional=False, size=12):
    settings = QgsDiagramSettings()
    settings.categoryAttributes = list(fields)
    settings.categoryColors = [QColor("#112233"), QColor("#445566")][: len(fields)]
    settings.categoryLabels = list(fields)
    settings.size = QSizeF(size, size)
    if proportional:
        renderer = QgsLinearlyInterpolatedDiagramRenderer()
        renderer.setUpperSize(QSizeF(size, size))
        renderer.setUpperValue(1000)
        renderer.setClassificationField("POP")
    else:
        renderer = QgsSingleCategoryDiagramRenderer()
    renderer.setDiagram(kind())
    renderer.setDiagramSettings(settings)
    layer.setDiagramRenderer(renderer)


@pytest.mark.parametrize(
    "kind, template",
    [
        (QgsPieDiagram, "pie"),
        (QgsHistogramDiagram, "bars"),
        (QgsStackedBarDiagram, "stacked"),
        (QgsTextDiagram, "text"),
    ],
)
def test_layer_diagrams_are_read(project, kind, template):  # noqa: F811
    layer = next(iter(project.mapLayers().values()))
    assert not has_diagram(layer) and diagram_problem(layer)
    diagram(layer, kind)
    found = read_layer_diagram(layer)
    assert found.template == template and found.fields == ("POP", "TAUX")
    assert found.colors == ("#112233", "#445566") and found.size == pytest.approx(45.4, abs=0.1)
    assert found.fixed == (template in ("pie", "stacked"))
    diagram(layer, kind, proportional=True)
    assert not read_layer_diagram(layer).fixed


def test_expressions_are_refused_with_a_reason(project):  # noqa: F811
    layer = next(iter(project.mapLayers().values()))
    diagram(layer, fields=('"POP" / 2', "TAUX"))
    assert "expression" in diagram_problem(layer)


@pytest.mark.parametrize("kind, template", [(QgsStackedBarDiagram, "stacked"), (QgsTextDiagram, "text")])
def test_editor_takes_over_the_layer_diagram(project, tmp_path, kind, template):  # noqa: F811
    layer = next(iter(project.mapLayers().values()))
    diagram(layer, kind, proportional=True)
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    assert dialog.template_box.currentData() == wizard.QGIS_DIAGRAM
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.go(5)                                          # la mise en page dessine les symboles
    assert dialog.shapes_task is None or dialog.shapes_task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert not dialog.grab().isNull()
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
    script = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    data = json.loads(json.loads(script[script.index("JSON.parse(") + 11 : script.rindex(");")]))
    block = data["map"]
    assert block["template"] == template and block["series"] == ["POP", "TAUX"]
    assert block["colors"] == ["#112233", "#445566"] and len(block["anchors"]) == 40
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.template_box.currentData() == wizard.QGIS_DIAGRAM


@pytest.mark.parametrize("template", ["dorling", "cartogram"])
def test_cartograms_are_previewed_exported_and_resumed(project, tmp_path, template):  # noqa: F811
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    dialog.template_box.setCurrentIndex(dialog.template_box.findData(template))
    dialog.show_advice()
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    dialog.template_box.setCurrentIndex(dialog.template_box.findData(template))
    dialog.show_advice()
    assert dialog.map_problem() == "", dialog.map_problem()
    size = "POP"
    dialog.go(5)
    assert dialog.shapes_task is None or dialog.shapes_task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert dialog.distorted is not None and not dialog.grab().isNull(), dialog.layout_canvas.status.text()
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
    script = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    data = json.loads(json.loads(script[script.index("JSON.parse(") + 11:script.rindex(");")]))
    block = data["map"]
    assert block["template"] == template and block["sizeLabel"] == size and len(block["ranges"]) > 1
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.template_box.currentData() == template


def test_flannery_is_offered_for_circles_exported_and_resumed(project, tmp_path):  # noqa: F811
    dialog = WizardDialog(project=project)
    read(dialog)
    for name in ("POP",):
        if dialog.needs_confirmation(name):
            dialog.confirm_changed(name, True)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    dialog.template_box.setCurrentIndex(dialog.template_box.findData("proportional_symbols"))
    dialog.show_advice()
    assert not dialog.thematic_rows["Cercles"].isHidden()
    dialog.flannery_check.setChecked(True)
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    script = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    data = json.loads(json.loads(script[script.index("JSON.parse(") + 11:script.rindex(");")]))
    assert data["map"]["exponent"] == 0.5716
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.flannery_check.isChecked()
