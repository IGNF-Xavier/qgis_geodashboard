# Compatibilité

> **État au 30 décembre 2026 (version 1.1.1)** : la suite complète (828 tests) passe sur QGIS 3.44.16 et 4.4.0
> sous Windows. Linux n'a pas été essayé avec QGIS ; aucune intégration continue ne lance QGIS.

## Versions

| Environnement | Qt | Python | Statut visé | État |
|---|---|---|---|---|
| QGIS 3.44 LTR, Windows | 5.15.13 | 3.12.16 | Supporté | Suite complète passée ; plugin essayé dans l'application |
| QGIS 4.4.0, Windows | 6.11.1 | 3.12.16 | Supporté | Suite complète passée ; interface réelle non essayée à la main |
| QGIS 3.44 et 4.4, Linux | 5 / 6 | | Visé | Non testé |
| macOS | | 3.9 possible | Visé | Non testé par le projet (voir ci-dessous) |
| QGIS < 3.44 | | | Non supporté | |
| QGIS 4.0 à 4.3 | 6 | | | Non testé |

**Python 3.9 est la version minimale** : certaines versions de QGIS pour macOS l'embarquent. Une erreur signalée
sous macOS (`zip() takes no keyword arguments`) a été corrigée dans la 1.0.4 ; la correction n'a pas été
revérifiée sur un Mac. Un contrôle statique (`tests/unit/test_python39.py`) refuse les constructions plus
récentes.

## Navigateurs du dashboard exporté

Edge et Firefox 157 sous Windows : la [liste de contrôle en 10 points](06-tests.md) est passée le 30 décembre 2026.
Safari, et tout navigateur sous macOS ou Linux, n'ont pas été essayés.

## Règles de code

- Imports `qgis.PyQt` uniquement.
- Énumérations sous leur forme qualifiée (`Qt.AlignmentFlag.AlignLeft`).
- `exec()` et non `exec_()` ; `QAction` importé de `qgis.PyQt.QtGui` (vérifié par le prototype
  [P2](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p2_qgis4/README.md)).
- Pas de QtWebKit ni de QtWebEngine.
- Pas de fichier de ressources compilé (`.qrc`) : icônes chargées par chemin.
- Pas de `zip(strict=)`, d'`itertools.pairwise` ni d'union `A | B` évaluée à l'exécution (Python 3.9).

## Différences constatées entre 3.44 et 4.4

Relevées en écrivant `qgis_io` ; chacune est absorbée par le code, sans test de version :

| Sujet | QGIS 3.44 (Qt 5) | QGIS 4.4 (Qt 6) | Traitement |
|---|---|---|---|
| Valeur NULL d'un attribut | `QVariant` NULL | `None` | `value is None or value == NULL` |
| `QgsField.type()` | entier | énumération | lecture de `.value` si présent |
| `QgsClassificationMethod.classes()` | déprécié depuis 3.38 | idem | `classesV2()`, identique sur les deux |
| Énumérations de requête et de tâche | formes qualifiées disponibles | idem | `Qgis.FeatureRequestFlag`, `QgsTask.Flag` |

## metadata.txt

- Champs obligatoires selon le
  [cookbook](https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/plugins/plugins.html) :
  `name`, `qgisMinimumVersion`, `description`, `about`, `version`, `author`, `email`, `repository`. Un fichier
  `LICENSE` est requis pour le dépôt officiel.
- `qgisMinimumVersion=3.44` et `qgisMaximumVersion=4.99`, après réussite des tests sur QGIS 4
  ([guide de migration](https://github.com/qgis/QGIS/wiki/Plugin-migration-to-be-compatible-with-Qt5-and-Qt6)).
- `experimental=True` tant que le plugin n'a pas été éprouvé par d'autres utilisateurs.

## Outils de contrôle non lancés

[pyqgis4-checker](https://github.com/qgis/pyqgis4-checker) s'exécute par Docker : il n'a pas été lancé à ce jour.
Son mode simulation renvoie un code de succès même s'il trouve des incompatibilités ; une intégration continue
devrait lire son journal.
