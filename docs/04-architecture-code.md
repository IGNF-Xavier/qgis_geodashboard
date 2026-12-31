# Architecture du code

> **État au 31 décembre 2026 (version 1.1.2).**

## Règle de dépendance

```
ui  ──►  qgis_io  ──►  core
                        ▲
exporters, adapters ────┘
profiles : lit, normalise et propose à partir des fichiers de profil
```

`core` n'importe ni `qgis` ni Qt : il se teste avec un Python ordinaire. `qgis_io` ne contient aucun widget et
`exporters` n'importe pas `qgis`. Un test d'architecture (`tests/unit/test_architecture.py`) le vérifie.

## Arborescence

```
qgis_geodashboard_builder/      # dossier livré dans le ZIP du plugin
  plugin.py                     # actions, chargement, déchargement
  compat.py
  core/        # modèle, configuration, profilage, règles, indicateurs, graphiques, cartes, anamorphoses,
               # niveaux géographiques, filtres, mise en page, unités et totaux, qualité, modèles, texte mis en forme, langue (i18n.py),
               # messages d'erreur (explain.py), journal (journal.py), version ; champs calculés (computed.py),
               # écriture sûre des fichiers (files.py) ;
               # describe/ : lecture des descriptions (SDMX, ISO 19110, Data Package) et fusion
  qgis_io/     # lecture des couches, classification, style, géométries, rattachement géométrique,
               # export, génération en série, projet, dossier de travail, description tirée du projet QGIS,
               # évaluation des champs calculés
  exporters/   # dossier HTML, manifeste, niveaux, vérification, ZIP
  adapters/    # interface publique et registre
  profiles/    # moteur des modèles de données : profil, lecture, normalisation, proposition, curation ;
               # builtin/ (profil fictif) et example/ (jeu d'exemple)
  ui/          # accueil, éditeur, canevas de mise en page, assistant des niveaux, profils, catalogue,
               # qualité, description des données, liste des champs, champs calculés, suivi du projet, aide
  web/         # moteur JavaScript (app.js, hierarchy.js, a11y.js, style.css) et Leaflet
  help/        # guide lu par le volet d'aide, en français (guide.md) et en anglais (guide.en.md)
  i18n/        # textes anglais de l'interface (en.json) et du dashboard exporté (web_en.json)
  examples/    # communes fictives du tutoriel
tests/         # hors du ZIP : unit/, integration/, e2e/
docs/          # site de documentation
tools/         # empaquetage, jeux d'exemple, copie du guide
prototypes/    # essais préparatoires, hors du plugin
```

Il n'y a ni algorithme Processing, ni export PDF. La langue source est le français : `core/i18n.py` cherche
chaque texte dans un catalogue JSON, sans les outils de traduction de Qt. Un test
(`tests/unit/test_i18n.py`) refuse un texte sans traduction.

## Format de configuration

JSON, validé par du code Python (sans dépendance à `jsonschema`).

```json
{
  "format": "geodashboard",
  "formatVersion": 2,
  "title": "Communes — exemple synthétique",
  "sources": [
    {"id": "s1", "layerName": "communes", "provider": "ogr",
     "path": "data/communes.gpkg|layername=communes", "key": "CODE_COM"}
  ],
  "fields": [
    {"source": "s1", "name": "POPULATION", "role": "count", "unit": "habitants",
     "confirmedByUser": true}
  ],
  "indicators": [
    {"id": "density", "label": "Densité", "type": "ratio",
     "numerator": "POPULATION", "denominator": "SUPERFICIE", "unit": "hab./km²"}
  ],
  "map": {"template": "choropleth", "indicator": "density",
          "classification": "quantile", "classes": 5, "palette": "sequential"},
  "components": [
    {"id": "map", "type": "map"},
    {"id": "legend", "type": "legend"},
    {"id": "indicator-1", "type": "indicator", "options": {"indicator": "density"}},
    {"id": "chart", "type": "chart",
     "options": {"kind": "bar", "category": "NOM_COM", "indicator": "density"}},
    {"id": "table", "type": "table", "options": {"fields": ["NOM_COM", "density"]}},
    {"id": "sources", "type": "sources"}
  ],
  "interactions": [{"from": "map", "event": "select", "to": ["table"]}],
  "metadata": {"attribution": "", "licence": ""},
  "missingValues": [-999999],
  "numericText": ["POP_TXT"],
  "pages": [
    {"id": "map", "title": "Carte", "components": ["map", "legend", "indicator-1"]},
    {"id": "analysis", "title": "Analyse", "components": ["chart", "table"]},
    {"id": "sources", "title": "Sources", "components": ["sources"]}
  ]
}
```

