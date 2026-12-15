# D. Proposition de MVP [Recommandation]

## Parcours

Un assistant en cinq étapes : données → indicateurs → représentation → aperçu →
export.

## Inclus

| Domaine | Contenu |
|---|---|
| Données | Une couche vecteur du projet, polygones ou points |
| Profilage | Type, valeurs distinctes, nulls, min/max, quartiles, valeurs extrêmes ; rôle proposé (identifiant, code, catégorie, effectif, taux, mesure) et **corrigeable** |
| Indicateurs | Champ ou expression QGIS ; compte, somme, moyenne, médiane, min, max ; unité saisie par l'utilisateur, jamais devinée |
| Cartes | Choroplèthe, symboles proportionnels, catégorielle |
| Classification | Quantiles, intervalles égaux, Jenks, seuils saisis |
| Palettes | Séquentielles, divergentes, qualitatives, lisibles par les daltoniens |
| Conseil | Règles expliquées (par exemple : effectif brut → symboles proportionnels) |
| Dashboard | Un template territorial : carte, 3 indicateurs, 1 graphique en barres, 1 tableau, légende, sources |
| Interactions | Un filtre attributaire ; clic sur la carte → indicateurs, graphique, tableau ; réinitialisation |
| Export | Dossier HTML ouvrable par double-clic, plus une copie ZIP |
| Avant export | Liste des champs inclus (tous décochés sauf ceux utilisés), volume estimé, manifeste |
| Sauvegarde | Dans le projet QGIS et en JSON versionné |
| Extension | Interface d'adaptateur, avec un adaptateur factice testé |
| Langue | Français, chaînes traduisibles |

## Exclu

Constructeur visuel, plusieurs couches ou jointures, lignes, rasters, PDF, PNG/SVG,
bureautique, publication web, temporel, flux, multivarié, cartes de chaleur,
INSPIRE, fonds de carte en ligne.

## Règles particulières

- **Agrégation des taux** : une moyenne simple de taux sur une sélection est souvent
  fausse. Pour un taux, l'indicateur demande numérateur et dénominateur ; à défaut,
  seules la médiane et l'étendue sont proposées.
- **Identifiants et codes** : jamais proposés comme mesures.
- **Valeurs manquantes** : classe visible « sans donnée », comptée dans le diagnostic.
- **Classification** (d'après [P3](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md)) : bornes calculées sur les seules valeurs non
  nulles, car QGIS 3.44 compte les NULL comme des zéros pour quantiles et Jenks ; nombre
  de classes lu après calcul ; combinaisons donnant des NaN refusées avec explication.
- **Style** : le dashboard reproduit les trois templates, pas une symbologie QGIS
  quelconque.
- **Données sources** : lecture seule ; le style de la couche du projet n'est pas
  modifié.

## Critères d'acceptation

Les quinze critères du §23 s'appliquent, avec ces précisions mesurables :

| Critère | Précision |
|---|---|
| Hors ligne | Aucune requête réseau à la consultation (testé) |
| Performance | Proposition à valider, d'après [P1](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md) : jusqu'à 10 000 entités et 500 000 sommets, affichage ≤ 3 s, filtre ≤ 0,2 s, zoom ≤ 1 s sur le poste de mesure ; avertissement au-delà |
| Navigateurs | Edge, Chrome et Firefox récents, ouverture en `file://` |
| Compatibilité | Tests passés sur 3.44 **et** 4.4, sinon la version n'est pas déclarée |

## Jeux de validation

A (communes : population, superficie, revenu) et B (qualité de l'air : NO2, PM10,
date) seront **synthétiques et identifiés comme tels**. Un jeu C réel attend la V1.

## État des critères (fin de l'étape 1.7)

| Critère | État |
|---|---|
| Hors ligne | Testé : aucune requête réseau sur Edge, contrôle statique à chaque export |
| Performance | 10 000 entités synthétiques : interface prête en moins de 2 s (Edge). Filtre et zoom non remesurés sur le moteur final . Avertissement implémenté : au-delà de 10 000 entités (dès le choix de la couche et à l'export) ou de 500 000 sommets exportés (à l'export). Mesure sur le moteur final, Chromium intégré à l'application : 12 000 entités de 60 sommets, ouverture 1,0 s, filtre 18 ms, réinitialisation 155 ms |
| Navigateurs | Edge et Chrome : contrôle e2e complet (CDP) sur le dashboard de 14 onglets. Firefox : ouverture en `file://` et rendu de l'accueil vérifiés par capture ; pas de contrôle automatisé (pas de protocole CDP) |
| Compatibilité | Suite complète passée sur 3.44.16 et 4.4.0 ; essai manuel dans l'interface de QGIS non fait |
| Jeux de validation A et B | **Non produits** ; les tests utilisent de petites couches synthétiques |
