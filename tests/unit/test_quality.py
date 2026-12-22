"""Rapport de qualité : contrôles génériques, export CSV et HTML."""

from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.core.quality import HEADERS, Table, report, to_csv, to_html


def table(**kwargs):
    columns = {"NOM": ["a", "b", "c", "c", None], "H": [1, 2, 3, 3, 5], "F": [2, 3, 4, 4, 6],
               "TOTAL": [3, 5, 9, 9, 11], "TAUX": [10, 120, -999999, -999999, None],
               "VIDE": [None] * 5}
    roles = {"NOM": Role.NAME, "H": Role.COUNT, "F": Role.COUNT, "TOTAL": Role.COUNT, "TAUX": Role.RATE,
             "VIDE": Role.UNKNOWN}
    return Table("zones <b>", columns, roles, **kwargs)


def themes(findings):
    return {f.theme for f in findings}


def test_each_problem_is_reported_once_with_its_layer():
    findings = report([table(geometry={"empty": 1, "invalid": 2, "duplicate": 0, "no_crs": 0})])
    assert themes(findings) >= {"Valeurs manquantes", "Codes d'absence", "Totaux", "Pourcentages",
                                "Doublons", "Géométries", "Sources", "Unités", "Années"}
    total = next(f for f in findings if f.theme == "Totaux")
    assert "« TOTAL »" in total.text and "2 ligne(s)" in total.text and "« c »" in total.text
    assert [f.ref for f in findings][:2] == ["Q01", "Q02"]
    assert [f.severity for f in findings] == sorted([f.severity for f in findings],
                                                    key=["Majeur", "Modéré", "Mineur"].index)
    assert all(f.layers == "zones <b>" for f in findings)


def test_a_total_row_that_does_not_add_up():
    data = Table("âges", {"C": ["0-9", "10+", "Total"], "V": [10, 20, 45]},
                 {"C": Role.NOMINAL, "V": Role.COUNT}, sources=["INS 2024"], units={"V": "hab."},
                 years={"V": "2024"})
    findings = report([data])
    assert [f.theme for f in findings] == ["Totaux"] and "vaut 45" in findings[0].text


def test_clean_data_gives_an_empty_report():
    data = Table("ok", {"NOM": ["a", "b", "c"], "POP": [1, 2, 3]}, {"NOM": Role.NAME, "POP": Role.COUNT},
                 sources=["INS"], units={"POP": "hab."}, years={"POP": "2024"},
                 geometry={"empty": 0, "invalid": 0, "duplicate": 0, "no_crs": 0})
    assert report([data]) == []
    assert "Aucun problème" in to_html([], "t", [data])


def test_exports_escape_their_content():
    findings = report([table()])
    text = to_csv([*findings])
    assert text.splitlines()[0] == ";".join(HEADERS) and len(text.splitlines()) == len(findings) + 1
    page = to_html(findings, "<script>x</script>", [table()])
    assert "<script>x" not in page and "zones &lt;b&gt;" in page
    findings[0].text = "=cmd()"
    assert "'=cmd()" in to_csv(findings)
