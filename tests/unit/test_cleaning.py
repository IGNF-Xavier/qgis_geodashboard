import pytest

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.cleaning import (
    Cleaning,
    analyze,
    apply_cleaning,
    classify_text,
    convert_text,
    humanizable,
    humanize_label,
    parse_codes,
    parse_number,
    parse_texts,
    suspect_sentinels,
    text_key,
)
from qgis_geodashboard_builder.core.model import Dashboard, Source
from qgis_geodashboard_builder.core.profiler import Kind, profile_column


@pytest.mark.parametrize("text, expected", [
    ("1352.0", 1352.0), (" 12,5 ", 12.5), ("1 352", 1352.0), ("1 352,5", 1352.5), ("-3", -3.0),
    ("+4.25", 4.25), ("abc", None), ("", None), ("1,234", None), ("007", None), ("1.2.3", None),
    ("12%", None), ("1e5", None),
])
def test_parse_number(text, expected):
    assert parse_number(text) == expected


def test_text_columns_are_classified_with_care():
    assert classify_text(["1", "2.5", None, "", "-"]) == "numeric"
    assert classify_text(["1", "x1"]) == "no"
    assert classify_text(["001", "002"]) == "no"          # des codes, pas des nombres
    assert classify_text(["12,5", "1,234"]) == "ambiguous"
    assert classify_text([1, 2]) == "no" and classify_text([None, None]) == "no"
    assert classify_text(["1", 2]) == "no"


def test_conversion_keeps_missing_markers_as_none():
    assert convert_text(["1", "n/a", "", "2,5", None]) == [1.0, None, None, 2.5, None]


def test_sentinels_are_found_only_outside_the_range_of_other_values():
    values = [10, 20, -999999, 30, -999999, None]
    assert suspect_sentinels(values) == {-999999.0: 2}
    assert suspect_sentinels([5, 999, 40]) == {999.0: 1}
    assert suspect_sentinels([5, 999, 4000]) == {}          # 999 est dans la plage : une vraie valeur
    assert suspect_sentinels([1, 2, 3]) == {}
    assert suspect_sentinels([-99, 1, 2]) == {}             # deux chiffres : trop ambigu
    assert suspect_sentinels([-999999.0] * 4) == {-999999.0: 4}
    assert suspect_sentinels([True, False, 9999]) == {9999.0: 1}


def test_analyze_groups_codes_across_columns_and_sees_through_text():
    columns = {"a": [1.0, -999999.0, 3.0], "b": ["4", "-999999", "6"], "c": [-999999.0, -999999.0, -999999.0],
               "nom": ["x", "y", "z"], "id": ["001", "002", "003"], "d": ["1,234", "2", "3"]}
    proposal = analyze(columns)
    finding = proposal.sentinels[0]
    assert finding.code == -999999.0 and finding.count == 5 and finding.columns == ("a", "b", "c")
    assert finding.on_by_default
    assert set(proposal.numeric_text) == {"b"} and proposal.ambiguous == ("d",)
    assert proposal.default() == Cleaning((-999999.0,), ("b",))


def test_short_positive_codes_are_listed_but_off_by_default():
    proposal = analyze({"a": [5, 999, 40]})
    assert proposal.sentinels[0].code == 999.0 and not proposal.sentinels[0].on_by_default
    assert proposal.default().missing_values == ()


def test_apply_cleaning_replaces_converts_and_reports_without_touching_input():
    columns = {"a": [1.0, -999999.0], "b": ["4", "-999999"], "n": ["x", "-999999"]}
    out, report = apply_cleaning(columns, Cleaning((-999999.0,), ("b",)))
    assert out == {"a": [1.0, None], "b": [4.0, None], "n": ["x", "-999999"]}
    assert columns["a"] == [1.0, -999999.0] and columns["b"] == ["4", "-999999"]
    assert report.replaced == {-999999.0: 2} and report.converted == ("b",)
    assert any("-999999" in m for m in report.messages())


def test_empty_cleaning_changes_nothing():
    columns = {"a": [1.0, -999999.0], "b": ["4", "5"]}
    out, report = apply_cleaning(columns, Cleaning())
    assert out == columns and report.messages() == [] and Cleaning().is_empty()


def test_text_is_not_converted_unless_chosen_or_if_it_became_unsafe():
    out, _ = apply_cleaning({"b": ["4", "5"]}, Cleaning())
    assert out["b"] == ["4", "5"]
    out, report = apply_cleaning({"b": ["4", "abc"]}, Cleaning((), ("b",)))
    assert out["b"] == ["4", "abc"] and report.converted == ()


