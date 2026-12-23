"""Rapport de qualité des données : ce qu'il faudrait corriger à la source avant de publier.

Contrôles génériques, sans rien de propre à une livraison : valeurs manquantes et codes d'absence, totaux
incohérents, pourcentages hors limites, doublons, géométries, sources, unités et années. Aucune donnée
n'est modifiée. Les géométries sont examinées à part (voir `qgis_io.geometry_check`).
"""

from __future__ import annotations

import csv
import html
import io
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .cleaning import analyze
from .i18n import language, tr
from .model import Role
from .seq import zip_strict
from .totals import is_total_label, total_fields
from .wizard import NUMERIC_ROLES

MAJOR, MODERATE, MINOR = tr("Majeur"), tr("Modéré"), tr("Mineur")
SEVERITIES = (MAJOR, MODERATE, MINOR)
HEADERS = (tr("Réf."), tr("Gravité"), tr("Thème"), tr("Constat"), tr("Couches concernées"), tr(
                                        "Effet sur le dashboard"),
           tr("Action proposée"))
PERCENT_WORDS = ("%", "percent", "pourcent", "pct", "taux", "part ")
MAX_EXAMPLES = 3


@dataclass
class Table:
    """Une couche ou une table lue : colonnes brutes, rôles, et ce qui l'accompagne."""

    name: str
    columns: Mapping[str, Sequence]
    roles: Mapping[str, Role] = field(default_factory=dict)
    units: Mapping[str, str] = field(default_factory=dict)
    years: Mapping[str, str] = field(default_factory=dict)
    labels: Mapping[str, str] = field(default_factory=dict)
    sources: Sequence[str] = ()                              # mentions, citations, métadonnées
    geometry: Mapping[str, int] | None = None     # « empty », « invalid », « duplicate », « no_crs »


@dataclass
class Finding:
    severity: str
    theme: str
    text: str
    layers: str
    effect: str
    action: str
    ref: str = ""

    def row(self) -> list[str]:
        return [self.ref, self.severity, self.theme, self.text, self.layers, self.effect, self.action]


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip()) or (
        isinstance(value, float) and math.isnan(value))


def _size(table: Table) -> int:
    return len(next(iter(table.columns.values()))) if table.columns else 0


def _listed(items: Sequence[str], limit: int = MAX_EXAMPLES) -> str:
    more = len(items) - limit
    return ", ".join(f"« {i} »" for i in items[:limit]) + (tr(" et {0} autre(s)").format(
                                        more) if more > 0 else "")


def _named(table: Table, name: str) -> str:
    return table.labels.get(name) or name


def _entity(table: Table, row: int) -> str:
    for name, role in table.roles.items():
        if role is Role.NAME and name in table.columns and not _blank(table.columns[name][row]):
            return str(table.columns[name][row])
    return tr("ligne {0}").format(row + 1)


def _numeric(table: Table) -> list[str]:
    return [n for n in table.columns if table.roles.get(n) in NUMERIC_ROLES]


