"""Frictionless Data Package (`datapackage.json`) ou Table Schema seul.

Repris : titres, descriptions, types, listes de valeurs, valeurs manquantes, clés primaires et
étrangères. Deux propriétés propres au plugin sont lues si elles sont là : `unit` et `additive`.
"""

from __future__ import annotations

import json
from pathlib import PurePosixPath

from ..i18n import tr
from .model import (
    DATAPACKAGE,
    DIMENSION,
    IDENTIFIER,
    MEASURE,
    TIME,
    Description,
    DescriptionError,
    FieldDesc,
    Relation,
    TableDesc,
)

TIME_TYPES = ("year", "yearmonth", "date", "datetime")
NUMBER_TYPES = ("number", "integer")


def _list(value: object) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _codes(raw: dict) -> dict[str, str]:
    """`categories` (liste de valeurs ou de {value, label}), sinon `constraints.enum`."""
    values = raw.get("categories")
    if values is None and isinstance(raw.get("constraints"), dict):
        values = raw["constraints"].get("enum")
    out = {}
    for item in _list(values):
        if isinstance(item, dict):
            if item.get("value") is not None:
                out[str(item["value"])] = str(item.get("label") or item["value"])
        else:
            out[str(item)] = str(item)
    return out


def _missing(raw: object) -> list[str]:
    values = [str(v.get("value", "")) if isinstance(v, dict) else str(v) for v in _list(raw)]
    return [v for v in values if v.strip()]


def _field(raw: dict) -> FieldDesc:
    item = FieldDesc(name=str(raw.get("name", "")), label=str(raw.get("title") or ""),
                     description=str(raw.get("description") or ""), unit=str(raw.get("unit") or ""),
                     codes=_codes(raw), missing=_missing(raw.get("missingValues")))
    if isinstance(raw.get("additive"), bool):
        item.additive = raw["additive"]
    kind = raw.get("type")
    if kind in TIME_TYPES:
        item.role = TIME
    elif item.codes:
        item.role = DIMENSION
    elif kind in NUMBER_TYPES and (item.unit or item.additive is not None):
        item.role = MEASURE
    return item


def _relations(table: str, schema: dict) -> list[Relation]:
    out = []
    for key in _list(schema.get("foreignKeys")):
        reference = key.get("reference", {}) if isinstance(key, dict) else {}
        fields = [str(f) for f in _list(key.get("fields") if isinstance(key, dict) else None)]
        targets = [str(f) for f in _list(reference.get("fields"))]
        if fields and len(fields) == len(targets):
            out.append(Relation(table, str(reference.get("resource") or table), fields, targets,
                                cardinality="n-1", source=DATAPACKAGE))
    return out


def read(data: bytes, name: str = "") -> Description:
    try:
        raw = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise DescriptionError(tr("JSON illisible : {0}").format(exc)) from exc
    if not isinstance(raw, dict):
        raise DescriptionError(tr("ce JSON n'est ni un Data Package ni un Table Schema."))
    resources = raw.get("resources")
    if resources is None and isinstance(raw.get("fields"), list):          # un Table Schema seul
        resources = [{"name": PurePosixPath(name).stem, "schema": raw}]
    if not isinstance(resources, list):
        raise DescriptionError(tr("ce JSON n'est ni un Data Package (« resources ») ni un Table Schema "
                                  "(« fields »)."))
    out = Description(DATAPACKAGE, title=str(raw.get("title") or raw.get("name") or ""))
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        schema = resource.get("schema")
        label = str(resource.get("title") or "")
        if not isinstance(schema, dict):
            name_shown = resource.get("name", "?")
            out.notes.append(tr("Ressource « {0} » : schéma absent ou dans un autre fichier, non lu.").format(
                                 name_shown))
            continue
        paths = [str(p) for p in _list(resource.get("path"))]
        table = TableDesc(name=str(resource.get("name") or label), label=label,
                          description=str(resource.get("description") or ""),
                          aliases=[PurePosixPath(p.replace("\\", "/")).stem for p in paths],
                          missing=_missing(schema.get("missingValues")),
                          keys=[str(k) for k in _list(schema.get("primaryKey"))])
        for entry in _list(schema.get("fields")):
            if isinstance(entry, dict) and entry.get("name"):
                item = _field(entry)
                if item.name in table.keys and len(table.keys) == 1:
                    item.role = IDENTIFIER
                table.fields[item.name] = item
        out.tables.append(table)
        out.relations += _relations(table.name, schema)
    if not out.tables:
        raise DescriptionError(tr("aucune table avec un schéma dans ce Data Package."))
    return out
