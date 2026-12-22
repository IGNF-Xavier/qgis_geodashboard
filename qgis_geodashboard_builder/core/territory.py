"""Nom du territoire que décrit une couche (« Gouvernorat », « District »…), d'après son nom."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

# (motif sans accents, en minuscules ; nom affiché), du plus précis au plus général
TERRITORIES = (
    (r"sous[- ]?districts?|subdistricts?", "Sous-district"),
    (r"gouvernorats?|governorates?", "Gouvernorat"),
    (r"districts?|raions?|rayons?", "District"),
    (r"departements?|departments?", "Département"),
    (r"arrondissements?", "Arrondissement"),
    (r"intercommunalites?|epci", "Intercommunalité"),
    (r"communes?|municipalit(?:es?|ies|y)", "Commune"),
    (r"prefectures?", "Préfecture"),
    (r"provinces?", "Province"),
    (r"cantons?", "Canton"),
    (r"quartiers?|neighbou?rhoods?", "Quartier"),
    (r"regions?|oblasts?", "Région"),
    (r"pays|countr(?:y|ies)", "Pays"),
)
ENTITY_FIELD = "Entite"       # champ technique des couches normalisées
ENTITY_LABEL = "Entité"


def territory_label(names: Iterable[str]) -> str:
    """Territoire reconnu dans les noms donnés (le premier qui en cite un), sinon « Entité »."""
    for name in names:
        plain = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
        plain = re.sub(r"[_\-.]+", " ", plain)
        for pattern, label in TERRITORIES:
            if re.search(rf"\b(?:{pattern})\b", plain):
                return label
    return ENTITY_LABEL
