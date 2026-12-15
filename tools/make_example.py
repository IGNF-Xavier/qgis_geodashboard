"""Fabrique les données d'exemple (fictives) du profil `example-statistics`.

    python-qgis tools/make_example.py

Écrit dans `qgis_geodashboard_builder/profiles/example/` : `donnees_exemple.gpkg` (pays imaginaire
« Freedonie » : 6 districts, 2 tables nationales dont l'une sur deux années) ; la curation et les traductions
d'exemple (`curation.json`, `curation_libelles.csv`) sont écrites à la main à côté. Aucune donnée réelle.
"""

from __future__ import annotations

import sys
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QMetaType

OUT = Path(__file__).resolve().parents[1] / "qgis_geodashboard_builder" / "profiles" / "example"
SOURCE = ("EX-001", "Office statistique de Freedonie (données fictives pour l'exemple)")
MISSING = -999999.0
DISTRICTS = [
    "Vallée du Nord",
    "Port-Sud",
    "Hauts-Plateaux",
    "Rives-de-l'Est",
    "Plaine Centrale",
    "Îles de l'Ouest",
]


def make(
    name: str, slots: list[tuple[str, float | None, float | None]], rows: int, geometry: bool, series: str
):
    """`slots` : (libellé, valeur, pourcentage) ; une valeur par district = base + 7 × rang."""
    names = ["AREA_NAME", "META_SERIES"]
    for k in range(1, len(slots) + 1):
        p = "ITEM" if k == 1 else f"ITEM_{k}"
        names += [f"{p}_LBL", f"{p}_COUNT", f"{p}_PERCENT", f"{p}_ESTIMATE", f"{p}_SRC_ID", f"{p}_SRC_TEXT"]
    layer = QgsVectorLayer("Polygon?crs=EPSG:4326" if geometry else "None", name, "memory")
    text = ("LBL", "ESTIMATE", "SRC_ID", "SRC_TEXT", "NAME", "SERIES")
    layer.dataProvider().addAttributes(
        [QgsField(n, QMetaType.Type.QString if n.endswith(text) else QMetaType.Type.Double) for n in names]
    )
    layer.updateFields()
    for i in range(rows):
        values = [DISTRICTS[i] if geometry else "Freedonie", series]
        for label, value, percent in slots:
            shift = 1 + 0.12 * (i - rows / 2) if geometry else 1
            values += [
                label,
                MISSING if value is None else round(value * shift),
                MISSING if percent is None else round(percent * (1 + 0.04 * (i - rows / 2)), 1),
                "No data",
                SOURCE[0],
                SOURCE[1],
            ]
        feature = QgsFeature(layer.fields())
        feature.setAttributes(values)
        if geometry:
            x, y = (i % 3) * 1.0, (i // 3) * 1.0
            ring = [
                QgsPointXY(x, y),
                QgsPointXY(x + 0.95, y),
                QgsPointXY(x + 0.95, y + 0.95),
                QgsPointXY(x, y + 0.95),
                QgsPointXY(x, y),
            ]
            feature.setGeometry(QgsGeometry.fromPolygonXY([ring]))
        layer.dataProvider().addFeatures([feature])
    return layer


def main() -> None:
    app = QgsApplication([], False)
    app.initQgis()
    OUT.mkdir(parents=True, exist_ok=True)
    gpkg = OUT / "donnees_exemple.gpkg"
    gpkg.unlink(missing_ok=True)
    ages = [
        ("0-9", 9.0, 8.5),
        ("10-19", 8.0, 7.9),
        ("20-39", 12.0, 12.4),
        ("40-59", 7.5, 8.1),
        ("60+", 3.5, 4.4),
    ]
    layers = [
        make(
            "ExampleDemographyDistricts2024",
            [
                ("Total population", 120000.0, None),
                ("Share of women", None, 50.5),
                ("Unemployment rate", None, 8.0),
                ("Households", 36000.0, None),
            ],
            6,
            True,
            "Demography",
        ),
        make(
            "ExampleDemographyCountry2024",
            [
                ("Total population", 720000.0, None),
                ("Urban population", 468000.0, None),
                ("Rural population", 252000.0, None),
                *[(f"Male {a} years old", m * 10000, None) for a, m, _f in ages],
                *[(f"Female {a} years old", f * 10000, None) for a, _m, f in ages],
            ],
            1,
            False,
            "Demography",
        ),
    ]
    for year, shift in (("2019", 1.0), ("2024", 1.12)):
        sectors = [("Agriculture", 41000.0), ("Industry", 52000.0), ("Services", 118000.0)]
        layers.append(
            make(
                f"ExampleLabourCountry{year}",
                [
                    ("Unemployment rate", None, round(9.5 / shift, 1)),
                    ("Female unemployment rate", None, round(12.0 / shift, 1)),
                    ("Male unemployment rate", None, round(7.8 / shift, 1)),
                    *[(f"Employment by sector: {n}", round(v * shift), None) for n, v in sectors],
                    *[
                        (f"Employment by sector: {n} (%)", None, round(100 * v / 211000, 1))
                        for n, v in sectors
                    ],
                    ("Gross domestic product (million freedonian crowns)", round(4800 * shift), None),
                    ("Gross domestic product growth rate", None, round(2.1 * shift, 1)),
                ],
                1,
                False,
                "Labour",
            )
        )
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    for position, layer in enumerate(layers):
        options.layerName = layer.name()
        options.actionOnExistingFile = (
            QgsVectorFileWriter.CreateOrOverwriteFile
            if position == 0
            else QgsVectorFileWriter.CreateOrOverwriteLayer
        )
        error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, str(gpkg), QgsCoordinateTransformContext(), options
        )
        if error != QgsVectorFileWriter.NoError:
            sys.exit(f"{layer.name()} : {message}")
    print(f"{gpkg} : {len(layers)} couches")
    sys.stdout.flush()
    import os

    os._exit(0)


if __name__ == "__main__":
    main()
