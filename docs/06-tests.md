# Tests

> **État au 23 décembre 2026 (version 1.0.8)** : 723 tests, dont 494 sans QGIS (`tests/unit`) et 229 avec QGIS
> (`tests/integration`), tous passés sur 3.44.16 et 4.4.0 sous Windows.

## Lancer les tests

Sans QGIS :

```
python -m pytest -q tests/unit
python -m ruff check .
```

La suite complète se lance avec le Python de QGIS : `python-qgis-ltr.bat -m pytest` (3.44) ou
`python-qgis.bat -m pytest` (4.4).

## Niveaux

| Niveau | Ce qui est vérifié | Environnement |
|---|---|---|
| Unitaire | `core`, générateur d'export, vérification, profils, règles | Python seul |
| Navigateur | Dossier exporté ouvert dans Edge ou Chrome sans fenêtre : filtres, menus, molette, clavier, pyramides | Python seul, Node et un navigateur (ignorés s'ils manquent) |
| Intégration | Lecture des couches, classification, style, export d'une couche réelle, niveaux, projet | Python de QGIS, sans interface |
| Interface | Accueil, éditeur, assistant, chargement et déchargement du plugin | QGIS, mode hors écran |

Le mode hors écran n'a pas de polices : le rendu de l'éditeur dans QGIS se vérifie à l'œil.

## Contrôles de navigateur lancés à la main

Scripts Node (`--experimental-websocket`) de `tests/e2e/`, sur un dossier exporté :

| Script | Contrôle |
|---|---|
| `check_export.mjs` | Démarrage, sélection, filtres, tuiles, tableau, réinitialisation, absence d'erreur de console et de requête réseau. Ne traite pas les dashboards à niveaux géographiques. |
| `levels.mjs` | Descente et remontée dans les niveaux |
| `pyramid_origins.mjs` | Origine et échelle communes des barres de pyramide |

## Points à garder sous test

1. Identifiant numérique jamais proposé comme mesure.
2. Taux jamais agrégé par moyenne simple.
3. Valeurs nulles, géométries vides ou invalides, couche vide, SCR absent.
4. Couche source et style inchangés après export (comparaison avant / après).
5. Champs non cochés absents de tous les fichiers exportés.
6. Texte hostile dans un attribut (`</script>`, HTML) sans exécution.
7. Migration d'une configuration de version antérieure ; relecture d'un export précédent.
8. Ajout d'un adaptateur sans modification de `core`.

## Ce qui n'est pas vérifié

- Aucun essai avec un lecteur d'écran, et pas d'audit d'accessibilité complet.
- Linux et macOS.
- Interface réelle sous QGIS 4.4, à la main.

## Outils et intégration continue

| Outil | État |
|---|---|
| Ruff (110 colonnes) | Utilisé |
| mypy, pytest-qgis, pyqgis4-checker | Non mis en place |
| GitHub Actions | À chaque étiquette `v*` : tests sans QGIS, construction du ZIP, pré-version. Les tests navigateur y sont indicatifs. |

Les tests avec QGIS sont lancés à la main sur le poste de développement.
