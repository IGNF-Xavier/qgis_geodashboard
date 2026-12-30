import copy
import json
import re

import pytest

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.model import (
    Component,
    Dashboard,
    FieldSpec,
    Indicator,
    Interaction,
    MapSpec,
    Role,
    Source,
)

VALID = {
    "format": "geodashboard",
    "formatVersion": 1,
    "title": "Communes — exemple synthétique",
    "sources": [{"id": "s1", "layerName": "communes", "provider": "ogr",
                 "path": "data/communes.gpkg|layername=communes", "key": "CODE_COM"}],
    "fields": [{"source": "s1", "name": "POPULATION", "role": "count", "unit": "habitants",
                "confirmedByUser": True}],
    "indicators": [{"id": "density", "label": "Densité", "type": "ratio",
                    "numerator": "POPULATION", "denominator": "SUPERFICIE", "unit": "hab./km²"}],
    "map": {"template": "choropleth", "indicator": "density", "classification": "quantile",
            "classes": 5, "palette": "sequential"},
    "components": [{"id": "map", "type": "map"},
                   {"id": "table", "type": "table", "options": {"fields": ["NOM_COM"]}}],
    "interactions": [{"from": "map", "event": "select", "to": ["table"]}],
    "metadata": {"attribution": ""},
}


def make(**changes):
    raw = copy.deepcopy(VALID)
    for key, value in changes.items():
        raw[key] = value
    return raw


def codes(raw):
    return {issue.code for issue in config.validate(raw)}


def test_valid_configuration_has_no_issue():
    assert config.validate(VALID) == []


def test_round_trip_is_stable():
    first = config.loads(json.dumps(VALID))
    text = config.dumps(first)
    assert config.loads(text) == first
    assert config.dumps(config.loads(text)) == text


def test_model_values():
    dashboard = config.loads(json.dumps(VALID))
    assert dashboard.fields[0].role is Role.COUNT
    assert dashboard.map.classes == 5
    assert dashboard.interactions[0].source == "map"
    assert dashboard.components[1].options == {"fields": ["NOM_COM"]}


def test_to_dict_omits_empty_optional_values():
    dashboard = Dashboard(
        title="t", sources=[Source("s", "couche")], fields=[FieldSpec("s", "a")],
        indicators=[Indicator("i", "n", "count")], map=MapSpec("categorical", field="a"),
        components=[Component("m", "map")], interactions=[Interaction("m", "select", [])])
    raw = config.to_dict(dashboard)
    assert raw["sources"] == [{"id": "s", "layerName": "couche"}]
    assert raw["indicators"] == [{"id": "i", "label": "n", "type": "count"}]
    assert config.validate(raw) == []


@pytest.mark.parametrize("mutation, code", [
    (lambda r: r.pop("title"), "missing"),
    (lambda r: r.update(format="autre"), "bad_format"),
    (lambda r: r["sources"].append(dict(r["sources"][0])), "duplicate_id"),
    (lambda r: r["fields"][0].update(source="nulle part"), "unknown_ref"),
    (lambda r: r["fields"][0].update(role="inconnu_role"), "bad_value"),
    (lambda r: r["indicators"][0].pop("denominator"), "missing"),
    (lambda r: r["indicators"][0].update(type="somme"), "bad_value"),
    (lambda r: r["map"].update(indicator="fantome"), "unknown_ref"),
    (lambda r: r["map"].update(classes=1), "bad_value"),
    (lambda r: r["map"].update(classes=True), "bad_value"),
    (lambda r: r["map"].update(classification="magique"), "bad_value"),
    (lambda r: r["interactions"][0].update(to=["absent"]), "unknown_ref"),
    (lambda r: r["components"][0].update(type="hologramme"), "bad_value"),
    (lambda r: r["sources"][0].update(path="postgres://user:secret@hote/base"),
     "credentials_in_path"),
    (lambda r: r["sources"][0].update(path="dbname=x password=y"), "credentials_in_path"),
])
def test_invalid_configurations_are_reported(mutation, code):
    raw = make()
    mutation(raw)
    assert code in codes(raw)


def test_categorical_map_requires_a_field():
    raw = make(map={"template": "categorical"})
    assert "missing" in codes(raw)


def test_unknown_key_is_a_warning_not_an_error():
    raw = make(futur="x")
    issues = config.validate(raw)
    assert [i.code for i in issues] == ["unknown_key"]
    assert config.loads(json.dumps(raw)).title == VALID["title"]


def test_validation_never_raises_on_garbage():
    for garbage in (None, 3, "x", [], {"sources": 5}, {"fields": [1, 2]}):
        assert isinstance(config.validate(garbage), list)