def _missing(table: Table) -> list[Finding]:
    size, out = _size(table), []
    if not size:
        return [Finding(MAJOR, tr("Couverture"), tr("La table ne contient aucune ligne."), table.name,
                        tr("Rien à afficher."), tr("Vérifier la livraison de cette couche."))]
    empty, partial = [], []
    for name, values in table.columns.items():
        count = sum(_blank(v) for v in values)
        if count == size:
            empty.append(_named(table, name))
        elif count:
            partial.append((count / size, _named(table, name), count))
    if empty:
        out.append(Finding(MODERATE, tr("Valeurs manquantes"), tr(
                                        "{0} champ(s) entièrement vide(s) : {1}.").format(
                                                               len(empty),
                                                               _listed(empty)), table.name,
                           tr("Ces champs ne peuvent rien montrer."),
                           tr("Les renseigner ou les retirer de la couche.")))
    if partial:
        partial.sort(reverse=True)
        worst = ", ".join(tr("« {0} » ({1} sur {2})").format(n, c, size) for _s, n, c in partial[
                                        :MAX_EXAMPLES])
        out.append(Finding(MAJOR if partial[0][0] >= 0.5 else MINOR, tr("Valeurs manquantes"),
                           tr("{0} champ(s) incomplet(s), dont {1}.").format(len(partial), worst), table.name,
                           tr("Les totaux et classements ne portent que sur les lignes renseignées."),
                           tr("Compléter les valeurs, ou indiquer qu'elles n'existent pas.")))
    found = analyze(table.columns)
    for sentinel in found.sentinels:
        out.append(Finding(MAJOR, tr("Codes d'absence"),
                           tr("La valeur {0:g} apparaît {1} fois dans {2} : c'est probablement un code "
                              "« valeur absente ».").format(
                               sentinel.code,
                               sentinel.count,
                               _listed([_named(table, c) for c in sentinel.columns])), table.name,
                           tr("Traitée comme un nombre, elle fausse totaux, moyennes et classes."),
                           tr("La remplacer par une valeur vide, ou la cocher dans « Champs et "
                              "nettoyage ».")))
    for text in found.texts:
        out.append(Finding(MODERATE, tr("Codes d'absence"),
                           tr("Le texte « {0} » apparaît {1} fois dans {2}.").format(
                               text.text,
                               text.count,
                               _listed([_named(table, c) for c in text.columns])), table.name,
                           tr("Il apparaît comme une catégorie au lieu d'une absence."),
                           tr("Le remplacer par une valeur vide, ou le cocher dans « Champs et "
                              "nettoyage ».")))
    if found.numeric_text:
        out.append(Finding(MINOR, tr("Types"), tr("Des nombres sont enregistrés en texte : {0}.").format(
                                               _listed([_named(table, c) for c in found.numeric_text])),
                                        table.name,
                           tr("Ils ne sont ni additionnés ni classés sans conversion."),
                           tr("Livrer ces champs dans un type numérique.")))
    return out


def _totals(table: Table) -> list[Finding]:
    numeric, out = _numeric(table), []
    exact = total_fields(table.columns, numeric)
    for name in numeric:
        label = _named(table, name)
        if name in exact or not is_total_label(label):
            continue
        out += _field_mismatch(table, name, numeric)
    for name, parts in exact.items():
        wrong = _rows_off(table, name, parts)
        if wrong:
            out.append(_total_finding(table, name, parts, wrong))
    reported: set[tuple[str, float]] = set()             # une fois, même avec deux champs de libellés
    for category, role in table.roles.items():
        if role in NUMERIC_ROLES or category not in table.columns:
            continue
        values = table.columns[category]
        totals = [i for i, v in enumerate(values) if is_total_label(v)]
        if len(totals) != 1:
            continue
        for name in numeric:
            if _is_rate(table, name) or _rate_words(str(values[totals[0]])):
                continue                                  # un taux d'ensemble n'est pas une somme
            column = table.columns[name]
            parts = [column[i] for i in range(len(column)) if i != totals[0] and _number(column[i])]
            found = column[totals[0]]
            if len(parts) < 2 or not _number(found):
                continue
            expected = math.fsum(parts)
            if abs(found - expected) <= max(1.0, abs(found) * 0.005) or (name, found) in reported:
                continue
            reported.add((name, found))
            line = tr("La ligne « {0} » de « {1} » vaut {2:g}, ").format(
                       values[totals[0]],
                       _named(table, name),
                       found)
            if found and abs(expected / found - 2) < 0.01:
                text = line + (tr("la somme des autres lignes en vaut le double : des sous-totaux sont "
                                  "mêlés au détail."))
                out.append(Finding(MODERATE, tr("Totaux"), text, table.name,
                                   tr("Une somme ou un graphique compte chaque montant deux fois."),
                                   tr("Séparer les sous-totaux, ou les nommer « Sous-total ».")))
            else:
                out.append(Finding(MAJOR, tr("Totaux"), line + tr(
                                        "la somme des autres lignes vaut {0:g}.").format(
                                                               expected),
                                   table.name, tr("Un graphique montrerait deux totaux différents."),
                                   tr("Vérifier la ligne de total et les lignes détaillées.")))
    return out


