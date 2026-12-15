# 🗺️ QGIS GeoDashboard Builder

Plugin QGIS qui transforme une couche de votre projet en **dossier HTML autonome** : carte, chiffres clés,
filtres, graphiques et tableau. Le dossier s'ouvre par double-clic dans un navigateur, sans QGIS ni connexion.

> 🧪 **Version de test (0.20), expérimentale.** Elle fonctionne de bout en bout, mais n'a pas encore été relue
> ni éprouvée par d'autres utilisateurs. QGIS 3.44 LTR et 4.4.

📖 **Documentation** : <https://ignf-xavier.github.io/qgis_geodashboard/>

## ✨ Ce que fait le plugin

- 🧭 **Un éditeur en sept sections** : données, champs et nettoyage, carte, chiffres clés, graphiques, mise en
  page sur une grille, export. Les choix sont conservés dans le projet.
- 🗺️ **Cartes** : choroplèthe, symboles proportionnels ou catégories, avec classes calculées par QGIS et
  reproduites à l'identique dans la page.
- 📊 **Chiffres clés, graphiques, tableau et filtres** liés entre eux : un filtre ou une sélection sur la carte
  met tout à jour.
- 🔗 **Tables complémentaires** jointes à la couche, et **modèles réutilisables** pour d'autres données de même
  structure.
- 📦 **Export hors ligne** : un dossier, vérifié après écriture (fichiers, champs, absence d'appel réseau).
- 🧩 **Couches statistiques décrites par des fichiers** : un *profil* JSON dit comment lire vos tables, une
  *curation* règle titres, onglets et graphiques, un CSV traduit les libellés. Le plugin peut alors **proposer
  un dashboard complet** (voir ci-dessous).

## 📥 Installation

1. Téléchargez le ZIP de la [dernière version](https://github.com/IGNF-Xavier/qgis_geodashboard/releases).
2. Dans QGIS : **Extensions > Installer/Gérer les extensions > Installer depuis un ZIP**.
3. Si le plugin n'apparaît pas, cochez l'affichage des extensions expérimentales.

## 🚀 Prise en main

- **Éditeur** : menu **Extensions > GeoDashboard Builder**, choisissez une couche et suivez les sections.
  L'aide intégrée s'ouvre avec la touche F1.
- **Tutoriel** : [premier dashboard en 20 minutes](https://ignf-xavier.github.io/qgis_geodashboard/tutoriel-premier-dashboard)
  avec une couche fournie, puis [tables statistiques, profil et curation](https://ignf-xavier.github.io/qgis_geodashboard/tutoriel-tables-statistiques).
- **Essai rapide** : *Copier le jeu d'exemple (données fictives)…* crée un dossier avec des couches, un profil,
  une curation et des traductions. Pas à pas : [Jeu d'exemple](https://ignf-xavier.github.io/qgis_geodashboard/exemple).

## 🧩 Vos propres tables statistiques

Pour des tables dont les champs sont numérotés (libellé, valeur, pourcentage, source) ou en colonnes :

| Fichier | Rôle |
|---|---|
| `profiles/<modèle>.json` | décrit la structure des champs, les codes de valeur manquante, les règles de thèmes |
| `curation.json` | titres, onglets, graphiques, cartes d'indicateurs, choix de la carte |
| `curation_libelles.csv` | traductions des libellés (`texte d'origine ; traduction`) |

Le menu offre **Déposer des fichiers…** (reconnaissance, validation et copie au bon endroit, sans redémarrer
QGIS) et **Copier le profil d'exemple…**. Format détaillé : [Profils, curation et traductions](docs/profils.md).

## ⚠️ Limites

- Un seul territoire de référence par dashboard (couche de polygones ou de points) ; pas de lignes, de rasters,
  d'export PDF (l'impression du navigateur sert à cela) ni de publication en ligne intégrée.
- Pas de fond de carte (le dossier est autonome).
- Testé surtout sous Windows. Le ZIP a été chargé dans QGIS 3.44 et les entrées du menu essayées ; la boîte de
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
