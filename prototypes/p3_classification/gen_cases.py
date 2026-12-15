"""Prototype P3 : cas de référence calculés par QGIS.

Code jetable, à lancer avec le Python de QGIS :
    python-qgis-ltr.bat gen_cases.py cases.json

Pour chaque jeu de valeurs et chaque méthode, on enregistre les classes que QGIS
calcule et, pour chaque valeur, la classe que le rendu graduée de QGIS lui attribue.
Cette seconde information sert de vérité : le navigateur doit la reproduire.
"""

import json
import math
import random
import sys

from qgis.core import (
    QgsApplication,
    QgsFeature,
    QgsFillSymbol,
    QgsGeometry,
    QgsGraduatedSymbolRenderer,
    QgsRenderContext,
    QgsVectorLayer,
)

METHODS = ["Quantile", "EqualInterval", "Jenks", "StdDev", "Pretty", "Logarithmic"]
CLASS_COUNTS = [3, 5, 7]
SIZE = 3000


def profiles():
    rng = random.Random(2026)
    n = SIZE
    lognormal = [rng.lognormvariate(3, 1.1) for _ in range(n)]
    out = {
        "uniforme": [rng.uniform(0, 100) for _ in range(n)],
        "asymetrique": lognormal,
        "normale_negative": [rng.gauss(0, 15) for _ in range(n)],
        "entiers_egalites": [float(min(rng.randrange(0, 9), rng.randrange(0, 9))) for _ in range(n)],
        "cinq_valeurs": [float(rng.choice([1, 2, 3, 4, 5])) for _ in range(n)],
        "deux_valeurs": [float(rng.choice([0, 10])) for _ in range(n)],
        "constante": [7.0] * n,
        "bimodale": [rng.gauss(10, 2) if rng.random() < 0.5 else rng.gauss(60, 5) for _ in range(n)],
        "tres_grande_echelle": [v * 1e9 for v in lognormal],
        "tres_petite_echelle": [v * 1e-9 for v in lognormal],
        "valeurs_aberrantes": lognormal[:-3] + [1e5, 2e5, 5e5],
        "une_decimale": [round(v, 1) for v in lognormal],
        "sept_valeurs": [3.0, 1.0, 4.0, 1.5, 9.0, 2.6, 5.0],
    }
    with_nulls = list(lognormal)
    for i in rng.sample(range(n), n // 10):
        with_nulls[i] = None
    out["nulls_10pct"] = with_nulls
    heavy = list(lognormal)
    for i in rng.sample(range(n), int(n * 0.3)):
        heavy[i] = None
    out["nulls_30pct"] = heavy
    return out


def make_layer(values):
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=v:double", "t", "memory")
    features = []
    for value in values:
        feature = QgsFeature(layer.fields())
        feature.setAttributes([value])
        feature.setGeometry(QgsGeometry.fromWkt("POLYGON((0 0,1 0,1 1,0 0))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def classify(values, method, count):
    """Classes et classe attribuée à chaque valeur par le rendu de QGIS."""
    layer = make_layer(values)
    renderer = QgsGraduatedSymbolRenderer("v")
    registry = QgsApplication.classificationMethodRegistry()
    renderer.setClassificationMethod(registry.method(method))
    renderer.updateClasses(layer, count)
    ranges = renderer.ranges()
    for index in range(len(ranges)):
        renderer.updateRangeSymbol(
            index, QgsFillSymbol.createSimple({"color": f"{index},0,0"}))
    truth = []
    for value in values:
        if value is None:
            truth.append(None)
            continue
        symbol = renderer.symbolForValue(float(value))
        truth.append(None if symbol is None else symbol.color().red())
    bounds = [[r.lowerValue(), r.upperValue()] for r in ranges]
    if not all(math.isfinite(x) for pair in bounds for x in pair):
        # JSON n'admet ni NaN ni l'infini : à traiter à l'export.
        raise ValueError(f"NonFinite: bornes {bounds}")
    return bounds, truth


def check_null_feature_rule():
    """Un attribut NULL ne reçoit aucun symbole, via le chemin réel du rendu."""
    layer = make_layer([1.0, None, 3.0])
    renderer = QgsGraduatedSymbolRenderer("v")
    renderer.setClassificationMethod(
        QgsApplication.classificationMethodRegistry().method("EqualInterval"))
    renderer.updateClasses(layer, 2)
    context = QgsRenderContext()
    renderer.startRender(context, layer.fields())
    symbols = [renderer.symbolForFeature(f, context) for f in layer.getFeatures()]
    renderer.stopRender(context)
    return [s is not None for s in symbols]


def jenks_determinism():
    rng = random.Random(1)
    report = {}
    for size in (3000, 20000):
        values = [rng.lognormvariate(3, 1.1) for _ in range(size)]
        runs = [classify(values, "Jenks", 5)[0] for _ in range(3)]
        report[str(size)] = all(run == runs[0] for run in runs)
    return report


def main(path):
    app = QgsApplication([], False)
    app.initQgis()
    data = profiles()
    cases = []
    for name, values in data.items():
        modes = [("avec_nulls", values)]
        if None in values:
            # Variante envisagée pour l'export : classer les seules valeurs non nulles.
            modes.append(("sans_nulls", [v for v in values if v is not None]))
        for mode, class_values in modes:
            for method in METHODS:
                for count in CLASS_COUNTS:
                    case = {"profile": name, "mode": mode, "method": method, "n": count}
                    try:
                        if mode == "avec_nulls":
                            case["ranges"], case["truth"] = classify(values, method, count)
                        else:
                            case["ranges"], _ = classify(class_values, method, count)
                            # Vérité : rendu appliqué aux valeurs d'origine.
                            case["truth"] = apply_ranges(values, case["ranges"])
                    except Exception as error:  # noqa: BLE001 - on consigne tout échec
                        case["error"] = f"{type(error).__name__}: {error}"
                    cases.append(case)
    result = {
        "qgis": __import__("qgis.core").core.Qgis.version(),
        "null_feature_has_symbol": check_null_feature_rule(),
        "jenks_deterministic": jenks_determinism(),
        "profiles": data,
        "cases": cases,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, allow_nan=False)
    print(len(cases), "cas ;", sum("error" in c for c in cases), "échecs ;",
          result["jenks_deterministic"], result["null_feature_has_symbol"])
    app.exitQgis()


def apply_ranges(values, bounds):
    """Rendu QGIS construit directement à partir de bornes imposées."""
    renderer = QgsGraduatedSymbolRenderer("v")
    renderer.setSourceSymbol(QgsFillSymbol.createSimple({"color": "0,0,0"}))
    for low, high in bounds:
        renderer.addClassLowerUpper(low, high)
    for index in range(len(bounds)):
        renderer.updateRangeSymbol(
            index, QgsFillSymbol.createSimple({"color": f"{index},0,0"}))
    truth = []
    for value in values:
        if value is None:
            truth.append(None)
            continue
        symbol = renderer.symbolForValue(float(value))
        truth.append(None if symbol is None else symbol.color().red())
    return truth


if __name__ == "__main__":
    if not math.isfinite(1.0):
        raise SystemExit
    main(sys.argv[1])