def _rows_off(table: Table, total: str, parts: Sequence[str]) -> list[int]:
    wrong = []
    for i, row in enumerate(zip_strict(table.columns[total], *[table.columns[p] for p in parts])):
        if all(_number(v) for v in row) and abs(row[0] - math.fsum(row[1:])) > max(1.0, abs(row[0]) * 0.005):
            wrong.append(i)
    return wrong


def _total_finding(table: Table, total: str, parts: Sequence[str], wrong: list[int]) -> Finding:
    return Finding(MAJOR, tr("Totaux"),
                   tr("« {0} » ne vaut pas la somme de {1} sur {2} ligne(s) ({3}).").format(
                       _named(table, total),
                       _listed([_named(table, p) for p in parts]),
                       len(wrong),
                       _listed([_entity(table, i) for i in wrong])), table.name,
                   tr("Le total affiché contredit le détail."), tr("Corriger le total ou les composantes."))


def _field_mismatch(table: Table, total: str, numeric: Sequence[str]) -> list[Finding]:
    """Champ nommé « total » : les champs voisins qui le composent presque partout."""
    names = list(numeric)
    at = names.index(total)
    best: tuple[float, list[str]] = (0.0, [])
    for size in range(2, 9):
        for parts in (names[at + 1:at + 1 + size], names[max(0, at - size):at]):
            if len(parts) != size or any(is_total_label(_named(table, p)) for p in parts):
                continue
            rows = [r for r in zip_strict(table.columns[total], *[table.columns[p] for p in parts])
                    if all(_number(v) for v in r)]
            if len(rows) < 3:
                continue
            share = sum(abs(r[0] - math.fsum(r[1:])) <= max(1.0, abs(r[0]) * 0.005) for r in rows) / len(rows)
            if share > best[0]:
                best = share, parts
    if best[0] < 0.6:
        return []
    wrong = _rows_off(table, total, best[1])
    return [_total_finding(table, total, best[1], wrong)] if wrong else []


def _rate_words(text: str) -> bool:
    return any(w in text.lower() for w in PERCENT_WORDS)


def _is_rate(table: Table, name: str) -> bool:
    return table.roles.get(name) is Role.RATE or _rate_words(
        _named(table, name) + " " + (table.units.get(name) or ""))


def _percentages(table: Table) -> list[Finding]:
    out = []
    for name in _numeric(table):
        label = _named(table, name).lower() + " " + (table.units.get(name) or "")
        if not _is_rate(table, name):
            continue
        if tr("évolution") in label or "variation" in label or "croissance" in label or "pour mille" in label:
            continue
        wrong = [i for i, v in enumerate(table.columns[name]) if _number(v) and not 0 <= v <= 100]
        if wrong:
            values = ", ".join(f"{table.columns[name][i]:g}" for i in wrong[:MAX_EXAMPLES])
            out.append(Finding(MAJOR, tr("Pourcentages"),
                               tr("« {0} » sort de 0 à 100 sur {1} ligne(s) ({2} ; {3}).").format(
                                   _named(table, name),
                                   len(wrong),
                                   values,
                                   _listed([_entity(table, i) for i in wrong])), table.name,
                               tr("Les cartes et graphiques montrent une part impossible."),
                               tr("Vérifier le calcul, ou préciser que ce n'est pas un pourcentage.")))
    return out


