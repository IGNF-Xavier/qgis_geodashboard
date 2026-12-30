"""Fichier de curation : le jugement éditorial d'un pays, hors du code (JSON, sans QGIS).

La proposition automatique de dashboard lit les libellés tels que la livraison les donne (anglais, longs).
Un fichier de curation, propre à un pays ou à un projet, y met ce qu'une machine ne devine pas :

    {
      "title": "Freedonie : population et travail",
      "intro": "Texte d'introduction de l'onglet Accueil.",
      "glossary": {"Mining and quarrying": "Mines et carrières"},      # libellé entier -> traduction
      "words": {"refugees": "réfugiés", "Total": "Total"},             # mot ou groupe de mots -> traduction
      "layers": {"Labor Market Country": "Marché du travail"},          # nom de couche (expression) -> titre
      "drop": ["Net migration"],                                        # statistiques écartées (expressions)
      "keep": [],                                          # si renseigné : seules celles-ci restent
      "tabs": [{"title": "Travail", "layers": ["Labor Market", "Employment"]}],   # onglets regroupés
      "limits": ["Les taux concernent la population active."],         # puces de la section Limites
      "maxChartsPerPage": 8
    }

Tout est facultatif. Une clé invalide est ignorée avec un message, jamais une erreur."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..core import files
from ..core.i18n import colon, tr


@dataclass(frozen=True)
class Tab:
    title: str
    layers: tuple[str, ...]


@dataclass(frozen=True)
class ChartRule:
    """Regroupe des statistiques de thèmes différents dans un même graphique."""

    title: str
    match: tuple[str, ...]
    layers: tuple[str, ...] = ()

    def takes(self, row_texts: tuple[str, ...], layer_names: tuple[str, ...]) -> bool:
        if self.layers and not any(
            re.search(p, n, re.IGNORECASE) for p in self.layers for n in layer_names if n
        ):
            return False
        return any(re.search(p, t, re.IGNORECASE) for p in self.match for t in row_texts if t)


@dataclass(frozen=True)
class CardRule:
    """Des statistiques nationales montrées en cartes d'indicateurs plutôt qu'en barres."""

    match: tuple[str, ...]
    layers: tuple[str, ...] = ()
    page: str = ""  # titre de l'onglet qui les reçoit (par défaut : celui de leur couche)

    def takes(self, row_texts: tuple[str, ...], layer_names: tuple[str, ...]) -> bool:
        return ChartRule("", self.match, self.layers).takes(row_texts, layer_names)


@dataclass(frozen=True)
class Curation:
    title: str = ""
    intro: str = ""
    glossary: tuple[tuple[str, str], ...] = ()
    words: tuple[tuple[str, str], ...] = ()
    layer_titles: tuple[tuple[str, str], ...] = ()
    drop: tuple[str, ...] = ()
    keep: tuple[str, ...] = ()
    tabs: tuple[Tab, ...] = ()
    limits: tuple[str, ...] = ()
    max_charts: int = 8
    chart_rules: tuple[ChartRule, ...] = ()
    card_rules: tuple[CardRule, ...] = ()
    main_charts: int = 0  # graphiques par entité de l'onglet Territoires (0 : maxChartsPerPage)
    map_size: str = ""  # expression : champ de la taille des cercles de la carte
    map_color: str = ""  # expression : champ de leur couleur
    seen: dict = field(default_factory=dict, compare=False)  # textes rencontrés (pour le tableau)
    produced: set = field(default_factory=set, compare=False)  # traductions produites (pas à retraduire)

    def translate(self, text: str, record: bool = True) -> str:
        """Traduction d'un libellé : entier d'abord (sans tenir compte de la casse), puis mot à mot,
        les groupes les plus longs en premier. `record` : le texte est noté pour le tableau à remplir."""
        if not text:
            return text
        if record:
            self.seen.setdefault(text, None)
        exact = {k.casefold(): v for k, v in self.glossary}
        if text.casefold().strip() in exact:
            return exact[text.casefold().strip()]
        original = text
        for source, target in sorted(self.words, key=lambda p: -len(p[0])):
            text = re.sub(rf"(?<![\w]){re.escape(source)}(?![\w])", target, text, flags=re.IGNORECASE)
        if text != original:
            self.produced.add(text)
        return text

    def exact(self, text: str) -> str | None:
        """Traduction saisie pour ce texte entier (et notée pour le tableau), ou None."""
        if not text:
            return None
        self.seen.setdefault(text, None)
        found = {k.casefold(): v for k, v in self.glossary}.get(text.casefold().strip())
        return found or None

    def pending(self) -> dict:
        """Textes à proposer dans le tableau : ceux rencontrés, sans les traductions produites."""
        return {t: None for t in self.seen if t not in self.produced}

    def pick(self, pattern: str, names: list[str]) -> str | None:
        """Premier nom de champ qui correspond à l'expression (carte), ou None."""
        return next((n for n in names if pattern and re.search(pattern, n, re.IGNORECASE)), None)

    def layer_title(self, *names: str) -> str:
        """Titre imposé à une couche (expression cherchée dans ses noms), ou chaîne vide."""
        for pattern, title in self.layer_titles:
            if any(re.search(pattern, n, re.IGNORECASE) for n in names if n):
                return title
        return ""

    def tab_of(self, *names: str) -> Tab | None:
        for tab in self.tabs:
            if any(re.search(p, n, re.IGNORECASE) for p in tab.layers for n in names if n):
                return tab
        return None

    def wanted(self, label: str) -> bool:
        """La statistique reste-t-elle ? (`drop` l'écarte, `keep` non vide n'en garde que certaines)"""
        if any(re.search(p, label, re.IGNORECASE) for p in self.drop):
            return False
        return not self.keep or any(re.search(p, label, re.IGNORECASE) for p in self.keep)


