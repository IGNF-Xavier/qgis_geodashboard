# Cadrage

Le cahier des charges initial (« QGIS GeoDashboard Builder », sections 1 à 27) reste
la référence. Les ajustements ci-dessous **l'emportent en cas de contradiction**.

## Ajustements validés

1. Premier livrable : dépôt git local contenant uniquement l'analyse et la conception.
2. Versions cibles : QGIS 3.44 LTR et QGIS 4.4, Windows d'abord.
3. Licence : GPL-3 (retenue ici sous la forme GPL-3.0-or-later).
4. MVP : une couche de polygones ou de points ; choroplèthe, symboles proportionnels,
   carte catégorielle ; un dashboard territorial.
5. Export HTML du MVP : **un dossier de plusieurs fichiers**, et non un fichier unique,
   pour des raisons de performance. Hors ligne, sans fond de carte en ligne, avec un
   filtre attributaire et la sélection carte → indicateurs, graphique, tableau.
6. Volume visé : 10 000 entités, à confirmer par prototype.
7. Hors MVP : constructeur visuel, PDF, bureautique, publication web, flux,
   multivarié, temporel, INSPIRE.
8. Adaptateurs : seule l'interface d'extension est dans le dépôt ; les adaptateurs de données
   spécialisés sont fournis par des extensions séparées, hors dépôt public.
9. L'audit compare d'abord le projet à QGIS Dashboard et justifie : contribuer,
   forker ou créer.

## Informations encore attendues

- Public visé et cas d'usage prioritaire.
- Volumes réels (nombre d'entités, complexité des géométries, nombre de champs).
- Un jeu de test réel et diffusable.
- Contraintes de sensibilité ou de diffusion des données.
