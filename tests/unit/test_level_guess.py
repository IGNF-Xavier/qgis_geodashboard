from qgis_geodashboard_builder.core.hierarchy import GEOMETRY, build_tree, geometry_links, main_fields
from qgis_geodashboard_builder.core.level_guess import (
    guess_code,
    guess_name,
    guess_parent,
    looks_like_a_rate,
)


def test_code_and_name_are_proposed_from_the_values():
    columns = {"population": [10, 20, 30], "nom": ["Nord", "Sud", "Est"], "code_dep": ["01", "02", "03"]}
    assert guess_code(columns) == "code_dep" and guess_name(columns) == "nom"
    assert guess_code({"NAME": ["a", "b"], "INSEE_REG": [11, 24]}) == "INSEE_REG"


def test_the_parent_field_is_the_one_whose_values_are_parent_codes():
    child = {"nom": ["a", "b", "c"], "dep": ["01", "01", "02"], "actifs": [1, 2, 2]}
    assert guess_parent(child, ["01", "02"], hints=("Département",)) == "dep"
    assert guess_parent({"RATT": ["N", "S", "S"]}, ["N", "S"]) == "RATT"


def test_small_numbers_found_by_chance_do_not_make_a_parent_field():
    assert guess_parent({"rang": [1, 2, 1, 2]}, [1, 2], hints=("Région",)) == GEOMETRY
    assert guess_parent({"code_region": ["x", "y", "z"]}, ["1", "2"]) == GEOMETRY


def test_rates_are_recognised_by_their_name():
    assert looks_like_a_rate("REVENU_MEDIAN") and looks_like_a_rate("taux_chomage")
    assert not looks_like_a_rate("POP_2024")


def test_a_parent_found_by_geometry_is_a_computed_column():
    spec = {"finest": {"label": "Commune", "name": "nom"},
            "levels": [{"id": "r", "label": "Région", "layerName": "r", "code": "code", "name": "nom"}],
            "paths": [{"id": "p", "steps": [{"level": "r"}], "finestParent": GEOMETRY}]}
    assert main_fields(spec) == ["nom"] and geometry_links(spec) == [(None, "r")]
    tree = build_tree(spec, {"r": {"code": ["N", "S"], "nom": ["Nord", "Sud"]}},
                      {"nom": ["a", "b"], f"{GEOMETRY}:r": ["S", "N"]})
    assert tree.rows[0][0] == [1, 0] and not tree.errors and not tree.warnings
