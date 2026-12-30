"""Graphiques du dashboard : types, champs utilisés, contrôles et calcul de référence.

Les options d'un composant `chart` décrivent le graphique ; le navigateur fait le même calcul
(`web/app.js`) sur les lignes visibles (filtre, sélection). Valeurs absentes écartées ; agrégat = somme.

- `bar`      : un indicateur par catégorie (`category`, `indicator`) ;
- `fields`   : répartition de plusieurs champs (`series`), par ex. activités par domaine ;
- `stacked`  : catégories × champs, barres empilées (`category`, `series`) ;
- `grouped`  : catégories × champs, barres côte à côte (`category`, `series`) ;
- `pyramid`  : deux côtés (`left`, `right`), par classe : soit une ligne par classe (`category`),
               soit un couple de champs par classe (`bands`, données « larges ») ;
- `scatter`  : nuage de points, un point par entité (`x`, `y`, `label` facultatif) ;
- `time`     : série temporelle, un indicateur par période (`date`, `indicator`, `period` : year,
               month ou day), périodes dans l'ordre du temps, dessinée en courbe ;
- `histogram`: distribution d'un champ (`x`) ou d'un taux (`x` / `denominator`) en `bins` classes de
               même largeur, fixées sur toutes les lignes pour que l'axe ne bouge pas au filtrage ;
- `box`      : boîtes à moustaches d'un champ ou d'un taux, une par `category` (facultative) ;
               moustaches à 1,5 écart interquartile, valeurs extrêmes nommées par `label` ;
- `ternary`  : diagramme triangulaire de trois champs (`series`), un point par entité (parts en %),
               coloré par `category` (facultative) ;
- `lorenz`   : courbe de concentration de `x`, entités rangées par `x` (ou par `x` / `denominator`,
               qui sert alors de poids, par exemple la population), avec l'indice de Gini ;
- `rank`     : rang-taille de `x` en échelles logarithmiques, avec la pente ajustée.
- `sankey`, `matrix` : flux d'une table (`origin`, `destination`, `value`), sommés par couple ; au
               plus 12 origines et 12 destinations, les plus petites réunies en « Autres ».
`exclude` : valeurs de la catégorie (ou de l'origine et de la destination d'un flux) à ne pas tracer.
Une pyramide peut en superposer une seconde : autres champs (`left2`, `right2`, une ligne par
classe), ou deux valeurs (`splitValues`) d'un champ `split` (deux territoires, deux années).
`percent` : valeurs en part du total (du graphique, ou de la barre pour `stacked`).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .filters import day_of
from .forms import is_years
from .i18n import colon, tr
from .present import format_number
from .seq import zip_strict
from .totals import is_total_label

CHART_KINDS = {"bar": tr("Barres par catégorie"), "fields": tr("Répartition entre plusieurs champs"),
               "stacked": tr("Barres empilées (catégorie × champs)"),
               "grouped": tr("Barres groupées (catégorie × champs)"), "pyramid": tr("Pyramide (deux côtés)"),
               "scatter": tr("Nuage de points (deux champs)"), "time": tr("Série temporelle (par période)"),
               "histogram": tr("Histogramme (distribution)"), "box": tr("Boîtes à moustaches (dispersion)"),
               "ternary": tr("Diagramme triangulaire (trois parts)"),
               "lorenz": tr("Courbe de Lorenz et indice de Gini"), "rank": tr("Rang-taille (logarithmique)"),
               "sankey": tr("Flux : diagramme de Sankey"), "matrix": tr("Flux : matrice origine-destination")}
FLOWS = ("sankey", "matrix")
MAX_NODES = 12
OTHERS = tr("Autres")
OWN_DRAWING = ("scatter", "time", "histogram", "box", "ternary", "lorenz", "rank", *FLOWS)
MAX_GROUPS = 8
DISTRIBUTIONS = ("histogram", "box")
DEFAULT_BINS, MIN_BINS, MAX_BINS = 10, 3, 40
MAX_BOXES = 30
MAX_OUTLIERS = 100
BOX_SERIES = [tr("Moustache basse"), "Q1", tr("Médiane"), "Q3", tr("Moustache haute"), tr("Effectif")]
PERIODS = {"year": tr("Année"), "month": tr("Mois"), "day": tr("Jour")}
_PERIOD_SIZE = {"year": 4, "month": 7, "day": 10}
MAX_POINTS = 5000
DISPLAYS = {"bars": tr("Barres"), "pie": tr("Camembert (parts d'un tout)"), "line": tr(
                                        "Courbe (catégories ordonnées)")}
DISPLAY_KINDS = {"bars": tuple(CHART_KINDS), "pie": ("bar", "fields", "grouped"),
                 "line": ("bar", "fields", "grouped")}
MAX_CHARTS = 60
MAX_SERIES = 12
MAX_BANDS = 30
EXCLUDABLE = ("bar", "stacked", "grouped", "pyramid", "box", *FLOWS)   # lignes à écarter une à une
MAX_EXCLUDED = 1000
CLICKABLE = ("bar", "stacked", "grouped", "pyramid", "box")   # une valeur cliquée filtre l'onglet
OPTION_KEYS = {"kind", "title", "category", "indicator", "series", "bands", "left", "right",
               "leftLabel", "rightLabel", "percent", "unit", "decimals", "source", "dataset", "display",
               "x", "y", "label", "date", "period", "denominator", "bins", "split", "splitValues",
               "left2", "right2", "origin", "destination", "value", "skipTotals", "exclude", "click"}


def kind_of(options: Mapping) -> str:
    return options.get("kind") or "bar"


def chart_fields(options: Mapping) -> list[str]:
    """Champs lus par le graphique (hors indicateur, compté à part), dans l'ordre, sans doublon."""
    names: list[object] = [options.get("category"), options.get("left"), options.get("right"),
                           options.get("x"), options.get("y"), options.get("label"), options.get("date"),
                           options.get("denominator"), options.get("left2"), options.get("right2"),
                           options.get("split"), options.get("origin"), options.get("destination"),
                           options.get("value")]
    names += [s.get("field") for s in _items(options.get("series"))]
    for band in _items(options.get("bands")):
        names += [band.get("left"), band.get("right")]
    return list(dict.fromkeys(n for n in names if isinstance(n, str) and n))


