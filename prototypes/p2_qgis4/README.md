# P2 : chargement sur QGIS 3.44 et 4.4

Code jetable : un squelette de plugin et un test de chargement sans interface.

Le squelette testé ici est désormais le plugin lui-même : dossier `qgis_geodashboard_builder/`
à la racine du dépôt. Ce dossier ne contient plus que le test de chargement.

## Question

Un même code charge-t-il et décharge-t-il le plugin sur QGIS 3.44 (Qt 5) et 4.4 (Qt 6) ?

## État

| Environnement | Résultat |
|---|---|
| QGIS 3.44.16, Qt 5.15.13, Python 3.12.16 | **Réussi** : deux cycles chargement, dialogue, déchargement |
| QGIS 4.4.0, Qt 6.11.1, Python 3.12.16 | **Réussi** avec le même code : mêmes deux cycles |

Constat déjà établi sur 3.44 : `from qgis.PyQt.QtGui import QAction` fonctionne, ce qui
évite un import différent selon la version.

## Limites

Le test utilise une **fausse interface** et le mode hors écran. Il ne prouve pas que
QGIS charge le plugin depuis son gestionnaire d'extensions : cet essai manuel reste à
faire sur chaque version.

## Lancer

```powershell
& "C:\Program Files\QGIS 3.44.16\bin\python-qgis-ltr.bat" prototypes\p2_qgis4\run_smoke.py
```

Pour QGIS 4.4 :

```powershell
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" prototypes\p2_qgis4\run_smoke.py
```
