"""Unités et années : saisies par champ ou par indicateur, reprises dans les titres et les en-têtes.

Rien n'est deviné : sans saisie, rien n'est ajouté. Une unité ou une année déjà écrite dans le titre n'est
pas répétée.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping

from .i18n import tr
from .indicators import evolution
from .model import Dashboard, Indicator, Role

YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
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


def earlier_field(name: str | None, names: Iterable[str]) -> str | None:
    """Le même champ pour l'année antérieure la plus proche (« POP_2024 » → « POP_2014 »)."""
    found = YEAR.findall(name or "")
    if len(found) != 1:
        return None
    stem = YEAR.sub("#", name).casefold()
    older = {}
    for other in names:
        years = YEAR.findall(other)
        if len(years) == 1 and years[0] < found[0] and YEAR.sub("#", other).casefold() == stem:
            older[years[0]] = other
    return older[max(older)] if older else None


def previous_period(dashboard: Dashboard, indicator: Indicator) -> tuple[str, str]:
    """(année, libellé) de ce à quoi une carte se compare ; l'année est lue dans le nom à défaut."""
    source = indicator.dataset or (dashboard.sources[0].id if dashboard.sources else "")
    spec = next((f for f in dashboard.fields
                 if f.source == source and f.name == indicator.previous), None)
    label = (spec.label if spec else "") or indicator.previous or ""
    found = YEAR.findall(label) or YEAR.findall(indicator.previous or "")
    return (spec.year if spec else "") or (found[0] if len(found) == 1 else ""), label


def in_points(dashboard: Dashboard, indicator: Indicator) -> bool:
    """Un taux évolue en points, pas en pour cent d'un pour cent."""
    source = indicator.dataset or (dashboard.sources[0].id if dashboard.sources else "")
    rate = indicator.type != "ratio" and any(
        f.source == source and f.name == indicator.field and f.role is Role.RATE for f in dashboard.fields)
    return rate or indicator_meta(dashboard, indicator)[0] == "%"


def evolution_text(delta: float, points: bool, year: str, label: str,
                   number: Callable[[float], str]) -> str:
    """« ▲ +4,7 % depuis 2014 » ; `number` écrit la valeur absolue avec une décimale."""
    since = tr("depuis {0}").format(year) if year else tr("par rapport à {0}").format(label)
    if round(delta, 1) == 0:
        return tr("stable {0}").format(since)
    return f"{'▲ +' if delta > 0 else '▼ −'}{number(abs(delta))} {'pt' if points else '%'} {since}"


def evolution_line(dashboard: Dashboard, indicator: Indicator, columns: Mapping, mask, number) -> str:
    """La ligne d'évolution d'une carte de chiffres, comme dans la page ; vide s'il n'y a rien à comparer."""
    points = in_points(dashboard, indicator)
    delta = evolution(indicator, columns, mask, points)
    if delta is None:
        return ""
    return evolution_text(delta, points, *previous_period(dashboard, indicator), number)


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
