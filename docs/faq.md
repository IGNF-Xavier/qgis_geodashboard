---
title: Questions fréquentes
---

# Questions fréquentes

**Le dashboard a-t-il besoin d'internet ?** Non. Le dossier exporté fonctionne hors ligne et ne charge rien
depuis un serveur. Il n'y a pas de fond de carte.

**Combien d'entités peut-il contenir ?** Les mesures du prototype de performance sont dans les
[notes de conception](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md) :
10 000 polygones avec simplification sur le poste de mesure.

**Que ne prend-il pas en charge ?** Lignes, rasters, export PDF (utilisez « Imprimer »), publication en ligne intégrée, fond de carte.

**Mon modèle de données n'est pas celui de l'exemple.** Décrivez-le dans un profil JSON :
[Profils, curation et traductions](profils.md). Le menu permet de copier le profil d'exemple puis de déposer le vôtre.

**Où sont rangés mes profils et mes traductions ?** Dans `<profil QGIS>/geodashboard/`. Le menu
« Ouvrir le dossier des profils et curations » y mène.

**Le plugin est-il stable ?** Non : c'est une version de test, marquée expérimentale. Signalez les problèmes sur
[la page des tickets](https://github.com/IGNF-Xavier/qgis_geodashboard/issues).
