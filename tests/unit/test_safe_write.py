"""Écriture sûre : une interruption pendant l'enregistrement laisse l'ancien fichier entier."""

import os
import zipfile

import pytest

from qgis_geodashboard_builder.core import catalogue, config, files
from qgis_geodashboard_builder.core.model import Dashboard, Source
from qgis_geodashboard_builder.exporters.zip_export import zip_folder
from qgis_geodashboard_builder.profiles.curation import merge_labels, read_labels


def only(folder):
    return sorted(p.name for p in folder.iterdir())


def test_a_new_file_and_a_replaced_file(tmp_path):
    path = tmp_path / "a.json"
    files.write_text(path, "é\n")
    files.write_text(path, "deux\n")
    assert path.read_bytes() == b"deux\n"                       # aucune fin de ligne traduite
    assert only(tmp_path) == ["a.json"]


@pytest.mark.parametrize("error", [OSError(28, "disque plein"), KeyboardInterrupt()])
def test_an_interruption_keeps_the_old_file(tmp_path, error):
    path = tmp_path / "a.json"
    path.write_bytes(b"ancien")
    with pytest.raises(type(error)), files.replacing(path) as temporary:
        temporary.write_bytes(b"a moiti")
        raise error
    assert path.read_bytes() == b"ancien" and only(tmp_path) == ["a.json"]


def test_the_temporary_file_keeps_the_extension(tmp_path):
    with files.replacing(tmp_path / "s1.qml") as temporary:
        assert temporary.suffix == ".qml" and temporary.parent == tmp_path
        temporary.unlink()                                      # le bloc renonce : rien n'est créé
    assert only(tmp_path) == []


def test_a_file_held_a_moment_is_retried(tmp_path, monkeypatch):
    path, real, calls = tmp_path / "a.txt", os.replace, []
    path.write_bytes(b"ancien")

    def busy(source, target):
        calls.append(source)
        if len(calls) < 3:
            raise PermissionError("fichier tenu par un antivirus")
        real(source, target)

    monkeypatch.setattr(files.os, "replace", busy)
    monkeypatch.setattr(files.time, "sleep", lambda _s: None)
    files.write_bytes(path, b"neuf")
    assert path.read_bytes() == b"neuf" and len(calls) == 3


def test_a_file_that_stays_locked_is_left_as_it_was(tmp_path, monkeypatch):
    path = tmp_path / "a.txt"
    path.write_bytes(b"ancien")

    def locked(_source, _target):
        raise PermissionError("verrouillé")

    monkeypatch.setattr(files.os, "replace", locked)
    monkeypatch.setattr(files.time, "sleep", lambda _s: None)
    with pytest.raises(PermissionError):
        files.write_bytes(path, b"neuf")
    assert path.read_bytes() == b"ancien" and only(tmp_path) == ["a.txt"]


@pytest.mark.parametrize("write", [
    lambda p: config.save(Dashboard("t", sources=[Source("s1", "zones")]), p),
    lambda p: catalogue.save_file(p, []),
    lambda p: merge_labels(p, {"a": "b"}),
], ids=["configuration", "catalogue", "libellés"])
def test_user_files_survive_a_failed_save(tmp_path, monkeypatch, write):
    path = tmp_path / "fichier"
    path.write_bytes(b"ancien;contenu\n")
    before = path.read_bytes()

    def full(_source, _target):
        raise OSError(28, "disque plein")

    monkeypatch.setattr(files.os, "replace", full)
    with pytest.raises(OSError):
        write(path)
    assert path.read_bytes() == before and only(tmp_path) == ["fichier"]


def test_labels_still_read_back(tmp_path):
    path = tmp_path / "libelles.csv"
    merge_labels(path, {"Nord": "North"})
    merge_labels(path, {"Sud": "South"})
    assert dict(read_labels(path)[0]) == {"Nord": "North", "Sud": "South"}


def test_an_interrupted_zip_leaves_nothing_behind(tmp_path, monkeypatch):
    folder = tmp_path / "out"
    folder.mkdir()
    (folder / "index.html").write_bytes(b"x")
    real = zipfile.ZipFile.write

    def full(*_args, **_kwargs):
        raise OSError(28, "disque plein")

    monkeypatch.setattr(zipfile.ZipFile, "write", full)
    with pytest.raises(OSError):
        zip_folder(folder)
    assert only(tmp_path) == ["out"]                            # un nouvel essai ne sera pas refusé
    monkeypatch.setattr(zipfile.ZipFile, "write", real)
    with zipfile.ZipFile(zip_folder(folder)) as archive:
        assert archive.namelist() == ["out/index.html"]
