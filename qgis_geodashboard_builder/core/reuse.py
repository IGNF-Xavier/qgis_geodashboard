"""Modèles réutilisables : appliquer un dashboard enregistré à d'autres données de même structure.

Un modèle est une configuration au format 1 enregistrée dans un fichier. Appliqué à une autre couche
(par exemple la même base statistique pour un autre territoire), ce qui s'appuie sur un champ
ou une table absents ne peut pas être restitué : `adapt` le retire et le signale, élément par élément.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, replace

from .charts import chart_fields, default_title, kind_of
from .i18n import colon, tr
from .wizard import NO_MAP, Saved

SERIES_KINDS = ("fields", "stacked", "grouped")


@dataclass(frozen=True)
class Gap:
    """Un élément du modèle restitué en partie (`partial`) ou pas du tout."""

    element: str
    detail: str
    partial: bool = False

    def __str__(self) -> str:
        state = tr("restitué en partie") if self.partial else tr("non restitué")
        return f"{self.element}{colon()}{state} — {self.detail}"


def _missing(names, available: set[str]) -> list[str]:
    return [n for n in dict.fromkeys(names) if n and n not in available]


def _absent(names: list[str]) -> str:
    return (tr("champ absent : ") if len(names) == 1 else tr("champs absents : ")) + ", ".join(names)


def adapt(saved: Saved, available: Mapping[str | None, set[str] | None]) -> tuple[Saved, list[Gap]]:
    """Garde du modèle ce que les données disponibles permettent de restituer.

    `available` : champs de la couche principale (clé None) et de chaque table complémentaire
    (clé : identifiant de la source ; valeur None si la table n'a pas été trouvée)."""
    gaps: list[Gap] = []
    main = available.get(None) or set()

    # tables complémentaires et jointures
    tables, fields_of = [], {None: main}
    for table in saved.tables:
        columns = available.get(table["id"])
        if columns is None:
            gaps.append(Gap(tr("Table « {0} »").format(table['name']), tr("introuvable dans le projet ; ses "
                                                             "graphiques et cartes de chiffres sont "
                                                             "retirés")))
            continue
        table = dict(table)
        lost = _missing([table.get("join_to")], main) + _missing([table.get("join_field")], columns)
        if lost:
            gaps.append(Gap(tr("Jointure de « {0} »").format(table['name']), _absent(lost) + tr(
                                        " ; la table ne suit plus le filtre "
                                                                                   "ni la sélection"),
                                        partial=True))
            table["join_field"] = table["join_to"] = None
        tables.append(table)
        fields_of[table["id"]] = columns

    # carte
    choice = saved.choice
    if choice is not None and choice.template != NO_MAP:
        lost = _missing([choice.variable, choice.denominator, choice.color, choice.color_denominator,
                         *(choice.series or [])], main)
        if lost:
            gaps.append(Gap(tr("Carte « {0} »").format(choice.variable), _absent(lost) + tr(
                                        " ; une autre variable est proposée")))
            choice = None

    # cartes de chiffres
    cards = None
    if saved.cards is not None:
        cards = []
        for card in saved.cards:
            columns = fields_of.get(card.dataset or None)
            name = tr("Carte de chiffres « {0} »").format(card.label)
            if columns is None:
                gaps.append(Gap(name, tr("sa table complémentaire n'est pas disponible")))
                continue
            lost = _missing([card.field, card.numerator, card.denominator, card.previous,
                             card.previous_denominator], columns)
            if lost:
                gaps.append(Gap(name, _absent(lost)))
                continue
            cards.append(card)
    kept_cards = {c.id for c in cards} if cards is not None else None

    # graphiques
    charts, kept_index = [], {}
    for position, options in enumerate(saved.charts):
        options = copy.deepcopy(options)
        name = tr("Graphique « {0} »").format(options.get('title') or default_title(options))
        columns = fields_of.get(options.get("dataset") or None)
        if columns is None:
            gaps.append(Gap(name, tr("sa table complémentaire n'est pas disponible")))
            continue
        indicator = options.get("indicator")
        if kept_cards is not None and indicator and indicator != "n" and indicator not in kept_cards:
            gaps.append(Gap(name, tr("la carte de chiffres qu'il représente n'est pas restituée")))
            continue
        lost = _missing(chart_fields(options), columns)
        if not lost:
            kept_index[position] = len(charts)
            charts.append(options)
            continue
        kind = kind_of(options)
        core = _missing([options.get("category"), options.get("left"), options.get("right")], columns)
        if core:
            gaps.append(Gap(name, _absent(lost)))
            continue
        if kind in SERIES_KINDS:
            options["series"] = [s for s in options.get("series") or [] if s.get("field") in columns]
            enough = bool(options["series"])
        else:                                   # pyramide par paires de champs
            options["bands"] = [b for b in options.get("bands") or []
                                if b.get("left") in columns and b.get("right") in columns]
            enough = bool(options["bands"])
        gaps.append(Gap(name, _absent(lost) + ("" if enough else tr(" ; trop peu de valeurs restantes")),
                        partial=enough))
        if enough:
            kept_index[position] = len(charts)
            charts.append(options)

    # filtres, citations, rôles
    filters = [f for f in saved.filter_fields if f in main]
    for name in saved.filter_fields:
        if name not in main:
            gaps.append(Gap(tr("Filtre « {0} »").format(name), tr("champ absent")))
    citation = saved.citation_field if saved.citation_field in main else None
    if saved.citation_field and citation is None:
        gaps.append(Gap(tr("Sources citées"), tr("champ absent : {0}").format(saved.citation_field)))
    chart_category = saved.chart_category if saved.chart_category in main else None
    decor = []
    for item in saved.decor:                            # filtres et tableaux posés dans un onglet
        if item["type"] in ("filter", "table"):
            dataset = item["options"].get("dataset")
            label = tr("Filtre") if item["type"] == "filter" else tr("Tableau")
            fields = item["options"].get("fields", [])
            if dataset not in fields_of:
                gaps.append(Gap(f"{label} « {', '.join(fields)} »", tr("table introuvable ; élément retiré")))
                continue
            kept = [f for f in fields if f in fields_of[dataset]]
            if len(kept) < len(fields):
                lost = _absent([f for f in fields if f not in fields_of[dataset]])
                gaps.append(Gap(f"{label} « {', '.join(fields)} »",
                                lost + ("" if kept else tr(" ; élément retiré")), partial=bool(kept)))
            if not kept:
                continue
            item = {**item, "options": {**item["options"], "fields": kept}}
        if item["type"] == "map":                       # carte supplémentaire : ses champs
            lost = _missing([item["options"].get("field"), item["options"].get("denominator")], main)
            if lost:
                label = item["options"].get("title") or item["options"].get("field")
                gaps.append(Gap(tr("Carte « {0} »").format(label), _absent(lost)))
                continue
        decor.append(item)

    renamed = _chart_ids(saved, kept_index, chart_category is not None)
    tabs, frames = _retarget(saved, renamed, gaps)
    return replace(saved, tabs=tabs, frames=frames, choice=choice, cards=cards, charts=charts,
                   filter_fields=filters,
                   table_fields=[f for f in saved.table_fields if f in main],
                   citation_field=citation, chart_category=chart_category, tables=tables, decor=decor,
                   roles={n: r for n, r in saved.roles.items() if n in main},
                   confirmed={n for n in saved.confirmed if n in main}), gaps


def _chart_id(number: int) -> str:
    return "chart" if number == 1 else f"chart-{number}"


def _chart_ids(saved: Saved, kept: dict[int, int], category_kept: bool) -> dict[str, str | None]:
    """Ancien identifiant de graphique → nouveau (None : le graphique a disparu). Les graphiques sont
    numérotés à la suite, le premier étant celui « par catégorie » quand il existe."""
    before, after = int(bool(saved.chart_category)), int(category_kept)
    out: dict[str, str | None] = {}
    if before:
        out["chart"] = "chart" if category_kept else None
    for position in range(len(saved.charts)):
        new = kept.get(position)
        out[_chart_id(position + 1 + before)] = None if new is None else _chart_id(new + 1 + after)
    return out


def _retarget(saved: Saved, renamed: dict[str, str | None], gaps: list[Gap]) -> tuple[list[dict], dict]:
    """Onglets et cadres suivent les nouveaux identifiants ; un onglet vidé est retiré."""
    tabs = []
    for tab in saved.tabs:
        had = list(tab["components"])
        kept = [renamed.get(c, c) for c in had if renamed.get(c, c) is not None]
        if had and not kept:
            gaps.append(Gap(tr("Onglet « {0} »").format(tab['title']), tr(
                                        "plus aucun élément ; onglet retiré")))
            continue
        tabs.append({**tab, "components": kept})
    alive = {tab["id"] for tab in tabs} | ({p for p in saved.frames} if not saved.tabs else set())
    frames = {}
    for page, items in saved.frames.items():
        if page not in alive:
            continue
        frames[page] = {renamed[c] if c in renamed else c: frame for c, frame in items.items()
                        if renamed.get(c, c) is not None}
    return tabs, frames


def summary(gaps: list[Gap]) -> str:
    if not gaps:
        return tr("Tout le modèle est restitué.")
    lost = sum(not g.partial for g in gaps)
    return (tr("{0} élément(s) non restitué(s), {1} en partie, faute des données nécessaires :\n").format(
                lost,
                len(gaps) - lost) + "\n".join(f"• {g}" for g in gaps))


# ---- images d'un modèle : chemins relatifs au fichier du modèle, pour changer de poste

def relative_images(components: list, folder: str, metadata: dict | None = None) -> None:
    """À l'enregistrement : chemin de chaque image relatif au dossier du modèle quand c'est possible
    (même lecteur), pour que le modèle et ses images puissent être copiés ensemble ailleurs."""
    import os

    def relative(file: str) -> str:
        if not os.path.isabs(file):
            return file
        try:
            return os.path.relpath(file, folder).replace("\\", "/")
        except ValueError:                              # autre lecteur : chemin absolu gardé
            return file

    for component in components:
        if component.type == "image" and component.options.get("file"):
            component.options["file"] = relative(component.options["file"])
    header = metadata.get("header") if metadata else None
    if header and header.get("logo"):
        metadata["header"] = dict(header, logo=relative(header["logo"]))


def locate_images(decor: list[dict], folder: str, exists) -> tuple[list[dict], list[Gap]]:
    """À l'application : retrouve chaque image par son chemin relatif au modèle, son chemin absolu,
    puis son nom seul à côté du modèle. Une image introuvable garde sa tuile et est signalée."""
    import os
    found, gaps = [], []
    for item in decor:
        item = copy.deepcopy(item)
        file = item["options"].get("file", "") if item["type"] == "image" else ""
        if file:
            tries = [file] if os.path.isabs(file) else [os.path.join(folder, file)]
            tries.append(os.path.join(folder, os.path.basename(file)))
            hit = next((t for t in tries if exists(t)), None)
            if hit:
                item["options"]["file"] = os.path.normpath(hit)
            else:
                gaps.append(Gap(tr("Image « {0} »").format(os.path.basename(file)), tr(
                                        "introuvable : copiez-la à côté du "
                                                                          "modèle ou choisissez-la dans la "
                                                                          "section Mise en page"), True))
        found.append(item)
    return found, gaps


def locate_logo(header: dict, folder: str, exists) -> tuple[dict, list[Gap]]:
    """Comme `locate_images`, pour le logo de l'en-tête ; introuvable, il est retiré et signalé."""
    if not header.get("logo"):
        return header, []
    item = {"type": "image", "options": {"file": header["logo"]}}
    found, gaps = locate_images([item], folder, exists)
    if gaps:
        return {k: v for k, v in header.items() if k != "logo"}, [
            Gap(tr("Logo de l'en-tête"), tr("introuvable : choisissez-le à nouveau"), True)]
    return dict(header, logo=found[0]["options"]["file"]), []
