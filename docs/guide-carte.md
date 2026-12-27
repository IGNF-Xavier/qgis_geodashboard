---
title: La carte
---

# La carte

![Composer : la carte et ses réglages](assets/img/t1-05-carte.png)

Ces réglages s'affichent quand la carte est choisie. Les représentations possibles sont montrées en
vignettes. Les réglages de second rang (dénominateur,
classification, seuils, taille des symboles) sont sous **Réglages avancés**.

- **Variable à cartographier** : un effectif, un taux, une mesure ou une catégorie.
- **Rapporter à** : un dénominateur facultatif. Un effectif divisé par un autre champ devient un
  taux, calculé comme rapport de sommes (jamais moyenne de taux).
- **Représentation** : l'extension classe les cartes (recommandé, possible, déconseillé) et
  explique pourquoi. Exemple : un effectif brut en choroplèthe est déconseillé, car les grandes
  surfaces dominent ; les symboles proportionnels ou un taux conviennent mieux. Les cartes
  impossibles ne sont pas proposées, leur raison s'affiche.
- **Style de la couche QGIS** (dans Représentation) : la carte reprend ce que vous avez réglé
  dans la symbologie de la couche (symbole unique, catégories, gradué, ensemble de règles) :
  classes, libellés, couleurs de remplissage, contours et, pour les points, taille. Ce choix est
  proposé en premier quand la couche est classée. Le style est relu à chaque export. La variable
  choisie au-dessus sert toujours aux chiffres et au tableau. Limites : motifs, dégradés et
  symboles composés sont réduits à un remplissage et un contour ; les rendus sans classes (carte
  de chaleur, aucun symbole) ne sont pas repris ; une entité que QGIS ne dessine pas (valeur hors
  classe, catégorie décochée) est grisée ; les couleurs calculées par expression et les règles
  limitées à une plage d'échelles ne sont pas prises en charge (non testé) ; 100 classes au plus.
- **Diagrammes de la couche QGIS** (dans Représentation, proposé en premier quand la couche en a) :
  camembert, histogramme, barres empilées ou diagramme texte réglés dans les propriétés de la couche,
  avec leurs champs, leurs couleurs et leur taille, relus à chaque export. Limites : attributs calculés
  par expression refusés ; une taille proportionnelle est recalculée sur les champs représentés, la
  classe de taille QGIS n'est pas reprise ; libellés de légende QGIS, contours, orientation et placement
  ne sont pas repris ; diagrammes « empilés » composés (plusieurs diagrammes par entité) non pris en charge.
- **Légende des cercles** (symboles proportionnels, cercles colorés, camemberts de taille variable) : des
  cercles emboîtés à l'échelle de la carte. Pour les deux premiers, la case *Compensation de Flannery*
  agrandit les cercles selon la taille perçue (rayon à la puissance 0,57 au lieu de la racine carrée) : la
  surface n'est alors plus exactement proportionnelle. Les cercles de Dorling n'ont pas cette légende.
- **Anamorphoses** : la variable de surface doit être un effectif positif. Calcul fait à l'export ;
  les filtres et la sélection ne recalculent pas les formes, et les cartes comparées reprennent les
  mêmes formes. Au plus 1 500 entités ; l'aperçu de la mise en page reste non déformé au-delà de 500.
  L'anamorphose contiguë est approchée : l'export signale l'écart quand il dépasse 20 %. Un territoire
  sans valeur garde une surface neutre (contiguë) ou disparaît de la carte (Dorling).
