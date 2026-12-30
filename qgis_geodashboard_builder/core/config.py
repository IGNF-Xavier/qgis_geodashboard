"""Lecture, validation, migration et écriture du fichier de configuration (JSON)."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path

from . import files
from .charts import OPTION_KEYS
from .charts import check_options as check_chart
from .computed import MAX_COMPUTED, MAX_NAME, OPERATIONS
from .decor import IMAGE_KEYS, TEXT_KEYS, check_image, check_text
from .header import check_header
from .hierarchy import check as check_hierarchy
from .i18n import tr
from .issues import ERROR, WARNING, Issue, errors
from .layout import PLACEABLE, frame_problem
from .maps import MAIN_MAP, MAP_OPTION_KEYS, check_map_options, check_thematic
from .model import (
    CLASSIFICATIONS,
    COMPONENT_TYPES,
    CURRENT_VERSION,
    FORMAT_NAME,
    INDICATOR_TYPES,
    INTERACTION_EVENTS,
    MAP_TEMPLATES,
    PALETTES,
    Component,
    Computed,
    Dashboard,
    FieldSpec,
    Frame,
    Indicator,
    Interaction,
    MapSpec,
    Overlay,
    Page,
    Role,
    Source,
)
from .seq import zip_strict
from .templates import MAX_FILTERS
from .units import MAX_UNIT, MAX_YEAR
from .version import plugin_version

MAX_OVERLAYS = 5
Migration = Callable[[dict], dict]

_CREDENTIALS = re.compile(
    r"(password|passwd|pwd|token|api_?key|secret)\s*=|://[^/\s:@]+:[^/\s@]+@", re.IGNORECASE
)


class ConfigError(ValueError):
    """Configuration illisible, trop récente ou invalide."""

    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(str(issue) for issue in errors(issues) or issues))


# ---------------------------------------------------------------- validation


class _Check:
    def __init__(self) -> None:
        self.issues: list[Issue] = []

    def error(self, code: str, where: str, message: str) -> None:
        self.issues.append(Issue(code, ERROR, message, where))

    def warn(self, code: str, where: str, message: str) -> None:
        self.issues.append(Issue(code, WARNING, message, where))

    def mapping(self, value: object, where: str) -> dict | None:
        if isinstance(value, dict):
            return value
        self.error("bad_type", where, tr("objet JSON attendu"))
        return None

    def sequence(self, value: object, where: str) -> list:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        self.error("bad_type", where, tr("liste attendue"))
        return []

    def text(self, obj: dict, key: str, where: str, *, required: bool = True) -> str | None:
        value = obj.get(key)
        if value is None:
            if required:
                self.error("missing", f"{where}.{key}", tr("valeur obligatoire absente"))
            return None
        if not isinstance(value, str) or (required and not value.strip()):
            self.error("bad_type", f"{where}.{key}", tr("texte non vide attendu"))
            return None
        return value

    def known_keys(self, obj: dict, allowed: set[str], where: str) -> None:
        for key in obj:
            if key not in allowed:
                self.warn("unknown_key", f"{where}.{key}", tr("clé inconnue, ignorée"))

    def choice(self, value: str | None, allowed: tuple[str, ...], where: str) -> None:
        if value is not None and value not in allowed:
            self.error("bad_value", where, tr("« {0} » invalide ; attendu : {1}").format(
                                               value,
                                               ', '.join(allowed)))


def _unique(check: _Check, ids: list[str | None], where: str) -> set[str]:
    seen: set[str] = set()
    for index, identifier in enumerate(ids):
        if identifier is None:
            continue
        if identifier in seen:
            check.error("duplicate_id", f"{where}[{index}].id", tr("identifiant « {0} » en double").format(
                                                                    identifier))
        seen.add(identifier)
    return seen


MAX_DECIMALS = 6
MAX_PAGES = 20
MAX_NOTES = 120          # lignes libres de la page Sources
GLOBAL_COMPONENTS = ("filter",)   # le filtre « filter » reste dans l'en-tête ; les autres se placent


def _check_overlays(check: _Check, raw: object) -> None:
    if raw is None:
        return
    seen: set = set()
    for i, item in enumerate(check.sequence(raw, "$.overlays")):
        where = f"$.overlays[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            continue
        check.known_keys(obj, {"id", "layerName", "color", "label", "nameField", "fields"}, where)
        identifier = check.text(obj, "id", where)
        if identifier in seen:
            check.error("bad_value", f"{where}.id", tr("identifiant déjà utilisé"))
        seen.add(identifier)
        check.text(obj, "layerName", where)
        if not re.fullmatch("#[0-9A-Fa-f]{6}", str(obj.get("color", "#000000"))):
            check.error("bad_value", f"{where}.color", tr("couleur #RRGGBB attendue"))
        fields = obj.get("fields", [])
        if not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
            check.error("bad_type", f"{where}.fields", tr("liste de noms de champs attendue"))
    if len(seen) > MAX_OVERLAYS:
        check.error("bad_value", "$.overlays", tr("au plus {0} couches superposées").format(
                                                   MAX_OVERLAYS))


def _check_computed(check: _Check, raw: object) -> None:
    names: set[str] = set()
    items = check.sequence(raw, "$.computed")
    if len(items) > MAX_COMPUTED:
        check.error("bad_value", "$.computed", tr("au plus {0} champs calculés").format(MAX_COMPUTED))
    for i, item in enumerate(items):
        where = f"$.computed[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            continue
        check.known_keys(obj, {"name", "expression", "layerName", "key", "match", "operation", "field"},
                         where)
        name = check.text(obj, "name", where)
        if name is not None:
            if name in names or len(name) > MAX_NAME:
                check.error("bad_value", f"{where}.name",
                            tr("nom de champ calculé en double ou trop long"))
            names.add(name)
        if (obj.get("expression") is None) == (obj.get("layerName") is None):
            check.error("bad_value", where, tr("une expression, ou le total d'une table liée"))
        elif obj.get("expression") is not None:
            check.text(obj, "expression", where)
        else:
            for key in ("layerName", "key", "match", "operation"):
                check.text(obj, key, where)
            check.choice(obj.get("operation"), tuple(OPERATIONS), f"{where}.operation")
            if obj.get("operation") != "count":
                check.text(obj, "field", where)


def _check_pages(check: _Check, raw: object, known: set[str], types: dict[str | None, str | None]) -> None:
    if raw is None:
        return
    pages = check.sequence(raw, "$.pages")
    if not pages:
        check.error("bad_value", "$.pages", tr("au moins une page attendue"))
    if len(pages) > MAX_PAGES:
        check.error("bad_value", "$.pages", tr("{0} pages au plus").format(MAX_PAGES))
    ids: list[str | None] = []
    placed: dict[str, int] = {}
    for i, item in enumerate(pages):
        where = f"$.pages[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            ids.append(None)
            continue
        check.known_keys(obj, {"id", "title", "components", "frames"}, where)
        ids.append(check.text(obj, "id", where))
        title = check.text(obj, "title", where)
        if title is not None and len(title) > 60:
            check.error("bad_value", f"{where}.title", tr("60 caractères au plus"))
        for j, ref in enumerate(check.sequence(obj.get("components"), f"{where}.components")):
            if not isinstance(ref, str) or ref not in known:
                check.error("unknown_ref", f"{where}.components[{j}]", tr("composant « {0} » inconnu").format(
                                                                           ref))
            elif ref in GLOBAL_COMPONENTS:
                check.error("bad_value", f"{where}.components[{j}]",
                            tr("« {0} » est commun à toutes les pages et ne se place pas").format(
                                ref))
            elif ref in placed:
                check.error("duplicate", f"{where}.components[{j}]",
                            tr("« {0} » déjà placé sur la page {1}").format(ref, placed[ref]))
            else:
                placed[ref] = i
        frames = obj.get("frames")
        if frames is not None:
            if not isinstance(frames, dict):
                check.error("bad_type", f"{where}.frames", tr("objet attendu"))
                continue
            listed = obj.get("components") if isinstance(obj.get("components"), list) else []
            for ref, frame in frames.items():
                at = f"{where}.frames.{ref}"
                if ref not in listed:
                    check.error("unknown_ref", at, tr("« {0} » n'est pas sur cette page").format(
                                                       ref))
                elif types.get(ref) not in PLACEABLE:
                    check.error("bad_value", at, tr("« {0} » ne se place pas sur la grille").format(
                                                     ref))
                elif (not isinstance(frame, dict) or not {"x", "y", "w", "h"} <= set(frame)
                      or not set(frame) <= {"x", "y", "w", "h", "locked"}
                      or not all(isinstance(frame[k], int) and not isinstance(frame[k], bool) for k in "xywh")
                      or not isinstance(frame.get("locked", False), bool)):
                    check.error("bad_value", at, tr("attendu : x, y, w, h entiers, locked booléen "
                                                    "facultatif"))
                else:
                    problem = frame_problem(Frame(**frame))
                    if problem:
                        check.error("bad_value", at, problem)
    _unique(check, ids, "$.pages")
    for ref in sorted(k for k in known if k not in placed and k not in GLOBAL_COMPONENTS):
        check.warn("unplaced_component", "$.pages", tr(
                                        "composant « {0} » sur aucune page : non affiché").format(
                                                        ref))


PRINT_SIZES = {"A4": "A4", "A3": "A3", "A5": "A5", "letter": tr("Lettre US")}
PRINT_ORIENTATIONS = {"portrait": tr("Portrait"), "landscape": tr("Paysage")}


def validate(raw: object) -> list[Issue]:
    """Vérifie un dictionnaire déjà migré. Ne lève jamais d'exception."""
    check = _Check()
    root = check.mapping(raw, "$")
    if root is None:
        return check.issues
    check.known_keys(
        root,
        {"format", "formatVersion", "pluginVersion", "title", "sources", "fields", "indicators", "map",
         "components", "interactions", "metadata", "missingValues", "numericText", "missingTexts",
         "humanizeLabels", "valueLabels", "pages", "overlays", "hierarchy", "computed"},
        "$",
    )
    if root.get("format") != FORMAT_NAME:
        check.error("bad_format", "$.format", tr("« {0} » attendu").format(FORMAT_NAME))
    check.text(root, "title", "$")

    sources = check.sequence(root.get("sources"), "$.sources")
    source_ids: list[str | None] = []
    for i, item in enumerate(sources):
        where = f"$.sources[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            source_ids.append(None)
            continue
        check.known_keys(obj, {"id", "layerName", "provider", "path", "key", "notes", "citationField",
                               "joinField", "joinTo"}, where)
        join = (obj.get("joinField"), obj.get("joinTo"))
        if any(v is not None for v in join) and not all(isinstance(v, str) and v for v in join):
            check.error("bad_value", f"{where}.joinField", tr("jointure : joinField et joinTo attendus "
                                                              "ensemble"))
        if i == 0 and any(v is not None for v in join):
            check.error("bad_value", f"{where}.joinField", tr("la couche principale n'a pas de jointure"))
        notes = obj.get("notes")
        if notes is not None and not (isinstance(notes, list) and len(notes) <= MAX_NOTES
                                      and all(isinstance(n, str) and n.strip() for n in notes)):
            check.error("bad_value", f"{where}.notes",
                        tr("liste de textes non vides attendue ({0} au plus)").format(MAX_NOTES))
        citation = obj.get("citationField")
        if citation is not None and not (isinstance(citation, str) and citation):
            check.error("bad_value", f"{where}.citationField", tr("nom de champ attendu"))
        source_ids.append(check.text(obj, "id", where))
        check.text(obj, "layerName", where)
        path = obj.get("path")
        if isinstance(path, str) and _CREDENTIALS.search(path):
            check.error("credentials_in_path", f"{where}.path",
                        tr("identifiants de connexion interdits dans la configuration"))
    known_sources = _unique(check, source_ids, "$.sources")

    for i, item in enumerate(check.sequence(root.get("fields"), "$.fields")):
        where = f"$.fields[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            continue
        check.known_keys(obj, {"source", "name", "role", "unit", "confirmedByUser", "label", "year"}, where)
        source = check.text(obj, "source", where)
        if source is not None and source not in known_sources:
            check.error("unknown_ref", f"{where}.source", tr("source « {0} » inconnue").format(
                                                              source))
        check.text(obj, "name", where)
        check.choice(obj.get("role"), tuple(r.value for r in Role), f"{where}.role")
        if "confirmedByUser" in obj and not isinstance(obj["confirmedByUser"], bool):
            check.error("bad_type", f"{where}.confirmedByUser", tr("booléen attendu"))
        if "label" in obj and (not isinstance(obj["label"], str) or len(obj["label"]) > 1000):
            check.error("bad_type", f"{where}.label", tr("texte de 1000 caractères au plus attendu"))
        for key, limit in (("unit", MAX_UNIT), ("year", MAX_YEAR)):
            if key in obj and (not isinstance(obj[key], str) or len(obj[key]) > limit):
                check.error("bad_type", f"{where}.{key}", tr(
                                        "texte de {0} caractères au plus attendu").format(
                                                              limit))

    indicator_ids: list[str | None] = []
    for i, item in enumerate(check.sequence(root.get("indicators"), "$.indicators")):
        where = f"$.indicators[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            indicator_ids.append(None)
            continue
        check.known_keys(
            obj, {"id", "label", "type", "field", "numerator", "denominator", "unit", "description",
                  "decimals", "subtitle", "source", "dataset", "year", "previous",
                  "previousDenominator"}, where)
        dataset = obj.get("dataset")
        if dataset is not None and dataset not in known_sources:
            check.error("unknown_ref", f"{where}.dataset", tr("source « {0} » inconnue").format(
                                                               dataset))
        decimals = obj.get("decimals")
        if decimals is not None and (not isinstance(decimals, int) or isinstance(decimals, bool)
                                     or not 0 <= decimals <= MAX_DECIMALS):
            check.error("bad_value", f"{where}.decimals", tr("entier de 0 à {0} attendu").format(
                                                              MAX_DECIMALS))
        for key in ("subtitle", "source", "year", "previous", "previousDenominator"):
            if key in obj and not isinstance(obj[key], str):
                check.error("bad_type", f"{where}.{key}", tr("texte attendu"))
        indicator_ids.append(check.text(obj, "id", where))
        check.text(obj, "label", where)
        kind = check.text(obj, "type", where)
        check.choice(kind, INDICATOR_TYPES, f"{where}.type")
        if kind == "ratio":
            for key in ("numerator", "denominator"):
                check.text(obj, key, where)
        elif kind in INDICATOR_TYPES and kind != "count":
            check.text(obj, "field", where)
    known_indicators = _unique(check, indicator_ids, "$.indicators")

    if root.get("map") is not None:
        where = "$.map"
        obj = check.mapping(root["map"], where)
        if obj is not None:
            check.known_keys(
                obj, {"template", "indicator", "field", "classification", "classes", "palette",
                      "thresholds", "color", "colorDenominator", "series", "dotValue", "fixedSize",
                      "seriesColors", "symbolSize", "fromLayer",
                      "flannery"}, where)
            for key, message in check_thematic(obj):
                check.error("bad_value", f"{where}.{key}", message)
            template = check.text(obj, "template", where)
            check.choice(template, MAP_TEMPLATES, f"{where}.template")
            indicator = obj.get("indicator")
            if indicator is not None and indicator not in known_indicators:
                check.error("unknown_ref", f"{where}.indicator", tr("indicateur « {0} » inconnu").format(
                                                                     indicator))
            if template == "categorical" and not obj.get("field"):
                check.error("missing", f"{where}.field", tr("une carte catégorielle exige un champ"))
            if template in ("choropleth", "proportional_symbols") and not (
                    indicator or obj.get("field")):
                check.error("missing", f"{where}.indicator", tr("indicateur ou champ obligatoire"))
            check.choice(obj.get("classification"), CLASSIFICATIONS, f"{where}.classification")
            check.choice(obj.get("palette"), PALETTES, f"{where}.palette")
            thresholds = obj.get("thresholds")
            if thresholds is not None and not (
                    isinstance(thresholds, list) and thresholds and all(
                        isinstance(t, (int, float)) and not isinstance(t, bool) for t in thresholds)):
                check.error("bad_value", f"{where}.thresholds", tr("liste de nombres attendue"))
            if obj.get("classification") == "manual" and not thresholds:
                check.error("missing", f"{where}.thresholds", tr("seuils obligatoires en mode manuel"))
            classes = obj.get("classes")
            if classes is not None and (
                    isinstance(classes, bool) or not isinstance(classes, int) or not 2 <= classes <= 9):
                check.error("bad_value", f"{where}.classes", tr("entier entre 2 et 9 attendu"))

    component_ids: list[str | None] = []
    component_types: list[str | None] = []
    filter_targets: list[tuple[str, object]] = []
    for i, item in enumerate(check.sequence(root.get("components"), "$.components")):
        where = f"$.components[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            component_ids.append(None)
            component_types.append(None)
            continue
        check.known_keys(obj, {"id", "type", "options"}, where)
        component_ids.append(check.text(obj, "id", where))
        component_type = check.text(obj, "type", where)
        component_types.append(component_type)
        check.choice(component_type, COMPONENT_TYPES, f"{where}.type")
        raw_options = obj.get("options")
        options = check.mapping(raw_options, f"{where}.options") if raw_options is not None else None
        if component_type in ("text", "image") and options is not None:
            checker, keys = (check_text, TEXT_KEYS) if component_type == "text" else (check_image, IMAGE_KEYS)
            for key, message in checker(options):
                check.error("bad_value", f"{where}.options.{key}", message)
            unknown = set(options) - keys
            if unknown:
                names = ", ".join(sorted(unknown))
                check.warn("unknown_key", f"{where}.options", tr("clé(s) inconnue(s) : {0}").format(
                                                                  names))
        if component_type == "map" and options and obj.get("id") != MAIN_MAP:
            for key, message in check_map_options(options):
                check.error("bad_value", f"{where}.options.{key}", message)
            unknown = set(options) - MAP_OPTION_KEYS
            if unknown:
                names = ", ".join(sorted(unknown))
                check.warn("unknown_key", f"{where}.options", tr("clé(s) inconnue(s) : {0}").format(
                                                                  names))
        if component_type == "group" and options is not None:
            title = options.get("title", "")
            if not isinstance(title, str) or len(title) > 120:
                check.error("bad_value", f"{where}.options.title", tr("texte de 120 caractères au plus "
                                                                      "attendu"))
            if set(options) - {"title"}:
                check.warn("unknown_key", f"{where}.options",
                           tr("clé(s) inconnue(s) : {0}").format(
                               ', '.join(sorted(set(options) - {'title'}))))
        if component_type in ("filter", "table") and options is not None and \
                options.get("dataset") is not None and options["dataset"] not in known_sources:
            check.error("unknown_ref", f"{where}.options.dataset",
                        tr("source « {0} » inconnue").format(options['dataset']))
        if component_type == "filter" and options is not None:
            fields = options.get("fields", [options.get("field")] if options.get("field") else None)
            if (not isinstance(fields, list) or not 1 <= len(fields) <= MAX_FILTERS
                    or not all(isinstance(f, str) and f for f in fields)):
                check.error("bad_value", f"{where}.options.fields",
                            tr("de 1 à {0} noms de champs attendus").format(MAX_FILTERS))
            if "targets" in options:
                filter_targets.append((f"{where}.options.targets", options["targets"]))
        if component_type == "chart" and options is not None:
            for key, message in check_chart(options, known_indicators):
                check.error("bad_value", f"{where}.options.{key}", message)
            if options.get("dataset") is not None and options["dataset"] not in known_sources:
                check.error("unknown_ref", f"{where}.options.dataset",
                            tr("source « {0} » inconnue").format(options['dataset']))
            unknown = set(options) - OPTION_KEYS
            if unknown:
                names = ", ".join(sorted(unknown))
                check.warn("unknown_key", f"{where}.options", tr("clé(s) inconnue(s) : {0}").format(
                                                                  names))
    known_components = _unique(check, component_ids, "$.components")
    for where, targets in filter_targets:          # filtre d'onglet limité à des éléments choisis
        if not isinstance(targets, list) or not all(isinstance(x, str) for x in targets):
            check.error("bad_value", where, tr("liste d'identifiants de composants attendue"))
            continue
        for target in targets:
            if target not in known_components:
                check.error("unknown_ref", where, tr("composant « {0} » inconnu").format(target))

    for i, item in enumerate(check.sequence(root.get("interactions"), "$.interactions")):
        where = f"$.interactions[{i}]"
        obj = check.mapping(item, where)
        if obj is None:
            continue
        check.known_keys(obj, {"from", "event", "to"}, where)
        origin = check.text(obj, "from", where)
        if origin is not None and origin not in known_components:
            check.error("unknown_ref", f"{where}.from", tr("composant « {0} » inconnu").format(
                                                            origin))
        check.choice(check.text(obj, "event", where), INTERACTION_EVENTS, f"{where}.event")
        for j, target in enumerate(check.sequence(obj.get("to"), f"{where}.to")):
            if target not in known_components:
                check.error("unknown_ref", f"{where}.to[{j}]", tr("composant « {0} » inconnu").format(
                                                                   target))

    _check_pages(check, root.get("pages"), known_components,
                 {cid: ctype for cid, ctype in zip_strict(component_ids, component_types)})

    missing = root.get("missingValues")
    if missing is not None and not (isinstance(missing, list) and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")
            for v in missing)):
        check.error("bad_value", "$.missingValues", tr("liste de nombres attendue"))
    numeric_text = root.get("numericText")
    if numeric_text is not None and not (isinstance(numeric_text, list)
                                         and all(isinstance(v, str) and v for v in numeric_text)):
        check.error("bad_value", "$.numericText", tr("liste de noms de champs attendue"))
    humanize = root.get("humanizeLabels")
    if humanize is not None and not (isinstance(humanize, list)
                                     and all(isinstance(v, str) and v for v in humanize)):
        check.error("bad_value", "$.humanizeLabels", tr("liste de noms de champs attendue"))
    texts = root.get("missingTexts")
    if texts is not None and not (isinstance(texts, list)
                                  and all(isinstance(v, str) and v.strip() for v in texts)):
        check.error("bad_value", "$.missingTexts", tr("liste de textes non vides attendue"))
    labels = root.get("valueLabels")
    if labels is not None and not (isinstance(labels, dict) and all(
            isinstance(pairs, dict) and all(isinstance(v, str) for v in pairs.values())
            for pairs in labels.values())):
        check.error("bad_value", "$.valueLabels", tr("objet « champ : {code : libellé} » attendu"))
    _check_overlays(check, root.get("overlays"))
    _check_computed(check, root.get("computed"))
    if root.get("hierarchy") is not None:
        for where, message in check_hierarchy(root["hierarchy"]):
            check.error("bad_value", f"$.hierarchy.{where}".rstrip("."), message)
    if root.get("metadata") is not None:
        check.mapping(root["metadata"], "$.metadata")
        printing = root["metadata"].get("print") if isinstance(root["metadata"], dict) else None
        if printing is not None:
            if not isinstance(printing, dict) or printing.get("size", "A4") not in PRINT_SIZES \
                    or printing.get("orientation", "portrait") not in PRINT_ORIENTATIONS:
                check.error("bad_value", "$.metadata.print",
                            tr("format attendu : size parmi {0}, orientation parmi {1}").format(
                                ', '.join(PRINT_SIZES),
                                ', '.join(PRINT_ORIENTATIONS)))
        header = root["metadata"].get("header") if isinstance(root["metadata"], dict) else None
        if header is not None:
            for key, message in check_header(header):
                check.error("bad_value", f"$.metadata.header.{key}".rstrip("."), message)
    return check.issues


