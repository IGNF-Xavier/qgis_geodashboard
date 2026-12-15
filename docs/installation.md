---
title: Installation
---

# Installation

## Prérequis

- QGIS 3.44 LTR ou QGIS 4.4 (Windows en priorité ; Linux et macOS non essayés à la main).
- Un navigateur récent pour ouvrir le dashboard produit (aucune connexion nécessaire).

## Depuis le ZIP

1. Téléchargez `qgis_geodashboard_builder-<version>.zip` sur la page des
   [versions](https://github.com/IGNF-Xavier/qgis_geodashboard/releases).
2. Dans QGIS : **Extensions > Installer/Gérer les extensions > Installer depuis un ZIP**, choisissez le fichier.
3. Si le plugin n'apparaît pas : dans les paramètres du gestionnaire d'extensions, cochez
   « Afficher aussi les extensions expérimentales ».

Le menu **Extensions > GeoDashboard Builder** contient l'éditeur, l'aide et les entrées consacrées aux couches
statistiques (normaliser, proposer un dashboard, déposer des fichiers de profil, jeu d'exemple).

## Depuis le code

```powershell
git clone https://github.com/IGNF-Xavier/qgis_geodashboard.git
cd qgis_geodashboard
python tools/package.py
```

Le ZIP est écrit dans `dist/`.

## Mise à jour et désinstallation

Réinstallez le ZIP d'une version plus récente par le même chemin. Vos profils, curations et traductions sont
dans `<profil QGIS>/geodashboard/` et ne sont pas touchés. Pour désinstaller, utilisez le gestionnaire d'extensions.
