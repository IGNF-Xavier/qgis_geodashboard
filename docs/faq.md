---
title: Questions, limites et dépannage
---

# Questions, limites et dépannage

## Questions fréquentes

**Le dashboard a-t-il besoin d'internet ?** Non. Le dossier exporté fonctionne hors ligne et ne charge rien
depuis un serveur. Il n'y a pas de fond de carte.

**Peut-on produire un dashboard par département ou par région ?** Oui : à l'étape « Exporter », « Générer en
série : un dashboard par » écrit un dossier complet pour chaque valeur du champ choisi, et une page qui les liste.

**Combien d'entités peut-il contenir ?** Les mesures du prototype de performance sont dans les
[notes de conception](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md) :
10 000 polygones avec simplification sur le poste de mesure.

**Mon modèle de données n'est pas celui de l'exemple.** Décrivez-le dans un profil JSON :
[Profils, curation et traductions](profils.md). **Gérer les profils…** permet de créer vos règles de lecture ou d'importer les vôtres.

**Où sont rangés mes profils et mes traductions ?** Dans `<profil QGIS>/geodashboard/`. **Gérer les profils… >
Ouvrir le dossier** y mène.

**Le plugin est-il stable ?** Non : c'est une version 1.0.x encore marquée expérimentale. Signalez les problèmes sur
[la page des tickets](https://github.com/IGNF-Xavier/qgis_geodashboard/issues).

## Ce qui quitte votre poste

Seuls les champs listés avant l'export sont écrits, avec les géométries (reprojetées en WGS 84
et simplifiées). Le texte de vos données est affiché comme du texte, jamais exécuté. Les
chemins locaux ne sont pas écrits. Le dossier contient la bibliothèque Leaflet (BSD-2,
licence incluse) et aucune requête réseau.

Attention : les géométries sont simplifiées (tolérance d'un cinq-millième de la diagonale de
l'emprise, réglage non exposé). Les limites sont conservées entre voisines, mais le tracé n'est
plus celui de la source.

## Limites connues

- L'aperçu dans QGIS n'empile pas les tuiles comme sur un écran étroit : seule la page
  exportée le fait.
- L'export se fait en arrière-plan avec une barre de progression et un bouton « Annuler l'export » ; une annulation
  ne laisse aucun fichier. L'étape de simplification des contours n'est pas interruptible : l'annulation peut
  mettre quelques secondes à prendre effet sur une grosse couche. Le dialogue ne permet pas de revenir en
  arrière pendant l'export, et sa fermeture annule l'export.
- Mesures de performance faites sur données synthétiques (10 000 entités : interface prête en
  moins de 2 s sur Edge), pas sur vos données.
- Deux langues : français et anglais. La documentation en ligne est en français.

## En cas de problème

| Message | Cause probable |
|---|---|
| « couche sans géométrie » / « lignes hors du MVP » | Couche non cartographiable ici |
| « Confirmez d'abord le rôle de … » | Cochez « Confirmé » (section Champs et nettoyage) |
| « le dossier … existe et n'est pas vide » | Choisissez un dossier vide ou nouveau |
| « modalités : au plus 12 » | Trop de catégories pour une carte par catégories |
| « classe(s) vide(s) » | Valeurs trop répétées pour ce nombre de classes : en demander moins |
| « contrôle de l'export en échec » | Le dossier ne correspond pas au manifeste ; rien n'est conservé |