def _patterns(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        return None
    try:
        for v in value:
            re.compile(v)
    except re.error:
        return None
    return tuple(value)


def _pairs(value: object, regex_keys: bool = False) -> tuple[tuple[str, str], ...] | None:
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and k and isinstance(v, str) for k, v in value.items()
    ):
        return None
    if regex_keys:
        try:
            for k in value:
                re.compile(k)
        except re.error:
            return None
    return tuple(value.items())


def parse(data: dict) -> tuple[Curation, list[str]]:
    problems: list[str] = []
    values: dict = {}

    def take(key: str, name: str, convert) -> None:
        if key not in data:
            return
        converted = convert(data[key])
        if converted is None:
            problems.append(tr("« {0} » ignoré : valeur invalide").format(key))
        else:
            values[name] = converted

    def text(value):
        return value if isinstance(value, str) else None

    def tabs(value):
        if not isinstance(value, list):
            return None
        out = []
        for item in value:
            patterns = _patterns(item.get("layers")) if isinstance(item, dict) else None
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("title"), str)
                or not item["title"]
                or not patterns
            ):
                return None
            out.append(Tab(item["title"], patterns))
        return tuple(out)

    def charts(value):
        if not isinstance(value, list):
            return None
        out = []
        for item in value:
            patterns = _patterns(item.get("match")) if isinstance(item, dict) else None
            layers = _patterns(item.get("layers", [])) if isinstance(item, dict) else None
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("title"), str)
                or not item["title"]
                or not patterns
                or layers is None
            ):
                return None
            out.append(ChartRule(item["title"], patterns, layers))
        return tuple(out)

    def cards(value):
        if not isinstance(value, list):
            return None
        out = []
        for item in value:
            patterns = _patterns(item.get("match")) if isinstance(item, dict) else None
            layers = _patterns(item.get("layers", [])) if isinstance(item, dict) else None
            page = item.get("page", "") if isinstance(item, dict) else None
            if not patterns or layers is None or not isinstance(page, str):
                return None
            out.append(CardRule(patterns, layers, page))
        return tuple(out)

    def map_choice(value):
        if not isinstance(value, dict) or set(value) - {"size", "color"}:
            return None
        if _patterns([v for v in value.values()]) is None:
            return None
        return value

    take("title", "title", text)
    take("intro", "intro", text)
    take("glossary", "glossary", _pairs)
    take("words", "words", _pairs)
    take("layers", "layer_titles", lambda v: _pairs(v, regex_keys=True))
    take("drop", "drop", _patterns)
    take("keep", "keep", _patterns)
    take("tabs", "tabs", tabs)
    take("charts", "chart_rules", charts)
    take("cards", "card_rules", cards)
    take(
        "mainCharts",
        "main_charts",
        lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 2 <= v <= 20 else None,
    )
    if "map" in data:
        choice = map_choice(data["map"])
        if choice is None:
            problems.append(tr("« map » ignoré : objet {\"size\": expression, \"color\": "
                               "expression} attendu"))
        else:
            values["map_size"], values["map_color"] = choice.get("size", ""), choice.get("color", "")
    take(
        "limits",
        "limits",
        lambda v: tuple(v) if isinstance(v, list) and all(isinstance(x, str) for x in v) else None,
    )
    take(
        "maxChartsPerPage",
        "max_charts",
        lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 2 <= v <= 20 else None,
    )
    known = {
        "title",
        "intro",
        "glossary",
        "words",
        "layers",
        "drop",
        "keep",
        "tabs",
        "limits",
        "maxChartsPerPage",
        "charts",
        "map",
        "cards",
        "mainCharts",
    }
    problems += [tr("« {0} » inconnu, ignoré").format(k) for k in sorted(set(data) - known)]
    return Curation(**values), problems


