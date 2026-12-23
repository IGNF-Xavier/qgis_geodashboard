"""Nettoyage des données lues : valeurs manquantes codées, nombres en texte, libellés camelCase.

Rien n'est appliqué sans trace : l'analyse propose, l'utilisateur confirme, le choix est
enregistré dans le dashboard et rejoué à l'export. La couche source n'est jamais modifiée.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .hierarchy import normal_code
from .i18n import tr

MISSING_MARKERS = {"-", "–", "—", "n/a", "na", "..", "...", "…", "x", "nd", "n.d."}
_NUMBER = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")
_AMBIGUOUS = re.compile(r"^[+-]?\d{1,3},\d{3}$")          # 1,234 : millier ou décimale ?
_LEADING_ZERO = re.compile(r"^[+-]?0\d")                   # 007 : un code, pas un nombre
_SPACES = dict.fromkeys(map(ord, "   "), None)
KNOWN_MISSING_TEXTS = ("noinformation", "notapplicable", "n/a", "#n/a")   # clés normalisées, cochées d'office
_IDENTIFIER = re.compile(r"^[a-z][A-Za-z0-9]*$")                 # manufacturingProcessing, intact
_HUMP = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
HUMANIZE_MAX_DISTINCT = 50                                 # au-delà : noms ou codes, pas des modalités
SAFE_DEFAULT_DIGITS = 5                                    # 99999 et plus : activé par défaut


@dataclass(frozen=True)
class Cleaning:
    """Choix de nettoyage, enregistrés dans le dashboard."""

    missing_values: tuple[float, ...] = ()
    numeric_text: tuple[str, ...] = ()
    missing_texts: tuple[str, ...] = ()
    humanize: tuple[str, ...] = ()
    value_labels: Mapping[str, Mapping[str, str]] = field(default_factory=dict)   # champ -> code -> libellé

    def is_empty(self) -> bool:
        return not (self.missing_values or self.numeric_text or self.missing_texts or self.humanize
                    or self.value_labels)


@dataclass(frozen=True)
class SentinelFinding:
    code: float
    count: int
    columns: tuple[str, ...]
    origin: str = "detected"           # detected | official | suggested

    @property
    def on_by_default(self) -> bool:
        if self.origin != "detected":
            return self.origin == "official"
        return self.code < 0 or len(str(int(abs(self.code)))) >= SAFE_DEFAULT_DIGITS


@dataclass(frozen=True)
class TextFinding:
    text: str                          # graphie la plus fréquente ; comparaison sans casse ni séparateurs
    count: int
    columns: tuple[str, ...]
    origin: str = "known"              # known | official | suggested

    @property
    def on_by_default(self) -> bool:
        return self.origin != "suggested"


@dataclass(frozen=True)
class Proposal:
    sentinels: tuple[SentinelFinding, ...] = ()
    numeric_text: tuple[str, ...] = ()
    ambiguous: tuple[str, ...] = field(default=())          # colonnes laissées en texte
    texts: tuple[TextFinding, ...] = ()
    humanize: tuple[str, ...] = ()                          # champs aux libellés camelCase
    humanize_examples: tuple[tuple[str, str], ...] = ()     # (valeur, libellé lisible)

    def default(self) -> Cleaning:
        return Cleaning(tuple(s.code for s in self.sentinels if s.on_by_default), self.numeric_text,
                        tuple(t.text for t in self.texts if t.on_by_default), self.humanize)


def carry_over(old: Proposal, kept: Cleaning, new: Proposal) -> Cleaning:
    """Choix de nettoyage conservés quand les données sont relues : ce que l'utilisateur avait
    décidé pour une proposition déjà vue est gardé, les nouvelles propositions prennent leur défaut."""
    seen_codes = {s.code for s in old.sentinels}
    seen_texts = {t.text for t in old.texts}
    codes = tuple(s.code for s in new.sentinels
                  if (s.code in kept.missing_values if s.code in seen_codes else s.on_by_default))
    texts = tuple(t.text for t in new.texts
                  if (t.text in kept.missing_texts if t.text in seen_texts else t.on_by_default))
    # conversion et libellés : un seul choix pour tous les champs concernés
    numeric = new.numeric_text if kept.numeric_text or not old.numeric_text else ()
    humanize = new.humanize if kept.humanize or not old.humanize else ()
    return Cleaning(codes, numeric, texts, humanize)


@dataclass(frozen=True)
class CleaningReport:
    replaced: Mapping[float, int]
    converted: tuple[str, ...]
    replaced_texts: Mapping[str, int] = field(default_factory=dict)
    humanized: tuple[str, ...] = ()
    translated: tuple[str, ...] = ()

    def messages(self) -> list[str]:
        notes = [tr("{0} valeur(s) {1:g} traitée(s) comme manquante(s)").format(n, code) for code,
                 n in self.replaced.items()]
        notes += [tr("{0} valeur(s) texte « {1} » traitée(s) comme manquante(s)").format(n, text)
                  for text, n in self.replaced_texts.items()]
        if self.converted:
            notes.append(tr("{0} champ(s) texte converti(s) en nombres").format(len(self.converted)))
        if self.humanized:
            notes.append(tr("{0} champ(s) : libellés camelCase rendus lisibles").format(
                             len(self.humanized)))
        if self.translated:
            notes.append(tr("{0} champ(s) : codes remplacés par leur libellé").format(
                             len(self.translated)))
        return notes


def parse_codes(text: str) -> tuple[tuple[float, ...], tuple[str, ...]]:
    """Codes saisis à la main (séparés par virgule, point-virgule ou espace) : (codes, refusés)."""
    codes: list[float] = []
    refused: list[str] = []
    for token in re.split(r"[,;\s]+", text.strip()):
        if not token:
            continue
        try:
            value = float(token)
        except ValueError:
            refused.append(token)
            continue
        if not math.isfinite(value):
            refused.append(token)
        elif value not in codes:
            codes.append(value)
    return tuple(codes), tuple(refused)


def text_key(value: str) -> str:
    """Clé de comparaison sans casse ni espaces, tirets ou soulignés : « No Information » = « noInformation ».

    La barre oblique et le point sont conservés : « n/a » reste distinct de « NA » (Namibie)."""
    return re.sub(r"[\s_\-]+", "", value).casefold()


def humanize_label(value: str) -> str:
    """« manufacturingProcessing » -> « Manufacturing processing »."""
    words = _HUMP.sub(" ", value).lower()
    return words[:1].upper() + words[1:]


def humanizable(values: Sequence[object]) -> dict[str, str]:
    """Correspondance {valeur: libellé} si la colonne est faite de modalités camelCase, sinon {}.

    Conditions : texte uniquement, que des identifiants minuscule-initiale (les mots seuls comme
    « intact » sont admis), au moins un vraiment camelCase, peu de valeurs distinctes, et aucune
    collision entre libellés. Les noms propres, phrases et codes sont donc laissés tels quels."""
    present = {v for v in values if v is not None}
    if not present or not all(isinstance(v, str) and _IDENTIFIER.match(v) for v in present):
        return {}
    if len(present) > HUMANIZE_MAX_DISTINCT or not any(_HUMP.search(v) for v in present):
        return {}
    mapping = {v: humanize_label(v) for v in present}
    return mapping if len(set(mapping.values())) == len(mapping) else {}


def parse_texts(text: str) -> tuple[str, ...]:
    """Textes saisis à la main, séparés par un point-virgule (une expression peut contenir des espaces)."""
    seen: dict[str, str] = {}
    for token in text.split(";"):
        token = token.strip()
        if token and text_key(token) not in seen:
            seen[text_key(token)] = token
    return tuple(seen.values())


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and (not value.strip()
                                                         or value.strip().lower() in MISSING_MARKERS))


def parse_number(text: str) -> float | None:
    """Nombre écrit en texte, ou None si ce n'en est pas un (ou s'il est ambigu)."""
    s = text.strip().translate(_SPACES)
    if not _NUMBER.match(s) and not _AMBIGUOUS.match(s):
        return None
    if _AMBIGUOUS.match(s) or _LEADING_ZERO.match(s):
        return None
    return float(s.replace(",", "."))


def classify_text(values: Sequence[object]) -> str:
    """« numeric » si toute la colonne est un nombre écrit en texte, « ambiguous » si une
    valeur peut se lire de deux façons, « no » sinon."""
    present = [v for v in values if not _blank(v)]
    if not present or not all(isinstance(v, str) for v in present):
        return "no"
    verdict = "numeric"
    for v in present:
        s = v.strip().translate(_SPACES)
        if _AMBIGUOUS.match(s):
            verdict = "ambiguous"
        elif _LEADING_ZERO.match(s):
            return "no"
        elif not _NUMBER.match(s):
            return "no"
    return verdict


def convert_text(values: Sequence[object]) -> list[float | None]:
    return [None if _blank(v) else parse_number(v) for v in values]


def _looks_like_code(value: float) -> bool:
    return float(value).is_integer() and len(str(int(abs(value)))) >= 3 and set(str(int(abs(value)))) == {"9"}


def suspect_sentinels(values: Sequence[object]) -> dict[float, int]:
    """Codes en 9 (-999, -99999, 9999…) hors de la plage des autres valeurs : {code: effectif}."""
    numbers = [float(v) for v in values if _is_number(v)]
    found: dict[float, int] = {}
    for code in {n for n in numbers if _looks_like_code(n)}:
        rest = [n for n in numbers if n != code and not _looks_like_code(n)]
        if not rest or code < min(rest) or code > max(rest):
            found[code] = sum(1 for n in numbers if n == code)
    return found


def _count_known(effective: Mapping[str, Sequence[object]], codes: Sequence[float]) -> dict[float, list]:
    found: dict[float, list] = {}
    wanted = {float(c) for c in codes}
    for name, values in effective.items():
        counts: dict[float, int] = {}
        for v in values:
            if _is_number(v) and float(v) in wanted:
                counts[float(v)] = counts.get(float(v), 0) + 1
        for code, n in counts.items():
            found.setdefault(code, []).append((name, n))
    return found


def _count_texts(columns: Mapping[str, Sequence[object]], keys: Mapping[str, str]) -> dict[str, dict]:
    """{clé: {"spellings": Counter-like, "columns": {colonne: effectif}}} pour les clés demandées."""
    found: dict[str, dict] = {}
    for name, values in columns.items():
        for v in values:
            if isinstance(v, str) and (key := text_key(v)) in keys:
                entry = found.setdefault(key, {"spellings": {}, "columns": {}})
                entry["spellings"][v.strip()] = entry["spellings"].get(v.strip(), 0) + 1
                entry["columns"][name] = entry["columns"].get(name, 0) + 1
    return found


def _blank_texts(columns: Mapping[str, Sequence[object]], keys: set[str]) -> dict[str, list]:
    return {n: [None if isinstance(v, str) and text_key(v) in keys else v for v in vs]
            for n, vs in columns.items()}


def analyze(columns: Mapping[str, Sequence[object]], official: Sequence[float] = (),
            suggested: Sequence[float] = (), official_texts: Sequence[str] = (),
            suggested_texts: Sequence[str] = ()) -> Proposal:
    """`official*` et `suggested*` : codes connus d'un adaptateur, cherchés même s'ils ne sont pas en 9.

    Les textes « sans information » usuels sont toujours cherchés. Les colonnes texte sont examinées
    sans eux : une colonne de nombres avec quelques « noInformation » reste reconnue comme numérique."""
    origins_text = {text_key(t): "known" for t in KNOWN_MISSING_TEXTS}
    for origin, known in (("suggested", suggested_texts), ("official", official_texts)):
        origins_text.update({text_key(t): origin for t in known})
    counted = _count_texts(columns, origins_text)
    text_findings = tuple(
        TextFinding(max(e["spellings"], key=e["spellings"].get), sum(e["columns"].values()),
                    tuple(e["columns"]), origins_text[k]) for k, e in sorted(counted.items()))
    on_keys = {k for k in counted if origins_text[k] != "suggested"}
    text, ambiguous = [], []
    columns = _blank_texts(columns, on_keys)
    effective: dict[str, Sequence[object]] = dict(columns)
    for name, values in columns.items():
        verdict = classify_text(values)
        if verdict == "numeric":
            text.append(name)
            effective[name] = convert_text(values)
        elif verdict == "ambiguous":
            ambiguous.append(name)
    codes: dict[float, list[tuple[str, int]]] = {}
    for name, values in effective.items():
        for code, count in suspect_sentinels(values).items():
            codes.setdefault(code, []).append((name, count))
    origins = {code: "detected" for code in codes}
    for origin, known in (("suggested", suggested), ("official", official)):
        for code, cols in _count_known(effective, known).items():
            codes[code] = cols
            origins[code] = origin
    findings = tuple(SentinelFinding(code, sum(c for _, c in cols), tuple(n for n, _ in cols), origins[code])
                     for code, cols in sorted(codes.items()))
    humanized, examples = [], []
    for name, values in columns.items():
        if name not in text and (mapping := humanizable(values)):
            humanized.append(name)
            examples += [(v, label) for v, label in sorted(mapping.items()) if v != label][:1]
    return Proposal(findings, tuple(text), tuple(ambiguous), text_findings, tuple(humanized),
                    tuple(examples[:3]))


def translate_codes(values: Sequence[object], labels: Mapping[str, str]) -> list | None:
    """Codes remplacés par leur libellé ; None si aucune valeur n'est un code connu."""
    keys = [None if v is None else normal_code(v) for v in values]
    if not any(k in labels for k in keys if k is not None):
        return None
    return [None if k is None else labels.get(k, k) for k in keys]


