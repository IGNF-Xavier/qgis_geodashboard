"""Proposition automatique d'un dashboard à partir de couches statistiques normalisées (avec QGIS).

Règles, toutes modifiables ici et rien de plus qu'une proposition que l'assistant laisse retoucher :
- la couche de territoires la plus riche devient la couche principale (carte, cartes d'indicateurs,
  graphiques par entité, tableau) ; les autres couches de territoires deviennent des tables ;
- chaque table longue (pays) donne un onglet : ses statistiques sont rangées par thème (début de libellé
  commun avant « : »), chaque thème devient un graphique en barres ; les paires « Male … / Female … »
  deviennent une pyramide ; les totaux ne sont pas tracés mais remontés dans les « Repères nationaux » ;
- un onglet « Sources » reprend la citation de chaque source rencontrée.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import QgsFeature, QgsField, QgsVectorLayer, QgsWkbTypes
from qgis.PyQt.QtCore import QMetaType

from ..core.forms import PIE_MAX, display_for, is_years
from ..core.i18n import colon, tr
from .curation import Curation
from .normalise import Result, save
from .profile import Profile, Themes, load_profile
from .reader import short_label

MAX_PAGES = 18
MAX_LANDMARKS = 17
MAP_HEIGHT = 12  # rangées de la carte proposée
MANY_ENTITIES = 20  # au-delà, un graphique par entité ne montre que les premières


@dataclass
class Table:
    key: str
    title: str
    layer: QgsVectorLayer
    kind: str  # "large", "longue" ou "derivee"
    citations: dict[str, str] = field(default_factory=dict)
    raw: str = ""  # nom d'origine de la couche (pour la curation)
    full: dict[str, str] = field(default_factory=dict)  # champ -> libellé complet (couches larges)


@dataclass
class Proposal:
    dashboard: object
    layers: dict[str, QgsVectorLayer]
    notes: list[str] = field(default_factory=list)


def _rows(layer: QgsVectorLayer) -> list[dict]:
    names = [f.name() for f in layer.fields() if f.name() != "fid"]
    return [
        {n: f[n] if f[n] == f[n] and str(f[n]) != "NULL" else None for n in names}
        for f in layer.getFeatures()
    ]


def _derived(
    path: Path, key: str, fields: list[tuple[str, bool]], rows: list[list], first: bool
) -> QgsVectorLayer:
    layer = QgsVectorLayer("None", key, "memory")
    layer.dataProvider().addAttributes(
        [QgsField(n, QMetaType.Type.Double if num else QMetaType.Type.QString) for n, num in fields]
    )
    layer.updateFields()
    features = []
    for row in rows:
        feature = QgsFeature(layer.fields())
        feature.setAttributes(row)
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return save(Result(layer, "longue", key), path, first)


def split_groups(
    rows: list[dict], measure: str, themes: Themes | None = None
) -> tuple[list[tuple[str, list[dict]]], list[dict]]:
    """Statistiques d'une table longue rangées par thème. Retourne (thèmes, totaux)."""
    rules = themes or Themes()
    cut = rules.separator
    words = tuple(w.lower() for w in rules.total_words)
    kept = [r for r in rows if r.get(measure) is not None]
    grouped: dict[str, list[dict]] = {}
    for row in kept:
        head = row["Libelle"].split(cut, 1)[0] if cut in row["Libelle"] else ""
        grouped.setdefault(head, []).append(row)
    loose = [
        r for head, items in grouped.items() if head == "" or len(items) < rules.min_group for r in items
    ]
    found = [(head, items) for head, items in grouped.items() if head != "" and len(items) >= rules.min_group]
    if len(loose) >= rules.min_group:
        found.append(("", loose))
    totals: list[dict] = []
    out = []
    for head, items in found:
        rest = sum(abs(r[measure]) for r in items)
        details = []
        for row in items:
            tail = row["Libelle"].split(cut, 1)[-1].strip().lower()
            is_total = (
                tail.startswith(words)
                or row["Libelle"].strip().lower().startswith(words)
                or (len(items) >= 4 and rest and abs(row[measure]) >= rules.dominant_share * rest)
            )
            (totals if is_total and measure == "Valeur" else details).append(row)
        if len(details) >= rules.min_group:
            out.append((head, details))
    return out, totals


