---
title: "Référence : l'éditeur"
---

# Référence de l'éditeur

La fenêtre s'ouvre sur l'**accueil** (créer, reprendre, profils). L'écran de travail a, à gauche, les **étapes** et la
**structure** du dashboard (onglets puis éléments, avec « ＋ Ajouter », « ＋ Onglet », Dupliquer, Supprimer,
Déplacer), puis les **champs à glisser sur l'aperçu** ; au centre l'**aperçu** ; à droite les **réglages du seul élément choisi** (ou du dashboard entier).
En haut, le bandeau du projet (titre, profil, Aperçu, Exporter…, Aide, Accueil).

![L'accueil](assets/img/accueil.png)

Cette page est un **index illustré** ; le détail de chaque réglage est dans le [guide utilisateur](guide.md).

| Étape | Réglages | Pour faire quoi |
|---|---|---|
| 1. Données | [Données](#donnees) | choisir la couche, la lire, tables complémentaires, niveaux géographiques |
| 2. Champs et nettoyage | [Champs](#champs) | rôle, libellé, unité et année des champs, valeurs manquantes, rapport de qualité |
| 3. Composer le dashboard | [Carte](#carte) | variable cartographiée, représentation, classification, couches superposées |
| | [Chiffre](#indicateurs) | les chiffres clés |
| | [Graphique](#graphiques) | jusqu'à 60 graphiques |
| | [Dashboard entier](#mise-en-page) | titre, logo, accueil, filtres, grille, impression |
| 4. Exporter | [Export](#export) | dossier HTML, ZIP, dossier de travail |

## Profils {#profils}

![Gestion des profils](assets/img/profils.png)

Voir [Profils, curation et traductions](profils.md).

## Données {#donnees}

![Étape Données](assets/img/t1-02-donnees-lues.png)

- **Couche** : polygones ou points. Une table sans géométrie est acceptée (pas de carte). L'extension indique
  le nombre d'entités, de champs, le système de coordonnées et les problèmes bloquants (couche invalide, vide).
- **Lire les données** charge les valeurs en arrière-plan (60 champs au plus). Votre couche n'est jamais modifiée.
- Le **profil** du bandeau reprend la présentation d'un dashboard déjà fait ; **Ouvrir un dashboard…** reprend
  un dossier de travail.
- **Tables complémentaires** : une autre couche du projet lue à côté de la principale (par exemple une pyramide des
  âges par région). Avec une **jointure** (champ de la table = champ de la couche), ses graphiques suivent le filtre
  et la sélection de la carte.
- **Niveaux géographiques** : **Assistant des niveaux géographiques…** choisit les couches, propose les
  rattachements (par un champ, de la couche du niveau ou de la couche lue, ou d'après la géométrie) et les vérifie ; le tableau en dessous montre la
  déclaration et se modifie à la main. La descente se fait **par listes en cascade ou au clic** dans le
  dashboard, et non selon le zoom. Détail et exemple : [Niveaux géographiques](hierarchie-territoriale.md).

![Déclaration des niveaux](assets/img/niveaux-declaration.png)

## Champs et nettoyage {#champs}

![Section Champs](assets/img/t1-04-champs-confirmes.png)

| Colonne | Contenu |
|---|---|
| Champ | nom dans la couche |
| Alias existant | alias QGIS du champ, s'il en a un |
| Libellé du dashboard | **modifiable** : remplace le nom du champ partout dans le dashboard |
| Rôle | identifiant, code, nom, catégorie, effectif, taux, mesure, date, ignorer |
| Confirmé | à cocher quand le rôle vous convient ; changer le rôle coche la case |
| Pourquoi | la raison du rôle proposé |
| Signalements | valeurs suspectes, lignes de total repérées |
| Unité, Année | saisies par vous, affichées dans les titres, chiffres et tableaux ; rien n'est deviné |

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

Au bas de l'étape, **Rapport de qualité des données…** contrôle les couches lues et s'exporte en HTML ou CSV.

![Rapport de qualité](assets/img/rapport-qualite.png)

## Carte {#carte}

![Réglages de la carte](assets/img/t1-05-carte.png)

| Réglage | Effet |
|---|---|
| Variable à cartographier | un effectif, un taux, une mesure ou une catégorie |
| Rapporter à | dénominateur facultatif : un effectif divisé par un autre champ devient un taux (rapport de sommes) |
| Représentation | voir ci-dessous |
| Classification | quantiles, intervalles égaux, seuils naturels (Jenks), 2 à 9 classes, ou seuils saisis à la main |
| Couches superposées | d'autres couches (camps, sites) dessinées par-dessus la carte |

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

## Chiffre {#indicateurs}

![Réglages d'un chiffre, comparé à une période antérieure](assets/img/t1-06-indicateurs.png)

Chaque carte montre un chiffre recalculé selon le filtre et la sélection. Réglages : titre, données, **calcul**
(nombre d'entités, somme, moyenne, médiane, minimum, maximum, rapport de deux champs…), champ, unité, année ou période, décimales,
sous-titre, source affichée. 120 cartes au plus, tous onglets confondus. Ajout : **＋ Ajouter** > **Chiffre clé** ou **Chiffre du catalogue…**. **Comparer à (avant)** choisit la même
grandeur à une date antérieure : la carte écrit alors l'évolution (« ▲ +4,7 % depuis 2014 », en points pour un
taux ; **Divisé par (avant)** donne le dénominateur de l'époque). La comparaison est proposée d'office quand deux
champs ne diffèrent que par l'année ; « (pas d'évolution) » la retire. Dans les réglages :
**Garder cette carte dans mon catalogue** ; dans les réglages du dashboard : **Revenir aux cartes proposées**.

## Graphique {#graphiques}

![Réglages d'un graphique](assets/img/t1-07-graphique.png)

**＋ Ajouter** > **Graphique** propose un type selon vos champs ; 60 graphiques au plus. Un graphique **dont les champs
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

Chaque type est montré en image dans le [guide, section Graphiques](guide.md#graphiques-en-images).

Les valeurs affichées sont des **sommes sur les entités visibles** : un graphique suit le filtre et la sélection.

À l'ajout, la forme est proposée d'après les données (Sankey, pyramide, camembert, courbe, sinon barres). La
liste **Lignes tracées** permet d'écarter des valeurs sans préparer une autre table.

## Dashboard entier {#mise-en-page}

![Réglages du dashboard entier](assets/img/t1-08-mise-en-page.png)

Ces réglages s'affichent quand aucun élément n'est choisi.

| Réglage | Effet |
|---|---|
| Titre | titre du dashboard |
| En-tête : logo et marque | logo (PNG, JPG, SVG, 500 Ko au plus), texte alternatif, nom de marque à côté du titre |
| Onglet d'accueil | intitulé, informations clés (une par ligne, « Libellé : valeur »), texte mis en forme |
| Disposition | une seule page ou plusieurs onglets, point de départ de la mise en page |
| Filtres du dashboard | jusqu'à 5 champs : liste à cocher pour une catégorie, deux curseurs pour un nombre |
| Impression | format et orientation du bouton « Imprimer » |

L'aperçu est une grille de 12 colonnes. Les onglets et les éléments se gèrent dans la structure à gauche. Barre de
l'aperçu : **Mode consultation**, **Annuler / Rétablir**, zoom **− / + / Ajuster**, **Aligner**,
**Verrouiller**, **Disposition par défaut**.

| Geste | Effet |
|---|---|
| Glisser une tuile | la déplace |
| Tirer son coin inférieur droit | la redimensionne |
| Flèches / Maj + flèches | déplace / redimensionne d'une case |
| Ctrl + clic, ou cadre à la souris | sélection de plusieurs tuiles ; Ctrl+A : toutes |
| Ctrl+Z / Ctrl+Y | annuler / rétablir |

Un dashboard est une **page web avec autant d'onglets que voulu** (20 au plus). Les filtres se posent **dans**
un onglet et peuvent ne viser que certains éléments.

### Glisser un champ sur l'aperçu {#glisser-un-champ}

![Un champ glissé sur l'aperçu](assets/img/champ-glisse.png)

Sous la structure, **Champs à glisser sur l'aperçu** liste les champs utiles. Déposé sur la grille (ou validé par
Entrée), un champ ouvre un menu : un chiffre, un graphique ou un filtre, créé à l'endroit du dépôt. « Annuler »
retire un filtre ainsi posé ; un chiffre ou un graphique se retire par « Supprimer ».

## Export {#export}

![Étape Exporter](assets/img/t1-09-export.png)

| Réglage ou bouton | Effet |
|---|---|
| Dossier de destination | vide ou à créer ; un export précédent peut être remplacé (case à cocher) |
| Page « Sources » | une mention par ligne |
| Valeurs distinctes d'un champ de citation | listées en sources sans diffuser le champ |
| Champs diffusés / restent sur ce poste | contrôle de ce qui quitte votre poste |
| Copie ZIP | une archive à côté du dossier |
| Générer en série : un dashboard par | un dossier complet par valeur d'un champ, et une page `index.html` qui les liste |
| **Exporter** | écrit le dossier HTML |
| **Ouvrir dans le navigateur** | affiche l'export |
| **Enregistrer dans le projet sans exporter** | garde les réglages dans le projet QGIS |
| **Enregistrer le dossier de travail…** | dashboard et tables, à rouvrir depuis l'accueil |

![Génération en série](assets/img/export-serie.png)

La page qui liste les dashboards d'une série :

![Index d'une série](assets/img/serie-index.png)

Voir aussi [Utiliser le dashboard exporté](dashboard-exporte.md).
