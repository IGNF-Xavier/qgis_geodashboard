"""Le journal : une erreur laisse une ligne, sans dossier de l'utilisateur ni valeur de donnée."""

import pytest

from qgis_geodashboard_builder.core import explain, journal


@pytest.fixture
def lines():
    written = []
    journal.set_sink(lambda message, level: written.append((level, message)))
    yield written
    journal.set_sink(None)


@pytest.mark.parametrize("text, expected", [
    (r"fichier C:\Users\quelquun\Mes documents\projet\a.json introuvable", "fichier a.json introuvable"),
    ("Permission denied: '/home/quelquun/sortie/index.html'", "Permission denied: 'index.html'"),
    (r"\\serveur\partage\equipe\b.gpkg", "b.gpkg"),
    ("12 entité(s), 3 champ(s)", "12 entité(s), 3 champ(s)"),
])
def test_folders_never_reach_the_log(text, expected):
    assert journal.scrub(text) == expected


def test_a_python_error_does_not_quote_the_data(lines):
    try:
        float("Dupont")
    except ValueError as error:
        journal.failure("lecture", error)
    level, message = lines[0]
    assert level == "error" and "ValueError" in message and "Dupont" not in message


def test_a_message_shown_to_the_user_is_logged_once(lines):
    error = PermissionError(13, "refusé", r"C:\Users\quelquun\sortie")
    explain.in_words(error)
    explain.in_words(error)
    assert len(lines) == 1 and "quelquun" not in lines[0][1] and "PermissionError" in lines[0][1]


def test_without_a_sink_nothing_happens():
    journal.set_sink(None)
    journal.note("rien")
