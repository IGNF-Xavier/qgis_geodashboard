from qgis_geodashboard_builder.core import reuse, wizard
from qgis_geodashboard_builder.core.cleaning import Cleaning
from qgis_geodashboard_builder.core.model import Indicator, Role
from qgis_geodashboard_builder.core.wizard import MapChoice, Saved


def saved(**changes) -> Saved:
    base = Saved(
        "Modèle", "communes", MapChoice("TAUX", "choropleth", "POP"), ["REGION", "DEPT"], None, "single", {},
        [], "SOURCE", Cleaning(), {"TAUX": Role.RATE, "POP": Role.COUNT, "VIEUX": Role.MEASURE},
        {"TAUX", "VIEUX"},
        [Indicator("pop", "Population", "sum", field="POP"),
         Indicator("emp", "Emplois", "sum", field="EMPLOIS"),
         Indicator("h", "Hommes", "sum", field="H", dataset="s2")],
        [{"kind": "bar", "category": "REGION", "indicator": "pop"},
         {"kind": "bar", "category": "REGION", "indicator": "emp", "title": "Emplois"},
         {"kind": "stacked", "category": "REGION", "title": "Activités",
          "series": [{"label": "Commerce", "field": "COM"}, {"label": "Industrie", "field": "IND"}]},
         {"kind": "pyramid", "dataset": "s2", "title": "Pyramide",
          "bands": [{"label": "0-9", "left": "H0", "right": "F0"}, {"label": "10-19", "left": "H1",
                                                                      "right": "F1"}]}],
        [{"id": "s2", "name": "pyramide", "join_field": "REG", "join_to": "REGION"}])
    for key, value in changes.items():
        setattr(base, key, value)
    return base


MAIN = {"TAUX", "POP", "REGION", "DEPT", "SOURCE", "COM", "IND"}
TABLE = {"REG", "H", "H0", "F0", "H1", "F1"}


def test_a_model_applied_to_data_of_the_same_structure_is_restored_whole():
    adapted, gaps = reuse.adapt(saved(cards=[c for c in saved().cards if c.id != "emp"],
                                      charts=[c for c in saved().charts if c.get("title") != "Emplois"]),
                                {None: MAIN, "s2": TABLE})
    assert gaps == [] and reuse.summary(gaps) == "Tout le modèle est restitué."
    assert adapted.choice.variable == "TAUX" and len(adapted.charts) == 3 and adapted.tables[0]["join_to"]
    assert adapted.roles == {"TAUX": Role.RATE, "POP": Role.COUNT} and adapted.confirmed == {"TAUX"}


def test_each_element_that_needs_missing_data_is_named():
    adapted, gaps = reuse.adapt(saved(), {None: MAIN - {"DEPT", "IND", "SOURCE"}, "s2": TABLE - {"H1"}})
    text = [str(g) for g in gaps]
    assert "Carte de chiffres « Emplois » : non restitué — champ absent : EMPLOIS" in text
    assert ("Graphique « Emplois » : non restitué — "
            "la carte de chiffres qu'il représente n'est pas restituée") in text
    assert "Graphique « Activités » : restitué en partie — champ absent : IND" in text
    assert "Graphique « Pyramide » : restitué en partie — champ absent : H1" in text
    assert "Filtre « DEPT » : non restitué — champ absent" in text
    assert "Sources citées : non restitué — champ absent : SOURCE" in text
    assert [c["series"] for c in adapted.charts if c.get("title") == "Activités"] == [
        [{"label": "Commerce", "field": "COM"}]]
    assert [len(c["bands"]) for c in adapted.charts if c.get("title") == "Pyramide"] == [1]
    assert adapted.filter_fields == ["REGION"] and adapted.citation_field is None
    assert [c.id for c in adapted.cards] == ["pop", "h"]
    assert "2 en partie" in reuse.summary(gaps)


def test_a_missing_map_field_lets_the_editor_propose_another_map():
    adapted, gaps = reuse.adapt(saved(), {None: MAIN - {"POP"}, "s2": TABLE})
    assert adapted.choice is None and any(g.element == "Carte « TAUX »" for g in gaps)
    no_map, gaps = reuse.adapt(saved(choice=MapChoice(None, wizard.NO_MAP)), {None: MAIN, "s2": TABLE})
    assert no_map.choice.template == wizard.NO_MAP


