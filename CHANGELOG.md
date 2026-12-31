# Journal des modifications

## 1.1.3 — version expérimentale

### Corrections

- Un filtre de couche qui ne laisse qu'une valeur (une seule région) ne vide plus l'aperçu et ne bloque plus
  l'export : les graphiques et les filtres déjà en place restent.
- Relire les données, ou reprendre un dashboard, ne change plus le rôle d'un champ parce que les valeurs lues
  sont moins nombreuses.

## 1.1.2 — version expérimentale

### Corrections

- Fermeture du projet : un choix de dossier annulé ou un enregistrement refusé ne ferme plus l'éditeur sur un
  travail perdu, la question est reposée ; le dossier de travail s'enregistre même si une table liée a été
  retirée.
- Retirer la table d'un total l'annonce tout de suite, et plus seulement à l'export.
- Un éditeur agrandi puis réduit revient agrandi.
- Le total d'une table liée ne propose plus un identifiant ou un code à sommer.
- Retirer une couche n'efface plus le bandeau « Les données ont changé ».

## 1.1.1 — version expérimentale

### Nouveautés

- **Champs calculés** par une expression QGIS, utilisables comme les autres champs ; la couche n'est pas
  modifiée, seule la définition est enregistrée.
- **Totaux d'une table liée (1-N)** : nombre, somme, moyenne, minimum, maximum ; relations du projet
  préremplies ; la table suit dans le dossier de travail.
- **Éditeur non bloquant** : fenêtre à part, qui suit les couches ajoutées, retirées ou modifiées, demande avant
  que le projet se ferme ou que QGIS soit quitté, et propose de relire des données changées.

### Corrections

- Un graphique n'est cliquable que si le clic change autre chose dans son onglet.
- Les fichiers sont écrits à côté puis mis en place : une interruption laisse l'ancien entier.

## 1.1.0 — version expérimentale

Format de fichier 2 : les dashboards 1.0.x sont repris ; les versions 1.0.x refusent ceux de la 1.1.0.

### Nouveautés

- **Cliquer pour filtrer** dans le dashboard : une barre, une part, un point, une boîte ou une ligne de tableau.
  Un second clic annule, le clavier fonctionne aussi, et un graphique peut être laissé non cliquable.
- **Filtre ajouté en haut** de l'onglet ; sa liste s'ouvre vers le haut quand la place manque.
- **Messages** qui disent quoi faire, et **journal** dans le panneau « Messages » de QGIS (sans valeur de vos
  données ni chemin de dossier).
- **Rôles des champs** proposés aussi d'après des noms espagnols, portugais et allemands, et d'après l'alias.
- **Impression** : la carte est entière et les tableaux sortent sur autant de pages qu'il faut.

### Changements de comportement

- Un texte vide compte comme une valeur absente ; un champ sans aucune valeur ne donne pas de filtre.
- Une variable au rôle non confirmé n'est pas dessinée sur la carte de l'aperçu : confirmez son rôle.

### Corrections de fiabilité

- Fermer l'éditeur avec des réglages non enregistrés pose la question.
- Reprendre un dashboard ne l'applique jamais à une autre couche ; couche illisible et réglages inconnus sont
  annoncés.
- L'export refuse ce que l'aperçu ne peut pas dessiner ; les jointures sont les mêmes dans les deux.
- Des valeurs nommées « constructor » ou « __proto__ » ne bloquent plus la page ; symboles et valeurs ne
  sortent plus des tuiles ; un dossier exporté incomplet est signalé.
- Éditeur cadré sur les petits écrans, noms de champs accentués reconnus, aperçu plus rapide.

## 1.0.9 — version expérimentale

- Reprise d'un dashboard : un champ numérique qu'un chiffre enregistré calcule déjà n'est plus signalé « absent ou non numérique ».
- « 1 ligne sur 1 » (et non « 1 lignes sur 1 ») dans le dashboard et l'aperçu.
- Bandeau Projet : un long titre se termine par « … » au lieu d'être coupé, et la place suit la police.

## 1.0.8 — version expérimentale

- **Chiffres avec évolution** : « Comparer à » une période antérieure (« ▲ +4,7 % depuis 2014 », en points pour
  un taux), proposé d'office quand deux champs ne diffèrent que par l'année.
- **Fiche d'une entité ou d'un territoire** dans le dashboard exporté : ses chiffres comparés à l'ensemble, rang
  et part du total, imprimable ; avec des niveaux géographiques, pour la région, le département… choisi.
