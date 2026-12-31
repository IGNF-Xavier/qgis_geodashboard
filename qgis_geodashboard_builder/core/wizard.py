"""Logique de l'assistant, sans interface : variables proposées, recommandations, dashboard."""

from __future__ import annotations

from dataclasses import dataclass, field

from .cleaning import Cleaning
from .i18n import language, tr
from .model import Dashboard, FieldSpec, Frame, Geometry, Indicator, MapSpec, Overlay, Role, Source
from .profiler import Kind, TableProfile
from .rules import IMPOSSIBLE, Recommendation, recommend
from .templates import DEFAULT_PAGE_TITLES, territorial_dashboard
from .thematic import CIRCLE_TEMPLATES, SERIES_TEMPLATES, SIZE_COLOR, THEMATIC_TEMPLATES
from .units import YEAR, earlier_field

NUMERIC_ROLES = (Role.COUNT, Role.MEASURE, Role.RATE)
MAX_CARD_FIELDS = 2

NO_MAP = "none"                     # dashboard sans carte : graphiques, chiffres, tableau
QGIS_STYLE = "qgis"                 # carte au style de la couche, repris tel quel
QGIS_DIAGRAM = "qgis_diagram"       # choix de l'éditeur : devient pie, bars, stacked ou text


@dataclass
class MapChoice:
    variable: str | None
    template: str
    denominator: str | None = None
    classification: str = "quantile"
    classes: int = 5
    palette: str | None = None
    thresholds: list[float] | None = None
    color: str | None = None
    color_denominator: str | None = None
    series: list[str] | None = None
    dot_value: float | None = None
    fixed_size: bool = False
    series_colors: list[str] | None = None
    symbol_size: float | None = None
    from_layer: bool = False
    flannery: bool = False


ABOUT_TITLE = tr("Accueil")


@dataclass
class Saved:
    """Ce que l'éditeur retrouve d'un dashboard enregistré dans le projet."""

    title: str
    layer_name: str
    choice: MapChoice | None
    filter_fields: list[str]
    chart_category: str | None
    layout: str
    page_titles: dict[str, str]
    notes: list[str]
    citation_field: str | None
    cleaning: Cleaning
    roles: dict[str, Role]
    confirmed: set[str]
    cards: list[Indicator] | None = None
    charts: list[dict] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)      # id, name, join_field, join_to
    frames: dict[str, dict[str, Frame]] = field(default_factory=dict)   # par page, par composant
    decor: list[dict] = field(default_factory=list)       # titres, textes, images : id, type, options, page
    description: str = ""                                  # page « À propos » du projet
    tabs: list[dict] = field(default_factory=list)         # onglets : id, title, components
    unplaced: list[str] = field(default_factory=list)      # éléments retirés de tout onglet
    print_format: dict = field(default_factory=dict)       # impression : size, orientation
    table_fields: list[str] = field(default_factory=list)  # colonnes du tableau principal
    about_title: str = ABOUT_TITLE                          # intitulé de l'onglet d'accueil
    about_facts: str = ""                                   # informations clés (une par ligne)
    labels: dict[str, str] = field(default_factory=dict)   # libellés (alias) des champs, par nom de champ
    header: dict = field(default_factory=dict)             # en-tête : logo, texte alternatif, marque
    units: dict[str, str] = field(default_factory=dict)    # unité saisie, par nom de champ
    years: dict[str, str] = field(default_factory=dict)    # année saisie, par nom de champ
    overlays: list[Overlay] = field(default_factory=list)  # couches posées sur la carte
    hierarchy: dict | None = None                          # niveaux géographiques
    computed: list = field(default_factory=list)           # champs calculés (model.Computed)

    @property
    def filter_field(self) -> str | None:
        return self.filter_fields[0] if self.filter_fields else None


CARD_CALCS = {"count": tr("Nombre d'entités"), "sum": tr("Somme"), "mean": tr("Moyenne"), "median": tr(
                                        "Médiane"),
              "min": tr("Minimum"), "max": tr("Maximum"), "ratio": tr("Rapport somme / somme")}


