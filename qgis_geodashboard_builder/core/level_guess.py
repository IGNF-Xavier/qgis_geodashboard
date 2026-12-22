"""Propositions de l'assistant des niveaux : champs de code, de nom et de rattachement, valeurs à ne pas
additionner. Rien n'est imposé : tout se corrige dans l'assistant."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence

from .hierarchy import GEOMETRY, normal_code

CODE_WORDS = ("code", "insee", "cod_")
NAME_WORDS = ("nom", "name", "libel", "label")
RATE_WORDS = ("median", "médian", "taux", "rate", "densit", "pct", "pourc", "percent", "part_", "moyen",
              "mean", "avg", "indice", "ratio")
ENOUGH = 0.5                 # part des unités retrouvées pour retenir un champ plutôt que la géométrie


def _plain(text: str) -> str:
    """Sans accents ni majuscules : « Département » se reconnaît dans le champ « dep »."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _codes(values: Sequence) -> list[str]:
    return [normal_code(v) for v in values]


def _unique(values: Sequence) -> bool:
    codes = _codes(values)
    return bool(codes) and all(codes) and len(set(codes)) == len(codes)


def _texts(values: Sequence) -> bool:
    """Des libellés : du texte qui n'est pas un nombre écrit en texte."""
    present = [v for v in values if normal_code(v)]
    if not present or not all(isinstance(v, str) for v in present):
        return False
    return sum(not v.strip().replace(".", "", 1).isdigit() for v in present) * 2 > len(present)


def _named(name: str, words: Sequence[str]) -> bool:
    low = name.lower()
    return any(w in low for w in words)


def _identifier(name: str) -> bool:
    low = name.lower()
    return _named(low, CODE_WORDS) or low == "id" or low.startswith("id_") or low.endswith("_id")


def guess_code(columns: Mapping[str, Sequence]) -> str:
    """Un champ aux valeurs toutes différentes : d'abord d'après son nom, puis le premier qui convient."""
    unique = [n for n, v in columns.items() if _unique(v)]
    for keep in (_identifier, lambda n: _texts(columns[n]) and not _named(n, NAME_WORDS),
                 lambda n: all(float(c).is_integer() for c in _codes(columns[n])
                               if c.replace(".", "", 1).isdigit())):
        found = next((n for n in unique if keep(n)), "")
        if found:
            return found
    return next((n for n in columns if _identifier(n)), "")


def guess_name(columns: Mapping[str, Sequence]) -> str:
    texts = [n for n, v in columns.items() if _texts(v)]
    for word in NAME_WORDS:
        found = next((n for n in texts if word in n.lower() and not _identifier(n)), "")
        if found:
            return found
    return next((n for n in texts if not _identifier(n)), texts[0] if texts else "")


def match(values: Sequence, parents: Sequence) -> int:
    """Nombre d'unités dont la valeur est un code du niveau au-dessus."""
    known = set(_codes(parents)) - {""}
    return sum(c in known for c in _codes(values))


def guess_parent(columns: Mapping[str, Sequence], parents: Sequence, *, exclude: Sequence[str] = (),
                 hints: Sequence[str] = ()) -> str:
    """Champ qui désigne le parent, sinon `GEOMETRY`. Un champ au nom quelconque n'est retenu que si les
    codes sont des mots : de petits nombres se retrouvent par hasard dans n'importe quel effectif."""
    codes = [c for c in _codes(parents) if c]
    words = [_plain(h)[:3] for h in hints if len(h) >= 3] + ["parent"]
    numeric = all(c.replace(".", "", 1).isdigit() for c in codes)
    best, score = GEOMETRY, (0.0, False, False)
    for name, values in columns.items():
        if name in exclude or not values:
            continue
        hinted = _named(name, words)
        if not hinted and (numeric or not _named(name, CODE_WORDS) and not _texts(values)):
            continue
        rate = match(values, codes) / len(values)
        distinct = set(_codes(values)) & set(codes)
        if rate < ENOUGH or (len(codes) > 1 and len(values) > 1 and len(distinct) < 2):
            continue
        found = (round(rate, 3), hinted, _identifier(name))
        if found > score:
            best, score = name, found
    return best


def guess_finest_parent(columns: Mapping[str, Sequence], parents: Sequence, *, exclude: Sequence[str] = (),
                        hints: Sequence[str] = ()) -> str:
    """Champ de la couche principale qui porte le code d'un niveau plus haut (« » : aucun). Seul un champ dont
    le nom évoque ce niveau est retenu."""
    words = [_plain(h)[:3] for h in hints if len(h) >= 3]
    named = {n: v for n, v in columns.items() if n not in exclude and _named(_plain(n), words)}
    best = guess_parent(named, parents, hints=hints)
    return "" if best == GEOMETRY else best


def looks_like_a_rate(name: str) -> bool:
    return _named(name, RATE_WORDS)