def _items(value: object) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def check_options(options: Mapping, indicator_ids: set[str]) -> list[tuple[str, str]]:
    """Erreurs de structure : (clé, message). Liste vide si les options sont cohérentes."""
    problems: list[tuple[str, str]] = []
    kind = kind_of(options)
    if kind not in CHART_KINDS:
        return [("kind", tr("type de graphique inconnu : {0}").format(kind))]

    def text(key: str, required: bool = True) -> None:
        value = options.get(key)
        if value is None and not required:
            return
        if not isinstance(value, str) or not value.strip():
            problems.append((key, tr("nom de champ attendu")))

    def series(key: str, parts: tuple[str, ...], limit: int) -> None:
        value = options.get(key)
        if not isinstance(value, list) or not value:
            problems.append((key, tr("liste non vide attendue")))
            return
        if len(value) > limit:
            problems.append((key, tr("{0} éléments au plus").format(limit)))
        for k, item in enumerate(value):
            if not isinstance(item, dict) or not all(isinstance(item.get(p), str) and item.get(p)
                                                     for p in ("label", *parts)):
                problems.append((f"{key}[{k}]", tr("attendu : label et {0}").format(
                                                    ', '.join(parts))))

    if kind == "scatter":
        text("x")
        text("y")
        text("label", required=False)
    elif kind == "ternary":
        series("series", ("field",), 3)
        if len(_items(options.get("series"))) != 3:
            problems.append(("series", tr("trois champs exactement")))
        for key in ("category", "label"):
            text(key, required=False)
    elif kind in FLOWS:
        for key in ("origin", "destination", "value"):
            text(key)
    elif kind in ("lorenz", "rank"):
        text("x")
        for key in ("denominator", "label"):
            text(key, required=False)
    elif kind in DISTRIBUTIONS:
        text("x")
        for key in ("denominator", "category", "label"):
            text(key, required=False)
        bins = options.get("bins", DEFAULT_BINS)
        if isinstance(bins, bool) or not isinstance(bins, int) or not MIN_BINS <= bins <= MAX_BINS:
            problems.append(("bins", tr("entier de {0} à {1} attendu").format(MIN_BINS, MAX_BINS)))
    elif kind == "time":
        text("date")
        if options.get("period", "year") not in PERIODS:
            problems.append(("period", tr("période attendue : ") + ", ".join(PERIODS)))
        if options.get("indicator") not in indicator_ids:
            problems.append(("indicator", tr("indicateur « {0} » inconnu").format(
                                              options.get('indicator'))))
    elif kind == "bar":
        text("category")
        if options.get("indicator") not in indicator_ids:
            problems.append(("indicator", tr("indicateur « {0} » inconnu").format(
                                              options.get('indicator'))))
    elif kind == "fields":
        series("series", ("field",), MAX_SERIES)
    elif kind in ("stacked", "grouped"):
        text("category")
        series("series", ("field",), MAX_SERIES)
    else:                                                     # pyramide
        if options.get("bands") is not None:
            series("bands", ("left", "right"), MAX_BANDS)
        else:
            for key in ("category", "left", "right"):
                text(key)
        if options.get("split") is not None:
            text("split")
            values = options.get("splitValues")
            if not isinstance(values, list) or len(values) != 2 or not all(
                    isinstance(v, str) and v for v in values) or values[0] == values[1]:
                problems.append(("splitValues", tr("deux valeurs différentes attendues")))
            if options.get("left2") is not None:
                problems.append(("left2", tr("choisissez soit d'autres champs, soit deux valeurs")))
        elif options.get("left2") is not None or options.get("right2") is not None:
            text("left2")
            text("right2")
            if options.get("bands") is not None:
                problems.append(("left2", tr("réservé aux pyramides d'une ligne par classe")))
    display = options.get("display", "bars")
    if display not in DISPLAYS:
        problems.append(("display", tr("affichage attendu : ") + ", ".join(DISPLAYS)))
    elif kind not in DISPLAY_KINDS[display]:
        problems.append(("display", tr("« {0} » ne convient pas à ce type de graphique").format(
                                        DISPLAYS[display])))
    elif display == "pie" and kind == "grouped" and len(_items(options.get("series"))) > 1:
        problems.append(("display", tr("un camembert ne montre qu'une série : n'en cochez qu'une")))
    excluded = options.get("exclude")
    if excluded is not None and not (isinstance(excluded, list) and len(excluded) <= MAX_EXCLUDED
                                     and all(isinstance(v, str) for v in excluded)):
        problems.append(("exclude", tr("liste de {0} textes au plus attendue").format(MAX_EXCLUDED)))
    for key in ("title", "leftLabel", "rightLabel", "unit", "source"):
        if key in options and not isinstance(options[key], str):
            problems.append((key, tr("texte attendu")))
    for key in ("percent", "skipTotals", "click"):
        if key in options and not isinstance(options[key], bool):
            problems.append((key, tr("booléen attendu")))
    decimals = options.get("decimals")
    if decimals is not None and (isinstance(decimals, bool) or not isinstance(decimals, int)
                                 or not 0 <= decimals <= 6):
        problems.append(("decimals", tr("entier de 0 à 6 attendu")))
    return problems


