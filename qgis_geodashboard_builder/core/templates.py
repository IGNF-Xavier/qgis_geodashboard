"""Template de dashboard « territorial » : carte, indicateurs, filtre, graphique, tableau."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .charts import MAX_CHARTS, chart_fields, check_options
from .i18n import tr
from .maps import extra_maps
from .model import Component, Dashboard, Indicator, Interaction, MapSpec, Page, Source

MAX_INDICATORS = 200       # un dashboard à onglets (proposition) en compte plusieurs dizaines
MAX_CARDS = 120            # sur l'ensemble des onglets
MAX_FILTERS = 5


def territorial_dashboard(
    title: str,
    source: Source,
    map_spec: MapSpec | None,
    indicators: Sequence[Indicator],
    *,
    filter_field: str | None = None,
    filter_fields: Sequence[str] = (),
    chart_category: str | None = None,
    chart_indicator: str | None = None,
    table_fields: Sequence[str] = (),
    metadata: dict | None = None,
    layout: str = "single",
    page_titles: dict[str, str] | None = None,
    cards: Sequence[str] | None = None,
    charts: Sequence[dict] = (),
) -> Dashboard:
    """Assemble le dashboard du MVP et ses interactions."""
    if len(indicators) > MAX_INDICATORS:
        raise ValueError(tr("au plus {0} indicateurs dans ce template").format(MAX_INDICATORS))
    if chart_category and chart_indicator not in {i.id for i in indicators}:
        raise ValueError(tr("le graphique exige un indicateur de la liste"))

    shown = [i.id for i in indicators] if cards is None else list(cards)
    unknown = [c for c in shown if c not in {i.id for i in indicators}]
    if unknown:
        raise ValueError(tr("carte(s) sans indicateur : {0}").format(', '.join(unknown)))
    if len(shown) > MAX_CARDS:
        raise ValueError(tr("au plus {0} cartes d'indicateurs").format(MAX_CARDS))
    components = [Component("map", "map")] if map_spec is not None else []
    cards = []
    for number, indicator_id in enumerate(shown, start=1):
        card = Component(f"indicator-{number}", "indicator", {"indicator": indicator_id})
        cards.append(card.id)
        components.append(card)
    fields = list(dict.fromkeys([*([filter_field] if filter_field else []), *filter_fields]))
    if len(fields) > MAX_FILTERS:
        raise ValueError(tr("au plus {0} filtres").format(MAX_FILTERS))
    if fields:
        options = {"field": fields[0]}
        if len(fields) > 1:
            options["fields"] = fields
        components.append(Component("filter", "filter", options))
    if chart_category:
        components.append(Component("chart", "chart", {
            "category": chart_category, "indicator": chart_indicator}))
    if len(charts) + bool(chart_category) > MAX_CHARTS:
        raise ValueError(tr("au plus {0} graphiques").format(MAX_CHARTS))
    ids = {i.id for i in indicators}
    for options in charts:
        problems = check_options(options, ids)
        if problems:
            raise ValueError(tr("graphique invalide : {0} : {1}").format(
                                 problems[0][0],
                                 problems[0][1]))
        number = sum(c.type == "chart" for c in components) + 1
        components.append(Component("chart" if number == 1 else f"chart-{number}", "chart", dict(options)))
    if table_fields:
        components.append(Component("table", "table", {"fields": list(table_fields)}))
    if map_spec is not None:
        components.append(Component("legend", "legend"))
    components.append(Component("sources", "sources"))

    present = {c.id for c in components}
    chart_ids = [c.id for c in components if c.type == "chart"]
    everything = [i for i in ["map", *cards, *chart_ids, "table"] if i in present]
    interactions = ([Interaction("map", "select", [i for i in [*cards, "table"] if i in present])]
                    if map_spec is not None else [])
    if fields:
        interactions.append(Interaction("filter", "filter", everything))
    pages = build_pages(components, layout, page_titles or {})
    return Dashboard(
        title=title, sources=[source], indicators=list(indicators), map=map_spec,
        components=components, interactions=interactions, metadata=dict(metadata or {}), pages=pages)


LAYOUTS = ("single", "tabs")
DEFAULT_PAGE_TITLES = {"main": tr("Tableau de bord"), "map": tr("Carte"), "analysis": tr("Analyse"),
                       "sources": tr("Sources")}


def build_pages(components: Sequence[Component], layout: str, titles: dict[str, str]) -> list[Page]:
    """`single` : tout sur une page ; `tabs` : carte, analyse (graphique, tableau) puis sources.
    Le filtre est dans l'en-tête, commun à toutes les pages. Une page sans composant n'est pas créée."""
    if layout not in LAYOUTS:
        raise ValueError(tr("disposition inconnue : {0}").format(layout))

    def title(key: str) -> str:
        return (titles.get(key) or "").strip()[:60] or DEFAULT_PAGE_TITLES[key]

    ids = [c.id for c in components if c.type != "filter"]
    sources = [i for i in ids if i == "sources"]
    body = [i for i in ids if i != "sources"]
    if layout == "single":
        return [Page("main", title("main"), body), Page("sources", title("sources"), sources)]
    kinds = {c.id: c.type for c in components}
    analysis = [i for i in body if kinds.get(i) in ("chart", "table")]
    first = [i for i in body if i not in analysis]
    has_map = any(c.type == "map" for c in components)
    pages = [Page("map", title("map"), first) if has_map else Page("main", title("main"), first)]
    if analysis:
        pages.append(Page("analysis", title("analysis"), analysis))
    pages.append(Page("sources", title("sources"), sources))
    return pages


def main_id(dashboard: Dashboard) -> str | None:
    return dashboard.sources[0].id if dashboard.sources else None


def dataset_of(dashboard: Dashboard, value: str | None) -> str | None:
    """Source de calcul d'un indicateur ou d'un graphique : la couche principale par défaut."""
    return value or main_id(dashboard)


def required_fields(dashboard: Dashboard, dataset: str | None = None) -> list[str]:
    """Champs que les composants utilisent ; eux seuls sont diffusés par l'export.
    `dataset` : une table complémentaire (par défaut, la couche principale)."""
    target = dataset or main_id(dashboard)
    main = target == main_id(dashboard)
    names: list[str] = []

    def add(values: Iterable[str | None]) -> None:
        for value in values:
            if value and value not in names:
                names.append(value)

    for indicator in dashboard.indicators:
        if dataset_of(dashboard, indicator.dataset) == target:
            add([indicator.field, indicator.numerator, indicator.denominator, indicator.previous,
                 indicator.previous_denominator])
    for source in dashboard.sources[1:]:
        if source.join_field:
            add([source.join_to] if main else [source.join_field] if source.id == target else [])
    for component in dashboard.components:
        options = component.options
        if dataset_of(dashboard, options.get("dataset")) != target:
            continue
        if component.type == "chart":
            add(chart_fields(options))
        elif component.type == "filter":
            add([options.get("field"), *options.get("fields", [])])
        elif component.type == "table":
            add(options.get("fields", []))
    if not main:
        return names
    if dashboard.map is not None:
        add([dashboard.map.field, dashboard.map.color, dashboard.map.color_denominator])
        add(dashboard.map.series or [])
        for component in extra_maps(dashboard):
            add([component.options.get("field"), component.options.get("denominator")])
    return names