def default_cards(table: TableProfile, roles: dict[str, Role], variable: str | None = None,
                  denominator: str | None = None, labels: dict[str, str] | None = None) -> list[Indicator]:
    """Cartes proposées au départ : nombre d'entités, totaux des effectifs/mesures, rapport de la carte."""
    labels = labels or {}
    cards = [Indicator("n", tr("Entités"), "count")]
    names = [c.name for c in table.columns if roles.get(c.name) in (Role.COUNT, Role.MEASURE)]
    for name in names[:MAX_CARD_FIELDS]:        # « POP_2024 » se compare d'office à « POP_2014 »
        cards.append(Indicator(f"sum-{name}", tr("{0} (total)").format(labels.get(name, name)), "sum",
                               field=name, previous=earlier_field(name, names)))
    if variable and denominator:
        label = f"{labels.get(variable, variable)} / {labels.get(denominator, denominator)}"
        numeric = [c.name for c in table.columns if roles.get(c.name) in NUMERIC_ROLES]
        before, below = earlier_field(variable, numeric), earlier_field(denominator, numeric)
        if before and not below and YEAR.search(denominator):
            before = None                                     # on ne mélange pas les années
        cards.append(Indicator("ratio", label, "ratio", numerator=variable, denominator=denominator,
                               previous=before, previous_denominator=below if before else None))
    return cards


def card_problem(card: Indicator, table: TableProfile, roles: dict[str, Role]) -> str:
    """Pourquoi une carte est inutilisable (texte vide si elle l'est)."""
    if not card.label.strip():
        return tr("titre manquant")
    if card.type not in CARD_CALCS:
        return tr("calcul « {0} » inconnu").format(card.type)
    numeric = {c.name for c in table.columns if roles.get(c.name) in NUMERIC_ROLES}
    if card.type == "count":
        return ""
    for name in (card.previous, card.previous_denominator):
        if name and name not in numeric:
            return tr("période antérieure « {0} » absente ou non numérique").format(name)
    if card.type == "ratio":
        for what, name in ((tr("numérateur"), card.numerator), (tr("dénominateur"), card.denominator)):
            if not name or name not in numeric:
                return tr("{0} « {1} » absent ou non numérique").format(what, name or '?')
        return ""
    if not card.field or card.field not in numeric:
        return tr("champ « {0} » absent ou non numérique").format(card.field or '?')
    return ""


def adopted_measures(cards, table: TableProfile, confirmed) -> dict[str, Role]:
    """Champs numériques de rôle indéterminé qu'un chiffre enregistré calcule déjà : repris comme mesures.

    Un dashboard écrit hors de l'éditeur (script, modèle) peut calculer sur un champ qu'il ne déclare pas."""
    fields = ("field", "numerator", "denominator", "previous", "previous_denominator")
    used = {getattr(card, f) for card in cards if not card.dataset for f in fields if getattr(card, f)}
    numeric = {c.name for c in table.columns if c.kind == Kind.NUMERIC}
    return {name: Role.MEASURE for name in sorted((used & numeric) - set(confirmed))
            if table.roles[name].role == Role.UNKNOWN}


