"""Données diffusées dans l'export, construites sans QGIS.

Seuls les champs que les composants utilisent sont écrits ; tout le reste de la table
source reste sur le poste de l'utilisateur.
"""

from __future__ import annotations

import datetime
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ..core import palettes
from ..core.charts import FLOWS, default_title
from ..core.classification import ClassificationResult, assign_class, class_counts, describe_ranges
from ..core.decor import image_src
from ..core.header import KEY as HEADER_KEY
from ..core.header import header_of
from ..core.i18n import language, tr, web_texts
from ..core.indicators import row_values
from ..core.layout import COLUMNS, GAP, ROW, frames_of
from ..core.maps import MAIN_MAP, extra_maps, is_category, own_palette
from ..core.model import Dashboard, Indicator, Role
from ..core.style import LayerStyle
from ..core.templates import build_pages, required_fields
from ..core.territory import ENTITY_FIELD, ENTITY_LABEL, territory_label
from ..core.thematic import FLANNERY_EXPONENT, THEMATIC_TEMPLATES
from ..core.units import (
    annotation,
    chart_annotation,
    common,
    field_meta,
    in_points,
    indicator_meta,
    previous_period,
    titled,
)
from . import thematic

ENGINE_VERSION = 1
PROPORTIONAL_MAX_RADIUS = 28
SHARED_NOTE = tr("Même échelle pour les cartes comparées")


class ExportCancelled(Exception):  # noqa: N818 - une annulation n'est pas une erreur
    """L'utilisateur a annulé l'export : rien n'a été écrit."""


class ExportError(ValueError):
    pass


def _json_value(value: object) -> object:
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return str(value)


def shared_columns(dashboard: Dashboard, columns: Mapping[str, Sequence]) -> dict[str, list]:
    """Colonnes à diffuser : exactement celles que les composants utilisent."""
    wanted = required_fields(dashboard)
    missing = [name for name in wanted if name not in columns]
    if missing:
        raise ExportError(tr("champ(s) absent(s) des données lues : {0}").format(', '.join(missing)))
    return {name: [_json_value(v) for v in columns[name]] for name in wanted}


@dataclass(frozen=True)
class ExportPlan:
    """Ce que l'export va diffuser, avant d'écrire quoi que ce soit."""

    fields: tuple[str, ...]
    not_shared: tuple[str, ...]
    attribute_bytes: int
    count: int


def plan_export(dashboard: Dashboard, columns: Mapping[str, Sequence], count: int) -> ExportPlan:
    shared = shared_columns(dashboard, columns)
    size = len(json.dumps(shared, ensure_ascii=False).encode("utf-8"))
    return ExportPlan(tuple(shared), tuple(n for n in columns if n not in shared), size, count)


def _map_values(spec_field: str | None, denominator: str | None,
                columns: Mapping[str, Sequence]) -> list:
    """Valeurs cartographiées d'une carte supplémentaire : le champ, ou son rapport au dénominateur."""
    if denominator:
        return row_values(Indicator("m", "", "ratio", numerator=spec_field, denominator=denominator), columns)
    values = list(columns[spec_field])
    if is_category(values):
        return [None if v is None else str(v) for v in values]
    return [float(v) if v is not None and math.isfinite(v) else None for v in values]


def _main_values(dashboard: Dashboard, columns: Mapping[str, Sequence]) -> list:
    spec = dashboard.map
    if spec.indicator:
        indicator = next((i for i in dashboard.indicators if i.id == spec.indicator), None)
        if indicator is None:
            raise ExportError(tr("indicateur de carte inconnu : {0}").format(spec.indicator))
        return row_values(indicator, columns)
    if not spec.field:
        raise ExportError(tr("la carte n'a ni indicateur ni champ"))
    return [float(v) if isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v) else None for v in columns[spec.field]]


def _extras(dashboard: Dashboard, columns: Mapping[str, Sequence], graduated: bool = True) -> list[tuple]:
    """(composant, valeurs, catégorielle, échelle commune) de chaque carte supplémentaire."""
    out = []
    for component in extra_maps(dashboard):
        options = component.options
        if options["field"] not in columns:
            raise ExportError(tr("carte : champ absent : {0}").format(options['field']))
        values = _map_values(options["field"], options.get("denominator"), columns)
        category = is_category(values)
        main = dashboard.map.template
        compatible = (graduated and not category if main == "qgis"
                      else category == (main == "categorical"))
        out.append((component, values, category, options.get("shared", True) and compatible))
    return out