L'exemple est volontairement réduit : la référence est `core/config.py` (modèle dans `core/model.py`).

- `pages` est facultatif : chaque page est un onglet et liste les composants qu'elle affiche, avec leur position
  (`frames`). Au plus 20 onglets, une carte principale et 8 cartes à comparer, 60 graphiques.
- `hierarchy` (facultatif) déclare les niveaux géographiques : voir `core/hierarchy.py` et
  [Niveaux géographiques](hierarchie-territoriale.md).
- `overlays` (facultatif) superpose au plus 5 couches à la carte.
- `missingValues` et `numericText` (facultatifs) : codes à traiter comme « sans donnée » et champs texte à lire
  comme des nombres. Ils sont rejoués à chaque export.
- Chemins relatifs au fichier de configuration ; couche introuvable → l'utilisateur en désigne une autre.
- Les identifiants de connexion à une base ne sont **jamais** enregistrés.
- `valueLabels` (facultatif) : pour un champ, les libellés à afficher à la place des codes.
- `computed` (facultatif) : champs calculés de la couche principale, chacun avec une `expression` QGIS, ou
  le total d'une table liée (`layerName`, `key`, `match`, `operation`, `field`). Les valeurs ne sont pas
  enregistrées : elles sont calculées dans le fil principal avant chaque lecture, car une expression peut lire
  d'autres couches.
- `formatVersion` augmente quand un réglage change de sens, avec une fonction de migration testée. La version 2
  (plugin 1.1.0) confond le texte vide et la valeur absente ; `pluginVersion` dit quelle version a écrit le fichier.
  Un fichier d'une version de format plus récente est refusé avec un message clair.

## Mise en page et calculs

- La page est une grille de 12 colonnes à lignes de 40 pixels (`core/layout.py`), commune à l'éditeur et au
  dashboard exporté.
- Aucune vue web n'est embarquée dans QGIS : l'éditeur dessine l'aperçu dans un canevas Qt natif, et le bouton
  « Aperçu » ouvre le dossier généré dans le navigateur du système.
- Les calculs de référence sont en Python (`core/indicators.py`, `core/charts.py`, `core/filters.py`) et servent
  au canevas ; le moteur JavaScript les répète dans le navigateur, où les filtres les relancent.
- Un rapport ou un taux n'est jamais une moyenne de taux : on somme le numérateur et le dénominateur, puis on
  divise.

## Export HTML en dossier

```
export/
  index.html
  assets/       app.js, hierarchy.js, style.css, vendor/ (Leaflet et sa licence), img/ (images posées)
  data/
    dashboard.js      # configuration
    attributes.js     # colonnes
    geometry.js       # géométries simplifiées
    tables.js         # tables complémentaires
    …                 # avec des niveaux : contours fins, chargés à la demande
  geodashboard-export.json   # manifeste
```

- Les données sont des fichiers `.js` chargés par `<script>`, car `fetch()` sur un fichier local est bloqué par
  les navigateurs. qgis2web emploie ce principe.