def default_title(options: Mapping, indicator_label: str | None = None,
                  names: Mapping[str, str] | None = None) -> str:
    """Titre automatique ; `names` : libellés saisis, par nom de champ."""
    def name(key: str):
        value = options.get(key)
        return (names or {}).get(value) or value

    kind = kind_of(options)
    if options.get("title"):
        return str(options["title"])
    if kind == "bar":
        return tr("{0} par {1}").format(indicator_label or tr("Valeur"), name('category'))
    if kind == "pyramid":
        return tr("Pyramide")
    if kind == "scatter":
        return tr("{0} selon {1}").format(name('y'), name('x'))
    if kind == "time":
        return tr("{0} par {1}").format(
                   indicator_label or tr("Valeur"),
                   PERIODS.get(options.get('period', 'year'), '').lower())
    if kind == "fields":
        return tr("Répartition")
    if kind == "ternary":
        return " / ".join(s.get("label", "") for s in _items(options.get("series"))) or tr("Triangle")
    if kind in FLOWS:
        return tr("Flux de {0} vers {1}").format(name('origin'), name('destination'))
    if kind == "lorenz":
        return tr("Concentration de {0}").format(name('x'))
    if kind == "rank":
        return tr("Rang-taille de {0}").format(name('x'))
    if kind in DISTRIBUTIONS:
        what = name("x")
        if options.get("denominator"):
            what = f"{what} / {name('denominator')}"
        if kind == "histogram":
            return tr("Distribution de {0}").format(what)
        by = tr(" par {0}").format(name('category')) if options.get("category") else ""
        return tr("Dispersion de {0}{1}").format(what, by)
    return tr("Répartition par {0}").format(name('category'))


