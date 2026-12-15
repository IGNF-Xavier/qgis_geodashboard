# G. Stratégie de tests [Recommandation]

## Niveaux

| Niveau | Cible | Environnement | Outil |
|---|---|---|---|
| Unitaire | `core`, générateur d'export, règles | Python seul | pytest |
| Intégration | `qgis_io`, classification, export d'une couche réelle | Python de QGIS, sans interface | pytest |
| Interface | Parcours de l'assistant, chargement et déchargement | QGIS, mode hors écran | pytest |
| Export | Dossier ouvert en `file://`, filtre, sélection, aucune requête réseau | Navigateur sans interface | Playwright (développement seulement) |
| Compatibilité | Toute la suite sur 3.44 et 4.4 | Images Docker | CI |
| Non-régression | Configurations et manifestes de référence | | pytest |

`pytest` est disponible dans le Python de QGIS 3.44.16 de ce poste **[Confirmé]**.

**État** : 562 tests, dont 381 sans QGIS (`tests/unit`) et 181 avec QGIS (`tests/integration`,
ignorés si QGIS est absent), tous passés sur 3.44.16 et 4.4.0. L'assistant est piloté en mode
hors écran (widgets, lecture en tâche, export, enregistrement dans le projet). Le rendu visuel
n'a pas été vérifié : le mode hors écran n'a pas de polices.

**Contrôle navigateur** : `tests/e2e/check_export.mjs` ouvre un dossier exporté en `file://` dans
Edge ou Chrome sans fenêtre (Node 20, `--experimental-websocket`) et vérifie : démarrage, sélection,
filtres (liste avec effectifs, curseur), tuiles (bascule tableau, agrandir, Échap, légende sur la carte), tableau borné, réinitialisation, absence d'exception, d'erreur de console et de requête
réseau. Lancé à la main sur les trois cartes (400 entités) et sur 10 000 entités : tous les
contrôles passent, interface prête en 1,7 s sur Edge ; ce n'est pas encore automatisé dans la suite.

## Points à tester en priorité

1. Identifiant numérique jamais proposé comme mesure.
2. Taux jamais agrégé par moyenne simple.
3. Valeurs nulles, géométries vides ou invalides, couche vide, SCR absent.
4. Couche source et style inchangés après export (comparaison avant / après).
5. Champs non cochés absents de tous les fichiers exportés.
6. Texte hostile dans un attribut (`</script>`, HTML) sans exécution.
7. Migration d'une configuration de version antérieure.
8. Ajout d'un adaptateur sans modification de `core`.

## Style repris de la couche

`tests/integration/test_layer_style.py` : gradué (valeur nulle, sans remplissage, contour),
catégories décochées, règles superposées, symbole unique, rendu sans classes, contenu exporté.
`test_wizard_ui.py` : style proposé d'abord, dessiné dans le canevas et exporté.

## Cartes à comparer

`tests/unit/test_maps.py` : classes communes ou propres, maximum et catégories partagés, classes
d'un style gradué, configuration. `test_wizard_ui.py` : ajout, échelle décochée, enregistrement,
export. `check_export.mjs` : chaque carte dessinée, même zoom, filtre visant une seule carte.

## Distributions

`tests/unit/test_distributions.py` : classes fixées sur toutes les lignes, taux à dénominateur nul,
quartiles, moustaches, valeurs extrêmes. `test_wizard_ui.py` : réglage, dessin, export.

## Symboles sur la carte et aplats bivariés

`tests/unit/test_thematic.py` : valeurs et classes de chaque représentation, points à l'intérieur des
polygones (trous exclus) et reproductibles, limite de points, configuration. `test_export.py` et
`test_wizard_ui.py` : export et dessin de chacune. `check_export.mjs` : symboles filtrés.

## Graphiques statistiques

`tests/unit/test_statistics.py` : parts du triangle, Lorenz et Gini (cas connus, pondération),
tri et pente du rang-taille, pyramides comparées. `test_wizard_ui.py` : réglage, dessin, export.

## Flux

`tests/unit/test_flows.py` : sommes par couple, ordre, regroupement « Autres ».
`test_wizard_ui.py` : table de flux complémentaire, réglage, dessin, export.

## Outils

| Outil | Décision | Réserve |
|---|---|---|
| Ruff | Adopter | |
| mypy | Adopter sur `core` uniquement | Typage PyQGIS incomplet |
| [pytest-qgis](https://github.com/GispoCoding/pytest-qgis) | Essayer | Support QGIS 4 non indiqué **[Prototype]** |
| [qgis-plugin-ci](https://github.com/qgis/qgis-plugin-ci) | À la première publication | Support QGIS 4 non indiqué |
| pyqgis4-checker | CI | Docker requis |

## Intégration continue

Étapes : Ruff et mypy → tests unitaires → matrice `qgis/qgis:3.44` et
`qgis/qgis:4.4` ([images](https://hub.docker.com/r/qgis/qgis/tags)) → export dans un
navigateur → ZIP du plugin.

Elle suppose une forge (GitHub ou GitLab), non choisie. Tant que le dépôt est local,
un script lance les mêmes étapes sur le poste, **sans couvrir QGIS 4** si celui-ci
n'est pas installé.