def restore(dashboard: Dashboard) -> Saved:
    """Inverse de `build_dashboard` : choix de carte, filtre, graphique, disposition, nettoyage, rôles."""
    spec = dashboard.map
    choice = MapChoice(None, NO_MAP) if spec is None else None
    if spec is not None:
        indicators = {i.id: i for i in dashboard.indicators}
        ratio = indicators.get(spec.indicator) if spec.indicator else None
        variable = ratio.numerator if ratio else spec.field
        if variable or spec.template == QGIS_STYLE or spec.series:
            choice = MapChoice(variable, spec.template, ratio.denominator if ratio else None,
                               spec.classification or "quantile", spec.classes or 5, spec.palette,
                               list(spec.thresholds) if spec.thresholds else None, spec.color,
                               spec.color_denominator, list(spec.series) if spec.series else None,
                               spec.dot_value, spec.fixed_size,
                               list(spec.series_colors) if spec.series_colors else None,
                               spec.symbol_size, spec.from_layer, spec.flannery)
    options = {c.type: c.options for c in dashboard.components
               if c.type != "filter" and (c.type != "table" or c.id == "table")}
    options["filter"] = next((c.options for c in dashboard.components if c.id == "filter"), {})
    layout = "tabs" if any(p.id in ("map", "analysis") for p in dashboard.pages) else "single"
    titles = {p.id: p.title for p in dashboard.pages if p.title != DEFAULT_PAGE_TITLES.get(p.id)}
    source = dashboard.sources[0] if dashboard.sources else None
    names = _renumbered(dashboard)
    return Saved(
        dashboard.title, source.layer_name if source else "", choice,
        _filter_fields(options.get("filter", {})), options.get("chart", {}).get("category"),
        layout, titles, list(source.notes) if source else [], source.citation_field if source else None,
        Cleaning(tuple(dashboard.missing_values), tuple(dashboard.numeric_text),
                 tuple(dashboard.missing_texts), tuple(dashboard.humanize), dict(dashboard.value_labels)),
        {f.name: f.role for f in dashboard.fields},
        {f.name for f in dashboard.fields if f.confirmed_by_user}, shown_cards(dashboard),
        [dict(c.options, kind=c.options.get("kind") or "bar") for c in dashboard.components
         if c.type == "chart"],
        [{"id": t.id, "name": t.layer_name, "join_field": t.join_field, "join_to": t.join_to,
          "notes": list(t.notes)}
         for t in dashboard.sources[1:]],
        {p.id: {names.get(c, c): f for c, f in p.frames.items()} for p in dashboard.pages if p.frames},
        [{"id": c.id, "type": c.type, "options": dict(c.options),
          "page": next((p.id for p in dashboard.pages if c.id in p.components), None)}
         for c in dashboard.components
         if c.type in DECOR_TYPES and c.id not in (ABOUT_TEXT, ABOUT_FACTS, "filter", "table", "map")],
        next((c.options.get("text", "") for c in dashboard.components if c.id == ABOUT_TEXT), ""),
        [{"id": p.id, "title": p.title, "components": [names.get(c, c) for c in p.components]}
         for p in dashboard.pages],
        [names.get(c.id, c.id) for c in dashboard.components if c.id != "filter"
         and not any(c.id in p.components for p in dashboard.pages)],
        dict(dashboard.metadata.get("print") or {}),
        table_fields=list(options.get("table", {}).get("fields", [])),
        about_title=next((p.title for p in dashboard.pages if p.id == "about"), ABOUT_TITLE),
        about_facts=next((c.options.get("text", "") for c in dashboard.components
                          if c.id == ABOUT_FACTS), ""),
        labels={f.name: f.label for f in dashboard.fields if f.label},
        header=dict(dashboard.metadata.get("header") or {}),
        units={f.name: f.unit for f in dashboard.fields if f.unit},
        years={f.name: f.year for f in dashboard.fields if f.year},
        overlays=list(dashboard.overlays),
        hierarchy=dashboard.hierarchy,
        computed=list(dashboard.computed),
    )


def _renumbered(dashboard: Dashboard) -> dict[str, str]:
    """Identifiant enregistré → celui que `build_dashboard` redonnera aux cartes et aux graphiques.

    Un dashboard proposé les nomme autrement (par onglet) : sans cette correspondance, les onglets et la
    disposition désigneraient d'autres éléments après la reprise."""
    known = {i.id for i in dashboard.indicators}
    cards = [c.id for c in dashboard.components
             if c.type == "indicator" and c.options.get("indicator") in known]
    charts = [c.id for c in dashboard.components if c.type == "chart"]
    names = {cid: f"indicator-{n}" for n, cid in enumerate(cards, start=1)}
    names.update({cid: "chart" if n == 1 else f"chart-{n}" for n, cid in enumerate(charts, start=1)})
    return names


