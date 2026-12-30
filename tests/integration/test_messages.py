"""Ce que l'utilisateur lit quand quelque chose manque, et ce qui reste au journal de QGIS."""

import pytest
from qgis.core import QgsApplication
from test_wizard_ui import project, read  # noqa: F401 - projet de quarante communes

from qgis_geodashboard_builder.core import journal
from qgis_geodashboard_builder.core.explain import in_words
from qgis_geodashboard_builder.qgis_io import log
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog


@pytest.fixture
def logged():
    lines = []

    def received(message, tag, level):
        if tag == log.TAG:
            lines.append(message)

    QgsApplication.messageLog().messageReceived.connect(received)
    log.install()
    yield lines
    journal.set_sink(None)
    QgsApplication.messageLog().messageReceived.disconnect(received)


def test_a_layer_removed_under_the_editor_is_said_in_words(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    read(dialog)
    project.removeMapLayer(dialog.layer.id())
    QgsApplication.processEvents()
    assert dialog.layer is None and dialog.table is None
    assert "retirée du projet" in dialog.read_status.text()
    dialog.close()


def test_an_error_leaves_a_line_in_the_qgis_log_without_data_or_folder(project, logged, tmp_path):  # noqa: F811
    dialog = WizardDialog(project=project)
    read(dialog)
    assert any("40 entité(s)" in line for line in logged)
    missing = tmp_path / "absent" / "modele.json"
    try:
        missing.read_text(encoding="utf-8")
    except OSError as error:
        assert "introuvable" in in_words(error)
    QgsApplication.processEvents()
    line = logged[-1]
    assert "FileNotFoundError" in line and "modele.json" in line
    assert str(tmp_path) not in "\n".join(logged) and "Commune 1" not in "\n".join(logged)
    dialog.saved_state = dialog.current_state()
    dialog.close()
