"""Jeu d'exemple fictif à plusieurs niveaux, tiré des communes fictives :

    python-qgis tools/make_hierarchy_example.py [sortie.gpkg]

Couches `regions`, `departements`, `intercommunalites` (contours par fusion) et `communes`. Quatre communes
n'ont pas d'intercommunalité (niveau absent d'une branche) ; le revenu médian des régions et départements
est fourni à leur niveau, car une médiane ne se calcule pas depuis les communes. Aucune donnée réelle.
"""

from __future__ import annotations

import statistics
import sys
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsGeometry,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "qgis_geodashboard_builder" / "examples" / "communes_exemple.gpkg"
TARGET = ROOT / "docs" / "assets" / "data" / "niveaux_exemple.gpkg"
WITHOUT_EPCI = 4


def _layer(name: str, crs: str, fields: str, rows: list) -> QgsVectorLayer:
    layer = QgsVectorLayer(f"MultiPolygon?crs={crs}&{fields}", name, "memory")
    features = []
    for geometry, values in rows:
        feature = QgsFeature(layer.fields())
        geometry = QgsGeometry(geometry)
        geometry.convertToMultiType()
        feature.setGeometry(geometry)
        feature.setAttributes(values)
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def layers(source: Path = SOURCE) -> dict[str, QgsVectorLayer]:
    """Les quatre couches en mémoire (aussi utilisées par les tests)."""
    communes = QgsVectorLayer(str(source), "communes", "ogr")
    found = sorted(communes.getFeatures(), key=lambda f: f["CODE"])
    crs = communes.crs().authid()
    regions = sorted({f["REGION"] for f in found})
    region_code = {name: f"R{n}" for n, name in enumerate(regions, start=1)}
    department, epci = {}, {}
    for name in regions:                                   # deux départements par région, d'ouest en est
        members = sorted((f for f in found if f["REGION"] == name),
                         key=lambda f: f.geometry().centroid().asPoint().x())
        half = len(members) // 2
        for part, group in enumerate((members[:half], members[half:]), start=1):
            for f in group:
                department[f.id()] = f"{region_code[name]}{part}"
    north = sorted(found, key=lambda f: -f.geometry().centroid().asPoint().y())
    grouped = [f for f in north][:len(north) - WITHOUT_EPCI]
    for k, f in enumerate(grouped):
        epci[f.id()] = f"E{k // 5 + 1}"

    def dissolve(keys: dict) -> dict[str, tuple]:
        out: dict[str, list] = {}
        for f in found:
            if f.id() in keys:
                out.setdefault(keys[f.id()], []).append(f)
        return {code: (QgsGeometry.unaryUnion([f.geometry() for f in group]), group)
                for code, group in sorted(out.items())}

    def median(group) -> float:
        return float(statistics.median(f["REVENU_MEDIAN"] for f in group))

    by_region = dissolve({f.id(): region_code[f["REGION"]] for f in found})
    by_department = dissolve(department)
    by_epci = dissolve(epci)
    out = {
        "regions": _layer("regions", crs, "field=code:string&field=nom:string&field=REVENU_MEDIAN:double",
                          [(g, [code, group[0]["REGION"], median(group) + 120])
                           for code, (g, group) in by_region.items()]),
        "departements": _layer("departements", crs, "field=code:string&field=nom:string"
                               "&field=code_region:string&field=REVENU_MEDIAN:double",
                               [(g, [code, f"{group[0]['REGION']} {'Ouest' if code[-1] == '1' else 'Est'}",
                                     code[:-1], median(group) + 60])
                                for code, (g, group) in by_department.items()]),
        "intercommunalites": _layer("intercommunalites", crs, "field=code:string&field=nom:string",
                                    [(g, [code, f"Communauté {group[0]['NOM']}"])
                                     for code, (g, group) in by_epci.items()]),
    }
    fine = _layer("communes", crs, "field=code:string&field=NOM:string&field=code_departement:string"
                  "&field=code_epci:string&field=POP_2024:integer&field=SUPERFICIE_KM2:double"
                  "&field=REVENU_MEDIAN:double&field=TAUX_CHOMAGE:double",
                  [(f.geometry(), [f["CODE"], f["NOM"], department[f.id()], epci.get(f.id()), f["POP_2024"],
                                   f["SUPERFICIE_KM2"], f["REVENU_MEDIAN"], f["TAUX_CHOMAGE"]])
                   for f in found])
    out["communes"] = fine
    return out


def declaration() -> dict:
    """La hiérarchie de l'exemple : deux chemins qui finissent sur les communes."""
    level = {"code": "code", "name": "nom"}
    return {
        "rootLabel": "Pays fictif",
        "finest": {"label": "Commune", "name": "NOM"},
        "levels": [{"id": "region", "label": "Région", "layerName": "regions", **level},
                   {"id": "departement", "label": "Département", "layerName": "departements", **level},
                   {"id": "epci", "label": "Intercommunalité", "layerName": "intercommunalites", **level}],
        "paths": [{"id": "admin", "label": "Administratif", "finestParent": "code_departement",
                   "steps": [{"level": "region"}, {"level": "departement", "parent": "code_region"}]},
                  {"id": "interco", "label": "Intercommunal", "finestParent": "code_epci",
                   "steps": [{"level": "epci"}]}],
        "notAggregable": ["REVENU_MEDIAN"],
    }


def write(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    for n, (name, layer) in enumerate(layers().items()):
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", name
        if n:
            options.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        status = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(path), QgsCoordinateTransformContext(),
                                                           options)
        if status[0] != QgsVectorFileWriter.WriterError.NoError:
            raise OSError(status[1])


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else TARGET
    write(target)
    print("écrit", target)
