"""Texte mis en forme de l'aperçu : mêmes règles que la page exportée."""

from qgis_geodashboard_builder.core import markup


def test_headings_lists_and_emphasis():
    html = markup.to_html("## Titre\nUne **idée** et *une autre*\n- un\n- deux\n\n1. premier")
    assert html == ("<h3>Titre</h3><p>Une <b>idée</b> et <i>une autre</i></p>"
                    "<ul><li>un</li><li>deux</li></ul><ol><li>premier</li></ol>")


def test_text_is_never_markup_of_its_own():
    assert markup.to_html("<script> & [site](https://example.org)") == (
        "<p>&lt;script&gt; &amp; <u>site</u></p>")


def test_names_and_facts_drop_the_marks():
    assert markup.first_line("\n## **Présentation** du [territoire](https://example.org)\nsuite") == (
        "Présentation du territoire")
    assert markup.first_line("") == ""
    assert markup.facts("Territoire : 6 entités\n\nSans libellé") == [
        ("Territoire", "6 entités"), ("", "Sans libellé")]