def classification_needs(dashboard: Dashboard, columns: Mapping[str, Sequence],
                         style: LayerStyle | None = None) -> dict[str, list]:
    """Valeurs à classer, par carte : « map » (avec celles des cartes à la même échelle) puis chaque
    carte à sa propre échelle."""
    spec = dashboard.map
    needs: dict[str, list] = {}
    if spec is None:
        return needs
    extras = _extras(dashboard, columns, style is not None and bool(style.ranges))
    if spec.template in THEMATIC_TEMPLATES:      # les cartes comparées ont alors leur propre échelle
        try:
            needs = {k: v for k, (v, _n) in thematic.needs(dashboard, columns).items()}
        except thematic.ThematicError as error:
            raise ExportError(tr("carte : {0}").format(error)) from error
    if spec.template == "choropleth":
        needs[MAIN_MAP] = list(_main_values(dashboard, columns))
    for component, values, category, shared in extras:
        if category or spec.template == "proportional_symbols" and shared:
            continue
        if shared and spec.template == "choropleth":
            needs[MAIN_MAP] += values
        elif not (shared and spec.template == "qgis"):
            needs[component.id] = values
    return needs


def _choropleth(values: list, classification: ClassificationResult, palette: str, label: str) -> dict:
    return {"template": "choropleth", "palette": palette, "label": label, "values": values,
            "ranges": [list(r) for r in classification.ranges],
            "counts": class_counts(classification.ranges, values),
            "colors": palettes.colors(palette, len(classification.ranges)),
            "warnings": list(classification.warnings), "noData": palettes.NO_DATA}


def extra_map_blocks(dashboard: Dashboard, columns: Mapping[str, Sequence], main: dict | None,
                     own: Mapping[str, ClassificationResult], style: LayerStyle | None = None) -> dict:
    """Bloc de chaque carte supplémentaire ; `main` (bloc de la carte principale) est complété pour
    partager ses catégories ou son maximum. `own` : classes calculées (voir `classification_needs`)."""
    out: dict[str, dict] = {}
    if dashboard.map is None or main is None:
        return out
    extras = _extras(dashboard, columns, style is not None and bool(style.ranges))
    maximum = max([v for _c, values, _k, shared in extras if shared for v in values
                   if main["template"] == "proportional_symbols" and v is not None and v > 0]
                  + [main.get("maxValue") or 0])
    if main["template"] == "proportional_symbols":
        main["maxValue"] = maximum
    if main["template"] == "categorical":
        categories = sorted(set(main["categories"]) | {v for _c, values, category, shared in extras
                                                       if category and shared for v in values
                                                       if v is not None})
        if len(categories) > palettes.MAX_QUALITATIVE:
            raise ExportError(tr("{0} modalités : au plus {1} par carte").format(
                                  len(categories),
                                  palettes.MAX_QUALITATIVE))
        main.update(categories=categories, colors=palettes.colors("qualitative", max(1, len(categories))))
    if main["template"] in ("choropleth", "proportional_symbols") and \
            any(shared and not category for _c, _v, category, shared in extras):
        main["note"] = SHARED_NOTE           # les bornes couvrent aussi les valeurs des autres cartes
    for component, values, category, shared in extras:
        options = component.options
        field_name, denominator = options["field"], options.get("denominator")
        names = field_labels(dashboard).get(dashboard.sources[0].id, {})
        label = options.get("title") or (f"{names.get(field_name, field_name)} / "
                                         f"{names.get(denominator, denominator)}" if denominator
                                         else names.get(field_name, field_name))
        if category:
            if shared:
                categories, colors = main["categories"], main["colors"]
            else:
                categories = sorted({v for v in values if v is not None})
                if len(categories) > palettes.MAX_QUALITATIVE:
                    raise ExportError(tr("{0} modalités : au plus {1} par carte").format(
                                          len(categories),
                                          palettes.MAX_QUALITATIVE))
                colors = palettes.colors("qualitative", max(1, len(categories)))
            out[component.id] = {"template": "categorical", "label": label, "values": values,
                                 "categories": categories, "colors": colors, "noData": palettes.NO_DATA}
        elif shared and main["template"] == "proportional_symbols":
            out[component.id] = {**main, "label": label, "values": values}
        elif shared and main["template"] == "choropleth":
            block = {**main, "label": label, "values": values,
                     "counts": class_counts([tuple(r) for r in main["ranges"]], values), "warnings": []}
            out[component.id] = block
        elif shared and main["template"] == "qgis" and style is not None and style.ranges:
            members = tuple(assign_class(style.ranges, v) for v in values)
            out[component.id] = LayerStyle(label, style.classes, members, (), style.ranges).block()
        else:
            result = own.get(component.id)
            if result is None:
                raise ExportError(tr("carte « {0} » : aucune valeur à classer").format(label))
            palette = own_palette(options, values, dashboard.map.palette)
            out[component.id] = _choropleth(values, result, palette, label)
        unit = "" if denominator else common(field_meta(dashboard), (field_name,))[0]
        if unit:
            out[component.id]["unit"] = unit
    return out