- **Autres représentations** (dans Représentation, après les choix recommandés ; elles ne sont pas
  jugées par l'extension, et les seuils saisis à la main ne s'y appliquent pas) :
  - *Cercles proportionnels colorés par un taux* : la surface suit la variable, la couleur suit les
    classes d'une seconde variable (« Couleur selon », rapportée au besoin à un dénominateur) ;
  - *Camemberts* et *Barres sur la carte* : 2 à 8 champs cochés ; camemberts de surface
    proportionnelle au total ou de même taille ; valeurs négatives ou absentes comptées pour zéro ;
  - *Barres empilées sur la carte* : les champs empilés ; hauteur proportionnelle au total ou de même taille ;
  - *Diagramme texte* : les valeurs de 1 à 8 champs écrites sur chaque entité, sur la couleur du champ ;
  - *Cercles de Dorling* : chaque territoire devient un cercle de surface proportionnelle à la variable,
    les cercles s'écartent sans se chevaucher ; couleur selon une seconde variable ;
  - *Anamorphose contiguë* (polygones) : les territoires sont déformés pour que leur surface suive la
    variable, sans se séparer de leurs voisins ; couleur selon une seconde variable ;
  - *Densité de points* (polygones) : un point pour une quantité, choisie ou automatique ; la place
    des points dans l'entité est tirée au hasard (20 000 points au plus) ;
  - *Aplats bivariés* (polygones) : deux variables, trois classes chacune, neuf couleurs.
  Les cartes à comparer placées à côté de l'une d'elles sont des choroplèthes ou des catégories à
  leur propre échelle.
- **Onglet d'accueil** : première page du dashboard, présentant le projet en quelques mots. On y saisit un
  titre d'onglet (« Accueil » par défaut), des **informations clés** (une par ligne, « Libellé : valeur » :
  « Territoire : 129 districts »), affichées en cartes, et un **texte mis en forme** : `# titre`,
  `## sous-titre`, `**gras**`, `*italique*`, listes à tirets, liens. Aucun HTML n'est accepté : il est
  affiché comme du texte. « Pré-remplir d'après les métadonnées de la couche » reprend le résumé, la
  licence et les mots-clés de la couche (sans rien écraser). Laissés vides, l'onglet n'est pas créé.
  Dans la composition, les styles de texte « Texte mis en forme » et « Informations clés » permettent
  de placer les mêmes éléments ailleurs.
- **Sources de chaque table** : sous la liste des tables complémentaires (section Données), une zone
  « Sources de la table choisie » reçoit une mention par ligne. La page Sources les range sous le
  titre de chaque table, après celles de la couche principale.
- **Classification** (choroplèthe) : quantiles, intervalles égaux ou seuils naturels (Jenks),
  de 2 à 9 classes, ou seuils saisis à la main (« 10 ; 20,5 ; 30 » : limites entre les classes,
  strictement croissantes ; la première classe part du minimum, la dernière va au maximum). Les bornes sont calculées par QGIS sur les valeurs renseignées. Les entités
  sans donnée forment une classe grise à part.
- **Filtre** et **graphique par** : un champ de catégories, jusqu'à 1 000 valeurs distinctes (les communes
  d'un département). Au-delà de 12 valeurs, la liste du filtre a un champ de recherche ; un graphique en
  barres montre les 15 premières.
- **Disposition** : « Une seule page » met la carte, la légende, le graphique et le tableau
  ensemble ; « Onglets » les répartit en Carte, Analyse (graphique et tableau) et Sources. Dans les
  deux cas, un onglet Sources existe. C'est un point de départ : la structure permet ensuite d'ajouter
  autant d'onglets que voulu (20 au plus), de les renommer et d'y ranger les éléments. Choisir un autre
  préréglage remplace ces onglets.

Le dashboard contient toujours le nombre d'entités, le total des champs de type effectif ou
mesure (deux au plus), la carte, la légende et les sources.

Dans « Filtres du dashboard » (réglages du dashboard entier), cochez jusqu'à 5 champs : ces filtres sont
en tête de page et s'appliquent à tout le dashboard. Une catégorie devient une liste à cocher avec
les effectifs (plusieurs valeurs possibles) ; un champ numérique devient deux curseurs min/max. Les filtres
sont dans une barre sous l'en-tête, visibles sur toutes les pages ; « Réinitialiser » les efface. Les
effectifs d'une liste tiennent compte des autres filtres.