# ----------------------------------------------------------------- migration


def _v1_to_v2(raw: dict) -> dict:
    """Un texte vide est désormais une valeur absente : un graphique qui l'écartait écarte « (vide) »."""
    components = raw.get("components")
    for component in components if isinstance(components, list) else []:
        options = component.get("options") if isinstance(component, dict) else None
        excluded = options.get("exclude") if isinstance(options, dict) else None
        if isinstance(excluded, list):
            renamed = ["(vide)" if isinstance(v, str) and not v.strip() else v for v in excluded]
            options["exclude"] = [v for k, v in enumerate(renamed) if v not in renamed[:k]]
    return raw


MIGRATIONS: dict[int, Migration] = {1: _v1_to_v2}


def migrate(raw: dict, migrations: Mapping[int, Migration] | None = None,
            target: int = CURRENT_VERSION) -> dict:
    """Amène `raw` à la version `target`. Ne modifie pas l'objet reçu."""
    version = raw.get("formatVersion")
    if isinstance(version, bool) or not isinstance(version, int) or version < 0:
        raise ConfigError([Issue("bad_version", ERROR, tr("formatVersion entier attendu"),
                                 "$.formatVersion")])
    if version > target:
        raise ConfigError([Issue(
            "future_version", ERROR,
            tr("version {0} plus récente que celle prise en charge ({1})").format(version, target),
            "$.formatVersion")])
    steps = {**MIGRATIONS, **(migrations or {})}
    result = copy.deepcopy(raw)
    while version < target:
        step = steps.get(version)
        if step is None:
            raise ConfigError([Issue(
                "missing_migration", ERROR, tr("aucune migration depuis la version {0}").format(
                                                version),
                "$.formatVersion")])
        result = step(result)
        version += 1
        result["formatVersion"] = version
    return result


