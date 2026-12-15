import pytest
from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsVectorLayer

WKT = {"Polygon": "POLYGON((0 0,1 0,1 1,0 0))", "Point": "POINT(0 0)",
       "LineString": "LINESTRING(0 0,1 1)"}


@pytest.fixture(scope="session", autouse=True)
def qgis_app():
    app = QgsApplication([], False)
    app.initQgis()
    yield app
    # pas d'exitQgis : QGIS s'arrête avec le processus, voir pytest_unconfigure


_status = {"code": 0}


def pytest_sessionfinish(session, exitstatus):
    _status["code"] = int(exitstatus)


@pytest.hookimpl(tryfirst=True)      # avant le ramassage forcé de pytest (unraisableexception)
def pytest_unconfigure(config):
    """Quitte dès que pytest a tout écrit (résumé, rapport junit).

    Le ramassage final des objets Qt et QGIS par Python, après les tests, plante QGIS par moments
    (violation d'accès, sans rapport avec le code testé) : on ne l'attend pas.
    """
    import os
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_status["code"])


@pytest.fixture
def make_layer():
    """Fabrique une couche mémoire : make_layer("Polygon", "field=v:double", [[1.0], [None]])."""

    def factory(geometry, fields="", rows=(), crs="EPSG:2154", name="couche"):
        uri = geometry if geometry == "None" else f"{geometry}?crs={crs}"
        if fields:
            uri += ("&" if "?" in uri else "?") + fields
        layer = QgsVectorLayer(uri, name, "memory")
        features = []
        for row in rows:
            feature = QgsFeature(layer.fields())
            feature.setAttributes(list(row))
            if geometry in WKT:
                feature.setGeometry(QgsGeometry.fromWkt(WKT[geometry]))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        return layer

    return factory
