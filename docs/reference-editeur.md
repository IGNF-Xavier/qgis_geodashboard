---
title: "Référence : l'éditeur"
---

# Référence de l'éditeur

La fenêtre s'ouvre sur l'**accueil** (créer, reprendre, profils). L'écran de travail a l'**aperçu** au centre, les
**réglages** à droite, la palette **Ajouter** et les **sections** à gauche, et en haut le bandeau du projet
(titre, profil, Aperçu dans le navigateur, Exporter…, Aide, Accueil). Cliquer un élément de l'aperçu ouvre ses
réglages.

![L'accueil](assets/img/accueil.png)

Cette page est un **index illustré** ; le détail de chaque réglage est dans le [guide utilisateur](guide.md).

| # | Section | Pour faire quoi |
|---|---|---|
| 1 | [Données](#donnees) | choisir la couche, la lire, ajouter des tables complémentaires |
| 2 | [Champs et nettoyage](#champs) | donner un rôle et un libellé à chaque champ, traiter les valeurs manquantes |
| 3 | [Carte](#carte) | variable cartographiée, représentation, classification, filtres |
| 4 | [Chiffres](#indicateurs) | les chiffres clés |
| 5 | [Graphiques](#graphiques) | jusqu'à 60 graphiques |
| 6 | [Dashboard](#mise-en-page) | titre, accueil, onglets, grille de tuiles, filtres par onglet, tableaux |
| 7 | [Export](#export) | dossier HTML, ZIP, dossier de travail |

## Profils {#profils}

![Gestion des profils](assets/img/profils.png)

Voir [Profils, curation et traductions](profils.md).

## 1. Données {#donnees}

![Section Données](assets/img/t1-02-donnees-lues.png)

- **Couche** : polygones ou points. Une table sans géométrie est acceptée (pas de carte). L'extension indique
  le nombre d'entités, de champs, le système de coordonnées et les problèmes bloquants (couche invalide, vide).
- **Lire les données** charge les valeurs en arrière-plan (60 champs au plus). Votre couche n'est jamais modifiée.
- Le **profil** du bandeau reprend la présentation d'un dashboard déjà fait ; **Ouvrir un dashboard…** reprend
  un dossier de travail.
- **Tables complémentaires** : une autre couche du projet lue à côté de la principale (par exemple une pyramide des
  âges par région). Avec une **jointure** (champ de la table = champ de la couche), ses graphiques suivent le filtre
  et la sélection de la carte.

## 2. Champs et nettoyage {#champs}

![Section Champs](assets/img/t1-04-champs-confirmes.png)

| Colonne | Contenu |
|---|---|
| Champ | nom dans la couche |
| Alias existant | alias QGIS du champ, s'il en a un |
| Libellé du dashboard | **modifiable** : remplace le nom du champ partout dans le dashboard |
| Rôle | identifiant, code, nom, catégorie, effectif, taux, mesure, date, ignorer |
| Confirmé | à cocher quand le rôle vous convient ; changer le rôle coche la case |
| Pourquoi | la raison du rôle proposé |

Rôles :

| Rôle | Pour quoi faire |
|---|---|
| Identifiant, Code, Nom | repérer les entités ; jamais cartographiés |
| Catégorie | filtre, regroupement, carte par catégories |
| Effectif | somme possible (population) |
| Taux | moyenne possible, jamais sommé |
| Mesure | une valeur continue (superficie, revenu) |
| Date | période d'une série |
| Ignorer | n'est pas diffusé |

Au-dessus du tableau, deux zones : **codes de valeur manquante** (`-9999, 99999`) et **textes à traiter comme
manquants** (`inconnu; non renseigné`, séparés par « ; »). L'extension propose aussi, d'elle-même, les codes
suspects qu'elle repère.

## 3. Carte {#carte}

![Section Carte et dashboard](assets/img/t1-05-carte.png)

| Réglage | Effet |
|---|---|
| Titre | titre du dashboard |
| Onglet d'accueil | intitulé, informations clés (une par ligne, « Libellé : valeur »), texte mis en forme |
| Variable à cartographier | un effectif, un taux, une mesure ou une catégorie |
| Rapporter à | dénominateur facultatif : un effectif divisé par un autre champ devient un taux (rapport de sommes) |
| Représentation | voir ci-dessous |
| Classification | quantiles, intervalles égaux, seuils naturels (Jenks), 2 à 9 classes, ou seuils saisis à la main |
| Filtres du dashboard | jusqu'à 5 champs : liste à cocher pour une catégorie, deux curseurs pour un nombre |
| Disposition | une seule page ou plusieurs onglets, point de départ de la mise en page |

### Représentations de la carte {#representations-carte}

L'extension **classe** les représentations (recommandé, possible, déconseillé) et dit pourquoi ; les impossibles
ne sont pas proposées.

| Représentation | Quand |
|---|---|
| Carte choroplèthe | un taux ou une valeur rapportée à une surface ou à une population |
| Carte par catégories | un champ de catégories |
| Symboles proportionnels | un effectif ou une mesure absolue : la surface du cercle suit la valeur (compensation de Flannery en option) |
| Cercles colorés par un taux | taille = une variable, couleur = classes d'une seconde variable |
| Camemberts, barres sur la carte | 2 à 8 champs cochés |
| Barres empilées sur la carte | la hauteur montre le total, les tranches la répartition |
| Diagramme texte | 1 à 8 valeurs écrites sur chaque entité |
| Cercles de Dorling | des cercles de surface proportionnelle, sans chevauchement |
| Anamorphose contiguë | des territoires déformés selon la variable, toujours voisins (polygones) |
| Densité de points | un point pour une quantité (polygones) |
| Aplats bivariés | deux variables, trois classes chacune (polygones) |
| Diagrammes de la couche QGIS | reprend les diagrammes réglés dans la couche : type, champs, couleurs, taille |
| Style de la couche QGIS | reprend la symbologie de la couche : classes, couleurs, contours |
| Pas de carte | chiffres, graphiques et tableau seulement |

🖼️ [Chaque représentation en image](guide.md#representations-en-images), dans le guide utilisateur.

## 4. Chiffres {#indicateurs}

![Section Cartes d'indicateurs](assets/img/t1-06-indicateurs.png)

Chaque carte montre un chiffre recalculé selon le filtre et la sélection. Réglages : titre, données, **calcul**
(nombre d'entités, somme, moyenne, médiane, minimum, maximum, rapport de deux champs…), champ, unité, décimales,
sous-titre, source affichée. 120 cartes au plus, tous onglets confondus. Boutons : **Ajouter une carte**, **Catalogue d'indicateurs…**, **Supprimer**,
**Revenir aux cartes proposées**, **Garder cette carte dans mon catalogue**.

## 5. Graphiques {#graphiques}

![Section Graphiques](assets/img/t1-07-graphique.png)

« Ajouter un graphique » propose un type selon vos champs ; 60 graphiques au plus. Un graphique **dont les champs
ne sont plus utilisables** est marqué ⚠ et bloque l'export jusqu'à correction.

### Types de graphiques {#types-graphiques}

| Type | Montre |
|---|---|
| Barres par catégorie | un indicateur pour chaque valeur d'un champ de catégorie |
| Répartition entre plusieurs champs | la part de chaque champ (un champ par domaine) |
| Barres empilées / groupées | une catégorie découpée par plusieurs champs |
| Pyramide | deux côtés (hommes / femmes), une ligne par classe ou un couple de champs par classe ; deux pyramides superposables |
| Nuage de points | la relation entre deux champs, avec étiquette de point |
| Série temporelle | une valeur par période |
| Histogramme | la distribution d'un champ en 3 à 40 classes |
| Boîtes à moustaches | médiane, quartiles et valeurs extrêmes, par catégorie |
| Diagramme triangulaire | trois parts qui font un tout |
| Courbe de Lorenz et Gini | la concentration d'une valeur |
| Rang-taille | valeurs classées, axes logarithmiques |
| Flux : Sankey, matrice origine-destination | à partir d'une table de flux (origine, destination, valeur) |

![Histogramme](assets/img/t1-07b-histogramme.png)

Les valeurs affichées sont des **sommes sur les entités visibles** : un graphique suit le filtre et la sélection.

## 6. Dashboard {#mise-en-page}

![Section Mise en page](assets/img/t1-08-mise-en-page.png)

Une grille de 12 colonnes. Barre d'outils : **Onglet** (page à disposer), **Onglets** (ajouter, renommer, déplacer,
supprimer), **Mode consultation**, **Annuler / Rétablir**, **Ajouter** (filtre, tableau, groupe, titre, texte,
image, carte à comparer), **Aligner**, **Verrouiller**, **Disposition par défaut**, zoom **− / + / Ajuster**.

| Geste | Effet |
|---|---|
| Glisser une tuile | la déplace |
| Tirer son coin inférieur droit | la redimensionne |
| Flèches / Maj + flèches | déplace / redimensionne d'une case |
| Ctrl + clic, ou cadre à la souris | sélection de plusieurs tuiles ; Ctrl+A : toutes |
| Ctrl+Z / Ctrl+Y | annuler / rétablir |

Un dashboard est une **page web avec autant d'onglets que voulu** (20 au plus). Les filtres se posent **dans**
un onglet et peuvent ne viser que certains éléments.

## 7. Export {#export}

![Section Export](assets/img/t1-09-export.png)

| Réglage ou bouton | Effet |
|---|---|
| Dossier de destination | vide ou à créer ; un export précédent peut être remplacé (case à cocher) |
| Page « Sources » | une mention par ligne |
| Valeurs distinctes d'un champ de citation | listées en sources sans diffuser le champ |
| Champs diffusés / restent sur ce poste | contrôle de ce qui quitte votre poste |
| Copie ZIP | une archive à côté du dossier |
| Impression | format et orientation du bouton « Imprimer » |
| **Exporter** | écrit le dossier HTML |
| **Ouvrir dans le navigateur** | affiche l'export |
| **Enregistrer dans le projet sans exporter** | garde les réglages dans le projet QGIS |
| **Enregistrer le dossier de travail…** | dashboard et tables, à rouvrir depuis l'accueil |

Voir aussi [Utiliser le dashboard exporté](dashboard-exporte.md).
