"""Cartes à comparer : échelle commune ou propre, champs diffusés, configuration."""

import pytest

from qgis_geodashboard_builder.core import config, palettes
from qgis_geodashboard_builder.core.classification import ClassificationResult
from qgis_geodashboard_builder.core.layout import frames_of
from qgis_geodashboard_builder.core.model import (
    Component,
    FieldSpec,
    Indicator,
    MapSpec,
    Role,
    Source,
)
from qgis_geodashboard_builder.core.style import LayerStyle, StyleClass
from qgis_geodashboard_builder.core.templates import required_fields, territorial_dashboard
from qgis_geodashboard_builder.exporters.manifest import (
    ExportError,
    build_payload,
    classification_needs,
)

COLUMNS = {"A": [1.0, 2.0, None], "B": [10.0, 4.0, 6.0], "D": [2.0, 2.0, 2.0], "Z": ["x", "y", None],
           "W": ["y", "z", "z"]}


def dashboard(template="choropleth", *extras, field="A"):
    spec = MapSpec(template, field=field, classification="quantile", classes=2, palette="sequential")
    if template == "categorical":
        spec = MapSpec(template, field="Z")
    out = territorial_dashboard("t", Source("s1", "c"), spec, [Indicator("n", "N", "count")])
    for number, options in enumerate(extras, start=2):
        out.components.append(Component(f"map-{number}", "map", options))
        out.pages[0].components.append(f"map-{number}")
    return out


def classes(*ranges):
    return ClassificationResult("quantile", len(ranges), list(ranges), [0] * (len(ranges) + 1))


def test_shared_maps_are_classified_together_and_others_alone():
    d = dashboard("choropleth", {"field": "B"}, {"field": "B", "denominator": "D", "shared": False})
    needs = classification_needs(d, COLUMNS)
    assert needs == {"map": [1.0, 2.0, None, 10.0, 4.0, 6.0], "map-3": [5.0, 2.0, 3.0]}
    payload = build_payload(d, COLUMNS, 3, classes((1.0, 4.0), (4.0, 10.0)),
                            own={"map-3": classes((2.0, 3.0), (3.0, 5.0))})
    main, maps = payload["dashboard"]["map"], payload["dashboard"]["maps"]
    assert main["counts"] == [2, 0, 1] and maps["map-2"]["counts"] == [1, 2, 0]
    assert maps["map-2"]["ranges"] == main["ranges"] and maps["map-2"]["colors"] == main["colors"]
    assert maps["map-3"]["ranges"] == [[2.0, 3.0], [3.0, 5.0]] and maps["map-3"]["label"] == "B / D"
    assert {"A", "B", "D"} <= set(required_fields(d))


def test_proportional_and_categorical_maps_share_their_scale():
    d = dashboard("proportional_symbols", {"field": "B"})
    payload = build_payload(d, COLUMNS, 3)["dashboard"]
    assert payload["map"]["maxValue"] == payload["maps"]["map-2"]["maxValue"] == 10.0
    d = dashboard("categorical", {"field": "W"})
    payload = build_payload(d, COLUMNS, 3)["dashboard"]
    assert payload["map"]["categories"] == payload["maps"]["map-2"]["categories"] == ["x", "y", "z"]


def test_a_graduated_qgis_style_applies_to_the_compared_variable():
    style = LayerStyle("c", (StyleClass("bas", "#000000"), StyleClass("haut", "#FFFFFF")), (0, 0, None),
                       (), ((0.0, 5.0), (5.0, 20.0)))
    d = dashboard("qgis", {"field": "B"})
    assert classification_needs(d, COLUMNS, style) == {}
    block = build_payload(d, COLUMNS, 3, style=style)["dashboard"]["maps"]["map-2"]
    assert block["values"] == [1, 0, 1] and block["categories"] == ["bas", "haut"]
    plain = LayerStyle("c", style.classes, style.members)          # sans classes numériques
    assert list(classification_needs(d, COLUMNS, plain)) == ["map-2"]


def test_configuration_frames_and_missing_field():
    d = dashboard("choropleth", {"field": "B", "shared": True, "title": "2020"})
    raw = config.to_dict(d)
    assert not [p for p in config.validate(raw) if p.severity == "error"]
    assert "map-2" in frames_of(d, d.pages[0])
    raw["components"][-1]["options"] = {"shared": "oui"}
    paths = [p.where for p in config.validate(raw)]
    assert any(p.endswith(".field") for p in paths) and any(p.endswith(".shared") for p in paths)
    with pytest.raises(ExportError, match="champ absent"):
        classification_needs(dashboard("choropleth", {"field": "absent"}), COLUMNS)


def test_a_map_on_its_own_scale_takes_two_colours_only_across_zero():
    columns = {**COLUMNS, "E": [-3.0, 1.0, 5.0]}
    alone = {"field": "B", "shared": False}
    d = dashboard("choropleth", alone, {"field": "E", "shared": False}, {**alone, "palette": "diverging"})
    d.map.palette = "diverging"
    own = {key: classes((-3.0, 4.0), (4.0, 10.0)) for key in ("map-2", "map-3", "map-4")}
    maps = build_payload(d, columns, 3, classes((1.0, 1.5), (1.5, 2.0)), own=own)["dashboard"]["maps"]
    assert maps["map-2"]["colors"] == palettes.colors("sequential", 2)     # des nombres
    assert maps["map-3"]["colors"] == palettes.colors("diverging", 2)      # de part et d'autre de zéro
    assert maps["map-4"]["colors"] == palettes.colors("diverging", 2)      # choix imposé
    raw = config.to_dict(d)
    assert not [p for p in config.validate(raw) if p.severity == "error"]
    raw["components"][-1]["options"]["palette"] = "arc-en-ciel"
    assert any(p.where.endswith(".palette") for p in config.validate(raw))


def test_flows_of_a_declared_rate_are_exported_without_total():
    flows = {"kind": "matrix", "origin": "Z", "destination": "W", "value": "A"}
    d = dashboard()
    d.components.append(Component("flows", "chart", flows))
    d.pages[0].components.append("flows")

    def exported():
        components = build_payload(d, COLUMNS, 3, classes((1.0, 1.5), (1.5, 2.0)))["dashboard"]["components"]
        return next(c["options"] for c in components if c["id"] == "flows")

    assert "total" not in exported()
    d.fields.append(FieldSpec("s1", "A", Role.RATE))
    assert exported()["total"] is False