def test_profile_after_cleaning_is_not_distorted_by_the_code():
    raw = [10.0, 20.0, 30.0, -999999.0, -999999.0, 40.0]
    before = profile_column("v", raw)
    after = profile_column("v", apply_cleaning({"v": raw}, Cleaning((-999999.0,)))[0]["v"])
    assert before.minimum == -999999.0 and after.minimum == 10.0 and after.nulls == 2
    only = apply_cleaning({"v": [-999999.0] * 3}, Cleaning((-999999.0,)))[0]["v"]
    assert profile_column("v", only).kind is Kind.EMPTY


def test_choices_survive_the_configuration_round_trip():
    dashboard = Dashboard("T", sources=[Source("s1", "c")], missing_values=[-999999.0],
                          numeric_text=["b"])
    raw = config.to_dict(dashboard)
    assert raw["missingValues"] == [-999999.0] and raw["numericText"] == ["b"]
    assert config.validate(raw) == [] and config.loads(config.dumps(dashboard)) == dashboard
    assert "missingValues" not in config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))


@pytest.mark.parametrize("key, bad", [("missingValues", ["a"]), ("missingValues", [True]),
                                      ("missingValues", "x"), ("numericText", [1]), ("numericText", [""])])
def test_invalid_cleaning_choices_are_rejected(key, bad):
    raw = config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))
    raw[key] = bad
    assert any(i.code == "bad_value" for i in config.validate(raw))


def test_known_codes_are_found_even_if_not_made_of_nines():
    columns = {"a": [10.0, -32765.0, 30.0, -998.0], "b": [1.0, -32765.0, 2.0, 3.0]}
    proposal = analyze(columns, official=(-999999.0, -32765.0), suggested=(-998.0,))
    by_code = {f.code: f for f in proposal.sentinels}
    assert by_code[-32765.0].origin == "official" and by_code[-32765.0].count == 2
    assert by_code[-32765.0].on_by_default and by_code[-32765.0].columns == ("a", "b")
    assert by_code[-998.0].origin == "suggested" and not by_code[-998.0].on_by_default
    assert -999999.0 not in by_code                      # absent des données : rien à proposer
    assert proposal.default().missing_values == (-32765.0,)


def test_official_origin_wins_over_detection_and_unknown_codes_stay_detected():
    proposal = analyze({"a": [1.0, 2.0, -999999.0, -9999.0]}, official=(-999999.0,))
    origins = {f.code: f.origin for f in proposal.sentinels}
    assert origins == {-999999.0: "official", -9999.0: "detected"}


@pytest.mark.parametrize("text, codes, refused", [
    ("-9999, 99999", (-9999.0, 99999.0), ()), ("-1;-2  -3", (-1.0, -2.0, -3.0), ()),
    ("", (), ()), ("  ", (), ()), ("abc, 5", (5.0,), ("abc",)), ("nan inf 7", (7.0,), ("nan", "inf")),
    ("-9999, -9999.0", (-9999.0,), ()), ("1e3", (1000.0,), ()),
])
def test_manual_codes_are_parsed_leniently_but_never_silently(text, codes, refused):
    assert parse_codes(text) == (codes, refused)


@pytest.mark.parametrize("a, b", [("No Information", "noInformation"), ("NOT_APPLICABLE", "notApplicable"),
                                  (" n/a ", "N/A"), ("no-information", "No Information")])
def test_text_keys_ignore_case_and_separators(a, b):
    assert text_key(a) == text_key(b)


def test_text_keys_keep_real_codes_apart():
    assert text_key("NA") != text_key("n/a")                 # NA = Namibie, pas « non applicable »
    assert text_key("none") != text_key("noInformation")


def test_manual_texts_are_split_on_semicolons_and_deduplicated():
    assert parse_texts("inconnu; non renseigné ;; Inconnu") == ("inconnu", "non renseigné")
    assert parse_texts("") == () and parse_texts(" ; ") == ()


def test_known_missing_texts_are_proposed_on_and_spellings_are_grouped():
    columns = {"cat": ["a", "noInformation", "b", "No Information", "noInformation"],
               "kind": ["x", "y", "Not Applicable", "x", "y"], "pays": ["NA", "FR", "DE", "FR", "NA"]}
    proposal = analyze(columns)
    by_text = {t.text: t for t in proposal.texts}
    assert set(by_text) == {"noInformation", "Not Applicable"}       # graphie la plus fréquente
    assert by_text["noInformation"].count == 3 and by_text["noInformation"].columns == ("cat",)
    assert all(t.on_by_default and t.origin == "known" for t in proposal.texts)
    assert proposal.default().missing_texts == ("noInformation", "Not Applicable")
    assert "NA" not in {t.text for t in proposal.texts}              # un code pays n'est pas un manquant


