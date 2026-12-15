"""Interface publique d'un adaptateur. Sans QGIS : un adaptateur reçoit un schéma et des colonnes."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from ..core.issues import Issue
from ..core.model import Geometry, Indicator, Role


@dataclass(frozen=True)
class FieldSchema:
    name: str
    kind: str                     # "int", "float", "text", "bool", "date", "datetime", "other"


@dataclass(frozen=True)
class LayerSchema:
    name: str
    geometry: Geometry | None
    fields: tuple[FieldSchema, ...]

    def names(self) -> set[str]:
        return {f.name for f in self.fields}


@dataclass(frozen=True)
class FieldHint:
    name: str
    role: Role
    unit: str | None = None
    reason: str = ""
    label: str = ""              # libellé à afficher à la place du nom du champ


@dataclass(frozen=True)
class MissingSpec:
    """Codes numériques de valeur manquante connus d'un adaptateur (méthode `missing_spec`, facultative).

    `official` : documentés, proposés cochés. `suggested` : possibles mais ambigus, proposés décochés."""

    official: tuple[float, ...] = ()
    suggested: tuple[float, ...] = ()
    official_texts: tuple[str, ...] = ()
    suggested_texts: tuple[str, ...] = ()


@runtime_checkable
class Adapter(Protocol):
    id: str
    version: str

    def matches(self, schema: LayerSchema) -> float:
        """Confiance de 0 à 1 que la couche relève de cet adaptateur."""

    def field_hints(self, schema: LayerSchema,
                    columns: Mapping[str, Sequence[object]] | None = None) -> list[FieldHint]:
        """Rôles proposés. `columns` (valeurs lues, déjà nettoyées) permet de lire des libellés."""

    def indicators(self, schema: LayerSchema,
                   columns: Mapping[str, Sequence[object]] | None = None) -> list[Indicator]: ...

    def validate(self, columns: Mapping[str, Sequence[object]]) -> list[Issue]: ...
