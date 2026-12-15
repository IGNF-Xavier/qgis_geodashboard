"""Reprise du style de la couche QGIS : classes, couleurs et affectation faites par QGIS."""

import pytest
from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsRendererCategory,
    QgsRendererRange,
    QgsRuleBasedRenderer,
    QgsSingleSymbolRenderer,
)
from test_export import dash, grid_layer, load_js

from qgis_geodashboard_builder.core.model import MapSpec
from qgis_geodashboard_builder.exporters.manifest import ExportError
from qgis_geodashboard_builder.qgis_io.exporter import export_dashboard
from qgis_geodashboard_builder.qgis_io.layer_style import (
    has_custom_style,
    read_layer_style,
    style_problem,
)


def fill(color, outline="#000000", style="solid"):
    return QgsFillSymbol.createSimple(
        {"color": color, "outline_color": outline, "outline_width": "0.5", "style": style})


def graduated(layer):
    layer.setRenderer(QgsGraduatedSymbolRenderer("POP", [
        QgsRendererRange(0, 30, fill("#ff0000"), "peu"),
        QgsRendererRange(30, 1000, fill("#00ff00", style="no"), "beaucoup"),
    ]))


def test_graduated_classes_colors_and_null(make_layer):
    layer = grid_layer(make_layer)                        # POP : 10, 20, NULL, 40, 50, 60
    graduated(layer)
    style = read_layer_style(layer)
    assert [c.label for c in style.classes] == ["peu", "beaucoup"]
    assert [c.fill for c in style.classes] == ["#FF0000", "#00FF00"]
    assert style.classes[0].opacity == 1 and style.classes[1].opacity == 0      # sans remplissage
    assert style.classes[0].stroke == "#000000" and style.classes[0].width == pytest.approx(1.89)
    assert style.members == (0, 0, None, 1, 1, 1)
    assert style.label.endswith("POP") and "1 entité" in style.warnings[0]
    assert style.block()["counts"] == [2, 3, 1]


def test_categories_unchecked_ones_are_not_drawn(make_layer):
    layer = grid_layer(make_layer)                        # ZONE : B, A, B, A, B, A
    layer.setRenderer(QgsCategorizedSymbolRenderer("ZONE", [
        QgsRendererCategory("A", fill("#112233"), "Zone A"),
        QgsRendererCategory("B", fill("#445566"), "Zone B", False),
    ]))
    style = read_layer_style(layer)
    assert [c.label for c in style.classes] == ["Zone A", "Zone B"]
    assert style.members == (None, 0, None, 0, None, 0)


def test_rules_and_single_symbol(make_layer):
    layer = grid_layer(make_layer)
    root = QgsRuleBasedRenderer.Rule(None)
    for label, expression, color in (("tous", "CH >= 0", "#111111"), ("grands", "CH > 7", "#222222")):
        rule = QgsRuleBasedRenderer.Rule(fill(color))
        rule.setLabel(label)
        rule.setFilterExpression(expression)
        root.appendChild(rule)
    layer.setRenderer(QgsRuleBasedRenderer(root))
    assert has_custom_style(layer)
    assert read_layer_style(layer).members == (0, 0, 0, 1, 1, 1)      # la dernière règle couvre

    layer.setRenderer(QgsSingleSymbolRenderer(fill("#abcdef")))
    assert not has_custom_style(layer) and style_problem(layer) == ""
    style = read_layer_style(layer)
    assert style.members == (0,) * 6 and style.classes[0].label == layer.name()


def test_export_carries_the_layer_style(make_layer, tmp_path):
    layer = grid_layer(make_layer)
    graduated(layer)
    dashboard = dash()
    dashboard.map = MapSpec("qgis")
    export_dashboard(dashboard, layer, tmp_path / "out")
    block = load_js(tmp_path / "out" / "data" / "dashboard.js")["map"]
    assert block["template"] == "qgis" and block["categories"] == ["peu", "beaucoup"]
    assert block["colors"] == ["#FF0000", "#00FF00"] and block["values"] == [0, 0, None, 1, 1, 1]


def test_renderer_without_classes_is_refused(make_layer, tmp_path):
    from qgis.core import QgsNullSymbolRenderer
    layer = grid_layer(make_layer)
    layer.setRenderer(QgsNullSymbolRenderer())
    assert style_problem(layer)
    dashboard = dash()
    dashboard.map = MapSpec("qgis")
    with pytest.raises(ExportError, match="style de la couche"):
        export_dashboard(dashboard, layer, tmp_path / "out")