**Couches superposées** (réglages de la carte). Pour poser une autre couche par-dessus la carte (des camps sur
des gouvernorats, des équipements sur des communes) : choisissez-la et « Superposer » (5 au plus). Réglez sa
couleur, son nom en légende, le champ affiché au survol et, au besoin, des valeurs affichées avec lui. Seuls
ces champs et les formes de la couche sont diffusés. Dans le dashboard, la légende permet de masquer chaque
couche ; elle figure aussi dans l'image SVG de la carte. Ces couches sont des repères : elles n'ont ni classes,
ni totaux, et ne suivent pas les filtres.

## Les représentations de la carte, en images {#representations-en-images}

Les images viennent de dashboards exportés avec la version 0.21.0 (rendu des cartes inchangé) sur les 24 communes fictives du
[tutoriel 1](tutoriel-premier-dashboard.md). Les tranches d'âge des camemberts et des barres empilées sont
des champs calculés pour ces images. Cliquez une image pour l'agrandir.

<div class="galerie">
<figure>
<a href="assets/img/rep-choroplethe.png"><img src="assets/img/rep-choroplethe.png" alt="Carte choroplèthe" loading="lazy"></a>
<figcaption><strong>Carte choroplèthe</strong>. Un taux par territoire, en classes de couleur.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-categories.png"><img src="assets/img/rep-categories.png" alt="Carte par catégories" loading="lazy"></a>
<figcaption><strong>Carte par catégories</strong>. Un champ de catégories, une couleur par modalité.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-symboles.png"><img src="assets/img/rep-symboles.png" alt="Symboles proportionnels" loading="lazy"></a>
<figcaption><strong>Symboles proportionnels</strong>. La surface du cercle suit un effectif.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-cercles-colores.png"><img src="assets/img/rep-cercles-colores.png" alt="Cercles colorés par un taux" loading="lazy"></a>
<figcaption><strong>Cercles colorés par un taux</strong>. Taille selon un effectif, couleur selon un taux.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-camemberts.png"><img src="assets/img/rep-camemberts.png" alt="Camemberts" loading="lazy"></a>
<figcaption><strong>Camemberts</strong>. La répartition de plusieurs champs ; surface selon le total.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-barres.png"><img src="assets/img/rep-barres.png" alt="Barres sur la carte" loading="lazy"></a>
<figcaption><strong>Barres sur la carte</strong>. Les champs côte à côte, pour comparer.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-barres-empilees.png"><img src="assets/img/rep-barres-empilees.png" alt="Barres empilées" loading="lazy"></a>
<figcaption><strong>Barres empilées</strong>. La hauteur montre le total, les tranches la répartition.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-texte.png"><img src="assets/img/rep-texte.png" alt="Diagramme texte" loading="lazy"></a>
<figcaption><strong>Diagramme texte</strong>. Les valeurs écrites sur chaque territoire.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-dorling.png"><img src="assets/img/rep-dorling.png" alt="Cercles de Dorling" loading="lazy"></a>
<figcaption><strong>Cercles de Dorling</strong>. Chaque territoire devient un cercle, sans chevauchement.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-anamorphose.png"><img src="assets/img/rep-anamorphose.png" alt="Anamorphose contiguë" loading="lazy"></a>
<figcaption><strong>Anamorphose contiguë</strong>. Les territoires sont déformés et restent voisins.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-points.png"><img src="assets/img/rep-points.png" alt="Densité de points" loading="lazy"></a>
<figcaption><strong>Densité de points</strong>. Un point pour une quantité, placé au hasard dans le territoire.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-bivarie.png"><img src="assets/img/rep-bivarie.png" alt="Aplats bivariés" loading="lazy"></a>
<figcaption><strong>Aplats bivariés</strong>. Deux variables croisées, trois classes chacune.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-diagrammes-qgis.png"><img src="assets/img/rep-diagrammes-qgis.png" alt="Diagrammes de la couche QGIS" loading="lazy"></a>
<figcaption><strong>Diagrammes de la couche QGIS</strong>. Ici un camembert réglé dans les propriétés de la couche.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-style-qgis.png"><img src="assets/img/rep-style-qgis.png" alt="Style de la couche QGIS" loading="lazy"></a>
<figcaption><strong>Style de la couche QGIS</strong>. Les classes et couleurs de la symbologie de la couche.</figcaption>
</figure>
</div>
