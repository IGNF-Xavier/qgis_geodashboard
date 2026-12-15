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

Les onglets en haut changent de page. Au clavier : flèches gauche et droite. Une adresse comme
`index.html#analysis` ouvre directement un onglet donné, ce qui permet de faire un lien vers une page précise.

## La carte

- **Cliquer** sur une entité la sélectionne ; les chiffres, graphiques et le tableau se limitent à elle. Le bouton
  **Réinitialiser** rétablit la vue complète.
- **Molette et boutons +/−** zooment ; **Recentrer** revient à l'emprise complète.
- **Agrandir** met la carte en plein écran (Échap pour réduire).
- **SVG** enregistre la vue affichée, légende comprise, en image vectorielle : directement utilisable dans un
  rapport ou à retoucher dans un logiciel de dessin.
- La **légende** est posée sur la carte et indique le nombre d'entités par classe.

## Les filtres

Les filtres sont posés dans la barre sous le titre (ici « Région »). Choisir une valeur restreint la carte, les
chiffres, les graphiques et le tableau en même temps. Le compteur en haut à droite (« 24 / 24 entités ») dit
combien d'entités restent visibles.

## Les cartes d'indicateurs

Ce sont les chiffres en gros caractères. Ils se recalculent avec le filtre et la sélection. Les valeurs absentes
sont écartées du calcul, jamais comptées comme zéro.

## Les graphiques

Chaque graphique a, en haut à droite, des boutons :

| Bouton | Effet |
|---|---|
| **Tableau** | affiche les valeurs du graphique sous forme de tableau |
| **CSV** | télécharge les données (séparateur « ; », ouvrable dans un tableur) |
| **SVG**, **PNG** | enregistre l'image du graphique |
| **Agrandir** | redessine le graphique à la taille de l'écran |

## Le tableau

Il affiche les entités visibles, 100 lignes au plus ; le bouton **CSV** télécharge toutes les lignes.

## Imprimer

**Imprimer** produit une version papier, sans filtres ni boutons, au format choisi à l'export (A4 par défaut,
portrait ou paysage).

## Ce qui est dans le dossier, et ce qui n'y est pas

- Seuls les champs listés avant l'export sont écrits. Les autres champs de votre couche restent sur votre poste.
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
| Les chiffres diffèrent de QGIS | les valeurs absentes sont écartées ; vérifiez les codes de valeur manquante (section 2) |
