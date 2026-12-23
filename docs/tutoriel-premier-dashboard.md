---
title: "Tutoriel 1 : premier dashboard"
---

# Tutoriel 1 : construire un premier dashboard

**Durée** : 20 minutes. **Prérequis** : le plugin est [installé](installation.md).
**Résultat** : un dossier HTML avec une carte, des chiffres clés, trois graphiques, une page de présentation et
une page de sources, qui s'ouvre par double-clic.

On part d'une couche de **24 communes imaginaires** (la « Vallée de Valdoré », chiffres inventés) :
population en 2014 et 2024, superficie, revenu médian, taux de chômage, part des 65 ans et plus.

![Le dashboard terminé](assets/img/t1-10-dashboard-main.png)

## 0. Récupérer la couche

1. Téléchargez [communes_exemple.gpkg](assets/data/communes_exemple.gpkg) (clic droit, « Enregistrer le lien sous »).
2. Dans QGIS : **Couche > Ajouter une couche > Ajouter une couche vectorielle**, choisissez le fichier, puis
   la couche `communes_exemple`.
3. Ouvrez la table d'attributs pour voir les champs : `CODE`, `NOM`, `REGION`, `POP_2014`, `POP_2024`,
   `SUPERFICIE_KM2`, `REVENU_MEDIAN`, `TAUX_CHOMAGE`, `PART_65_PLUS`.

## 1. Ouvrir l'éditeur et lire les données

