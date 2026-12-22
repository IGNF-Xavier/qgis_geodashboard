"""Niveaux géographiques : déclaration, arbre, niveau absent, agrégation."""

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.hierarchy import (
    build_tree,
    check,
    level_fields,
    main_fields,
    unit_values,
)
from qgis_geodashboard_builder.core.model import Dashboard, Indicator, Source

SPEC = {
    "rootLabel": "Pays", "finest": {"label": "Commune", "name": "nom"},
    "levels": [{"id": "reg", "label": "Région", "layerName": "r", "code": "code", "name": "nom"},
               {"id": "dep", "label": "Département", "layerName": "d", "code": "code", "name": "nom"},
               {"id": "epci", "label": "Intercommunalité", "layerName": "e", "code": "code", "name": "nom"}],
    "paths": [{"id": "admin", "finestParent": "dep",
               "steps": [{"level": "reg"}, {"level": "dep", "parent": "reg"}]},
              {"id": "interco", "finestParent": "epci", "steps": [{"level": "epci"}]}],
    "notAggregable": ["median"],
}
LEVELS = {"reg": {"code": ["R1", "R2"], "nom": ["Nord", "Sud"]},
          "dep": {"code": ["1", "2", "3"], "nom": ["A", "B", "C"], "reg": ["R1", "R1", "R9"]},
          "epci": {"code": ["E1"], "nom": ["Plaine"]}}
MAIN = {"nom": ["a", "b", "c", "d"], "dep": [1.0, "1", "2", "3"], "epci": ["E1", None, "NR", "E1"],
        "pop": [10, 20, 30, 40], "surf": [1, 1, 2, 4], "median": [5, 7, 9, 11]}


def test_declaration_is_checked():
    assert check(SPEC) == []
    assert check({"levels": []})
    broken = dict(SPEC, paths=[{"id": "x", "finestParent": "dep",
                                "steps": [{"level": "reg"}, {"level": "dep"}]}])
    assert any("parent" in message for _where, message in check(broken))


def test_tree_groups_what_has_no_parent_so_that_nothing_disappears():
    tree = build_tree(SPEC, LEVELS, MAIN)
    assert tree.errors == []
    assert tree.levels["reg"].names == ["Nord", "Sud", "Sans région"]
    regions, departments = tree.rows[0]
    assert departments == [0, 0, 1, 2] and regions == [0, 0, 0, 2]
    assert tree.levels["epci"].names == ["Plaine", "Sans intercommunalité"]
    assert tree.rows[1][0] == [0, 1, 1, 0]
    text = " ".join(tree.warnings)
    assert "parent(s) introuvable(s)" in text and "sans « Intercommunalité »" in text
    assert "1 unité(s) sans « Commune »" in text                     # la région Sud


def test_duplicate_and_empty_codes_block():
    levels = dict(LEVELS, reg={"code": ["R1", "R1", ""], "nom": ["a", "b", "c"]})
    errors = build_tree(SPEC, levels, MAIN).errors
    assert any("double" in e for e in errors) and any("vide" in e for e in errors)


def test_sums_and_ratios_are_exact_and_medians_come_from_the_level():
    tree = build_tree(SPEC, LEVELS, MAIN)
    units = len(tree.levels["dep"].codes)
    rows = tree.rows[0][1]
    assert unit_values(Indicator("p", "", "sum", field="pop"), MAIN, rows, units) == [30, 30, 40]
    density = Indicator("d", "", "ratio", numerator="pop", denominator="surf")
    assert unit_values(density, MAIN, rows, units) == [15, 15, 10]
    median = Indicator("m", "", "median", field="median")
    assert unit_values(median, MAIN, rows, units, additive=False) == [None, None, None]
    assert unit_values(median, MAIN, rows, units, provided=[6, None, 11], additive=False) == [6, None, 11]


def test_the_hierarchy_is_saved_with_the_dashboard():
    d = Dashboard("t", sources=[Source("s1", "c")], hierarchy=SPEC)
    assert config.loads(config.dumps(d)).hierarchy == SPEC


def test_a_parent_can_be_read_from_the_finest_layer():
    spec = dict(SPEC, paths=[{"id": "admin", "finestParent": "dep",
                              "steps": [{"level": "reg"}, {"level": "dep", "parent": "@finest:region"}]}])
    levels = dict(LEVELS, dep={"code": ["1", "2", "3"], "nom": ["A", "B", "C"]})
    main = dict(MAIN, region=["R1", "R1", "R2", None])
    assert check(spec) == [] and main_fields(spec) == ["nom", "dep", "region"]
    assert level_fields(spec, "dep") == ["code", "nom"]
    tree = build_tree(spec, levels, main)
    assert tree.levels["reg"].names == ["Nord", "Sud", "Sans région"]      # C : ses communes n'en citent pas
    assert [tree.parents[0][1][u] for u in range(3)] == [0, 1, 2] and tree.rows[0][0] == [0, 0, 1, 2]
    assert not any("plusieurs" in w for w in tree.warnings)

    mixed = build_tree(spec, levels, dict(main, region=["R1", "R2", "R2", "R9"]))
    assert mixed.rows[0][0][:2] == [0, 0]                                  # un seul parent par département
    text = " ".join(mixed.warnings)
    assert "plusieurs « Région » (ex. A : R1, R2)" in text and "1 « Commune »" in text and "R9" in text
    assert check(dict(spec, paths=[{**spec["paths"][0],
                                    "steps": [{"level": "reg"}, {"level": "dep", "parent": "@finest:"}]}]))
