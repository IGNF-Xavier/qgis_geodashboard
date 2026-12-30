---
title: Chiffres et graphiques
---

# Chiffres et graphiques

## 4. Chiffres

![Composer : les réglages d'un chiffre](assets/img/t1-06-indicateurs.png)

**Catalogue d'indicateurs.** « ＋ Ajouter » > « Chiffre du catalogue… » propose des cartes toutes prêtes d'après vos champs
numériques : nombre d'entités, totaux, moyennes, médianes, extrêmes, densités (un effectif rapporté à un
champ de surface), parts d'un effectif dans un autre, et évolutions entre deux années (champs terminés par
une année, comme `REV_2009` et `REV_2019`). Cochez ce que vous voulez, « Ajouter les cartes cochées » les met
à la suite des vôtres. Un rapport est toujours somme sur somme, jamais une moyenne de taux. « Garder cette
carte dans mon catalogue » enregistre la carte choisie dans un catalogue personnel (rubrique « Mes
indicateurs ») : elle est proposée dans les prochains dashboards dont les champs portent les mêmes noms.

« ＋ Ajouter » > « Chiffre clé » ajoute un chiffre sur le prochain champ numérique qui n'en a pas ; chaque
chiffre se règle à droite quand il est choisi. Chaque carte affiche un chiffre du dashboard. Au départ l'éditeur en propose (nombre d'entités,
totaux des effectifs, rapport de la carte). Vous pouvez en ajouter (24 au plus), en supprimer ou les
modifier : titre, calcul (nombre, somme, moyenne, médiane, minimum, maximum, rapport somme / somme),
champ, unité, décimales, sous-titre et source affichée. La valeur actuelle est montrée pour contrôle. Les
valeurs absentes sont écartées ; les cartes suivent le filtre et la sélection. Une carte dont le champ n'est
plus numérique est marquée ⚠ et bloque l'aperçu et l'export jusqu'à correction.

**Évolution.** « Comparer à (avant) » désigne la même grandeur à une date antérieure : la carte écrit alors
« ▲ +4,7 % depuis 2014 » sous la valeur. Un taux évolue en points (« pt »). Le calcul ne porte que sur les
entités renseignées aux deux dates ; l'année est celle saisie pour le champ, sinon celle lue dans son nom.
Quand deux champs ne diffèrent que par l'année (`POP_2014`, `POP_2024`), la comparaison est proposée d'office ;
« (pas d'évolution) » la retire.

## 5. Graphiques

![Composer : les réglages d'un graphique](assets/img/t1-07-graphique.png)

Un graphique n'a pas besoin de carte. « ＋ Ajouter » > « Graphique » propose une forme selon vos données, à
régler à droite :

- un **diagramme de Sankey** quand une table (couche principale ou table complémentaire) a deux colonnes
  nommées comme une origine et une destination ;
- une **pyramide** quand deux champs se répondent, comme hommes et femmes ;
- un **camembert** quand des champs sont les composantes d'un total, ou quand les catégories forment un tout
  (six au plus, des parts qui font 100 % ou des effectifs égaux à une ligne « Total ») ; une liste partielle
  reste en barres ;
- une **courbe** quand les catégories sont au moins quatre années ;
- sinon des barres.

Vous pouvez en mettre 60. Types :

- **Barres par catégorie** : une carte d'indicateur (ou le nombre d'entités) pour chaque valeur d'un
  champ de catégorie, triée de la plus grande à la plus petite ;
- **Répartition entre plusieurs champs** : par exemple les activités par domaine (un champ par domaine) ;
- **Barres empilées** ou **groupées** : une catégorie (région…) découpée par plusieurs champs ;
- **Pyramide** : deux côtés (hommes, femmes). Soit la table a une ligne par classe d'âge (champ de
  classe + un champ par côté), soit chaque classe a son couple de champs (« H_0_9 », « F_0_9 »…) ;
- **Histogramme** : distribution d'un champ, ou d'un taux (« Rapporté à »), en 3 à 40 classes de même
  largeur. Les classes sont fixées sur toutes les entités : l'axe ne bouge pas quand on filtre.
  « Afficher en part du total » donne la part des entités par classe ;
- **Boîtes à moustaches** : médiane, quartiles et moustaches (à 1,5 écart interquartile) d'un champ
  ou d'un taux, une boîte par catégorie (30 au plus) ou une seule. Les valeurs extrêmes sont
  dessinées à part et nommées au survol (« Nom des points ») ;
