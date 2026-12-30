"""Catalogue d'indicateurs : des cartes de chiffres prêtes à l'emploi, proposées selon les champs lus.

Deux sources : les recettes intégrées (totaux, moyennes, extrêmes, densités, parts, évolutions entre deux
années) et les entrées de l'auteur, enregistrées dans un fichier JSON pour être reprises d'un dashboard à
l'autre. Une entrée désigne ses champs par leur nom : elle n'est applicable que si ces champs existent."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from . import files
from .i18n import tr
from .model import Indicator

FORMAT = 1
MAX_ENTRIES = 200
CALCS = ("count", "sum", "mean", "median", "min", "max", "ratio")
AREA_HINTS = ("surface", "superficie", "area", "aire", "km2", "sqkm")
_YEAR = re.compile(r"^(?P<stem>.*?)[_\- ]?(?P<year>(?:19|20)\d{2})$")


class CatalogueError(ValueError):
    pass


@dataclass(frozen=True)
class Entry:
    """Un indicateur du catalogue, avec sa famille et sa description."""

    key: str
    family: str
    label: str
    description: str
    indicator: Indicator
    builtin: bool = True

    def fields(self) -> list[str]:
        i = self.indicator
        return [name for name in (i.field, i.numerator, i.denominator, i.previous, i.previous_denominator)
                if name]


def _entry(key: str, family: str, label: str, description: str, builtin: bool = True,
           **indicator) -> Entry:
    return Entry(key, family, label, description,
                 Indicator(key, label, indicator.pop("type"), **indicator), builtin)


def suggest(numeric: Sequence[str], counts: Sequence[str] = (), limit: int = 40) -> list[Entry]:
    """Entrées intégrées applicables à ces champs numériques (`counts` : ceux qui sont des effectifs)."""
    out = [_entry("n", tr("Effectifs"), tr("Nombre d'entités"), tr("Combien d'entités sont retenues par le "
                                                           "filtre."),
                  type="count")]
    for name in numeric:
        out += [
            _entry(f"sum-{name}", tr("Effectifs"), tr("{0} (total)").format(name), tr(
                                        "Somme de {0}.").format(name),
                   type="sum", field=name),
            _entry(f"mean-{name}", tr("Valeurs typiques"), tr("{0} (moyenne)").format(name), tr(
                                        "Moyenne de {0}.").format(
                                                                                name),
                   type="mean", field=name),
            _entry(f"median-{name}", tr("Valeurs typiques"), tr("{0} (médiane)").format(name),
                   tr("Valeur centrale de {0}, insensible aux extrêmes.").format(name), type="median",
                       field=name),
            _entry(f"max-{name}", tr("Extrêmes"), tr("{0} (maximum)").format(name), tr(
                                        "Plus forte valeur de {0}.").format(
                                                                       name),
                   type="max", field=name),
            _entry(f"min-{name}", tr("Extrêmes"), tr("{0} (minimum)").format(name), tr(
                                        "Plus faible valeur de {0}.").format(
                                                                       name),
                   type="min", field=name),
        ]
    areas = [n for n in numeric if any(h in n.lower() for h in AREA_HINTS)]
    for area in areas[:1]:
        for name in (c for c in counts if c != area):
            out.append(_entry(f"density-{name}", tr("Rapports"), tr("Densité de {0}").format(name),
                              tr("{0} rapporté à {1} (somme sur somme, pas moyenne de densités).").format(
                                  name,
                                  area),
                              type="ratio", numerator=name, denominator=area, unit=tr(
                                        "par unité de {0}").format(
                                                                                       area)))
    for total in counts[:1]:
        for name in (c for c in counts if c != total and c not in areas):
            out.append(_entry(f"share-{name}", tr("Rapports"), tr("Part de {0} dans {1}").format(
                                                               name,
                                                               total),
                              tr("{0} divisé par {1}.").format(name, total), type="ratio",
                                  numerator=name, denominator=total))
    years: dict[str, dict[str, str]] = {}
    for name in numeric:
        found = _YEAR.match(name)
        if found:
            years.setdefault(found["stem"], {})[found["year"]] = name
    for stem, by_year in sorted(years.items()):
        ordered = sorted(by_year)
        if len(ordered) >= 2:
            first, last = ordered[0], ordered[-1]
            label = f"{stem or tr('Valeur')} : {last} / {first}"
            out.append(_entry(f"change-{stem}", tr("Évolutions"), label,
                              tr("Rapport {0} / {1} (1,10 = +10 %).").format(
                                  by_year[last],
                                  by_year[first]), type="ratio",
                              numerator=by_year[last], denominator=by_year[first]))
    return out[:limit]


def applicable(entry: Entry, numeric: Sequence[str]) -> bool:
    return all(name in numeric for name in entry.fields())


def to_card(entry: Entry, taken: set[str]) -> Indicator:
    """Indicateur prêt à ajouter aux cartes, avec un identifiant libre."""
    base, n, new_id = entry.indicator.id, 1, entry.indicator.id
    while new_id in taken:
        n += 1
        new_id = f"{base}-{n}"
    return replace(entry.indicator, id=new_id)


# ---------------------------------------------------------------- entrées de l'auteur

def from_card(card: Indicator, family: str = tr("Mes indicateurs"), description: str = "") -> Entry:
    """Entrée de l'auteur d'après une carte existante."""
    if card.type not in CALCS or not card.label.strip():
        raise CatalogueError(tr("indicateur incomplet"))
    key = re.sub(r"[^a-z0-9]+", "-", card.label.lower()).strip("-") or card.id
    return Entry(f"user-{key}", family.strip() or tr("Mes indicateurs"), card.label.strip(),
                 description.strip(), replace(card, id=f"user-{key}", dataset=None), False)


_FIELDS = ("type", "field", "numerator", "denominator", "unit", "description", "decimals", "subtitle",
           "source", "previous", "previous_denominator")


def dumps(entries: Sequence[Entry]) -> str:
    items = []
    for e in entries:
        if e.builtin:
            continue
        item = {"key": e.key, "family": e.family, "label": e.label, "description": e.description}
        item |= {name: getattr(e.indicator, name) for name in _FIELDS
                 if getattr(e.indicator, name) not in (None, "")}
        items.append(item)
    return json.dumps({"format": FORMAT, "entries": items[:MAX_ENTRIES]}, ensure_ascii=False, indent=2) + "\n"


def loads(text: str) -> list[Entry]:
    try:
        raw = json.loads(text)
    except ValueError as error:
        raise CatalogueError(tr("catalogue illisible : {0}").format(error)) from error
    if not isinstance(raw, dict) or raw.get("format") != FORMAT or not isinstance(raw.get("entries"), list):
        raise CatalogueError(tr("catalogue de format inconnu"))
    out, seen = [], set()
    for item in raw["entries"][:MAX_ENTRIES]:
        if not isinstance(item, dict) or item.get("type") not in CALCS:
            raise CatalogueError(tr("entrée invalide : calcul inconnu"))
        label, key = str(item.get("label", "")).strip(), str(item.get("key", "")).strip()
        if not label or not key or key in seen:
            raise CatalogueError(tr("entrée invalide : titre ou clé manquant ou en double"))
        seen.add(key)
        texts = {n: item[n] for n in ("field", "numerator", "denominator", "unit", "description", "subtitle",
                                      "source", "previous", "previous_denominator")
                 if isinstance(item.get(n), str)}
        decimals = item["decimals"] if isinstance(item.get("decimals"), int) else None
        indicator = Indicator(key, label, item["type"], decimals=decimals, **texts)
        out.append(Entry(key, str(item.get("family", tr("Mes indicateurs"))), label,
                         str(item.get("description", "")), indicator, False))
    return out


def load_file(path: str | Path) -> list[Entry]:
    path = Path(path)
    return loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def save_file(path: str | Path, entries: Sequence[Entry]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files.write_bytes(path, dumps(entries).encode("utf-8"))
