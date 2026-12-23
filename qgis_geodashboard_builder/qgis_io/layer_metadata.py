"""Résumé en quelques lignes des métadonnées d'une couche QGIS, pour pré-remplir l'accueil."""

from __future__ import annotations

from qgis.core import Qgis, QgsVectorLayer

from ..core.i18n import tr


def parts(layer: QgsVectorLayer, entities: int | None = None) -> tuple[str, list[tuple[str, str]]]:
    """Résumé de la couche et informations clés (libellé, valeur) : mots-clés, producteur, licence, date…"""
    meta = layer.metadata()
    text = (meta.abstract() or "").strip()
    facts = []
    title = (meta.title() or "").strip()
    if title and title != layer.name():
        facts.append((tr("Jeu de données"), title))
    keywords = [k for words in meta.keywords().values() for k in words if k]
    if keywords:
        facts.append((tr("Mots-clés"), ", ".join(dict.fromkeys(keywords))))
    organisations = [c.organization or c.name for c in meta.contacts() if c.organization or c.name]
    if organisations:
        facts.append((tr("Producteur"), ", ".join(dict.fromkeys(organisations))))
    if meta.licenses():
        facts.append((tr("Licence"), " ; ".join(meta.licenses())))
    if meta.rights():
        facts.append((tr("Droits"), " ; ".join(meta.rights())))
    created = meta.dateTime(Qgis.MetadataDateType.Created)
    if created is not None and created.isValid():
        facts.append((tr("Date"), created.date().toString("dd/MM/yyyy")))
    count = layer.featureCount() if entities is None else entities
    if count >= 0:
        facts.append((tr("Entités"), f"{count:,}".replace(",", " ")))
    crs = layer.crs()
    if crs.isValid():
        facts.append((tr("Référentiel"), crs.authid() or crs.description()))
    return text, facts


def summary(layer: QgsVectorLayer, entities: int | None = None) -> str:
    """Les mêmes éléments en un seul texte : résumé, puis une ligne « libellé : valeur » par information."""
    text, facts = parts(layer, entities)
    lines = [text, ""] if text else []
    lines += [f"{label} : {value}" for label, value in facts]
    return "\n".join(lines).strip()

