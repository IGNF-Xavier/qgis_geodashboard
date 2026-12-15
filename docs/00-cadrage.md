# Cadrage

> **État au 15 décembre 2026 (version 0.20.1).** Cette page donne le cadrage **tel qu'il s'applique aujourd'hui**.
> Plusieurs exclusions du cadrage initial ont été levées en cours de route : voir [les décisions](08-decisions.md)
> et [la feuille de route](07-feuille-de-route.md).

## Objectif

Choisir la bonne représentation d'une couche QGIS et la diffuser proprement, **hors ligne**, sous la forme d'un
dossier HTML autonome.

## Cadre en vigueur

1. Plugin QGIS indépendant avec son propre moteur web.
2. Versions cibles : QGIS 3.44 LTR et QGIS 4.4, Windows d'abord.
3. Licence : GPL-3.0-or-later.
4. Export : un dossier de plusieurs fichiers (plus une copie ZIP), ouvrable par double-clic, sans serveur,
   sans requête réseau et sans fond de carte.
5. Aucun moteur web embarqué dans QGIS : la mise en page est un canevas natif Qt, le navigateur du système sert
   à consulter l'export.
6. Un dashboard est une page web avec des onglets libres ; les filtres se posent dans les onglets et visent les
   éléments choisis.
7. Les modèles de données propres à un domaine se décrivent par des **fichiers** (profil, curation,
   traductions), jamais par du code. Un profil dont la diffusion est restreinte reste hors du dépôt public.

## Ce qui reste hors périmètre

Lignes et rasters, export PDF (l'impression du navigateur sert à cela), fichiers bureautiques, service de
publication intégré, fonds de carte en ligne, INSPIRE.

## Ce qui a changé par rapport au cadrage initial

| Cadrage initial | Aujourd'hui |
|---|---|
| Une couche, trois cartes, un dashboard territorial | Tables complémentaires jointes, nombreuses représentations, onglets libres |
| Constructeur visuel hors périmètre | Section « Mise en page » native (grille de 12 colonnes) |
| Flux, multivarié et temporel hors périmètre | Sankey, matrice, aplats bivariés, série et filtre temporels |
| Adaptateurs fournis par des extensions séparées | Moteur de profils intégré au plugin ; les fichiers propres à une organisation restent à part |

## Informations toujours attendues

- Public visé et cas d'usage prioritaire.
- Un jeu de test réel **et diffusable** (les exemples publiés sont fictifs).
- Contraintes de sensibilité ou de diffusion des données des utilisateurs.