@dataclass
class ChartData:
    """Résultat d'un graphique : une ligne par catégorie (ou par classe), une valeur par série."""

    categories: list[str]
    series: list[str]
    values: list[list[float | None]]                 # values[catégorie][série]
    warnings: list[str] = field(default_factory=list)
    domain: tuple[float, float] | None = None        # distribution : étendue de toutes les lignes
    outliers: list[list[tuple[str, float]]] = field(default_factory=list)   # boîtes : par catégorie
    decimals: int | None = None                      # distribution : précision des valeurs affichées
    groups: list[str] = field(default_factory=list)  # triangle : catégorie de chaque point
    note: str = ""                                   # indice de Gini, pente du rang-taille


def _valid(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _sum(column: Sequence[object], rows: Sequence[int]) -> float | None:
    values = [column[i] for i in rows if _valid(column[i])]
    return math.fsum(values) if values else None


def _key(value: object) -> str:
    return "(vide)" if value is None else str(value)


def row_label(value: object) -> str:
    """Nom d'une ligne tel que le navigateur l'écrit (2015.0 se lit « 2015 »), pour `exclude`."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return _key(value)


def kept_rows(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> list[int]:
    """Lignes à tracer : sans celles que le graphique écarte (`exclude`)."""
    excluded = set(options.get("exclude") or ())
    kind = kind_of(options)
    if not excluded or kind not in EXCLUDABLE:
        return rows
    names = ("origin", "destination") if kind in FLOWS else ("category",)
    read = [columns[options[n]] for n in names if options.get(n) in columns]
    return [i for i in rows if not any(row_label(column[i]) in excluded for column in read)]


def _measure(options: Mapping, columns: Mapping[str, Sequence], size: int) -> list[float | None]:
    """Valeur de chaque ligne : le champ `x`, ou son rapport à `denominator`."""
    xs = columns[options["x"]]
    if not options.get("denominator"):
        return [float(xs[i]) if _valid(xs[i]) else None for i in range(size)]
    ds = columns[options["denominator"]]
    return [xs[i] / ds[i] if _valid(xs[i]) and _valid(ds[i]) and ds[i] else None for i in range(size)]


def decimals_for(low: float, high: float) -> int:
    span = high - low or abs(high)
    return 3 if span < 1 else 2 if span < 10 else 1 if span < 100 else 0


def quantile(ordered: Sequence[float], share: float) -> float:
    """Quantile par interpolation linéaire entre les rangs voisins (liste triée, non vide)."""
    position = (len(ordered) - 1) * share
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _distribution(options: Mapping, columns: Mapping[str, Sequence], rows: list[int],
                  size: int) -> ChartData:
    values = _measure(options, columns, size)
    present = [v for v in values if v is not None]
    kind = kind_of(options)
    if not present:
        return ChartData([], [], [])
    low, high = min(present), max(present)
    digits = options.get("decimals")
    digits = decimals_for(low, high) if digits is None else digits
    if kind == "histogram":
        bins = options.get("bins", DEFAULT_BINS) if high > low else 1
        width = (high - low) / bins
        counts = [0.0] * bins
        for i in rows:
            if values[i] is not None:
                counts[min(bins - 1, int((values[i] - low) / width)) if width else 0] += 1
        labels = [f"{format_number(low + k * width, None, digits)} – "
                  f"{format_number(low + (k + 1) * width if k < bins - 1 else high, None, digits)}"
                  for k in range(bins)]
        data = ChartData(labels, [tr("Entités")], [[c] for c in counts], domain=(low, high), decimals=digits)
        if options.get("percent"):
            _to_percent(data, per_row=False)
        return data
    category, label = options.get("category"), options.get("label")
    groups: dict[str, list[tuple[float, int]]] = {}
    for i in rows:
        if values[i] is not None:
            key = _key(columns[category][i]) if category else tr("Ensemble")
            groups.setdefault(key, []).append((values[i], i))
    data = ChartData([], list(BOX_SERIES), [], domain=(low, high), decimals=digits)
    for key, members in list(groups.items())[:MAX_BOXES]:
        members.sort()
        ordered = [v for v, _i in members]
        q1, median, q3 = (quantile(ordered, s) for s in (0.25, 0.5, 0.75))
        reach = 1.5 * (q3 - q1)
        inside = [v for v in ordered if q1 - reach <= v <= q3 + reach]
        data.categories.append(key)
        data.values.append([inside[0], q1, median, q3, inside[-1], float(len(ordered))])
        data.outliers.append([(_key(columns[label][i]) if label else str(i + 1), v)
                              for v, i in members if v < inside[0] or v > inside[-1]][:MAX_OUTLIERS])
    if len(groups) > MAX_BOXES:
        data.warnings.append(tr("{0} boîtes affichées sur {1}").format(MAX_BOXES, len(groups)))
    return data


def _text_of(columns: Mapping[str, Sequence], name: str | None, i: int) -> str:
    return _key(columns[name][i]) if name else str(i + 1)


def _ternary(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> ChartData:
    items = _items(options.get("series"))
    fields = [s["field"] for s in items]
    category, label = options.get("category"), options.get("label")
    data = ChartData([], [s["label"] for s in items], [])
    skipped = 0
    for i in rows:
        parts = [columns[f][i] for f in fields]
        if not all(_valid(v) and v >= 0 for v in parts) or not math.fsum(parts):
            skipped += 1
            continue
        if len(data.values) >= MAX_POINTS:
            continue
        total = math.fsum(parts)
        data.values.append([100 * v / total for v in parts])
        data.categories.append(_text_of(columns, label, i))
        data.groups.append(_key(columns[category][i]) if category else "")
    if skipped:
        data.warnings.append(tr("{0} entité(s) sans les trois valeurs, écartées").format(skipped))
    return data


def gini(points: Sequence[tuple[float, float]]) -> float:
    """Indice de Gini d'une courbe de Lorenz donnée par ses points cumulés (parts de 0 à 1)."""
    area, previous = 0.0, (0.0, 0.0)
    for x, y in points:
        area += (x - previous[0]) * (y + previous[1])
        previous = (x, y)
    return 1 - area


def _lorenz(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> ChartData:
    xs = columns[options["x"]]
    weights = columns[options["denominator"]] if options.get("denominator") else None
    items = []                                      # (rang, poids, quantité)
    for i in rows:
        if not (_valid(xs[i]) and xs[i] >= 0):
            continue
        if weights is None:
            items.append((float(xs[i]), 1.0, float(xs[i])))
        elif _valid(weights[i]) and weights[i] > 0:
            items.append((xs[i] / weights[i], float(weights[i]), float(xs[i])))
    items.sort()
    total_w, total_x = math.fsum(w for _r, w, _x in items), math.fsum(x for _r, _w, x in items)
    if len(items) < 2 or not total_x:
        return ChartData([], [], [], warnings=[tr("pas assez de valeurs positives")])
    points, sum_w, sum_x = [], 0.0, 0.0
    for _r, w, x in items:
        sum_w += w
        sum_x += x
        points.append((sum_w / total_w, sum_x / total_x))
    step = max(1, len(points) // 200)                # tracé allégé ; l'indice porte sur tout
    drawn = points[step - 1::step]
    if drawn[-1] != points[-1]:
        drawn.append(points[-1])
    value = gini(points)
    data = ChartData([""] * (len(drawn) + 1), [tr("Part cumulée des entités"), tr(
                                        "Part cumulée des valeurs")],
                     [[0.0, 0.0]] + [[100 * a, 100 * b] for a, b in drawn])
    data.note = tr("Indice de Gini : {0} ({1} entités)").format(
                    format_number(value, None, 3),
                    len(items))
    return data


def _rank(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> ChartData:
    xs, label = columns[options["x"]], options.get("label")
    ordered = sorted(((float(xs[i]), i) for i in rows if _valid(xs[i]) and xs[i] > 0),
                     key=lambda p: (-p[0], p[1]))
    data = ChartData([_text_of(columns, label, i) for _v, i in ordered[:MAX_POINTS]],
                     [tr("Rang"), options["x"]],
                     [[float(k + 1), v] for k, (v, _i) in enumerate(ordered[:MAX_POINTS])])
    if len(data.values) > 1:
        lx = [math.log10(r) for r, _v in data.values]
        ly = [math.log10(v) for _r, v in data.values]
        mx, my = math.fsum(lx) / len(lx), math.fsum(ly) / len(ly)
        slope = (math.fsum((a - mx) * (b - my) for a, b in zip_strict(lx, ly))
                 / math.fsum((a - mx) ** 2 for a in lx))
        data.note = tr("Pente ajustée : {0} (loi rang-taille : -1)").format(
                        format_number(slope, None, 2))
    if len(ordered) > MAX_POINTS:
        data.warnings.append(tr("{0} valeurs affichées sur {1}").format(MAX_POINTS, len(ordered)))
    return data


def _split_pyramid(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> ChartData:
    """Deux pyramides : autres champs, ou deux valeurs d'un champ ; séries G1, D1, G2, D2."""
    left = options.get("leftLabel") or tr("Gauche")
    right = options.get("rightLabel") or tr("Droite")
    plain = {k: v for k, v in options.items() if k not in ("split", "splitValues", "left2", "right2")}
    split = options.get("split")
    if split:                     # une valeur par pyramide ; sinon les champs de chaque côté
        names = [value for value in options["splitValues"] for _side in (left, right)]
        sides = [compute_chart(plain, columns, [i for i in rows if _key(columns[split][i]) == name])
                 for name in options["splitValues"]]
    else:
        names = [options["left"], options["right"], options["left2"], options["right2"]]
        sides = [compute_chart(plain, columns, rows),
                 compute_chart({**plain, "left": options["left2"], "right": options["right2"]},
                               columns, rows)]
    order = list(dict.fromkeys([*sides[0].categories, *sides[1].categories]))
    tables = [dict(zip_strict(side.categories, side.values)) for side in sides]
    data = ChartData(order, [f"{side} ({name})" for side, name in zip_strict((left, right) * 2, names)],
                     [[*tables[0].get(c, [None, None]), *tables[1].get(c, [None, None])] for c in order])
    for side in sides:
        data.warnings += side.warnings
    return data


def _summable(options: Mapping) -> bool:
    """Faux pour des pourcentages ou des taux « pour cent, pour mille » : leur somme ne veut rien dire."""
    text = f"{options.get('unit') or ''} {options.get('value') or ''}"
    return "%" not in text and "‰" not in text


def _flows(options: Mapping, columns: Mapping[str, Sequence], rows: list[int]) -> ChartData:
    origins, targets = columns[options["origin"]], columns[options["destination"]]
    amounts = columns[options["value"]]
    pairs: dict[tuple[str, str], float] = {}
    skipped = 0
    for i in rows:
        if not (_valid(amounts[i]) and amounts[i] > 0) or origins[i] is None or targets[i] is None:
            skipped += 1
            continue
        key = (str(origins[i]), str(targets[i]))
        pairs[key] = pairs.get(key, 0.0) + amounts[i]

    def nodes(side: int) -> tuple[list[str], dict[str, str]]:
        totals: dict[str, float] = {}
        for key, value in pairs.items():
            totals[key[side]] = totals.get(key[side], 0.0) + value
        ordered = sorted(totals, key=lambda name: (-totals[name], name))
        if len(ordered) <= MAX_NODES:
            return ordered, {name: name for name in ordered}
        kept = ordered[:MAX_NODES - 1]
        return [*kept, OTHERS], {name: name if name in kept else OTHERS for name in ordered}

    left, left_of = nodes(0)
    right, right_of = nodes(1)
    matrix = [[0.0] * len(right) for _ in left]
    for (origin, target), value in pairs.items():
        matrix[left.index(left_of[origin])][right.index(right_of[target])] += value
    data = ChartData(left, right, [[v or None for v in row] for row in matrix])
    kind = options.get("kind")
    total = tr("Total des flux") if kind == "sankey" else tr(
                                        "Total")      # une matrice compte aussi autre chose
    if pairs and _summable(options):
        data.note = f"{total}{colon()}{format_number(math.fsum(pairs.values()))}"
    if skipped:
        data.warnings.append(tr("{0} ligne(s) sans origine, destination ou valeur positive, écartées").format(
                                 skipped))
    return data


def compute_chart(options: Mapping, columns: Mapping[str, Sequence[object]],
                  rows: Sequence[int] | None = None, indicator_value=None) -> ChartData:
    """Calcul de référence (le navigateur fait le même). `indicator_value(rows)` sert au type `bar`."""
    size = len(next(iter(columns.values()))) if columns else 0
    rows = list(range(size)) if rows is None else list(rows)
    kind = kind_of(options)
    category = options.get("category")
    rows = kept_rows(options, columns, rows)
    if options.get("skipTotals") and category in columns:      # lignes « Total » écartées
        rows = [i for i in rows if not is_total_label(columns[category][i])]

    def groups(name: str) -> dict[str, list[int]]:
        out: dict[str, list[int]] = {}
        for i in rows:
            out.setdefault(_key(columns[name][i]), []).append(i)
        return out

    series_items = _items(options.get("series"))
    if kind in FLOWS:
        return _flows(options, columns, rows)
    if kind == "ternary":
        return _ternary(options, columns, rows)
    if kind == "lorenz":
        return _lorenz(options, columns, rows)
    if kind == "rank":
        return _rank(options, columns, rows)
    if kind == "pyramid" and (options.get("split") or options.get("left2")):
        return _split_pyramid(options, columns, rows)
    if kind in DISTRIBUTIONS:
        return _distribution(options, columns, rows, size)
    if kind == "scatter":
        xs, ys, label = columns[options["x"]], columns[options["y"]], options.get("label")
        points = [i for i in rows if _valid(xs[i]) and _valid(ys[i])]
        data = ChartData([_key(columns[label][i]) if label else str(i + 1) for i in points[:MAX_POINTS]],
                         [options["x"], options["y"]],
                         [[float(xs[i]), float(ys[i])] for i in points[:MAX_POINTS]])
        if len(points) > MAX_POINTS:
            data.warnings.append(tr("{0} points affichés sur {1}").format(MAX_POINTS, len(points)))
        return data
    if kind == "time":
        size = _PERIOD_SIZE.get(options.get("period", "year"), 4)
        periods: dict[str, list[int]] = {}
        for i in rows:
            day = day_of(columns[options["date"]][i])
            if day is not None:
                periods.setdefault(day[:size], []).append(i)
        order = sorted(periods)
        data = ChartData(order, [tr("valeur")],
                         [[indicator_value(periods[p]) if indicator_value else float(len(periods[p]))]
                          for p in order])
        if options.get("percent"):
            _to_percent(data, per_row=False)
        return data
    if kind == "bar":
        grouped = groups(options["category"])
        data = ChartData(list(grouped), [tr("valeur")],
                         [[indicator_value(members) if indicator_value else float(len(members))]
                          for members in grouped.values()])
    elif kind == "fields":
        data = ChartData([s["label"] for s in series_items], [tr("valeur")],
                         [[_sum(columns[s["field"]], rows)] for s in series_items])
    elif kind in ("stacked", "grouped"):
        grouped = groups(options["category"])
        data = ChartData(list(grouped), [s["label"] for s in series_items],
                         [[_sum(columns[s["field"]], members) for s in series_items]
                          for members in grouped.values()])
    else:
        labels = [options.get("leftLabel") or tr("Gauche"), options.get("rightLabel") or tr("Droite")]
        bands = _items(options.get("bands"))
        if bands:
            data = ChartData([b["label"] for b in bands], labels,
                             [[_sum(columns[b["left"]], rows), _sum(columns[b["right"]], rows)]
                              for b in bands])
        else:
            grouped = groups(options["category"])
            data = ChartData(list(grouped), labels,
                             [[_sum(columns[options["left"]], members),
                               _sum(columns[options["right"]], members)]
                              for members in grouped.values()])
    if options.get("percent"):
        _to_percent(data, per_row=kind == "stacked")
    if options.get("display") == "line" and kind != "fields" and is_years(data.categories):
        order = sorted(range(len(data.categories)), key=lambda k: float(data.categories[k]))
        data.categories = [data.categories[k] for k in order]
        data.values = [data.values[k] for k in order]
    return data


def _to_percent(data: ChartData, per_row: bool) -> None:
    if per_row:
        for row in data.values:
            total = math.fsum(v for v in row if v is not None)
            row[:] = [None if v is None or not total else 100 * v / total for v in row]
        return
    total = math.fsum(v for row in data.values for v in row if v is not None)
    if not total:
        data.warnings.append(tr("total nul : parts impossibles"))
        return
    data.values = [[None if v is None else 100 * v / total for v in row] for row in data.values]


def chart_problem(options: Mapping, numeric: set[str], categories: set[str],
                  indicator_ids: set[str], temporal: set[str] | None = None) -> str:
    """Pourquoi un graphique est inutilisable avec ces champs (texte vide s'il l'est)."""
    structure = check_options(options, indicator_ids)
    if structure:
        key, message = structure[0]
        return f"{key}{colon()}{message}"
    kind = kind_of(options)
    category = options.get("category")
    if category and kind not in ("fields", "histogram") and category not in categories:
        return tr("« {0} » n'est pas une catégorie utilisable").format(category)
    if kind == "time" and temporal is not None and options.get("date") not in temporal:
        return tr("« {0} » n'est pas un champ de dates").format(options.get('date'))
    for name in chart_fields(options):
        free = (category, options.get("label"), options.get("date"), options.get("split"),
                options.get("origin"), options.get("destination"))
        if name in (options.get("x"), options.get("y")) or name not in free:
            if name in numeric:
                continue
            return tr("« {0} » absent ou non numérique").format(name)
    return ""