def test_a_missing_table_removes_what_it_fed_and_a_lost_join_is_reported():
    adapted, gaps = reuse.adapt(saved(), {None: MAIN, "s2": None})
    assert adapted.tables == [] and [c.id for c in adapted.cards] == ["pop"]
    assert not any(c.get("dataset") for c in adapted.charts)
    assert gaps[0].element == "Table « pyramide »"
    adapted, gaps = reuse.adapt(saved(), {None: MAIN - {"REGION"}, "s2": TABLE})
    assert adapted.tables[0]["join_field"] is None
    assert any(g.element == "Jointure de « pyramide »" and g.partial for g in gaps)
    assert not any(c.get("category") == "REGION" for c in adapted.charts)


def test_model_images_travel_with_the_model(tmp_path):
    import os

    from qgis_geodashboard_builder.core.model import Component
    from qgis_geodashboard_builder.core.reuse import locate_images, relative_images
    folder = tmp_path / "modeles"
    (folder / "img").mkdir(parents=True)
    logo = folder / "img" / "logo.png"
    logo.write_bytes(b"x")
    components = [Component("image-1", "image", {"file": str(logo)}), Component("t", "text", {"text": "a"})]
    relative_images(components, str(folder))
    assert components[0].options["file"] == "img/logo.png"
    other = tmp_path / "ailleurs"                              # modèle copié sur un autre poste
    (other / "img").mkdir(parents=True)
    (other / "img" / "logo.png").write_bytes(b"x")
    decor = [{"id": "image-1", "type": "image", "options": {"file": "img/logo.png"}, "page": "main"},
             {"id": "image-2", "type": "image", "options": {"file": "C:/perdu/carte.png"}, "page": "main"}]
    found, gaps = locate_images(decor, str(other), os.path.isfile)
    assert found[0]["options"]["file"] == os.path.normpath(str(other / "img" / "logo.png"))
    assert [g.element for g in gaps] == ["Image « carte.png »"] and gaps[0].partial
    assert decor[0]["options"]["file"] == "img/logo.png"            # entrée non modifiée


def test_tables_and_filters_placed_in_a_tab_keep_the_fields_their_table_still_has():
    decor = [{"id": "table-1", "type": "table", "page": "t1",
              "options": {"dataset": "s2", "fields": ["REG", "AGE"]}},
             {"id": "filter-1", "type": "filter", "page": "t1",
              "options": {"dataset": "s2", "fields": ["H"]}},
             {"id": "table-2", "type": "table", "page": "t1", "options": {"fields": ["REGION", "H"]}}]
    adapted, gaps = reuse.adapt(saved(decor=decor), {None: MAIN, "s2": TABLE})
    options = {d["id"]: d["options"] for d in adapted.decor}
    assert options == {"table-1": {"dataset": "s2", "fields": ["REG"]},
                       "filter-1": {"dataset": "s2", "fields": ["H"]},
                       "table-2": {"fields": ["REGION"]}}
    assert {g.element for g in gaps if g.element.startswith("Tableau")} == \
        {"Tableau « REG, AGE »", "Tableau « REGION, H »"}
    adapted, gaps = reuse.adapt(saved(decor=decor), {None: MAIN, "s2": None})
    assert [d["id"] for d in adapted.decor] == ["table-2"]


def test_tabs_and_frames_follow_the_charts_that_survive_and_empty_tabs_are_removed():
    from qgis_geodashboard_builder.core.layout import Frame
    model = saved(
        cards=[c for c in saved().cards if c.id != "emp"],
        tabs=[{"id": "a", "title": "Population", "components": ["chart", "chart-2"]},
              {"id": "b", "title": "Emploi", "components": ["chart-3"]},
              {"id": "c", "title": "Âges", "components": ["chart-4", "chart-3"]},
              {"id": "sources", "title": "Sources", "components": ["sources"]}],
        frames={"a": {"chart": Frame(0, 0, 6, 4), "chart-2": Frame(6, 0, 6, 4)},
                "b": {"chart-3": Frame(0, 0, 12, 4)}, "c": {"chart-4": Frame(0, 0, 12, 4)}})
    adapted, gaps = reuse.adapt(model, {None: MAIN - {"COM", "IND"}, "s2": TABLE})
    # « Emplois » (chart-2) et l'empilé (chart-3) manquent de champs : seuls chart et chart-4 restent
    assert [c.get("title") or c.get("kind") for c in adapted.charts][:1] == ["bar"]
    ids = {t["id"]: t["components"] for t in adapted.tabs}
    assert "b" not in ids and ids["a"] == ["chart"] and ids["sources"] == ["sources"]
    assert ids["c"] == ["chart-2"]                           # l'ancien chart-4 est devenu chart-2
    assert set(adapted.frames) == {"a", "c"} and set(adapted.frames["c"]) == {"chart-2"}
    assert any("Onglet « Emploi »" in str(g) for g in gaps)