def apply_cleaning(columns: Mapping[str, Sequence[object]],
                   cleaning: Cleaning) -> tuple[dict[str, list], CleaningReport]:
    """Colonnes nettoyées (copies) et ce qui a été fait. Sans effet si `cleaning` est vide."""
    out: dict[str, list] = {}
    replaced: dict[float, int] = {}
    converted: list[str] = []
    humanized: list[str] = []
    translated: list[str] = []
    replaced_texts: dict[str, int] = {}
    codes = set(cleaning.missing_values)
    shown = {text_key(t): t for t in cleaning.missing_texts}
    for name, values in columns.items():
        column = list(values)
        if shown:
            for i, v in enumerate(column):
                if isinstance(v, str) and (key := text_key(v)) in shown:
                    replaced_texts[shown[key]] = replaced_texts.get(shown[key], 0) + 1
                    column[i] = None
        if name in cleaning.humanize and (mapping := humanizable(column)):
            column = [mapping.get(v, v) if isinstance(v, str) else v for v in column]
            humanized.append(name)
        if name in cleaning.numeric_text and classify_text(column) == "numeric":
            column = convert_text(column)
            converted.append(name)
        if codes:
            for i, v in enumerate(column):
                if _is_number(v) and float(v) in codes:
                    replaced[float(v)] = replaced.get(float(v), 0) + 1
                    column[i] = None
        labels = cleaning.value_labels.get(name)
        if labels and (renamed := translate_codes(column, labels)) is not None:
            column = renamed
            translated.append(name)
        out[name] = column
    return out, CleaningReport(replaced, tuple(converted), replaced_texts, tuple(humanized),
                              tuple(translated))
