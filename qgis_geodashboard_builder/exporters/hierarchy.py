"""Bloc « niveaux géographiques » de l'export : arbre, noms, contours et valeurs de carte par niveau."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from ..core import palettes
from ..core.classification import ClassificationResult, class_counts
from ..core.hierarchy import ADDITIVE_ROLES, Tree, unit_values
from ..core.i18n import tr
from ..core.maps import extra_maps, own_palette
from ..core.model import Dashboard, Indicator
from .manifest import ExportError, _extras, _json_value

TEMPLATES = ("choropleth", "categorical", "proportional_symbols")
Classify = Callable[[list, str, int, "list | None"], ClassificationResult]


def shared_fields(dashboard: Dashboard) -> list[str]:
    """Champs qu'une couche de niveau peut fournir elle-même (mêmes noms que la couche principale)."""
    names: list[str] = []
    for i in dashboard.indicators:
        if not i.dataset:
            names += [i.field, i.numerator, i.denominator, i.previous, i.previous_denominator]
    if dashboard.map is not None:
        names.append(dashboard.map.field)
    for component in extra_maps(dashboard):
        names += [component.options.get("field"), component.options.get("denominator")]
    return list(dict.fromkeys(n for n in names if n))


def not_aggregable(dashboard: Dashboard) -> list[str]:
    """Champs qu'on ne calcule pas depuis les unités fines : ceux déclarés, et les taux."""
    main = dashboard.sources[0].id
    rates = [f.name for f in dashboard.fields if f.source == main and f.role.value not in ADDITIVE_ROLES]
    return list(dict.fromkeys([*dashboard.hierarchy.get("notAggregable", []), *rates]))


def _numbers(values: Sequence) -> list:
    return [v if isinstance(v, (int, float)) and not isinstance(v, bool) else None for v in values]


def _units(dashboard: Dashboard, tree: Tree, level: str, rows: Sequence[int], main: Mapping,
           provided: Mapping, indicator: Indicator) -> list:
    """Valeur de chaque unité du niveau : agrégée depuis les unités fines, ou fournie par sa couche."""
    additive = True
    if indicator.type != "ratio":
        additive = indicator.field not in not_aggregable(dashboard) and indicator.type in ("sum", "count")
    return _numbers(unit_values(indicator, main, rows, len(tree.levels[level].codes),
                                provided=provided.get(indicator.field or ""), additive=additive))


def _classed(values: list, pool: list, method: str | None, classes: int | None, thresholds: list | None,
             palette: str, classify: Classify) -> dict:
    """Classes d'un aplat ; `pool` : valeurs à couvrir (avec celles des cartes à la même échelle)."""
    present = [v for v in pool if v is not None]
    if not present:
        return {"ranges": [], "colors": [], "counts": []}
    wanted = min(classes or 5, len(set(present)))
    if wanted < 2:
        ranges = [(present[0], present[0])]
    else:
        ranges = [tuple(r) for r in classify(pool, method or "quantile", wanted, thresholds).ranges]
    return {"ranges": [list(r) for r in ranges], "counts": class_counts(ranges, values),
            "colors": palettes.colors(palette, max(1, len(ranges)))}


