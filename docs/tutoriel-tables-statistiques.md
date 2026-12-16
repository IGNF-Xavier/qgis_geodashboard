---
title: "Tutoriel 2 : tables statistiques, profil et curation"
---

# Tutoriel 2 : des tables statistiques, avec un profil et une curation

**Durée** : 30 minutes. **Prérequis** : le [tutoriel 1](tutoriel-premier-dashboard.md) (ou au moins l'éditeur
vu une fois).

Certaines livraisons de données ne sont pas « une ligne = une entité, une colonne = une variable » :
une ligne par pays, et des dizaines de **statistiques numérotées** (`ITEM`, `ITEM_2`… `ITEM_30`), chacune avec
son libellé, sa valeur, son pourcentage et sa source. Aucun graphique ne se construit sur de tels champs
sans les avoir d'abord **remis à plat**. C'est le rôle des trois fichiers de ce tutoriel :

| Fichier | À quoi il sert | Qui le fait |
|---|---|---|
| **Profil** (`.json`) | décrit comment lire le modèle de données : noms des champs, codes de valeur manquante | une fois par modèle de données |
| **Curation** (`curation.json`) | le jugement éditorial : titre, onglets, graphiques regroupés, chiffres clés, champs de la carte | une fois par livraison ou par pays |
| **Traductions** (`curation_libelles.csv`) | le texte d'origine de chaque libellé et sa traduction | rempli au fil de l'eau |

Le plugin livre un **jeu complet et fictif** (pays imaginaire « Freedonie », chiffres inventés) : on le suit
ici de bout en bout.

![Le dashboard obtenu : onglet Population](assets/img/t2-dashboard-p1.png)

## 1. Essayer en un clic, ou copier le jeu d'exemple

Sur l'accueil, **Essayer : statistiques fictives** charge les données et propose le dashboard. Pour suivre le
circuit pas à pas : **Gérer les profils… > Jeu d'exemple complet…**, choisissez un dossier (par exemple
`Documents`). Un dossier `exemple_geodashboard` est créé avec :

```text
exemple_geodashboard/
  donnees_exemple.gpkg        4 couches : districts (avec géométrie), démographie du pays,
                              marché du travail 2019 et 2024
  curation.json               titres, onglets, graphiques, cartes d'indicateurs, carte principale
  curation_libelles.csv       traductions françaises
  LISEZMOI.txt
```

Le profil, lui, est **livré avec le plugin** (`example-statistics`) : rien à installer pour l'exemple.

## 2. Ajouter les couches au projet

Dans QGIS, **Couche > Ajouter une couche vectorielle**, choisissez `donnees_exemple.gpkg` et cochez les quatre
couches. Les noms commencent par `Example…` : `ExampleDemographyDistricts2024` (les six districts),
`ExampleDemographyCountry2024` (une ligne pour le pays), `ExampleLabourCountry2019` et `…2024`.

Ouvrez la table d'une couche pour voir le modèle : un champ `AREA_NAME`, puis `ITEM`, `ITEM_LBL`, `ITEM_COUNT`,
`ITEM_PERCENT`, `ITEM_SRC_ID`, puis `ITEM_2`, `ITEM_2_LBL`…, jusqu'à `ITEM_30`. C'est la forme décrite par le
profil `example-statistics`.

## 3. Préparer le dossier de sortie

Créez un dossier **vide** (par exemple `sortie_freedonie`) et copiez-y `curation.json` et
`curation_libelles.csv` du jeu d'exemple. À chaque proposition, l'extension y cherche ces deux fichiers et les
applique.

> Pour ne pas copier les fichiers chaque fois, importez-les une fois pour toutes dans un profil
> (**Gérer les profils… > Importer…**) et choisissez ce profil au moment de proposer. La curation du dossier de
> sortie reste prioritaire.

## 4. Lancer la proposition

Accueil > **À partir de couches statistiques** : cochez les couches, indiquez le dossier de sortie, puis
**Proposer un dashboard**. L'extension :

1. reconnaît les couches décrites par un profil (vous cochez celles à utiliser) ;
2. les **normalise** : une ligne par statistique, avec libellé, valeur, pourcentage, année et source ;
3. applique la **curation** et les **traductions** ;
4. construit un dashboard complet et ouvre l'éditeur dessus.

Vous retrouvez ensuite le même éditeur que dans le [tutoriel 1](tutoriel-premier-dashboard.md), avec une
proposition déjà faite : modifiez ce que vous voulez dans chaque section, puis exportez.