def test_adapter_texts_are_official_or_suggested_and_listed_only_when_present():
    columns = {"a": ["x", "Inconnu", "y"], "b": ["x", "ND", "y"]}
    proposal = analyze(columns, official_texts=("inconnu",), suggested_texts=("ND", "absent"))
    by_text = {t.text: t for t in proposal.texts}
    assert by_text["Inconnu"].origin == "official" and by_text["ND"].origin == "suggested"
    assert "absent" not in by_text and not by_text["ND"].on_by_default
    assert proposal.default().missing_texts == ("Inconnu",)


def test_numeric_text_is_still_recognised_with_missing_texts_inside():
    columns = {"n": ["12", "noInformation", "7,5", "3"]}
    assert analyze(columns).numeric_text == ("n",)
    cleaned, report = apply_cleaning(columns, analyze(columns).default())
    assert cleaned["n"] == [12.0, None, 7.5, 3.0] and report.converted == ("n",)
    assert report.replaced_texts == {"noInformation": 1}


def test_apply_replaces_texts_in_any_spelling_and_reports_them():
    columns = {"a": ["x", "No Information", "noInformation", None], "b": [1.0, 2.0, 3.0, 4.0]}
    cleaned, report = apply_cleaning(columns, Cleaning(missing_texts=("noInformation",)))
    assert cleaned["a"] == ["x", None, None, None] and cleaned["b"] == columns["b"]
    assert report.replaced_texts == {"noInformation": 2} and not Cleaning(missing_texts=("x",)).is_empty()
    assert any("noInformation" in m and "texte" in m for m in report.messages())
    assert columns["a"][1] == "No Information"                      # entrée intacte


def test_categorical_profile_loses_the_fake_category_after_cleaning():
    raw = ["a", "b", "noInformation", "a", "noInformation", "b", "a"]
    before = profile_column("c", raw)
    cleaned = apply_cleaning({"c": raw}, Cleaning(missing_texts=("noInformation",)))[0]["c"]
    after = profile_column("c", cleaned)
    assert before.distinct == 3 and after.distinct == 2 and after.nulls == 2
    assert all(value != "noInformation" for value, _ in after.top_values)


def test_missing_texts_survive_the_configuration_round_trip():
    dashboard = Dashboard("T", sources=[Source("s1", "c")], missing_texts=["noInformation"])
    raw = config.to_dict(dashboard)
    assert raw["missingTexts"] == ["noInformation"] and config.validate(raw) == []
    assert config.loads(config.dumps(dashboard)) == dashboard
    assert "missingTexts" not in config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))


@pytest.mark.parametrize("bad", [[1], [""], ["  "], "x", {"a": 1}])
def test_invalid_missing_texts_are_rejected(bad):
    raw = config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))
    raw["missingTexts"] = bad
    assert any(i.code == "bad_value" and i.where == "$.missingTexts" for i in config.validate(raw))


@pytest.mark.parametrize("value, label", [
    ("manufacturingProcessing", "Manufacturing processing"), ("intact", "Intact"),
    ("nativeOriginal", "Native original"), ("iso6393Language", "Iso6393 language"),
    ("a", "A"), ("powerGenerationPlant", "Power generation plant")])
def test_humanize_label(value, label):
    assert humanize_label(value) == label


def test_camel_case_columns_are_recognised_and_single_words_allowed():
    values = ["manufacturingProcessing", "utilities", None, "resourceExtraction", "utilities"]
    assert humanizable(values) == {"manufacturingProcessing": "Manufacturing processing",
                                   "utilities": "Utilities", "resourceExtraction": "Resource extraction"}


@pytest.mark.parametrize("values", [
    ["Paris", "Lyon", "Nantes"],                                  # noms propres
    ["utilities", "intact", "other"],                              # aucun camelCase : rien à faire
    ["fooBar", "Foo Bar"], ["fooBar", "foo_bar"],                  # pas des identifiants
    ["fooBar", 3], [1.0, 2.0], [None, None], [],
    ["a-b", "fooBar"], ["GDPByActivity", "fooBar"],               # majuscule initiale : hors règle
    ["ab12", "xY9", "Za"],
])
def test_humanize_leaves_names_codes_sentences_and_numbers_alone(values):
    assert humanizable(values) == {}


def test_humanize_refuses_collisions_and_long_value_lists():
    assert humanizable(["fooBar", "foobar"]) == {"fooBar": "Foo bar", "foobar": "Foobar"}   # distincts : ok
    assert humanizable(["fooBar", "fooBAR"]) == {}                  # même libellé « Foo bar » : on s'abstient
    many = [f"item{i}Value" for i in range(60)]
    assert humanizable(many) == {}                                  # trop de valeurs : noms, pas modalités
    assert humanizable(many[:10]) != {}


