"""Modèle commun d'une description de données, fusion de plusieurs sources et ce qu'on en retient."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

SDMX, ISO19110, QGIS, DATAPACKAGE = "SDMX", "ISO 19110", "QGIS", "Data Package"
PRIORITY = (SDMX, ISO19110, QGIS, DATAPACKAGE)   # à attribut égal, la première source l'emporte

MEASURE, DIMENSION, IDENTIFIER, TIME, NAME = "measure", "dimension", "identifier", "time", "name"
RATE_UNITS = ("%", "percent", "percentage", "pourcent", "pourcentage", "pt", "pc", "ratio", "rate", "taux",
              "pour mille", "‰")
TOTAL_CODES = ("_t", "total", "tot", "t")
MAX_LABEL = 80
MIN_COVERAGE = 0.3              # part des champs de la couche décrits pour reconnaître une table sans son nom


class DescriptionError(ValueError):
    """Fichier illisible ou qui n'est pas une description reconnue ; le message est montré à l'utilisateur."""


@dataclass
class FieldDesc:
    name: str
    label: str = ""
    description: str = ""
    unit: str = ""
    role: str = ""                                          # MEASURE, DIMENSION, IDENTIFIER, TIME, NAME
    codes: dict[str, str] = field(default_factory=dict)     # code -> libellé
    missing: list[str] = field(default_factory=list)        # valeurs « sans information » de ce champ
    additive: bool | None = None                            # None : la source ne le dit pas


@dataclass
class TableDesc:
    name: str
    label: str = ""
    description: str = ""
    aliases: list[str] = field(default_factory=list)        # autres noms : fichier, flux de données
    fields: dict[str, FieldDesc] = field(default_factory=dict)
    keys: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)        # valeurs « sans information » de toute la table

    def field_named(self, name: str) -> FieldDesc | None:
        wanted = fold(name)
        return next((f for n, f in self.fields.items() if fold(n) == wanted), None)


@dataclass
class Relation:
    table: str                          # table qui porte la référence (« enfant »)
    ref_table: str                      # table référencée (« parent »)
    fields: list[str] = field(default_factory=list)          # vide : la source ne donne pas les clés
    ref_fields: list[str] = field(default_factory=list)
    cardinality: str = ""
    name: str = ""
    source: str = ""


@dataclass
class Description:
    source: str                                   # SDMX, ISO19110, QGIS ou DATAPACKAGE
    title: str = ""
    tables: list[TableDesc] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)          # ce qui n'a pas pu être repris


def fold(name: str) -> str:
    """Comparaison de noms sans accents, casse, espaces ni soulignés."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", str(name)) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", "", plain).casefold()


def find_table(description: Description, names: Sequence[str], columns: Sequence[str]) -> TableDesc | None:
    """La table qui décrit une couche : d'après son nom, sinon d'après ses champs."""
    wanted = {fold(n) for n in names if n}
    known = [fold(c) for c in columns]

    def covered(table: TableDesc) -> int:
        have = {fold(n) for n in table.fields}
        return sum(c in have for c in known)

    named = [t for t in description.tables if wanted & {fold(n) for n in (t.name, t.label, *t.aliases) if n}]
    if named:
        return max(named, key=covered)
    scored = sorted(((covered(t), -len(t.fields), i) for i, t in enumerate(description.tables)), reverse=True)
    if not scored or not known:
        return None
    best, _size, index = scored[0]
    if best < min(2, len(known)) or best / len(known) < MIN_COVERAGE:
        return None
    return description.tables[index]


def merge_tables(tables: Sequence[TableDesc]) -> TableDesc:
    """Réunit les descriptions d'une même table, les premières l'emportant."""
    out = replace(tables[0], fields={}, aliases=[], keys=[], missing=[])
    for table in tables:
        out.label = out.label or table.label
        out.description = out.description or table.description
        out.aliases = list(dict.fromkeys([*out.aliases, table.name, *table.aliases]))
        out.keys = out.keys or list(table.keys)
        out.missing = list(dict.fromkeys([*out.missing, *table.missing]))
        for name, new in table.fields.items():
            old = out.field_named(name)
            if old is None:
                out.fields[name] = replace(new, codes=dict(new.codes), missing=list(new.missing))
                continue
            old.label = old.label or new.label
            old.description = old.description or new.description
            old.unit = old.unit or new.unit
            old.role = old.role or new.role
            old.codes = old.codes or dict(new.codes)
            old.missing = list(dict.fromkeys([*old.missing, *new.missing]))
            old.additive = new.additive if old.additive is None else old.additive
    return out


def ordered(descriptions: Sequence[Description]) -> list[Description]:
    return sorted(descriptions, key=lambda d: PRIORITY.index(d.source) if d.source in PRIORITY else 99)


@dataclass
class Plan:
    """Ce que le plugin retient des descriptions pour une couche, champ par champ."""

    labels: dict[str, str] = field(default_factory=dict)
    units: dict[str, str] = field(default_factory=dict)
    roles: dict[str, str] = field(default_factory=dict)
    rates: set[str] = field(default_factory=set)              # à ne pas additionner
    value_labels: dict[str, dict[str, str]] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)          # déclarées pour toute la table : appliquées
    suggested: list[str] = field(default_factory=list)        # déclarées pour un champ : proposées
    totals: dict[str, list[str]] = field(default_factory=dict)  # codes « total » : à ne pas additionner
    title: str = ""
    description: str = ""
    sources: list[str] = field(default_factory=list)          # sources qui ont reconnu la couche

    def is_empty(self) -> bool:
        return not self.sources


def plan(descriptions: Sequence[Description], names: Sequence[str], columns: Sequence[str]) -> Plan:
    out = Plan()
    found = []
    for description in ordered(descriptions):
        table = find_table(description, names, columns)
        if table is not None:
            found.append(table)
            out.sources.append(description.source)
    if not found:
        return out
    merged = merge_tables(found)
    out.sources = list(dict.fromkeys(out.sources))
    out.title, out.description = merged.label, merged.description
    out.missing = list(merged.missing)
    for name in columns:
        item = merged.field_named(name)
        if item is None:
            continue
        label = " ".join(item.label.split())[:MAX_LABEL]
        if label and label != name:
            out.labels[name] = label
        if item.unit:
            out.units[name] = item.unit
        rate = item.additive is False or (item.additive is None and item.unit.strip().lower() in RATE_UNITS)
        if rate:
            out.rates.add(name)
        if item.role:
            out.roles[name] = item.role
        pairs = {code: text for code, text in item.codes.items() if text and text != code}
        if pairs and item.role not in (IDENTIFIER, TIME):
            out.value_labels[name] = pairs
        totals = [code for code in item.codes if code.lower() in TOTAL_CODES]
        if totals and item.role == DIMENSION:
            out.totals[name] = totals
        out.suggested += [v for v in item.missing if v not in out.missing and v not in out.suggested]
    return out
