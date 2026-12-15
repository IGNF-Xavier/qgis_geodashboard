# E. Architecture du code [Recommandation]

## Règle de dépendance

```
ui  ──►  qgis_io  ──►  core
                        ▲
exporters, adapters ────┘
```

`core` n'importe ni `qgis` ni Qt : il se teste avec un Python ordinaire. Seuls
`qgis_io` et `ui` touchent à QGIS.

## Arborescence

```
qgis_geodashboard_builder/      # dossier livré dans le ZIP du plugin
  __init__.py                   # classFactory
  metadata.txt
  plugin.py                     # actions, chargement, déchargement
  core/
    model.py                    # dataclasses : source, indicateur, vue, dashboard
    config.py                   # lecture, validation, migrations du JSON
    profiler.py                 # profil à partir de colonnes de valeurs
    rules.py                    # recommandations expliquées
    indicators.py               # agrégations
    palettes.py
  qgis_io/
    layer_reader.py             # description, contrôle, lecture des attributs, QgsTask
    classification.py           # classes calculées par QGIS sur valeurs non nulles
    project_store.py            # sauvegarde dans le .qgz, recherche des couches
    # géométries et reprojection : étape 1.4, avec l'export
  exporters/
    html_folder.py
    manifest.py
  adapters/
    base.py                     # interface publique
    registry.py
  ui/
    wizard/                     # une page par étape
  compat.py                     # seul endroit autorisé à tester les versions
  templates/                    # JSON : cartes et dashboard
  web/                          # moteur JavaScript et bibliothèques embarquées
  i18n/
tests/                          # hors du ZIP
docs/
tools/                          # empaquetage
```

Un seul module `compat.py` au lieu d'un paquet : à scinder si le besoin apparaît.
Pas de dossier `processing/` ni `pdf/` avant d'en avoir l'usage.

## Format de configuration

JSON, validé par du code Python (sans dépendance à `jsonschema`).

```json
{
  "format": "geodashboard",
  "formatVersion": 1,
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
  "components": [{"id": "table", "type": "table", "options": {"fields": ["NOM_COM", "density"]}}],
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

`pages` est facultatif (format 1 inchangé) : chaque page est un onglet et liste les composants qu'elle
affiche, par identifiant. Un composant n'est que sur une page ; le filtre (en-tête) est commun et ne se
place pas ; un composant placé nulle part n'est pas affiché (avertissement). Sans `pages`, le moteur web
crée une page « Tableau de bord » et une page « Sources ». Au plus 8 pages, titres de 60 caractères.
Le moteur place les blocs existants (carte et légende, cartes de chiffres, graphique, tableau, sources) :
il n'y a qu'une carte, un graphique et un tableau par dashboard. L'ancre de l'adresse (`#analysis`)
ouvre un onglet.

`missingValues` et `numericText` sont facultatifs (absents si aucun nettoyage) : codes à traiter
comme « sans donnée » et champs texte à lire comme des nombres. Ils sont rejoués à chaque export.

- Chemins relatifs au fichier de configuration ; couche introuvable → l'utilisateur
  en désigne une autre.
- Les identifiants de connexion à une base ne sont **jamais** enregistrés.
- `formatVersion` augmente à chaque rupture, avec une fonction de migration testée.

## Export HTML en dossier

```
export/
  index.html
  assets/       leaflet, echarts, runtime.js, style.css, licences
  data/
    dashboard.js      # configuration
    attributes.js     # colonnes
    geometry.js       # géométries simplifiées
  manifest.json
```

- Les données sont des fichiers `.js` chargés par `<script>`, car `fetch()` sur un
  fichier local est bloqué par les navigateurs. qgis2web emploie ce principe.
- Attributs stockés **par colonnes** pour réduire la taille.
- Géométries : simplification préservant la topologie (réglable, désactivable) et
  précision des coordonnées réduite.
- Rendu Leaflet sur canvas.
- Les expressions sont évaluées à l'export ; le navigateur ne fait qu'agréger des
  valeurs, il n'interprète pas d'expressions QGIS.