def test_loads_reports_all_errors_in_one_exception():
    raw = make()
    raw.pop("title")
    raw["map"]["classes"] = 0
    with pytest.raises(config.ConfigError) as info:
        config.loads(json.dumps(raw))
    assert len(info.value.issues) >= 2


def test_bad_json_and_bad_root():
    for text in ("{pas du json", "[1, 2]"):
        with pytest.raises(config.ConfigError):
            config.loads(text)


def test_future_version_is_refused():
    with pytest.raises(config.ConfigError) as info:
        config.loads(json.dumps(make(formatVersion=99)))
    assert info.value.issues[0].code == "future_version"


def test_version_must_be_an_integer():
    with pytest.raises(config.ConfigError):
        config.loads(json.dumps(make(formatVersion="1")))


def test_migration_chain_runs_in_order_without_touching_the_input():
    def v0_to_v1(raw):
        raw["title"] = raw.pop("nom")
        return raw

    def v1_to_v2(raw):
        raw["metadata"] = {"migre": True}
        return raw

    old = {"format": "geodashboard", "formatVersion": 0, "nom": "Ancien"}
    snapshot = copy.deepcopy(old)
    migrated = config.migrate(old, {0: v0_to_v1, 1: v1_to_v2}, target=2)
    assert old == snapshot
    assert migrated["formatVersion"] == 2 and migrated["title"] == "Ancien"
    assert migrated["metadata"] == {"migre": True}


def test_missing_migration_is_an_error():
    with pytest.raises(config.ConfigError) as info:
        config.migrate({"formatVersion": 0}, {}, target=1)
    assert info.value.issues[0].code == "missing_migration"


def test_loads_applies_migrations():
    old = {"format": "geodashboard", "formatVersion": 0, "nom": "Ancien"}

    def v0_to_v1(raw):
        raw["title"] = raw.pop("nom")
        return raw

    assert config.loads(json.dumps(old), {0: v0_to_v1}).title == "Ancien"


def test_save_and_load_file(tmp_path):
    dashboard = config.loads(json.dumps(VALID))
    target = tmp_path / "dashboard.json"
    config.save(dashboard, target)
    assert b"\r\n" not in target.read_bytes()
    assert config.load(target) == dashboard


def test_relative_source_path(tmp_path):
    (tmp_path / "data").mkdir()
    data = tmp_path / "data" / "a.gpkg"
    data.write_bytes(b"")
    assert config.relative_source_path(tmp_path / "d.json", data) == "data/a.gpkg"
    sibling = tmp_path.parent / "autre.gpkg"
    assert config.relative_source_path(tmp_path / "d.json", sibling) == "../autre.gpkg"


def test_source_notes_and_citation_field_round_trip_and_are_validated():
    raw = json.loads(json.dumps(VALID))
    raw["sources"][0]["notes"] = ["Producteur : mairie", "Édition 2026"]
    raw["sources"][0]["citationField"] = "SRC"
    assert config.validate(raw) == []
    dashboard = config.loads(json.dumps(raw))
    assert dashboard.sources[0].notes == ["Producteur : mairie", "Édition 2026"]
    assert dashboard.sources[0].citation_field == "SRC"
    assert config.to_dict(dashboard)["sources"][0]["notes"] == ["Producteur : mairie", "Édition 2026"]
    assert "notes" not in config.to_dict(config.loads(json.dumps(VALID)))["sources"][0]
    for bad in ({"notes": "texte"}, {"notes": [" "]}, {"notes": ["x"] * 121}, {"citationField": ""}):
        broken = json.loads(json.dumps(VALID))
        broken["sources"][0].update(bad)
        assert "bad_value" in codes(broken), bad


def pages_raw(pages):
    raw = json.loads(json.dumps(VALID))
    raw["pages"] = pages
    return raw


def test_pages_round_trip_and_are_optional():
    raw = pages_raw([{"id": "a", "title": "Carte", "components": ["map"]},
                     {"id": "b", "title": "Données", "components": ["table"]}])
    assert config.validate(raw) == []
    dashboard = config.loads(json.dumps(raw))
    assert [(p.id, p.title, p.components) for p in dashboard.pages] == [
        ("a", "Carte", ["map"]), ("b", "Données", ["table"])]
    assert config.to_dict(dashboard)["pages"] == raw["pages"]
    assert "pages" not in config.to_dict(config.loads(json.dumps(VALID)))


