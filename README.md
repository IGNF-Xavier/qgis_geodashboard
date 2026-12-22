# 🗺️ QGIS GeoDashboard Builder

Plugin QGIS qui transforme une couche de votre projet en **dossier HTML autonome** : carte, chiffres clés,
filtres, graphiques et tableau. Le dossier s'ouvre par double-clic dans un navigateur, sans QGIS ni connexion.

> 🧪 **Version 1.0.4, expérimentale.** Elle fonctionne de bout en bout, mais n'a pas encore été relue
> ni éprouvée par d'autres utilisateurs. QGIS 3.44 LTR et 4.4.

📖 **Documentation** : <https://ignf-xavier.github.io/qgis_geodashboard/> · 👀
[Exemples en ligne](https://ignf-xavier.github.io/qgis_geodashboard/exemples-en-ligne)

## 🆕 Nouveau dans la 1.0.4

- **Niveaux géographiques** : pays, région, département, commune… avec une liste par niveau en cascade, et un
  assistant pour les déclarer.
- **Graphiques proposés d'après les données** (flux, pyramide, camembert, courbe, barres) et choix des lignes à
  tracer.
- **Dashboard plus lisible** : libellés entiers, hauteur des tuiles selon le contenu, légendes et cartes à
  comparer qui suivent le territoire.
- **Éditeur réorganisé** : la structure à gauche, l'aperçu au centre, les réglages à droite.
- **macOS et Python 3.9** : la lecture des données n'échoue plus.

Détail dans le [journal des modifications](CHANGELOG.md).

## ✨ Ce que fait le plugin

- **Un éditeur en quatre étapes** : les données, les champs et leur nettoyage, la composition (carte, chiffres
  clés, graphiques, mise en page sur une grille), l'export. Les choix sont conservés dans le projet.
- **Cartes** : choroplèthe, catégories, symboles proportionnels, diagrammes, points, anamorphoses, ou le style
  de la couche QGIS ; cartes à comparer côte à côte et couches superposées.
- **Quatorze types de graphiques**, du diagramme en barres au diagramme de Sankey.
- **Chiffres clés, graphiques, tableau et filtres** liés entre eux : un filtre, un territoire ou une sélection
  sur la carte met tout à jour.
- **Tables complémentaires** jointes à la couche, **modèles réutilisables** et **rapport de qualité** des données.
- **Export hors ligne** : un dossier, vérifié après écriture (fichiers, champs, absence d'appel réseau).
- **Couches statistiques décrites par des fichiers** : un *profil* JSON dit comment lire vos tables, une
  *curation* règle titres, onglets et graphiques, un CSV traduit les libellés. Le plugin peut alors **proposer
  un dashboard complet** (voir ci-dessous).

## 📥 Installation

1. Téléchargez le ZIP de la [dernière version](https://github.com/IGNF-Xavier/qgis_geodashboard/releases).
2. Dans QGIS : **Extensions > Installer/Gérer les extensions > Installer depuis un ZIP**.
3. Si le plugin n'apparaît pas, cochez l'affichage des extensions expérimentales.

## 🚀 Prise en main

- **Une seule entrée** : menu **Extensions > GeoDashboard Builder**. L'accueil permet de créer (couche, couches
  statistiques, données fictives), de reprendre un dashboard et de gérer les profils. L'aide s'ouvre avec F1.
- **Tutoriel** : [premier dashboard en 20 minutes](https://ignf-xavier.github.io/qgis_geodashboard/tutoriel-premier-dashboard)
  avec une couche fournie, puis [tables statistiques, profil et curation](https://ignf-xavier.github.io/qgis_geodashboard/tutoriel-tables-statistiques).
- **Essai rapide** : sur l'accueil, *Essayer : communes fictives* ou *statistiques fictives*. Pas à pas :
  [Jeu d'exemple](https://ignf-xavier.github.io/qgis_geodashboard/exemple).

## 🧩 Vos propres tables statistiques

Pour des tables dont les champs sont numérotés (libellé, valeur, pourcentage, source) ou en colonnes :

| Fichier | Rôle |
|---|---|
| `profiles/<modèle>.json` | décrit la structure des champs, les codes de valeur manquante, les règles de thèmes |
| `curation.json` | titres, onglets, graphiques, cartes d'indicateurs, choix de la carte |
| `curation_libelles.csv` | traductions des libellés (`texte d'origine ; traduction`) |

Ces fichiers se réunissent en **profils** nommés (**Gérer les profils…** : créer des règles de lecture sans
code, importer, exporter pour partager). Format détaillé : [Profils, curation et traductions](docs/profils.md).

## ⚠️ Limites

- Une couche de référence par dashboard (polygones ou points), avec au besoin des niveaux au-dessus d'elle ; pas
  de lignes, de rasters, d'export PDF (l'impression du navigateur sert à cela) ni de publication en ligne
  intégrée.
- Niveaux géographiques : aplats, catégories ou cercles proportionnels seulement.
- Pas de fond de carte (le dossier est autonome).
- Testé surtout sous Windows. Le ZIP a été chargé dans QGIS 3.44 et les parcours essayés par pilotage du programme ; la boîte de
  dialogue « Installer depuis un ZIP » n'a pas été essayée à la main.
- La proposition automatique s'appuie sur la forme des libellés : elle propose, vous retouchez.

## 🛠️ Développement

```powershell
python -m pytest tests/unit          # tests sans QGIS
python -m ruff check qgis_geodashboard_builder tests
python tools/package.py              # ZIP installable dans dist/
```

La suite complète (avec QGIS) se lance avec le Python de QGIS : `python-qgis-ltr.bat -m pytest` (3.44) ou
`python-qgis.bat -m pytest` (4.4). Le dossier `qgis_geodashboard_builder/` est le plugin ; `docs/` contient la
documentation et les notes de conception ; `prototypes/` du code d'essai qui ne fait pas partie du plugin.

## 📄 Licence

GPL-3.0-or-later. Voir [LICENSE](LICENSE). Historique des versions : [CHANGELOG](CHANGELOG.md).
