---
title: Utiliser le dashboard exporté
---

# Utiliser le dashboard exporté

Le dossier produit par l'export est **autonome** : un double-clic sur `index.html` suffit, dans un navigateur
récent, sans QGIS, sans serveur et sans connexion. Il ne charge rien depuis internet et n'a pas de fond de carte.

![Un dashboard exporté](assets/img/t1-10-dashboard-main.png)

## Ce que contient le dossier

| Élément | Rôle |
|---|---|
| `index.html` | la page à ouvrir |
| `data/` | données et géométries, dont `dashboard.js` (la description du dashboard) |
| `assets/` | la bibliothèque de cartographie (Leaflet, avec sa licence) et les styles |
| `geodashboard-export.json` | liste de chaque fichier avec son empreinte SHA-256, pour vérifier l'intégrité |

Pour partager le dashboard, copiez le dossier entier (ou la copie ZIP si vous l'avez demandée).

## Les onglets

Les onglets en haut changent de page. Au clavier : flèches gauche et droite, ou Tab puis Entrée. Une adresse comme
`index.html#analysis` ouvre directement un onglet donné, ce qui permet de faire un lien vers une page précise.

## La carte

- **Cliquer** sur une entité la sélectionne ; les chiffres, graphiques et le tableau se limitent à elle. Le bouton
  **Réinitialiser** rétablit la vue complète.
- **Sans la souris** : la liste **Toutes les entités**, en haut de la carte, fait la même chose que le clic.
  Elle propose les entités que la carte montre, sous le nom du champ déclaré « Nom » (ou de la première colonne
  de texte diffusée). Au-delà de 30 entités, elle devient un **champ de recherche par nom** (accents et majuscules
  indifférents) et la carte se déplace sur l'entité trouvée. Avec des niveaux géographiques, ce sont les listes de
  territoire qui jouent ce rôle.
- La **molette** fait défiler la page, même au-dessus de la carte. Pour zoomer : **Ctrl** (⌘ sur Mac) **+
  molette**, les boutons **+/−**, ou la molette seule quand la carte est agrandie. **Recentrer** revient à
  l'emprise complète.
- **Agrandir** met la carte en plein écran (Échap pour réduire).
- **⋯ > Image de la carte (SVG)** enregistre la vue affichée, légende comprise, en image vectorielle :
  directement utilisable dans un rapport ou à retoucher dans un logiciel de dessin.
- La **légende** est posée sur la carte et indique le nombre d'entités par classe, pour ce qui est montré
  (territoire et filtres). Quand des cartes à comparer partagent une échelle, elle le signale. Elle se replie (**Légende ▾**), et
  l'est d'emblée quand elle couvrirait plus du tiers de la carte.
- Des **couches superposées** (camps, sites) se masquent depuis la légende.
- Sur un grand écran, une carte sans rien en dessous **reste visible** pendant que la colonne voisine défile.

![Recherche d'une commune par son nom](assets/img/recherche.png)

## La fiche d'une entité ou d'un territoire

Une entité choisie (clic, liste ou recherche) fait apparaître le bouton **Fiche** : ses chiffres à côté de ceux de
l'ensemble, avec son évolution, son rang et sa part du total. **Imprimer la fiche** en fait une page, **Fermer**
ou Échap la referme. La fiche d'une entité ajoute les autres colonnes numériques du tableau, comparées à la médiane.

![Fiche d'une commune](assets/img/fiche-entite.png)

Avec des niveaux géographiques, le bouton **Fiche** est à côté des listes de territoire : il vaut pour la région,
le département… choisi, classé parmi ceux de son niveau, ou pour l'entité cliquée sur la carte. La fiche d'un
territoire regroupant plusieurs entités ne montre que les chiffres du dashboard : des parts ou des taux ne se
cumulent pas.

![Fiche d'une région](assets/img/fiche-territoire.png)

## Les niveaux géographiques

Quand le dashboard déclare des niveaux, l'en-tête propose **une liste par niveau** : chacune ne montre que ce
qui appartient au choix fait au-dessus. **Cliquer** une unité de la carte descend aussi d'un niveau ;
« ‹ Remonter » revient en arrière. Le zoom ne change pas de niveau. Les listes n'apparaissent que dans les
onglets qu'elles changent, et les cartes à comparer suivent le niveau affiché. Voir
[Niveaux géographiques](hierarchie-territoriale.md).

## L'en-tête et les sources

Le logo et le nom de marque, s'ils ont été réglés, sont à côté du titre. L'onglet « Sources » cite chaque
source une fois, avec les couches concernées. Quand toutes les tuiles d'un onglet citent la même source, elle est
écrite une seule fois, en bas de l'onglet.

## Les filtres

Les filtres sont posés dans la barre sous le titre (ici « Région »). Choisir une valeur restreint la carte, les
chiffres, les graphiques et le tableau en même temps. Le compteur en haut à droite (« 24 / 24 entités ») dit
combien d'entités restent visibles.

## Les cartes d'indicateurs

Ce sont les chiffres en gros caractères. Ils se recalculent avec le filtre et la sélection. Les valeurs absentes
sont écartées du calcul, jamais comptées comme zéro. Un chiffre comparé à une période antérieure écrit son
évolution (« ▲ +4,7 % depuis 2014 »), calculée sur les entités renseignées aux deux dates.

Un dashboard **généré en série** est un dossier par valeur d'un champ, avec une page `index.html` qui les liste.

## Les graphiques

Chaque graphique a, en haut à droite, des boutons :

| Bouton | Effet |
|---|---|
| **Tableau** | affiche les valeurs du graphique sous forme de tableau |
| **Agrandir** | redessine le graphique à la taille de l'écran |
| **⋯** | ouvre le menu des exports : **Données (CSV, tableur)**, **Image vectorielle (SVG)**, **Image (PNG)** |

![Menu d'export d'un graphique](assets/img/menu-export.png)

Au clavier, le menu s'ouvre avec Entrée ou Espace, se parcourt avec les flèches haut et bas et se ferme avec
Échap. Le CSV (séparateur « ; », UTF-8) s'ouvre directement dans Excel ou un autre tableur.

La hauteur d'un graphique s'adapte à son contenu : il rétrécit ou s'allonge (dans une limite) au lieu de laisser
un grand blanc ou de défiler. Les libellés longs passent à la ligne.

## Le tableau

Il affiche les entités visibles, par pages de 100 lignes (**‹ Précédent**, **Suivant ›**), avec une recherche.
**⋯ > Données (CSV, tableur)** télécharge toutes les lignes.

## Accessibilité (RGAA)

La page exportée a été contrôlée sur les points mesurables du RGAA 4.1 : contraste des textes, nom des boutons
et des graphiques, titre et en-têtes des tableaux, hiérarchie des titres, ordre de lecture identique à l'ordre à
l'écran, focus visible, lien « Aller au contenu », affichage à 320 px de large et espacement du texte augmenté.

Deux aides évitent de dépendre de la couleur ou de la souris :

- le bouton **Motifs** de l'en-tête ajoute motifs et contours aux classes et aux séries, sur les cartes, les
  légendes et les graphiques ; il est actif d'office quand le système demande plus de contraste ;
- les listes **Lire l'infobulle** ouvrent sans survol l'infobulle d'une entité de couche superposée, ou d'une
  unité d'un niveau géographique.

Ce n'est **pas un audit de conformité** : aucun essai avec un lecteur d'écran n'a été fait, et il reste des
manques connus :

- les groupes d'un nuage de points ne se distinguent encore que par la couleur (les valeurs sont lisibles dans
  le tableau) ;
- les images de carte exportées en SVG n'ont pas de motifs ;
- certaines couleurs claires des palettes ont un contraste inférieur à 3:1 sur fond blanc ; le bouton
  **Motifs** ajoute alors un contour sombre.

## Imprimer

**Imprimer** produit une version papier, sans filtres ni boutons, au format choisi à l'export (A4 par défaut,
portrait ou paysage).

## Ce qui est dans le dossier, et ce qui n'y est pas

- Seuls les champs listés avant l'export sont écrits. Les autres champs de votre couche restent sur votre poste.
- Les lignes écartées d'un graphique ne sont pas tracées, mais leurs valeurs **restent dans les données** du
  dossier : pour ne pas les diffuser, retirez-les de la table avant l'export.
- Les géométries sont **reprojetées en WGS 84 et simplifiées** (tolérance d'un cinq-millième de la diagonale de
  l'emprise). Les limites entre voisines sont conservées, mais le tracé n'est plus exactement celui de la source :
  ne l'utilisez pas pour des mesures.
- Le texte de vos données est affiché comme du texte, jamais exécuté.
- Aucun chemin local n'est écrit.

## Problèmes courants

| Constat | Piste |
|---|---|
| Page blanche | ouvrez `index.html` depuis le dossier complet (il a besoin de `data/` et `assets/`) ; essayez un autre navigateur récent |
| La carte est vide | la couche n'a pas de géométrie valide : vérifiez-le dans QGIS (Vecteur > Outils de géométrie > Vérifier la validité) |
| Un graphique manque | il était marqué ⚠ dans l'éditeur : ouvrez la section 5 pour lire le motif |
| Les chiffres diffèrent de QGIS | les valeurs absentes sont écartées ; vérifiez les codes de valeur manquante (étape Champs et nettoyage) |
