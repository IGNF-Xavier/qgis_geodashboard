"""Lecture des couches statistiques à emplacements : de « 278 champs numérotés » à des champs lisibles.

Une telle couche range ses statistiques dans des emplacements numérotés (libellé, valeur, pourcentage,
estimation, source). Ce module, sans QGIS, lit ces emplacements et en tire :
- des lignes `Row` (libellé, valeur, pourcentage, source) : une ligne par statistique renseignée ;
  une ligne qui ne porte qu'un pourcentage (taux, part) compte comme les autres ;
- une disposition « large » (un champ lisible par statistique, une entité par ligne) pour les couches
  de territoires, ou « longue » (une ligne par statistique) pour les couches d'une seule entité.
Les codes de valeur manquante viennent du profil. Rien d'ici ne lit les données : les valeurs arrivent
en paramètre."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from .profile import Profile, columns_of, is_percent_column, slots_of

MAX_FIELDS = 58  # le plugin lit 60 champs au plus ; le profil peut descendre en dessous


@dataclass(frozen=True)
class Row:
    order: int  # numéro de l'emplacement (1 à 30)
    label: str
    value: float | None
    percent: float | None
    source: str = ""


def number(value: object, profile: Profile) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
    value = float(value)
    return None if not math.isfinite(value) or value in profile.all_missing() else value


def read_rows(
    names: Sequence[str],
    get: Callable[[str], object],
    profile: Profile,
    aliases: Mapping[str, str] | None = None,
) -> list[Row]:
    """Statistiques renseignées d'une entité. `get(champ)` rend la valeur brute du champ ; `aliases` : libellé
    de chaque champ (disposition `columns`)."""
    names = tuple(names)
    if profile.layout == "columns":
        return _read_columns(names, get, profile, aliases or {})
    skipped = {t.strip().lower() for t in profile.missing_texts}
    rows = []
    for slot in slots_of(profile, names):
        label = get(slot.get("label"))
        if not isinstance(label, str) or not label.strip() or label.strip().lower() in skipped:
            continue

        def read(role: str, slot=slot) -> float | None:
            name = slot.get(role)
            return number(get(name), profile) if name else None

        value, percent = read("count"), read("percent")
        if value is None and percent is None:
            continue
        source = ""
        if slot.get("source"):
            raw = get(slot.get("source"))
            source = str(raw).strip() if raw and str(raw).strip().lower() not in skipped else ""
        rows.append(Row(slot.order, label.strip(), value, percent, source))
    return rows


def _read_columns(names: tuple[str, ...], get, profile: Profile, aliases: Mapping[str, str]) -> list[Row]:
    rows = []
    for position, name in enumerate(columns_of(profile, names), start=1):
        value = number(get(name), profile)
        if value is None:
            continue
        label = (aliases.get(name) if profile.columns.label == "alias" else None) or name
        if is_percent_column(profile, name):
            rows.append(Row(position, label, None, value))
        else:
            rows.append(Row(position, label, value, None))
    return rows


def short_label(label: str, limit: int | None = None) -> str:
    """Libellé nettoyé (espaces normalisés). Jamais tronqué : seul un `limit` explicite coupe le texte, ce que
    le code n'utilise pas, le retour à la ligne et l'info-bulle étant l'affaire de l'affichage."""
    text = re.sub(r"\s+", " ", label).strip()
    if limit is not None and len(text) > limit:
        text = text[: limit - 1].rstrip(" ,;:(") + "…"
    return text


@dataclass
class Wide:
    """Disposition large : une colonne par statistique renseignée (et par pourcentage renseigné)."""

    columns: list[tuple[str, int, str]] = field(
        default_factory=list
    )  # (nom du champ, emplacement, "value"|"percent")
    records: list[dict[str, float | None]] = field(default_factory=list)
    sources: dict[int, str] = field(default_factory=dict)  # emplacement -> source
    labels: dict[int, str] = field(default_factory=dict)  # emplacement -> libellé complet
    dropped: list[str] = field(default_factory=list)  # libellés laissés de côté (limite de champs)


def to_wide(entities: Sequence[Sequence[Row]], limit: int = MAX_FIELDS) -> Wide:
    """Réunit les lignes de plusieurs entités (mêmes emplacements) en colonnes lisibles."""
    wide = Wide()
    has: dict[tuple[int, str], bool] = {}
    for rows in entities:
        for row in rows:
            wide.labels.setdefault(row.order, row.label)
            if row.source:
                wide.sources.setdefault(row.order, row.source)
            if row.value is not None:
                has[(row.order, "value")] = True
            if row.percent is not None:
                has[(row.order, "percent")] = True
    used: set[str] = set()
    for order, kind in sorted(has):
        if len(wide.columns) >= limit:
            wide.dropped.append(wide.labels[order] + (" (%)" if kind == "percent" else ""))
            continue
        name = short_label(wide.labels[order]) + (" (%)" if kind == "percent" else "")
        if name in used:
            name = f"{name} [{order}]"
        used.add(name)
        wide.columns.append((name, order, kind))
    index = {(order, kind): name for name, order, kind in wide.columns}
    for rows in entities:
        record: dict[str, float | None] = {name: None for name, *_ in wide.columns}
        for row in rows:
            for kind, value in (("value", row.value), ("percent", row.percent)):
                if (row.order, kind) in index:
                    record[index[(row.order, kind)]] = value
        wide.records.append(record)
    return wide


def is_single(entities: Sequence[object]) -> bool:
    """Une seule entité (couche nationale) : la disposition longue est plus lisible."""
    return len(entities) == 1


def values_of(columns: Mapping[str, Sequence[object]], profile: Profile) -> list[list[Row]]:
    """Lit les lignes de chaque entité à partir de colonnes déjà chargées (utile aux tests)."""
    names = list(columns)
    count = len(next(iter(columns.values()), []))
    return [read_rows(names, lambda n, i=i: columns[n][i], profile) for i in range(count)]


def distinguish(labels: Sequence[str], limit: int | None = None) -> list[str]:
    """Libellés qui se distinguent : le début commun (« Imports from product type in 2022 (…) : »)
    est retiré s'il laisse un reste lisible ; aucun libellé n'est tronqué."""
    if len(labels) < 2:
        return [short_label(x, limit) for x in labels]
    head = labels[0]
    for text in labels[1:]:
        size = 0
        while size < min(len(head), len(text)) and head[size] == text[size]:
            size += 1
        head = head[:size]
    cut = max(head.rfind(": "), head.rfind(" - "))
    prefix = head[: cut + 2] if cut >= 8 else ""
    names = [short_label(x[len(prefix) :] if prefix else x, limit) or short_label(x, limit) for x in labels]
    seen: dict[str, int] = {}
    unique = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        unique.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return unique


def humanize(layer_name: str) -> str:
    """« ZI170S_3_LaborMarketCountry2024 » -> « Labor Market Country 2024 »."""
    name = re.sub(r"^[A-Z]{1,3}\d+[A-Z]?_\d+(?:_\d+)*_", "", layer_name)
    return re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)", " ", name).replace("_", " ").strip()