def test_analyze_proposes_humanizing_after_missing_texts_are_removed():
    columns = {"amc": ["manufacturingProcessing", "noInformation", "utilities", "resourceExtraction"],
               "nom": ["Paris", "Lyon", "Nantes", "Lille"], "num": ["1", "2", "3", "4"]}
    proposal = analyze(columns)
    assert proposal.humanize == ("amc",)                            # « noInformation » n'empêche rien
    assert proposal.humanize_examples == (("manufacturingProcessing", "Manufacturing processing"),)
    assert proposal.default().humanize == ("amc",)


def test_apply_humanizes_only_chosen_fields_and_keeps_missing_values():
    columns = {"amc": ["manufacturingProcessing", None, "utilities"], "autre": ["fooBar", "bazQux", "x"]}
    cleaned, report = apply_cleaning(columns, Cleaning(humanize=("amc",)))
    assert cleaned["amc"] == ["Manufacturing processing", None, "Utilities"]
    assert cleaned["autre"] == columns["autre"] and report.humanized == ("amc",)
    assert any("camelCase" in m for m in report.messages())
    assert columns["amc"][0] == "manufacturingProcessing" and not Cleaning(humanize=("a",)).is_empty()


def test_humanizing_is_ignored_if_the_column_no_longer_qualifies():
    cleaned, report = apply_cleaning({"v": ["Paris", "fooBar"]}, Cleaning(humanize=("v",)))
    assert cleaned["v"] == ["Paris", "fooBar"] and report.humanized == ()


def test_humanizing_combines_with_missing_texts():
    columns = {"amc": ["manufacturingProcessing", "noInformation", "utilities"]}
    cleaned, _ = apply_cleaning(columns, analyze(columns).default())
    assert cleaned["amc"] == ["Manufacturing processing", None, "Utilities"]


def test_legend_categories_become_readable_in_the_profile():
    raw = ["manufacturingProcessing", "utilities", "manufacturingProcessing", "resourceExtraction"]
    cleaned = apply_cleaning({"c": raw}, Cleaning(humanize=("c",)))[0]["c"]
    assert dict(profile_column("c", cleaned).top_values)["Manufacturing processing"] == 2


def test_humanize_choice_survives_the_configuration_round_trip():
    dashboard = Dashboard("T", sources=[Source("s1", "c")], humanize=["amc"])
    raw = config.to_dict(dashboard)
    assert raw["humanizeLabels"] == ["amc"] and config.validate(raw) == []
    assert config.loads(config.dumps(dashboard)) == dashboard
    assert "humanizeLabels" not in config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))


@pytest.mark.parametrize("bad", [[1], [""], "x", {"a": 1}])
def test_invalid_humanize_choice_is_rejected(bad):
    raw = config.to_dict(Dashboard("T", sources=[Source("s1", "c")]))
    raw["humanizeLabels"] = bad
    assert any(i.code == "bad_value" and i.where == "$.humanizeLabels" for i in config.validate(raw))


def test_carry_over_keeps_the_users_decisions_and_defaults_new_findings():
    from qgis_geodashboard_builder.core.cleaning import (
        Cleaning,
        Proposal,
        SentinelFinding,
        TextFinding,
        carry_over,
    )

    old = Proposal(
        sentinels=(SentinelFinding(-999999.0, 3, ("A",), ""),
                   SentinelFinding(-998.0, 2, ("A",), "suggested")),
        texts=(TextFinding("inconnu", 2, ("B",), ""),), numeric_text=("C",), humanize=("D",))
    kept = Cleaning((-998.0,), (), (), ("D",))       # décoche -999999 et le texte, coche -998
    new = Proposal(
        sentinels=(SentinelFinding(-999999.0, 3, ("A",), ""),
                   SentinelFinding(-998.0, 2, ("A",), "suggested"),
                   SentinelFinding(-32765.0, 1, ("A",), "official")),
        texts=(TextFinding("inconnu", 2, ("B",), ""), TextFinding("n/a", 1, ("B",), "")),
        numeric_text=("C",), humanize=("D",))
    result = carry_over(old, kept, new)
    assert result.missing_values == (-998.0, -32765.0)     # -999999 reste décoché ; le nouveau : défaut
    assert result.missing_texts == ("n/a",)                # « inconnu » reste décoché ; « n/a » : défaut
    assert result.numeric_text == () and result.humanize == ("D",)
    fresh = carry_over(Proposal(), Cleaning(), new)         # rien de vu avant : tous les défauts
    assert fresh == new.default()
