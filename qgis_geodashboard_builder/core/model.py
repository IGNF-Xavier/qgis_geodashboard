"""Modèle d'un dashboard : ce que le fichier de configuration décrit."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .thematic import THEMATIC_TEMPLATES

FORMAT_NAME = "geodashboard"
CURRENT_VERSION = 2   # 2 (1.1.0) : un texte vide n'est plus une valeur à part


class Role(str, Enum):
    """Interprétation statistique d'un champ."""

    IDENTIFIER = "identifier"
    CODE = "code"
    NAME = "name"
    NOMINAL = "nominal"
    COUNT = "count"
    RATE = "rate"
    MEASURE = "measure"
    TEMPORAL = "temporal"
    UNKNOWN = "unknown"


class Geometry(str, Enum):
    POLYGON = "polygon"
    POINT = "point"
    LINE = "line"


INDICATOR_TYPES = ("count", "sum", "mean", "median", "min", "max", "ratio")
RECOMMENDED_TEMPLATES = ("choropleth", "proportional_symbols", "categorical")   # jugés par `rules`
# « qgis » : le style de la couche ; puis les représentations de `thematic`, sans jugement non plus
MAP_TEMPLATES = (*RECOMMENDED_TEMPLATES, "qgis", *THEMATIC_TEMPLATES)
CLASSIFICATIONS = ("quantile", "equal_interval", "jenks", "manual")
PALETTES = ("sequential", "diverging", "qualitative")
COMPONENT_TYPES = ("map", "indicator", "chart", "table", "filter", "legend", "text", "image", "sources",
                   "group")
INTERACTION_EVENTS = ("select", "filter")


@dataclass
class Source:
    id: str
    layer_name: str
    provider: str = ""
    path: str = ""
    key: str | None = None
    notes: list[str] = field(default_factory=list)      # lignes libres affichées sur la page Sources
    citation_field: str | None = None                   # champ dont les valeurs distinctes sont listées
    join_field: str | None = None       # table complémentaire : son champ de jointure...
    join_to: str | None = None          # ...et le champ de la couche principale qu'il rejoint


@dataclass
class FieldSpec:
    source: str
    name: str
    role: Role = Role.UNKNOWN
    unit: str | None = None
    confirmed_by_user: bool = False
    label: str = ""                      # libellé affiché à la place du nom du champ (alias)
    year: str = ""                       # année ou période des valeurs (« 2024 », « 2019-2023 »)


@dataclass
class Indicator:
    id: str
    label: str
    type: str
    field: str | None = None
    numerator: str | None = None
    denominator: str | None = None
    unit: str | None = None
    description: str = ""
    decimals: int | None = None
    subtitle: str = ""
    source: str = ""
    dataset: str | None = None          # source de calcul (None : couche principale)
    year: str = ""                       # sinon celle du champ
    previous: str | None = None         # même grandeur, période antérieure (champ ou numérateur) : évolution
    previous_denominator: str | None = None          # rapport : sinon le même dénominateur


@dataclass
class MapSpec:
    template: str
    indicator: str | None = None
    field: str | None = None
    classification: str | None = None
    classes: int | None = None
    palette: str | None = None
    thresholds: list[float] | None = None
    color: str | None = None                # seconde variable : couleur des cercles, axe bivarié
    color_denominator: str | None = None
    series: list[str] | None = None         # champs des camemberts et des barres
    dot_value: float | None = None          # densité de points : unités par point (None : automatique)
    fixed_size: bool = False                # camemberts, barres empilées : même taille
    series_colors: list[str] | None = None  # couleurs des champs représentés (None : palette)
    symbol_size: float | None = None        # diamètre ou hauteur maximale, en pixels
    from_layer: bool = False                # réglages repris des diagrammes de la couche QGIS
    flannery: bool = False                  # cercles proportionnels : compensation de Flannery


@dataclass
class Component:
    id: str
    type: str
    options: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Frame:
    """Place d'un composant sur sa page, en unités de grille (12 colonnes, lignes de hauteur fixe).
    Indépendante de l'écran : l'éditeur natif et la page HTML la traduisent chacun à leur échelle."""

    x: int
    y: int
    w: int
    h: int
    locked: bool = False         # verrouillée : ni déplacée ni redimensionnée dans l'éditeur


@dataclass
class Page:
    """Un onglet du dashboard : les composants affichés sur cette page, par identifiant."""

    id: str
    title: str
    components: list[str] = field(default_factory=list)
    frames: dict[str, Frame] = field(default_factory=dict)   # vide : disposition par défaut


@dataclass
class Interaction:
    source: str
    event: str
    targets: list[str] = field(default_factory=list)


@dataclass
class Overlay:
    """Couche posée par-dessus la carte (camps sur des gouvernorats…) : repères nommés, sans classes."""

    id: str
    layer_name: str
    color: str = "#d62728"
    label: str = ""                                 # dans la légende ; sinon le nom de la couche
    name_field: str = ""                            # nom montré au survol
    fields: list[str] = field(default_factory=list)  # valeurs montrées au survol, et elles seules


@dataclass
class Computed:
    """Champ calculé de la couche principale : une expression QGIS, ou le total d'une table liée (1-N)."""

    name: str
    expression: str = ""
    layer: str = ""          # total : nom de la couche liée
    key: str = ""            # champ de la couche liée
    match: str = ""          # champ de la couche principale qu'il désigne
    operation: str = ""      # count, sum, mean, min, max
    field: str = ""          # champ totalisé (sans objet pour « count »)


@dataclass
class Dashboard:
    title: str
    sources: list[Source] = field(default_factory=list)
    fields: list[FieldSpec] = field(default_factory=list)
    indicators: list[Indicator] = field(default_factory=list)
    map: MapSpec | None = None
    components: list[Component] = field(default_factory=list)
    interactions: list[Interaction] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    missing_values: list[float] = field(default_factory=list)
    missing_texts: list[str] = field(default_factory=list)
    humanize: list[str] = field(default_factory=list)
    value_labels: dict[str, dict[str, str]] = field(default_factory=dict)  # codes affichés par leur libellé
    pages: list[Page] = field(default_factory=list)       # vide : une page implicite + Sources
    numeric_text: list[str] = field(default_factory=list)
    format_version: int = CURRENT_VERSION
    overlays: list[Overlay] = field(default_factory=list)
    hierarchy: dict | None = None                        # niveaux géographiques (voir core/hierarchy.py)
    computed: list[Computed] = field(default_factory=list)
