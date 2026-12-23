"""Adaptateur piloté par un profil, pour les couches statistiques « à emplacements » ou « en colonnes ».

Structure type (profil d'exemple `example-statistics`) : jusqu'à trente
« emplacements » `ITEM`, `ITEM_2` … `_30`, chacun avec
- `_LBL` : description de la statistique, identique sur toutes les lignes (« Male 00-09 years old ») ;
- `_COUNT` : valeur (statisticCountValue) ;
- `_PERCENT` : pourcentage (statisticPercentageValue) ;
- `_ESTIMATE`, `_SRC_ID` : valeur estimée (texte) et identifiant de source.

Tout ce qui dépend du modèle (préfixes, suffixes, champs de métadonnées, codes de valeur
manquante, textes « No data ») vient du profil `Profile` : modifiable sans toucher
au code. Les codes manquants officiels (-999999, -32768) sont fournis à l'assistant via
`missing_spec`, qui les propose avant la lecture des profils. L'adaptateur ne fait que proposer ;
tout reste « à confirmer ». L'unité `META_UNIT` est ignorée : elle vaut « person » même pour des taux.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from ..adapters.base import FieldHint, LayerSchema, MissingSpec
from ..core.i18n import tr
from ..core.issues import INFO, WARNING, Issue
from ..core.model import Indicator, Role
from .profile import Profile, columns_of, is_percent_column, load_profile, slots_of


def _numbers(values: Sequence[object] | None) -> list[float]:
    return [
        float(v)
        for v in (values or ())
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    ]


class ProfileAdapter:
    """Un adaptateur par profil : le même code lit n'importe quel modèle décrit par un fichier de profil."""

    version = "0.3"

    def __init__(self, profile: Profile | None = None) -> None:
        self.profile = profile if profile is not None else load_profile()[0]
        self.id = self.profile.id

    def matches(self, schema: LayerSchema) -> float:
        return self.profile.score(schema.names())

    def missing_spec(self, schema: LayerSchema) -> MissingSpec:
        return MissingSpec(
            self.profile.missing_numbers, self.profile.suggested_numbers, self.profile.missing_texts
        )

    def _slots(self, names):
        return slots_of(self.profile, tuple(sorted(names)))

    def label_of(self, slot, columns: Mapping[str, Sequence[object]] | None) -> str:
        skipped = {t.strip().lower() for t in self.profile.missing_texts}
        for value in (columns or {}).get(slot.get("label"), ()):
            if isinstance(value, str) and value.strip() and value.strip().lower() not in skipped:
                return value.strip()
        return ""

    def _value_fields(self, names) -> set[str]:
        if self.profile.layout == "columns":
            return set(columns_of(self.profile, tuple(sorted(names))))
        return {f for slot in self._slots(names) for role, f in slot.fields if role in ("count", "percent")}

    def _is_metadata(self, name: str, value_fields: set[str]) -> bool:
        p = self.profile
        return name in p.metadata_fields or (
            name.startswith(p.metadata_prefixes) and name not in value_fields
        )

    def field_hints(
        self, schema: LayerSchema, columns: Mapping[str, Sequence[object]] | None = None
    ) -> list[FieldHint]:
        p = self.profile
        hints: list[FieldHint] = []
        names = schema.names()
        for name in p.name_fields:
            if name in names:
                hints.append(FieldHint(name, Role.NAME, None, tr("nom de l'entité"), tr("Entité")))
        for name in p.identifier_fields:
            if name in names:
                hints.append(FieldHint(name, Role.IDENTIFIER, None, tr("identifiant de ligne")))
        listed = {h.name for h in hints}
        value_fields = self._value_fields(names)
        for name in sorted(names - listed):
            if self._is_metadata(name, value_fields):
                hints.append(FieldHint(name, Role.UNKNOWN, None, tr("métadonnée, non cartographiée")))
        if columns is None:
            return hints
        by_name = {h.name: i for i, h in enumerate(hints)}

        def put(hint: FieldHint) -> None:
            if hint.name in by_name:
                hints[by_name[hint.name]] = hint
            else:
                by_name[hint.name] = len(hints)
                hints.append(hint)

        if p.layout == "columns":
            for name in columns_of(p, tuple(sorted(names))):
                rate = is_percent_column(p, name)
                if _numbers(columns.get(name)):
                    put(
                        FieldHint(
                            name,
                            Role.RATE if rate else Role.COUNT,
                            None,
                            tr("pourcentage supposé") if rate else tr("effectif supposé"),
                            name,
                        )
                    )
                else:
                    put(FieldHint(name, Role.UNKNOWN, None, tr("colonne sans donnée"), name))
            return hints
        for slot in self._slots(names):
            label = self.label_of(slot, columns)
            for key, role, caption, why in (
                ("count", Role.COUNT, "{}", tr("valeur de l'emplacement « {} » (effectif supposé)")),
                ("percent", Role.RATE, "{} (%)", tr("pourcentage supposé de l'emplacement « {} »")),
            ):
                name = slot.get(key)
                if not name:
                    continue
                usable = label and _numbers(columns.get(name))
                put(
                    FieldHint(name, role, None, why.format(label), caption.format(label))
                    if usable
                    else FieldHint(name, Role.UNKNOWN, None, tr(
                                        "emplacement sans libellé ou sans donnée"), label)
                )
        return hints

    def indicators(
        self, schema: LayerSchema, columns: Mapping[str, Sequence[object]] | None = None
    ) -> list[Indicator]:
        """Un total par statistique documentée ayant des valeurs ; jamais de moyenne de taux."""
        if columns is None:
            return []
        if self.profile.layout == "columns":
            return [
                Indicator(f"{self.id}-{n.lower()}", tr("{0} (total)").format(n), "sum", field=n)
                for n in columns_of(self.profile, tuple(sorted(schema.names())))[:8]
                if not is_percent_column(self.profile, n) and _numbers(columns.get(n))
            ]
        result = []
        for slot in self._slots(schema.names()):
            label, field = self.label_of(slot, columns), slot.get("count")
            if label and field and _numbers(columns.get(field)):
                result.append(Indicator(f"stat-{slot.key.lower()}", tr("{0} (total)").format(label),
                                        "sum", field=field))
        return result

    def validate(self, columns: Mapping[str, Sequence[object]]) -> list[Issue]:
        p = self.profile
        issues = []
        names = set(columns)
        if p.layout == "columns":
            percent_fields = [n for n in columns_of(p, tuple(sorted(names))) if is_percent_column(p, n)]
            slots = []
        else:
            slots = self._slots(names)
            percent_fields = [s.get("percent") for s in slots if s.get("percent")]
        for name in percent_fields:
            out = [v for v in _numbers(columns.get(name)) if v < 0 or v > p.percent_max]
            if out:
                issues.append(
                    Issue(
                        "percent_out_of_range",
                        WARNING,
                        tr("{0} pourcentage(s) hors de 0 à {1:g}").format(len(out), p.percent_max),
                        name,
                    )
                )
        for slot in slots:
            described = self.label_of(slot, columns)
            has_values = any(
                _numbers(columns.get(slot.get(role))) for role in ("count", "percent") if slot.get(role)
            )
            if described and not has_values:
                issues.append(
                    Issue("empty_slot", INFO, tr("« {0} » : décrit mais sans aucune valeur").format(
                                                  described), slot.key)
                )
        return issues


class ProfileAdapter(ProfileAdapter):
    """Adaptateur du profil d'exemple (le profil par défaut)."""