def map_block(dashboard: Dashboard, columns: Mapping[str, Sequence],
              classification: ClassificationResult | None,
              style: LayerStyle | None = None,
              thematic_results: Mapping[str, ClassificationResult] | None = None) -> dict | None:
    block = _map_block(dashboard, columns, classification, style, thematic_results)
    spec = dashboard.map
    if block is None or spec is None or not block.get("label") or spec.template == "qgis":
        return block
    indicator = next((i for i in dashboard.indicators if i.id == spec.indicator), None)
    if indicator is not None:
        unit, year = indicator_meta(dashboard, indicator)
    else:
        unit, year = common(field_meta(dashboard), (spec.field,))
    if unit and not block.get("unit"):
        block["unit"] = unit
    block["label"] = titled(block["label"], unit, year)
    return block


def _map_block(dashboard: Dashboard, columns: Mapping[str, Sequence],
              classification: ClassificationResult | None,
              style: LayerStyle | None = None,
              thematic_results: Mapping[str, ClassificationResult] | None = None) -> dict | None:
    spec = dashboard.map
    if spec is None:
        return None
    if spec.template == "qgis":
        if style is None:
            raise ExportError(tr("le style de la couche n'a pas été lu"))
        count = len(next(iter(columns.values()))) if columns else len(style.members)
        if len(style.members) != count:
            raise ExportError(tr("style : {0} entités pour {1} lignes lues").format(
                                  len(style.members),
                                  count))
        return style.block()
    if spec.template in THEMATIC_TEMPLATES:
        results = dict(thematic_results or {})
        if classification is not None:
            results.setdefault(MAIN_MAP, classification)
        try:
            return thematic.thematic_block(dashboard, columns, results)
        except thematic.ThematicError as error:
            raise ExportError(tr("carte : {0}").format(error)) from error
    indicators = {i.id: i for i in dashboard.indicators}
    block: dict = {"template": spec.template, "palette": spec.palette or "sequential"}
    if spec.template == "categorical":
        if not spec.field:
            raise ExportError(tr("une carte catégorielle exige un champ"))
        values = [None if v is None else str(v) for v in columns[spec.field]]
        categories = sorted({v for v in values if v is not None})
        if len(categories) > palettes.MAX_QUALITATIVE:
            raise ExportError(tr("{0} modalités : au plus {1} par carte").format(
                                  len(categories),
                                  palettes.MAX_QUALITATIVE))
        block.update(values=values, categories=categories,
                     colors=palettes.colors("qualitative", max(1, len(categories))),
                     label=_named(dashboard, spec.field))
        return block

    if spec.indicator:
        indicator = indicators.get(spec.indicator)
        if indicator is None:
            raise ExportError(tr("indicateur de carte inconnu : {0}").format(spec.indicator))
        values = row_values(indicator, columns)
        block["label"] = indicator.label
        block["unit"] = indicator.unit
    elif spec.field:
        values = [float(v) if isinstance(v, (int, float)) and not isinstance(v, bool)
                  and math.isfinite(v) else None for v in columns[spec.field]]
        block["label"] = _named(dashboard, spec.field)
    else:
        raise ExportError(tr("la carte n'a ni indicateur ni champ"))
    block["values"] = [_json_value(v) for v in values]

    if spec.template == "choropleth":
        if classification is None:
            raise ExportError(tr("une carte choroplèthe exige une classification"))
        counts = class_counts(classification.ranges, values)
        block.update(ranges=[list(r) for r in classification.ranges], counts=counts,
                     colors=palettes.colors(block["palette"], len(classification.ranges)),
                     # les classes peuvent couvrir aussi les cartes comparées : constat sur celle-ci
                     warnings=list(describe_ranges(classification.ranges, counts, classification.requested)))
    else:
        present = [v for v in values if v is not None and v > 0]
        block.update(maxValue=max(present) if present else 0, maxRadius=PROPORTIONAL_MAX_RADIUS,
                     exponent=FLANNERY_EXPONENT if spec.flannery else 0.5,
                     colors=palettes.colors("sequential", 1))
    block["noData"] = palettes.NO_DATA
    return block


