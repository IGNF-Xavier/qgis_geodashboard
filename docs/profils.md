# Profils

Un **profil** réunit sous un nom ce qu'on réutilise d'un dashboard à l'autre : règles de lecture de tables
statistiques, curation, traductions et présentation. Tous les éléments sont facultatifs. On les gère depuis
l'accueil (**Gérer les profils…**) : importer des fichiers ou un ZIP, exporter pour partager, dupliquer,
supprimer, créer des règles de lecture à partir d'une couche. Pendant la construction, le bandeau permet de
choisir un profil, de l'**Enregistrer** ou de l'**Enregistrer sous** un autre nom. Ils sont rangés dans
`<profil QGIS>/geodashboard/profils/<nom>/` (`profil.json`, `lecture.json`, `curation.json`, `libelles.csv`,
`presentation.geodashboard.json`).

Pour seulement obtenir des couches lisibles, sans dashboard, le bouton « Préparer les couches seulement » ajoute au
projet une couche par jeu de tables, un champ par statistique.

## Règles de lecture

Un profil est un fichier JSON qui décrit comment lire un type de couche. Un profil d'exemple (champs fictifs) est livré
(`qgis_geodashboard_builder/profiles/builtin/example-statistics.json`) : copiez-le comme point de départ. Rien n'est à recompiler ni à réinstaller : un fichier
déposé dans `<profil QGIS>/geodashboard/profiles/` est pris en compte au prochain démarrage de QGIS.

- Même `id` que le profil livré : les clés présentes **surchargent** celles du profil livré, les autres sont gardées.
- Autre `id` (ou nom de fichier) : **nouveau modèle**, bâti à partir des valeurs par défaut.
- Une clé invalide est ignorée avec un message dans le journal de QGIS (étiquette « GeoDashboard Builder »).
- À chaque couche, le profil qui la reconnaît le mieux est choisi automatiquement (1,0 = reconnaissance
  complète, 0,8 colonnes, 0,6 partielle, 0 = ignorée).

## Dispositions

**`"layout": "slots"`** (défaut) : des emplacements numérotés répartis sur plusieurs champs.
Les champs sont reconnus par `fieldPattern`, une expression régulière avec les groupes
`(?P<n>…)` (numéro, facultatif) et `(?P<role>…)` (jeton listé dans `slotSuffixes`). Sans `fieldPattern`,
il est construit avec `slotPrefix` et `slotSuffixes`. L'ordre des champs dans la couche est sans effet ; un
champ nouveau ou inconnu est ignoré ; un emplacement n'existe que s'il a un libellé et une valeur ou un pourcentage.

**`"layout": "columns"`** : chaque champ numérique est une statistique (`columns.include`, `exclude`,
`percent` : expressions régulières ; `label` : « alias » ou « name » ; `minColumns`).

Non couvert : une couche où chaque entité occupe plusieurs lignes (une ligne par statistique).

## Clés