def _duplicates(table: Table) -> list[Finding]:
    out, size = [], _size(table)
    if not size:
        return out
    keys = [n for n, r in table.roles.items() if r in (Role.IDENTIFIER,) and n in table.columns]
    content = [n for n in table.columns if n not in keys and n.lower() not in ("fid", "id", "ogc_fid")]
    seen: dict[tuple, int] = {}
    copies = []
    for i in range(size):
        row = tuple(str(table.columns[n][i]) for n in content)
        if row in seen:
            copies.append(i)
        seen.setdefault(row, i)
    if copies and content:
        out.append(Finding(MAJOR, tr("Doublons"), tr("{0} ligne(s) identique(s) à une autre ({1}).").format(
                                                  len(copies),
                                                  _listed([_entity(table, i) for i in copies])), table.name,
                           tr("Elles sont comptées deux fois dans les totaux."),
                           tr("Supprimer les lignes en double.")))
    for name, role in table.roles.items():
        if role not in (Role.NAME, Role.IDENTIFIER, Role.CODE) or name not in table.columns:
            continue
        counts: dict[str, int] = {}
        for value in table.columns[name]:
            if not _blank(value):
                counts[str(value)] = counts.get(str(value), 0) + 1
        repeated = [v for v, c in counts.items() if c > 1]
        if repeated and len(counts) > 0.5 * size:        # un champ censé distinguer les lignes
            out.append(Finding(MODERATE, tr("Doublons"), tr("« {0} » répète {1} valeur(s) : {2}.").format(
                                                         _named(table, name),
                                                         len(repeated),
                                                         _listed(repeated)), table.name,
                               tr("Deux territoires ou lignes ne se distinguent pas."),
                               tr("Donner un nom ou un code unique à chaque ligne.")))
    return out


def _geometries(table: Table) -> list[Finding]:
    stats = table.geometry
    if not stats:
        return []
    out = []
    if stats.get("no_crs"):
        out.append(Finding(MAJOR, tr("Géométries"), tr("Aucun système de coordonnées n'est déclaré."),
                           table.name,
                           tr("La couche peut être placée au mauvais endroit ou refusée."),
                           tr("Déclarer le système de coordonnées.")))
    for key, severity, text, effect, action in (
            ("empty", MAJOR, tr("entité(s) sans géométrie"), tr("Absentes de la carte."), tr(
                                        "Dessiner ces entités.")),
            ("invalid", MODERATE, tr("géométrie(s) non valide(s) (auto-intersection, anneau ouvert…)"),
             tr("Réparées à l'export quand c'est possible ; les surfaces peuvent être fausses."),
             tr("Les corriger avec « Vérifier la validité » puis « Réparer les géométries ».")),
            ("duplicate", MODERATE, tr("géométrie(s) identique(s) à une autre"),
             tr("Les entités se superposent : une seule se voit."), tr("Vérifier les entités en double."))):
        if stats.get(key):
            out.append(Finding(severity, tr("Géométries"), f"{stats[key]} {text}.", table.name, effect,
                               action))
    return out


def _documentation(table: Table) -> list[Finding]:
    out = []
    if not any(str(s).strip() for s in table.sources):
        out.append(Finding(MODERATE, tr("Sources"), tr("Aucune source n'est renseignée (ni mention, ni "
                                                   "champ de citation, ni métadonnées)."), table.name,
                           tr("Le lecteur ne sait pas d'où viennent les chiffres."),
                           tr("Indiquer producteur, date et adresse pour cette couche.")))
    numeric = _numeric(table)
    for what, values, label, example in ((tr("unité"), table.units, tr("Unités"), tr("hab., km², €")),
                                         (tr("année"), table.years, tr("Années"), "2024, 2019-2023")):
        missing = [_named(table, n) for n in numeric if not values.get(n)]
        if what == tr("année"):
            missing = [n for n in missing if not any(c.isdigit() for c in n)]
        if missing:
            out.append(Finding(MINOR, label, tr("{0} champ(s) numérique(s) sans {1} : {2}.").format(
                                                 len(missing),
                                                 what,
                                                 _listed(missing)), table.name,
                               tr("Les titres ne disent pas l'{0} des valeurs.").format(what),
                               tr("La saisir dans « Champs et nettoyage » (ex. {0}).").format(
                                   example)))
    return out


