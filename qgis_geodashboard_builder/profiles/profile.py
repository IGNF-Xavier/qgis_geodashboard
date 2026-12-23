"""Profils de modèle de données : tout ce qui dépend de la structure des couches, hors du code.

Un profil est un fichier JSON. Le profil livré (`builtin/example-statistics.json`) est un exemple fictif
(`docs/profils.md`) ;
un fichier utilisateur de même identifiant le surcharge clé par clé, et un fichier d'un autre identifiant
déclare un autre modèle (dossier `<profil QGIS>/geodashboard/profiles/`). Une clé invalide est ignorée
avec un signalement, jamais une erreur. Sans QGIS.

Deux dispositions sont connues :
- `slots` : des emplacements numérotés (libellé, valeur, pourcentage, source…) répartis sur plusieurs champs.
  Les champs sont reconnus par un motif (`fieldPattern`, expression régulière avec les groupes `n` — numéro,
  facultatif — et `role` — jeton), ou à défaut construits à partir de `slotPrefix` et `slotSuffixes`.
  Les champs inconnus sont ignorés et l'ordre des champs dans la couche n'importe pas : seul le numéro compte.
- `columns` : chaque champ numérique est une statistique (`columns.include`, `exclude`, `percent`).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from ..core.i18n import colon, tr

PROFILES_DIR = Path(__file__).with_name("builtin")
DEFAULT_PATH = PROFILES_DIR / "example-statistics.json"
DEFAULT_ID = "example-statistics"
SUFFIX_KEYS = ("label", "count", "percent", "estimate", "source", "citation")
LAYOUTS = ("slots", "columns")


@dataclass(frozen=True)
class Pair:
    """Deux libellés qui se répondent (hommes / femmes) et forment une pyramide."""

    left: str = r"^(male|men)\s+(.*)$"
    right: str = r"^(female|women)\s+(.*)$"
    left_label: str = tr("Hommes")
    right_label: str = tr("Femmes")
    strip: str = r"\s*years?\s*old\s*$"


@dataclass(frozen=True)
class Themes:
    """Règles de rangement des statistiques d'une table nationale (proposition de dashboard)."""

    separator: str = ": "
    total_words: tuple[str, ...] = ("total",)
    dominant_share: float = 0.6
    min_group: int = 3
    max_groups: int = 4
    max_bars: int = 20
    pairs: tuple[Pair, ...] = (
        Pair(),
        Pair(left=r"^(homme|hommes)\s+(.*)$", right=r"^(femme|femmes)\s+(.*)$", strip=r"\s*ans\s*$"),
    )


@dataclass(frozen=True)
class Columns:
    """Disposition `columns` : quels champs sont des statistiques."""

    include: tuple[str, ...] = (r".*",)
    exclude: tuple[str, ...] = ()
    percent: tuple[str, ...] = (r"(?i)(_pct|_percent|_pourcent|%)$",)
    label: str = "alias"  # "alias" : libellé du champ, à défaut son nom ; "name" : son nom
    min_columns: int = 3


@dataclass(frozen=True)
class Registry:
    """Registre des sources : séries numérotées `<prefix>_<n>_<id>` / `<prefix>_<n>_<citation>` (le premier
    sans numéro) qui portent l'identifiant et la citation complète de chaque source de la couche."""

    prefix: str = "SRC"
    id: str = "ID"
    citation: str = "TEXT"

    def pattern(self) -> re.Pattern:
        return re.compile(
            rf"^{re.escape(self.prefix)}(?:_(?P<n>\d+))?_(?P<role>{re.escape(self.id)}|"
            rf"{re.escape(self.citation)})$"
        )


