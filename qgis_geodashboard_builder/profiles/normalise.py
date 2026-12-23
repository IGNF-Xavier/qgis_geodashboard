"""Normalisation de couches statistiques (selon un profil) en couches lisibles (avec QGIS).

Une couche de plusieurs entités (territoires) devient une couche large : géométrie conservée, un champ
par statistique, nommé d'après son libellé. Une couche d'une seule entité (pays) devient une table
longue : une ligne par statistique (libellé, valeur, pourcentage, source). La citation de chaque source
est lue dans la couche et gardée à part pour la page des sources."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import (
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsField,
    QgsFields,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QMetaType

from ..core.i18n import tr
from ..core.seq import zip_strict
from .profile import Profile, best_profile, load_profile, slots_of
from .reader import distinguish, is_single, read_rows, to_wide

LONG_FIELDS = ("Libelle", "Valeur", "Pourcentage", "Source", "Rang", "Court")


@dataclass
class Result:
    layer: QgsVectorLayer
    kind: str  # "large" ou "longue"
    source_name: str
    notes: list[str] = field(default_factory=list)
    citations: dict[str, str] = field(default_factory=dict)
    full: dict[str, str] = field(default_factory=dict)  # champ -> libellé complet de la statistique


def is_profile_layer(layer: QgsVectorLayer, profile: Profile) -> bool:
    """La couche relève-t-elle de ce profil  ?"""
    return profile.score([f.name() for f in layer.fields()]) > 0


def pick_profile(layer: QgsVectorLayer, profiles: dict[str, Profile]) -> Profile | None:
    """Profil qui reconnaît le mieux les champs de la couche, ou None."""
    return best_profile(profiles, [f.name() for f in layer.fields()])[0]


def _double(name: str) -> QgsField:
    return QgsField(name, QMetaType.Type.Double)


def _text(name: str) -> QgsField:
    return QgsField(name, QMetaType.Type.QString)


def _entity_name(feature, profile: Profile, index: int) -> str:
    names = [f.name() for f in feature.fields()]
    for key in profile.name_fields:
        if key in names and feature[key]:
            return str(feature[key]).strip()
    return tr("Entité {0}").format(index + 1)


def _citations(layer: QgsVectorLayer, profile: Profile) -> dict[str, str]:
    """Identifiant de source -> citation complète : par le registre des sources du profil (séries
    `SRC_<n>_ID` / `SRC_<n>_TEXT`) et, à défaut, par un champ de citation propre à chaque emplacement."""
    names = tuple(f.name() for f in layer.fields())
    pairs: list[tuple[str, str]] = []
    series: dict[str, dict[str, str]] = {}
    pattern, rules = profile.registry.pattern(), profile.registry
    for name in names:
        match = pattern.match(name)
        if match:
            role = "id" if match.group("role") == rules.id else "citation"
            series.setdefault(match.group("n") or "1", {})[role] = name
    pairs += [(f["id"], f["citation"]) for f in series.values() if "id" in f and "citation" in f]
    if profile.layout == "slots":
        pairs += [
            (slot.get("source"), slot.get("citation"))
            for slot in slots_of(profile, names)
            if slot.get("source") and slot.get("citation")
        ]
    out: dict[str, str] = {}
    skipped = {t.lower() for t in profile.missing_texts}
    for feature in layer.getFeatures():
        for sid_field, text_field in pairs:
            sid, citation = feature[sid_field], feature[text_field]
            if sid and citation and str(sid).lower() not in skipped and str(citation).lower() not in skipped:
                out.setdefault(str(sid).strip(), str(citation).strip())
    return out


def _clean_name(text: str) -> str:
    name = re.sub(r"[^\w]+", "_", text, flags=re.UNICODE).strip("_") or tr("couche")
    return name if len(name) <= 90 else f"{name[:40]}_{name[-49:]}"  # la fin (année, périmètre) distingue


def normalise(layer: QgsVectorLayer, profile: Profile | None = None, geometry: bool = True) -> Result:
    """Couche mémoire normalisée (à écrire ensuite avec `save`)."""
    profile = profile or load_profile()[0]
    names = [f.name() for f in layer.fields()]
    aliases = {f.name(): f.displayName() for f in layer.fields()}
    entities, labels, geometries = [], [], []
    for position, feature in enumerate(layer.getFeatures()):
        rows = read_rows(names, lambda n, f=feature: f[n], profile, aliases)
        if not rows:
            continue  # entité sans aucune statistique (zone sans habitant)
        entities.append(rows)
        labels.append(_entity_name(feature, profile, position))
        geometries.append(feature.geometry())
    citations = _citations(layer, profile)
    name = _clean_name(layer.name())
    if not entities:
        out = QgsVectorLayer("None?field=Libelle:string", name, "memory")
        return Result(out, "longue", layer.name(), [tr("Aucune statistique renseignée.")], citations)
    has_geometry = layer.geometryType() != QgsWkbTypes.GeometryType.NullGeometry
    if is_single(entities) or not has_geometry or not geometry:
        return _long(layer, name, entities, labels, citations)
    return _wide(layer, name, entities, labels, geometries, citations, profile)


def _long(layer, name, entities, labels, citations) -> Result:
    out = QgsVectorLayer("None", name, "memory")
    provider = out.dataProvider()
    several = len(entities) > 1
    fields = ([_text("Entite")] if several else []) + [
        _text(LONG_FIELDS[0]),
        _double(LONG_FIELDS[1]),
        _double(LONG_FIELDS[2]),
        _text(LONG_FIELDS[3]),
        _double(LONG_FIELDS[4]),
        _text(LONG_FIELDS[5]),
    ]
    provider.addAttributes(fields)
    out.updateFields()
    features = []
    for entity, rows in zip_strict(labels, entities):
        shorts = distinguish([row.label for row in rows])
        for row, short in zip_strict(rows, shorts):
            feature = QgsFeature(out.fields())
            feature.setAttributes(
                ([entity] if several else [])
                + [row.label, row.value, row.percent, row.source, float(row.order), short]
            )
            features.append(feature)
    provider.addFeatures(features)
    notes = [tr("Table longue : {0} statistiques.").format(len(features))]
    return Result(out, "longue", layer.name(), notes, citations)


def _wide(layer, name, entities, labels, geometries, citations, profile) -> Result:
    wide = to_wide(entities, profile.max_fields)
    wkb = QgsWkbTypes.displayString(layer.wkbType())
    out = QgsVectorLayer(f"{wkb}?crs={layer.crs().authid()}", name, "memory")
    fields = QgsFields()
    fields.append(_text("Entite"))
    for column, _order, _kind in wide.columns:
        fields.append(_double(column))
    out.dataProvider().addAttributes(list(fields))
    out.updateFields()
    features = []
    for entity, record, geometry in zip_strict(labels, wide.records, geometries):
        feature = QgsFeature(out.fields())
        feature.setGeometry(geometry)
        feature.setAttributes([entity, *[record[c] for c, *_ in wide.columns]])
        features.append(feature)
    out.dataProvider().addFeatures(features)
    notes = [tr("Couche large : {0} entités, {1} champs de statistiques.").format(
                 len(features),
                 len(wide.columns))]
    if wide.dropped:
        notes.append(
            tr("{0} statistiques au-delà de la limite de champs, non reprises : ").format(
                len(wide.dropped))
            + " ; ".join(wide.dropped[:5])
            + (" …" if len(wide.dropped) > 5 else "")
        )
    full = {
        column: wide.labels[order] + (" (%)" if kind == "percent" else "")
        for column, order, kind in wide.columns
    }
    return Result(out, "large", layer.name(), notes, citations, full)


def save(result: Result, path: Path, first: bool) -> QgsVectorLayer:
    """Écrit la couche dans un GeoPackage et la rouvre."""
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = result.layer.name()
    if not first:
        options.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
    status = QgsVectorFileWriter.writeAsVectorFormatV3(
        result.layer, str(path), QgsCoordinateTransformContext(), options
    )
    if status[0] != QgsVectorFileWriter.WriterError.NoError:
        raise OSError(tr("écriture impossible : {0}").format(status[1]))
    stored = QgsVectorLayer(f"{path}|layername={result.layer.name()}", result.layer.name(), "ogr")
    if not stored.isValid():
        raise OSError(tr("GeoPackage illisible"))
    return stored
