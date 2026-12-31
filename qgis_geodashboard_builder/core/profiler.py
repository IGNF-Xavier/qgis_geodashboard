"""Profilage de colonnes : type, distribution, rôle proposé, diagnostic de qualité.

Le profileur ne reçoit que des valeurs Python. Il ne devine jamais une unité et ne
décide jamais seul : tout rôle incertain est marqué « à confirmer ».
"""

from __future__ import annotations

import math
import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from .i18n import tr
from .issues import ERROR, INFO, WARNING, Issue
from .model import Role


class Kind(str, Enum):
    NUMERIC = "numeric"
    TEXT = "text"
    DATE = "date"
    BOOLEAN = "boolean"
    EMPTY = "empty"


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    kind: Kind
    count: int                      # lignes, valeurs manquantes comprises
    nulls: int
    distinct: int
    minimum: float | None = None
    maximum: float | None = None
    q1: float | None = None
    median: float | None = None
    q3: float | None = None
    outliers: int = 0
    all_integers: bool = False
    sequential: bool = False        # entiers distincts formant une suite continue
    leading_zero_codes: bool = False
    mixed_types: bool = False
    non_finite: int = 0
    top_values: tuple[tuple[object, int], ...] = ()

    @property
    def non_null(self) -> int:
        return self.count - self.nulls

    @property
    def null_share(self) -> float:
        return self.nulls / self.count if self.count else 0.0


@dataclass(frozen=True)
class RoleProposal:
    role: Role
    confidence: str                 # "high", "medium", "low"
    reasons: tuple[str, ...] = ()

    @property
    def needs_confirmation(self) -> bool:
        return self.confidence != "high" or self.role is Role.UNKNOWN


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")

# Mots reconnus dans les noms et les alias de champs, sans accents : français et anglais, puis espagnol,
# portugais et allemand. Ils proposent un rôle, que l'utilisateur confirme. « nombre » : un effectif en
# français (champ numérique), un nom en espagnol (champ texte) ; le type du champ tranche.
_ID_HINTS = {"id", "fid", "gid", "oid", "objectid", "uuid", "pk", "identifiant",
             "identificador", "kennung"}
_CODE_HINTS = {"code", "cod", "insee", "iso", "siren", "siret",
               "codigo", "schlussel", "schluessel", "kennziffer", "ags", "plz"}
_NAME_HINTS = {"nom", "name", "libelle", "lib", "label", "intitule", "title",
               "nombre", "denominacion", "etiqueta", "titulo",             # espagnol
               "nome", "designacao",                                       # portugais
               "bezeichnung", "titel"}                                     # allemand
_RATE_HINTS = {"taux", "pct", "pourcent", "pourcentage", "part", "ratio", "densite", "density",
               "rate", "percent",
               "tasa", "porcentaje", "densidad", "proporcion",
               "taxa", "percentagem", "percentual", "densidade", "proporcao",
               "quote", "anteil", "prozent", "dichte"}
_COUNT_HINTS = {"pop", "population", "nb", "nbre", "nombre", "effectif", "count", "total",
                "habitants", "hab", "menages", "households",
                "poblacion", "habitantes", "cantidad", "hogares",
                "populacao", "quantidade", "domicilios",
                "einwohner", "einwohnerzahl", "anzahl", "bevolkerung", "bevoelkerung", "haushalte"}


