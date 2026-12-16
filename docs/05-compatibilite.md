# F. Matrice de compatibilité

> **État au 16 décembre 2026 (version 0.21.0)** : la suite complète (575 tests) passe sur QGIS 3.44.16 et 4.4.0
> sous Windows, et `qgisMaximumVersion=4.99`. Linux et macOS n'ont pas été essayés ; aucune intégration continue
> ne lance QGIS.

## Versions

Au 8 décembre 2026, la [feuille de route QGIS](https://qgis.org/resources/roadmap/)
indique 3.44.16 en LTR et 4.4.0 comme dernière version.

| Environnement | Qt | Python | Statut visé | État |
|---|---|---|---|---|
| QGIS 3.44 LTR, Windows | 5.15.13 | 3.12.16 | Supporté | Suite complète passée ; menu et parcours essayés dans l'application |
| QGIS 4.4.0, Windows | 6.11.1 | 3.12.16 | Supporté | Suite complète passée ; interface réelle non essayée à la main |
| QGIS 3.44, Linux (Docker) | 5 | **[À vérifier]** | Visé | Non testé |
| QGIS 4.4, Linux (Docker) | 6 | **[À vérifier]** | Visé | Non testé |
| QGIS < 3.44 | | | Non supporté | |
| QGIS 4.0 à 4.3 | 6 | | Non testé | |
| macOS | | | Non testé | |

`QGISQT6 3.40.10`, installé sur ce poste, est un QGIS 3 compilé avec Qt 6. Il peut
détecter tôt des erreurs Qt 6 mais **ne vaut pas un test QGIS 4**.

## Règles de code

- Imports `qgis.PyQt` uniquement.
- Énumérations sous leur forme qualifiée (`Qt.AlignmentFlag.AlignLeft`).
- `exec()` et non `exec_()` ; `QAction` importé de `qgis.PyQt.QtGui`
  (**[Confirmé]** sur QGIS 3.44.16 par le prototype [P2](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p2_qgis4/README.md)).
- Pas de QtWebKit ni de QtWebEngine.
- Pas de fichier de ressources compilé (`.qrc`) : icônes chargées par chemin.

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
  `name`, `qgisMinimumVersion`, `description`, `about`, `version`, `author`, `email`,
  `repository`. Un fichier `LICENSE` est requis pour le dépôt officiel.
- `qgisMinimumVersion=3.44`.
- `qgisMaximumVersion=4.99` **seulement après réussite des tests sur QGIS 4**
  ([guide de migration](https://github.com/qgis/QGIS/wiki/Plugin-migration-to-be-compatible-with-Qt5-and-Qt6)).
  `supportsQt6` est devenu inutile.

## Outils de contrôle

[pyqgis4-checker](https://github.com/qgis/pyqgis4-checker) s'exécute par Docker,
absent de ce poste : **non lancé à ce jour**. Son mode simulation renvoie un code de succès
même s'il trouve des incompatibilités ; la CI doit lire le journal.