- **Recherche par nom** sur la carte au-delà de 30 entités.
- **Champs à glisser sur l'aperçu** pour créer un chiffre, un graphique ou un filtre (Entrée au clavier).
- **Génération en série** : un dashboard par département, région… et une page qui les liste.
- Dashboard : la carte remplit sa tuile (zoom par dixièmes) et reste visible pendant le défilement ; textes à la
  hauteur de leur contenu ; une source commune écrite une fois par onglet, sans les « _ » du nom de couche.
- Éditeur : texte mis en forme visible dans l'aperçu (et non ses `##` et `**`), attente signalée pendant les
  lectures, en-têtes du tableau des champs et noms des éléments entiers.
- Correction : l'axe d'un histogramme d'effectifs ne répète plus « 0 » et « 1 ».
- Correction : ouvrir « Essayer : communes fictives » après les statistiques fictives ne garde plus rien du
  dashboard précédent (chiffres, graphiques, texte d'accueil), qui laissait un aperçu vide.

## 1.0.7 — version expérimentale

- **Anglais** : l'interface, l'aide intégrée, les messages et les dashboards exportés sont en anglais quand QGIS
  n'est pas en français ; la liste « Langue » de l'accueil impose l'une ou l'autre (effet au redémarrage de
  QGIS). La documentation en ligne reste en français.
- Accessibilité : bouton « Motifs » (motifs et contours en plus de la couleur) et listes « Lire l'infobulle »
  pour les couches superposées et les niveaux géographiques.
- Correction : les boutons d'une carte à comparer ne s'étirent plus quand son titre passe à la ligne.
- Correction : « Essayer : statistiques fictives » et la reprise d'un dashboard à plusieurs tables
  n'affichaient ni la structure ni l'aperçu ; ils sont dessinés une fois les tables lues.

## 1.0.6 — version expérimentale

- Description des données, facultative : projet QGIS (alias, listes de valeurs, domaines, relations et
  jointures), structure SDMX, catalogue ISO 19110, Data Package. Libellés, unités, codes traduits, valeurs
  manquantes, rôles, tables liées et rattachements de niveaux sont proposés d'après elle.
- Correction : retirer la couche pendant que l'assistant est ouvert ne provoque plus d'erreur dans l'aperçu.

## 1.0.5 — version expérimentale

- Cartes à comparer : une carte classée seule ne reprend plus les deux couleurs opposées de la carte principale
  pour des nombres ou des parts ; réglage « Couleurs » pour les imposer.
- Flux : la matrice écrit « Total » (et non « Total des flux ») ; aucun total pour des pourcentages ou des taux.
- Accessibilité (points mesurables du RGAA) : lecture et clavier dans l'ordre de l'écran, lien « Aller au
  contenu », tableaux et graphiques nommés, valeurs des courbes plus contrastées, zoom nommé en français, pas
  de débordement à 320 px. Ce n'est pas un audit de conformité (voir « Accessibilité » dans la documentation).
- Carte : une liste « Toutes les entités » permet de choisir une entité au clavier, comme un clic.
- Exports : un bouton « ⋯ » par tuile ouvre le menu (CSV, SVG, PNG), à la place d'un bouton par format.
- Molette : elle fait défiler la page, même au-dessus d'une carte ; le zoom se fait avec Ctrl (⌘) + molette,
  à la molette seule quand la carte est agrandie, ou avec les boutons + et −.

## 1.0.4 — version expérimentale

- Niveaux géographiques : assistant en quatre écrans (couches, rattachements proposés et comptés, valeurs à
  ne pas additionner, vérification) ; rattachement possible d'après la géométrie, sans champ parent, ou d'après
  un code porté par la couche la plus fine (une table de communes qui cite aussi la région).
- Dashboard à niveaux : une liste par niveau en cascade (région, département, commune…), jusqu'à une seule
  commune ; les listes des filtres affichent au plus 1 000 valeurs à la fois.
- macOS et Python 3.9 : la lecture des données échouait avec « zip() takes no keyword arguments » ; l'export
  aurait échoué de même. Python 3.9 est désormais la version minimale, avec un contrôle automatique.
- Pyramides : les barres partent de la même origine et ont la même échelle des deux côtés, quelles que soient
  les longueurs des libellés et des valeurs.
- Éditeur réorganisé : à gauche la structure (onglets puis éléments) avec le seul bouton « Ajouter », au
  centre l'aperçu sur toute la largeur, à droite les réglages du seul élément choisi. Ajout sans boîte de
  dialogue, avec des choix par défaut sans identifiant technique.
- Logo et nom de marque dans l'en-tête du dashboard.
- Sources citées sans doublon avec les couches concernées ; nom du territoire à la place du champ technique
  « Entite » ; tableau avec recherche et pages ; légende repliable, qui ne couvre plus le territoire.
- Unités et années saisies par champ ou par chiffre ; totaux et sous-totaux signalés dans les graphiques.
- Rapport de qualité des données, exportable en HTML et CSV.
- Couches superposées à la carte (camps, sites).
- Niveaux géographiques emboîtés : descente et remontée (pays, région, département, commune…), fil d'Ariane,
  sommes et rapports exacts.
- Graphiques proposés d'après les données : flux (Sankey), pyramide, camembert pour les parts d'un tout,
  courbe pour les années, sinon barres. Liste « Lignes tracées » pour écarter des valeurs.
- Les axes des graphiques portent les libellés saisis ; une colonne d'années d'une table complémentaire reste
  utilisable comme axe.
- Tutoriels, captures et exemples en ligne refaits avec cette version.
- Dashboard : les listes de territoire ne figurent que dans les onglets qu'elles changent ; les cartes à
  comparer suivent le territoire et le niveau affiché ; les légendes comptent ce qui est montré, sans classe
  vide de largeur nulle, et signalent une échelle commune (proposée seulement entre variables comparables).
- La hauteur des graphiques et des tableaux s'adapte à leur contenu ; libellés longs sur plusieurs lignes
  (barres, Sankey) ; valeurs écrites sur les courbes ; camembert sans pourcentage répété.

## 1.0.3 — version expérimentale

- Dashboard proposé à partir de couches statistiques : carte à gauche et graphiques à côté, hauteur des
  graphiques ajustée à leur contenu, deux colonnes sans trou, repères nationaux sans doublon et rattachés à
  leur thème, plus de tableau brut au bas des onglets.
- Barres à une série sur plus de 20 catégories : triées, limitées aux 15 premières.

## 1.0.2 — version expérimentale

- Filtres et graphiques acceptent jusqu'à 1 000 valeurs distinctes (noms de communes, codes) : la liste d'un
  filtre a un champ de recherche.
- Export : les contours sont de nouveau simplifiés quand des entités sont en plusieurs morceaux (îles) ; le
  dashboard est nettement plus léger.

## 1.0.1 — version expérimentale

- Écran d'accueil refait : bandeau, cartes illustrées, reprise et profils côte à côte.
- La fenêtre tient sur un écran de 1366 pixels de large : bandeau resserré (« Aperçu »), aide repliée au départ sur les écrans étroits.
- La fenêtre s'agrandit en plein écran (bouton dédié) et retrouve sa taille à la réouverture.

## 1.0.0 — version expérimentale

- Une seule entrée de menu : la fenêtre s'ouvre sur un accueil qui mène à tous les parcours (couche, couches
  statistiques, exemples fictifs, reprise, profils).
