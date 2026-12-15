# A. Audit des solutions existantes

> **Document d'origine (8 décembre 2026), conservé comme analyse préalable.** Les versions et constats sur les
> autres projets datent de cette lecture et n'ont pas été revérifiés. Côté choix, deux propositions n'ont pas été
> suivies : **ECharts** (les graphiques sont dessinés par le moteur du plugin) et l'usage de Processing, non
> réalisé. Voir [les décisions](08-decisions.md).

Méthode : lecture statique de clones superficiels (dernier commit seulement), sans
exécution des plugins. L'activité sur la durée n'est donc pas mesurée.

| Dépôt | Commit lu | Date | Version déclarée | QGIS déclaré |
|---|---|---|---|---|
| [isaacenage/QGIS-Plugins](https://github.com/isaacenage/QGIS-Plugins) (`plugins/qgis_dashboards`) | `7f752aa` | 2026-08-04 | 0.2 | 3.22 – 4.99 |
| [ghtmtt/DataPlotly](https://github.com/ghtmtt/DataPlotly) | `77fe781` | 2026-12-07 | 4.7.1 (changelog) | 3.40 – 4.99 |
| [qgis2web/qgis2web](https://github.com/qgis2web/qgis2web) | `c3f3def` | 2026-11-27 | 5.0.0 | 3.22 – 4.99 |

Une plage « jusqu'à 4.99 » est une déclaration de l'auteur. Aucun des trois n'a été
essayé sur QGIS 4 pour cet audit.

## 1. QGIS Dashboard

### Présent dans le code [Confirmé]

| Sujet | Constat |
|---|---|
| Taille | Environ 15 800 lignes Python, 32 fichiers de tests |
| Éléments | Indicateur, graphiques, liste, tableau croisé, carte, légende, filtres, texte, image, en-tête |
| Interactions | Bus central (`bus.py`), liaisons source → cible modifiables, filtres sous forme d'expressions QGIS |
| Dispositions | Plusieurs pages, tuiles, mise en page automatique |
| Sauvegarde | Dans le `.qgz` et en fichier `.qdash` (JSON) avec migration de format |
| Automatisation | Façade `scripting.py` : un dictionnaire décrit un dashboard complet |
| Export | Un seul `index.html` avec Leaflet 1.9.4 et un moteur JavaScript maison |
| Publication | « Publish to public » : envoi vers une galerie publique (Supabase), en ligne immédiatement |
| Dépendances | Aucun paquet Python tiers repéré dans les imports ; imports Qt via `qgis.PyQt` |
| Licence | `license=GPL-3.0` dans `metadata.txt` ; pas de mention « or later » dans les fichiers `.py` |

### Limites au regard de notre besoin [Confirmé]

- **Export en un seul fichier** : attributs et géométries sont intégrés au HTML.
  L'avertissement ne se déclenche qu'au-delà de 100 000 entités ou 50 Mo.
- **Aucune simplification des géométries** (coordonnées arrondies à 6 décimales).
- **Pas hors ligne** : la carte exportée charge des tuiles en ligne (couche XYZ du
  projet, sinon OpenStreetMap).
- **Pas de cartographie thématique dans l'export** : une couleur par couche, quel que
  soit le style QGIS. Dans QGIS, la légende, elle, reprend la symbologie.
- **Pas de moteur de classification ni de recommandation** repéré.
- **Internationalisation très faible** (4 appels de traduction).

### Risques [À vérifier]

- Projet attribué à un seul auteur ; capacité à accepter des contributions inconnue.
- La publication publique en un dialogue est un point de vigilance pour des données
  sensibles.
- Réactivité de l'interface : aucun usage de `QgsTask` repéré.

### Réutilisable

- **Idées** : bus d'événements avec liaisons explicites, façade « spécification →
  dashboard », avertissement de volume avant export, modules purs testables sans QGIS.
- **Code** : possible sous GPL-3, mais cela fige l'ensemble combiné en GPL-3 (la
  clause « or later » ne s'appliquerait pas à ces parties).

## 2. DataPlotly

**[Confirmé]**

- Environ 6 600 lignes hors tests. Types : barres, boîtes, contours, histogrammes 1D
  et 2D, secteurs, polaire, radar, nuage de points, ternaire, violon, ligne remplie.
- Lien avec QGIS : entités sélectionnées ou visibles seulement, reconstruction sur
  changement de sélection, élément de mise en page, algorithmes Processing.
- Rendu par Plotly dans une vue web Qt (QtWebKit, sinon QtWebEngine). Le dépôt embarque
  `plotly.js` et le code importe le paquet Python `plotly`.
- QGIS 4 annoncé depuis la version 4.5.0 (avril 2026). Maintenance active (versions
  d'octobre à décembre 2026).
- En-têtes « GPL version 2 or later ».

**Conclusion [Recommandation]** : ne pas en dépendre. Notre export a besoin d'un moteur
JavaScript côté navigateur, pas de graphiques produits côté Python.

## 3. qgis2web

**[Confirmé]**

- Export vers un **dossier** Leaflet ou OpenLayers ; chaque couche est écrite en
  `layers/<nom>.js` (GeoJSON chargé par balise `<script>`).
- Conversion des symbologies catégorisée, graduée et par règles
  (`leafletStyleScripts.py`).
- Reprojection par `QgsVectorFileWriter`, précision des coordonnées réglable.
- Version 5.0.0 : mise à jour locale, publication cloud, FTPS. Aperçu intégré par
  QtWebEngine avec serveur HTTP local (4.4.0).
- Environ 19 700 lignes. En-têtes « GPL version 2 or later » (un fichier en version 3).

**Conclusion [Recommandation]** : reprendre le principe du dossier avec données en
`.js`, qui fonctionne par double-clic. Ne pas dépendre du plugin : il n'offre pas de
dashboard et son générateur n'a pas été conçu comme une bibliothèque.

## 4. Composants QGIS

Rôles proposés, d'après la connaissance générale de l'API ; non réaudités ici, sauf
mention.

| Composant | Usage proposé | Moment |
|---|---|---|
| Expressions | Indicateurs calculés, évalués **à l'export** | MVP |
| Classification (`QgsClassificationMethod`) | Quantiles, intervalles égaux, Jenks, écart-type : présents en 3.44.16 **[Confirmé]** | MVP |
| Renderers gradués / catégorisés | Appliquer le template à une **copie** du style | MVP |
| Processing | Exporter un dashboard en traitement par lot | V1 |
| Thèmes de carte | Variantes d'affichage | V2 |
| Contrôleur temporel | Dashboard temporel | V2 |
| Mise en page | Rapport PDF | V2 |
| QGIS Server | Publication de données volumineuses | V3 |

## 5. Bibliothèques web

Licences lues sur les pages GitHub **[Confirmé]** ; versions courantes non relevées
**[À vérifier]**.

| Bibliothèque | Licence | Avis |
|---|---|---|
| [Leaflet](https://github.com/Leaflet/Leaflet) | BSD-2-Clause | Retenue pour le MVP : simple et légère |
| [OpenLayers](https://github.com/openlayers/openlayers) | BSD-2-Clause | Alternative si les projections locales deviennent nécessaires |
| [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) | BSD-3-Clause | À réévaluer pour les gros volumes (tuiles vectorielles) |
| [Apache ECharts](https://github.com/apache/echarts) | Apache-2.0 | Retenue pour les graphiques ; compatible GPL-3, pas GPL-2 |
| [plotly.js](https://github.com/plotly/plotly.js) | MIT | Écartée : poids attendu supérieur **[À vérifier]** |

Performances comparées **[Prototype]**.

## 6. Matrice de couverture

| Besoin | QGIS Dashboard | DataPlotly | qgis2web | Notre cible |
|---|---|---|---|---|
| Composition d'un dashboard | Oui | Non | Non | Template (MVP) |
| Filtres croisés | Oui | Partiel (sélection) | Non | Oui, limités |
| Profilage des variables | Non repéré | Non repéré | Non | Oui |
| Recommandation expliquée | Non repéré | Non | Non | Oui |
| Carte thématique exportée | Non | Non | Oui | Oui |
| Export HTML hors ligne | Non (tuiles) | Graphique seul | Selon options **[À vérifier]** | Oui |
| Export multi-fichiers | Non | Non | Oui | Oui |

« Non repéré » signifie que la lecture du code n'a rien montré, pas qu'une preuve
d'absence a été établie.
