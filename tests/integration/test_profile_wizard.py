"""Intégration d'un profil de modèle dans l'assistant (Python de QGIS requis)."""

import pytest

qgis_core = pytest.importorskip("qgis.core")
from qgis.core import (  # noqa: E402
    QgsApplication,
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QMetaType  # noqa: E402

from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog  # noqa: E402


def read(dialog):
    dialog.read_button.click()
    assert dialog.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert dialog.table is not None


def test_adapter_codes_and_manual_codes_reach_the_export(tmp_path):
    from qgis_geodashboard_builder.adapters.registry import default_registry
    from qgis_geodashboard_builder.profiles.adapter import ProfileAdapter
    from qgis_geodashboard_builder.profiles.profile import build

    profile, _ = build({"minSlots": 1})
    default_registry.register(ProfileAdapter(profile))
    try:
        project = QgsProject()
        layer = QgsVectorLayer("Polygon?crs=EPSG:2154", "stat_names", "memory")
        # champs ajoutés ici : cet URI mémoire fait planter QGIS 3.44 (violation d'accès)
        layer.dataProvider().addAttributes(
            [
                QgsField("NOM", QMetaType.Type.QString),
                QgsField("META_SERIES", QMetaType.Type.QString),
                QgsField("ITEM_LBL", QMetaType.Type.QString),
                QgsField("ITEM_COUNT", QMetaType.Type.Double),
            ]
        )
        layer.updateFields()
        features = []
        for i in range(30):
            feature = QgsFeature(layer.fields())
            value = -32768.0 if i % 5 == 0 else (-7.0 if i % 7 == 1 else 10.0 + i)
            feature.setAttributes([f"n{i}", "Demographic", "Habitants", value])
            x = 700000 + 1000 * i
            ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
            feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        project.addMapLayer(layer)
        dialog = WizardDialog(project=project)
        read(dialog)
        check = dialog.cleaning_checks[-32768.0]
        assert check.isChecked() and "documenté" in check.text()  # code non fait de 9, connu de l'adaptateur
        assert dialog.table.columns[3].nulls == 6
        assert dialog.labels["ITEM_COUNT"] == "Habitants"
        dialog.manual_edit.setText("-7, abc")
        dialog.manual_edit.editingFinished.emit()
        assert dialog.manual_codes == (-7.0,) and "abc" in dialog.manual_note.text()
        assert dialog.table.columns[3].nulls == 10 and -7.0 in dialog.cleaning.missing_values
        dialog.cleaning_checks[-32768.0].setChecked(False)  # n'efface pas la saisie manuelle
        assert dialog.cleaning.missing_values == (-7.0,)
        dialog.cleaning_checks[-32768.0].setChecked(True)
        assert set(dialog.cleaning.missing_values) == {-32768.0, -7.0}
    finally:
        default_registry.unregister("example-statistics")