def _tokens(name: str) -> set[str]:
    # « CODE_COM », « codeCom », « nom-commune » -> {"code", "com"}, {"code", "com"}, ...
    # « Densité », « Ménages » : sans les accents, sinon le mot est coupé et plus reconnu
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", plain)
    return {t for t in re.split(r"[^a-z0-9]+", spaced.lower()) if t}


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def profile_column(name: str, values: Sequence[object]) -> ColumnProfile:
    """Décrit une colonne. Une chaîne vide ou NaN compte comme valeur manquante."""
    present = [v for v in values if not _is_missing(v)]
    count, nulls = len(values), len(values) - len(present)
    if not present:
        return ColumnProfile(name, Kind.EMPTY, count, nulls, 0)

    non_finite = sum(1 for v in present if isinstance(v, float) and math.isinf(v))
    if non_finite:
        present = [v for v in present if not (isinstance(v, float) and math.isinf(v))]

    kinds = {_kind_of(v) for v in present}
    mixed = len(kinds) > 1
    if mixed:
        kind = Kind.TEXT
    elif not kinds:
        return ColumnProfile(name, Kind.EMPTY, count, nulls + non_finite, 0, non_finite=non_finite)
    else:
        kind = next(iter(kinds))
    if kind is Kind.TEXT and not mixed and all(_ISO_DATE.match(str(v).strip()) for v in present):
        kind = Kind.DATE

    distinct_values = set(map(_hashable, present))
    top: tuple[tuple[object, int], ...] = ()
    if kind in (Kind.TEXT, Kind.BOOLEAN):
        top = tuple(Counter(map(_hashable, present)).most_common(5))

    leading_zero = False
    if kind is Kind.TEXT:
        digits = [str(v) for v in present if str(v).isdigit()]
        leading_zero = bool(digits) and len(digits) >= len(present) * 0.5 and any(
            len(d) > 1 and d.startswith("0") for d in digits)

    stats: dict = {}
    all_integers = sequential = False
    if kind is Kind.NUMERIC and not mixed:
        numbers = sorted(float(v) for v in present)
        stats = {"minimum": numbers[0], "maximum": numbers[-1]}
        all_integers = all(n.is_integer() for n in numbers)
        if len(numbers) >= 2:
            q1, median, q3 = statistics.quantiles(numbers, n=4, method="inclusive")
            stats.update(q1=q1, median=median, q3=q3)
            spread = q3 - q1
            if spread > 0:
                low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
                stats["outliers"] = sum(1 for n in numbers if n < low or n > high)
        else:
            stats.update(q1=numbers[0], median=numbers[0], q3=numbers[0])
        sequential = (all_integers and len(distinct_values) == len(numbers)
                      and numbers[-1] - numbers[0] + 1 == len(numbers))

    return ColumnProfile(
        name=name, kind=kind, count=count, nulls=nulls + non_finite,
        distinct=len(distinct_values), all_integers=all_integers, sequential=sequential,
        leading_zero_codes=leading_zero, mixed_types=mixed, non_finite=non_finite,
        top_values=top, **stats)


def _kind_of(value: object) -> Kind:
    if isinstance(value, bool):
        return Kind.BOOLEAN
    if _is_number(value):
        return Kind.NUMERIC
    if isinstance(value, (date, datetime)):
        return Kind.DATE
    return Kind.TEXT


def _hashable(value: object) -> object:
    return value if isinstance(value, (str, int, float, bool, date, datetime)) else str(value)


# --------------------------------------------------------------------- rôles


def names_a_key(name: str) -> bool:
    """Le nom évoque un identifiant ou un code : un nombre qu'on ne totalise pas."""
    return bool(_tokens(name) & (_ID_HINTS | _CODE_HINTS))


def propose_role(profile: ColumnProfile, label: str = "") -> RoleProposal:
    """Propose un rôle avec ses raisons. Jamais d'unité, jamais de certitude abusive. `label` : l'alias
    du champ dans QGIS, lu comme le nom (un champ « V1 » intitulé « Population » est un effectif)."""
    tokens = _tokens(profile.name) | _tokens(label)
    has_id, has_code = bool(tokens & _ID_HINTS), bool(tokens & _CODE_HINTS)
    has_name, has_rate = bool(tokens & _NAME_HINTS), bool(tokens & _RATE_HINTS)
    has_count = bool(tokens & _COUNT_HINTS)

    if profile.kind is Kind.EMPTY:
        return RoleProposal(Role.UNKNOWN, "low", (tr("toutes les valeurs sont manquantes"),))
    if profile.kind is Kind.DATE:
        return RoleProposal(Role.TEMPORAL, "high", (tr("dates reconnues"),))
    if profile.kind is Kind.BOOLEAN:
        return RoleProposal(Role.NOMINAL, "high", (tr("valeurs vrai / faux"),))
    if profile.kind is Kind.NUMERIC:
        return _numeric_role(profile, has_id, has_code, has_rate, has_count)
    return _text_role(profile, has_id, has_code, has_name)


def _numeric_role(p: ColumnProfile, has_id: bool, has_code: bool, has_rate: bool,
                  has_count: bool) -> RoleProposal:
    if has_id:
        return RoleProposal(Role.IDENTIFIER, "high" if p.all_integers else "medium",
                            (tr("le nom évoque un identifiant"),))
    if has_code:
        return RoleProposal(Role.CODE, "high", (tr("le nom évoque un code"),))
    distinct_ints = p.all_integers and p.distinct == p.non_null
    if distinct_ints and p.sequential and not has_count:
        return RoleProposal(Role.IDENTIFIER, "medium",
                            (tr("entiers distincts formant une suite continue"),))
    if has_rate:
        return RoleProposal(Role.RATE, "medium", (
            tr("le nom évoque un taux, une part ou une densité"), tr("unité à renseigner")))
    if has_count and p.all_integers and (p.minimum or 0) >= 0:
        return RoleProposal(Role.COUNT, "medium", (
            tr("le nom évoque un effectif"), tr("entiers positifs ou nuls")))
    if distinct_ints and p.non_null > 1:
        return RoleProposal(Role.UNKNOWN, "low", (
            tr("entiers tous distincts : identifiant ou effectif ?"),))
    if p.all_integers and p.distinct <= 7 and p.non_null >= 10 * p.distinct:
        return RoleProposal(Role.NOMINAL, "low", (
            tr("peu de valeurs entières répétées : catégories codées ?"),))
    if p.all_integers:
        return RoleProposal(Role.MEASURE, "low", (tr("entiers sans indice sur leur nature"),))
    return RoleProposal(Role.MEASURE, "medium", (tr("valeurs décimales continues"),))


