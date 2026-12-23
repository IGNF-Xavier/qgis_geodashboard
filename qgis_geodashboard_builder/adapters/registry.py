"""Registre des adaptateurs. Un adaptateur défaillant ne doit jamais bloquer l'assistant."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from ..core.i18n import tr
from ..core.issues import WARNING, Issue
from ..core.model import Indicator
from ..core.profiler import RoleProposal, TableProfile
from .base import Adapter, FieldHint, LayerSchema, MissingSpec

MIN_SCORE = 0.5


class AdapterError(ValueError):
    pass


@dataclass(frozen=True)
class Suggestion:
    adapter_id: str
    score: float
    hints: tuple[FieldHint, ...] = ()
    indicators: tuple[Indicator, ...] = ()
    problems: tuple[Issue, ...] = field(default=())


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, Adapter] = {}

    def register(self, adapter: Adapter) -> None:
        if not isinstance(adapter, Adapter):
            raise AdapterError(tr("l'objet ne respecte pas l'interface d'adaptateur"))
        if not adapter.id or adapter.id in self._adapters:
            raise AdapterError(tr("identifiant d'adaptateur vide ou déjà pris : {0!r}").format(
                                   adapter.id))
        self._adapters[adapter.id] = adapter

    def unregister(self, adapter_id: str) -> None:
        self._adapters.pop(adapter_id, None)

    def ids(self) -> list[str]:
        return sorted(self._adapters)

    def cleaning_spec(self, schema: LayerSchema, minimum: float = MIN_SCORE) -> MissingSpec | None:
        """Codes manquants de l'adaptateur retenu pour cette couche, avant lecture des profils."""
        best: tuple[float, Adapter] | None = None
        for adapter in self._adapters.values():
            try:
                score = float(adapter.matches(schema))
            except Exception:  # noqa: BLE001
                continue
            if 0 <= score <= 1 and score >= minimum and (best is None or score > best[0]):
                best = (score, adapter)
        provider = getattr(best[1], "missing_spec", None) if best else None
        try:
            return provider(schema) if provider else None
        except Exception:  # noqa: BLE001
            return None

    def suggest(self, schema: LayerSchema, minimum: float = MIN_SCORE,
                columns: Mapping[str, Sequence[object]] | None = None) -> Suggestion | None:
        """Meilleure suggestion au-dessus du seuil. Les erreurs d'adaptateur sont écartées."""
        best: tuple[float, str] | None = None
        for adapter_id, adapter in self._adapters.items():
            try:
                score = float(adapter.matches(schema))
            except Exception:  # noqa: BLE001 - un adaptateur tiers ne doit pas planter l'assistant
                continue
            if not 0 <= score <= 1 or score < minimum:
                continue
            if best is None or score > best[0]:
                best = (score, adapter_id)
        if best is None:
            return None
        score, adapter_id = best
        adapter = self._adapters[adapter_id]
        try:
            hints = tuple(h for h in adapter.field_hints(schema, columns) if h.name in schema.names())
            indicators = tuple(adapter.indicators(schema, columns))
        except Exception as error:  # noqa: BLE001
            return Suggestion(adapter_id, score, problems=(Issue(
                "adapter_failed", WARNING, tr("adaptateur « {0} » en échec : {1}").format(
                                               adapter_id,
                                               error), adapter_id),))
        return Suggestion(adapter_id, score, hints, indicators)


def apply_hints(table: TableProfile, suggestion: Suggestion) -> None:
    """Remplace les rôles proposés par ceux de l'adaptateur. Toujours « à confirmer »."""
    for hint in suggestion.hints:
        if hint.name in table.roles:
            reason = hint.reason or tr("suggéré par l'adaptateur {0}").format(suggestion.adapter_id)
            table.roles[hint.name] = RoleProposal(hint.role, "medium", (reason,))


default_registry = AdapterRegistry()
