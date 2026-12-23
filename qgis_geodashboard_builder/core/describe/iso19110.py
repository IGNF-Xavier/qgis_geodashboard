"""ISO 19110 : catalogue d'entités au format XML (schéma gfc, encodage ISO 19139 ou 19115-3).

La norme décrit les types d'objets, leurs attributs, les listes de valeurs et les associations avec
leurs cardinalités. Elle ne dit pas quels champs portent la jointure : les clés restent à déduire.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from ..i18n import tr
from .model import ISO19110, Description, DescriptionError, FieldDesc, Relation, TableDesc
from .xmlfile import child, children, every, parse, text_of

XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
SHORT_DEFINITION = 60          # sans alias dans la norme : une définition courte sert de libellé


def _resolve(holder: ET.Element, ids: dict[str, ET.Element], *names: str) -> ET.Element | None:
    """L'objet porté par une propriété, écrit sur place ou désigné par `xlink:href="#id"`."""
    found = child(holder, *names)
    if found is not None:
        return found
    target = holder.get(XLINK_HREF, "")
    return ids.get(target[1:]) if target.startswith("#") else None


def _unit(attribute: ET.Element) -> str:
    holder = child(attribute, "valueMeasurementUnit")
    if holder is None:
        return ""
    for name in ("catalogSymbol", "identifier", "name"):
        found = next(every(holder, name), None)
        if found is not None and text_of(found):
            return text_of(found)
    return holder.get("uom", "") or text_of(holder)


def _attribute(element: ET.Element, ids: dict) -> FieldDesc:
    definition = text_of(child(element, "definition"))
    item = FieldDesc(name=text_of(child(element, "memberName")), description=definition, unit=_unit(element))
    if definition and len(definition) <= SHORT_DEFINITION:
        item.label = definition.rstrip(" .")
    for holder in children(element, "listedValue"):
        value = _resolve(holder, ids, "FC_ListedValue", "FC_ListedValue_Type")
        if value is None:
            continue
        label = text_of(child(value, "label"))
        code = text_of(child(value, "code")) or label
        if code:
            item.codes[code] = label or text_of(child(value, "definition"))
    return item


def read(data: bytes) -> Description:
    root = parse(data)
    catalogue = next(every(root, "FC_FeatureCatalogue"), None)
    types = list(every(root, "FC_FeatureType"))
    if catalogue is None and not types:
        raise DescriptionError(tr("ce XML n'est pas un catalogue d'entités ISO 19110."))
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}
    out = Description(ISO19110)
    if catalogue is not None:
        out.title = text_of(child(catalogue, "name"))
    links: list[tuple[str, str, str, str]] = []                  # type, cible, rôle, cardinalité
    for feature in types:
        name = text_of(child(feature, "typeName"))
        if not name:
            continue
        table = TableDesc(name=name, description=text_of(child(feature, "definition")),
                          aliases=[text_of(a) for a in children(feature, "aliases") if text_of(a)])
        for holder in children(feature, "carrierOfCharacteristics"):
            member = _resolve(holder, ids, "FC_FeatureAttribute", "FC_AssociationRole")
            if member is None:
                continue
            if member.tag.rsplit("}", 1)[-1] == "FC_FeatureAttribute":
                item = _attribute(member, ids)
                if item.name:
                    table.fields[item.name] = item
            else:
                target = text_of(child(member, "valueType"))
                if target:
                    links.append((name, target, text_of(child(member, "memberName")),
                                  text_of(child(member, "cardinality"))))
        out.tables.append(table)
    if not out.tables:
        raise DescriptionError(tr("le catalogue ne contient aucun type d'objet."))
    known = {t.name.casefold(): t.name for t in out.tables}
    seen = set()
    for table, target, role, cardinality in links:
        pair = frozenset((table.casefold(), target.casefold()))
        if target.casefold() in known and pair not in seen:
            seen.add(pair)
            out.relations.append(Relation(table, known[target.casefold()], cardinality=cardinality, name=role,
                                          source=ISO19110))
    if out.relations:
        out.notes.append(tr("ISO 19110 déclare des associations sans dire quels champs les portent : "
                            "les jointures sont déduites des noms de champs, à vérifier."))
    return out
