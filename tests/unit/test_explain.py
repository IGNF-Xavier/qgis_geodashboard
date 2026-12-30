"""Les erreurs sont dites en clair : quoi, et que faire ; le détail technique ne vient qu'ensuite."""

import json

import pytest

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.explain import explain, in_words


def raised(text):
    with pytest.raises(config.ConfigError) as caught:
        config.loads(text)
    return caught.value


@pytest.mark.parametrize("text, expected", [
    ('{"format": "geodashboard", "formatVersion": 1, "title": "t', "pas un dashboard lisible"),
    ('{"format": "geodashboard", "formatVersion": 99}', "version plus récente du plugin"),
    ('{"formatVersion": 1}', "pas un dashboard de ce plugin"),
    ('{"format": "geodashboard", "formatVersion": 1, "title": "t", '
     '"components": [{"id": "a", "type": "radar3d"}]}', "réglages inutilisables"),
])
def test_a_bad_dashboard_file_is_explained(text, expected):
    message = in_words(raised(text))
    assert expected in message and "[error]" not in message and "Expecting" not in message.split("(détail")[0]


def test_a_binary_file_is_explained(tmp_path):
    path = tmp_path / "x.json"
    path.write_bytes(b"\x89PNG\x80\x00")
    with pytest.raises(UnicodeDecodeError) as caught:
        config.load(path)
    message, detail = explain(caught.value)
    assert "pas un dashboard lisible" in message and "codec" in detail


@pytest.mark.parametrize("error, expected", [
    (FileNotFoundError(2, "introuvable", "Z:\\x"), "introuvable"),
    (PermissionError(13, "refusé"), "refusée"),
    (OSError(28, "plein"), "Disque plein"),
    (OSError(5, "erreur d'E/S"), "Le système a refusé"),
    (RuntimeError("wrapped C/C++ object of type QgsVectorLayer has been deleted"), "retirée du projet"),
])
def test_system_errors_say_what_to_do(error, expected):
    message, detail = explain(error)
    assert expected in message and detail


def test_a_message_written_by_the_plugin_is_left_alone():
    text = "le dossier « x » existe et n'est pas vide."
    assert explain(FileExistsError(text)) == (text, "")
    assert in_words(ValueError("seuils non croissants")) == "seuils non croissants"


def test_a_json_error_alone_is_explained():
    with pytest.raises(json.JSONDecodeError) as caught:
        json.loads("{")
    assert "pas un dashboard lisible" in explain(caught.value)[0]