@pytest.mark.parametrize("pages, code", [
    ([], "bad_value"),
    ([{"id": "a", "title": "A", "components": ["inconnu"]}], "unknown_ref"),
    ([{"id": "a", "title": "A", "components": [["map"]]}], "unknown_ref"),
    ([{"id": "a", "title": "A", "components": ["map"]}, {"id": "b", "title": "B", "components": ["map"]}],
     "duplicate"),
    ([{"id": "a", "title": "A", "components": []}, {"id": "a", "title": "B", "components": []}],
     "duplicate_id"),
    ([{"id": "a", "title": " ", "components": []}], "bad_type"),
    ([{"id": "a", "title": "x" * 61, "components": []}], "bad_value"),
    ([{"id": f"p{i}", "title": "t", "components": []} for i in range(21)], "bad_value"),
])
def test_invalid_pages_are_reported(pages, code):
    assert code in codes(pages_raw(pages))


def test_filter_cannot_be_placed_and_unplaced_components_are_warned():
    raw = pages_raw([{"id": "a", "title": "A", "components": ["map", "filter"]}])
    raw["components"].append({"id": "filter", "type": "filter", "options": {"field": "NOM_COM"}})
    assert "bad_value" in codes(raw)                     # le filtre d'en-tête ne se place pas
    raw = pages_raw([{"id": "a", "title": "A", "components": ["map", "flt"]}])
    raw["components"].append({"id": "flt", "type": "filter", "options": {"fields": ["NOM_COM"],
                                                                         "targets": ["map"]}})
    issues = [i.code for i in config.validate(raw)]       # filtre d'onglet placé, lié à la carte
    assert issues == ["unplaced_component"]
    raw["components"][-1]["options"]["targets"] = ["inconnu"]
    assert "unknown_ref" in codes(raw)
    raw["components"][-1]["options"] = {"fields": []}
    assert "bad_value" in codes(raw)
    raw = pages_raw([{"id": "a", "title": "A", "components": ["map"]}])
    issues = config.validate(raw)
    assert [i.code for i in issues] == ["unplaced_component"] and issues[0].severity == "warning"


@pytest.mark.parametrize("extra", [{"decimals": -1}, {"decimals": 9}, {"decimals": 1.5}, {"decimals": True},
                                   {"subtitle": 3}, {"source": []}])
def test_invalid_card_presentation_is_reported(extra):
    raw = copy.deepcopy(VALID)
    raw["indicators"][0].update(extra)
    assert [i for i in config.validate(raw) if i.severity == "error"]


def test_card_presentation_round_trips():
    raw = copy.deepcopy(VALID)
    raw["indicators"][0].update({"decimals": 1, "subtitle": "par km²", "source": "INSEE"})
    assert config.validate(raw) == []
    indicator = config.from_dict(raw).indicators[0]
    assert (indicator.decimals, indicator.subtitle, indicator.source) == (1, "par km²", "INSEE")
    assert config.to_dict(config.from_dict(raw))["indicators"][0]["decimals"] == 1


def test_print_format_and_group_tiles_are_checked():
    raw = make()
    raw["metadata"] = {"print": {"size": "A3", "orientation": "landscape"}}
    raw["components"].append({"id": "group-1", "type": "group", "options": {"title": "Indicateurs"}})
    assert not [i for i in config.validate(raw) if i.severity == "error"]
    raw["metadata"]["print"] = {"size": "A0"}
    raw["components"][-1]["options"]["title"] = 3
    errors = {i.where for i in config.validate(raw) if i.severity == "error"}
    assert {"$.metadata.print", f"$.components[{len(raw['components']) - 1}].options.title"} <= errors


def test_field_label_round_trips_and_is_validated():
    raw = copy.deepcopy(VALID)
    raw["fields"][0]["label"] = "Population municipale"
    assert config.validate(raw) == []
    dashboard = config.from_dict(raw)
    assert dashboard.fields[0].label == "Population municipale"
    assert config.to_dict(dashboard)["fields"][0]["label"] == "Population municipale"
    assert "label" not in config.to_dict(config.from_dict(VALID))["fields"][0]
    raw["fields"][0]["label"] = 3
    assert any(issue.where == "$.fields[0].label" for issue in config.validate(raw))


def test_a_version_1_file_is_migrated_and_an_excluded_empty_text_becomes_missing():
    old = make(formatVersion=1)
    old["components"][0].setdefault("options", {})["exclude"] = ["", "  ", "Total"]
    snapshot = copy.deepcopy(old)
    migrated = config.migrate(old)
    assert old == snapshot and migrated["formatVersion"] == 2
    assert migrated["components"][0]["options"]["exclude"] == ["(vide)", "Total"]


def test_the_saved_file_names_the_format_and_the_plugin_version():
    written = json.loads(config.dumps(config.loads(json.dumps(VALID))))
    assert written["formatVersion"] == 2 and re.fullmatch(r"\d+\.\d+\.\d+", written["pluginVersion"])
