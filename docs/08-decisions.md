# I. Décisions

> **État au 15 décembre 2026 (version 0.20.1).** Les décisions proposées au départ sont indiquées telles
> qu'elles ont finalement été prises.

| N° | Sujet | Décision appliquée | Écart avec la proposition initiale |
|---|---|---|---|
| D1 | Architecture | Plugin indépendant, moteur autonome | Aucun |
| D2 | Contact avec l'auteur de QGIS Dashboard | Aucune démarche engagée dans ce projet | Le ticket proposé n'a pas été ouvert |
| D3 | Licence | GPL-3.0-or-later | Aucun |
| D4 | Bibliothèques web | **Leaflet seul** ; graphiques dessinés en SVG par le moteur du plugin | ECharts n'a pas été retenu |
| D5 | Format d'export | Dossier et ZIP, ouverts par double-clic | Aucun |
| D6 | Fond de carte | Aucun | Aucun |
| D7 | Aperçu | Navigateur du système ; pas de vue web dans QGIS | Aucun |
| D8 | QGIS 4.4 | Suite complète lancée sur 3.44 et 4.4 sur le poste de développement | Aucun |
| D9 | Forge et CI | GitHub ; à chaque étiquette `v*` : tests sans QGIS, ZIP, pré-version ; site GitHub Pages | La matrice Docker QGIS n'est pas en place |
| D10 | Nom | « QGIS GeoDashboard Builder », identifiant `qgis_geodashboard_builder` | Non soumis au dépôt officiel |
| D11 | Métadonnées | Auteur, courriel, dépôt et site renseignés | Aucun |
| D12 | Calcul des bornes | QGIS, sur les valeurs non nulles | Aucun |
| D13 | Conception de la page | Canevas natif Qt, grille de 12 colonnes commune à l'export ([détail](10-editeur-natif.md)) | Ajoutée le 10 décembre |

## Décisions prises en cours de route

| N° | Sujet | Décision |
|---|---|---|
| D14 | Onglets et filtres | Un dashboard est une page web : onglets libres, filtres posés dans un onglet et liés aux graphiques et cartes choisis |
| D15 | Données sans carte | Une table sans géométrie donne un dashboard sans carte ; des tables complémentaires se joignent à la couche |
| D16 | Modèles de données | Moteur générique intégré au plugin, piloté par des fichiers ; seul un profil **fictif** est livré. Remplace l'idée d'extensions séparées |
| D17 | Textes et langue | La proposition ne traduit pas seule : l'utilisateur remplit un tableau de traductions et une curation |
| D18 | Versions | Versions 0.x, expérimentales, publiées en pré-version |