def _grouped(findings: Sequence[Finding]) -> list[Finding]:
    """Un même constat sur plusieurs couches n'est listé qu'une fois ; unités et années : une ligne."""
    merged: dict[tuple, Finding] = {}
    counts: dict[tuple, int] = {}
    for finding in findings:
        everywhere = finding.theme in (tr("Unités"), tr("Années"))
        key = (finding.theme, finding.action) if everywhere else (finding.theme, finding.text, finding.effect)
        if key not in merged:
            merged[key], counts[key] = finding, 1
        else:
            counts[key] += 1
            if finding.layers not in merged[key].layers.split(" ; "):
                merged[key].layers += " ; " + finding.layers
    for key, finding in merged.items():
        if counts[key] > 1 and finding.theme in (tr("Unités"), tr("Années")):
            what = tr("unité") if finding.theme == tr("Unités") else tr("année")
            finding.text = tr("Des champs numériques sont sans {0} dans {1} couches.").format(
                               what,
                               counts[key])
    return list(merged.values())


def report(tables: Sequence[Table]) -> list[Finding]:
    findings: list[Finding] = []
    for table in tables:
        for check in (_missing, _totals, _percentages, _duplicates, _geometries, _documentation):
            findings += check(table)
    findings = _grouped(findings)
    findings.sort(key=lambda f: SEVERITIES.index(f.severity))
    for number, finding in enumerate(findings, start=1):
        finding.ref = f"Q{number:02d}"
    return findings


def to_csv(findings: Sequence[Finding]) -> str:
    """CSV à points-virgules (tableur français), sans cellule interprétable comme une formule."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(HEADERS)
    for finding in findings:
        writer.writerow(["'" + c if c[:1] in "=+-@" else c for c in finding.row()])
    return out.getvalue()


def to_html(findings: Sequence[Finding], title: str, tables: Sequence[Table] = ()) -> str:
    """Page autonome, imprimable ; tout le contenu est échappé."""
    def cells(values, tag="td"):
        return "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)

    counts = ", ".join(f"{sum(f.severity == s for f in findings)} {s.lower()}(s)" for s in SEVERITIES)
    listed = "".join(tr("<li>{0} : {1} ligne(s), {2} champ(s)</li>").format(
                         html.escape(t.name),
                         _size(t),
                         len(t.columns))
                     for t in tables)
    rows = "".join(f'<tr class="s{SEVERITIES.index(f.severity)}">{cells(f.row())}</tr>' for f in findings)
    body = (f"<table><thead><tr>{cells(HEADERS, 'th')}</tr></thead><tbody>{rows}</tbody></table>"
            if findings else tr("<p>Aucun problème détecté par ces contrôles.</p>"))
    return (
        f'<!DOCTYPE html>\n<html lang="{language()}"><head><meta charset="utf-8">'
        f"<title>Qualité des données : {html.escape(title)}</title><style>"
        "body{font:13px system-ui,sans-serif;margin:24px;color:#1d2430}table{border-collapse:collapse;"
        "width:100%}th,td{border:1px solid #cfd5dd;padding:5px 7px;text-align:left;vertical-align:top}"
        "th{background:#1f4e8c;color:#fff}tr.s0 td:nth-child(2){background:#f8d7da;font-weight:600}"
        "tr.s1 td:nth-child(2){background:#fff3cd}@media print{@page{size:A4 landscape}}"
        f"</style></head><body><h1>Qualité des données</h1><p><b>{html.escape(title)}</b></p>"
        f"<p>{len(findings)} constat(s) : {counts}.</p><ul>{listed}</ul>{body}"
        "<p><small>Contrôles automatiques : ils ne remplacent pas la relecture par le producteur, et un "
        "constat peut être voulu.</small></p></body></html>\n")