Le résultat (jeu d'exemple) :

| Onglet | Contenu |
|---|---|
| Accueil | titre, texte d'introduction, repères (territoire, couches, périodes, source) |
| Territoires | carte des districts (taille = population totale, couleur = taux de chômage), chiffres clés, graphiques par district |
| Population | chiffres clés nationaux, pyramide des âges, tableau |
| Travail et économie | produit intérieur brut et croissance en cartes, graphiques 2019 / 2024 |
| Tableau | les statistiques en table |
| Sources | citations lues dans les données |

![Onglet Accueil](assets/img/t2-dashboard-about.png)

![Onglet Territoires](assets/img/t2-dashboard-main.png)

![Onglet Travail et économie : graphiques comparant 2019 et 2024](assets/img/t2-dashboard-p2.png)

Les couches qui ne diffèrent que par l'année (2019, 2024) sont **fusionnées** en graphiques à plusieurs séries.

## 5. Comprendre la curation, ligne à ligne

Ouvrez `curation.json`. Chaque clé produit un effet visible :

```json
{
  "title": "Freedonie : population et travail (exemple)",
  "intro": "Exemple fictif livré avec GeoDashboard Builder : …",
  "words": { "Demography": "Démographie", "Labour": "Travail", "Country": "Pays" },
  "tabs": [
    { "title": "Population",          "layers": ["Demography"] },
    { "title": "Travail et économie", "layers": ["Labour"] }
  ],
  "limits": ["Données fictives : ne pas citer."],
  "maxChartsPerPage": 10,
  "mainCharts": 4,
  "charts": [
    { "title": "Taux de chômage", "match": ["unemployment rate"], "layers": ["Labour"] }
  ],
  "cards": [
    { "match": ["^Gross domestic product"], "layers": ["Labour"], "page": "Travail et économie" },
    { "match": ["^Total population", "^Urban population", "^Rural population"],
      "layers": ["Demography Country"] }
  ],
  "map": { "size": "^Population totale$", "color": "^Taux de chômage" }
}
```

| Clé | Effet dans le résultat |
|---|---|
| `title`, `intro` | le titre en haut de page et le texte de l'onglet Accueil |
| `words` | traduit un mot dans tous les libellés (« Demography » devient « Démographie ») |
| `tabs` | regroupe des couches en onglets : ici « Population » et « Travail et économie » |
| `limits` | ajoute une puce à la section « Limites » de l'Accueil |
| `maxChartsPerPage`, `mainCharts` | plafonne le nombre de graphiques par onglet et sur l'onglet Territoires |
| `charts` | **regroupe** des statistiques de thèmes différents dans un seul graphique : ici les trois taux de chômage (ensemble, femmes, hommes) |
| `cards` | montre des statistiques en **cartes d'indicateurs** plutôt qu'en barres : PIB, population totale, urbaine, rurale |
| `map` | choisit les champs de la carte principale : taille et couleur |

La liste complète des clés est dans [Profils, curation et traductions](profils.md#curation).
Deux pièges fréquents :

- Les expressions de `cards` et `charts` s'appliquent au **texte d'origine** de la statistique (en anglais ici :
  `^Gross domestic product`), alors que celles de `map` portent sur le nom **déjà traduit** (`^Population totale$`).
- `match` et `layers` sont des **expressions régulières**, insensibles à la casse ; `^` ancre le début du texte.

## 6. Remplir les traductions

La proposition **écrit elle-même** `curation_libelles.csv` dans le dossier de sortie : une ligne par texte
rencontré, la colonne de droite vide tant que vous ne l'avez pas remplie.

```text
Texte d'origine;Traduction
Employment by sector;Emploi par secteur
Example Demography Country;Démographie du pays
Female 0-9 years old;Femmes 0-9 ans
Agriculture;Agriculture
```

1. Ouvrez le fichier dans un tableur (séparateur « ; », encodage UTF-8).
2. Remplissez la colonne « Traduction ». Une ligne laissée vide garde le texte d'origine.
3. Relancez **Proposer un dashboard** sur le même dossier : les lignes renseignées sont appliquées, et celles que
   vous aviez déjà saisies sont conservées.

Dans le jeu d'exemple, le fichier est déjà rempli : essayez d'en vider une ligne, relancez, et le libellé
reprend son texte d'origine.

## 7. Décrire VOS données : le profil {#decrire-ses-donnees}

Le jeu d'exemple marche parce que le profil `example-statistics` décrit ses champs. Pour vos propres tables :

Le plus simple : **Gérer les profils… > Nouvelles règles de lecture…**, choisissez une de vos couches et la forme
de ses colonnes ; le formulaire indique combien de statistiques sont reconnues. Pour un réglage fin :

1. **Gérer les profils… > Exemple de règles de lecture…** : enregistre `mon-modele.json`.
2. Ouvrez-le et adaptez au moins :
   - `id` : un identifiant nouveau (sinon le fichier **surcharge** les règles livrées, clé par clé) ;
   - `slotPrefix` et `slotSuffixes` (ou `fieldPattern`) : les noms de vos champs de statistiques ;
   - `nameFields`, `identifierFields` : le champ du nom de l'entité et celui de l'identifiant ;
   - `missingNumbers` : les codes qui signifient « pas de valeur » (`-999999`, `-9999`…).
3. **Importer…** : le fichier est reconnu à son contenu, validé et pris en compte **sans redémarrer QGIS**.
4. Ajoutez votre couche au projet : reconnue, elle peut être cochée dans « À partir de couches statistiques » ;
   sinon, revoyez les noms de champs (tableau ci-dessous).

Le profil est choisi automatiquement : pour chaque couche, celui qui la reconnaît le mieux (1,0 = reconnaissance
complète, 0,8 = colonnes, 0,6 = partielle).

### Si la couche n'est pas reconnue

| Message | Cause probable | Remède |
|---|---|---|
| « Aucune couche statistique reconnue… » | les noms de champs ne correspondent pas | vérifiez `slotPrefix`, `slotSuffixes` ou `fieldPattern` du profil |
| Statistiques manquantes | un emplacement n'existe que s'il a un libellé **et** une valeur ou un pourcentage | vérifiez les champs `…_LBL` et `…_COUNT` de la couche |
| Valeurs aberrantes (−999999) | code de valeur manquante inconnu du profil | ajoutez-le à `missingNumbers` |
| Un champ est ignoré | il n'est ni un emplacement ni un champ de métadonnée | listez-le dans `metadataFields` ou `metadataPrefixes` |

## 8. Garder son travail

Après la proposition, un **dossier de travail** (`travail/`) est écrit dans le dossier de sortie : le dashboard et
ses tables. Rouvrez-le plus tard par **Ouvrir un dossier de travail…** (accueil), vos réglages sont
conservés. Pour partager le mode de fabrication plutôt que le résultat, **donnez à vos collègues les trois
fichiers** (profil, curation, traductions) : ou le profil exporté (**Exporter pour partager…**) : ils l'importent et obtiennent le même dashboard.
