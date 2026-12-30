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
  mettre quelques secondes à prendre effet sur une grosse couche. L'éditeur ne permet pas de revenir en
  arrière pendant l'export, et sa fermeture annule l'export ; QGIS reste utilisable.
- Temps mesurés sur des polygones fictifs (32 sommets chacun), dans Edge, sur un poste de bureau :

  | Entités | Ouverture de la page | Filtrer | Export depuis QGIS | Taille du dossier |
  |---|---|---|---|---|
  | 1 000 | 1 s | instantané | 1 s | 1 Mo |
  | 10 000 | 3 s | 0,2 s | 4 s | 8 Mo |
  | 50 000 | 5 s | 0,4 à 0,8 s | 15 s | 26 Mo |
  | 150 000 | 10 s | 1 à 2,5 s | 70 s | 53 Mo |

  Au-delà de quelques dizaines de milliers d'entités, réduisez la couche (sélection, emprise,
  regroupement) : la page reste utilisable mais lente, et le navigateur consomme beaucoup de mémoire.
- Deux langues : français et anglais. La documentation en ligne est en français.

## En cas de problème

Les messages disent ce qui s'est passé et quoi faire ; le détail technique est entre parenthèses. Le
journal du plugin est dans QGIS, panneau « Journal des messages » (Vue > Panneaux), onglet
« GeoDashboard Builder » : versions, lectures, aperçus, exports et erreurs, sans valeur de vos données ni
chemin de dossier. Joignez-le à un signalement.

Un dashboard enregistré par la version 1.1 ne s'ouvre pas avec une version 1.0.x, qui le dit. Ceux des
versions 1.0.x sont repris sans rien faire. La version 1.1.0 ouvre un dashboard de la 1.1.1 ; s'il a des
champs calculés, elle les signale comme réglages inconnus et ne sait pas les calculer.

Un enregistrement interrompu (panne, disque plein, arrêt de QGIS) laisse l'ancien fichier entier : la
configuration, le manifeste du dossier de travail, les profils, le catalogue, les rapports et les ZIP sont
écrits à côté, puis mis à la place d'un seul geste.

| Message | Cause probable |
|---|---|
| « couche sans géométrie » / « lignes hors du MVP » | Couche non cartographiable ici |
| « Confirmez d'abord le rôle de … » | Cochez « Confirmé » (section Champs et nettoyage) |
| « le dossier … existe et n'est pas vide » | Choisissez un dossier vide ou nouveau |
| « modalités : au plus 12 » | Trop de catégories pour une carte par catégories |
| « classe(s) vide(s) » | Valeurs trop répétées pour ce nombre de classes : en demander moins |
| « contrôle de l'export en échec » | Le dossier ne correspond pas au manifeste ; rien n'est conservé |