- **Diagramme triangulaire** : cochez trois champs (secteurs d'activité, classes d'âge) ; chaque
  entité est un point placé selon leurs parts, coloré au besoin par une catégorie ;
- **Courbe de Lorenz** : concentration d'un champ, avec l'indice de Gini. « Rapporté à » sert de
  pondération : par exemple le revenu total, pondéré par la population ;
- **Rang-taille** : valeurs classées de la plus grande à la plus petite, axes logarithmiques, avec
  la pente ajustée (valeurs positives seulement).

**Flux** : à partir d'une table de flux (une ligne par origine, destination et valeur), souvent
ajoutée comme table complémentaire. « Diagramme de Sankey » relie les origines aux destinations par
des rubans proportionnels ; « Matrice origine-destination » les croise dans un tableau coloré. Les
valeurs sont sommées par couple ; au-delà de 12 origines ou destinations, les plus petites sont
réunies en « Autres » ; les lignes sans valeur positive sont écartées. Sous le graphique, le Sankey écrit
le total des flux et la matrice un total ; aucun total quand la valeur est un pourcentage ou un taux
(nom ou unité en « % », ou champ déclaré « Taux »). Les flux ne sont pas dessinés sur la carte.

**Deux pyramides superposées** (la seconde en contour noir) : « Comparer deux valeurs de » un champ
(deux territoires, deux années en lignes), ou, pour une pyramide à une ligne par classe, deux autres
champs (deux années en colonnes). En part du total, chaque pyramide est rapportée à son propre total.

**Choisir les lignes tracées.** Pour les barres, pyramides, boîtes et flux, la liste « Lignes tracées »
montre les valeurs de la catégorie (ou les origines et destinations) : décochez celles à écarter, par
exemple un total, un sous-ensemble ou « Inconnu ». Inutile de préparer une autre table. Les lignes écartées
ne sont pas tracées, mais leurs valeurs restent dans les données exportées. Au-delà de 1 000 valeurs, la
liste n'est pas proposée.

**Libellés et valeurs.** Les libellés longs passent à la ligne (barres, Sankey). La matrice nomme ses deux
entrées d'après les champs d'origine et de destination (libellés saisis dans « Champs »). Une courbe écrit
ses valeurs tant qu'elles ne se chevauchent pas, les autres restant au survol.

