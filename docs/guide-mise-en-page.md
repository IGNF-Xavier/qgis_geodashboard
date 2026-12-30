---
title: Mise en page et export
---

# Mise en page et export

## 6. Dashboard

![Composer : les réglages du dashboard entier](assets/img/t1-08-mise-en-page.png)

Sans élément choisi, le panneau de droite règle l'ensemble : titre, onglet d'accueil (intitulé,
informations clés, texte), disposition de départ, filtres en tête de page et format d'impression.

L'aperçu montre la page telle qu'elle sera exportée, dessinée dans QGIS, sans navigateur. Les tuiles
(carte, chiffres, graphiques, tableau, sources) sont posées sur une grille de 12 colonnes.

**En-tête : logo et marque** (réglages du dashboard entier). « Choisir un logo… » prend une image PNG, JPG
ou SVG (500 Ko au plus), avec un texte alternatif et, si vous le voulez, un nom de marque affiché à côté.
Le logo s'affiche à gauche du titre, dans l'aperçu, la page exportée et à l'impression. Son contenu est copié
dans l'export (`assets/img/`, sous un numéro) : le dashboard reste utilisable hors ligne et le chemin du
fichier n'est pas diffusé. Il est gardé avec le dashboard enregistré, les profils et les modèles. L'extension
ne fournit aucun logo : n'utilisez que des images dont vous avez le droit.

**Glisser un champ.** Sous la structure, « Champs à glisser sur l'aperçu » liste les champs utiles. Déposé sur
l'aperçu (ou validé par Entrée au clavier), un champ ouvre un menu : chiffre, graphique (une barre par entité,
total par catégorie, répartition des valeurs) ou filtre. L'élément est posé à l'endroit du dépôt, ou juste
dessous si la place est prise. Un champ dont le rôle reste à confirmer renvoie à la section Champs.

![Un champ glissé sur l'aperçu : le menu propose ce qu'on peut en faire](assets/img/champ-glisse.png)

**La structure (à gauche).**

- **＋ Ajouter** place un élément dans l'onglet affiché : carte, chiffre clé, chiffre du catalogue,
  graphique, filtre, tableau, titre, texte, image ou logo, groupe, ou une table de données de plus.
  Aucune question n'est posée : des choix par défaut sont faits (jamais un identifiant technique) et les
  réglages de l'élément s'ouvrent à droite. Seule une image demande de choisir son fichier.
- **＋ Onglet** ajoute un onglet ; son nom se saisit à droite. Les boutons ▲ ▼ le déplacent.
- **Dupliquer** et **Supprimer** agissent sur l'élément ou l'onglet choisi. Supprimer un onglet ne
  supprime pas ses éléments : ils passent dans « Hors des onglets ». La légende, les sources, le tableau
  principal et les textes d'accueil ne sont que retirés de l'onglet.
- **Déplacer vers un onglet** envoie les éléments choisis (Ctrl + clic pour plusieurs) dans un autre
  onglet, ou les retire de tout onglet sans les supprimer.

**Les éléments et leurs réglages (à droite).**

