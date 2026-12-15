# D. Périmètre du MVP et ce qui l'a dépassé

> **État au 15 décembre 2026 (version 0.20.1).** Le MVP est réalisé et largement dépassé. La première partie
> garde le périmètre proposé au départ, avec ce qu'il est devenu.

## Périmètre initial et état

| Domaine | Proposé pour le MVP | Aujourd'hui |
|---|---|---|
| Parcours | Assistant en cinq étapes | Éditeur en **sept sections**, navigation libre |
| Données | Une couche polygones ou points | Plus des tables complémentaires (avec jointure), et les tables sans géométrie |
| Profilage | Rôle proposé et corrigeable | Fait, avec libellés saisis et nettoyage des valeurs manquantes |
| Indicateurs | Compte, somme, moyenne, médiane, min, max ; expressions QGIS | Fait, plus le rapport de sommes et un catalogue ; **les expressions QGIS ne sont pas proposées** |
| Cartes | Choroplèthe, symboles proportionnels, catégorielle | Plus style QGIS, cercles colorés, camemberts, barres, points, bivarié, cartes à comparer |
| Classification | Quantiles, intervalles égaux, Jenks, seuils | Fait |
| Dashboard | Un modèle territorial | Onglets libres (20 au plus), tuiles sur une grille, filtres par onglet |
| Graphiques | Un graphique en barres | 14 types, jusqu'à 60 graphiques |
| Export | Dossier et ZIP | Fait, avec manifeste et vérification après écriture |
| Sauvegarde | Projet QGIS et JSON versionné | Plus modèles, bibliothèque et dossier de travail |
| Extension | Interface d'adaptateur | Fait, plus les profils JSON |
| Langue | Français, chaînes traduisibles | Français **seulement** ; les chaînes ne sont pas encore préparées pour la traduction |

## Règles qui restent en vigueur

- **Agrégation des taux** : un taux n'est pas sommé ; un rapport est calculé comme rapport de sommes.
- **Identifiants et codes** : jamais proposés comme mesures.
- **Valeurs manquantes** : classe visible « sans donnée ».
- **Classification** (d'après [P3](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md)) : bornes
  calculées sur les seules valeurs non nulles, car QGIS 3.44 compte les NULL comme des zéros pour quantiles et Jenks.
- **Données sources** : lecture seule ; le style de la couche du projet n'est pas modifié.

La règle « le dashboard reproduit trois modèles, pas une symbologie QGIS » est **abandonnée** : depuis la 0.8.0,
la carte peut reprendre le style de la couche.

## Critères d'acceptation

| Critère | État |
|---|---|
| Hors ligne | Aucune requête réseau (contrôle navigateur et contrôle statique à chaque export) |
| Performance | Sur données synthétiques : 10 000 entités, interface prête en moins de 2 s (Edge) ; 12 000 entités de 60 sommets, ouverture 1,0 s, filtre 18 ms. Avertissement au-delà de 10 000 entités ou 500 000 sommets. Mesures antérieures aux graphiques et cartes ajoutés depuis |
| Navigateurs | Edge et Chrome : contrôle automatisé, lancé à la main. Firefox : rendu vérifié par capture |
| Compatibilité | 562 tests passés sur QGIS 3.44.16 et 4.4.0 |
| Essai dans QGIS | Menu et parcours essayés sur 3.44 par pilotage du programme ; pas de recette complète à la souris, ni d'essai manuel sur 4.4 |
| Jeux de validation | Deux jeux **fictifs** publiés (tutoriel et exemple) ; aucun jeu réel diffusable |