# ------------------------------------------------------------ dictionnaires


def from_dict(raw: dict) -> Dashboard:
    """Construit le modèle depuis un dictionnaire déjà validé."""
    map_raw = raw.get("map")
    return Dashboard(
        title=raw["title"],
        sources=[Source(s["id"], s["layerName"], s.get("provider", ""), s.get("path", ""),
                        s.get("key"), list(s.get("notes", [])), s.get("citationField"),
                        s.get("joinField"), s.get("joinTo"))
                 for s in raw.get("sources", [])],
        fields=[FieldSpec(f["source"], f["name"], Role(f.get("role", Role.UNKNOWN.value)),
                          f.get("unit"), f.get("confirmedByUser", False), f.get("label", ""),
                          f.get("year", ""))
                for f in raw.get("fields", [])],
        indicators=[Indicator(i["id"], i["label"], i["type"], i.get("field"), i.get("numerator"),
                              i.get("denominator"), i.get("unit"), i.get("description", ""),
                              i.get("decimals"), i.get("subtitle", ""), i.get("source", ""),
                              i.get("dataset"), i.get("year", ""), i.get("previous"),
                              i.get("previousDenominator"))
                    for i in raw.get("indicators", [])],
        map=None if map_raw is None else MapSpec(
            map_raw["template"], map_raw.get("indicator"), map_raw.get("field"),
            map_raw.get("classification"), map_raw.get("classes"), map_raw.get("palette"),
            map_raw.get("thresholds"), map_raw.get("color"), map_raw.get("colorDenominator"),
            map_raw.get("series"), map_raw.get("dotValue"), map_raw.get("fixedSize", False),
            map_raw.get("seriesColors"), map_raw.get("symbolSize"), map_raw.get("fromLayer", False),
            map_raw.get("flannery", False)),
        components=[Component(c["id"], c["type"], dict(c.get("options", {})))
                    for c in raw.get("components", [])],
        interactions=[Interaction(i["from"], i["event"], list(i.get("to", [])))
                      for i in raw.get("interactions", [])],
        metadata=dict(raw.get("metadata", {})),
        missing_values=[float(v) for v in raw.get("missingValues", [])],
        numeric_text=list(raw.get("numericText", [])),
        missing_texts=list(raw.get("missingTexts", [])),
        humanize=list(raw.get("humanizeLabels", [])),
        value_labels={k: dict(v) for k, v in raw.get("valueLabels", {}).items()},
        pages=[Page(p["id"], p["title"], list(p.get("components", [])),
                    {k: Frame(**v) for k, v in p.get("frames", {}).items()}) for p in raw.get("pages", [])],
        format_version=raw["formatVersion"],
        overlays=[Overlay(o["id"], o["layerName"], o.get("color", "#d62728"), o.get("label", ""),
                          o.get("nameField", ""), list(o.get("fields", [])))
                  for o in raw.get("overlays", [])],
        hierarchy=copy.deepcopy(raw.get("hierarchy")),
        computed=[Computed(c["name"], c.get("expression", ""), c.get("layerName", ""), c.get("key", ""),
                           c.get("match", ""), c.get("operation", ""), c.get("field", ""))
                  for c in raw.get("computed", [])],
    )