def _pyramid(rows: list[dict], themes: Themes | None = None):
    """Paires de libellés qui se répondent (profil : `themes.pairs`) : (âge, gauche, droite),
    lignes consommées,
    et la paire retenue (None s'il n'y en a pas)."""
    rules = themes or Themes()
    for pair in rules.pairs:
        left_re, right_re = re.compile(pair.left, re.IGNORECASE), re.compile(pair.right, re.IGNORECASE)
        left: dict[str, dict] = {}
        right: dict[str, dict] = {}
        for row in rows:
            if row.get("Valeur") is None:
                continue
            label = row["Libelle"].strip()
            for pattern, target in ((left_re, left), (right_re, right)):
                match = pattern.match(label)
                if match:
                    target[match.group(match.lastindex or 0).strip()] = row
        ages = [a for a in left if a in right]
        if len(ages) >= rules.min_group:
            used = {int(left[a]["Rang"]) for a in ages} | {int(right[a]["Rang"]) for a in ages}
            clean = re.compile(pair.strip, re.IGNORECASE) if pair.strip else None
            return (
                [
                    ((clean.sub("", a) if clean else a) or a, left[a]["Valeur"], right[a]["Valeur"])
                    for a in ages
                ],
                used,
                pair,
            )
    return [], set(), None


def merge_territories(
    members: list[Table], path: Path, limit: int = 58, curation: Curation | None = None
) -> tuple[QgsVectorLayer, list[str]]:
    """Réunit en une couche les couches de territoires qui décrivent les mêmes entités (jointure par nom).

    Un nom de colonne présent dans plusieurs couches reçoit l'année de sa couche, ou à défaut son numéro."""
    members = sorted(members, key=lambda t: (-len(t.layer.fields()), t.key))
    seen: dict[str, int] = {}
    for table in members:
        for f in table.layer.fields():
            if f.name() not in ("fid", "Entite"):
                seen[f.name()] = seen.get(f.name(), 0) + 1
    cur = curation or Curation()
    columns: list[tuple[str, int, str]] = []
    for position, table in enumerate(members):
        year = re.search(r"(19|20)\d\d", table.title)
        tag = year.group(0) if year else table.key
        for f in table.layer.fields():
            if f.name() in ("fid", "Entite") or not cur.wanted(f.name()):
                continue
            percent = f.name().endswith(" (%)")
            full = table.full.get(f.name(), f.name())
            base = full[:-4] if full.endswith(" (%)") else full
            label = (cur.exact(base) or cur.translate(f.name().removesuffix(" (%)"), record=False)) + (
                " (%)" if percent else ""
            )
            name = (
                label
                if seen[f.name()] == 1
                else (f"{label[:-4]} [{tag}] (%)" if label.endswith(" (%)") else f"{label} [{tag}]")
            )
            while name in [c[0] for c in columns]:
                name += "'"
            columns.append((name, position, f.name()))
    notes = []
    if len(columns) > limit:
        notes.append(tr("{0} champ(s) non repris (limite de {1}).").format(
                         len(columns) - limit,
                         limit))
        columns = columns[:limit]
    head = members[0].layer
    by_entity = [{feature["Entite"]: feature for feature in t.layer.getFeatures()} for t in members]
    layer = QgsVectorLayer(
        f"{QgsWkbTypes.displayString(head.wkbType())}?crs={head.crs().authid()}", "principale", "memory"
    )
    layer.dataProvider().addAttributes(
        [
            QgsField("Entite", QMetaType.Type.QString),
            *[QgsField(n, QMetaType.Type.Double) for n, *_ in columns],
        ]
    )
    layer.updateFields()
    features = []
    for entity, base in by_entity[0].items():
        feature = QgsFeature(layer.fields())
        feature.setGeometry(base.geometry())
        values = []
        for _name, position, original in columns:
            row = by_entity[position].get(entity)
            value = row[original] if row is not None else None
            values.append(value if isinstance(value, float) else None)
        feature.setAttributes([entity, *values])
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return save(Result(layer, "large", "principale"), path, True), notes


YEAR = re.compile(r"(?:19|20)\d\d")
TAGGED = re.compile(r"^(.*) \[((?:19|20)\d\d)\]( \(%\))?$")


def _year(text: str) -> str:
    found = YEAR.findall(text)
    return found[-1] if found else ""


def _key(label: str) -> str:
    """Clé de rapprochement entre années : l'année et les nombres entre parenthèses (« dont 1512 hommes »)
    ne distinguent pas une statistique."""
    return re.sub(r"\([^)]*\d[^)]*\)", "(#)", YEAR.sub("#", label))


def _same_as_value(rows: list[dict]) -> bool:
    """Le pourcentage recopie la valeur (la livraison range parfois une part dans les deux champs) : un
    second graphique identique n'apporterait rien."""
    both = [r for r in rows if r.get("Pourcentage") is not None]
    return bool(both) and all(
        r.get("Valeur") is not None and abs(r["Valeur"] - r["Pourcentage"]) < 1e-9 for r in both
    )


