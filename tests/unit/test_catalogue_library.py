import pytest

from qgis_geodashboard_builder.core import catalogue, library
from qgis_geodashboard_builder.core.model import Dashboard, Indicator, Source


def test_builtin_suggestions_cover_families_and_pair_fields():
    names = ["POP", "SURFACE_KM2", "MEN", "REV_2009", "REV_2019"]
    entries = catalogue.suggest(names, ["POP", "MEN"])
    keys = {e.key for e in entries}
    assert {"n", "sum-POP", "mean-POP", "median-POP", "max-POP", "min-POP"} <= keys
    assert "density-POP" in keys and "share-MEN" in keys and "change-REV" in keys
    change = next(e for e in entries if e.key == "change-REV").indicator
    assert (change.numerator, change.denominator) == ("REV_2019", "REV_2009")
    assert all(catalogue.applicable(e, names) for e in entries)
    assert not catalogue.applicable(entries[1], ["AUTRE"])


def test_to_card_gives_a_free_identifier():
    entry = catalogue.suggest(["POP"])[1]
    assert catalogue.to_card(entry, {"sum-POP"}).id == "sum-POP-2"


def test_user_entries_round_trip_and_validation(tmp_path):
    card = Indicator("c1", "Part des 60 ans", "ratio", numerator="OLD", denominator="POP", unit="%")
    entry = catalogue.from_card(card, "Démographie", "Part des personnes âgées")
    path = tmp_path / "sub" / "catalogue.json"
    catalogue.save_file(path, [entry, *catalogue.suggest(["POP"])])
    back = catalogue.load_file(path)
    assert len(back) == 1 and back[0].family == "Démographie" and back[0].indicator.denominator == "POP"
    assert catalogue.load_file(tmp_path / "absent.json") == []
    for bad in ("pas du json", '{"format": 9, "entries": []}',
                '{"format": 1, "entries": [{"key": "a", "label": "x", "type": "inconnu"}]}',
                '{"format": 1, "entries": [{"key": "a", "label": "", "type": "sum"}]}'):
        with pytest.raises(catalogue.CatalogueError):
            catalogue.loads(bad)
    with pytest.raises(catalogue.CatalogueError):
        catalogue.from_card(Indicator("c", " ", "sum", field="X"))


def test_library_saves_lists_and_removes_models(tmp_path):
    d = Dashboard("Mon bilan", sources=[Source("s1", "couche")])
    path = library.save(d, tmp_path / "lib", "Bilan communal", "Communes : population et revenu")
    assert path.name == "Bilan-communal.geodashboard.json"
    with pytest.raises(library.LibraryError):
        library.save(d, tmp_path / "lib", "Bilan communal")
    library.save(d, tmp_path / "lib", "Bilan communal", "v2", replace=True)
    (tmp_path / "lib" / "casse.geodashboard.json").write_text("{", encoding="utf-8")
    infos = {i.name: i for i in library.list_models(tmp_path / "lib")}
    assert infos["Bilan communal"].description == "v2" and infos["Bilan communal"].readable
    assert not infos["casse"].readable and infos["casse"].problem
    assert library.list_models(tmp_path / "rien") == []
    library.remove(path, tmp_path / "lib")
    assert not path.exists()
    with pytest.raises(library.LibraryError):
        library.remove(tmp_path / "autre.geodashboard.json", tmp_path / "lib")
    with pytest.raises(library.LibraryError):
        library.slug("   ")


GUIDE = """# Guide

## Installation
Texte d'installation.

## Utilisation
### 1. Données
Lire la couche.
### 5. Graphiques
Histogramme et boîte à moustaches.

## Limites
Pas de réseau.
"""


def test_help_chapters_sections_and_search():
    from qgis_geodashboard_builder.core import help as guide
    names = [c.title for c in guide.chapters(GUIDE)]
    assert names == ["Installation", "Utilisation", "1. Données", "5. Graphiques", "Limites"]
    assert guide.chapters(GUIDE)[1].body.count("###") == 2           # le chapitre contient ses sous-chapitres
    assert guide.for_section(GUIDE, 4).title == "5. Graphiques" and guide.for_section(GUIDE, 2) is None
    assert guide.for_section(GUIDE, 99) is None
    hits = guide.search(GUIDE, "HISTOGRAMME moustaches")
    assert [h.title for h in hits] == ["5. Graphiques"]               # sans doublon avec « Utilisation »
    assert [h.title for h in guide.search(GUIDE, "installation")] == ["Installation"]
    assert guide.search(GUIDE, "") == [] and guide.search(GUIDE, "zzz") == []
    assert "n'est pas installé" in guide.read_guide("/chemin/absent.md")
    assert "Guide utilisateur" in guide.read_guide()