def _clean(values: dict) -> dict:
    return {key: value for key, value in values.items() if value is not None}


def to_dict(dashboard: Dashboard) -> dict:
    out: dict = {
        "format": FORMAT_NAME,
        "formatVersion": dashboard.format_version,
        "pluginVersion": plugin_version(),
        "title": dashboard.title,
        "sources": [_clean({"id": s.id, "layerName": s.layer_name, "provider": s.provider or None,
                            "path": s.path or None, "key": s.key,
                            "notes": list(s.notes) or None, "citationField": s.citation_field,
                            "joinField": s.join_field, "joinTo": s.join_to})
                    for s in dashboard.sources],
        "fields": [_clean({"source": f.source, "name": f.name, "role": f.role.value,
                           "unit": f.unit, "confirmedByUser": f.confirmed_by_user,
                           "label": f.label or None, "year": f.year or None})
                   for f in dashboard.fields],
        "indicators": [_clean({"id": i.id, "label": i.label, "type": i.type, "field": i.field,
                               "numerator": i.numerator, "denominator": i.denominator,
                               "unit": i.unit, "description": i.description or None,
                               "decimals": i.decimals, "subtitle": i.subtitle or None,
                               "source": i.source or None, "dataset": i.dataset,
                               "year": i.year or None, "previous": i.previous,
                               "previousDenominator": i.previous_denominator})
                       for i in dashboard.indicators],
    }
    if dashboard.computed:
        out["computed"] = [_clean({"name": c.name, "expression": c.expression or None,
                                   "layerName": c.layer or None, "key": c.key or None,
                                   "match": c.match or None, "operation": c.operation or None,
                                   "field": c.field or None}) for c in dashboard.computed]
    if dashboard.hierarchy:
        out["hierarchy"] = copy.deepcopy(dashboard.hierarchy)
    if dashboard.overlays:
        out["overlays"] = [_clean({"id": o.id, "layerName": o.layer_name, "color": o.color,
                                   "label": o.label or None, "nameField": o.name_field or None,
                                   "fields": list(o.fields) or None}) for o in dashboard.overlays]
    if dashboard.map is not None:
        m = dashboard.map
        out["map"] = _clean({"template": m.template, "indicator": m.indicator, "field": m.field,
                             "classification": m.classification, "classes": m.classes,
                             "palette": m.palette, "thresholds": m.thresholds, "color": m.color,
                             "colorDenominator": m.color_denominator, "series": m.series,
                             "dotValue": m.dot_value, "fixedSize": m.fixed_size or None,
                             "seriesColors": m.series_colors, "symbolSize": m.symbol_size,
                             "fromLayer": m.from_layer or None,
                             "flannery": m.flannery or None})
    out["components"] = [{"id": c.id, "type": c.type, "options": c.options}
                         for c in dashboard.components]
    out["interactions"] = [{"from": i.source, "event": i.event, "to": i.targets}
                           for i in dashboard.interactions]
    out["metadata"] = dashboard.metadata
    if dashboard.missing_values:
        out["missingValues"] = list(dashboard.missing_values)
    if dashboard.numeric_text:
        out["numericText"] = list(dashboard.numeric_text)
    if dashboard.missing_texts:
        out["missingTexts"] = list(dashboard.missing_texts)
    if dashboard.humanize:
        out["humanizeLabels"] = list(dashboard.humanize)
    if dashboard.value_labels:
        out["valueLabels"] = {k: dict(v) for k, v in dashboard.value_labels.items()}
    if dashboard.pages:
        out["pages"] = [{"id": p.id, "title": p.title, "components": list(p.components),
                         **({"frames": {k: {"x": f.x, "y": f.y, "w": f.w, "h": f.h,
                                            **({"locked": True} if f.locked else {})}
                                        for k, f in p.frames.items()}} if p.frames else {})}
                        for p in dashboard.pages]
    return out


