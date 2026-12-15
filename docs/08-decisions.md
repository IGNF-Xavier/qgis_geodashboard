# I. Décisions structurantes à valider

| N° | Décision | Proposition | Alternative | Conséquence de l'alternative |
|---|---|---|---|---|
| D1 | Architecture | C : plugin indépendant, moteur autonome | A : étendre QGIS Dashboard | Constructeur visuel acquis, moteur d'export à refondre |
| D2 | Contact avec l'auteur de QGIS Dashboard | Ouvrir un ticket avant de coder | Ne pas le contacter | Risque de doublon |
| D3 | Variante de licence | GPL-3.0-or-later | GPL-3.0-only | Pas de passage à une version future |
| D4 | Bibliothèques web | Leaflet et ECharts | OpenLayers, MapLibre | Plus de capacités, plus de complexité |
| D5 | Format d'export | Dossier + ZIP, ouvert par double-clic | Serveur local obligatoire | Meilleurs gros volumes, usage moins simple |
| D6 | Fond de carte | Aucun dans le MVP | Tuiles en ligne en option | Plus lisible, mais ni hors ligne ni sans fuite d'emprise |
| D7 | Aperçu | Navigateur du système | Vue web dans QGIS | Dépend de QtWebKit / QtWebEngine |
| D8 | QGIS 4.4 | Installée sur ce poste (fait) | Tester en CI seulement | Pas d'essai manuel de l'interface |
| D9 | Forge et CI | À choisir (GitHub, GitLab) | Dépôt local | QGIS 4 non testé automatiquement |
| D10 | Nom et identifiant du plugin | `qgis_geodashboard_builder` (provisoire) | Autre nom | À fixer avant publication ; le guide du dépôt officiel sur « QGIS » dans les noms est **[À vérifier]** |
| D11 | Métadonnées obligatoires | Auteur, courriel et dépôt publics à fournir | | Nécessaires à `metadata.txt` |
| D12 | Calcul des bornes | QGIS sur valeurs non nulles | Implémentation Python propre | Tests sans QGIS possibles, mais écarts à maintenir par rapport à QGIS |

| D13 | Conception de la page | Canevas natif Qt sur une grille de 12 colonnes, commune à l'export (2026-12-10, voir `10-editeur-natif.md`) | Placement libre au pixel, ou vue web dans QGIS | Page figée à une largeur ; ou dépendance à QtWebKit / QtWebEngine |

**Bloquantes pour démarrer le jalon 0** : D1 et D5.