- Toute valeur issue des données est échappée avant insertion dans la page.

### Classification

**[Confirmé]** par [P3](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md) : QGIS calcule les bornes à l'export ; le navigateur
attribue la **première** classe telle que `bas <= valeur <= haut`. Les bornes sont écrites
à pleine précision, les valeurs nulles reçoivent la classe « sans donnée ».

### Trois modes à ne pas confondre

| Mode | Ouverture | MVP |
|---|---|---|
| Dossier direct | Double-clic sur `index.html` (après décompression du ZIP) | Oui |
| Serveur HTTP local | Nécessaire pour tuiles vectorielles ou chargement à la demande par `fetch` | Non |
| Publication web | Dossier copié sur un serveur | Non |

**[Confirmé]** par le prototype [P1](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md) : le
découpage en fichiers n'accélère pas la page à lui seul. La simplification des
géométries est le levier principal ; le dossier est conservé pour la lisibilité et la
maintenance. La tolérance doit être calculée selon l'échelle des données.

## Aperçu

**[Confirmé]** Sur la 3.44.16 de ce poste, QtWebKit est présent et QtWebEngine
absent. **[Recommandation]** L'aperçu ouvre le dossier généré dans le navigateur du
système ; aucune vue web n'est embarquée dans QGIS.

## Contrôle de l'export

Après l'écriture, `exporters/verify.py` relit le dossier et le compare au manifeste
(`geodashboard-export.json`, avec une empreinte SHA-256 par fichier). Il refuse : un fichier
modifié, absent ou non annoncé ; des champs diffusés différents de ceux annoncés ; une
bibliothèque différente de celle du plugin ; une référence réseau ou une politique de sécurité
absente dans le moteur ; un chemin local dans les fichiers. En cas d'échec, l'export retire ce
qu'il vient d'écrire. Avant l'export, l'assistant affiche les champs diffusés, ceux qui restent
sur le poste et le volume des attributs. Une copie ZIP est possible, jamais écrasée.

Limite : le texte des données (attributs) peut contenir des adresses web légitimes ; il n'est
donc pas soumis au contrôle réseau, seulement au contrôle des chemins locaux (avertissement).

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

`columns` contient les valeurs lues et déjà nettoyées, ce qui permet de lire des libellés dans les
données. Un `FieldHint` peut porter un `label` affiché à la place du nom du champ.

**Modèles de données (`profiles/`).** Un adaptateur générique, `ProfileAdapter`, lit n'importe quel modèle
décrit par un fichier JSON (le profil) : emplacements numérotés ou colonnes, codes manquants, règles de thèmes.
Les profils livrés sont dans `profiles/builtin/` (un exemple fictif) ; ceux de l'utilisateur dans
`<profil QGIS>/geodashboard/profiles/`. Au chargement, le plugin enregistre un adaptateur par profil. Le moteur
(`reader.py`, `normalise.py`, `propose.py`, `curation.py`) ne contient rien de propre à une organisation : un modèle
dont la diffusion est restreinte reste un simple fichier hors du plugin (voir `docs/profils.md`). Un plugin
séparé peut toujours enregistrer son propre adaptateur :

```python
from qgis_geodashboard_builder.adapters.registry import default_registry

default_registry.register(MonAdaptateur())      # initGui ; unregister(id) dans unload
```

Un adaptateur ne fait que **proposer** ; l'utilisateur confirme. Le registre
(`adapters/registry.py`) écarte les adaptateurs en échec, les scores hors de 0 à 1 et les
indications sur des champs inconnus ; ses rôles suggérés restent « à confirmer ». Les
indicateurs qu'un adaptateur propose ne sont pas encore repris par l'assistant. L'adaptateur
factice (`adapters/dummy.py`) n'est jamais enregistré par défaut.

## Fils d'exécution

Les traitements longs passent par `QgsTask`, sur une
`QgsVectorLayerFeatureSource` créée dans le fil principal. Aucun widget ni couche du
projet n'est manipulé depuis une tâche.

## Dépendances Python

Aucune hors de ce que QGIS fournit. Rien n'est installé automatiquement.
