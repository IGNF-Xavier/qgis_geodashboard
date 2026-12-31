# Tests

> **État au 31 décembre 2026 (version 1.1.3)** : 837 tests, dont 554 sans QGIS (`tests/unit`) et 283 avec QGIS
> (`tests/integration`), tous passés sur 3.44.16 et 4.4.0 sous Windows ; ceux sans QGIS passent aussi sous Linux
> (Debian, Chromium et Firefox).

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
| Navigateur | Dossier exporté ouvert dans Edge ou Chrome sans fenêtre (et Firefox pour le clic sur les valeurs) : filtres, menus, molette, clavier, pyramides | Python seul, Node et un navigateur (ignorés s'ils manquent) |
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

## Liste de contrôle du dashboard (10 points)

À dérouler sur un dossier exporté, dans chaque navigateur. Les points 1 à 9 se rejouent sans fenêtre (Edge,
Chrome, Firefox) :

```
node --experimental-websocket tests/e2e/probe.mjs NAVIGATEUR DOSSIER tests/e2e/checklist.js
```

Sur Mac (Safari, Firefox), ils se font à la main en ouvrant `index.html`.

| n° | Point | Edge (Windows) | Firefox 157 (Windows) | Mac |
|---|---|---|---|---|
| 1 | La page s'ouvre en double-cliquant `index.html`, sans message d'erreur ni erreur de console | vérifié | vérifié | à faire |
| 2 | La carte et sa légende sont dessinées | vérifié | vérifié | à faire |
| 3 | Une liste de filtre change les chiffres, les graphiques et la carte | vérifié | vérifié | à faire |
| 4 | « Réinitialiser » rend les chiffres de départ | vérifié | vérifié | à faire |
| 5 | Cliquer une barre filtre, un second clic annule | vérifié | vérifié | à faire |
| 6 | Au clavier, Entrée sur une valeur filtre et le focus reste en place | vérifié | vérifié | à faire |
| 7 | Les onglets s'ouvrent et affichent leurs tuiles | vérifié | vérifié | à faire |
| 8 | Le menu « ⋯ » propose les fichiers CSV, SVG et PNG | vérifié | vérifié | à faire |
| 9 | En fenêtre étroite (480 px), pas de défilement horizontal | vérifié | vérifié (500 px) | à faire |
| 10 | « Imprimer » : carte entière, tableau complet (PDF produit et relu) | vérifié | vérifié | à faire |

Relevé du 30 décembre 2026 sur les deux dashboards d'exemple (Valdoré et Freedonie), moteur de la version 1.1.0.
Le point 10 se rejoue en donnant à `probe.mjs` un fichier `.pdf` en dernier argument. Au point 8, c'est la demande de téléchargement qui est constatée ; les fichiers reçus n'ont pas été rouverts.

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
- Linux et macOS (la liste de contrôle ci-dessus reste à dérouler sur un Mac).
- Les corrections des 1.1.2 et 1.1.3 à la main dans QGIS (essais sans fenêtre seulement ; c'est l'essai à la main
  de la 1.1.1 qui a révélé ces défauts) ; quitter QGIS avec l'éditeur ouvert.

## Outils et intégration continue

| Outil | État |
|---|---|
| Ruff (110 colonnes) | Utilisé |
| mypy, pytest-qgis, pyqgis4-checker | Non mis en place |
| GitHub Actions | À chaque étiquette `v*` : tests sans QGIS, construction du ZIP, pré-version. Les tests navigateur y sont indicatifs. |

Les tests avec QGIS sont lancés à la main sur le poste de développement.
