# 🗺️ QGIS GeoDashboard Builder

Plugin QGIS qui transforme une couche de votre projet en **dossier HTML autonome** : carte, chiffres clés,
filtres, graphiques et tableau. Le dossier s'ouvre par double-clic dans un navigateur, sans QGIS ni connexion.

🌐 **In English**: a QGIS plugin that turns a layer of your project into a standalone HTML dashboard. The
interface, the built-in help and the exported dashboards are in English when QGIS is not in French; this
documentation is in French.

> 🧪 **Version 1.1.3, expérimentale.** Elle fonctionne de bout en bout, mais n'a pas encore été relue
> ni éprouvée par d'autres utilisateurs. QGIS 3.44 LTR et 4.4.

📖 **Documentation** : <https://ignf-xavier.github.io/qgis_geodashboard/> · 👀
[Exemples en ligne](https://ignf-xavier.github.io/qgis_geodashboard/exemples-en-ligne)

## 🆕 Nouveau dans la 1.1.3

- **Filtrer la couche dans QGIS ne défait plus le dashboard**, même s'il ne reste qu'une seule région : les
  graphiques, les filtres et les rôles des champs restent.

## Dans la 1.1.2

- **Fermer le projet QGIS ne fait plus perdre un dashboard non enregistré** : la question revient tant qu'il
  n'est ni enregistré ni abandonné.
- Une table liée retirée est signalée aussitôt ; un total ne propose plus un identifiant à sommer ; l'éditeur
  agrandi le reste.

## Dans la 1.1.1

- **Champs calculés** par une expression QGIS, et **totaux d'une table liée** (1-N) : écoles par commune,
  logements par quartier.
- **L'éditeur ne bloque plus QGIS** : on corrige ses couches à côté, il le signale et relit.
- Un graphique n'est cliquable que si le clic sert ; un enregistrement interrompu n'abîme plus les fichiers.

## Dans la 1.1.0

- **Cliquer pour filtrer** : une barre, une part ou une ligne de tableau filtre la page, un second clic annule.
- **Messages clairs** et **journal** du plugin dans QGIS.
- **Rôles des champs** reconnus aussi en espagnol, portugais et allemand.
- **Impression** complète (carte entière, tableaux sur plusieurs pages) et fiabilité de l'éditeur.

Un dashboard enregistré par la 1.1.0 ne s'ouvre pas avec une version 1.0.x.

## Dans la 1.0.8

- **Chiffres avec évolution** : un chiffre peut se comparer à une période antérieure (« ▲ +4,7 % depuis 2014 »).
- **Fiche d'une entité ou d'un territoire** dans le dashboard exporté : ses chiffres à côté de ceux de
  l'ensemble, avec son rang, à imprimer.
- **Recherche par nom** sur la carte au-delà de 30 entités.
- **Champs à glisser sur l'aperçu** pour créer un chiffre, un graphique ou un filtre.
- **Génération en série** : un dashboard par département, région… et une page qui les liste.
- **Lisibilité** : carte mieux cadrée et visible pendant le défilement, texte d'accueil mis en forme dans
  l'éditeur, attente signalée.

La **1.0.9** corrige trois défauts : la reprise d'un dashboard dont un chiffre calcule sur un champ non
déclaré, « 1 ligne sur 1 », et le titre du bandeau qui était coupé.

Détail dans le [journal des modifications](CHANGELOG.md).

## ✨ Ce que fait le plugin

- **Un éditeur en quatre étapes** : les données, les champs et leur nettoyage, la composition (carte, chiffres
  clés, graphiques, mise en page sur une grille), l'export. Les choix sont conservés dans le projet.
- **Cartes** : choroplèthe, catégories, symboles proportionnels, diagrammes, points, anamorphoses, ou le style
  de la couche QGIS ; cartes à comparer côte à côte et couches superposées.
- **Quatorze types de graphiques**, du diagramme en barres au diagramme de Sankey.
- **Chiffres clés, graphiques, tableau et filtres** liés entre eux : un filtre, un territoire ou une sélection
  sur la carte met tout à jour.
- **Champs calculés** (expressions QGIS) et **totaux de tables liées** (1-N), sans modifier la couche.
- **Descriptions de données** facultatives : projet QGIS, SDMX, ISO 19110, Data Package.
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
- Testé surtout sous Windows. 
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