@dataclass(frozen=True)
class Profile:
    id: str = DEFAULT_ID
    description: str = ""
    source_name: str = tr("livraison de données")  # nom de la source principale (onglet Accueil)
    delivery_note: str = tr("Diffusion non établie : ne pas publier.")  # première note de l'onglet Sources
    layout: str = "slots"
    slot_prefix: str = "ITEM"
    suffixes: tuple[tuple[str, str], ...] = (
        ("label", "LBL"),
        ("count", "COUNT"),
        ("percent", "PERCENT"),
        ("estimate", "ESTIMATE"),
        ("source", "SRC_ID"),
        ("citation", "SRC_TEXT"),
    )
    field_pattern: str = ""  # motif complet des champs d'emplacement (groupes `n` et `role`)
    collection_field: str = "META_SERIES"
    min_slots: int = 5
    name_fields: tuple[str, ...] = ("AREA_NAME",)
    identifier_fields: tuple[str, ...] = ("OBJECTID",)
    metadata_fields: frozenset[str] = frozenset()
    metadata_prefixes: tuple[str, ...] = ("META_", "SRC_", "ITEM_")
    missing_numbers: tuple[float, ...] = (-999999.0, -32768.0)
    suggested_numbers: tuple[float, ...] = (-998.0, -999.0)
    also_missing: tuple[float, ...] = (-9999.0,)  # codes vus en pratique, absents du dictionnaire
    missing_texts: tuple[str, ...] = ("No data", "Not applicable")
    percent_max: float = 100.0
    max_fields: int = 58
    themes: Themes = field(default_factory=Themes)
    columns: Columns = field(default_factory=Columns)
    registry: Registry = field(default_factory=Registry)

    def suffix(self, key: str) -> str:
        return dict(self.suffixes)[key]

    def all_missing(self) -> frozenset[float]:
        return frozenset(self.missing_numbers) | frozenset(self.also_missing)

    def pattern(self) -> re.Pattern:
        """Motif des champs d'emplacement : celui du profil, sinon construit d'après préfixe et suffixes."""
        if self.field_pattern:
            return re.compile(self.field_pattern)
        tokens = sorted((s for _k, s in self.suffixes), key=len, reverse=True)
        alternatives = "|".join(re.escape(t) for t in tokens)
        return re.compile(rf"^{re.escape(self.slot_prefix)}(?:_(?P<n>\d+))?_(?P<role>{alternatives})$")

    def score(self, names) -> float:
        """Confiance de 0 à 1 que des champs relèvent de ce profil."""
        names = tuple(names)
        if self.layout == "columns":
            if len(columns_of(self, names)) < self.columns.min_columns:
                return 0.0
            # toujours en dessous d'un profil à emplacements : un motif « tout champ numérique » ne doit pas
            # l'emporter sur un modèle reconnu plus précisément
            return 0.5 if not self.collection_field or self.collection_field in names else 0.3
        found = slots_of(self, names)
        if not found:
            return 0.0
        strong = (not self.collection_field or self.collection_field in names) and len(
            found
        ) >= self.min_slots
        return 1.0 if strong else 0.6


@dataclass(frozen=True)
class Slot:
    order: int
    key: str  # identifiant stable de l'emplacement (nom du champ libellé sans son jeton)
    fields: tuple[tuple[str, str], ...]  # (rôle, nom du champ)

    def get(self, role: str) -> str | None:
        return dict(self.fields).get(role)


@lru_cache(maxsize=256)
def slots_of(profile: Profile, names: tuple[str, ...]) -> tuple[Slot, ...]:
    """Emplacements d'une couche, dans l'ordre des numéros ; seuls comptent ceux qui ont un libellé."""
    pattern = profile.pattern()
    roles = {token: role for role, token in profile.suffixes}
    grouped: dict[str, dict[str, str]] = {}
    for name in names:
        match = pattern.match(name)
        if not match:
            continue
        groups = match.groupdict()
        role = roles.get(groups.get("role") or "")
        if role is None:
            continue
        grouped.setdefault(groups.get("n") or "1", {})[role] = name
    slots = []
    token = profile.suffix("label")
    for number, fields in grouped.items():
        label = fields.get("label")
        if label is None or not (fields.get("count") or fields.get("percent")):
            continue
        key = label[: -len(token)].rstrip("_") if label.endswith(token) else label
        slots.append(Slot(int(number) if number.isdigit() else 0, key, tuple(sorted(fields.items()))))
    slots.sort(key=lambda s: (s.order, s.key))
    return tuple(s if s.order else Slot(position + 1, s.key, s.fields) for position, s in enumerate(slots))


@lru_cache(maxsize=256)
def columns_of(profile: Profile, names: tuple[str, ...]) -> tuple[str, ...]:
    """Champs de statistiques de la disposition `columns`."""
    rules = profile.columns
    include = [re.compile(p) for p in rules.include]
    own = (*profile.name_fields, *profile.identifier_fields, profile.collection_field)
    exclude = [re.compile(p) for p in (*rules.exclude, *(f"^{re.escape(n)}$" for n in own if n))]
    return tuple(
        n for n in names if any(r.search(n) for r in include) and not any(r.search(n) for r in exclude)
    )


def is_percent_column(profile: Profile, name: str) -> bool:
    return any(re.search(p, name) for p in profile.columns.percent)


# ---------------------------------------------------------------- lecture des fichiers


def _strings(value: object) -> tuple[str, ...] | None:
    ok = isinstance(value, list) and all(isinstance(v, str) and v for v in value)
    return tuple(value) if ok else None


def _numbers(value: object) -> tuple[float, ...] | None:
    ok = isinstance(value, list) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value
    )
    return tuple(float(v) for v in value) if ok else None