LABEL_COLUMNS = (tr("Texte d'origine"), tr("Traduction"))


def read_labels(path: Path) -> tuple[tuple[tuple[str, str], ...], list[str]]:
    """Tableau de traductions rempli par l'utilisateur (CSV `;` ou `,` : texte d'origine, traduction).
    Les lignes sans traduction sont ignorées. Ne lève jamais."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        dialect = csv.Sniffer().sniff(text[:2000], delimiters=";,\t") if text.strip() else csv.excel
        rows = list(csv.reader(text.splitlines(), dialect))
    except (OSError, csv.Error, UnicodeDecodeError) as error:
        return (), [tr("{0} illisible, traductions ignorées ({1})").format(Path(path).name, error)]
    pairs = [(r[0].strip(), r[1].strip()) for r in rows[1:] if len(r) >= 2 and r[0].strip() and r[1].strip()]
    return tuple(pairs), []


def write_labels(path: Path, seen: dict, known: tuple[tuple[str, str], ...] = ()) -> int:
    """Écrit le tableau à remplir : un texte d'origine par ligne, la traduction déjà connue en regard
    (celles saisies précédemment sont conservées). Retourne le nombre de lignes."""
    done = {k.casefold(): v for k, v in known}
    texts = sorted(seen, key=str.casefold)
    with files.replacing(path) as temporary, temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(LABEL_COLUMNS)
        writer.writerows([[t, done.get(t.casefold(), "")] for t in texts])
    return len(texts)


def merge_labels(path: Path, pairs: dict[str, str]) -> int:
    """Ajoute ou met à jour des traductions dans le tableau (créé au besoin) sans toucher aux autres lignes ;
    une traduction saisie remplace l'ancienne. Retourne le nombre de lignes du tableau."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    known = dict(read_labels(path)[0]) if path.is_file() else {}
    by_key = {k.casefold(): k for k in known}
    for text, new in pairs.items():
        known.pop(by_key.get(text.casefold(), text), None)
        known[text] = new
    return write_labels(path, {k: None for k in known}, tuple(known.items()))


def load(path: Path | None, labels: Path | None = None) -> tuple[Curation, list[str]]:
    """Fichier de curation (et tableau de traductions `labels`, par défaut `curation_libelles.csv` à côté),
    ou curation vide s'ils n'existent pas. Ne lève jamais."""
    if path is None or not Path(path).is_file():
        if labels is not None and Path(labels).is_file():
            pairs, problems = read_labels(labels)
            return Curation(glossary=pairs), [f"{Path(labels).name}{colon()}{p}" for p in problems]
        return Curation(), []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(tr("objet JSON attendu"))
    except (OSError, ValueError) as error:
        return Curation(), [tr("{0} illisible, curation ignorée ({1})").format(
                                Path(path).name,
                                error)]
    curation, problems = parse(data)
    labels = Path(labels) if labels is not None else Path(path).with_name("curation_libelles.csv")
    if labels.is_file():
        pairs, more = read_labels(labels)
        curation = replace(curation, glossary=(*curation.glossary, *pairs))
        problems += more
    return curation, [f"{Path(path).name}{colon()}{p}" for p in problems]