def _filter_fields(options: dict) -> list[str]:
    fields = options.get("fields") or ([options["field"]] if options.get("field") else [])
    return [f for f in fields if isinstance(f, str)]


def shown_cards(dashboard: Dashboard) -> list[Indicator]:
    by_id = {i.id: i for i in dashboard.indicators}
    return [by_id[c.options["indicator"]] for c in dashboard.components
            if c.type == "indicator" and c.options.get("indicator") in by_id]


def map_variables(table: TableProfile, roles: dict[str, Role]) -> list[str]:
    """Champs cartographiables. Identifiants, codes, noms, dates : jamais proposés."""
    ok = (*NUMERIC_ROLES, Role.NOMINAL)
    return [c.name for c in table.columns if roles.get(c.name) in ok]


def denominator_candidates(table: TableProfile, roles: dict[str, Role], variable: str) -> list[str]:
    """Dénominateurs possibles d'un effectif ou d'une mesure : d'autres champs numériques."""
    if roles.get(variable) not in (Role.COUNT, Role.MEASURE):
        return []
    return [c.name for c in table.columns
            if c.name != variable and roles.get(c.name) in (Role.COUNT, Role.MEASURE)]


# au-delà de ce nombre de valeurs distinctes, ni filtre ni graphique (les communes d'un département tiennent)
MAX_CATEGORIES = 1000


def _varies(column, kept) -> bool:
    """Deux valeurs au moins. Une seule suffit à un champ que le dashboard utilise déjà (`kept`) : des données
    filtrées ou restreintes ne doivent pas défaire ce qui était composé."""
    return column.distinct > 1 or (column.distinct == 1 and column.name in kept)


def nominal_fields(table: TableProfile, roles: dict[str, Role], max_categories: int = 12,
                   kept=()) -> list[str]:
    """Champs utilisables comme filtre ou catégorie de graphique."""
    return [c.name for c in table.columns
            if roles.get(c.name) is Role.NOMINAL and _varies(c, kept) and c.distinct <= max_categories]


def filter_candidates(table: TableProfile, roles: dict[str, Role], kept=()) -> list[str]:
    """Champs filtrables : catégories (liste à cocher), champs numériques (curseur), puis les longues listes
    (communes, codes...), proposées en dernier : on y cherche une valeur."""
    short = nominal_fields(table, roles, kept=kept)
    numeric = [c.name for c in table.columns if roles.get(c.name) in NUMERIC_ROLES and _varies(c, kept)]
    long = [c.name for c in table.columns if c.name not in short
            and roles.get(c.name) in (Role.NOMINAL, Role.NAME, Role.CODE)
            and _varies(c, kept) and c.distinct <= MAX_CATEGORIES]
    return [*short, *numeric, *long]


def chart_categories(table: TableProfile, roles: dict[str, Role],
                     max_categories: int = MAX_CATEGORIES, kept=()) -> list[str]:
    """Champs utilisables comme catégories ou classes d'un graphique (classes d'âge, régions...). Ceux qui
    ont peu de valeurs viennent d'abord ; au-delà, un graphique par entité reste possible (districts)."""
    found = [c for c in table.columns
             if roles.get(c.name) not in NUMERIC_ROLES and _varies(c, kept) and c.distinct <= max_categories]
    return [c.name for c in sorted(found, key=lambda c: c.distinct > 30)]


def temporal_fields(table: TableProfile, roles: dict[str, Role]) -> list[str]:
    """Champs de dates : axe d'une série temporelle, filtre temporel."""
    return [c.name for c in table.columns if roles.get(c.name) == Role.TEMPORAL]


def numeric_fields(table: TableProfile, roles: dict[str, Role]) -> list[str]:
    return [c.name for c in table.columns if roles.get(c.name) in NUMERIC_ROLES]


def effective_role(roles: dict[str, Role], variable: str, denominator: str | None) -> Role:
    return Role.RATE if denominator else roles[variable]