- **Filtre** : cochez ses champs et, au besoin, les « Éléments filtrés » (aucun coché : tout l'onglet).
  Chaque élément ne suit que les filtres qui le visent, plus ceux de l'en-tête ; les choix d'un onglet
  restent quand on en change. Avec une table complémentaire, « Données lues » choisit la table : un filtre
  sur elle filtre ses tableaux et graphiques, et la carte ou les graphiques de la couche principale par la
  jointure (une entité reste si une de ses lignes jointes passe).
- **Tableau** : un tableau de lignes de la couche principale ou d'une table complémentaire, avec les
  colonnes cochées (12 au plus). Il suit les filtres de son onglet et la sélection sur la carte (par la
  jointure pour une table complémentaire), et s'exporte en CSV.
- **Groupe** : un cadre avec un titre, posé sous les tuiles. Placez des tuiles entièrement dedans : quand
  on déplace le groupe, elles suivent.
- **Titre, texte, image** : style, alignement et texte, ou image et description (lue par les lecteurs
  d'écran). Images PNG, JPEG, GIF, WebP ou SVG, 2 Mo au plus. Le texte n'est mis en forme qu'avec le style
  « Texte mis en forme ». À l'export, l'image est copiée dans `assets/img/` sous un numéro : ni son nom ni
  son emplacement sur votre poste ne sont diffusés. Une image déplacée ou supprimée depuis bloque
  l'export, avec son nom. Dans un modèle, le chemin des images est noté par rapport au fichier du modèle :
  copiez les images avec le modèle pour les retrouver sur un autre poste.

**Disposer dans l'aperçu.**

- **Mode édition** : glissez une tuile pour la déplacer, son coin inférieur droit pour la
  redimensionner ; flèches du clavier pour déplacer d'une case, Maj + flèches pour la taille.
  « Annuler » / « Rétablir » (Ctrl+Z / Ctrl+Y) et « Disposition par défaut ». Une note signale
  les tuiles qui se chevauchent.
- **Plusieurs tuiles** : Ctrl + clic, ou un cadre tracé à la souris sur la page, pour en choisir
  plusieurs ; Ctrl+A pour toutes. Elles se déplacent ensemble (souris ou flèches) ; « Aligner »
  les aligne à gauche, à droite, en haut ou en bas, leur donne la même largeur ou la même hauteur
  (celle de la dernière tuile cliquée), ou les répartit (trois tuiles au moins). Chaque opération
  s'annule d'un coup.
- **Verrouiller** : une tuile verrouillée (cadenas) ne se déplace plus et ne se redimensionne plus,
  ni à la souris, ni au clavier, ni par « Aligner » ou « Disposition par défaut ».
- **Ajouter** un titre, un texte ou une image (logo, illustration : PNG, JPEG, GIF, WebP ou SVG,
  2 Mo au plus) sur la page affichée. La tuile choisie montre ses propriétés : style (titre ou
  texte), alignement et texte, ou image et description (lue par les lecteurs d'écran) ; « Supprimer
  la tuile » la retire. Le texte est affiché tel quel, sans mise en forme. À l'export, l'image est
  copiée dans `assets/img/` sous un numéro : ni son nom ni son emplacement sur votre poste ne sont
  diffusés. Une image déplacée ou supprimée depuis bloque l'export, avec son nom. Ajout et
  suppression s'annulent par Ctrl+Z. Dans un modèle, le chemin des images est noté par rapport au
  fichier du modèle : copiez les images avec le modèle (même dossier ou sous-dossier) pour les
  retrouver sur un autre poste ; une image introuvable est listée dans le rapport.
- **Mode consultation** : faites glisser la carte, Ctrl + molette pour zoomer, double-clic pour
  recentrer ; un clic sur une entité la sélectionne et les chiffres, graphiques et tableau se
  recalculent, comme dans la page exportée. La barre « Filtres » reprend les filtres de la page :
  liste à cocher avec effectifs, ou intervalle (de… à…) pour un champ numérique de plus de 12
  valeurs. Les entités écartées disparaissent de la carte. Revenir au mode édition efface filtres
  et sélection.
Un filtre ajouté se place en haut de l'onglet (les tuiles descendent ; en bas si une tuile est
verrouillée), et sa liste s'ouvre vers le haut quand la place manque en dessous.

La page exportée reprend la disposition : colonnes proportionnelles à la largeur de la fenêtre,
hauteurs adaptées au contenu. Un graphique ou un tableau qui a moins à montrer que sa tuile rétrécit et
la suite de la page remonte ; un graphique plus long que sa tuile l'agrandit (de 16 rangées au plus) au lieu
de défiler. Les tuiles côte à côte de même hauteur le restent, et un onglet qui a des groupes garde la
disposition dessinée. Sur un écran étroit, les tuiles s'empilent dans l'ordre de lecture.

### Comparer des cartes

![Trois cartes comparées : deux années, un taux](assets/img/cartes-comparees.png)

Pour mettre côte à côte deux années ou deux variables : « ＋ Ajouter » > « Carte » alors qu'une carte
principale existe. La nouvelle carte prend une variable pas encore cartographiée ; choisissez à droite la
variable et, au besoin, un dénominateur. Elle se place comme les autres tuiles (8 cartes à comparer au
plus) et porte sa propre légende.

- **Même échelle que la carte principale** : mêmes classes et mêmes couleurs, calculées sur les valeurs de
  toutes les cartes à cette échelle ; même surface maximale pour les symboles proportionnels ; mêmes
  catégories. La légende le signale. Avec un style QGIS gradué, ses classes sont appliquées à l'autre
  variable. Décoché : la carte est classée seule (en quantiles si la carte principale a des seuils saisis à
  la main). La case est cochée d'office seulement quand les deux variables mesurent la même chose, à une
  année ou un numéro près (« POP_2009 » et « POP_2019 ») ; sinon à vous de décider.
- **Couleurs** (carte classée seule) : « Automatiques » reprend celles de la carte principale, sauf quand
  celle-ci oppose deux couleurs (une évolution autour de zéro, par exemple) : un nombre ou une part prend
  alors un seul dégradé, et les deux couleurs ne sont reprises que pour des valeurs négatives et positives. Le
  choix peut aussi être imposé.
- Les effectifs des légendes comptent ce que la carte montre (territoire et filtres).
- Chaque carte a son propre zoom ; dans la page exportée, « Lier les vues » les déplace ensemble.
- La sélection d'une entité vaut pour toutes les cartes et les éléments de son onglet, pas pour les
  autres onglets.
- Un filtre posé dans l'onglet peut ne viser qu'une des cartes.
- Il faut une carte principale. Les valeurs comparées sont des champs de la même couche : deux
  années doivent être dans deux colonnes (ou filtrez chaque carte par un champ d'année).

## 7. Export

![Étape Exporter](assets/img/t1-09-export.png)

Avant d'écrire, la page affiche les **champs diffusés**, ceux qui **restent sur votre poste** et
le volume des attributs. Choisissez un dossier vide ou à créer : un dossier non vide est
refusé, rien n'est écrasé, sauf un export précédent de l'extension si vous cochez « Remplacer l'export précédent contenu dans ce dossier » : il n'est remplacé qu'une fois le nouveau écrit. Une copie ZIP peut être ajoutée. « Impression » fixe le format (A4, A3, A5, Lettre US) et
l'orientation utilisés par le bouton « Imprimer » du dashboard.

« Exporter » refuse ce que l'aperçu ne peut pas dessiner (par exemple une carte d'une variable au rôle non
confirmé) et dit pourquoi. Publiez le dossier **entier** : sans les dossiers `assets` et `data`, ou avec
JavaScript désactivé, la page n'affiche qu'un avertissement.

Après l'export, l'extension relit le dossier et le compare au manifeste. En cas d'écart, elle
retire ce qu'elle vient d'écrire et le signale. Le dashboard est aussi enregistré dans le
projet QGIS (`.qgz`).

**Générer en série.** « Générer en série : un dashboard par » écrit un dossier complet pour chaque valeur d'un
champ (par département, par région…) et une page `index.html` qui les liste ; 200 valeurs au plus. Chaque
dossier ne contient que ses entités et les lignes des tables jointes qui s'y rattachent. Les classes de la
carte sont calculées dossier par dossier : pour comparer les couleurs d'un dossier à l'autre, fixez des seuils
manuels (carte choroplèthe). Une série précédente se régénère au même endroit avec « Remplacer l'export
précédent » ; les dossiers de valeurs disparues sont laissés en place et signalés. La série n'est pas
disponible avec des niveaux géographiques.

<div class="galerie">
<figure>
<a href="assets/img/export-serie.png"><img src="assets/img/export-serie.png" alt="Le champ de la série, à l'étape Exporter" loading="lazy"></a>
<figcaption>Le champ de la série, à l'étape Exporter</figcaption>
</figure>
<figure>
<a href="assets/img/serie-index.png"><img src="assets/img/serie-index.png" alt="La page qui liste les dashboards produits" loading="lazy"></a>
<figcaption>La page qui liste les dashboards produits</figcaption>
</figure>
</div>

**Affichage** : barres (par défaut), camembert (parts d'un tout : barres par catégorie, répartition
entre champs ou barres groupées à une seule série ; au-delà de 15 parts, les plus petites sont regroupées
en « Autres » ; des valeurs qui sont déjà des parts ne sont pas répétées) ou courbe (catégories dans leur
ordre, des années étant remises dans l'ordre du temps ; une ligne par série).

**Nuage de points** (type « Nuage de points ») : un point par entité, placé selon deux champs
numériques (axe horizontal, axe vertical) ; « Nom des points » donne le texte affiché au survol.
Les entités sans l'une des deux valeurs sont écartées ; 5 000 points au plus.

**Série temporelle** (type « Série temporelle ») : une valeur (carte de chiffres ou nombre
d'entités) par année, mois ou jour d'un champ de dates, dans l'ordre du temps, dessinée en
courbe. Le champ doit avoir le rôle « date » (section Champs et nettoyage).

**Filtre temporel** : un filtre sur un champ de dates, en en-tête ou posé dans un onglet, propose
une plage « du … au … » au lieu d'une liste ; les dates sont comparées au jour près.