# ------------------------------------------------------------------ fichiers


def loads(text: str, migrations: Mapping[int, Migration] | None = None) -> Dashboard:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise ConfigError([Issue("bad_json", ERROR, tr("JSON invalide : {0}").format(error), "$")]) from error
    if not isinstance(raw, dict):
        raise ConfigError([Issue("bad_type", ERROR, tr("objet JSON attendu"), "$")])
    raw = migrate(raw, migrations)
    issues = validate(raw)
    if errors(issues):
        raise ConfigError(issues)
    return from_dict(raw)


def ignored_keys(text: str) -> list[str]:
    """Réglages que cette version ne connaît pas (version plus récente du plugin, le plus souvent) :
    la configuration se lit sans eux, et les perdrait au prochain enregistrement."""
    return [issue.where.removeprefix("$.") for issue in validate(migrate(json.loads(text)))
            if issue.code == "unknown_key"]


def dumps(dashboard: Dashboard) -> str:
    return json.dumps(to_dict(dashboard), ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def load(path: str | Path, migrations: Mapping[int, Migration] | None = None) -> Dashboard:
    return loads(Path(path).read_text(encoding="utf-8"), migrations)


def save(dashboard: Dashboard, path: str | Path) -> None:
    files.write_bytes(path, dumps(dashboard).encode("utf-8"))


def relative_source_path(config_file: str | Path, data_file: str | Path) -> str:
    """Chemin de la donnée relatif au fichier de configuration, avec des `/`.

    Renvoie le chemin absolu inchangé si les deux sont sur des lecteurs différents.
    """
    base = Path(config_file).resolve().parent
    try:
        return Path(data_file).resolve().relative_to(base).as_posix()
    except ValueError:
        import os

        try:
            return Path(os.path.relpath(Path(data_file).resolve(), base)).as_posix()
        except ValueError:
            return Path(data_file).resolve().as_posix()