MAX_CITATIONS = 50
MAX_CITATION_CHARS = 500


def distinct_citations(values: Sequence) -> list[str]:
    """Valeurs distinctes non vides d'un champ de citation, dans l'ordre d'apparition, bornées."""
    seen: dict[str, None] = {}
    for value in values:
        text = " ".join(str(value).split()) if value is not None else ""
        if text and text not in seen:
            seen[text[:MAX_CITATION_CHARS]] = None
        if len(seen) >= MAX_CITATIONS:
            break
    return list(seen)


def _source_block(source, citations: Sequence[str]) -> dict:
    block: dict = {"id": source.id, "name": source.layer_name}
    if source.join_field:
        block["join"] = {"field": source.join_field, "to": source.join_to}
    if source.notes:
        block["notes"] = list(source.notes)
    if citations:
        block["citations"] = list(citations)
    return block


def overlay_block(overlay, columns: Mapping[str, Sequence], geometry_json: str) -> dict:
    """Une couche superposée : formes, noms et les seules valeurs demandées."""
    size = len(next(iter(columns.values()))) if columns else 0
    shapes = json.loads(geometry_json)
    names = columns.get(overlay.name_field) or [None] * (size or len(shapes))
    return {"id": overlay.id, "label": overlay.label or overlay.layer_name, "color": overlay.color,
            "names": [None if v is None else str(v) for v in names],
            "fields": list(overlay.fields),
            "values": [[_json_value(columns[f][i]) for f in overlay.fields] for i in range(size)],
            "geometry": shapes}


def _public_indicator(dashboard: Dashboard, i: Indicator) -> dict:
    unit, year = indicator_meta(dashboard, i)
    block = {"id": i.id, "label": titled(i.label, "", year), "type": i.type, "field": i.field,
             "numerator": i.numerator, "denominator": i.denominator, "unit": unit or None,
             "decimals": i.decimals, "subtitle": i.subtitle, "source": i.source, "dataset": i.dataset}
    if i.previous and i.type != "count":                  # évolution depuis la période antérieure
        since, name = previous_period(dashboard, i)
        block.update(previous=i.previous, previousDenominator=i.previous_denominator,
                     points=in_points(dashboard, i), since=since, previousLabel=name)
    return block


def _annotated(dashboard: Dashboard, component, images: Mapping[str, str]) -> dict:
    """Un graphique au titre automatique reçoit l'unité et l'année de ses champs (`period`)."""
    options = _public_options(component, images)
    if component.type == "chart":
        extra = chart_annotation(dashboard, component.options, default_title(component.options))
        if extra:
            options = dict(options, period=extra)
        if component.options.get("kind") in FLOWS and _is_rate(dashboard, component.options):
            options = dict(options, total=False)            # la somme de taux ne veut rien dire
    return options