« Afficher en part du total » donne des pourcentages (par barre pour l'empilé). Les valeurs sont des
sommes sur les entités visibles : le graphique suit le filtre et la sélection. Un graphique dont un
champ n'est plus numérique est marqué ⚠ et bloque l'export.

### Cliquer pour filtrer

![Une région cliquée : la page est filtrée, les autres barres restent](assets/img/clic-filtre.png)

Dans la page exportée, cliquer une barre, une part, un point de courbe, une
boîte ou une ligne de la vue en tableau d'un graphique filtre l'onglet sur cette catégorie, comme la
liste de filtre du même champ ; un second clic annule, et plusieurs valeurs se cumulent. Le graphique
cliqué garde toutes ses catégories et met en avant la valeur choisie, rappelée par une pastille à
retirer d'un clic. Au clavier : Tab puis Entrée. La case « Cliquer une valeur filtre l'onglet », dans
les réglages du graphique, coupe ce comportement. Le clic n'est proposé que s'il change **autre chose** dans
l'onglet : un graphique seul, sans carte, chiffre, tableau ni autre graphique à filtrer, ne se clique pas.
Une ligne de tableau cliquée sélectionne l'entité.

**Table complémentaire** : dans la section Données, « Ajouter la table » lit une autre couche du projet
(souvent une table sans géométrie, par exemple une pyramide des âges par région) à côté de la couche
principale. Avec une **jointure** (un champ de la table qui correspond à un champ de la couche, par
exemple le code de région), ses graphiques et cartes de chiffres suivent le filtre et la sélection de la
carte ; sans jointure, ils montrent toujours toute la table. Dans les réglages d'un chiffre ou d'un
graphique, la liste « Données » choisit la table. Les champs numériques d'une table complémentaire sont
traités comme des mesures, sans confirmation.

**Table sans géométrie** (classeur, CSV) : le dashboard n'a pas de carte, seulement chiffres,
graphiques et tableau. Pour une couche spatiale, « Pas de carte » dans Représentation fait de même ;
aucune géométrie n'est alors exportée.

### Les graphiques, en images {#graphiques-en-images}

Les quatorze types de graphiques, puis deux autres affichages (camembert et courbe), tracés par la version 1.0.5
sur les 24 communes fictives du [tutoriel 1](tutoriel-premier-dashboard.md). Les tranches d'âge, les secteurs
d'emploi, les déménagements et la série annuelle sont des données inventées pour ces images. Cliquez une image
pour l'agrandir.

<div class="galerie">
<figure>
<a href="assets/img/graph-bar.png"><img src="assets/img/graph-bar.png" alt="Barres par catégorie : population par région" loading="lazy"></a>
<figcaption><strong>Barres par catégorie</strong>. Un indicateur pour chaque valeur d'un champ.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-fields.png"><img src="assets/img/graph-fields.png" alt="Répartition entre plusieurs champs : emplois par secteur" loading="lazy"></a>
<figcaption><strong>Répartition entre plusieurs champs</strong>. Un champ par domaine.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-stacked.png"><img src="assets/img/graph-stacked.png" alt="Barres empilées : secteurs d'emploi par région" loading="lazy"></a>
<figcaption><strong>Barres empilées</strong>. Une catégorie découpée par plusieurs champs.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-grouped.png"><img src="assets/img/graph-grouped.png" alt="Barres groupées : agriculture et industrie par région" loading="lazy"></a>
<figcaption><strong>Barres groupées</strong>. Les champs côte à côte, pour comparer.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-pyramid.png"><img src="assets/img/graph-pyramid.png" alt="Pyramide des âges, hommes et femmes" loading="lazy"></a>
<figcaption><strong>Pyramide</strong>. Deux côtés, une ligne par classe.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-scatter.png"><img src="assets/img/graph-scatter.png" alt="Nuage de points : revenu médian et chômage" loading="lazy"></a>
<figcaption><strong>Nuage de points</strong>. La relation entre deux champs.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-time.png"><img src="assets/img/graph-time.png" alt="Série temporelle : population de 2014 à 2024" loading="lazy"></a>
<figcaption><strong>Série temporelle</strong>. Une valeur par période.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-histogram.png"><img src="assets/img/graph-histogram.png" alt="Histogramme du taux de chômage" loading="lazy"></a>
<figcaption><strong>Histogramme</strong>. La distribution d'un champ en classes.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-box.png"><img src="assets/img/graph-box.png" alt="Boîtes à moustaches : revenu médian par région" loading="lazy"></a>
<figcaption><strong>Boîtes à moustaches</strong>. Médiane, quartiles et extrêmes par catégorie.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-ternary.png"><img src="assets/img/graph-ternary.png" alt="Diagramme triangulaire des emplois" loading="lazy"></a>
<figcaption><strong>Diagramme triangulaire</strong>. Trois parts qui font un tout.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-lorenz.png"><img src="assets/img/graph-lorenz.png" alt="Courbe de Lorenz de la population" loading="lazy"></a>
<figcaption><strong>Courbe de Lorenz et Gini</strong>. La concentration d'une valeur.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-rank.png"><img src="assets/img/graph-rank.png" alt="Rang-taille des communes" loading="lazy"></a>
<figcaption><strong>Rang-taille</strong>. Valeurs classées, axes logarithmiques.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-sankey.png"><img src="assets/img/graph-sankey.png" alt="Diagramme de Sankey des déménagements" loading="lazy"></a>
<figcaption><strong>Flux : Sankey</strong>. Origines et destinations d'une table de flux.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-matrix.png"><img src="assets/img/graph-matrix.png" alt="Matrice origine-destination" loading="lazy"></a>
<figcaption><strong>Flux : matrice</strong>. La même table, en tableau coloré.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-pie.png"><img src="assets/img/graph-pie.png" alt="Camembert : part de chaque région" loading="lazy"></a>
<figcaption><strong>Affichage en camembert</strong>. Les parts d'un tout, peu nombreuses.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-line.png"><img src="assets/img/graph-line.png" alt="Courbe : hommes par âge" loading="lazy"></a>
<figcaption><strong>Affichage en courbe</strong>. Des catégories ordonnées.</figcaption>
</figure>
</div>
