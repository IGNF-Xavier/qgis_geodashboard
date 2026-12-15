"""Recommandations cartographiques explicables, à partir du rôle d'une variable.

Chaque recommandation dit pourquoi, avec quelles variables, quelles limites, quelles
alternatives et quelles transformations. L'utilisateur garde le dernier mot : une
recommandation « déconseillée » ou « impossible » reste consultable, jamais imposée.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .model import RECOMMENDED_TEMPLATES, Geometry, Role
from .profiler import ColumnProfile

RECOMMENDED = "recommended"
POSSIBLE = "possible"
DISCOURAGED = "discouraged"
IMPOSSIBLE = "impossible"
_RANK = {RECOMMENDED: 0, POSSIBLE: 1, DISCOURAGED: 2, IMPOSSIBLE: 3}

SEQUENTIAL = "sequential"
DIVERGING = "diverging"
QUALITATIVE = "qualitative"


@dataclass(frozen=True)
class RuleConfig:
    """Seuils des règles, modifiables."""

    max_categories: int = 12
    null_warning_share: float = 0.2
    outlier_warning_share: float = 0.02
    few_distinct_values: int = 5
    min_entities: int = 3          # en dessous, une carte n'a rien à comparer
    max_entities: int = 10_000     # au-delà, performances non mesurées (prototype P1)
    max_vertices: int = 500_000    # sommets exportés, après simplification


@dataclass(frozen=True)
class Recommendation:
    template: str
    verdict: str
    why: str
    variables: tuple[str, ...] = ()
    limits: tuple[str, ...] = ()
    alternatives: tuple[str, ...] = ()
    transformations: tuple[str, ...] = ()
    palette_kind: str | None = None


DEFAULT_RULES = RuleConfig()


def recommend(profile: ColumnProfile, role: Role, geometry: Geometry,
              config: RuleConfig = DEFAULT_RULES, *,
              denominator: str | None = None) -> list[Recommendation]:
    """Les trois templates du MVP, du plus au moins pertinent."""
    context = _Context(profile, role, geometry, config, denominator)
    result = [getattr(context, f"_{template}")() for template in RECOMMENDED_TEMPLATES]
    if 0 < profile.count < config.min_entities:
        result = [_few_entities(r, profile.count) for r in result]
    return sorted(result, key=lambda r: (_RANK[r.verdict], RECOMMENDED_TEMPLATES.index(r.template)))


def _few_entities(rec: Recommendation, count: int) -> Recommendation:
    """Avec 1 ou 2 entités, aucune carte ne compare quoi que ce soit : déconseillée, jamais interdite."""
    if rec.verdict == IMPOSSIBLE:
        return rec
    note = f"{count} entité(s) seulement : une carte n'a rien à comparer, un tableau suffit"
    return replace(rec, verdict=DISCOURAGED, why=f"{note}. {rec.why}")


class _Context:
    def __init__(self, profile: ColumnProfile, role: Role, geometry: Geometry,
                 config: RuleConfig, denominator: str | None) -> None:
        self.p, self.role, self.geometry = profile, role, geometry
        self.config, self.denominator = config, denominator
        self.variables = (profile.name,)

    # ---- éléments communs

    def _no(self, template: str, why: str, *alternatives: str) -> Recommendation:
        return Recommendation(template, IMPOSSIBLE, why, self.variables, (),
                              tuple(a for a in alternatives if a))

    def _blocked(self, template: str) -> Recommendation | None:
        """Raisons qui rendent une carte impossible quel que soit le rôle."""
        if self.geometry is Geometry.LINE:
            return self._no(template, "les couches de lignes sont hors du périmètre du MVP")
        if self.p.non_null == 0:
            return self._no(template, "aucune valeur renseignée")
        return None

    def _data_limits(self) -> list[str]:
        limits = []
        if self.p.null_share > self.config.null_warning_share:
            limits.append(f"{self.p.null_share:.0%} de valeurs manquantes, affichées « sans donnée »")
        elif self.p.nulls:
            limits.append(f"{self.p.nulls} valeur(s) manquante(s), affichées « sans donnée »")
        if self.p.non_null and self.p.outliers / self.p.non_null > self.config.outlier_warning_share:
            limits.append("valeurs extrêmes : préférer quantiles ou seuils saisis aux intervalles égaux")
        if 1 < self.p.distinct < self.config.few_distinct_values:
            limits.append(f"seulement {self.p.distinct} valeurs distinctes : des classes resteront vides")
        return limits

    def _numeric_palette(self) -> str:
        crosses_zero = (self.p.minimum is not None and self.p.maximum is not None
                        and self.p.minimum < 0 < self.p.maximum)
        return DIVERGING if crosses_zero else SEQUENTIAL

    def _constant(self) -> bool:
        return self.p.minimum is not None and self.p.minimum == self.p.maximum

    # ---- templates

    def _choropleth(self) -> Recommendation:
        template = "choropleth"
        if blocked := self._blocked(template):
            return blocked
        if self.role in (Role.NOMINAL,):
            return self._no(template, "variable nominale : une palette continue suggérerait un ordre",
                            "categorical")
        if self.role not in (Role.COUNT, Role.RATE, Role.MEASURE):
            return self._no(template, self._not_statistical(), "")
        if self.geometry is not Geometry.POLYGON:
            return self._no(template, "une carte choroplèthe colore des surfaces",
                            "proportional_symbols")
        if self._constant():
            return self._no(template, "valeur constante : toutes les surfaces auraient la même couleur")
        limits = self._data_limits()
        if self.role is Role.COUNT:
            return Recommendation(
                template, DISCOURAGED,
                "un effectif brut dépend de la taille des unités : les grandes surfaces dominent",
                self.variables, tuple(limits), ("proportional_symbols",),
                ("diviser par la superficie ou par la population", "classer sur le taux obtenu"),
                self._numeric_palette())
        if self.role is Role.RATE:
            if self.denominator is None:
                limits.append("dénominateur non renseigné : un taux sur de petits effectifs est instable")
            return Recommendation(
                template, RECOMMENDED,
                "un taux est comparable d'une unité à l'autre, la couleur est adaptée",
                self.variables + ((self.denominator,) if self.denominator else ()),
                tuple(limits), ("proportional_symbols",), (), self._numeric_palette())
        limits.append("si ce champ est un total et non une moyenne, préférer les symboles proportionnels")
        return Recommendation(
            template, RECOMMENDED, "mesure continue rapportée à chaque unité",
            self.variables, tuple(limits), ("proportional_symbols",), (), self._numeric_palette())

    def _proportional_symbols(self) -> Recommendation:
        template = "proportional_symbols"
        if blocked := self._blocked(template):
            return blocked
        if self.role not in (Role.COUNT, Role.RATE, Role.MEASURE):
            reason = ("variable nominale : une taille n'a pas de sens" if self.role is Role.NOMINAL
                      else self._not_statistical())
            return self._no(template, reason, "categorical" if self.role is Role.NOMINAL else "")
        if self.p.minimum is not None and self.p.minimum < 0:
            return self._no(template, "une taille proportionnelle exige des valeurs positives ou nulles",
                            "choropleth")
        if self._constant():
            return self._no(template, "valeur constante : tous les symboles auraient la même taille")
        limits = self._data_limits()
        if self.geometry is Geometry.POLYGON:
            limits.append("les symboles sont placés au centre de chaque surface")
        if self.role is Role.COUNT:
            return Recommendation(
                template, RECOMMENDED,
                "un effectif s'additionne : la taille du symbole en rend bien le volume",
                self.variables, tuple(limits), ("choropleth",), ("diviser par la superficie "
                                                                  "pour obtenir une densité",))
        if self.role is Role.RATE and self.geometry is Geometry.POLYGON:
            return Recommendation(
                template, DISCOURAGED,
                "un taux ne s'additionne pas : la taille suggérerait un volume",
                self.variables, tuple(limits), ("choropleth",))
        verdict = RECOMMENDED if self.geometry is Geometry.POINT else POSSIBLE
        return Recommendation(
            template, verdict, "la taille du symbole représente la valeur",
            self.variables, tuple(limits), ("choropleth",))

    def _categorical(self) -> Recommendation:
        template = "categorical"
        if blocked := self._blocked(template):
            return blocked
        if self.role in (Role.COUNT, Role.RATE, Role.MEASURE):
            return self._no(template, "variable numérique : une carte par catégories la découperait "
                            "arbitrairement", "choropleth")
        if self.role is Role.CODE and self.p.distinct <= self.config.max_categories:
            return Recommendation(template, POSSIBLE, "code à peu de modalités, à confirmer",
                                  self.variables, tuple(self._data_limits()), (), (), QUALITATIVE)
        if self.role is not Role.NOMINAL:
            return self._no(template, self._not_statistical() if self.role is not Role.CODE
                            else "code à trop de modalités pour des couleurs distinctes")
        limits = self._data_limits()
        if self.p.distinct <= self.config.max_categories:
            return Recommendation(
                template, RECOMMENDED, f"{self.p.distinct} modalités distinguables par la couleur",
                self.variables, tuple(limits), (), (), QUALITATIVE)
        limits.append(f"{self.p.distinct} modalités : au-delà de {self.config.max_categories}, "
                      "les couleurs deviennent indiscernables")
        return Recommendation(
            template, POSSIBLE, "variable nominale à nombreuses modalités", self.variables,
            tuple(limits), (), ("regrouper les modalités rares dans « autres »",), QUALITATIVE)

    def _not_statistical(self) -> str:
        reasons = {
            Role.IDENTIFIER: "un identifiant n'est pas une variable statistique",
            Role.CODE: "un code n'est pas une mesure",
            Role.NAME: "un libellé n'est pas une variable statistique",
            Role.TEMPORAL: "les cartes temporelles ne font pas partie du MVP",
            Role.UNKNOWN: "rôle du champ à confirmer avant toute carte",
        }
        return reasons.get(self.role, "rôle non pris en charge")