def _is_rate(dashboard: Dashboard, options: Mapping) -> bool:
    """La valeur des flux est déclarée comme un taux, ou dans une unité en pour cent ou pour mille."""
    source = options.get("dataset") or (dashboard.sources[0].id if dashboard.sources else "")
    return any(f.source == source and f.name == options.get("value")
               and (f.role is Role.RATE or any(mark in (f.unit or "") for mark in "%‰"))
               for f in dashboard.fields)


def _name_field(dashboard: Dashboard, shared: Mapping[str, list]) -> str | None:
    """Champ « Nom » de la couche principale, s'il est diffusé : la page en fait la liste des entités."""
    main = dashboard.sources[0].id
    return next((f.name for f in dashboard.fields
                 if f.source == main and f.role is Role.NAME and f.name in shared), None)


def field_notes(dashboard: Dashboard) -> dict[str, dict[str, str]]:
    """« unité, année » de chaque champ, pour les en-têtes des tableaux."""
    out: dict[str, dict[str, str]] = {}
    for source in dashboard.sources:
        labels = field_labels(dashboard).get(source.id, {})
        for name, (unit, year) in field_meta(dashboard, source.id).items():
            extra = annotation(labels.get(name, name), unit, year)
            if extra:
                out.setdefault(source.id, {})[name] = extra
    return out


def field_labels(dashboard: Dashboard) -> dict[str, dict[str, str]]:
    """Libellés des champs (alias saisis dans l'éditeur), par identifiant de source."""
    out: dict[str, dict[str, str]] = {}
    for spec in dashboard.fields:
        if spec.label and spec.label != spec.name:
            out.setdefault(spec.source, {})[spec.name] = spec.label
    if _uses_entity(dashboard):            # jamais le nom technique « Entite » à l'écran
        for k, source in enumerate(dashboard.sources):
            label = territory_label([source.layer_name]) if k == 0 else ENTITY_LABEL
            out.setdefault(source.id, {}).setdefault(ENTITY_FIELD, label)
    return out


def _uses_entity(dashboard: Dashboard) -> bool:
    values: list = [spec.name for spec in dashboard.fields]
    for component in dashboard.components:
        for value in component.options.values():
            values += value if isinstance(value, list) else [value]
    return ENTITY_FIELD in [v for v in values if isinstance(v, str)]


def grouped_references(blocks: Sequence[Mapping]) -> list[dict]:
    """Sources citées, sans doublon, avec les couches concernées.

    Une même citation peut venir des notes d'une couche (« ID : texte ») et de celles d'une autre
    (« texte ») : elle n'est listée qu'une fois, avec son identifiant."""
    entries = [(" ".join(str(text).split()), block["name"])
               for block in blocks
               for text in [*block.get("notes", []), *block.get("citations", [])]]
    texts = {text.casefold() for text, _ in entries}
    found: dict[str, dict] = {}
    for text, layer in entries:
        if not text:
            continue
        prefix, separator, rest = text.partition(" : ")
        key = rest.casefold() if separator and " " not in prefix and rest.casefold() in texts \
            else text.casefold()
        item = found.setdefault(key, {"text": text, "layers": []})
        if len(text) > len(item["text"]):
            item["text"] = text
        if layer not in item["layers"]:
            item["layers"].append(layer)
    # « ID : texte » dont le texte seul n'est pas apparu avant : rapprocher après coup
    for key in list(found):
        prefix, separator, rest = key.partition(" : ")
        if separator and " " not in prefix and rest in found and rest != key:
            keep, drop = found[key], found.pop(rest)
            keep["layers"] += [name for name in drop["layers"] if name not in keep["layers"]]
    return list(found.values())


def _named(dashboard: Dashboard, name: str) -> str:
    return field_labels(dashboard).get(dashboard.sources[0].id, {}).get(name, name)