def _regexes(value: object) -> tuple[str, ...] | None:
    values = _strings(value)
    if values is None:
        return None
    try:
        for v in values:
            re.compile(v)
    except re.error:
        return None
    return values


def _read(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(tr("objet JSON attendu"))
    return data


def _pairs(value: object) -> tuple[Pair, ...] | None:
    if not isinstance(value, list):
        return None
    out = []
    for item in value:
        if not isinstance(item, dict) or _regexes([item.get("left"), item.get("right")]) is None:
            return None
        strip = str(item.get("strip", ""))
        try:
            re.compile(strip)
        except re.error:
            return None
        out.append(
            Pair(
                item["left"],
                item["right"],
                str(item.get("leftLabel", tr("Hommes"))),
                str(item.get("rightLabel", tr("Femmes"))),
                strip,
            )
        )
    return tuple(out)


def _int(minimum: int):
    return lambda v: v if isinstance(v, int) and not isinstance(v, bool) and v >= minimum else None


def _section(value: object, name: str, base, spec: dict, problems: list[str]):
    """Applique les clés valides d'une section (`themes`, `columns`) sur `base`."""
    if not isinstance(value, dict):
        return None
    values: dict = {}
    for key, item in value.items():
        if key not in spec:
            problems.append(tr("« {0}.{1} » inconnu, ignoré").format(name, key))
            continue
        target, convert = spec[key]
        converted = convert(item)
        if converted is None:
            problems.append(tr("« {0}.{1} » ignoré : valeur invalide").format(name, key))
        else:
            values[target] = converted
    return type(base)(**{**base.__dict__, **values})


THEME_KEYS = {
    "separator": ("separator", lambda v: v if isinstance(v, str) and v else None),
    "totalWords": ("total_words", _strings),
    "dominantShare": (
        "dominant_share",
        lambda v: (
            float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 1 else None
        ),
    ),
    "minGroup": ("min_group", _int(2)),
    "maxGroups": ("max_groups", _int(1)),
    "maxBars": ("max_bars", _int(3)),
    "pairs": ("pairs", _pairs),
}
REGISTRY_KEYS = {
    "prefix": ("prefix", lambda v: v if isinstance(v, str) and v else None),
    "id": ("id", lambda v: v if isinstance(v, str) and v else None),
    "citation": ("citation", lambda v: v if isinstance(v, str) and v else None),
}
COLUMN_KEYS = {
    "include": ("include", _regexes),
    "exclude": ("exclude", _regexes),
    "percent": ("percent", _regexes),
    "label": ("label", lambda v: v if v in ("alias", "name") else None),
    "minColumns": ("min_columns", _int(1)),
}


def build(data: dict, base: Profile | None = None) -> tuple[Profile, list[str]]:
    """Applique `data` sur `base`. Retourne le profil et les clés ignorées."""
    base = base or Profile()
    values: dict = {}
    problems: list[str] = []

    def take(key: str, name: str, convert) -> None:
        if key not in data:
            return
        converted = convert(data[key])
        if converted is None:
            problems.append(tr("« {0} » ignoré : valeur invalide").format(key))
        else:
            values[name] = converted

    def text(value):
        return value if isinstance(value, str) and value else None

    def percent(value):
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0
        return float(value) if ok else None

    def suffixes(value):
        ok = (
            isinstance(value, dict)
            and set(value) <= set(SUFFIX_KEYS)
            and all(isinstance(v, str) and v for v in value.values())
        )
        if not ok:
            return None
        merged = dict(base.suffixes) | value
        return tuple((k, merged[k]) for k in SUFFIX_KEYS)

    def field_pattern(value):
        if value == "":
            return ""
        try:
            compiled = re.compile(value) if isinstance(value, str) else None
        except re.error:
            return None
        return value if compiled is not None and "role" in compiled.groupindex else None

    take("id", "id", text)
    take("description", "description", lambda v: v if isinstance(v, str) else None)
    take("sourceName", "source_name", text)
    take("deliveryNote", "delivery_note", text)
    take("layout", "layout", lambda v: v if v in LAYOUTS else None)
    take("slotPrefix", "slot_prefix", text)
    take("slotSuffixes", "suffixes", suffixes)
    take("fieldPattern", "field_pattern", field_pattern)
    take("collectionField", "collection_field", lambda v: v if isinstance(v, str) else None)
    take("minSlots", "min_slots", _int(1))
    take("nameFields", "name_fields", _strings)
    take("identifierFields", "identifier_fields", _strings)
    take("metadataFields", "metadata_fields", lambda v: None if _strings(v) is None else frozenset(v))
    take("metadataPrefixes", "metadata_prefixes", _strings)
    take("missingNumbers", "missing_numbers", _numbers)
    take("suggestedNumbers", "suggested_numbers", _numbers)
    take("alsoMissing", "also_missing", _numbers)
    take("missingTexts", "missing_texts", _strings)
    take("percentMax", "percent_max", percent)
    take("maxFields", "max_fields", lambda v: v if _int(5)(v) and v <= 58 else None)
    for key, name, spec, current in (
        ("themes", "themes", THEME_KEYS, base.themes),
        ("columns", "columns", COLUMN_KEYS, base.columns),
        ("sources", "registry", REGISTRY_KEYS, base.registry),
    ):
        if key in data:
            section = _section(data[key], name, current, spec, problems)
            if section is None:
                problems.append(tr("« {0} » ignoré : objet attendu").format(key))
            else:
                values["registry" if key == "sources" else key] = section
    known = {
        "id",
        "description",
        "sourceName",
        "deliveryNote",
        "layout",
        "slotPrefix",
        "slotSuffixes",
        "fieldPattern",
        "collectionField",
        "minSlots",
        "nameFields",
        "identifierFields",
        "metadataFields",
        "metadataPrefixes",
        "missingNumbers",
        "suggestedNumbers",
        "alsoMissing",
        "missingTexts",
        "percentMax",
        "maxFields",
        "themes",
        "columns",
        "sources",
    }
    problems += [tr("« {0} » inconnu, ignoré").format(k) for k in sorted(set(data) - known)]
    return Profile(**{**base.__dict__, **values}), problems


def load_profile(user_path: Path | None = None) -> tuple[Profile, list[str]]:
    """Profil d'exemple livré, surchargé par le fichier utilisateur s'il existe. Ne lève jamais."""
    profile, problems = build(_read(DEFAULT_PATH))
    if user_path is not None and Path(user_path).is_file():
        try:
            profile, extra = build(_read(Path(user_path)), profile)
            problems += [f"{Path(user_path).name}{colon()}{p}" for p in extra]
        except (OSError, ValueError) as error:
            problems.append(tr("{0} illisible, profil livré utilisé ({1})").format(
                                Path(user_path).name,
                                error))
    return profile, problems


def load_profiles(
    user_dir: Path | None = None, legacy_user: Path | None = None, extra_files: Iterable[Path] = ()
) -> tuple[dict[str, Profile], list[str]]:
    """Tous les profils : ceux qui sont livrés, puis ceux du dossier utilisateur.

    Un fichier utilisateur dont l'identifiant est celui d'un profil livré le surcharge ; un autre
    identifiant déclare un nouveau modèle. `legacy_user` : ancien fichier de surcharge du profil d'exemple."""
    profiles: dict[str, Profile] = {}
    problems: list[str] = []
    for path in sorted(PROFILES_DIR.glob("*.json")):
        try:
            profile, extra = build(_read(path))
        except (OSError, ValueError) as error:
            problems.append(tr("{0} illisible ({1})").format(path.name, error))
            continue
        profiles[profile.id] = profile
        problems += [f"{path.name}{colon()}{p}" for p in extra]
    if legacy_user is not None and Path(legacy_user).is_file():
        try:
            profiles[DEFAULT_ID], extra = build(_read(Path(legacy_user)), profiles[DEFAULT_ID])
            problems += [f"{Path(legacy_user).name}{colon()}{p}" for p in extra]
        except (OSError, ValueError) as error:
            problems.append(tr("{0} illisible, profil livré utilisé ({1})").format(
                                Path(legacy_user).name,
                                error))
    files = sorted(Path(user_dir).glob("*.json")) if user_dir is not None and Path(user_dir).is_dir() else []
    if files or extra_files:
        for path in [*files, *extra_files]:          # ensuite, les règles des profils nommés
            try:
                data = _read(path)
                identifier = data["id"] if isinstance(data.get("id"), str) and data["id"] else path.stem
                profile, extra = build({**data, "id": identifier}, profiles.get(identifier))
            except (OSError, ValueError) as error:
                problems.append(tr("{0} illisible ({1})").format(path.name, error))
                continue
            profiles[profile.id] = profile
            problems += [f"{path.name}{colon()}{p}" for p in extra]
    return profiles, problems


def best_profile(profiles: dict[str, Profile], names) -> tuple[Profile | None, float]:
    """Profil qui reconnaît le mieux ces champs (à égalité, celui qui est livré en premier)."""
    best, top = None, 0.0
    for profile in profiles.values():
        value = profile.score(names)
        if value > top:
            best, top = profile, value
    return best, top
