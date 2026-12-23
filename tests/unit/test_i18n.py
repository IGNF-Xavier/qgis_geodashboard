"""Traduction : chaque texte affiché a sa version anglaise, avec les mêmes emplacements à remplir."""

import ast
import json
import re
from pathlib import Path

from qgis_geodashboard_builder.core import help as guide
from qgis_geodashboard_builder.core import i18n
from qgis_geodashboard_builder.core.present import format_number

PLUGIN = Path(__file__).resolve().parents[2] / "qgis_geodashboard_builder"
FIELD = re.compile(r"(?<!\{)\{(\d+)[^{}]*\}")


def catalogue(name):
    return json.loads((PLUGIN / "i18n" / f"{name}.json").read_text(encoding="utf-8"))


def python_texts():
    """Textes passés à tr() dans le code du plugin."""
    found = {}
    for path in PLUGIN.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr"
                    and node.args and isinstance(node.args[0], ast.Constant)):
                found["|".join(a.value for a in node.args)] = f"{path.name}:{node.lineno}"
    return found


def page_texts():
    """Textes passés à txt() dans les scripts de la page exportée."""
    found = {}
    for path in (PLUGIN / "web").glob("*.js"):
        for match in re.finditer(r'(?<![\w.])txt\(("(?:\\.|[^"\\])*")\)', path.read_text(encoding="utf-8")):
            found[json.loads(match.group(1))] = path.name
    return found


def test_every_displayed_text_has_an_english_version():
    english = catalogue("en")
    missing = {text: place for text, place in python_texts().items() if text not in english}
    assert not missing
    english = catalogue("web_en")
    missing = {text: place for text, place in page_texts().items() if text not in english}
    assert not missing and len(page_texts()) > 100


# mots qui sont aussi des noms de colonnes des tables lues ou écrites : ceux-là restent en français
COLUMNS = {"Valeur", "Entite", "Rang", "Pourcentage", "Court", "Libelle", "Source", "Structure"}


def test_a_translated_text_is_never_looked_up_in_its_french_form():
    """Un libellé traduit à la création et cherché en français ailleurs ferait échouer la version anglaise."""
    english = catalogue("en")
    bare = []
    for path in PLUGIN.rglob("*.py"):
        if "examples" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        wrapped = {id(n.args[0]) for n in ast.walk(tree)
                   if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "tr" and n.args}
        bare += [f"{path.name}:{n.lineno} {n.value}" for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in wrapped
                 and n.value in english and n.value not in COLUMNS]
    assert not bare


def test_translations_keep_the_values_to_fill_in():
    for name in ("en", "web_en"):
        wrong = {source: text for source, text in catalogue(name).items()
                 if sorted(FIELD.findall(source)) != sorted(FIELD.findall(text)) or not text.strip()}
        assert not wrong


def test_english_is_chosen_for_any_interface_that_is_not_french(monkeypatch):
    monkeypatch.delenv(i18n.OVERRIDE, raising=False)
    monkeypatch.setattr(i18n, "_current", "fr")
    i18n.set_language("fr_FR")
    assert i18n.tr("Carte") == "Carte" and format_number(1234.5) == "1\u202f234,5" and not i18n.web_texts()
    i18n.set_language("es_ES")
    assert i18n.tr("Carte") == "Map" and format_number(1234.5) == "1,234.5" and i18n.colon() == ": "
    assert i18n.web_texts()["Motifs"] == "Patterns"


def test_the_english_guide_has_the_same_chapters_as_the_french_one():
    french, english = (guide.chapters(guide.read_guide(PLUGIN / "help" / name))
                       for name in ("guide.md", "guide.en.md"))
    assert [c.level for c in french] == [c.level for c in english]
    numbered = [c.title.split(".")[0] for c in english if c.title[:1].isdigit()]
    assert numbered == [c.title.split(".")[0] for c in french if c.title[:1].isdigit()]