- Écran de travail : aperçu au centre, palette « Ajouter » à gauche, réglages de l'élément choisi à droite ;
  représentations en vignettes, réglages fins repliés, confirmation d'un rôle en un clic.
- « Réexporter » : le nouvel export remplace le précédent, seulement si le dossier ne contient que lui.
- Profils nommés : liste, import, export, duplication, suppression ; choix et enregistrement pendant la
  construction. Ils remplacent la bibliothèque de modèles (ses modèles restent listés).
- Formulaire de création des règles de lecture à partir d'une couche.
- Les communes fictives du tutoriel sont livrées avec l'extension.
- Légende en cercles emboîtés pour les symboles proportionnels, les cercles colorés et les camemberts.
- Option « Compensation de Flannery » (`map.flannery`) pour les symboles proportionnels et les cercles colorés.
- Export SVG d'une carte : la légende est complète. Les symboles proportionnels n'en avaient aucune (deux
  cercles témoins ajoutés) et les notes des autres cartes manquaient.
- Dashboard exporté : sous un filtre, les graphiques et tableaux rétrécissent à la hauteur de leur contenu et la suite remonte.
- Jusqu'à 200 chiffres et 120 cartes ; pages longues acceptées ; l'ordre des onglets est conservé à la réouverture.
- Les titres automatiques, l'aperçu et le résumé des sections affichent les libellés saisis au lieu des noms de champs.

