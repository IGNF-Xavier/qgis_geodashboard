"""Cartes supplémentaires d'un dashboard (comparer deux années, deux variables).

La carte principale (`dashboard.map`) est décrite à part ; chaque composant « map » d'un autre
identifiant en est une de plus, sur la même couche : un champ, un dénominateur facultatif, et la même
échelle que la carte principale (`shared`, par défaut) ou la sienne."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .model import Component, Dashboard
from .thematic import MAX_PARTS

MAIN_MAP = "map"
MAX_EXTRA_MAPS = 8
MAP_OPTION_KEYS = {"field", "denominator", "shared", "title"}


def extra_maps(dashboard: Dashboard) -> list[Component]:
    return [c for c in dashboard.components if c.type == "map" and c.id != MAIN_MAP]


def check_map_options(options: Mapping) -> list[tuple[str, str]]:
    problems = []
    if not isinstance(options.get("field"), str) or not options.get("field"):
        problems.append(("field", "champ à cartographier obligatoire"))
    for key in ("denominator", "title"):
        value = options.get(key)
        if value is not None and (not isinstance(value, str) or len(value) > 120):
            problems.append((key, "texte de 120 caractères au plus attendu"))
    if not isinstance(options.get("shared", True), bool):
        problems.append(("shared", "vrai ou faux attendu"))
    return problems


def is_category(values: Sequence) -> bool:
    """Une variable non numérique se cartographie par catégories."""
    return any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))) for v in values)


def check_thematic(spec: Mapping) -> list[tuple[str, str]]:
    """Ce qu'exige en plus chaque représentation à symboles ou bivariée (clés du fichier)."""
    template, problems = spec.get("template"), []
    if template in ("colored_symbols", "dots", "bivariate") and not (spec.get("field")
                                                                    or spec.get("indicator")):
        problems.append(("field", "variable à cartographier obligatoire"))
    if template in ("colored_symbols", "bivariate") and not isinstance(spec.get("color"), str):
        problems.append(("color", "seconde variable obligatoire"))
    series = spec.get("series")
    if series is not None and not (isinstance(series, list) and all(isinstance(x, str) for x in series)):
        problems.append(("series", "liste de noms de champs attendue"))
    elif template in ("pie", "bars") and not 2 <= len(series or []) <= MAX_PARTS:
        problems.append(("series", f"de 2 à {MAX_PARTS} champs attendus"))
    value = spec.get("dotValue")
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0):
        problems.append(("dotValue", "nombre positif attendu"))
    return problems