def _map_level(dashboard: Dashboard, tree: Tree, level: str, rows: Sequence[int], main: Mapping,
               provided: Mapping, classify: Classify) -> tuple[dict | None, dict]:
    """Carte principale et cartes à comparer d'un niveau : (bloc principal, blocs par composant)."""
    spec = dashboard.map
    if spec is None:
        return None, {}
    units = len(tree.levels[level].codes)
    palette = spec.palette or "sequential"
    extras = _extras(dashboard, main)

    def texts(name: str) -> list:
        return [None if v is None else str(v) for v in provided.get(name) or [None] * units]

    def numbers(component) -> list:
        field_name, denominator = component.options["field"], component.options.get("denominator")
        indicator = (Indicator("_carte", "", "ratio", numerator=field_name, denominator=denominator)
                     if denominator else Indicator("_carte", "", "sum", field=field_name))
        return _units(dashboard, tree, level, rows, main, provided, indicator)

    block: dict = {"template": spec.template, "noData": palettes.NO_DATA}
    values: list = []
    if spec.template == "categorical":
        names = [spec.field]
        names += [c.options["field"] for c, _v, category, shared in extras if category and shared]
        categories = sorted({str(v) for name in names for v in main[name] if v is not None})
        block.update(values=texts(spec.field), categories=categories,
                     colors=palettes.colors("qualitative", max(1, len(categories))))
    else:
        indicator = next((i for i in dashboard.indicators if i.id == spec.indicator), None)
        values = _units(dashboard, tree, level, rows, main, provided,
                        indicator or Indicator("_carte", "", "sum", field=spec.field))
        block["values"] = values
    compared = {c.id: numbers(c) for c, _v, category, _s in extras if not category}
    same_scale = [v for c, _v, category, shared in extras if shared and not category for v in compared[c.id]]

    if spec.template == "choropleth":
        block.update(_classed(values, values + same_scale, spec.classification, spec.classes,
                              spec.thresholds, palette, classify))
    elif spec.template == "proportional_symbols":
        present = [v for v in values + same_scale if v is not None and v > 0]
        block.update(colors=palettes.colors(palette, 1), maxValue=max(present, default=0), maxRadius=28)

    others: dict = {}
    method = spec.classification if spec.classification != "manual" else "quantile"
    for component, finest, category, shared in extras:
        if category:
            found = texts(component.options["field"])
            categories = block["categories"] if shared else sorted({str(v) for v in finest if v is not None})
            colors = block["colors"] if shared else palettes.colors("qualitative", max(1, len(categories)))
            others[component.id] = {"template": "categorical", "values": found, "categories": categories,
                                    "colors": colors, "noData": palettes.NO_DATA}
            continue
        own = compared[component.id]
        if shared and spec.template == "proportional_symbols":
            others[component.id] = {**block, "values": own}
        elif shared and spec.template == "choropleth":
            others[component.id] = {**block, "values": own,
                                    "counts": class_counts([tuple(r) for r in block["ranges"]], own)}
        else:       # palette choisie d'après les unités les plus fines : la même à tous les niveaux
            chosen = own_palette(component.options, finest, spec.palette)
            others[component.id] = {"template": "choropleth", "values": own, "noData": palettes.NO_DATA,
                                    **_classed(own, own, method, spec.classes, None, chosen, classify)}
    return block, others


def hierarchy_block(dashboard: Dashboard, tree: Tree, main: Mapping[str, Sequence],
                    columns: Mapping[str, Mapping[str, Sequence]], shapes: Mapping[str, list],
                    classify: Classify) -> dict:
    """`columns` et `shapes` : par niveau, colonnes lues et contours GeoJSON (dans l'ordre de la couche)."""
    spec = dashboard.hierarchy
    if tree.errors:
        raise ExportError(tr("niveaux géographiques : ") + " ; ".join(tree.errors))
    if dashboard.map is not None and dashboard.map.template not in TEMPLATES:
        raise ExportError(tr("avec des niveaux géographiques, la carte est un aplat de couleurs, des "
                             "catégories ou des cercles proportionnels"))
    size = len(next(iter(main.values()))) if main else 0
    levels = {}
    for declared in spec["levels"]:
        level = tree.levels[declared["id"]]
        data = columns[declared["id"]]
        provided = {name: [_json_value(data[name][f]) if f >= 0 else None for f in level.features]
                    for name in shared_fields(dashboard) if name in data}
        path = next((k for k, p in enumerate(spec["paths"])
                     if any(s["level"] == declared["id"] for s in p["steps"])), None)
        if path is None:
            continue
        step = next(k for k, s in enumerate(spec["paths"][path]["steps"]) if s["level"] == declared["id"])
        geometry = shapes.get(declared["id"]) or []
        block, others = _map_level(dashboard, tree, declared["id"], tree.rows[path][step], main, provided,
                                   classify)
        levels[declared["id"]] = {
            "label": level.label, "names": level.names,
            "geometry": [geometry[f] if 0 <= f < len(geometry) else None for f in level.features],
            "provided": provided,
            "map": block, "maps": others}
    name = spec["finest"]["name"]
    return {
        "rootLabel": spec.get("rootLabel") or tr("Ensemble"),
        "finest": {"label": spec["finest"]["label"],
                   "names": [None if v is None else str(v) for v in main[name]] if size else []},
        "nameField": name,
        "levels": levels,
        "paths": [{"id": p["id"], "label": p.get("label") or p["id"],
                   "steps": [s["level"] for s in p["steps"]],
                   "parents": tree.parents[k], "rows": tree.rows[k]}
                  for k, p in enumerate(spec["paths"])],
        "notAggregable": not_aggregable(dashboard),
    }


def split_geometry(shapes: list, parents: Sequence[int]) -> dict[str, list]:
    """Contours fins découpés par unité parente : nom de fichier → [[ligne, géométrie], …]."""
    out: dict[str, list] = {}
    for row, (shape, parent) in enumerate(zip(shapes, parents)):
        out.setdefault(f"chunk_{parent}", []).append([row, shape])
    return out
