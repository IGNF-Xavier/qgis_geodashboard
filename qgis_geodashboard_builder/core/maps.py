"""Cartes supplémentaires d'un dashboard (comparer deux années, deux variables).

La carte principale (`dashboard.map`) est décrite à part ; chaque composant « map » d'un autre
identifiant en est une de plus, sur la même couche : un champ, un dénominateur facultatif, et la même
échelle que la carte principale (`shared`, par défaut) ou la sienne."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence

from .i18n import tr
from .model import Component, Dashboard
from .thematic import MAX_PARTS, MAX_SIZE, MIN_SIZE, SERIES_TEMPLATES, SIZE_COLOR, min_series

MAIN_MAP = "map"
MAX_EXTRA_MAPS = 8
MAP_OPTION_KEYS = {"field", "denominator", "shared", "title", "palette"}
MAP_PALETTES = ("sequential", "diverging")      # couleurs au choix d'une carte à sa propre échelle


def extra_maps(dashboard: Dashboard) -> list[Component]:
    return [c for c in dashboard.components if c.type == "map" and c.id != MAIN_MAP]


def check_map_options(options: Mapping) -> list[tuple[str, str]]:
    problems = []
    if not isinstance(options.get("field"), str) or not options.get("field"):
        problems.append(("field", tr("champ à cartographier obligatoire")))
    for key in ("denominator", "title"):
        value = options.get(key)
        if value is not None and (not isinstance(value, str) or len(value) > 120):
            problems.append((key, tr("texte de 120 caractères au plus attendu")))
    if not isinstance(options.get("shared", True), bool):
        problems.append(("shared", tr("vrai ou faux attendu")))
    if options.get("palette") not in (None, *MAP_PALETTES):
        problems.append(("palette", tr("« sequential » ou « diverging » attendu")))
    return problems


def own_palette(options: Mapping, values: Sequence, main: str | None) -> str:
    """Palette d'une carte classée seule : celle qu'on a choisie ; sinon celle de la carte principale, sauf
    si celle-ci oppose deux couleurs : elles ne sont alors reprises que pour des valeurs de part et d'autre de
    zéro (un nombre ou une part se lit sur un seul dégradé)."""
    chosen = options.get("palette")
    if chosen:
        return chosen
    if main != "diverging":
        return main or "sequential"
    present = [v for v in values if v is not None]
    return "diverging" if any(v < 0 for v in present) and any(v > 0 for v in present) else "sequential"


def same_quantity(first: str, second: str) -> bool:
    """Deux variables qui ne diffèrent que par une année ou un numéro (« Population 2009 » et « Population
    2019 ») mesurent la même chose : elles peuvent partager une échelle. Sinon chacune a la sienne."""
    def stem(name: str) -> str:
        plain = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
        return " ".join(re.sub(r"\d+|[\W_]+", " ", plain).split())

    return bool(stem(first)) and stem(first) == stem(second)


def comparable(dashboard: Dashboard, options: Mapping, names: Mapping[str, str]) -> bool:
    """Échelle commune proposée pour une carte à comparer : seulement quand elle mesure la même chose que la
    carte principale (le choix reste libre ensuite)."""
    spec = dashboard.map
    if spec is None:
        return False
    indicator = next((i for i in dashboard.indicators if i.id == spec.indicator), None)
    if indicator is not None:
        field, denominator = indicator.numerator or indicator.field, indicator.denominator
        label = indicator.label
    else:
        field, denominator, label = spec.field, None, names.get(spec.field, spec.field)
    other, divisor = options.get("field") or "", options.get("denominator")
    if bool(denominator) != bool(divisor) or (divisor and not same_quantity(denominator, divisor)):
        return False
    return same_quantity(field or "", other) or same_quantity(label or "", names.get(other, other))


def is_category(values: Sequence) -> bool:
    """Une variable non numérique se cartographie par catégories."""
    return any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))) for v in values)


def check_thematic(spec: Mapping) -> list[tuple[str, str]]:
    """Ce qu'exige en plus chaque représentation à symboles ou bivariée (clés du fichier)."""
    template, problems = spec.get("template"), []
    if template in (*SIZE_COLOR, "dots", "bivariate") and not (spec.get("field")
                                                                    or spec.get("indicator")):
        problems.append(("field", tr("variable à cartographier obligatoire")))
    if template in (*SIZE_COLOR, "bivariate") and not isinstance(spec.get("color"), str):
        problems.append(("color", tr("seconde variable obligatoire")))
    series = spec.get("series")
    if series is not None and not (isinstance(series, list) and all(isinstance(x, str) for x in series)):
        problems.append(("series", tr("liste de noms de champs attendue")))
    elif template in SERIES_TEMPLATES and not min_series(template) <= len(series or []) <= MAX_PARTS:
        problems.append(("series", tr("de {0} à {1} champs attendus").format(
                                       min_series(template),
                                       MAX_PARTS)))
    colors = spec.get("seriesColors")
    if colors is not None and not (isinstance(colors, list) and all(
            isinstance(c, str) and re.fullmatch("#[0-9A-Fa-f]{6}", c) for c in colors)):
        problems.append(("seriesColors", tr("liste de couleurs #RRGGBB attendue")))
    size = spec.get("symbolSize")
    if size is not None and (isinstance(size, bool) or not isinstance(size, (int, float))
                             or not MIN_SIZE <= size <= MAX_SIZE):
        problems.append(("symbolSize", tr("nombre de {0} à {1} attendu").format(MIN_SIZE, MAX_SIZE)))
    if not isinstance(spec.get("flannery", False), (bool, type(None))):
        problems.append(("flannery", tr("vrai ou faux attendu")))
    value = spec.get("dotValue")
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0):
        problems.append(("dotValue", tr("nombre positif attendu")))
    return problems