## 0.21.0 — version de test

- Deux représentations de plus : barres empilées sur la carte et diagramme texte.
- Anamorphoses : cercles de Dorling et anamorphose contiguë (surface selon une variable, couleur selon une
  seconde), calculées à l'export.
- Cartes à symboles par variable : un champ non numérique est désormais refusé avec un message.
- « Diagrammes de la couche QGIS » : reprend le camembert, l'histogramme, les barres empilées ou le diagramme
  texte réglés dans la couche (champs, couleurs, taille), relus à chaque export. Format : `map.seriesColors`,
  `map.symbolSize`, `map.fromLayer` (facultatifs).

## 0.20.2 — version de test

- Aide intégrée et documentation : limites et plafonds corrigés (60 graphiques, 24 cartes de chiffres ; seuils
  saisis à la main, reprise d'un dashboard et données temporelles sont disponibles).
- Profil d'exemple : la note de diffusion indique que les données sont inventées.
- Documentation : pages de conception remises à jour, menu latéral, exemples en ligne.

## 0.20.1 — version de test

- Chaque section de l'éditeur défile quand elle est plus haute que l'écran, au lieu d'agrandir la fenêtre.
- Documentation : deux tutoriels illustrés (couche fournie, jeu d'exemple), référence de l'éditeur, usage du
  dashboard exporté ; `tools/make_tutorial_data.py` fabrique la couche du tutoriel.

## 0.20.0 — version de test
- Dépôt guidé des fichiers de profil, de curation et de traductions : menu « Déposer des fichiers… »
  (reconnaissance par le contenu, validation, copie au bon endroit, sauvegarde `.bak`, profils pris en compte
  sans redémarrer QGIS), « Copier le jeu d'exemple (données fictives)… » (couches, profil, curation et
  traductions d'un pays imaginaire, `tools/make_example.py`), « Copier le profil d'exemple… » et « Ouvrir le dossier des profils et curations ».

- Les entrées « statistiques » prennent les couches reconnues de la sélection, ou de tout le projet si aucune
  n'est reconnue dans la sélection (une couche sélectionnée par hasard ne bloque plus la proposition).

## 0.19.0 — version de test (non publiée)

- Modèles de données décrits par des fichiers : les profils (JSON), la curation par pays et la table de
  traductions, sont intégrés au plugin. Un profil d'exemple (champs
  fictifs) est livré ; tout modèle propre à une organisation se dépose dans
  `<profil QGIS>/geodashboard/profiles/` (voir `docs/profils.md`) et n'est jamais dans le plugin.
- Menu « Normaliser des couches statistiques… » et « Proposer un dashboard à partir de couches
  statistiques… » : lecture d'emplacements numérotés ou de colonnes, onglets par thème, comparaison d'années,
  cartes d'indicateurs et traductions par curation.

## 0.18.0 — version de test (non publiée)

- Libellés des champs : l'étape « Champs et nettoyage » affiche l'alias que la couche donne à chaque champ et
  permet de saisir un libellé (en français, par exemple). Il remplace le nom du champ dans l'éditeur, le titre
  et la légende de la carte, les cartes d'indicateurs proposées, les graphiques, les filtres et les en-têtes
  des tableaux de l'export, y compris dans le CSV. Il est enregistré avec le dashboard (clé facultative
  `label` de `fields`) et retrouvé à la reprise ; une configuration sans libellé reste valide.

## 0.17.1 — version de test (non publiée)

- Aide : poignée verticale « Aide » sur le bord droit de l'éditeur pour déplier ou replier le volet d'un clic ;
  le volet est ouvert par défaut la première fois.
- Application d'un modèle : les graphiques restants gardent leur onglet et leur cadre (ils étaient renumérotés
  quand d'autres disparaissaient, donc parfois placés dans le mauvais onglet) ; un onglet que le modèle laisse
  vide est retiré et signalé dans le rapport.

## 0.17.0 — version de test (non publiée)

- Aide intégrée : volet « Aide » à droite de l'éditeur (touche F1), qui affiche le chapitre du guide de la
  section ouverte, avec sommaire et recherche ; entrée « Aide de GeoDashboard Builder » dans le menu du plugin.
  Le guide est livré avec le plugin (`help/guide.md`) et mis à jour.
