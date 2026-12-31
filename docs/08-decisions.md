# Décisions

> **État au 31 décembre 2026 (version 1.1.2).** Les décisions proposées au départ sont indiquées telles qu'elles
> ont finalement été prises.

| N° | Sujet | Décision appliquée | Écart avec la proposition initiale |
|---|---|---|---|
| D1 | Architecture | Plugin indépendant, moteur autonome | Aucun |
| D2 | Contact avec l'auteur de QGIS Dashboard | Aucune démarche engagée dans ce projet | Le ticket proposé n'a pas été ouvert |
| D3 | Licence | GPL-3.0-or-later | Aucun |
| D4 | Bibliothèques web | **Leaflet seul** ; graphiques dessinés en SVG par le moteur du plugin | ECharts n'a pas été retenu |
| D5 | Format d'export | Dossier et ZIP, ouverts par double-clic ; chaque export emporte son moteur | Aucun |
| D6 | Fond de carte | Aucun | Aucun |
| D7 | Aperçu | Navigateur du système ; pas de vue web dans QGIS | Aucun |
| D8 | QGIS 4.4 | Suite complète lancée sur 3.44 et 4.4 sur le poste de développement | Aucun |
| D9 | Forge et CI | GitHub ; à chaque étiquette `v*` : tests sans QGIS, ZIP, pré-version ; site GitHub Pages | La matrice Docker QGIS n'est pas en place |
| D10 | Nom | « QGIS GeoDashboard Builder », identifiant `qgis_geodashboard_builder` | Non soumis au dépôt officiel |
| D11 | Métadonnées | Auteur, courriel, dépôt et site renseignés | Aucun |
| D12 | Calcul des bornes | QGIS, sur les valeurs non nulles | Aucun |
| D13 | Conception de la page | Canevas natif Qt, grille de 12 colonnes commune à l'export | Ajoutée en cours de route |

## Décisions prises en cours de route

| N° | Sujet | Décision |
|---|---|---|
| D14 | Onglets et filtres | Un dashboard est une page web : onglets libres, filtres posés dans un onglet et liés aux graphiques et cartes choisis |
| D15 | Données sans carte | Une table sans géométrie donne un dashboard sans carte ; des tables complémentaires se joignent à la couche |
| D16 | Modèles de données | Moteur générique intégré au plugin, piloté par des fichiers ; seul un profil **fictif** est livré. Remplace l'idée d'extensions séparées |
| D17 | Textes et langue | La proposition ne traduit pas seule : l'utilisateur remplit un tableau de traductions et une curation |
| D18 | Parcours | Une seule entrée de menu, un accueil ; éditeur avec la structure à gauche, l'aperçu au centre, les réglages de l'élément choisi à droite |
| D19 | Niveaux géographiques | Une couche par niveau, la plus fine porte les valeurs ; rattachement par code ou par géométrie ; sommes et rapports exacts, valeurs non additives déclarées |
| D20 | Navigation dans le dashboard | La molette fait défiler la page (zoom avec Ctrl) ; les exports d'une tuile sont réunis dans un menu |
| D21 | Accessibilité | Les points mesurables du RGAA sont traités et testés ; aucune conformité n'est revendiquée |
| D22 | Versions | Versions expérimentales, publiées en pré-version |
| D23 | Descriptions de données | Facultatives : SDMX, ISO 19110, projet QGIS, Data Package, dans cet ordre de priorité ; elles proposent, les réglages à la main l'emportent |
| D24 | Langues | Français (langue source) et anglais, choisis d'après QGIS ou à l'accueil ; catalogues JSON ; les noms de champs et les textes des données ne sont pas traduits ; le site de documentation reste en français |
| D25 | Clic sur les graphiques | Cliquer une valeur filtre l'onglet comme la liste du même champ ; le graphique cliqué garde toutes ses catégories ; réglable par graphique |
| D26 | Valeurs absentes | Un texte vide est une valeur absente ; un champ sans aucune valeur ne donne pas de filtre |
| D27 | Rôle non confirmé | L'aperçu reste entier mais la variable n'est pas dessinée tant que son rôle n'est pas confirmé ; l'export attend |
| D28 | Format de fichier | Version 2 quand un réglage change de sens, avec migration ; un fichier plus récent est refusé |
| D29 | Champs calculés | Expressions QGIS et totaux de tables liées, sans langage propre ; évalués dans le fil principal ; la couche n'est pas modifiée |
| D30 | Éditeur | Fenêtre à part, non bloquante ; une seule ; à la fermeture du projet elle propose d'enregistrer puis se ferme |
| D31 | Écriture des fichiers | À côté puis mis en place (`os.replace`) : jamais un fichier à moitié écrit |
