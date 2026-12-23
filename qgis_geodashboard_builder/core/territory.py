"""Nom du territoire que décrit une couche (« Gouvernorat », « District »…), d'après son nom."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .i18n import tr

# (motif sans accents, en minuscules ; nom affiché), du plus précis au plus général
TERRITORIES = (
    (r"sous[- ]?districts?|subdistricts?", tr("Sous-district")),
    (r"gouvernorats?|governorates?", tr("Gouvernorat")),
    (r"districts?|raions?|rayons?", tr("District")),
    (r"departements?|departments?", tr("Département")),
    (r"arrondissements?", tr("Arrondissement")),
    (r"intercommunalites?|epci", tr("Intercommunalité")),
    (r"communes?|municipalit(?:es?|ies|y)", tr("Commune")),
    (r"prefectures?", tr("Préfecture")),
    (r"provinces?", tr("Province")),
    (r"cantons?", tr("Canton")),
    (r"quartiers?|neighbou?rhoods?", tr("Quartier")),
    (r"regions?|oblasts?", tr("Région")),
    (r"pays|countr(?:y|ies)", tr("Pays")),
)
ENTITY_FIELD = "Entite"       # champ technique des couches normalisées
ENTITY_LABEL = tr("Entité")


def territory_label(names: Iterable[str]) -> str:
    """Territoire reconnu dans les noms donnés (le premier qui en cite un), sinon « Entité »."""
    for name in names:
        plain = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
        plain = re.sub(r"[_\-.]+", " ", plain)
        for pattern, label in TERRITORIES:
            if re.search(rf"\b(?:{pattern})\b", plain):
                return label
    return ENTITY_LABEL