- Catalogue d'indicateurs : cartes toutes prêtes proposées d'après les champs (totaux, moyennes, médianes,
  extrêmes, densités, parts, évolutions entre deux années) et catalogue personnel (`catalogue.json` du profil).
- Bibliothèque de modèles : enregistrer un dashboard comme modèle nommé et décrit, parcourir, appliquer et
  supprimer ; dossier modifiable pour un partage d'équipe.

## 0.16.0 — version de test (non publiée)

- Graphiques redessinés à la taille réelle de leur tuile : « Agrandir » les refait en grand, les textes restent lisibles.
- Échelles graduées (1, 2, 5 × 10ⁿ) sur le nuage de points, l'histogramme, la boîte à moustaches et le rang-taille ;
  les axes du nuage ne bougent plus quand on filtre (les entités écartées restent en gris, un point isolé est nommé).
- Diagramme triangulaire : graduations sur les trois côtés, agrandi sur la zone occupée.
- Boutons « SVG » et « PNG » sur chaque graphique.
- Barres groupées : toutes les barres partent du même bord, pour comparer d'un coup d'œil.
- Onglet d'accueil (anciennement « À propos ») : placé en premier, intitulé et texte au choix de l'auteur, bouton
  « Pré-remplir d'après les métadonnées de la couche » ; la ligne de source sous le titre du dashboard disparaît
  (la date d'export passe en pied de la page Sources) ; jusqu'à 120 lignes de sources.
- Accueil : informations clés (« Libellé : valeur », une par ligne, affichées en cartes) et texte mis en forme
  (# titres, **gras**, *italique*, listes, liens) ; ces deux styles existent aussi dans la Mise en page.
- Page Sources : chaque table complémentaire porte ses propres sources (saisies dans l'assistant, sous la liste
  des tables).
- Barres groupées : valeurs négatives prises en compte (origine commune au milieu).
- Jusqu'à 24 cartes de chiffres (8 auparavant) et 30 indicateurs.

## 0.15.0 — version de test (non publiée)

- « Enregistrer le dossier de travail… » : données complètes, style des couches, images et
  configuration ; « Ouvrir un dashboard… » les recharge pour rejouer ou modifier le dashboard.
- Jusqu'à 60 graphiques (6 auparavant) et 8 cartes à comparer (5 auparavant) ; les colonnes de tableau d'un dashboard repris sont gardées.

## 0.14.0 — version de test (non publiée)

- Cartes à comparer : chaque carte garde son zoom ; « Lier les vues » les déplace ensemble.
- La sélection d'une entité sur la carte ne vaut plus que dans l'onglet de cette carte.

## 0.13.0 — version de test (non publiée)

- Flux d'une table origine, destination, valeur : diagramme de Sankey (`kind: sankey`) et matrice
  origine-destination (`matrix`), 12 nœuds au plus de chaque côté.

## 0.12.0 — version de test (non publiée)

- Diagramme triangulaire (`kind: ternary`), courbe de Lorenz avec indice de Gini (`lorenz`),
  rang-taille en échelles logarithmiques (`rank`).
- Deux pyramides superposées : `split` et `splitValues`, ou `left2` et `right2`.

## 0.11.0 — version de test (non publiée)

- Cercles proportionnels colorés par un taux (`map.template = "colored_symbols"`, `color`,
  `colorDenominator`).
- Camemberts (proportionnels ou de taille fixe) et barres sur la carte (`pie`, `bars`, `series`,
  `fixedSize`).
- Densité de points (`dots`, `dotValue`) et aplats bivariés 3 × 3 (`bivariate`).

## 0.10.0 — version de test (non publiée)

- Histogramme (`kind: histogram`, `bins`) et boîtes à moustaches (`kind: box`, `category`,
  `label`) d'un champ `x` ou d'un taux `x` / `denominator`, avec les valeurs extrêmes nommées.

## 0.9.0 — version de test (non publiée)

- Plusieurs cartes par onglet pour comparer (« Ajouter » > « Carte à comparer… ») : même échelle
  que la carte principale ou échelle propre, déplacement et zoom communs, sélection commune,
  filtres pouvant viser une seule carte, export SVG par carte. Format : composants `map`
  supplémentaires (`field`, `denominator`, `shared`, `title`), 5 au plus.

## 0.8.0 — version de test (non publiée)

- Carte au « Style de la couche QGIS » : symbole unique, catégories, gradué et règles sont repris
  (classes, libellés, couleurs, contours, taille des points), l'affectation des entités étant faite
  par QGIS. Proposé en premier quand la couche est classée. Format : `map.template = "qgis"`.

## 0.7.0 — version de test (non publiée)

- Formats d'impression : A4, A3, A5 ou Lettre US, portrait ou paysage (section Export), appliqués
  par le bouton « Imprimer » du dashboard. Format : `metadata.print` (`size`, `orientation`).
- Groupement de tuiles : « Ajouter » > « Groupe (cadre titré)… », un cadre posé sous les tuiles ;
  le déplacer emmène les tuiles posées dedans (annulable). Format : composant `group`
  (`options.title`). Une tuile entièrement dans un groupe ne compte pas comme chevauchement.

## 0.6.0 — version de test (non publiée)

- Nuage de points : type de graphique `scatter` (`x`, `y`, `label` facultatif), un point par
  entité, 5 000 au plus.
- Série temporelle : type de graphique `time` (`date`, `indicator`, `period` : year, month, day),
  une valeur par période dans l'ordre du temps, dessinée en courbe.
- Filtre temporel : un filtre sur un champ de dates devient une plage « du … au … », comparée au
  jour près, dans la page exportée et dans le mode consultation de l'éditeur.

## 0.5.0 — version de test (non publiée)

- Tableaux de lignes ajoutés dans un onglet (« Ajouter » > « Tableau… »), sur la couche
  principale ou sur une table complémentaire, colonnes au choix, export CSV. Format : composants
  `table` supplémentaires, `options.dataset` (optionnel).
- Filtres sur une table complémentaire : `options.dataset` sur une tuile filtre. Ils agissent sur
  les éléments de cette table et, par la jointure, sur ceux de la couche principale.
- Seuls les champs utilisés d'une table complémentaire sont exportés (graphiques, tableaux, filtres).
- Correction : la première tuile filtre d'un onglet était prise pour le filtre d'en-tête dans le
  canevas quand ce dernier n'existait pas.

## 0.4.0 — version de test (non publiée)

- Onglets libres : autant que voulu (20 au plus), ajoutés, renommés, déplacés, supprimés dans la
  section Mise en page ; tuiles envoyées d'un onglet à l'autre ; éléments retirés puis replacés.
- Filtres posés dans un onglet : tuile filtre placée sur la grille, qui agit sur tout son onglet
  ou seulement sur des graphiques, cartes, chiffres ou tableau choisis. Chaque élément de la page
  exportée est calculé avec ses propres filtres. Format : composants `filter` placés sur une page,
  `options.targets` (optionnel) ; le composant `filter` (en-tête) reste commun.

## 0.3.0 — version de test (non publiée)

- Mise en page : verrouillage des tuiles (cadenas, annulable) ; tuiles de présentation titre,
  texte et image ou logo, posées sur la grille, modifiables dans le canevas et reprises dans
  l'export (image copiée sous un numéro dans `assets/img/`, chemin local jamais diffusé). Format :
  composants `text` et `image`, `frames[].locked` (optionnels).
- Ajout et suppression d'une tuile titre / texte / image annulables (Ctrl+Z), sans vider l'historique.
- Modèles : chemins des images enregistrés relativement au fichier du modèle ; à l'application,
  image cherchée à côté du modèle, sinon signalée dans le rapport (la tuile est gardée).
- Carte choroplèthe : classification « Seuils saisis à la main » (ex. « 10 ; 20,5 ; 30 »), contrôlée
  dans l'éditeur (seuils lisibles et strictement croissants, huit au plus).
- Dashboard exporté : bouton « SVG » sur la carte, qui enregistre la vue affichée (entités
  filtrées, titre, légende) en image vectorielle `carte.svg`.
- Page « À propos » : description du projet saisie dans la section Carte et dashboard, affichée
  telle quelle dans un onglet avant Sources ; enregistrée, reprise et disposable comme les autres.
- Graphiques : option « Affichage » — camembert (barres par catégorie, répartition entre champs ;
  au-delà de 15 parts, regroupement en « Autres ») ou courbe (barres par catégorie, répartition,
  barres groupées : une ligne par série). Format : `options.display` (optionnel).

- Mise en page : filtres en mode consultation (mêmes règles que la page exportée, `core/filters.py`) ;
  sélection de plusieurs tuiles (Ctrl + clic, cadre, Ctrl+A), déplacement groupé, menu « Aligner »
  (bords, même largeur ou hauteur, répartition), chaque opération annulable d'un coup.

- Section « Mise en page » : le dashboard dessiné nativement dans QGIS (sans moteur web), tuiles
  déplaçables et redimensionnables sur une grille de 12 colonnes, annuler / rétablir, mode
  consultation (carte navigable, sélection d'une entité suivie par chiffres, graphiques et tableau).
  La page exportée reprend la disposition (grille CSS ; empilement sur écran étroit). Format :
  `pages[].frames` (optionnel). L'aperçu intégré par vue web est abandonné.

- Modèles réutilisables : « Enregistrer comme modèle… » écrit la configuration dans un fichier ;
  « Appliquer un modèle… » la reprend sur d'autres données de même structure. Les éléments qui
  s'appuient sur un champ ou une table absents sont retirés et listés (non restitués ou restitués en
  partie). Module `core/reuse.py`.

- Tables complémentaires : une ou plusieurs tables lues à côté de la couche principale (section
  Données), avec jointure facultative par code. Cartes de chiffres et graphiques choisissent leurs
  « Données » ; avec jointure, ils suivent le filtre et la sélection de la carte. Seuls les champs
  utilisés sont diffusés (`data/tables.js`, listé dans le manifeste). Format : `sources[].joinField`,
  `sources[].joinTo`, `indicators[].dataset`, `components[].options.dataset` (optionnels).

- Données non géolocalisées : une table sans géométrie donne un dashboard sans carte ; « Pas de carte »
  est aussi proposé pour une couche spatiale (aucune géométrie exportée).
- Graphiques multiples (6 au plus), section « Graphiques » de l'éditeur : barres par catégorie,
  répartition entre plusieurs champs, barres empilées ou groupées, pyramide (une ligne par classe, ou
  un couple de champs par classe) ; part du total, unité, décimales, source ; chaque graphique a sa
  tuile, sa bascule Tableau et son CSV, et suit filtres et sélection. Format :
  `components[].options.kind|series|bands|left|right|leftLabel|rightLabel|percent` (optionnels ;
  sans `kind`, c'est l'ancien graphique en barres).

- Mise en page en tuiles : bandeau (titre, source, état, Réinitialiser, Imprimer), tuiles titrées avec
  ligne de source et actions (Recentrer, Agrandir/Échap, bascule Graphique/Tableau, CSV), légende posée
  sur la carte, cartes de chiffres en tuiles, page sans carte en grille pleine largeur, mise en page
  d'impression. Le CSV (séparateur « ; », UTF-8) neutralise les cellules commençant par =, +, -, @.

- Filtres dans la page exportée : barre sous l'en-tête, jusqu'à 5 filtres ; liste à cocher avec effectifs
  (multi-sélection) pour une catégorie, curseurs min/max pour un champ numérique ; les effectifs tiennent
  compte des autres filtres. Format : `filter.options.fields` (optionnel, `field` reste le premier).

- Cartes d'indicateurs définissables (section dédiée de l'éditeur) : titre, calcul (nombre, somme, moyenne,
  médiane, min, max, rapport), champ, unité, décimales, sous-titre, source affichée ; valeur de contrôle,
  cartes en erreur signalées. Format : `indicators[].decimals|subtitle|source` (optionnels).

- Éditeur à sections (navigation libre, état conservé, notes quand un choix devient impossible), reprise
  d'un dashboard enregistré dans le projet, enregistrement sans export, aperçu dans le navigateur.

- Dossier d'analyse et de conception (points A à I du cahier des charges).
- Prototype P1 : performance de l'export HTML.
- Prototype P3 : classification QGIS et navigateur.
- Prototype P2 : chargement du plugin sur QGIS 3.44 et 4.4.
- Cœur du plugin : modèle et format de configuration versionné, profilage des colonnes, règles
  cartographiques explicables, indicateurs, attribution des classes (92 tests).
- Accès à QGIS : description et lecture des couches (tâche d'arrière-plan annulable), classes
  calculées par QGIS sur valeurs non nulles, sauvegarde dans le projet, recherche des couches.
- Export HTML en dossier autonome : géométries réparées, simplifiées sans trous entre voisines et
  reprojetées en WGS 84, moteur Leaflet (3 cartes, indicateurs, filtre, sélection, graphique,
  tableau, légende), seuls les champs utilisés sont diffusés, texte des données jamais exécuté,
  aucune requête réseau, politique CSP. Contrôle navigateur en `file://`.
- Assistant en quatre pages (couche, rôles des champs à confirmer, carte recommandée avec ses
  raisons, export), logique dans `core/wizard.py`, branché sur l'extension.
- Export contrôlé : manifeste avec empreintes SHA-256, vérification après écriture (fichiers,
  champs diffusés, bibliothèques, réseau, chemins locaux), nettoyage en cas d'échec, plan avant
  export, copie ZIP. Interface d'adaptateur, registre tolérant aux pannes, adaptateur factice.
- Empaquetage (`tools/package.py`) : ZIP installable de 113 ko, refus des valeurs de remplacement
  avec `--release`, installation et chaîne complète testées dans un dossier neuf sur QGIS 3.44 et 4.4.
- Guide utilisateur.
- Nettoyage générique (`core/cleaning.py`) : codes de valeur manquante (-999999…) et nombres écrits
  en texte, proposés dans l'assistant, enregistrés dans le dashboard (`missingValues`,
  `numericText`, champs facultatifs du format 1) et rejoués à l'export. 256 tests.
- Contrat d'adaptateur étendu : les adaptateurs reçoivent les colonnes lues (nettoyées), fournissent des
  libellés de champ affichés dans l'assistant et des codes de valeur manquante (`MissingSpec`), cochés
  d'office (documentés) ou décochés (possibles) ; saisie manuelle d'autres codes dans l'assistant.
  Les adaptateurs de données spécialisés sont des extensions séparées, hors de ce dépôt.
- Page « Sources » du dashboard exporté (bouton en en-tête, Échap pour fermer) : couche source, mentions
  libres saisies à l'export et valeurs distinctes d'un champ de citation (non diffusé, 50 au plus).
  Aucune licence ni mention de diffusion n'est gérée. Format 1 : `sources[].notes`, `citationField`. 339 tests.
- Pages à onglets : clé facultative `pages` (format 1 inchangé), onglets accessibles (rôles ARIA, flèches
  du clavier, ancre `#id`, précédent/suivant), carte recadrée à l'affichage, filtre commun dans l'en-tête.
  L'assistant propose « une seule page » ou « Onglets : Carte, Analyse, Sources » et leurs noms ;
  la page Sources devient un onglet. Vérifié dans le navigateur de l'application. 365 tests.
- Export en tâche de fond (`ExportJob` + `ExportTask`) : barre de progression, annulation sans fichier écrit
  (rien n'est écrit avant l'étape finale), interface réactive. Contrôles et source des entités dans le fil
  principal, le reste dans le fil de travail. 12 000 entités : 6,7 s, annulation prise en compte à la
  prochaine étape. 349 tests.
- Avertissement de volume : plus de 10 000 entités (à la lecture de la couche et à l'export) ou de 500 000
  sommets exportés (à l'export), jamais bloquant ; seuils `RuleConfig.max_entities` et `max_vertices`.
  Essai 12 000 entités : ouverture 1,0 s, filtre 18 ms. 342 tests.
- Légende des catégories : l'entrée « Sans donnée (n) » n'apparaît que si des entités en relèvent.
- Textes « sans information » : `noInformation`, `No Information`, `Not Applicable`, `n/a` (sans casse ni
  séparateurs) proposés cochés, enregistrés (`missingTexts`) et rejoués à l'export ; saisie manuelle
  de textes ; textes documentés par l'adaptateur. `NA` (code pays) n'est pas touché.
  298 tests.
- Couches à 1 ou 2 entités : avertissement dès le choix de la couche, et toutes les cartes possibles
  passent à « déconseillée » avec la mention « n'a rien à comparer » (jamais interdites ; seuil
  `RuleConfig.min_entities`, 3 par défaut). 313 tests.
- Libellés camelCase lisibles : les champs texte faits de modalités `maCategorie` (identifiants à
  minuscule initiale, au moins un vrai camelCase, au plus 50 valeurs distinctes, sans collision)
  affichent « Ma categorie » partout (légende, filtres, graphique, tableau). Proposé coché,
  enregistré (`humanizeLabels`), rejoué à l'export. 344 tests.