| Clé | Rôle |
|---|---|
| `id`, `description` | identité du modèle |
| `layout` | `slots` ou `columns` |
| `slotPrefix`, `slotSuffixes` (`label`, `count`, `percent`, `estimate`, `source`, `citation`), `fieldPattern` | reconnaissance des champs d'emplacement |
| `collectionField`, `minSlots` | confiance de reconnaissance |
| `nameFields`, `identifierFields`, `metadataFields`, `metadataPrefixes` | rôles des autres champs |
| `missingNumbers`, `suggestedNumbers`, `alsoMissing`, `missingTexts` | valeurs manquantes (officielles, ambiguës, constatées, textes) |
| `sources` | registre des sources : `prefix`, `id`, `citation` (séries `SRC_ID`, `SRC_2_ID`… et `SRC_TEXT`…) d'où viennent les citations |
| `percentMax` | seuil de contrôle des pourcentages |
| `maxFields` | champs par couche normalisée (5 à 58 : l'éditeur en lit 60 au plus) |
| `themes` | rangement des tables nationales : `separator`, `totalWords`, `dominantShare`, `minGroup`, `maxGroups`, `maxBars`, `pairs` (couples gauche/droite pour les pyramides : `left`, `right` expressions, `leftLabel`, `rightLabel`, `strip`) |

## Exemple : un modèle compact

```json
{
  "id": "compact",
  "fieldPattern": "^S(?P<n>\\d+)(?P<role>[LVP])$",
  "slotSuffixes": {"label": "L", "count": "V", "percent": "P"},
  "collectionField": "",
  "minSlots": 2,
  "nameFields": ["NOM"],
  "missingNumbers": [-1]
}
```


# Curation d'un pays {#curation}

La proposition automatique lit les libellés tels que la livraison les donne. La curation y met le jugement
éditorial, sans code. Deux fichiers, côte à côte, dans le dossier de sortie (ou `<profil QGIS>/geodashboard/`) :

- **`curation_libelles.csv`**, le tableau à remplir. La proposition l'écrit elle-même : une ligne par texte
  rencontré (noms de champs, thèmes, libellés), colonne « Texte d'origine » et colonne « Traduction » vide.
  Remplissez la traduction dans Excel ou dans QGIS (les libellés des champs d'une couche se saisissent aussi dans l'éditeur, section « Champs et nettoyage »), puis relancez la proposition : les lignes renseignées sont
  appliquées, les lignes vides gardent le texte d'origine, les traductions déjà saisies sont conservées.
- **`curation.json`**, pour ce qui n'est pas une traduction :

| Clé | Rôle |
|---|---|
| `title`, `intro` | titre du dashboard, texte d'introduction de l'Accueil |
| `glossary` | libellé entier -> traduction (le tableau CSV s'y ajoute) |
| `words` | mot ou groupe de mots -> traduction (le plus long d'abord) |
| `layers` | expression sur le nom de couche -> titre de l'onglet |
| `drop` / `keep` | statistiques écartées / seules gardées (expressions) |
| `tabs` | regroupe des couches en un onglet : `{"title": …, "layers": [expressions]}` |
| `limits` | puces ajoutées à la section « Limites » |
| `charts` | regroupe des statistiques de thèmes différents dans un graphique : `{"title": …, "match": [expressions sur le libellé d'origine ou traduit], "layers": [expressions sur les noms de couches, facultatif]}` ; au moins deux statistiques |
| `cards` | statistiques montrées en cartes d'indicateurs (chiffres clés en tête d'onglet) plutôt qu'en barres : `{"match": [expressions], "layers": [expressions, facultatif], "page": "titre de l'onglet, facultatif"}` ; valeur de l'année la plus récente, `%` pour un pourcentage |
| `map` | champs de la carte principale : `{"size": expression, "color": expression}` sur les noms de champs (après traduction) ; le premier champ qui correspond est pris, sinon le choix automatique est gardé et signalé |
| `mainCharts` | 2 à 20 graphiques par entité sur l'onglet Territoires (par défaut `maxChartsPerPage`) ; ceux déjà visibles sur la carte ou en carte d'indicateur ne sont pas répétés |
| `maxChartsPerPage` | 2 à 20 graphiques par onglet (8 par défaut) |

Les couches qui ne diffèrent que par l'année (2019, 2024…) sont fusionnées en graphiques à plusieurs séries.

## Fichiers communs à tous les profils

Tous dans `<profil QGIS>/geodashboard/` :

| Fichier | Rôle |
|---|---|
| `profiles/<modèle>.json` | un profil par modèle de données (même `id` qu'un profil livré : surcharge clé par clé) |
| `curation.json` | curation par défaut (le `curation.json` du dossier de sortie a la priorité) |
| `curation_libelles.csv` | traductions des libellés (`Texte d'origine;Traduction`) |

## Importer ses fichiers sans toucher au dossier

**Gérer les profils…** :

- **Nouvelles règles de lecture…** : un formulaire, à partir d'une couche du projet, sans écrire de JSON.
- **Exemple de règles de lecture…** : enregistre `mon-modele.json`, à adapter (`id`, noms de champs, codes
  manquants).
- **Importer…** : un ou plusieurs `.json` / `.csv`, ou le ZIP d'un profil. Chaque fichier est reconnu à son
  contenu (règles : `id`, `slotPrefix`, `fieldPattern`… ; curation : `tabs`, `charts`, `cards`… ;
  traductions : CSV `Texte d'origine;Traduction`) et validé. Un fichier illisible est refusé, une clé inconnue
  signalée sans bloquer. Aucun redémarrage de QGIS n'est nécessaire.
- **Jeu d'exemple complet…** : crée un dossier `exemple_geodashboard` avec 4 couches fictives (pays imaginaire
  « Freedonie »), des règles, une curation, des traductions françaises et un `LISEZMOI.txt`.
- **Ouvrir le dossier** et **Dossier de modèles partagé…** : pour partager entre collègues.

Les profils sont propres à votre poste : un modèle confidentiel n'entre jamais dans le plugin.

Clés propres à la proposition : `sourceName` (nom de la source principale, onglet Accueil) et `deliveryNote`
(première note de l'onglet Sources, par exemple une restriction de diffusion).

Dans la curation, les expressions de `map`, `cards` et `charts` portent sur les textes **déjà traduits** pour
les champs de la carte (`map`) et sur les textes d'origine pour les statistiques nationales (`cards`, `charts`).
Les données d'exemple sont régénérées par `tools/make_example.py`.
