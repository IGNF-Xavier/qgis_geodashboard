import json
import zipfile

import pytest

from qgis_geodashboard_builder.profiles.profile import load_profiles
from qgis_geodashboard_builder.profiles.store import ProfileStore, StoreError


def reading(path, identifier):
    path.write_text(json.dumps({"id": identifier, "slotPrefix": "VAL", "layout": "slots"}), encoding="utf-8")
    return path


def test_several_profiles_are_imported_listed_shared_and_deleted(tmp_path):
    store = ProfileStore(tmp_path / "user")
    first, _ = store.import_files([reading(tmp_path / "a.json", "recensement")])
    second, _ = store.import_files([reading(tmp_path / "b.json", "recensement")])
    assert (first.name, second.name) == ("recensement", "recensement (2)")
    assert first.parts == ["lecture des données"]
    names = [e.name for e in store.entries()]
    assert "recensement" in names and any(e.builtin for e in store.entries())

    profiles, _ = load_profiles(extra_files=store.reading_files())
    assert "recensement" in profiles

    archive = store.export(first, tmp_path / "profil.zip")
    third, messages = store.import_files([archive])
    assert not messages and third.name == "recensement (3)" and third.reading is not None
    copy = store.duplicate(third)
    assert copy.name.endswith("(copie)")
    store.delete(copy)
    assert store.get(copy.key) is None
    with pytest.raises(StoreError, match="livré"):
        store.delete(next(e for e in store.entries() if e.builtin))


def test_files_of_older_versions_stay_listed_and_bad_files_are_refused(tmp_path):
    user = tmp_path / "user"
    (user / "profiles").mkdir(parents=True)
    reading(user / "profiles" / "ancien.json", "ancien")
    (user / "curation.json").write_text('{"tabs": []}', encoding="utf-8")
    store = ProfileStore(user)
    assert {"ancien", "Curation déposée"} <= {e.name for e in store.entries()}
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    entry, messages = store.import_files([bad])
    assert entry is None and "JSON invalide" in messages[0]
    hostile = tmp_path / "hostile.zip"
    with zipfile.ZipFile(hostile, "w") as zipped:
        zipped.writestr("../evil.json", "{}")
    entry, messages = store.import_files([hostile])
    assert entry is None and not (tmp_path / "evil.json").exists()
    with pytest.raises(StoreError, match="existe"):
        store.save("Un", files={"reading": reading(tmp_path / "c.json", "c")})
        store.save("Un")
