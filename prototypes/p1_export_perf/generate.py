"""Prototype P1 : génère des exports HTML synthétiques à mesurer.

Code jetable, à lancer avec le Python de QGIS :
    python-qgis-ltr.bat generate.py DOSSIER_SORTIE [--sizes 1000 10000 50000]

Les données sont SYNTHÉTIQUES : un pavage de pseudo-communes en Lambert-93,
aux limites irrégulières et partagées entre voisines.
"""

import argparse
import json
import math
import random
import shutil
import time
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsGeometry,
    QgsPointXY,
)

WEB = Path(__file__).parent / "web"
SEGMENTS_PER_SIDE = 25  # environ 100 sommets par polygone
SIMPLIFY_TOLERANCE_M = 200.0
VARIANTS = {
    # nom : (un seul fichier, simplification, décimales)
    "mono_brut": (True, False, 6),
    "dossier_brut": (False, False, 6),
    "dossier_optimise": (False, True, 5),
}


def tessellation(count):
    """Pavage de `count` polygones dont les côtés communs sont identiques."""
    columns = math.ceil(math.sqrt(count))
    rows = math.ceil(count / columns)
    size = 750_000.0 / columns
    step = size / SEGMENTS_PER_SIDE
    rng = random.Random(42)
    corners = {
        (i, j): (
            150_000 + i * size + rng.uniform(-0.2, 0.2) * size,
            6_150_000 + j * size + rng.uniform(-0.2, 0.2) * size,
        )
        for i in range(columns + 1)
        for j in range(rows + 1)
    }
    edges = {}

    def edge(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in edges:
            (x0, y0), (x1, y1) = corners[key[0]], corners[key[1]]
            length = math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / length, (x1 - x0) / length
            points = [corners[key[0]]]
            for k in range(1, SEGMENTS_PER_SIDE):
                t = k / SEGMENTS_PER_SIDE
                offset = rng.uniform(-0.35, 0.35) * step
                points.append((x0 + (x1 - x0) * t + nx * offset,
                               y0 + (y1 - y0) * t + ny * offset))
            points.append(corners[key[1]])
            edges[key] = points
        return edges[key] if a == key[0] else edges[key][::-1]

    polygons = []
    for n in range(count):
        i, j = n % columns, n // columns
        ring = (edge((i, j), (i + 1, j))[:-1]
                + edge((i + 1, j), (i + 1, j + 1))[:-1]
                + edge((i + 1, j + 1), (i, j + 1))[:-1]
                + edge((i, j + 1), (i, j))[:-1])
        ring.append(ring[0])
        polygons.append(QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in ring]]))
    return polygons


def attributes(count):
    rng = random.Random(7)
    population = [int(rng.lognormvariate(6.6, 1.2)) + 20 for _ in range(count)]
    area = [round(rng.uniform(3, 60), 2) for _ in range(count)]
    return {
        "code": [f"S{n:05d}" for n in range(count)],
        "nom": [f"Commune synthétique {n}" for n in range(count)],
        "zone": [f"Zone {1 + n * 20 // count:02d}" for n in range(count)],
        "population": population,
        "superficie": area,
        "revenu": [rng.randrange(16_000, 38_000, 10) for _ in range(count)],
        "densite": [round(p / s, 1) for p, s in zip(population, area)],
    }


def quantile_breaks(values, classes=5):
    ordered = sorted(values)
    return [ordered[min(len(ordered) - 1, len(ordered) * k // classes)]
            for k in range(1, classes)]


def geojson_geometries(polygons, simplify, decimals, transform):
    if simplify:
        # Simplification de couverture : les limites communes restent jointives.
        collection = QgsGeometry.collectGeometry(polygons)
        simplified = collection.simplifyCoverageVW(SIMPLIFY_TOLERANCE_M, False)
        parts = simplified.asGeometryCollection()
        if len(parts) != len(polygons):
            raise RuntimeError(f"simplification : {len(parts)} parties pour {len(polygons)}")
        polygons = parts
    result, vertices = [], 0
    for source in polygons:
        geometry = QgsGeometry(source)
        geometry.transform(transform)
        vertices += sum(len(ring) for ring in geometry.asPolygon()) or sum(
            len(ring) for part in geometry.asMultiPolygon() for ring in part)
        result.append(geometry.asJson(decimals))
    return result, vertices


def js_assignment(name, json_text):
    """`JSON.parse` d'une chaîne est analysé plus vite qu'un littéral JavaScript."""
    literal = json.dumps(json_text, ensure_ascii=False).replace("</", "<\\/")
    return f"window.GD.{name}=JSON.parse({literal});\n"


def write_export(target, single_file, geometries, columns):
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    meta = {"breaks": quantile_breaks(columns["densite"]), "count": len(geometries)}
    data = {
        "dashboard": js_assignment("dashboard", json.dumps(meta)),
        "attributes": js_assignment(
            "attributes", json.dumps(columns, ensure_ascii=False, separators=(",", ":"))),
        "geometry": js_assignment("geometry", "[" + ",".join(geometries) + "]"),
    }
    page = (WEB / "index.html").read_text(encoding="utf-8")
    if single_file:
        def inline(path):
            return (WEB / path).read_text(encoding="utf-8")

        page = page.replace('<link rel="stylesheet" href="assets/vendor/leaflet.css">',
                            f"<style>{inline('vendor/leaflet.css')}</style>")
        page = page.replace('<link rel="stylesheet" href="assets/style.css">',
                            f"<style>{inline('style.css')}</style>")
        page = page.replace('<script src="assets/vendor/leaflet.js"></script>',
                            f"<script>{inline('vendor/leaflet.js')}</script>")
        for name, content in data.items():
            page = page.replace(f'<script src="data/{name}.js"></script>',
                                f"<script>{content}</script>")
        page = page.replace('<script src="assets/app.js"></script>',
                            f"<script>{inline('app.js')}</script>")
    else:
        shutil.copytree(WEB / "vendor", target / "assets" / "vendor")
        for name in ("app.js", "style.css"):
            shutil.copy(WEB / name, target / "assets" / name)
        (target / "data").mkdir()
        for name, content in data.items():
            (target / "data" / f"{name}.js").write_text(content, encoding="utf-8")
    (target / "index.html").write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000, 10000, 50000])
    parser.add_argument("--variants", nargs="+", default=list(VARIANTS))
    args = parser.parse_args()

    app = QgsApplication([], False)
    app.initQgis()
    transform = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:2154"),
        QgsCoordinateReferenceSystem("EPSG:4326"),
        QgsCoordinateTransformContext())
    summary = []
    for size in args.sizes:
        polygons, columns = tessellation(size), attributes(size)
        for variant in args.variants:
            single_file, simplify, decimals = VARIANTS[variant]
            start = time.perf_counter()
            geometries, vertices = geojson_geometries(polygons, simplify, decimals, transform)
            target = args.output / f"{variant}_{size}"
            write_export(target, single_file, geometries, columns)
            row = {
                "variant": variant,
                "features": size,
                "vertices": vertices,
                "bytes": sum(f.stat().st_size for f in target.rglob("*") if f.is_file()),
                "export_s": round(time.perf_counter() - start, 2),
            }
            summary.append(row)
            print(row, flush=True)
    (args.output / "exports.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    app.exitQgis()


if __name__ == "__main__":
    main()