def recommendations(table: TableProfile, roles: dict[str, Role], geometry: Geometry,
                    variable: str, denominator: str | None = None) -> list[Recommendation]:
    profile = next(c for c in table.columns if c.name == variable)
    return recommend(profile, effective_role(roles, variable, denominator), geometry,
                     denominator=denominator)


def usable_templates(items: list[Recommendation]) -> list[str]:
    return [r.template for r in items if r.verdict != IMPOSSIBLE]


def build_dashboard(title: str, layer_name: str, table: TableProfile, roles: dict[str, Role],
                    confirmed: set[str], choice: MapChoice, *, filter_field: str | None = None,
                    chart_category: str | None = None,
                    filter_fields: list[str] | None = None,
                    cleaning: Cleaning | None = None, layout: str = "single",
                    page_titles: dict[str, str] | None = None,
                    cards: list[Indicator] | None = None,
                    charts: list[dict] | None = None,
                    labels: dict[str, str] | None = None, units: dict[str, str] | None = None,
                    years: dict[str, str] | None = None) -> Dashboard:
    variable, denominator = choice.variable, choice.denominator
    if choice.template in (NO_MAP, QGIS_STYLE, *SERIES_TEMPLATES, "dots", *SIZE_COLOR):
        denominator = None
    shown = list(cards) if cards is not None else default_cards(table, roles, variable, denominator, labels)
    indicators = list(shown)
    if denominator and choice.template != NO_MAP:     # indicateur de la carte, distinct des cartes
        indicators.append(Indicator("map-ratio", f"{variable} / {denominator}", "ratio",
                                    numerator=variable, denominator=denominator))

    if choice.template == QGIS_STYLE:           # classes et couleurs : celles de la couche
        spec = MapSpec(QGIS_STYLE, field=variable or None)
    elif choice.template in THEMATIC_TEMPLATES:
        spec = MapSpec(choice.template, classification=choice.classification, classes=choice.classes,
                       palette="sequential")
        if choice.template not in SERIES_TEMPLATES:
            spec.field = variable
            if denominator:
                spec.indicator, spec.field = "map-ratio", None
        if choice.template in (*SIZE_COLOR, "bivariate"):
            spec.color, spec.color_denominator = choice.color, choice.color_denominator or None
        if choice.template in SERIES_TEMPLATES:
            spec.series = list(choice.series or [])
            spec.fixed_size = choice.fixed_size and choice.template in ("pie", "stacked")
            spec.series_colors = list(choice.series_colors) if choice.series_colors else None
            spec.symbol_size, spec.from_layer = choice.symbol_size, choice.from_layer
        if choice.template == "dots":
            spec.dot_value = choice.dot_value
    elif choice.template == NO_MAP or not variable:
        spec = None
    elif roles[variable] is Role.NOMINAL:
        spec = MapSpec("categorical", field=variable, palette="qualitative")
    else:
        spec = MapSpec(choice.template, classification=choice.classification,
                       classes=choice.classes, palette=choice.palette or "sequential",
                       thresholds=choice.thresholds)
        if denominator:
            spec.indicator = "map-ratio"
        else:
            spec.field = variable
        if choice.template != "choropleth":
            spec.classification = spec.classes = spec.thresholds = None

    if spec is not None and spec.template in CIRCLE_TEMPLATES:
        spec.flannery = choice.flannery

    label = next((c.name for c in table.columns if roles.get(c.name) is Role.NAME), None)
    table_fields = [f for f in (label, variable, denominator) if f]
    if spec is not None and spec.template in THEMATIC_TEMPLATES:
        extra = [spec.color, spec.color_denominator, *(spec.series or [])]
        table_fields = [f for f in (label, spec.field or (variable if denominator else None),
                                    denominator, *extra) if f]
        table_fields = list(dict.fromkeys(table_fields))
    chart_pool = [c for c in shown if c.type != "count"] or shown
    if charts is not None:                   # graphiques définis dans l'éditeur
        chart_category = None
    if chart_category and not chart_pool or any(
            c.get("kind", "bar") == "bar" and c.get("indicator") == "n" for c in charts or ()):
        if not any(i.id == "n" for i in indicators):
            indicators.append(Indicator("n", tr("Entités"), "count"))
    chart_indicator = chart_pool[0].id if chart_pool else "n"
    dashboard = territorial_dashboard(
        title, Source("s1", layer_name), spec, indicators, filter_field=filter_field,
        filter_fields=filter_fields or (),
        chart_category=chart_category, chart_indicator=chart_indicator if chart_category else None,
        table_fields=table_fields, layout=layout, page_titles=page_titles,
        cards=[c.id for c in shown], charts=charts or ())
    if cleaning is not None:
        dashboard.missing_values = list(cleaning.missing_values)
        dashboard.numeric_text = list(cleaning.numeric_text)
        dashboard.missing_texts = list(cleaning.missing_texts)
        dashboard.humanize = list(cleaning.humanize)
        dashboard.value_labels = {k: dict(v) for k, v in cleaning.value_labels.items()}
    labels = labels or {}
    units, years = units or {}, years or {}
    dashboard.fields = [FieldSpec("s1", name, role, units.get(name) or None, name in confirmed,
                                  labels.get(name, ""), years.get(name, ""))
                        for name, role in roles.items()]
    return dashboard