Menu **Extensions > GeoDashboard Builder** (ou le bouton de la barre d'outils). L'accueil propose les parcours.

![L'accueil](assets/img/accueil.png)

Cliquez sur **À partir d'une couche**. L'écran de travail a l'aperçu au centre, les réglages à droite, et à
gauche les étapes puis la structure du dashboard. Dans **Données**, choisissez `communes_exemple` puis cliquez sur
**Lire les données** : un premier dashboard est proposé, que la suite ajuste.

![Étape Données avant la lecture](assets/img/t1-01-donnees-avant.png)

L'extension lit les valeurs en arrière-plan et indique le résultat : ici 24 entités, 10 champs. Votre couche
n'est jamais modifiée.

![Étape Données après la lecture](assets/img/t1-02-donnees-lues.png)

## 2. Vérifier les champs

La section **2. Champs et nettoyage** donne à chaque champ un **rôle** déduit de son nom et de ses valeurs :
identifiant, code, nom, catégorie, effectif, taux, mesure, date. La colonne « Pourquoi » explique chaque choix.
Les rôles peu sûrs sont marqués « à confirmer ».

![Étape Champs au premier affichage](assets/img/t1-03-champs.png)

Deux choses à faire ici :

- **Donner des libellés lisibles** : double-cliquez dans la colonne « Libellé du dashboard » et tapez par exemple
  `Taux de chômage (%)` pour `TAUX_CHOMAGE`. Ce libellé remplace le nom du champ dans tout le dashboard (titres,
  légende, filtres, en-têtes de tableau).
- **Confirmer les rôles** : cochez « Confirmé » quand le rôle vous convient. Ici `POP_2014` et `POP_2024` sont
  des **effectifs**, `SUPERFICIE_KM2` et `REVENU_MEDIAN` des **mesures**, `TAUX_CHOMAGE` et `PART_65_PLUS` des
  **taux**, `REGION` une **catégorie**. Un champ « à confirmer » ne peut pas être cartographié tant qu'il n'est pas
  confirmé : c'est volontaire, l'extension ne devine jamais une unité.

![Champs confirmés et libellés renseignés](assets/img/t1-04-champs-confirmes.png)

Si vos données contiennent des codes de valeur manquante (`-9999`, `99999`…) ou des textes comme « inconnu »,
saisissez-les dans les deux zones au-dessus du tableau : ils seront traités comme des valeurs absentes.

## 3. Choisir la carte

À l'étape **Composer le dashboard**, un clic sur la carte affiche à droite la variable et la représentation (en
vignettes). Le titre, la page de présentation et les filtres de tête sont dans **Réglages du dashboard** (point 6).

![Réglages de la carte](assets/img/t1-05-carte.png)

Pour ce tutoriel :

| Réglage (étape Composer) | Valeur |
|---|---|
| Variable à cartographier | `Taux de chômage (%)` |
| Représentation | `Carte choroplèthe (recommandé)` |
| Classification (sous « Réglages avancés ») | `Quantiles`, 4 classes |

La liste « Représentation » ne propose que les cartes que les données permettent : une mesure absolue (population)
sur des polygones est déconseillée en choroplèthe, car la couleur suivrait la taille des communes ; l'extension
suggère alors de la rapporter à la superficie ou à un autre champ (« Rapporter à »). Voir
[Représentations de la carte](reference-editeur.md#representations-carte).

Le style de la couche QGIS est proposé parmi les représentations quand la couche est classée.

## 4. Ajuster les chiffres

Trois chiffres sont proposés (nombre d'entités, population 2014, population 2024) : cliquez-en un dans la
structure ou dans l'aperçu pour le régler à droite. La population 2024 est déjà comparée à celle de 2014
(**Comparer à (avant)**) : la carte écrit « ▲ +4,7 % depuis 2014 ». Ajoutez-en deux avec **＋ Ajouter** > **Chiffre clé** :

1. `Revenu médian moyen` : calcul **Moyenne**, champ `REVENU_MEDIAN`, unité `€`, 0 décimale.
2. `Taux de chômage moyen` : calcul **Moyenne**, champ `TAUX_CHOMAGE`, unité `%`, 1 décimale.

![Réglages d'un chiffre](assets/img/t1-06-indicateurs.png)

Chaque carte est recalculée quand on filtre ou qu'on sélectionne une commune. Le catalogue d'indicateurs
(bouton du même nom) propose des calculs prêts à l'emploi : somme, moyenne, médiane, minimum, maximum, rapport
entre deux champs, part d'une catégorie…

## 5. Ajouter des graphiques

Cliquez sur **＋ Ajouter** > **Graphique** : une forme est proposée d'après vos données. À droite, choisissez
le **type** voulu, puis les champs.

**Graphique 1, barres par catégorie** : type `Barres par catégorie`, catégorie `Région`, indicateur
`Population 2024 (total)`, titre `Population 2024 par région`, unité `hab.`

![Un graphique en barres](assets/img/t1-07-graphique.png)

**Graphique 2, histogramme** : type `Histogramme (distribution)`, champ `Taux de chômage (%)`, 6 classes.

![Un histogramme](assets/img/t1-07b-histogramme.png)

**Graphique 3, nuage de points** : type `Nuage de points (deux champs)`, X = `Revenu médian`, Y = `Taux de chômage`,
étiquette de point = `Commune`. Il montre en un coup d'œil la relation entre les deux.

Pour les barres, la liste **Lignes tracées** permet de décocher des valeurs (une région, un total) sans préparer
une autre table.

Le texte sous le formulaire dit si le graphique est réalisable (« 24 catégories × 2 séries ») ou ce qui manque ;
un graphique incomplet est marqué ⚠ dans la liste : corrigez-le ou supprimez-le avant l'export.
Les quatorze types disponibles sont décrits dans [Types de graphiques](reference-editeur.md#types-graphiques).

## 6. Régler l'ensemble et la disposition

Sans élément choisi (« Réglages du dashboard »), le panneau de droite règle le titre (`Vallée de Valdoré : 24 communes`), l'onglet d'accueil (intitulé
`Présentation`, informations clés une par ligne comme `Territoire : 24 communes`, quelques lignes de texte :
`# titre`, `**gras**`, `- liste`), les **filtres du dashboard** (cochez `Région`), la disposition et le format
d'impression. L'aperçu montre les tuiles sur
une grille de 12 colonnes ; la structure à gauche choisit l'onglet affiché.

![Réglages du dashboard](assets/img/t1-08-mise-en-page.png)

- **Glisser** une tuile pour la déplacer, tirer son **coin** pour la redimensionner.
- **＋ Ajouter** pose un filtre, un tableau, un groupe, un titre, un texte, une image ou une carte à comparer.
- **＋ Onglet** crée des pages ; on les renomme à droite.
- **Disposition par défaut** reprend la disposition proposée.
- **Mode consultation** essaie la carte, le filtre et la sélection sans quitter QGIS.
- **Annuler / Rétablir** défont les déplacements.

Pour ce tutoriel, la disposition par défaut convient.

> **Plus vite** : sous la structure, glissez un champ sur l'aperçu pour en faire un chiffre, un graphique ou un
> filtre à l'endroit voulu ([détail](reference-editeur.md#glisser-un-champ)).

## 7. Exporter

L'étape **Exporter** (ou le bouton **Exporter…**) choisit le dossier de destination : vide ou à créer. Pour
réexporter au même endroit, cochez « Remplacer l'export précédent contenu dans ce dossier ».

![Étape Exporter](assets/img/t1-09-export.png)

Plusieurs réglages utiles :

- **Page « Sources »** : une mention par ligne (producteur, date, adresse).
- **Champs diffusés** : seuls les champs utilisés par le dashboard quittent votre poste. Ici `fid`, `CODE`,
  `SUPERFICIE_KM2` et `PART_65_PLUS` restent dans QGIS car aucun graphique ni filtre ne s'en sert.
- **Créer aussi une copie ZIP** : pratique pour l'envoyer par courriel.
- **Impression** : format et orientation du bouton « Imprimer » du dashboard.

Cliquez sur **Exporter**. Le message « Export terminé : 24 entité(s)… » apparaît ; **Ouvrir dans le navigateur**
affiche le résultat. Pour obtenir un dashboard **par région** d'un seul coup, choisissez `Région` dans
« Générer en série : un dashboard par ». Le dashboard est aussi **enregistré dans le projet QGIS** : en rouvrant le projet, le bouton
**Ouvrir** de l'accueil le reprend où vous l'aviez laissé.

## 8. Le résultat

Ouvrez `index.html` dans le dossier exporté. Trois onglets : la présentation, le tableau de bord et les sources.

![Onglet Présentation](assets/img/t1-10-dashboard-about.png)

![Onglet Sources](assets/img/t1-10-dashboard-sources.png)

Cliquez sur une commune de la carte : les chiffres et les graphiques se recalculent. Le filtre « Région »
restreint tout d'un coup. Une commune choisie fait apparaître le bouton **Fiche**, qui la compare à l'ensemble :

![La fiche d'une commune](assets/img/fiche-entite.png)

La suite est décrite dans [Utiliser le dashboard exporté](dashboard-exporte.md).

## Pour aller plus loin

- Réutiliser cette mise en forme sur une autre couche : **Enregistrer sous…** à côté de « Profil », puis
  choisissez ce profil après avoir lu la nouvelle couche.
- Reprendre le travail plus tard : **Enregistrer le dossier de travail…** conserve dashboard et réglages.
- Votre jeu de données est une série de tables statistiques (une ligne par pays, des centaines de colonnes
  « statistique n°1, n°2… ») : voir le [tutoriel 2](tutoriel-tables-statistiques.md).
