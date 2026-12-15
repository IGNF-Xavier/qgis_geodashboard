"""Fabrique la couche fictive du tutoriel : python-qgis tools/make_tutorial_data.py

Écrit `docs/assets/data/communes_exemple.gpkg` : 24 communes imaginaires de la « Vallée de Valdoré »
(polygones irréguliers, en WGS 84) avec population, superficie, revenu, chômage et âge. Données inventées.
"""

from __future__ import annotations

import math
import os
import random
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

OUT = Path(__file__).resolve().parents[1] / "docs" / "assets" / "data" / "communes_exemple.gpkg"
NAMES = [
    "Aubrac-le-Haut",
    "Bellerive",
    "Castelnor",
    "Dormance",
    "Eauze-sur-Lys",
    "Fontvieille",
    "Grandval",
    "Haute-Marne-Neuve",
    "Isoire",
    "Jarnac-les-Prés",
    "Kerlouan",
    "La Roquette",
    "Montclar",
    "Nérac-Valdoré",
    "Orcival",
    "Pontarmé",
    "Quincy-Vieux",
    "Rochemaure",
    "Saint-Aubin",
    "Tourette",
    "Ussel-la-Rivière",
    "Vauvert",
    "Warcq",
    "Yvoire-sur-Lac",
]
REGIONS = ["Nord", "Est", "Ouest", "Sud"]
COLUMNS, ROWS = 6, 4


def main() -> None:
    random.seed(7)
    app = QgsApplication([], False)
    app.initQgis()
    # sommets d'une grille légèrement déformée : les communes voisines partagent leurs limites
    grid = {
        (i, j): (
            5.0 + i * 0.1 + random.uniform(-0.028, 0.028),
            45.0 + j * 0.08 + random.uniform(-0.022, 0.022),
        )
        for i in range(COLUMNS + 1)
        for j in range(ROWS + 1)
    }
    layer = QgsVectorLayer("Polygon?crs=EPSG:4326", "communes_exemple", "memory")
    fields = [
        ("CODE", QMetaType.Type.QString),
        ("NOM", QMetaType.Type.QString),
        ("REGION", QMetaType.Type.QString),
        ("POP_2014", QMetaType.Type.Int),
        ("POP_2024", QMetaType.Type.Int),
        ("SUPERFICIE_KM2", QMetaType.Type.Double),
        ("REVENU_MEDIAN", QMetaType.Type.Int),
        ("TAUX_CHOMAGE", QMetaType.Type.Double),
        ("PART_65_PLUS", QMetaType.Type.Double),
    ]
    layer.dataProvider().addAttributes([QgsField(n, t) for n, t in fields])
    layer.updateFields()
    for index, name in enumerate(NAMES):
        i, j = index % COLUMNS, index // COLUMNS
        corners = [grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1], grid[i, j]]
        polygon = QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in corners]])
        area = round(polygon.area() * 111.0 * 78.0, 1)
        region = REGIONS[(1 if i >= COLUMNS // 2 else 0) + (2 if j >= ROWS // 2 else 0)]
        centre = 1 - math.hypot(i - 2.5, j - 1.5) / 3.2
        pop = int(900 + 9000 * max(centre, 0.05) ** 2 * random.uniform(0.7, 1.3))
        pop_before = int(pop * random.uniform(0.86, 1.08))
        feature = QgsFeature(layer.fields())
        feature.setAttributes(
            [
                f"V{index + 1:03d}",
                name,
                region,
                pop_before,
                pop,
                area,
                int(21500 + 6500 * centre + random.uniform(-1500, 1500)),
                round(6.5 + 4.5 * (1 - centre) + random.uniform(-1.0, 1.0), 1),
                round(15 + 14 * (1 - centre) + random.uniform(-2, 2), 1),
            ]
        )
        feature.setGeometry(polygon)
        layer.dataProvider().addFeatures([feature])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.unlink(missing_ok=True)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "communes_exemple"
    error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, str(OUT), QgsCoordinateTransformContext(), options
    )
    if error != QgsVectorFileWriter.NoError:
        sys.exit(message)
    print(OUT, layer.featureCount(), "communes")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
