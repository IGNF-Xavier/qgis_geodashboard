"""Curation : traductions, filtres, onglets, tableau de libellés à remplir."""

import json

from qgis_geodashboard_builder.profiles.curation import Curation, load, parse, read_labels, write_labels


def test_translate_exact_then_words_longest_first():
    cur, problems = parse(
        {
            "glossary": {"Mining and quarrying": "Mines et carrières"},
            "words": {"Refugee": "Réfugié", "Palestinian Refugee": "Réfugié palestinien"},
        }
    )
    assert problems == []
    assert cur.translate("mining AND quarrying") == "Mines et carrières"
    assert cur.translate("Palestinian Refugee camps") == "Réfugié palestinien camps"
    assert cur.translate("Refugees") == "Refugees"  # mot entier seulement
    assert "Refugees" in cur.seen


def test_filters_tabs_and_layer_titles():
    cur, _ = parse(
        {
            "drop": ["^Net migration"],
            "layers": {"Labor": "Travail"},
            "tabs": [{"title": "Emploi", "layers": ["Labor", "Employment"]}],
        }
    )
    assert not cur.wanted("Net migration rate") and cur.wanted("Population")
    assert cur.layer_title("Labor Market 2019") == "Travail" and cur.tab_of("Employment X").title == "Emploi"
    assert cur.tab_of("Trade") is None
    keep, _ = parse({"keep": ["^Pop"]})
    assert keep.wanted("Population") and not keep.wanted("Trade")


def test_invalid_keys_are_ignored_never_raise(tmp_path):
    cur, problems = parse(
        {"drop": ["("], "tabs": [{"title": ""}], "maxChartsPerPage": 99, "autre": 1, "title": 3}
    )
    assert cur == Curation() and len(problems) == 5
    (tmp_path / "curation.json").write_text("{pas du json", encoding="utf-8")
    assert load(tmp_path / "curation.json")[0] == Curation() and load(tmp_path / "absent.json")[1] == []


def test_labels_table_roundtrip_keeps_existing_translations(tmp_path):
    seen = {"Mining": None, "Trade": None, "Agriculture": None}
    path = tmp_path / "curation_libelles.csv"
    assert write_labels(path, seen, (("trade", "Commerce"),)) == 3
    text = path.read_text(encoding="utf-8-sig").replace("Mining;", "Mining;Mines")
    path.write_text(text, encoding="utf-8-sig")
    pairs, problems = read_labels(path)
    assert dict(pairs) == {"Mining": "Mines", "Trade": "Commerce"} and problems == []
    (tmp_path / "curation.json").write_text(json.dumps({"title": "T"}), encoding="utf-8")
    cur, _ = load(tmp_path / "curation.json")  # le tableau voisin est lu avec le JSON
    assert cur.translate("Mining") == "Mines" and cur.title == "T"


def test_chart_rules_and_map_choice_are_parsed_and_applied():
    cur, problems = parse(
        {
            "charts": [{"title": "Chômage", "match": ["Unemployment"], "layers": ["Labor"]}],
            "map": {"size": "^Population$", "color": "Taux"},
        }
    )
    assert problems == []
    rule = cur.chart_rules[0]
    assert rule.takes(("Unemployment rate: men",), ("Labor Market 2019",))
    assert not rule.takes(("Unemployment rate",), ("Foreign Trade",)) and not rule.takes(
        ("Exports",), ("Labor",)
    )
    assert cur.pick(cur.map_size, ["Population totale", "Population"]) == "Population"
    assert cur.pick(cur.map_color, ["Densité"]) is None and cur.pick("", ["x"]) is None
    bad, problems = parse({"charts": [{"title": "", "match": ["x"]}], "map": {"size": "("}})
    assert bad == Curation() and len(problems) == 2


def test_card_rules_and_main_chart_limit_are_parsed():
    cur, problems = parse(
        {"cards": [{"match": ["^Net debt"], "layers": ["Economy"], "page": "Économie"}], "mainCharts": 6}
    )
    assert problems == [] and cur.main_charts == 6
    rule = cur.card_rules[0]
    assert rule.page == "Économie" and rule.takes(("Net debt (million)",), ("Structure Economy 2024",))
    assert not rule.takes(("Net debt",), ("Labor Market",))
    bad, problems = parse({"cards": [{"match": []}], "mainCharts": 1})
    assert bad == Curation() and len(problems) == 2