def build_payload(dashboard: Dashboard, columns: Mapping[str, Sequence], count: int,
                  classification: ClassificationResult | None = None,
                  environment: Mapping[str, str] | None = None,
                  citations: Sequence[str] = (),
                  tables: Mapping[str, Mapping[str, Sequence]] | None = None,
                  style: LayerStyle | None = None,
                  own: Mapping[str, ClassificationResult] | None = None) -> dict:
    """Contenu de `data/dashboard.js`, `data/attributes.js` et `data/tables.js`.
    `tables` : colonnes lues de chaque table complémentaire, par identifiant de source."""
    if not dashboard.sources:
        raise ExportError(tr("aucune source"))
    for name, values in columns.items():
        if len(values) != count:
            raise ExportError(tr("colonne « {0} » : {1} valeurs pour {2} entités").format(
                                  name,
                                  len(values),
                                  count))
    shared = shared_columns(dashboard, columns)
    images = image_files(dashboard)
    main_map = map_block(dashboard, columns, classification, style, own)
    others = extra_map_blocks(dashboard, columns, main_map, own or {}, style)
    blocks = [_source_block(s, citations if k == 0 else ()) for k, s in enumerate(dashboard.sources)]
    descriptor = {
        "engine": ENGINE_VERSION,
        "title": dashboard.title,
        "count": count,
        "locale": "fr-FR" if language() == "fr" else "en-GB",
        **({"texts": web_texts()} if web_texts() else {}),
        "indicators": [_public_indicator(dashboard, i) for i in dashboard.indicators],
        "components": [{"id": c.id, "type": c.type, "options": _annotated(dashboard, c, images)}
                       for c in dashboard.components],
        "interactions": [{"source": x.source, "event": x.event, "targets": x.targets}
                         for x in dashboard.interactions],
        "nameField": _name_field(dashboard, shared),
        "fieldLabels": field_labels(dashboard),
        "fieldNotes": field_notes(dashboard),
        "map": main_map,
        "maps": others,
        "sources": blocks,
        "references": grouped_references(blocks),
        "pages": [{"id": p.id, "title": p.title, "components": list(p.components),
                   "frames": {k: [f.x, f.y, f.w, f.h] for k, f in frames_of(dashboard, p).items()}}
                  for p in (dashboard.pages or build_pages(dashboard.components, "single", {}))],
        "grid": {"columns": COLUMNS, "row": ROW, "gap": GAP},
        "metadata": {k: v for k, v in dashboard.metadata.items() if k != HEADER_KEY},
        "header": _public_header(dashboard, images),
        "environment": dict(environment or {}),
    }
    return {"dashboard": descriptor, "attributes": shared,
            "tables": shared_tables(dashboard, tables or {}), "images": images}


def image_files(dashboard: Dashboard) -> dict[str, str]:
    """Chemin dans l'export → fichier du poste, pour chaque tuile image et le logo de l'en-tête."""
    files = [c.options["file"] for c in dashboard.components if c.type == "image"]
    logo = header_of(dashboard.metadata).get("logo")
    files += [logo] if logo else []
    return {image_src(k, file): file for k, file in enumerate(files)}


def _public_header(dashboard: Dashboard, images: Mapping[str, str]) -> dict | None:
    header = header_of(dashboard.metadata)
    if not header.get("logo") and not header.get("brand"):
        return None
    out = {"brand": header.get("brand", ""), "alt": header.get("alt", "")}
    if header.get("logo"):                            # le logo est la dernière image copiée
        out["src"] = list(images)[-1]
    return out


def _public_options(component, images: Mapping[str, str]) -> dict:
    """Options diffusées : le chemin local d'une image est remplacé par son chemin dans l'export."""
    if component.type != "image":
        return component.options
    src = next(s for s, f in images.items() if f == component.options["file"])
    return {"src": src, "alt": component.options.get("alt", "")}


def shared_tables(dashboard: Dashboard, tables: Mapping[str, Mapping[str, Sequence]]) -> dict:
    """Pour chaque table complémentaire : nombre de lignes et colonnes utilisées, rien d'autre."""
    out = {}
    for source in dashboard.sources[1:]:
        columns = tables.get(source.id)
        if columns is None:
            raise ExportError(tr("table « {0} » non lue").format(source.layer_name))
        wanted = required_fields(dashboard, source.id)
        missing = [n for n in wanted if n not in columns]
        if missing:
            raise ExportError(tr("table « {0} » : champ(s) absent(s) : {1}").format(
                                  source.layer_name,
                                  ', '.join(missing)))
        count = len(next(iter(columns.values()))) if columns else 0
        out[source.id] = {"count": count,
                          "columns": {n: [_json_value(v) for v in columns[n]] for n in wanted}}
    return out
