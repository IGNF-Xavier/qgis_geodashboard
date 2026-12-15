"""Le jeu d'exemple livré se lit, se propose et se traduit entièrement (Python de QGIS requis)."""

from pathlib import Path

import pytest

pytest.importorskip("qgis.core")
from qgis.core import QgsVectorLayer  # noqa: E402

from qgis_geodashboard_builder.profiles.curation import load  # noqa: E402
from qgis_geodashboard_builder.profiles.install import EXAMPLE_DIR  # noqa: E402
from qgis_geodashboard_builder.profiles.normalise import is_profile_layer, normalise, save  # noqa: E402
from qgis_geodashboard_builder.profiles.profile import load_profile  # noqa: E402
from qgis_geodashboard_builder.profiles.propose import Table, build  # noqa: E402
from qgis_geodashboard_builder.profiles.reader import humanize  # noqa: E402


def test_example_set_gives_a_fully_translated_dashboard(tmp_path):
    profile = load_profile()[0]
    gpkg = str(EXAMPLE_DIR / "donnees_exemple.gpkg")
    probe = QgsVectorLayer(gpkg, "x", "ogr")
    names = [s.split("!!::!!")[1] for s in probe.dataProvider().subLayers()]
    assert len(names) == 4
    tables = []
    for position, name in enumerate(sorted(names)):
        layer = QgsVectorLayer(f"{gpkg}|layername={name}", name, "ogr")
        assert is_profile_layer(layer, profile)
        result = normalise(layer, profile)
        stored = save(result, Path(tmp_path / "n.gpkg"), position == 0)
        tables.append(
            Table(
                f"t{position + 1}", humanize(name), stored, result.kind, result.citations, name, result.full
            )
        )
    curation, problems = load(EXAMPLE_DIR / "curation.json", EXAMPLE_DIR / "curation_libelles.csv")
    assert problems == []
    proposal = build(tables, tmp_path / "d.gpkg", "Exemple", profile, curation)
    pages = [p.title for p in proposal.dashboard.pages]
    assert proposal.notes == []                          # la carte choisie par la curation existe
    assert pages[:4] == ["Accueil", "Territoires", "Population", "Travail et économie"]
    known = {origin for origin, _translation in curation.glossary}
    missing = [text for text in curation.pending() if text not in known]
    assert missing == []  # le CSV d'exemple traduit tout ce que la proposition affiche
    assert [c for c in proposal.dashboard.components if c.type == "indicator"]
