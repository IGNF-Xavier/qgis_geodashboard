# E. Architecture du code

> **État au 15 décembre 2026 (version 0.20.1).**

## Règle de dépendance

```
ui  ──►  qgis_io  ──►  core
                        ▲
exporters, adapters ────┘
profiles : lit, normalise et propose à partir des fichiers de profil
```

`core` n'importe ni `qgis` ni Qt (un test d'architecture le vérifie) : il se teste avec un Python ordinaire.

## Arborescence

```
qgis_geodashboard_builder/      # dossier livré dans le ZIP du plugin
  plugin.py                     # actions, chargement, déchargement
  compat.py
  core/        # modèle, configuration, profilage, règles, indicateurs, graphiques, cartes,
               # filtres, mise en page, nettoyage, modèles réutilisables, catalogue, aide
  qgis_io/     # lecture des couches, classification, style, géométries, export, projet, dossier de travail
  exporters/   # dossier HTML, manifeste, vérification, ZIP
  adapters/    # interface publique et registre
  profiles/    # moteur des modèles de données : profil, lecture, normalisation, proposition, curation,
               # menu ; builtin/ (profil fictif) et example/ (jeu d'exemple)
  ui/          # éditeur à sections, canevas de mise en page, aide, catalogue, bibliothèque
  web/         # moteur JavaScript (app.js, style.css) et Leaflet
  help/        # guide lu par le volet d'aide
tests/         # hors du ZIP : unit/, integration/, e2e/
docs/          # site de documentation
tools/         # empaquetage, jeux d'exemple, copie du guide
prototypes/    # P1 à P3
```

Il n'y a ni dossier de traduction, ni algorithme Processing, ni export PDF.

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

`pages` est facultatif : chaque page est un onglet et liste les composants qu'elle affiche (20 onglets au plus),
avec leur position sur la grille (`frames`). Un dashboard peut contenir plusieurs cartes (la principale et 8 à
comparer), jusqu'à 60 graphiques, 120 cartes de chiffres, plusieurs tableaux et des filtres posés dans un onglet.
Le filtre d'en-tête est commun à toutes les pages. L'ancre de l'adresse (`#analysis`) ouvre un onglet. L'exemple
ci-dessus est volontairement réduit : la référence est `core/config.py`.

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
  assets/       app.js, style.css, vendor/ (Leaflet et sa licence)
  data/
    dashboard.js      # configuration
    attributes.js     # colonnes
    geometry.js       # géométries simplifiées
    tables.js         # tables complémentaires
    (+ assets/img/ si des images sont posées sur la page)
  geodashboard-export.json   # manifeste
```

- Les données sont des fichiers `.js` chargés par `<script>`, car `fetch()` sur un
  fichier local est bloqué par les navigateurs. qgis2web emploie ce principe.
- Attributs stockés **par colonnes** pour réduire la taille.
- Géométries : simplification préservant la topologie (tolérance non réglable dans l'éditeur) et
  précision des coordonnées réduite.
- Rendu Leaflet sur canvas.
- Le navigateur ne fait qu'agréger des valeurs ; il n'interprète pas d'expressions QGIS.
- Toute valeur issue des données est échappée avant insertion dans la page.

### Classification

**[Confirmé]** par [P3](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md) : QGIS calcule les bornes à l'export ; le navigateur
attribue la **première** classe telle que `bas <= valeur <= haut`. Les bornes sont écrites
à pleine précision, les valeurs nulles reçoivent la classe « sans donnée ».

### Trois modes à ne pas confondre

| Mode | Ouverture | Disponible |
|---|---|---|
| Dossier direct | Double-clic sur `index.html` (après décompression du ZIP) | Oui |
| Serveur HTTP local | Nécessaire pour tuiles vectorielles ou chargement à la demande par `fetch` | Non |
| Publication web | Dossier copié sur un serveur | Non |

**[Confirmé]** par le prototype [P1](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md) : le
découpage en fichiers n'accélère pas la page à lui seul. La simplification des
géométries est le levier principal ; le dossier est conservé pour la lisibilité et la
maintenance. La tolérance doit être calculée selon l'échelle des données.

## Aperçu

Aucune vue web n'est embarquée : la mise en page se voit dans le canevas natif ([détail](10-editeur-natif.md)).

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
