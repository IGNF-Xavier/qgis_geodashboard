import json

from qgis_geodashboard_builder.profiles.install import classify, export_example, install
from qgis_geodashboard_builder.profiles.profile import load_profiles


def write(path, data):
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_files_are_recognised_by_content(tmp_path):
    assert classify(write(tmp_path / "a.json", {"id": "x", "slotPrefix": "P"}))[0] == "profile"
    assert classify(write(tmp_path / "b.json", {"tabs": [], "title": "T"}))[0] == "curation"
    assert classify(write(tmp_path / "c.csv", "a;b"))[0] == "labels"
    assert "JSON invalide" in classify(write(tmp_path / "d.json", "{oups"))[2]
    assert classify(write(tmp_path / "e.json", {"autre": 1}))[0] == ""
    assert classify(tmp_path / "f.txt")[0] == ""


def test_install_puts_each_kind_in_the_right_place_and_the_profile_is_then_loaded(tmp_path):
    user = tmp_path / "geodashboard"
    profile = write(tmp_path / "mon-fichier.json", {"id": "Mon Modèle", "slotPrefix": "ZZ", "minSlots": 2})
    curation = write(tmp_path / "pays.json", {"title": "Pays", "tabs": []})
    labels = write(tmp_path / "t.csv", "Texte d'origine;Traduction\nTotal;Ensemble\n")
    results = install([profile, curation, labels], user)
    assert [r.done for r in results] == [True, True, True]
    assert (user / "profiles" / "Mon-Mod-le.json").is_file()
    assert json.loads((user / "curation.json").read_text(encoding="utf-8"))["title"] == "Pays"
    assert (user / "curation_libelles.csv").is_file()
    profiles, problems = load_profiles(user / "profiles")
    assert "Mon Modèle" in profiles and problems == []


def test_invalid_files_are_refused_and_nothing_is_copied(tmp_path):
    user = tmp_path / "u"
    broken = write(tmp_path / "x.json", "{oups")
    empty = write(tmp_path / "y.csv", "Texte d'origine;Traduction\n")
    results = install([broken, empty], user)
    assert [r.done for r in results] == [False, False] and not user.exists()
    assert "refusé" in results[0].line()


def test_warnings_do_not_block_and_a_replaced_file_is_kept_as_bak(tmp_path):
    user = tmp_path / "u"
    first = write(tmp_path / "p.json", {"id": "m", "slotPrefix": "A"})
    install([first], user)
    second = write(tmp_path / "p2.json", {"id": "m", "slotPrefix": "B", "inconnue": 1})
    result = install([second], user)[0]
    assert result.done and result.replaced and any("inconnue" in m for m in result.messages)
    assert (user / "profiles" / "m.json.bak").is_file()


def test_example_profile_can_be_exported_then_installed_as_is(tmp_path):
    exported = export_example(tmp_path)
    assert exported.name == "mon-modele.json"
    assert install([exported], tmp_path / "u")[0].done


def test_example_set_is_complete_and_its_curation_and_labels_are_valid(tmp_path):
    from qgis_geodashboard_builder.profiles.install import export_example_set

    written = {p.name for p in export_example_set(tmp_path / "ex")}
    assert {
        "donnees_exemple.gpkg",
        "curation.json",
        "curation_libelles.csv",
        "LISEZMOI.txt",
        "profil_exemple.json",
    } <= written
    results = install(
        [tmp_path / "ex" / n for n in ("curation.json", "curation_libelles.csv", "profil_exemple.json")],
        tmp_path / "u",
    )
    assert all(r.done for r in results)
    assert not [m for r in results for m in r.messages if "ignoré" in m or "inconnu" in m]
