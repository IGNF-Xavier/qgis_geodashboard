"""Ce que le projet QGIS dit déjà des données : alias, commentaires, listes de valeurs, domaines de la
base, relations, jointures et relations découvertes dans un GeoPackage, une géodatabase ou PostgreSQL.

Les tables des relations sont désignées par l'identifiant de couche.
"""

from __future__ import annotations

from pathlib import Path

from osgeo import gdal
from qgis.core import QgsProject, QgsProviderRegistry, QgsRelationManager, QgsVectorLayer

from ..core import journal
from ..core.describe.model import DIMENSION, QGIS, Description, FieldDesc, Relation, TableDesc
from ..core.i18n import tr

FAILURES = (RuntimeError, ValueError, TypeError, KeyError, AttributeError, OSError)
MAX_CODES = 2000


def _layers(project: QgsProject) -> list[QgsVectorLayer]:
    return [layer for layer in project.mapLayers().values()
            if isinstance(layer, QgsVectorLayer) and layer.isValid()]


def _uri(layer: QgsVectorLayer) -> tuple[str, str]:
    """(fichier, nom de la table dans le fichier) d'une couche OGR ; ("", "") sinon."""
    if layer.providerType() != "ogr":
        return "", ""
    parts = QgsProviderRegistry.instance().decodeUri("ogr", layer.source())
    path = str(parts.get("path") or "")
    return path, str(parts.get("layerName") or Path(path).stem)


def _value_map(config: dict) -> dict[str, str]:
    """{valeur enregistrée: libellé} d'un widget « Liste de valeurs » (QGIS range {libellé: valeur})."""
    raw = config.get("map")
    entries = raw if isinstance(raw, list) else [raw] if isinstance(raw, dict) else []
    out = {}
    for entry in entries:
        for label, value in (entry or {}).items():
            out[str(value)] = str(label)
    return out


def _value_relation(config: dict, project: QgsProject) -> dict[str, str]:
    """Codes traduits par une table du projet (widget « Valeur relationnelle »)."""
    target = project.mapLayer(str(config.get("Layer", "")))
    key, value = str(config.get("Key", "")), str(config.get("Value", ""))
    if not isinstance(target, QgsVectorLayer) or target.featureCount() > MAX_CODES:
        return {}
    if target.fields().indexOf(key) < 0 or target.fields().indexOf(value) < 0:
        return {}
    pairs = ((f[key], f[value]) for f in target.getFeatures())
    return {str(k): str(v) for k, v in pairs if k is not None and v is not None}


def _widgets(layer: QgsVectorLayer, project: QgsProject) -> TableDesc:
    table = TableDesc(name=layer.id(), label="", aliases=[layer.name()], description="")
    for index, field in enumerate(layer.fields()):
        item = FieldDesc(name=field.name(), label=field.alias(), description=field.comment())
        setup = layer.editorWidgetSetup(index)
        if setup.type() == "ValueMap":
            item.codes = _value_map(setup.config())
        elif setup.type() == "ValueRelation":
            item.codes = _value_relation(setup.config(), project)
        if item.codes:
            item.role = DIMENSION
        if item.label or item.description or item.codes:
            table.fields[item.name] = item
    return table


def _database(layer: QgsVectorLayer, table: TableDesc, by_source: dict) -> list[Relation]:
    """Alias, domaines et relations écrits dans la base elle-même (lus par GDAL)."""
    path, name = _uri(layer)
    if not path or Path(path).suffix.lower() not in (".gpkg", ".gdb", ".sqlite"):
        return []
    dataset = gdal.OpenEx(path, gdal.OF_VECTOR)
    source = dataset.GetLayerByName(name) if dataset is not None else None
    if source is None:
        return []
    definition = source.GetLayerDefn()
    for index in range(definition.GetFieldCount()):
        field = definition.GetFieldDefn(index)
        domain_name = field.GetDomainName()
        domain = dataset.GetFieldDomain(domain_name) if domain_name else None
        codes = {}
        if domain is not None and domain.GetDomainType() == gdal.ogr.OFDT_CODED:
            codes = {str(k): str(v) for k, v in domain.GetEnumeration().items() if v is not None}
        alias = field.GetAlternativeName()
        if not codes and not alias:
            continue
        item = table.fields.setdefault(field.GetName(), FieldDesc(name=field.GetName()))
        item.label = item.label or alias
        if codes and not item.codes:
            item.codes, item.role = codes, DIMENSION
    out = []
    for relation_name in dataset.GetRelationshipNames() or []:
        relation = dataset.GetRelationship(relation_name)
        if relation.GetLeftTableName() != name or relation.GetMappingTableName():
            continue
        child = by_source.get((path, relation.GetRightTableName()))
        if child is not None:
            out.append(Relation(child.id(), layer.id(), list(relation.GetRightTableFields() or []),
                                list(relation.GetLeftTableFields() or []), "n-1", relation_name, QGIS))
    return out


def _declared(project: QgsProject, layers: list[QgsVectorLayer]) -> list[Relation]:
    """Relations du projet, jointures des couches et relations découvertes chez les fournisseurs."""
    found = list(project.relationManager().relations().values())
    try:
        found += list(QgsRelationManager.discoverRelations(found, layers))
    except FAILURES as error:
        journal.failure("relations du projet", error, "warning")
    out = []
    for relation in found:
        child, parent = relation.referencingLayer(), relation.referencedLayer()
        pairs = relation.fieldPairs()
        if child is not None and parent is not None and pairs:
            out.append(Relation(child.id(), parent.id(), list(pairs), list(pairs.values()), "n-1",
                                relation.name(), QGIS))
    for layer in layers:
        for join in layer.vectorJoins():
            target = join.joinLayer()
            if target is not None:
                out.append(Relation(layer.id(), target.id(), [join.targetFieldName()], [join.joinFieldName()],
                                    "n-1", "jointure", QGIS))
    return out


def describe_project(project: QgsProject) -> Description:
    layers = _layers(project)
    by_source = {_uri(layer): layer for layer in layers if _uri(layer)[0]}
    out = Description(QGIS, title=project.title())
    relations: list[Relation] = []
    for layer in layers:
        try:
            table = _widgets(layer, project)
            relations += _database(layer, table, by_source)
        except FAILURES as exc:
            out.notes.append(tr("« {0} » : description non lue ({1}).").format(layer.name(), exc))
            continue
        if table.fields:
            out.tables.append(table)
    try:
        relations += _declared(project, layers)
    except FAILURES as exc:
        out.notes.append(tr("Relations du projet non lues ({0}).").format(exc))
    seen = set()
    for relation in relations:
        key = (relation.table, relation.ref_table, tuple(relation.fields), tuple(relation.ref_fields))
        if key not in seen:
            seen.add(key)
            out.relations.append(relation)
    return out