def parse_thresholds(text: str) -> tuple[list[float] | None, str]:
    """Seuils saisis à la main : « 10 ; 20,5 ; 30 » (point-virgule ou espace entre les seuils, virgule
    ou point décimal). Renvoie (seuils, problème) ; les seuils séparent les classes, du plus petit au plus
    grand, et le minimum et le maximum des données ferment la première et la dernière classe."""
    parts = [p for p in text.replace(";", " ").split() if p]
    if not parts:
        return None, tr("Saisissez au moins un seuil (par exemple « 10 ; 20 ; 30 »).")
    values = []
    for part in parts:
        try:
            value = float(part.replace(",", "."))
        except ValueError:
            return None, tr("Seuil illisible : « {0} ».").format(part)
        if value != value or value in (float("inf"), float("-inf")):
            return None, tr("Seuil illisible : « {0} ».").format(part)
        values.append(value)
    if values != sorted(set(values)):
        return None, tr("Les seuils doivent être strictement croissants.")
    if len(values) > 8:
        return None, tr("Huit seuils au plus (neuf classes).")
    return values, ""


def format_thresholds(values: list[float] | None) -> str:
    decimal = "," if language() == "fr" else "."
    return " ; ".join(f"{v:g}".replace(".", decimal) for v in values or [])


ABOUT_PAGE, ABOUT_TEXT, ABOUT_FACTS = "about", "about-text", "about-facts"
DECOR_TYPES = ("text", "image", "filter", "table", "group", "map")   # posés dans la Mise en page


def add_about(dashboard: Dashboard, text: str, title: str = ABOUT_TITLE, facts: str = "") -> None:
    """Onglet d'accueil, placé en premier : informations clés puis texte mis en forme."""
    from .decor import MAX_TEXT
    from .model import Component, Frame, Page
    text, facts = text.strip(), facts.strip()
    if not text and not facts:
        return
    components, frames, y = [], {}, 0
    lines = [ln for ln in facts.splitlines() if ln.strip()]
    if lines:
        dashboard.components.append(Component(
            ABOUT_FACTS, "text", {"style": "facts", "text": facts[:MAX_TEXT], "align": "left"}))
        components.append(ABOUT_FACTS)
        frames[ABOUT_FACTS] = Frame(0, 0, 12, 2 * (-(-len(lines) // 4)))
        y = frames[ABOUT_FACTS].h
    if text:
        dashboard.components.append(Component(
            ABOUT_TEXT, "text", {"style": "markdown", "text": text[:MAX_TEXT], "align": "left"}))
        components.append(ABOUT_TEXT)
        frames[ABOUT_TEXT] = Frame(0, y, 12, 10)
    page = Page(ABOUT_PAGE, title.strip() or ABOUT_TITLE, components, frames)
    dashboard.pages.insert(0, page)
