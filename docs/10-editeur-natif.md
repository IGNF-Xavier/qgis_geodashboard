# Éditeur natif de mise en page

Réponse aux consignes « éditeur visuel natif, sans moteur web embarqué » (décembre 2026) : audit,
choix retenus, première tranche réalisée, écarts connus.

## 1. Audit de l'existant face aux consignes

| Consigne | Existant avant cette tranche | Suite donnée |
|---|---|---|
| Pas de moteur web dans QGIS | Aucun : l'aperçu ouvre le navigateur du système (D7). L'aperçu intégré QtWebKit / QtWebEngine était prévu au plan. | **Abandonné** : remplacé par le canevas natif. |
| Modèle de document indépendant du rendu, versionné, validé | Format 1 (`core/config.py`) : pages, composants, sources, interactions, validation, migrations. | **Conservé**, étendu sans changer de version : `pages[].frames`. |
| Deux moteurs, calculs mutualisés | Calculs Python de référence (`core/indicators.py`, `core/charts.py`), répétés en JavaScript pour le navigateur. | Le canevas natif réutilise ces calculs et les couleurs de l'export (`map_block`). |
| Positions indépendantes de l'écran | Tuiles en colonnes fixes, sans position enregistrée. | **Grille de 12 colonnes**, lignes de 40 unités (`core/layout.py`), commune aux deux moteurs. |
| Déplacer, redimensionner, annuler | Absent. | Fait : souris, poignée, flèches, Maj + flèches, Annuler / Rétablir. |
| Modes édition / consultation | Absent. | Fait, sans reconstruire les tuiles. |
| Interactions coordonnées | Dans la page HTML : filtres, sélection carte → chiffres, graphiques, tableau, tables jointes. | Dans le canevas : mêmes filtres (règles communes, `core/filters.py`) et sélection d'une entité, suivis par chiffres, graphiques (tables jointes comprises), tableau et carte. |
| Modèles de données comme profils | Profils JSON (`profiles/`), adaptateurs (`adapters/`), modèles réutilisables (`core/reuse.py`). | Inchangé. |
| QGIS 3 et 4 | 3.44 LTR et 4.4 installées, suites lancées sur les deux. | Idem pour le canevas (Qt 5 et Qt 6). |

## 2. Choix retenus et adaptations

- **Une grille plutôt qu'un placement libre au pixel.** La page HTML doit rester lisible sur des écrans
  de largeurs différentes : les colonnes y sont proportionnelles, la hauteur des lignes fixe ; sur
  un écran étroit (< 760 px) les tuiles s'empilent dans l'ordre de lecture. Un placement libre en
  pixels aurait donné une page figée à une seule largeur. La grille donne aussi le magnétisme et
  l'alignement sans outils dédiés.
- **Tuiles dessinées à la main dans une `QGraphicsScene`**, sans `QGraphicsProxyWidget` ni
  `QgsMapCanvas` embarqué. La carte du canevas est dessinée avec les couleurs de l'export (mêmes
  classes, même palette, Web Mercator comme Leaflet) : ce que l'on voit est ce qui sera exporté.
  Un `QgsMapCanvas` aurait montré le style QGIS de la couche, différent de la carte exportée, et
  posait le risque signalé (intégration dans une scène, plusieurs cartes simultanées).
- **Intégré à l'éditeur existant** : nouvelle section « Mise en page » entre Graphiques et Export.
  Les propriétés des composants restent dans leurs sections (Carte, Cartes d'indicateurs,
  Graphiques, Champs). Pas de réécriture ; aucune fonction existante retirée.
- **Leaflet conservé** pour la carte HTML (décision D4) : OpenLayers n'apporterait rien tant
  que l'export est autonome et sans services distants.
- **Écartés pour l'instant** (rien de commencé) : export connecté (services distants, CORS,
  authentification), bibliothèque de nouveaux types de graphiques (courbes, camembert, nuage…),
  composants de présentation (texte, image, logo, séparateur), formats de page d'impression,
  groupement. Le verrouillage, les tuiles titre / texte / image (`core/decor.py`) et la sélection multiple, le déplacement groupé, l'alignement et la
  répartition ont été ajoutés ensuite (`core/layout.align`, `core/layout.shift`).

## 3. Organisation

| Module | Rôle |
|---|---|
| `core/model.py` | `Frame(x, y, w, h)` ; `Page.frames` |
| `core/layout.py` | Grille, disposition par défaut, cadres effectifs, contrôle, chevauchements |
| `core/filters.py` | Filtres : liste ou intervalle, lignes retenues, effectifs (règles de `web/app.js`) |
| `core/present.py` | Couleur et rayon d'une entité, format des nombres, lignes d'une table jointe |
| `core/config.py` | Validation et (dé)sérialisation de `pages[].frames` |
| `exporters/manifest.py` | Le descripteur exporté porte toujours `pages[].frames` et `grid` |
| `web/app.js`, `web/style.css` | Grille CSS : chaque tuile placée d'après son cadre |
| `qgis_io/layer_reader.py` | `ReadShapesTask` : géométries en Web Mercator, en arrière-plan |
| `ui/layout_canvas.py` | Canevas : tuiles, poignées, annuler / rétablir, modes, sélection |
| `ui/wizard_dialog.py` | Section « Mise en page », enregistrement des cadres |

Format : `pages[].frames` est facultatif (`{"map": {"x": 0, "y": 0, "w": 8, "h": 12}}`). Sans
cadre, la disposition par défaut s'applique ; un composant ajouté après coup se place sous les
autres. Les anciennes configurations restent valides.

## 4. Différences entre le canevas et la page HTML

- Largeur : le canevas a une largeur de référence de 1 200 unités ; la page HTML occupe la fenêtre.
  Les proportions des colonnes sont les mêmes, pas la largeur en pixels.
- Polices et graphiques : dessinés par Qt d'un côté, par le navigateur de l'autre ; libellés et
  barres peuvent différer de quelques pixels.
- Carte : pas de fond de carte des deux côtés ; les contours exportés sont simplifiés, pas ceux du
  canevas ; la légende du canevas est dessinée dans la tuile.
- Écran étroit : seule la page HTML empile les tuiles.
- Consultation : les filtres sont des listes et des champs « de… à… » natifs, pas des curseurs ;
  la carte garde son emprise quand un filtre écarte des entités (comme la page).

## 5. Tests et limites

Tests : `tests/unit/test_layout.py` (grille, défauts, validation, reprise) ; dans
`tests/integration/test_wizard_ui.py`, tuiles dessinées, déplacement avec annuler / rétablir,
consultation avec sélection, enregistrement, reprise et export des cadres. Passés sur QGIS 3.44.16
et 4.4.0 ; captures du canevas vérifiées sur les deux. Contrôle Edge des exports : disposition sur
la grille.

Non vérifié : manipulation à la souris par une personne dans QGIS ; écran étroit ; couche de
plusieurs dizaines de milliers d'entités dans le canevas (dessin mis en cache, mais non mesuré).
