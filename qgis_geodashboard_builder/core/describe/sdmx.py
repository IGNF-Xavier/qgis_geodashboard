"""SDMX (ISO 17369) : message de structure SDMX-ML 2.1 ou 3.0.

Une définition de structure (DSD) devient une table : dimensions, mesures et attributs, nommés par
leurs concepts, avec leurs listes de codes. Les données (CSV en colonnes d'identifiants) sont chargées
à part dans QGIS.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..i18n import tr
from .model import DIMENSION, MEASURE, SDMX, TIME, Description, DescriptionError, FieldDesc, TableDesc
from .xmlfile import child, children, every, local, localised, parse, text_of

MEASURE_DIMENSIONS = ("MeasureDimension",)


def _reference(element: ET.Element | None) -> tuple[str, str]:
    """(objet maintenable, identifiant) désigné : `<Ref …>` (2.1) ou URN écrit en texte (3.0)."""
    if element is None:
        return "", ""
    ref = next(every(element, "Ref"), None)
    if ref is not None:
        return ref.get("maintainableParentID", ""), ref.get("id", "")
    match = re.search(r"=(?:[^:]+:)?([^(]+)\([^)]*\)(?:\.(.+))?$", text_of(element))
    if not match:
        return "", ""
    return (match[1], match[2]) if match[2] else ("", match[1])


def _codelists(root: ET.Element) -> dict[str, dict[str, str]]:
    out = {}
    for codelist in every(root, "Codelist"):
        codes = {c.get("id"): localised(c, "Name") for c in children(codelist, "Code") if c.get("id")}
        if codes:
            out[codelist.get("id", "")] = codes
    return out


def _concepts(root: ET.Element) -> dict[tuple[str, str], ET.Element]:
    return {(scheme.get("id", ""), c.get("id", "")): c
            for scheme in every(root, "ConceptScheme") for c in children(scheme, "Concept")}


def _field(component: ET.Element, role: str, concepts: dict, codelists: dict) -> FieldDesc:
    scheme, concept_id = _reference(child(component, "ConceptIdentity"))
    concept = concepts.get((scheme, concept_id))
    if concept is None:
        concept = next((c for (_s, i), c in concepts.items() if i == concept_id), None)
    name = component.get("id") or concept_id
    item = FieldDesc(name=name, role=role)
    if concept is not None:
        item.label = localised(concept, "Name")
        item.description = localised(concept, "Description")
    for holder in (child(component, "LocalRepresentation"), child(concept, "CoreRepresentation")):
        enumeration = child(holder, "Enumeration")
        if enumeration is not None:
            item.codes = dict(codelists.get(_reference(enumeration)[1], {}))
            break
    return item


def read(data: bytes) -> Description:
    root = parse(data)
    if local(root) not in ("Structure", "RegistryInterface"):
        raise DescriptionError(tr("ce XML n'est pas un message de structure SDMX."))
    codelists, concepts = _codelists(root), _concepts(root)
    flows: dict[str, list[str]] = {}
    for flow in every(root, "Dataflow"):
        target = _reference(child(flow, "Structure"))[1]
        if target:
            flows.setdefault(target, []).extend(n for n in (flow.get("id"), localised(flow, "Name")) if n)
    out = Description(SDMX)
    for dsd in every(root, "DataStructure"):
        components = child(dsd, "DataStructureComponents")
        if components is None:
            continue
        table = TableDesc(name=dsd.get("id", ""), label=localised(dsd, "Name"),
                          description=localised(dsd, "Description"), aliases=flows.get(dsd.get("id", ""), []))
        for part, role in (("DimensionList", DIMENSION), ("MeasureList", MEASURE), ("AttributeList", "")):
            for component in child(components, part) if child(components, part) is not None else ():
                kind = local(component)
                if kind not in ("Dimension", "TimeDimension", "PrimaryMeasure", "Measure", "Attribute",
                                *MEASURE_DIMENSIONS):
                    continue
                item = _field(component, TIME if kind == "TimeDimension" else role, concepts, codelists)
                if item.name:
                    table.fields[item.name] = item
        table.keys = [n for n, f in table.fields.items() if f.role in (DIMENSION, TIME)]
        if table.fields:
            out.tables.append(table)
    if not out.tables:
        raise DescriptionError(tr("aucune définition de structure (DataStructure) dans ce message SDMX "
                                  ": demandez la structure avec ses listes de codes et concepts."))
    out.title = out.tables[0].label
    if not codelists:
        out.notes.append(tr("Aucune liste de codes dans le message : les codes resteront affichés tels "
                            "quels."))
    return out
