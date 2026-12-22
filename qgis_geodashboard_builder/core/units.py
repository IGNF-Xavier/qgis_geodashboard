"""Unités et années : saisies par champ ou par indicateur, reprises dans les titres et les en-têtes.

Rien n'est deviné : sans saisie, rien n'est ajouté. Une unité ou une année déjà écrite dans le titre n'est
pas répétée.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from .model import Dashboard, Indicator

MAX_YEAR = 20
MAX_UNIT = 40


def annotation(title: str, unit: str | None = "", year: str | None = "") -> str:
    """Ce qu'il faut ajouter au titre : « unité, année », sans ce qu'il dit déjà."""
    low = title.casefold()
    return ", ".join(p for p in (unit or "", year or "") if p and p.casefold() not in low)


def titled(title: str, unit: str | None = "", year: str | None = "") -> str:
    extra = annotation(title, unit, year)
    return f"{title} ({extra})" if extra else title


def field_meta(dashboard: Dashboard, source: str | None = None) -> dict[str, tuple[str, str]]:
    """(unité, année) de chaque champ d'une source (la couche principale par défaut)."""
    source = source or (dashboard.sources[0].id if dashboard.sources else "")
    return {f.name: (f.unit or "", f.year) for f in dashboard.fields
            if f.source == source and (f.unit or f.year)}


def common(meta: Mapping[str, tuple[str, str]], names: Iterable[str | None]) -> tuple[str, str]:
    """Unité et année partagées par tous les champs ; vides quand ils diffèrent."""
    found = [meta.get(n, ("", "")) for n in names if n]
    if not found:
        return "", ""
    unit, year = found[0]
    return (unit if all(u == unit for u, _y in found) else "",
            year if all(y == year for _u, y in found) else "")


def indicator_meta(dashboard: Dashboard, indicator: Indicator) -> tuple[str, str]:
    """Unité et année d'un indicateur : les siennes, sinon celles de son champ."""
    meta = field_meta(dashboard, indicator.dataset)
    if indicator.type == "ratio":                       # l'unité d'un rapport ne se déduit pas
        unit, year = "", common(meta, (indicator.numerator, indicator.denominator))[1]
    elif indicator.type == "count":
        unit, year = "", ""
    else:
        unit, year = common(meta, (indicator.field,))
    return indicator.unit or unit, indicator.year or year


def chart_fields_shown(options: Mapping) -> list[str]:
    """Champs dont le graphique montre les valeurs."""
    names = [s.get("field") for s in options.get("series") or [] if isinstance(s, Mapping)]
    names += [options.get(k) for k in ("left", "right", "left2", "right2")]
    for band in options.get("bands") or []:
        names += [band.get("left"), band.get("right")]
    if options.get("kind") in ("histogram", "box") and not options.get("denominator"):
        names.append(options.get("x"))
    return [n for n in names if isinstance(n, str) and n]


def chart_annotation(dashboard: Dashboard, options: Mapping, title: str) -> str:
    """Précision à ajouter à un titre automatique de graphique."""
    if options.get("title") or options.get("percent"):
        return ""
    if options.get("kind", "bar") in ("bar", "time"):
        indicator = next((i for i in dashboard.indicators if i.id == options.get("indicator")), None)
        if indicator is None:
            return ""
        unit, year = indicator_meta(dashboard, indicator)
    else:
        unit, year = common(field_meta(dashboard, options.get("dataset")), chart_fields_shown(options))
    return annotation(title, options.get("unit") or unit, year)