def _family(title: str) -> str:
    return re.sub(r"\s+", " ", YEAR.sub("#", title)).strip()


def _ordered(labels: list[str]) -> bool:
    """Des libellés qui se suivent (tranches d'âge, années) : l'ordre compte, on ne trie pas."""
    return sum(1 for x in labels if re.search(r"\d", x)) >= 0.6 * len(labels)


@dataclass
class Item:
    """Un graphique à placer : sa largeur, sa hauteur et ses options."""

    options: dict
    bars: int
    series: int = 1
    kind: str = "chart"
    wide: bool = False

    def height(self) -> int:
        """Rangées de 40 px (10 px d'écart) nécessaires au contenu, pour ne pas laisser de blanc sous les
        barres ; au-delà, la tuile défile."""
        if self.options.get("display") in ("pie", "line"):
            return 6 if self.options["display"] == "pie" else 7
        if self.options.get("kind") == "pyramid":
            pixels = 100 + 22 * self.bars
        else:
            line = 22 if self.series == 1 else 8 + 16 * self.series
            pixels = 70 + (24 if self.series > 1 else 0) + line * min(self.bars, 60)
        return max(4, min(TALL, (pixels + 10 + 49) // 50))


TALL = 14  # rangées : hauteur maximale d'un graphique proposé


def place(items: list[Item], top: int = 0, left: int = 0, width: int = 12) -> list[tuple]:
    """Deux colonnes remplies au plus court (aucun trou entre les graphiques) ; un graphique seul, ou une
    zone étroite, prend toute la largeur donnée."""
    columns = 1 if len(items) < 2 or width < 10 else 2
    size = width // columns
    bottoms = [top] * columns
    tiles = []
    for item in items:
        k = bottoms.index(min(bottoms))
        h = item.height()
        tiles.append((item, (left + k * size, bottoms[k], size, h)))
        bottoms[k] += h
    return tiles


def _about(
    title: str,
    main: Table,
    tables: list[Table],
    page_titles: list[str],
    notes: list[str],
    curation: Curation,
    profile: Profile,
) -> tuple:
    """Onglet d'accueil : faits clés et texte mis en forme, déduits de ce que contient la proposition."""
    years = sorted({int(y) for t in tables for y in YEAR.findall(t.title)})
    count = main.layer.featureCount()
    facts = [tr("Territoire : {0} entités").format(count), tr(
                                        "Couches statistiques normalisées : {0}").format(
                                                  len(tables))]
    if years:
        facts.append(
            tr("Périodes : {0} à {1}").format(years[0], years[-1]) if years[0] != years[-1] else tr(
                                        "Année : {0}").format(
                                                                                     years[0])
        )
    facts.append(tr("Source principale : {0}").format(profile.source_name))
    intro = curation.intro or (
        tr("Dashboard proposé automatiquement à partir des couches statistiques de la livraison : les "
           "couches de territoires sont réunies, les années comparées, les tableaux nationaux rangés "
           "par thème.")
    )
    lines = [f"## {title}", intro, "### Thèmes"]
    lines += [f"- **{name}**" for name in page_titles[:12]] or [tr("- **Territoires**")]
    lines += [
        "### Lecture",
        tr("Les cartes et graphiques par entité suivent le filtre ; les chiffres nationaux ne dépendent "
           "pas de la sélection. Les graphiques à deux séries comparent les années."),
        "### Limites",
    ]
    if not curation.glossary and not curation.words:
        lines.append(
            tr("- Proposition automatique : libellés d'origine (anglais), thèmes déduits du début des "
               "libellés")
        )
    if tr("Repères nationaux") in page_titles:
        lines.append(tr("- Les totaux sont rassemblés dans l'onglet **Repères nationaux**"))
    lines += [f"- {note}" for note in [*curation.limits, *notes]]
    lines.append(tr("- Sources et citations : voir l'onglet **Sources**"))
    return (
        "about",
        tr("Accueil"),
        [
            (
                "about-facts",
                "text",
                {"style": "facts", "text": "\n".join(facts), "align": "left"},
                (0, 0, 12, 2),
            ),
            (
                "about-text",
                "text",
                {"style": "markdown", "text": "\n".join(lines), "align": "left"},
                (0, 2, 12, 9),
            ),
        ],
    )


def build(
    tables: list[Table],
    path: Path,
    title: str = tr("Dashboard statistique"),
    profile: Profile | None = None,
    curation: Curation | None = None,
) -> Proposal:
    """Assemble le dashboard. `path` : GeoPackage (distinct des couches normalisées) des tables dérivées.
    `curation` : traductions, titres, filtres et regroupements d'un pays (voir `curation.py`)."""
    from ..core.model import (
        Component,
        FieldSpec,
        Frame,
        Indicator,
        MapSpec,
        Page,
        Role,
        Source,
    )
    from ..core.templates import territorial_dashboard
    from ..core.territory import territory_label

    profile = profile or load_profile()[0]
    rules, cur = profile.themes, curation or Curation()
    translated = cur.translate

    def short(text: str) -> str:
        return cur.translate(text, record=False)  # mots du glossaire, sans noter le texte tronqué

    def named(row: dict, grouped: bool = True) -> str:
        """Nom de barre : traduction saisie du libellé complet (après « : »), sinon libellé court. Hors d'un
        thème (`grouped` faux), le thème est rappelé entre parenthèses pour que la barre reste lisible."""
        head, sep, tail = row["Libelle"].partition(rules.separator)
        if not sep:
            head, tail = "", row["Libelle"]
        name = cur.exact(tail.strip()) or short(row["Court"])
        return f"{name} ({translated(head.strip())})" if head and not grouped else name

    title = cur.title or title
    notes: list[str] = []
    wides = [t for t in tables if t.kind == "large"]
    if not wides:
        raise ValueError(
            tr("Il faut au moins une couche de territoires (avec géométrie) parmi les couches choisies.")
        )
    groups: dict[frozenset, list[Table]] = {}
    for table in wides:
        groups.setdefault(frozenset(f["Entite"] for f in table.layer.getFeatures()), []).append(table)
    members = max(groups.values(), key=lambda g: (len(g), g[0].layer.featureCount()))
    merged, extra = merge_territories(members, path, profile.max_fields, cur)
    main = Table(
        "principale",
        " + ".join(short_label(t.title) for t in members[:3]),
        merged,
        "large",
        {k: v for t in members for k, v in t.citations.items()},
    )
    notes += extra
    if len(members) > 1:
        notes.append(tr("{0} couches de territoires réunies par nom d'entité.").format(len(members)))
    consumed = {t.key for t in members}
    layers: dict[str, QgsVectorLayer] = {"s1": main.layer}
    first = [False]
    citations: dict[str, str] = dict(main.citations)
    source_notes: dict[str, list[str]] = {"s1": []}
    titles: dict[str, str] = {}  # identifiant de table -> nom lisible (ligne « Source : … »)
    landmarks: list[tuple[str, float]] = []

    def derive(key: str, fields: list[tuple[str, bool]], rows: list[list], name: str = "") -> str:
        titles[key] = name or key
        layers[key] = _derived(path, key, fields, rows, first[0])
        first[0] = False
        return key

    def bars(key: str, head: str, label: str, rows: list[tuple[str, float]], unit: str,
             totals: list[float] | None = None) -> Item:
        """Graphique d'un thème : camembert pour les parts d'un tout, courbe pour des années, sinon des
        barres triées par valeur (sauf libellés qui se suivent)."""
        display = display_for([r[0] for r in rows], [r[1] for r in rows], unit.strip() == "(%)", totals or [])
        if display == "line":
            rows = sorted(rows, key=lambda r: r[0])
        elif not _ordered([r[0] for r in rows]):
            rows = sorted(rows, key=lambda r: -abs(r[1]))
        rows = rows[: rules.max_bars]
        derive(key, [("Court", False), ("Valeur", True)], [[a, b] for a, b in rows], head + unit)
        options = {
            "kind": "grouped",
            "dataset": key,
            "category": "Court",
            "title": head + unit,
            "series": [{"label": label, "field": "Valeur"}],
        }
        if display != "bars":
            options["display"] = display
        return Item(options, len(rows))

    # -- familles de tables nationales : mêmes tables à des années différentes
    families: dict[str, list[Table]] = {}
    for table in tables:
        if table.key not in consumed and table is not main and table.kind == "longue":
            families.setdefault(_family(table.title), []).append(table)
    units: list[dict] = []
    index = 0
    for fam_key, members_ in families.items():
        members_.sort(key=lambda t: _year(t.title))
        latest = members_[-1]
        per_year = []
        for table in members_:
            citations.update(table.citations)
            rows = [r for r in _rows(table.layer) if cur.wanted(r["Libelle"])]
            per_year.append((table, _year(table.title) or table.key, rows))
        items: list[Item] = []
        unit = {
            "key": fam_key,
            "title": cur.layer_title(*(n for t in members_ for n in (t.title, t.raw)))
            or short_label(translated(YEAR.sub("", latest.title).strip(" -_") or latest.title)),
            "names": [n for t in members_ for n in (t.title, t.raw) if n],
            "items": items,
            "dataset": None,
            "cards": [],
        }
        found: dict[str, dict] = {}
        for table, year, rows in per_year:
            dataset = f"d{index}"
            index += 1
            layers[dataset] = table.layer
            titles[dataset] = f"{unit['title']} ({year})" if len(per_year) > 1 and year else unit["title"]
            source_notes[dataset] = list(table.citations.values())
            if table is latest:
                unit["dataset"] = dataset
            for rule in cur.card_rules:  # statistiques montrées en cartes d'indicateurs
                taken = [
                    r
                    for r in rows
                    if (r.get("Valeur") is not None or r.get("Pourcentage") is not None)
                    and rule.takes((r["Libelle"], named(r, False)), tuple(unit["names"]))
                ]
                if taken:
                    if table is latest:
                        unit["cards"] += [(named(r, False), r, rule.page, year) for r in taken]
                    gone = {id(r) for r in taken}
                    rows = [r for r in rows if id(r) not in gone]
            pairs, used, pair = _pyramid(rows, rules)
            if pairs:
                key = derive(
                    f"{dataset}_age",
                    [("Age", False), (tr("Hommes"), True), (tr("Femmes"), True)],
                    [[short(a), m, f] for a, m, f in pairs],
                    tr("{0} : par âge ({1})").format(unit['title'], year),
                )
                label = f" ({year})" if len(per_year) > 1 and year else ""
                items.append(
                    Item(
                        {
                            "kind": "pyramid",
                            "dataset": key,
                            "category": "Age",
                            "left": tr("Hommes"),
                            "right": tr("Femmes"),
                            "leftLabel": pair.left_label,
                            "rightLabel": pair.right_label,
                            "title": tr("{0} : par âge{1}").format(unit['title'], label),
                        },
                        len(pairs),
                    )
                )
                rows = [r for r in rows if int(r["Rang"]) not in set(used)]
            for measure, _suffix in (("Valeur", ""), ("Pourcentage", " (%)")):
                rows_m = rows
                for rule in cur.chart_rules:  # graphiques composés par la curation
                    taken = [
                        r
                        for r in rows_m
                        if r.get(measure) is not None
                        and rule.takes((r["Libelle"], named(r, False)), tuple(unit["names"]))
                    ]
                    if len(taken) >= 2 and not (measure == "Pourcentage" and _same_as_value(taken)):
                        cur.produced.add(rule.title)
                        found.setdefault((measure, "rule:" + rule.title), {"head": rule.title, "years": {}})[
                            "years"
                        ][year] = [{**r, "Court": named(r, False)} for r in taken]
                        gone = {id(r) for r in taken}
                        rows_m = [r for r in rows_m if id(r) not in gone]
                themes, totals = split_groups(rows_m, measure, rules)
                for head, details in themes[: rules.max_groups]:
                    if measure == "Pourcentage" and _same_as_value(details):
                        continue
                    named_rows = [{**r, "Court": named(r, bool(head))} for r in details]
                    theme_ = found.setdefault((measure, YEAR.sub("#", head)), {"head": head, "years": {}})
                    theme_["years"][year] = named_rows
                    if measure == "Valeur":                  # reconnaît les parts d'un total
                        theme_.setdefault("totals", {})[year] = [
                            r[measure] for r in totals if r.get(measure) is not None]
                if table is latest:
                    known = {r["Rang"] for r in totals}
                    totals += [
                        r
                        for r in rows
                        if r["Rang"] not in known
                        and r.get("Valeur") is not None
                        and r["Libelle"]
                        .strip()
                        .lower()
                        .startswith(tuple(w.lower() for w in rules.total_words))
                    ]
                    landmarks += [
                        (f"{named({**r, 'Court': short_label(r['Libelle'])}, False)} · {unit['title']}",
                         r[measure])
                        for r in totals[:3]
                        if measure == "Valeur"
                    ]
        for (measure, _norm), theme in found.items():
            suffix = " (%)" if measure == "Pourcentage" else ""
            head = translated(theme["head"]) if theme["head"] else unit["title"]  # déjà traduit
            years = sorted(theme["years"])
            if len(years) >= 2:  # comparaison entre années
                nk = _key
                values = {y: {nk(r["Court"]): r[measure] for r in theme["years"][y]} for y in years}
                texts: dict[str, set] = {}
                for y in years:
                    for r in theme["years"][y]:
                        texts.setdefault(nk(r["Court"]), set()).add(r["Court"])
                shown_name = {nk(r["Court"]): r["Court"] for y in years for r in theme["years"][y]}
                shown_name.update({nk(r["Court"]): r["Court"] for r in theme["years"][years[-1]]})
                clean = {
                    k: (
                        v
                        if len(texts[k]) == 1
                        else re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\d[^)]*\)", "", YEAR.sub("", v))).strip(
                            " ,:-"
                        )
                    )
                    for k, v in shown_name.items()
                }
                overlap = sum(1 for y in years[:-1] for k in values[y] if k in values[years[-1]])
                followed = list(dict.fromkeys(k for y in years for k in values[y]))
                if overlap and len(followed) <= PIE_MAX and is_years(years):   # évolution : une courbe
                    title_ = YEAR.sub("", head).strip(" ,:-") + suffix
                    key = derive(
                        f"c{index}_{len(items)}",
                        [("Annee", False), *[(f"S{n}", True) for n in range(len(followed))]],
                        [[y, *[values[y].get(c) for c in followed]] for y in years],
                        f"{title_}{colon()}{years[0]} à {years[-1]}",
                    )
                    index += 1
                    items.append(
                        Item(
                            {
                                "kind": "grouped",
                                "display": "line",
                                "dataset": key,
                                "category": "Annee",
                                "title": title_,
                                "series": [{"label": clean[c], "field": f"S{n}"}
                                           for n, c in enumerate(followed)],
                            },
                            len(years),
                            series=len(followed),
                        )
                    )
                    continue
                if overlap >= 3:
                    order = [nk(r["Court"]) for r in theme["years"][years[-1]]]
                    order += [k for y in years[:-1] for k in values[y] if k not in order]
                    if not _ordered(order):
                        order.sort(
                            key=lambda c: (
                                -sum(1 for y in years if values[y].get(c) is not None),
                                -abs(values[years[-1]].get(c) or 0),
                            )
                        )
                    order = order[: rules.max_bars]
                    shown = years[-3:]
                    key = derive(
                        f"c{index}_{len(items)}",
                        [("Court", False), *[(f"A_{y}", True) for y in shown]],
                        [[clean[c], *[values[y].get(c) for y in shown]] for c in order],
                        YEAR.sub("", head).strip(" ,:-") + suffix + colon() + " / ".join(shown),
                    )
                    index += 1
                    items.append(
                        Item(
                            {
                                "kind": "grouped",
                                "dataset": key,
                                "category": "Court",
                                "title": YEAR.sub("", head).strip(" ,:-") + suffix,
                                "series": [{"label": y, "field": f"A_{y}"} for y in shown],
                            },
                            len(order),
                            series=len(shown),
                        )
                    )
                    continue
            for y in years:
                rows_ = theme["years"][y]
                key = f"b{index}"
                index += 1
                label = y if len(years) > 1 and y else measure
                items.append(
                    bars(
                        key,
                        head + (f" ({y})" if len(years) > 1 and y else ""),
                        label,
                        [(r["Court"], r[measure]) for r in rows_],
                        suffix,
                        theme.get("totals", {}).get(y),
                    )
                )
        if items or unit["cards"]:
            units.append(unit)

    # -- couche principale : champs, carte, comparaisons d'années
    names = [f.name() for f in main.layer.fields() if f.name() not in ("fid", "Entite")]
    percents = [n for n in names if n.endswith("(%)")]
    values = [n for n in names if n not in percents]
    rows_main = _rows(main.layer)
    totals_of = {n: sum(r[n] for r in rows_main if isinstance(r[n], float)) for n in values}
    big = max(values, key=lambda n: abs(totals_of[n])) if values else (percents[0] if percents else None)
    color = percents[-1] if percents else None
    for wanted, setting in ((cur.map_size, "size"), (cur.map_color, "color")):
        if wanted:
            found_name = cur.pick(wanted, [*values, *percents])
            if found_name is None:
                notes.append(
                    tr("Carte : aucun champ ne correspond à « {0} » ({1}), choix automatique.").format(
                        wanted,
                        setting)
                )
            elif setting == "size":
                big = found_name
            else:
                color = found_name
    spec = (
        MapSpec(
            "colored_symbols",
            field=big,
            color=color,
            classification="quantile",
            classes=4,
            palette="sequential",
        )
        if big and color and big != color
        else MapSpec("proportional_symbols", field=big)
        if big
        else None
    )
    indicators = [
        Indicator(f"ind{i}", short_label(n), "sum", field=n, decimals=0)
        for i, n in enumerate(sorted(values, key=lambda n: -abs(totals_of[n]))[:3])
    ]
    indicators.append(Indicator("n", tr("Entités"), "count"))
    dashboard = territorial_dashboard(
        title,
        Source("s1", main.title),
        spec,
        indicators,
        table_fields=["Entite", *names[:7]],
        cards=[i.id for i in indicators],
    )
    tagged: dict[str, dict[str, str]] = {}
    for name in names:
        match = TAGGED.match(name)
        if match:
            tagged.setdefault(match.group(1) + (match.group(3) or ""), {})[match.group(2)] = name
    compared = {f for years in tagged.values() if len(years) >= 2 for f in years.values()}
    main_items: list[Item] = []
    for base, years in tagged.items():
        if len(years) >= 2:
            shown = sorted(years)[-3:]
            main_items.append(
                Item(
                    {
                        "kind": "grouped",
                        "category": "Entite",
                        "title": base.replace("(%)", "").strip() + (" (%)" if base.endswith("(%)") else ""),
                        "series": [{"label": y, "field": years[y]} for y in shown],
                    },
                    main.layer.featureCount(),
                    series=len(shown),
                )
            )
    already = {i.field for i in indicators if i.field} | {big}  # déjà sur la carte ou en carte
    for name in (*values, *percents):
        if name in compared or name in already:
            continue
        many = main.layer.featureCount() > MANY_ENTITIES    # la page ne montre alors que les premières
        main_items.append(
            Item(
                {
                    "kind": "grouped",
                    "category": "Entite",
                    "title": tr("{0} : les premières entités").format(name) if many else name,
                    "series": [{"label": short_label(name), "field": name}],
                },
                min(main.layer.featureCount(), 15) if many else main.layer.featureCount(),
            )
        )
    main_limit = cur.main_charts or cur.max_charts
    if len(main_items) > main_limit:
        notes.append(
            tr("Territoires : {0} graphique(s) par entité au-delà de la limite.").format(
                len(main_items) - main_limit)
        )
    main_items = main_items[:main_limit]

    # -- pages : tables nationales regroupées (curation) ou une page par famille
    pages: list[dict] = [
        {
            "id": "main",
            "title": cur.layer_title(tr("Territoires")) or tr("Territoires"),
            "head": [("filter", {"fields": ["Entite"]}, (0, 0, 3, 2))],
            "items": main_items,
            "cards": True,
        }
    ]
    by_tab: dict[str, dict] = {}
    for unit in units:
        tab = cur.tab_of(*unit["names"])
        if tab is None:
            pages.append(
                {"id": f"p{len(pages)}", "title": unit["title"], "items": unit["items"], "units": [unit]}
            )
        elif tab.title in by_tab:
            by_tab[tab.title]["items"] += unit["items"]
            by_tab[tab.title]["units"].append(unit)
        else:
            by_tab[tab.title] = {
                "id": f"p{len(pages)}",
                "title": tab.title,
                "items": list(unit["items"]),
                "units": [unit],
            }
            pages.append(by_tab[tab.title])
    for unit in units:  # cartes d'indicateurs : onglet de la règle ou de la couche
        for label, row, wanted, year in unit["cards"]:
            home = next((p for p in pages if wanted and p["title"] == wanted), None) or next(
                p for p in pages if unit in p.get("units", [])
            )
            home.setdefault("cards_of", []).append(
                (f"{label} ({year})" if year and year not in label and year.isdigit() else label, row)
            )
    for page in pages:
        if page["id"] != "main" and len(page["items"]) > cur.max_charts:
            notes.append(
                tr("Onglet « {0} » : {1} graphique(s) au-delà de la limite, non repris.").format(
                    page['title'],
                    len(page['items']) - cur.max_charts)
            )
            page["items"] = page["items"][: cur.max_charts]
    pages = [p for i, p in enumerate(pages) if i < MAX_PAGES - 5]

    # -- tuiles
    counters = {"chart": 0, "filter": 0}

    def next_id(kind: str) -> str:
        counters[kind] += 1
        return kind if (kind, counters[kind]) == ("chart", 1) else f"{kind}-{counters[kind]}"

    final_pages: list[tuple[str, str, list]] = []
    card_ids = [c.id for c in dashboard.components if c.type == "indicator"]
    for page in pages:
        tiles: list = []
        top = page.get("offset", 0)
        made = page.get("cards_of", [])
        if made:  # cartes en tête d'onglet, quatre par rangée
            key = f"k{len(final_pages)}"
            fields, values_row, inds = [], [], []
            for n, (label, row) in enumerate(made):
                percent = row.get("Valeur") is None
                value = row["Pourcentage"] if percent else row["Valeur"]
                fields.append((f"C{n + 1}", True))
                values_row.append(value)
                inds.append(
                    Indicator(
                        f"card-ind-{len(final_pages)}-{n + 1}",
                        label,
                        "sum",
                        field=f"C{n + 1}",
                        unit="%" if percent else None,
                        dataset=key,
                        decimals=0 if abs(value) >= 100 or float(value).is_integer() else 1,
                    )
                )
            derive(key, fields, [values_row], page["title"] + tr(" : chiffres clés"))
            dashboard.indicators += inds
            for n, ind in enumerate(inds):
                tiles.append(
                    (
                        f"card-{len(final_pages)}-{n + 1}",
                        "indicator",
                        {"indicator": ind.id},
                        (3 * (n % 4), 2 * (n // 4), 3, 2),
                    )
                )
            top += 2 * ((len(inds) + 3) // 4)
        if page["id"] == "main":
            tiles.append((next_id("filter"), "filter", {"fields": ["Entite"]}, (0, 0, 3, 2)))
            tiles += [(cid, None, None, (3 + 2 * i, 0, 2, 2)) for i, cid in enumerate(card_ids[:4])]
            tiles += [("map", None, None, (0, 2, 7, MAP_HEIGHT)), ("legend", None, None, None)]
            beside, height = [], 0                       # à droite de la carte, puis dessous
            for item in page["items"]:
                if height >= MAP_HEIGHT - 3:
                    break
                beside.append(item)
                height += item.height()
            below = place(page["items"][len(beside):], 2 + max(MAP_HEIGHT, height))
            placed = place(beside, 2, 7, 5) + below
        else:
            placed = place(page["items"], top)
        for item, frame in placed:
            tiles.append((next_id("chart"), "chart", item.options, frame))
        final_pages.append((page["id"], page["title"], tiles))

    # -- repères nationaux
    reperes: list = []
    seen_marks: set = set()
    landmarks = [m for m in landmarks if (m[0].casefold(), m[1]) not in seen_marks
                 and not seen_marks.add((m[0].casefold(), m[1]))]
    if landmarks:
        landmarks = landmarks[:MAX_LANDMARKS]
        fields = [(f"R{n + 1}", True) for n in range(len(landmarks))]
        derive("reperes", fields, [[v for _l, v in landmarks]], tr("Repères nationaux"))
        for number, (label, _v) in enumerate(landmarks):
            reperes.append(
                Indicator(f"rep{number}", label, "sum", field=f"R{number + 1}", decimals=0, dataset="reperes")
            )
        places = [(x, y, 4, 2) for y in range(0, 12, 2) for x in (0, 4, 8)]
        final_pages.append(
            (
                tr("repères"),
                tr("Repères nationaux"),
                [
                    (f"indicator-{5 + i}", "indicator", {"indicator": ind.id}, places[i])
                    for i, ind in enumerate(reperes)
                ],
            )
        )
        dashboard.indicators += reperes
        added = [f"indicator-{5 + i}" for i in range(len(reperes))]
        for interaction in dashboard.interactions:
            if "indicator-4" in interaction.targets:
                at = interaction.targets.index("indicator-4") + 1
                interaction.targets[at:at] = added
    final_pages.insert(
        0,
        _about(title, main, tables, [t for pid, t, _x in final_pages if pid != "main"], notes, cur, profile),
    )
    final_pages.append(("table", tr("Tableau"), [("table", None, None, (0, 0, 12, 14))]))
    final_pages.append(("sources", tr("Sources"), [("sources", None, None, (0, 0, 12, 15))]))

    # -- assemblage
    for key in layers:
        if key != "s1":
            dashboard.sources.append(Source(key, titles.get(key, key)))
    dashboard.pages = []
    for page_id, page_title, tiles in final_pages:
        page = Page(page_id, page_title, [cid for cid, *_ in tiles])
        page.frames = {cid: Frame(*frame) for cid, _k, _o, frame in tiles if frame}
        dashboard.pages.append(page)
        dashboard.components += [Component(cid, kind, options) for cid, kind, options, _f in tiles if kind]
    for field_ in main.layer.fields():
        if field_.name() != "fid":
            role = (
                Role.NAME
                if field_.name() == "Entite"
                else Role.RATE
                if field_.name().endswith("(%)")
                else Role.COUNT
            )
            label = territory_label(n for t in members for n in (t.raw, t.title)) \
                if field_.name() == "Entite" else ""
            dashboard.fields.append(FieldSpec("s1", field_.name(), role, confirmed_by_user=True,
                                              label=label))
    for src in dashboard.sources:
        src.notes = (source_notes.get(src.id) or [])[:40]
    source_lines = [f"{sid} : {text}" for sid, text in sorted(citations.items())][:80]
    dashboard.sources[0].notes = [*source_lines, profile.delivery_note]
    return Proposal(dashboard, layers, notes)