def _text_role(p: ColumnProfile, has_id: bool, has_code: bool, has_name: bool) -> RoleProposal:
    share = p.distinct / p.non_null if p.non_null else 0.0
    if p.leading_zero_codes:
        return RoleProposal(Role.CODE, "high", (tr("chiffres avec zéros initiaux : code, pas nombre"),))
    if has_code:
        return RoleProposal(Role.CODE, "high", (tr("le nom évoque un code"),))
    if has_id:
        return RoleProposal(Role.IDENTIFIER, "high", (tr("le nom évoque un identifiant"),))
    if has_name:
        return RoleProposal(Role.NAME, "high" if share >= 0.9 else "medium",
                            (tr("le nom évoque un libellé"),))
    if p.distinct <= 20 and share <= 0.5:
        return RoleProposal(Role.NOMINAL, "high", (tr("{0} modalités répétées").format(p.distinct),))
    if share >= 0.9:
        return RoleProposal(Role.NAME, "low", (tr("texte presque unique : nom ou identifiant ?"),))
    return RoleProposal(Role.NOMINAL, "low", (tr("{0} modalités nombreuses").format(p.distinct),))


# ----------------------------------------------------------------- diagnostic


@dataclass(frozen=True)
class DiagnosticConfig:
    null_warning_share: float = 0.2
    outlier_info_share: float = 0.0


DEFAULT_DIAGNOSTICS = DiagnosticConfig()


def diagnose(profile: ColumnProfile, role: Role | None = None,
             config: DiagnosticConfig = DEFAULT_DIAGNOSTICS) -> list[Issue]:
    """Contrôles de qualité d'une colonne. Ne modifie rien."""
    name, issues = profile.name, []

    def add(code: str, severity: str, message: str) -> None:
        issues.append(Issue(code, severity, message, name))

    if profile.kind is Kind.EMPTY:
        add("all_missing", ERROR, tr("toutes les valeurs sont manquantes"))
        return issues
    if profile.null_share > config.null_warning_share:
        add("many_missing", WARNING,
            tr("{0:.0%} de valeurs manquantes ({1} sur {2})").format(
                profile.null_share,
                profile.nulls,
                profile.count))
    elif profile.nulls:
        add("some_missing", INFO, tr("{0} valeur(s) manquante(s)").format(profile.nulls))
    if profile.mixed_types:
        add("mixed_types", WARNING, tr("types de valeurs mélangés : traité comme du texte"))
    if profile.non_finite:
        add("non_finite", WARNING, tr("{0} valeur(s) infinie(s), traitées comme manquantes").format(
                                       profile.non_finite))
    if profile.distinct == 1 and profile.non_null > 1:
        add("constant", INFO, tr("colonne constante"))
    if role is Role.IDENTIFIER and profile.distinct < profile.non_null:
        add("duplicate_identifier", ERROR,
            tr("{0} doublon(s) dans un identifiant").format(profile.non_null - profile.distinct))
    if role is Role.COUNT and profile.minimum is not None and profile.minimum < 0:
        add("negative_count", WARNING, tr("valeurs négatives dans un effectif"))
    if role is Role.RATE and profile.minimum is not None and profile.minimum < 0:
        add("negative_rate", WARNING, tr("valeurs négatives dans un taux"))
    if profile.outliers and profile.non_null and (
            profile.outliers / profile.non_null > config.outlier_info_share):
        add("outliers", INFO, tr("{0} valeur(s) extrême(s) (règle de l'écart interquartile)").format(
                                  profile.outliers))
    return issues


@dataclass
class TableProfile:
    columns: list[ColumnProfile] = field(default_factory=list)
    roles: dict[str, RoleProposal] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)


def profile_table(columns: dict[str, Sequence[object]],
                  confirmed_roles: dict[str, Role] | None = None,
                  labels: dict[str, str] | None = None) -> TableProfile:
    """Profil de toutes les colonnes. Un rôle confirmé par l'utilisateur prime."""
    result, confirmed = TableProfile(), confirmed_roles or {}
    for name, values in columns.items():
        column = profile_column(name, values)
        proposal = propose_role(column, (labels or {}).get(name, ""))
        role = confirmed.get(name, proposal.role)
        result.columns.append(column)
        result.roles[name] = (RoleProposal(role, "high", (tr("confirmé par l'utilisateur"),))
                              if name in confirmed else proposal)
        result.issues.extend(diagnose(column, role))
    return result