- Attributs stockés **par colonnes** pour réduire la taille.
- Géométries : simplification préservant la topologie (tolérance non réglable dans l'éditeur) et précision des
  coordonnées réduite.
- Rendu Leaflet sur canvas ; graphiques dessinés en SVG par le moteur du plugin.
- Toute valeur issue des données est échappée avant insertion dans la page.

### Classification

QGIS calcule les bornes à l'export ; le navigateur attribue la **première** classe telle que
`bas <= valeur <= haut`. Les bornes sont écrites à pleine précision, les valeurs nulles reçoivent la classe
« sans donnée » (vérifié par le prototype
[P3](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md)).

### Trois modes à ne pas confondre

| Mode | Ouverture | Disponible |
|---|---|---|
| Dossier direct | Double-clic sur `index.html` (après décompression du ZIP) | Oui |
| Serveur HTTP local | Nécessaire pour des tuiles vectorielles ou un chargement par `fetch` | Non requis |
| Publication web | Dossier copié sur un serveur | Non géré par le plugin |

La simplification des géométries est le levier principal de la taille et de la vitesse ; le découpage en
fichiers n'accélère pas la page à lui seul
([mesures](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md)).

## Contrôle de l'export

Après l'écriture, `exporters/verify.py` relit le dossier et le compare au manifeste
(`geodashboard-export.json`, avec une empreinte SHA-256 par fichier). Il refuse : un fichier modifié, absent ou
non annoncé ; des champs diffusés différents de ceux annoncés ; une bibliothèque différente de celle du plugin ;
une référence réseau ou une politique de sécurité absente dans le moteur ; un chemin local dans les fichiers.
En cas d'échec, l'export retire ce qu'il vient d'écrire. Avant l'export, l'éditeur affiche les champs diffusés,
ceux qui restent sur le poste et le volume des attributs. Une copie ZIP est possible, jamais écrasée.

Limite : le texte des données peut contenir des adresses web légitimes ; il n'est donc pas soumis au contrôle
réseau, seulement au contrôle des chemins locaux (avertissement).

## Interface d'adaptateur

```python
class Adapter(Protocol):
    id: str
    version: str

    def matches(self, schema: LayerSchema) -> float: ...        # 0 à 1
    def field_hints(self, schema, columns=None) -> list[FieldHint]: ...   # rôles, libellés
    def indicators(self, schema, columns=None) -> list[Indicator]: ...
    def validate(self, columns) -> list[Issue]: ...
    # facultatif : codes et textes de valeur manquante connus, avant la lecture des profils
    def missing_spec(self, schema) -> MissingSpec: ...
```

`columns` contient les valeurs lues et déjà nettoyées, ce qui permet de lire des libellés dans les données. Un
`FieldHint` peut porter un `label` affiché à la place du nom du champ.

**Modèles de données (`profiles/`).** Un adaptateur générique, `ProfileAdapter`, lit n'importe quel modèle décrit
par un fichier JSON (le profil) : emplacements numérotés ou colonnes, codes manquants, règles de thèmes. Les
profils livrés sont dans `profiles/builtin/` (un exemple fictif) ; ceux de l'utilisateur dans
`<profil QGIS>/geodashboard/profiles/`. Au chargement, le plugin enregistre un adaptateur par profil. Le moteur
ne contient rien de propre à une organisation : un modèle dont la diffusion est restreinte reste un simple fichier
hors du plugin (voir [Profils](profils.md)). Un plugin séparé peut toujours enregistrer son propre adaptateur :

```python
from qgis_geodashboard_builder.adapters.registry import default_registry

default_registry.register(MonAdaptateur())      # initGui ; unregister(id) dans unload
```

Un adaptateur ne fait que **proposer** ; l'utilisateur confirme. Le registre (`adapters/registry.py`) écarte les
adaptateurs en échec, les scores hors de 0 à 1 et les indications sur des champs inconnus ; ses rôles suggérés
restent « à confirmer ». Les indicateurs qu'un adaptateur propose ne sont pas encore repris par l'éditeur.
L'adaptateur factice (`adapters/dummy.py`) n'est jamais enregistré par défaut.

## Fils d'exécution

Les traitements longs passent par `QgsTask`, sur une `QgsVectorLayerFeatureSource` créée dans le fil principal.
Aucun widget ni couche du projet n'est manipulé depuis une tâche.

## Dépendances Python

Aucune hors de ce que QGIS fournit. Rien n'est installé automatiquement.
