"""Adaptateur factice : sert de modèle et de test de l'interface. Jamais enregistré par défaut."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from ..core.i18n import tr
from ..core.issues import ERROR, Issue
from ..core.model import Indicator, Role
from .base import FieldHint, LayerSchema


class DummyAdapter:
    id = "dummy"
    version = "0.1"

    def matches(self, schema: LayerSchema) -> float:
        return 1.0 if {"DUMMY_POP", "DUMMY_AREA"} <= schema.names() else 0.0

    def field_hints(self, schema: LayerSchema, columns=None) -> list[FieldHint]:
        return [FieldHint("DUMMY_POP", Role.COUNT, "habitants", tr("population (adaptateur factice)")),
                FieldHint("DUMMY_AREA", Role.MEASURE, "km²")]

    def indicators(self, schema: LayerSchema, columns=None) -> list[Indicator]:
        return [Indicator("dummy-density", tr("Densité"), "ratio", numerator="DUMMY_POP",
                          denominator="DUMMY_AREA", unit="hab./km²")]

    def validate(self, columns: Mapping[str, Sequence[object]]) -> list[Issue]:
        negative = sum(1 for v in columns.get("DUMMY_POP", ()) if isinstance(v, (int, float)) and v < 0)
        if not negative:
            return []
        return [Issue("negative_population", ERROR, tr("{0} population(s) négative(s)").format(
                                                        negative), "DUMMY_POP")]
