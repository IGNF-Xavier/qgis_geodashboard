---
title: Guide utilisateur
---

# Guide utilisateur

Version 1.0.9, expérimentale. Ce guide décrit ce que l'extension fait aujourd'hui, y compris
ses limites. Il n'a pas été relu par une personne extérieure au projet.

**Aide intégrée.** Ce guide est aussi dans l'éditeur : le bouton « Aide » (ou la touche F1) ouvre un volet à
droite, qui affiche le chapitre de la section ouverte. Le sommaire permet de changer de chapitre, et la
zone de recherche trouve un mot dans tout le guide. Le volet reste ouvert ou fermé d'une session à l'autre.

> 📚 **Pas à pas** : [tutoriel 1](tutoriel-premier-dashboard.md), [tutoriel 2](tutoriel-tables-statistiques.md). **Index illustré** : [référence de l'éditeur](reference-editeur.md).

## Sommaire

* TOC
{:toc}

## À quoi sert l'extension

À partir d'**une couche** de polygones ou de points de votre projet QGIS, elle produit un
**dossier** que vous ouvrez par double-clic dans un navigateur : une carte, des indicateurs,
un filtre, un graphique et un tableau. Le dossier fonctionne hors ligne et n'a besoin ni de
QGIS ni d'internet. Il n'y a pas de fond de carte.

Ne sont pas pris en charge : les lignes, les rasters, l'export PDF (utilisez « Imprimer ») et la publication
en ligne intégrée. Une seule couche porte la carte ; d'autres tables peuvent l'accompagner, avec une jointure.

## Installation

1. Télécharger le ZIP de la dernière version sur la page des
   [versions](https://github.com/IGNF-Xavier/qgis_geodashboard/releases) du projet (ou le construire avec
   `python tools/package.py`).
2. Dans QGIS : menu Extensions, Installer/Gérer les extensions, onglet « Installer depuis un
   ZIP », choisir le fichier.
3. Une seule entrée « GeoDashboard Builder » apparaît dans le menu Extensions et la barre d'outils : elle ouvre la fenêtre, d'où partent tous les parcours.

Versions visées : QGIS 3.44 LTR et QGIS 4.4. Si l'extension n'apparaît pas, vérifiez dans les paramètres du
gestionnaire d'extensions l'affichage des extensions expérimentales.

**Langue.** L'interface, cette aide et les dashboards exportés sont en français quand QGIS est en français, en
anglais sinon. La liste « Langue » de l'accueil impose l'une ou l'autre ; le changement s'applique au prochain
démarrage de QGIS. Les titres déjà saisis ou enregistrés dans un projet ne sont jamais traduits.

## Utilisation

### Accueil

![L'accueil](assets/img/accueil.png)

La fenêtre s'ouvre sur un accueil : des cartes illustrées pour créer un dashboard ou l'essayer, puis
« Reprendre » et « Profils ».

- **Créer un dashboard** : « À partir d'une couche » ; « À partir de couches statistiques » (des tables que
  reconnaît un profil) ; « Essayer : communes fictives » et « Essayer : statistiques fictives », qui chargent
  des données inventées et ouvrent un dashboard prêt à modifier.
- **Reprendre** : « Ouvrir » le dashboard enregistré dans le projet, le « Réexporter » à la place du précédent
  export, ou « Ouvrir un dossier de travail… ».
- **Profils** : « Gérer les profils… ».

### L'écran de travail

La fenêtre s'agrandit (bouton « Agrandir » ou bords) : l'aperçu prend la place gagnée, ce qui facilite le
placement des tuiles. Sa taille est retrouvée à la réouverture.

Le dashboard est proposé dès la lecture des données ; on l'ajuste ensuite, dans l'ordre voulu. Chaque
zone de la fenêtre a un seul rôle :

- À gauche, les **étapes** (Données, Champs et nettoyage, Composer le dashboard, Exporter) et, pendant la
  composition, la **structure** du dashboard : les onglets puis leurs éléments. C'est le seul endroit d'où
  l'on **ajoute** (« ＋ Ajouter », « ＋ Onglet »), **duplique**, **supprime** et **déplace**, de la même façon
  pour tous les types d'éléments (boutons sous la structure, ou clic droit ; touche Suppr. dans l'aperçu).
  En dessous, les **champs à glisser** sur l'aperçu.
- Au centre, l'**aperçu** de l'onglet choisi, sur toute la largeur. Il sert à choisir un élément et à
  disposer les tuiles.
- À droite, les **réglages de l'élément choisi**, et de lui seul. Sans élément choisi (ou avec « Réglages du
  dashboard »), les réglages du dashboard entier.
- En haut, le bandeau **Projet** : titre, profil (Enregistrer, Enregistrer sous…, Gérer…),
  « Aperçu » (dans le navigateur), « Exporter… », « Aide », « Accueil ».

Les choix sont conservés d'une section à l'autre ; si un changement rend un choix impossible, une note
l'explique. L'aperçu dans le navigateur exporte dans un dossier temporaire, supprimé à la fermeture.

### Profils

![Gestion des profils](assets/img/profils.png)

Un **profil** garde ce qu'on réutilise : la présentation d'un dashboard (rôles, nettoyage, carte, filtres,
chiffres, graphiques, onglets), et pour des tables statistiques les règles de lecture, la curation et les
traductions. Il y en a autant que voulu.

- Dans le bandeau, choisir un profil applique sa présentation aux données lues ; ce qui s'appuie sur un champ
  absent est retiré et listé (« non restitué » ou « restitué en partie »).
- « Enregistrer » met à jour le profil choisi, « Enregistrer sous… » en crée un. Un profil existant n'est
  remplacé qu'après confirmation.
- « Gérer… » liste les profils : importer (fichiers ou ZIP), exporter pour partager, dupliquer, supprimer,
  créer des règles de lecture, copier un exemple, désigner un dossier partagé par une équipe.

**Rouvrir un dashboard déjà fait.** « Enregistrer le dossier de travail… » (étape Exporter) écrit dans un
dossier vide les **données complètes** (GeoPackage), le style QGIS des couches, les images et la
configuration. Plus tard, même dans un projet vide, « Ouvrir un dossier de travail… » (accueil) : choisissez
le fichier `travail.json` de ce dossier. Ce dossier contient aussi les champs non diffusés : **ne le publiez
pas** (le dossier à publier est celui de l'export).

La fenêtre compte quatre **étapes** (Données, Champs et nettoyage, Composer le dashboard, Exporter). Les
chapitres 3 à 6 ci-dessous décrivent les réglages affichés à droite pendant la composition : carte, chiffre,
graphique, dashboard entier.

### 1. Données

![Étape Données, après la lecture de la couche](assets/img/t1-02-donnees-lues.png)

Choisissez la couche. L'extension indique le nombre d'entités, de champs, le système de
coordonnées et les problèmes bloquants (couche invalide, sans géométrie, de lignes, vide).
« Lire les données » charge les valeurs en arrière-plan (60 champs au plus). Votre couche
n'est jamais modifiée.

#### Décrire ses données (facultatif)

![Le bloc « Description des données » de la page « Données »](assets/img/description-donnees.png)

Si vos données sont déjà décrites, le plugin reprend la description au lieu de deviner. Trois sources sont
possibles, ensemble ou séparément :

- **le projet QGIS**, sans rien faire : alias et commentaires des champs, listes de valeurs, domaines de la
  base, relations et jointures du projet, relations écrites dans un GeoPackage, une géodatabase ou PostgreSQL ;
- **un fichier**, par « Ajouter une description… » : structure **SDMX** (ISO 17369, SDMX-ML 2.1 ou 3.0),
  catalogue d'entités **ISO 19110** (XML), ou **Data Package** (`datapackage.json` ou Table Schema).

Ce qui en est repris : libellés des champs, unités, libellés à la place des codes (case à décocher pour garder
les codes), valeurs « sans information », champs à ne pas additionner, texte d'accueil, **tables liées**
(« Ajouter les tables liées ») et rattachements proposés par l'assistant des niveaux. Ce que vous réglez à la
main l'emporte toujours. Si deux sources se contredisent, l'ordre de priorité est : SDMX, ISO 19110, projet
QGIS, Data Package.

Une table est reconnue par son nom (celui de la couche ou du fichier), sinon par ses champs.

Ce que ces formats ne disent pas :

- **ISO 19110** déclare des associations et leurs cardinalités, mais pas les champs qui les portent : le plugin
  retient le seul champ de même nom des deux côtés, à vérifier.
- **SDMX** ne décrit que la structure : les données (CSV dont les colonnes sont les identifiants SDMX) se
  chargent dans QGIS. Un code de total (`_T`) est signalé, pour ne pas compter deux fois.
- Seul le **Data Package** a une place pour les unités et le caractère additif, par deux propriétés propres au
  plugin : `"unit": "%"` et `"additive": false`.
- Aucun ne sait dire qu'un libellé de colonne est rangé dans une autre colonne (`categorie_1`, `valeur_1`,
  `categorie_2`…) : ce cas relève des « Couches statistiques décrites par un profil », plus bas.

#### Niveaux géographiques (filtre imbriqué)

![Niveaux, étape Données](assets/img/niveaux-declaration.png)

Pour aller du pays à la commune (ou suivre tout autre emboîtement) : lisez la couche la plus fine, puis
ouvrez **Assistant des niveaux géographiques…**, en quatre écrans.

1. **Les couches** : cochez une couche par niveau supérieur et rangez-les du plus grand au plus petit. Le
   « second chemin » sert à un découpage qui ne s'emboîte pas (intercommunalités).
2. **Les rattachements** : pour chaque niveau, champ code, champ nom et champ qui désigne le parent. Ils sont
   proposés d'après leurs valeurs, avec le nombre d'unités retrouvées. Si la couche du niveau n'a pas de champ
   parent, le code peut être lu dans la couche lue (choix « … (de la couche lue) » : une table de communes qui
   porte aussi le code de la région suffit à rattacher les départements). Sinon, choisissez
   « (d'après la géométrie) » : le parent est le contour qui contient l'unité.
3. **Les valeurs à ne pas additionner** : médianes, taux, indices. Les effectifs restent décochés.
4. **Vérification** : codes en double, vides ou introuvables, et un exemple de descente. « Appliquer »
   remplit le tableau sous le bouton, que l'on peut aussi modifier à la main (« Vérifier les codes »).

Dans le dashboard, une liste par niveau se trouve en tête de page : chacune ne propose que ce qui appartient
au choix fait au-dessus. Ces listes n'apparaissent que dans les onglets où le territoire change quelque
chose : un onglet qui ne montre que des tables nationales sans jointure n'en a pas. Un clic sur la carte
descend d'un niveau ; le zoom ne change pas de niveau.
Chiffres, graphiques, tableaux et filtres suivent le territoire, ainsi que les cartes à comparer : au même
niveau que la carte principale, avec leurs propres valeurs. Carte : aplats, catégories ou cercles
proportionnels. L'aperçu dans QGIS montre le niveau le plus fin. Format de la donnée et exemple : page
« Niveaux géographiques » de la documentation (`docs/hierarchie-territoriale.md`).

L'assistant des niveaux géographiques :

<div class="galerie">
<figure>
<a href="assets/img/assistant-couches.png"><img src="assets/img/assistant-couches.png" alt="1. Les couches" loading="lazy"></a>
<figcaption>1. Les couches</figcaption>
</figure>
<figure>
<a href="assets/img/assistant-rattachements.png"><img src="assets/img/assistant-rattachements.png" alt="2. Les rattachements" loading="lazy"></a>
<figcaption>2. Les rattachements</figcaption>
</figure>
<figure>
<a href="assets/img/assistant-valeurs.png"><img src="assets/img/assistant-valeurs.png" alt="3. Les valeurs à ne pas additionner" loading="lazy"></a>
<figcaption>3. Les valeurs à ne pas additionner</figcaption>
</figure>
<figure>
<a href="assets/img/assistant-verification.png"><img src="assets/img/assistant-verification.png" alt="4. La vérification" loading="lazy"></a>
<figcaption>4. La vérification</figcaption>
</figure>
</div>

### 2. Champs et nettoyage

![Champs : rôles et libellés](assets/img/t1-04-champs-confirmes.png)

Chaque champ reçoit un **rôle** proposé, avec la raison : identifiant, code, nom, catégorie,
effectif, taux, mesure, date ou « ignorer ». Les propositions peu sûres sont marquées « à
confirmer ». Les unités ne sont jamais devinées.

Cochez « Confirmé » quand le rôle vous convient ; modifier le rôle coche la case. Un champ à
confirmer ne peut pas être cartographié tant qu'il n'est pas confirmé.

Les identifiants, codes, noms et dates ne sont jamais proposés comme variable de carte.

**Libellé du dashboard.** Le tableau montre, pour chaque champ, son **alias existant** (celui que la couche
QGIS lui donne, vide s'il n'en a pas) et une colonne **Libellé du dashboard** que vous remplissez
(double-clic), par exemple pour traduire un nom anglais. Sans saisie, le libellé de l'adaptateur puis
l'alias de la couche sont repris ; retaper le nom du champ revient au nom. Le libellé remplace le nom du
champ dans l'éditeur, le titre et la légende de la carte, les cartes d'indicateurs proposées, les graphiques
créés ensuite, les filtres et les en-têtes des tableaux (CSV compris). Il est enregistré avec le dashboard et
retrouvé à la reprise. Les cartes et graphiques déjà modifiés à la main gardent leur titre.

**Unité et année.** Les colonnes « Unité » et « Année » sont vides : rien n'est deviné. Ce que vous y
saisissez (double-clic) s'affiche avec les chiffres (unité après la valeur, année dans le titre), le titre de
la carte, les titres automatiques des graphiques (quand tous les champs montrés ont la même unité ou la même
année) et les en-têtes des tableaux. Un chiffre peut avoir sa propre unité et sa propre année, saisies dans
ses réglages. Un titre qui les contient déjà n'est pas répété.

**Totaux et sous-totaux.** Un champ égal à la somme d'autres champs est signalé dans « Signalements ». Dans
les réglages d'un graphique, un total montré avec ses composantes est signalé, avec « Retirer le total des
séries » ; quand le champ de catégorie contient des lignes « Total », « Sous-total » ou « Ensemble », la case
« Écarter les lignes « Total » » les retire du graphique. Un graphique ajouté évite les totaux et écarte ces
lignes d'office ; les graphiques déjà faits ne sont pas modifiés. La détection par le nom ou par les valeurs
peut se tromper : vous gardez la main.

**Couche à 1 ou 2 entités.** Une couche de pays ou de totaux nationaux n'a qu'une ou deux surfaces :
une carte n'a rien à comparer. L'extension l'écrit dès le choix de la couche, et toutes les
représentations possibles passent à « déconseillée » avec ce motif. Vous pouvez quand même exporter
(les indicateurs, le tableau et la fiche restent utiles). Avec une seule entité, les représentations
fondées sur une valeur restent « impossibles » : une valeur unique est constante.

**Nettoyage proposé.** Au-dessus du tableau, l'extension signale deux cas :

- des **codes de valeur manquante** (par exemple `-999999`, ou toute valeur en 9 hors de la plage
  des autres valeurs) : cochée par défaut si le code est négatif ou a au moins cinq chiffres,
  sinon laissée décochée. Les valeurs concernées deviennent « sans donnée » partout :
  classes, totaux, graphique, tableau et fichiers exportés ;
- des **champs texte ne contenant que des nombres** (`'1352.0'`, `12,5`, `1 352`) : convertis
  en nombres. Les codes à zéros initiaux (`007`) et les écritures ambiguës (`1,234`) restent en
  texte.

- des **textes « sans information »** : `noInformation`, `No Information`, `Not Applicable`,
  `n/a`. La comparaison ignore la casse, les espaces, les tirets et les soulignés (les deux
  premières graphies forment un seul choix) ; `NA`, souvent un code pays, n'est jamais touché. Ces
  textes deviennent « sans donnée » au lieu d'apparaître comme une catégorie.

- des **libellés camelCase** (`manufacturingProcessing`) : affichés « Manufacturing processing »
  dans la légende, les filtres, le graphique et le tableau. Seuls les champs faits uniquement
  d'identifiants à minuscule initiale (les mots seuls comme `intact` sont admis), avec au moins un
  vrai camelCase et au plus 50 valeurs distinctes, sont proposés : noms propres, phrases, codes et
  champs presque uniques ne sont jamais touchés, ni ceux dont deux valeurs donneraient le même
  libellé. Le texte est seulement remis en forme, jamais traduit : un mot tronqué dans la source
  (`beverageManufac`) le reste.

Sous les cases, une zone de saisie permet d'ajouter d'autres codes à traiter comme manquants
(`-9999, 99999` ; séparés par virgule, point-virgule ou espace). Un texte qui n'est pas un nombre
est refusé avec un message. Une seconde zone accepte des textes séparés par « ; » (par exemple
`inconnu; non renseigné`). Quand la couche est reconnue par un adaptateur, ses codes documentés
sont cochés d'office, et ses codes possibles mais ambigus sont proposés décochés. Les adaptateurs
sont fournis par des extensions séparées (voir `docs/04-architecture-code.md`).

Décocher une case rétablit les valeurs d'origine. Le choix est enregistré avec le dashboard et
rejoué à l'export ; l'export indique combien de valeurs ont été traitées. La couche source n'est
jamais modifiée. Attention : une année écrite en texte (`2026`) devient aussi un nombre, son
rôle reste à confirmer.

#### Rapport de qualité des données

![Rapport de qualité des données](assets/img/rapport-qualite.png)

Le bouton « Rapport de qualité des données… » est au bas de l'étape Champs et nettoyage. En un clic, toutes les couches lues sont
contrôlées telles qu'elles sont : champs vides ou incomplets, codes et textes d'absence, nombres en texte,
totaux et lignes de total incohérents, pourcentages hors de 0 à 100, lignes, noms et codes en double,
géométries absentes, non valides ou identiques, système de coordonnées, couches sans source (mentions, champ
de citation ou métadonnées), champs sans unité ou sans année. Chaque constat donne sa gravité, les couches
concernées, l'effet sur le dashboard et une action proposée. « Exporter » l'enregistre en page HTML
imprimable ou en CSV pour un tableur. Rien n'est modifié. Ces contrôles ne remplacent pas la relecture par le
producteur, et un constat peut être voulu.

### 3. Carte

![Composer : la carte et ses réglages](assets/img/t1-05-carte.png)

Ces réglages s'affichent quand la carte est choisie. Les représentations possibles sont montrées en
vignettes. Les réglages de second rang (dénominateur,
classification, seuils, taille des symboles) sont sous **Réglages avancés**.

- **Variable à cartographier** : un effectif, un taux, une mesure ou une catégorie.
- **Rapporter à** : un dénominateur facultatif. Un effectif divisé par un autre champ devient un
  taux, calculé comme rapport de sommes (jamais moyenne de taux).
- **Représentation** : l'extension classe les cartes (recommandé, possible, déconseillé) et
  explique pourquoi. Exemple : un effectif brut en choroplèthe est déconseillé, car les grandes
  surfaces dominent ; les symboles proportionnels ou un taux conviennent mieux. Les cartes
  impossibles ne sont pas proposées, leur raison s'affiche.
- **Style de la couche QGIS** (dans Représentation) : la carte reprend ce que vous avez réglé
  dans la symbologie de la couche (symbole unique, catégories, gradué, ensemble de règles) :
  classes, libellés, couleurs de remplissage, contours et, pour les points, taille. Ce choix est
  proposé en premier quand la couche est classée. Le style est relu à chaque export. La variable
  choisie au-dessus sert toujours aux chiffres et au tableau. Limites : motifs, dégradés et
  symboles composés sont réduits à un remplissage et un contour ; les rendus sans classes (carte
  de chaleur, aucun symbole) ne sont pas repris ; une entité que QGIS ne dessine pas (valeur hors
  classe, catégorie décochée) est grisée ; les couleurs calculées par expression et les règles
  limitées à une plage d'échelles ne sont pas prises en charge (non testé) ; 100 classes au plus.
- **Diagrammes de la couche QGIS** (dans Représentation, proposé en premier quand la couche en a) :
  camembert, histogramme, barres empilées ou diagramme texte réglés dans les propriétés de la couche,
  avec leurs champs, leurs couleurs et leur taille, relus à chaque export. Limites : attributs calculés
  par expression refusés ; une taille proportionnelle est recalculée sur les champs représentés, la
  classe de taille QGIS n'est pas reprise ; libellés de légende QGIS, contours, orientation et placement
  ne sont pas repris ; diagrammes « empilés » composés (plusieurs diagrammes par entité) non pris en charge.
- **Légende des cercles** (symboles proportionnels, cercles colorés, camemberts de taille variable) : des
  cercles emboîtés à l'échelle de la carte. Pour les deux premiers, la case *Compensation de Flannery*
  agrandit les cercles selon la taille perçue (rayon à la puissance 0,57 au lieu de la racine carrée) : la
  surface n'est alors plus exactement proportionnelle. Les cercles de Dorling n'ont pas cette légende.
- **Anamorphoses** : la variable de surface doit être un effectif positif. Calcul fait à l'export ;
  les filtres et la sélection ne recalculent pas les formes, et les cartes comparées reprennent les
  mêmes formes. Au plus 1 500 entités ; l'aperçu de la mise en page reste non déformé au-delà de 500.
  L'anamorphose contiguë est approchée : l'export signale l'écart quand il dépasse 20 %. Un territoire
  sans valeur garde une surface neutre (contiguë) ou disparaît de la carte (Dorling).
- **Autres représentations** (dans Représentation, après les choix recommandés ; elles ne sont pas
  jugées par l'extension, et les seuils saisis à la main ne s'y appliquent pas) :
  - *Cercles proportionnels colorés par un taux* : la surface suit la variable, la couleur suit les
    classes d'une seconde variable (« Couleur selon », rapportée au besoin à un dénominateur) ;
  - *Camemberts* et *Barres sur la carte* : 2 à 8 champs cochés ; camemberts de surface
    proportionnelle au total ou de même taille ; valeurs négatives ou absentes comptées pour zéro ;
  - *Barres empilées sur la carte* : les champs empilés ; hauteur proportionnelle au total ou de même taille ;
  - *Diagramme texte* : les valeurs de 1 à 8 champs écrites sur chaque entité, sur la couleur du champ ;
  - *Cercles de Dorling* : chaque territoire devient un cercle de surface proportionnelle à la variable,
    les cercles s'écartent sans se chevaucher ; couleur selon une seconde variable ;
  - *Anamorphose contiguë* (polygones) : les territoires sont déformés pour que leur surface suive la
    variable, sans se séparer de leurs voisins ; couleur selon une seconde variable ;
  - *Densité de points* (polygones) : un point pour une quantité, choisie ou automatique ; la place
    des points dans l'entité est tirée au hasard (20 000 points au plus) ;
  - *Aplats bivariés* (polygones) : deux variables, trois classes chacune, neuf couleurs.
  Les cartes à comparer placées à côté de l'une d'elles sont des choroplèthes ou des catégories à
  leur propre échelle.
- **Onglet d'accueil** : première page du dashboard, présentant le projet en quelques mots. On y saisit un
  titre d'onglet (« Accueil » par défaut), des **informations clés** (une par ligne, « Libellé : valeur » :
  « Territoire : 129 districts »), affichées en cartes, et un **texte mis en forme** : `# titre`,
  `## sous-titre`, `**gras**`, `*italique*`, listes à tirets, liens. Aucun HTML n'est accepté : il est
  affiché comme du texte. « Pré-remplir d'après les métadonnées de la couche » reprend le résumé, la
  licence et les mots-clés de la couche (sans rien écraser). Laissés vides, l'onglet n'est pas créé.
  Dans la composition, les styles de texte « Texte mis en forme » et « Informations clés » permettent
  de placer les mêmes éléments ailleurs.
- **Sources de chaque table** : sous la liste des tables complémentaires (section Données), une zone
  « Sources de la table choisie » reçoit une mention par ligne. La page Sources les range sous le
  titre de chaque table, après celles de la couche principale.
- **Classification** (choroplèthe) : quantiles, intervalles égaux ou seuils naturels (Jenks),
  de 2 à 9 classes, ou seuils saisis à la main (« 10 ; 20,5 ; 30 » : limites entre les classes,
  strictement croissantes ; la première classe part du minimum, la dernière va au maximum). Les bornes sont calculées par QGIS sur les valeurs renseignées. Les entités
  sans donnée forment une classe grise à part.
- **Filtre** et **graphique par** : un champ de catégories, jusqu'à 1 000 valeurs distinctes (les communes
  d'un département). Au-delà de 12 valeurs, la liste du filtre a un champ de recherche ; un graphique en
  barres montre les 15 premières.
- **Disposition** : « Une seule page » met la carte, la légende, le graphique et le tableau
  ensemble ; « Onglets » les répartit en Carte, Analyse (graphique et tableau) et Sources. Dans les
  deux cas, un onglet Sources existe. C'est un point de départ : la structure permet ensuite d'ajouter
  autant d'onglets que voulu (20 au plus), de les renommer et d'y ranger les éléments. Choisir un autre
  préréglage remplace ces onglets.

Le dashboard contient toujours le nombre d'entités, le total des champs de type effectif ou
mesure (deux au plus), la carte, la légende et les sources.

Dans « Filtres du dashboard » (réglages du dashboard entier), cochez jusqu'à 5 champs : ces filtres sont
en tête de page et s'appliquent à tout le dashboard. Une catégorie devient une liste à cocher avec
les effectifs (plusieurs valeurs possibles) ; un champ numérique devient deux curseurs min/max. Les filtres
sont dans une barre sous l'en-tête, visibles sur toutes les pages ; « Réinitialiser » les efface. Les
effectifs d'une liste tiennent compte des autres filtres.

**Couches superposées** (réglages de la carte). Pour poser une autre couche par-dessus la carte (des camps sur
des gouvernorats, des équipements sur des communes) : choisissez-la et « Superposer » (5 au plus). Réglez sa
couleur, son nom en légende, le champ affiché au survol et, au besoin, des valeurs affichées avec lui. Seuls
ces champs et les formes de la couche sont diffusés. Dans le dashboard, la légende permet de masquer chaque
couche ; elle figure aussi dans l'image SVG de la carte. Ces couches sont des repères : elles n'ont ni classes,
ni totaux, et ne suivent pas les filtres.

#### Les représentations de la carte, en images {#representations-en-images}

Les images viennent de dashboards exportés avec la version 0.21.0 (rendu des cartes inchangé) sur les 24 communes fictives du
[tutoriel 1](tutoriel-premier-dashboard.md). Les tranches d'âge des camemberts et des barres empilées sont
des champs calculés pour ces images. Cliquez une image pour l'agrandir.

<div class="galerie">
<figure>
<a href="assets/img/rep-choroplethe.png"><img src="assets/img/rep-choroplethe.png" alt="Carte choroplèthe" loading="lazy"></a>
<figcaption><strong>Carte choroplèthe</strong>. Un taux par territoire, en classes de couleur.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-categories.png"><img src="assets/img/rep-categories.png" alt="Carte par catégories" loading="lazy"></a>
<figcaption><strong>Carte par catégories</strong>. Un champ de catégories, une couleur par modalité.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-symboles.png"><img src="assets/img/rep-symboles.png" alt="Symboles proportionnels" loading="lazy"></a>
<figcaption><strong>Symboles proportionnels</strong>. La surface du cercle suit un effectif.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-cercles-colores.png"><img src="assets/img/rep-cercles-colores.png" alt="Cercles colorés par un taux" loading="lazy"></a>
<figcaption><strong>Cercles colorés par un taux</strong>. Taille selon un effectif, couleur selon un taux.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-camemberts.png"><img src="assets/img/rep-camemberts.png" alt="Camemberts" loading="lazy"></a>
<figcaption><strong>Camemberts</strong>. La répartition de plusieurs champs ; surface selon le total.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-barres.png"><img src="assets/img/rep-barres.png" alt="Barres sur la carte" loading="lazy"></a>
<figcaption><strong>Barres sur la carte</strong>. Les champs côte à côte, pour comparer.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-barres-empilees.png"><img src="assets/img/rep-barres-empilees.png" alt="Barres empilées" loading="lazy"></a>
<figcaption><strong>Barres empilées</strong>. La hauteur montre le total, les tranches la répartition.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-texte.png"><img src="assets/img/rep-texte.png" alt="Diagramme texte" loading="lazy"></a>
<figcaption><strong>Diagramme texte</strong>. Les valeurs écrites sur chaque territoire.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-dorling.png"><img src="assets/img/rep-dorling.png" alt="Cercles de Dorling" loading="lazy"></a>
<figcaption><strong>Cercles de Dorling</strong>. Chaque territoire devient un cercle, sans chevauchement.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-anamorphose.png"><img src="assets/img/rep-anamorphose.png" alt="Anamorphose contiguë" loading="lazy"></a>
<figcaption><strong>Anamorphose contiguë</strong>. Les territoires sont déformés et restent voisins.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-points.png"><img src="assets/img/rep-points.png" alt="Densité de points" loading="lazy"></a>
<figcaption><strong>Densité de points</strong>. Un point pour une quantité, placé au hasard dans le territoire.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-bivarie.png"><img src="assets/img/rep-bivarie.png" alt="Aplats bivariés" loading="lazy"></a>
<figcaption><strong>Aplats bivariés</strong>. Deux variables croisées, trois classes chacune.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-diagrammes-qgis.png"><img src="assets/img/rep-diagrammes-qgis.png" alt="Diagrammes de la couche QGIS" loading="lazy"></a>
<figcaption><strong>Diagrammes de la couche QGIS</strong>. Ici un camembert réglé dans les propriétés de la couche.</figcaption>
</figure>
<figure>
<a href="assets/img/rep-style-qgis.png"><img src="assets/img/rep-style-qgis.png" alt="Style de la couche QGIS" loading="lazy"></a>
<figcaption><strong>Style de la couche QGIS</strong>. Les classes et couleurs de la symbologie de la couche.</figcaption>
</figure>
</div>

### 4. Chiffres

![Composer : les réglages d'un chiffre](assets/img/t1-06-indicateurs.png)

**Catalogue d'indicateurs.** « ＋ Ajouter » > « Chiffre du catalogue… » propose des cartes toutes prêtes d'après vos champs
numériques : nombre d'entités, totaux, moyennes, médianes, extrêmes, densités (un effectif rapporté à un
champ de surface), parts d'un effectif dans un autre, et évolutions entre deux années (champs terminés par
une année, comme `REV_2009` et `REV_2019`). Cochez ce que vous voulez, « Ajouter les cartes cochées » les met
à la suite des vôtres. Un rapport est toujours somme sur somme, jamais une moyenne de taux. « Garder cette
carte dans mon catalogue » enregistre la carte choisie dans un catalogue personnel (rubrique « Mes
indicateurs ») : elle est proposée dans les prochains dashboards dont les champs portent les mêmes noms.

« ＋ Ajouter » > « Chiffre clé » ajoute un chiffre sur le prochain champ numérique qui n'en a pas ; chaque
chiffre se règle à droite quand il est choisi. Chaque carte affiche un chiffre du dashboard. Au départ l'éditeur en propose (nombre d'entités,
totaux des effectifs, rapport de la carte). Vous pouvez en ajouter (24 au plus), en supprimer ou les
modifier : titre, calcul (nombre, somme, moyenne, médiane, minimum, maximum, rapport somme / somme),
champ, unité, décimales, sous-titre et source affichée. La valeur actuelle est montrée pour contrôle. Les
valeurs absentes sont écartées ; les cartes suivent le filtre et la sélection. Une carte dont le champ n'est
plus numérique est marquée ⚠ et bloque l'aperçu et l'export jusqu'à correction.

**Évolution.** « Comparer à (avant) » désigne la même grandeur à une date antérieure : la carte écrit alors
« ▲ +4,7 % depuis 2014 » sous la valeur. Un taux évolue en points (« pt »). Le calcul ne porte que sur les
entités renseignées aux deux dates ; l'année est celle saisie pour le champ, sinon celle lue dans son nom.
Quand deux champs ne diffèrent que par l'année (`POP_2014`, `POP_2024`), la comparaison est proposée d'office ;
« (pas d'évolution) » la retire.

### 5. Graphiques

![Composer : les réglages d'un graphique](assets/img/t1-07-graphique.png)

Un graphique n'a pas besoin de carte. « ＋ Ajouter » > « Graphique » propose une forme selon vos données, à
régler à droite :

- un **diagramme de Sankey** quand une table (couche principale ou table complémentaire) a deux colonnes
  nommées comme une origine et une destination ;
- une **pyramide** quand deux champs se répondent, comme hommes et femmes ;
- un **camembert** quand des champs sont les composantes d'un total, ou quand les catégories forment un tout
  (six au plus, des parts qui font 100 % ou des effectifs égaux à une ligne « Total ») ; une liste partielle
  reste en barres ;
- une **courbe** quand les catégories sont au moins quatre années ;
- sinon des barres.

Vous pouvez en mettre 60. Types :

- **Barres par catégorie** : une carte d'indicateur (ou le nombre d'entités) pour chaque valeur d'un
  champ de catégorie, triée de la plus grande à la plus petite ;
- **Répartition entre plusieurs champs** : par exemple les activités par domaine (un champ par domaine) ;
- **Barres empilées** ou **groupées** : une catégorie (région…) découpée par plusieurs champs ;
- **Pyramide** : deux côtés (hommes, femmes). Soit la table a une ligne par classe d'âge (champ de
  classe + un champ par côté), soit chaque classe a son couple de champs (« H_0_9 », « F_0_9 »…) ;
- **Histogramme** : distribution d'un champ, ou d'un taux (« Rapporté à »), en 3 à 40 classes de même
  largeur. Les classes sont fixées sur toutes les entités : l'axe ne bouge pas quand on filtre.
  « Afficher en part du total » donne la part des entités par classe ;
- **Boîtes à moustaches** : médiane, quartiles et moustaches (à 1,5 écart interquartile) d'un champ
  ou d'un taux, une boîte par catégorie (30 au plus) ou une seule. Les valeurs extrêmes sont
  dessinées à part et nommées au survol (« Nom des points ») ;
- **Diagramme triangulaire** : cochez trois champs (secteurs d'activité, classes d'âge) ; chaque
  entité est un point placé selon leurs parts, coloré au besoin par une catégorie ;
- **Courbe de Lorenz** : concentration d'un champ, avec l'indice de Gini. « Rapporté à » sert de
  pondération : par exemple le revenu total, pondéré par la population ;
- **Rang-taille** : valeurs classées de la plus grande à la plus petite, axes logarithmiques, avec
  la pente ajustée (valeurs positives seulement).

**Flux** : à partir d'une table de flux (une ligne par origine, destination et valeur), souvent
ajoutée comme table complémentaire. « Diagramme de Sankey » relie les origines aux destinations par
des rubans proportionnels ; « Matrice origine-destination » les croise dans un tableau coloré. Les
valeurs sont sommées par couple ; au-delà de 12 origines ou destinations, les plus petites sont
réunies en « Autres » ; les lignes sans valeur positive sont écartées. Sous le graphique, le Sankey écrit
le total des flux et la matrice un total ; aucun total quand la valeur est un pourcentage ou un taux
(nom ou unité en « % », ou champ déclaré « Taux »). Les flux ne sont pas dessinés sur la carte.

**Deux pyramides superposées** (la seconde en contour noir) : « Comparer deux valeurs de » un champ
(deux territoires, deux années en lignes), ou, pour une pyramide à une ligne par classe, deux autres
champs (deux années en colonnes). En part du total, chaque pyramide est rapportée à son propre total.

**Choisir les lignes tracées.** Pour les barres, pyramides, boîtes et flux, la liste « Lignes tracées »
montre les valeurs de la catégorie (ou les origines et destinations) : décochez celles à écarter, par
exemple un total, un sous-ensemble ou « Inconnu ». Inutile de préparer une autre table. Les lignes écartées
ne sont pas tracées, mais leurs valeurs restent dans les données exportées. Au-delà de 1 000 valeurs, la
liste n'est pas proposée.

**Libellés et valeurs.** Les libellés longs passent à la ligne (barres, Sankey). La matrice nomme ses deux
entrées d'après les champs d'origine et de destination (libellés saisis dans « Champs »). Une courbe écrit
ses valeurs tant qu'elles ne se chevauchent pas, les autres restant au survol.

« Afficher en part du total » donne des pourcentages (par barre pour l'empilé). Les valeurs sont des
sommes sur les entités visibles : le graphique suit le filtre et la sélection. Un graphique dont un
champ n'est plus numérique est marqué ⚠ et bloque l'export.

**Table complémentaire** : dans la section Données, « Ajouter la table » lit une autre couche du projet
(souvent une table sans géométrie, par exemple une pyramide des âges par région) à côté de la couche
principale. Avec une **jointure** (un champ de la table qui correspond à un champ de la couche, par
exemple le code de région), ses graphiques et cartes de chiffres suivent le filtre et la sélection de la
carte ; sans jointure, ils montrent toujours toute la table. Dans les réglages d'un chiffre ou d'un
graphique, la liste « Données » choisit la table. Les champs numériques d'une table complémentaire sont
traités comme des mesures, sans confirmation.

**Table sans géométrie** (classeur, CSV) : le dashboard n'a pas de carte, seulement chiffres,
graphiques et tableau. Pour une couche spatiale, « Pas de carte » dans Représentation fait de même ;
aucune géométrie n'est alors exportée.

#### Les graphiques, en images {#graphiques-en-images}

Les quatorze types de graphiques, puis deux autres affichages (camembert et courbe), tracés par la version 1.0.5
sur les 24 communes fictives du [tutoriel 1](tutoriel-premier-dashboard.md). Les tranches d'âge, les secteurs
d'emploi, les déménagements et la série annuelle sont des données inventées pour ces images. Cliquez une image
pour l'agrandir.

<div class="galerie">
<figure>
<a href="assets/img/graph-bar.png"><img src="assets/img/graph-bar.png" alt="Barres par catégorie : population par région" loading="lazy"></a>
<figcaption><strong>Barres par catégorie</strong>. Un indicateur pour chaque valeur d'un champ.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-fields.png"><img src="assets/img/graph-fields.png" alt="Répartition entre plusieurs champs : emplois par secteur" loading="lazy"></a>
<figcaption><strong>Répartition entre plusieurs champs</strong>. Un champ par domaine.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-stacked.png"><img src="assets/img/graph-stacked.png" alt="Barres empilées : secteurs d'emploi par région" loading="lazy"></a>
<figcaption><strong>Barres empilées</strong>. Une catégorie découpée par plusieurs champs.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-grouped.png"><img src="assets/img/graph-grouped.png" alt="Barres groupées : agriculture et industrie par région" loading="lazy"></a>
<figcaption><strong>Barres groupées</strong>. Les champs côte à côte, pour comparer.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-pyramid.png"><img src="assets/img/graph-pyramid.png" alt="Pyramide des âges, hommes et femmes" loading="lazy"></a>
<figcaption><strong>Pyramide</strong>. Deux côtés, une ligne par classe.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-scatter.png"><img src="assets/img/graph-scatter.png" alt="Nuage de points : revenu médian et chômage" loading="lazy"></a>
<figcaption><strong>Nuage de points</strong>. La relation entre deux champs.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-time.png"><img src="assets/img/graph-time.png" alt="Série temporelle : population de 2014 à 2024" loading="lazy"></a>
<figcaption><strong>Série temporelle</strong>. Une valeur par période.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-histogram.png"><img src="assets/img/graph-histogram.png" alt="Histogramme du taux de chômage" loading="lazy"></a>
<figcaption><strong>Histogramme</strong>. La distribution d'un champ en classes.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-box.png"><img src="assets/img/graph-box.png" alt="Boîtes à moustaches : revenu médian par région" loading="lazy"></a>
<figcaption><strong>Boîtes à moustaches</strong>. Médiane, quartiles et extrêmes par catégorie.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-ternary.png"><img src="assets/img/graph-ternary.png" alt="Diagramme triangulaire des emplois" loading="lazy"></a>
<figcaption><strong>Diagramme triangulaire</strong>. Trois parts qui font un tout.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-lorenz.png"><img src="assets/img/graph-lorenz.png" alt="Courbe de Lorenz de la population" loading="lazy"></a>
<figcaption><strong>Courbe de Lorenz et Gini</strong>. La concentration d'une valeur.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-rank.png"><img src="assets/img/graph-rank.png" alt="Rang-taille des communes" loading="lazy"></a>
<figcaption><strong>Rang-taille</strong>. Valeurs classées, axes logarithmiques.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-sankey.png"><img src="assets/img/graph-sankey.png" alt="Diagramme de Sankey des déménagements" loading="lazy"></a>
<figcaption><strong>Flux : Sankey</strong>. Origines et destinations d'une table de flux.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-matrix.png"><img src="assets/img/graph-matrix.png" alt="Matrice origine-destination" loading="lazy"></a>
<figcaption><strong>Flux : matrice</strong>. La même table, en tableau coloré.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-pie.png"><img src="assets/img/graph-pie.png" alt="Camembert : part de chaque région" loading="lazy"></a>
<figcaption><strong>Affichage en camembert</strong>. Les parts d'un tout, peu nombreuses.</figcaption>
</figure>
<figure>
<a href="assets/img/graph-line.png"><img src="assets/img/graph-line.png" alt="Courbe : hommes par âge" loading="lazy"></a>
<figcaption><strong>Affichage en courbe</strong>. Des catégories ordonnées.</figcaption>
</figure>
</div>

### 6. Dashboard

![Composer : les réglages du dashboard entier](assets/img/t1-08-mise-en-page.png)

Sans élément choisi, le panneau de droite règle l'ensemble : titre, onglet d'accueil (intitulé,
informations clés, texte), disposition de départ, filtres en tête de page et format d'impression.

L'aperçu montre la page telle qu'elle sera exportée, dessinée dans QGIS, sans navigateur. Les tuiles
(carte, chiffres, graphiques, tableau, sources) sont posées sur une grille de 12 colonnes.

**En-tête : logo et marque** (réglages du dashboard entier). « Choisir un logo… » prend une image PNG, JPG
ou SVG (500 Ko au plus), avec un texte alternatif et, si vous le voulez, un nom de marque affiché à côté.
Le logo s'affiche à gauche du titre, dans l'aperçu, la page exportée et à l'impression. Son contenu est copié
dans l'export (`assets/img/`, sous un numéro) : le dashboard reste utilisable hors ligne et le chemin du
fichier n'est pas diffusé. Il est gardé avec le dashboard enregistré, les profils et les modèles. L'extension
ne fournit aucun logo : n'utilisez que des images dont vous avez le droit.

**Glisser un champ.** Sous la structure, « Champs à glisser sur l'aperçu » liste les champs utiles. Déposé sur
l'aperçu (ou validé par Entrée au clavier), un champ ouvre un menu : chiffre, graphique (une barre par entité,
total par catégorie, répartition des valeurs) ou filtre. L'élément est posé à l'endroit du dépôt, ou juste
dessous si la place est prise. Un champ dont le rôle reste à confirmer renvoie à la section Champs.

![Un champ glissé sur l'aperçu : le menu propose ce qu'on peut en faire](assets/img/champ-glisse.png)

**La structure (à gauche).**

- **＋ Ajouter** place un élément dans l'onglet affiché : carte, chiffre clé, chiffre du catalogue,
  graphique, filtre, tableau, titre, texte, image ou logo, groupe, ou une table de données de plus.
  Aucune question n'est posée : des choix par défaut sont faits (jamais un identifiant technique) et les
  réglages de l'élément s'ouvrent à droite. Seule une image demande de choisir son fichier.
- **＋ Onglet** ajoute un onglet ; son nom se saisit à droite. Les boutons ▲ ▼ le déplacent.
- **Dupliquer** et **Supprimer** agissent sur l'élément ou l'onglet choisi. Supprimer un onglet ne
  supprime pas ses éléments : ils passent dans « Hors des onglets ». La légende, les sources, le tableau
  principal et les textes d'accueil ne sont que retirés de l'onglet.
- **Déplacer vers un onglet** envoie les éléments choisis (Ctrl + clic pour plusieurs) dans un autre
  onglet, ou les retire de tout onglet sans les supprimer.

**Les éléments et leurs réglages (à droite).**

- **Filtre** : cochez ses champs et, au besoin, les « Éléments filtrés » (aucun coché : tout l'onglet).
  Chaque élément ne suit que les filtres qui le visent, plus ceux de l'en-tête ; les choix d'un onglet
  restent quand on en change. Avec une table complémentaire, « Données lues » choisit la table : un filtre
  sur elle filtre ses tableaux et graphiques, et la carte ou les graphiques de la couche principale par la
  jointure (une entité reste si une de ses lignes jointes passe).
- **Tableau** : un tableau de lignes de la couche principale ou d'une table complémentaire, avec les
  colonnes cochées (12 au plus). Il suit les filtres de son onglet et la sélection sur la carte (par la
  jointure pour une table complémentaire), et s'exporte en CSV.
- **Groupe** : un cadre avec un titre, posé sous les tuiles. Placez des tuiles entièrement dedans : quand
  on déplace le groupe, elles suivent.
- **Titre, texte, image** : style, alignement et texte, ou image et description (lue par les lecteurs
  d'écran). Images PNG, JPEG, GIF, WebP ou SVG, 2 Mo au plus. Le texte n'est mis en forme qu'avec le style
  « Texte mis en forme ». À l'export, l'image est copiée dans `assets/img/` sous un numéro : ni son nom ni
  son emplacement sur votre poste ne sont diffusés. Une image déplacée ou supprimée depuis bloque
  l'export, avec son nom. Dans un modèle, le chemin des images est noté par rapport au fichier du modèle :
  copiez les images avec le modèle pour les retrouver sur un autre poste.

**Disposer dans l'aperçu.**

- **Mode édition** : glissez une tuile pour la déplacer, son coin inférieur droit pour la
  redimensionner ; flèches du clavier pour déplacer d'une case, Maj + flèches pour la taille.
  « Annuler » / « Rétablir » (Ctrl+Z / Ctrl+Y) et « Disposition par défaut ». Une note signale
  les tuiles qui se chevauchent.
- **Plusieurs tuiles** : Ctrl + clic, ou un cadre tracé à la souris sur la page, pour en choisir
  plusieurs ; Ctrl+A pour toutes. Elles se déplacent ensemble (souris ou flèches) ; « Aligner »
  les aligne à gauche, à droite, en haut ou en bas, leur donne la même largeur ou la même hauteur
  (celle de la dernière tuile cliquée), ou les répartit (trois tuiles au moins). Chaque opération
  s'annule d'un coup.
- **Verrouiller** : une tuile verrouillée (cadenas) ne se déplace plus et ne se redimensionne plus,
  ni à la souris, ni au clavier, ni par « Aligner » ou « Disposition par défaut ».
- **Ajouter** un titre, un texte ou une image (logo, illustration : PNG, JPEG, GIF, WebP ou SVG,
  2 Mo au plus) sur la page affichée. La tuile choisie montre ses propriétés : style (titre ou
  texte), alignement et texte, ou image et description (lue par les lecteurs d'écran) ; « Supprimer
  la tuile » la retire. Le texte est affiché tel quel, sans mise en forme. À l'export, l'image est
  copiée dans `assets/img/` sous un numéro : ni son nom ni son emplacement sur votre poste ne sont
  diffusés. Une image déplacée ou supprimée depuis bloque l'export, avec son nom. Ajout et
  suppression s'annulent par Ctrl+Z. Dans un modèle, le chemin des images est noté par rapport au
  fichier du modèle : copiez les images avec le modèle (même dossier ou sous-dossier) pour les
  retrouver sur un autre poste ; une image introuvable est listée dans le rapport.
- **Mode consultation** : faites glisser la carte, Ctrl + molette pour zoomer, double-clic pour
  recentrer ; un clic sur une entité la sélectionne et les chiffres, graphiques et tableau se
  recalculent, comme dans la page exportée. La barre « Filtres » reprend les filtres de la page :
  liste à cocher avec effectifs, ou intervalle (de… à…) pour un champ numérique de plus de 12
  valeurs. Les entités écartées disparaissent de la carte. Revenir au mode édition efface filtres
  et sélection.
La page exportée reprend la disposition : colonnes proportionnelles à la largeur de la fenêtre,
hauteurs adaptées au contenu. Un graphique ou un tableau qui a moins à montrer que sa tuile rétrécit et
la suite de la page remonte ; un graphique plus long que sa tuile l'agrandit (de 16 rangées au plus) au lieu
de défiler. Les tuiles côte à côte de même hauteur le restent, et un onglet qui a des groupes garde la
disposition dessinée. Sur un écran étroit, les tuiles s'empilent dans l'ordre de lecture.

#### Comparer des cartes

![Trois cartes comparées : deux années, un taux](assets/img/cartes-comparees.png)

Pour mettre côte à côte deux années ou deux variables : « ＋ Ajouter » > « Carte » alors qu'une carte
principale existe. La nouvelle carte prend une variable pas encore cartographiée ; choisissez à droite la
variable et, au besoin, un dénominateur. Elle se place comme les autres tuiles (8 cartes à comparer au
plus) et porte sa propre légende.

- **Même échelle que la carte principale** : mêmes classes et mêmes couleurs, calculées sur les valeurs de
  toutes les cartes à cette échelle ; même surface maximale pour les symboles proportionnels ; mêmes
  catégories. La légende le signale. Avec un style QGIS gradué, ses classes sont appliquées à l'autre
  variable. Décoché : la carte est classée seule (en quantiles si la carte principale a des seuils saisis à
  la main). La case est cochée d'office seulement quand les deux variables mesurent la même chose, à une
  année ou un numéro près (« POP_2009 » et « POP_2019 ») ; sinon à vous de décider.
- **Couleurs** (carte classée seule) : « Automatiques » reprend celles de la carte principale, sauf quand
  celle-ci oppose deux couleurs (une évolution autour de zéro, par exemple) : un nombre ou une part prend
  alors un seul dégradé, et les deux couleurs ne sont reprises que pour des valeurs négatives et positives. Le
  choix peut aussi être imposé.
- Les effectifs des légendes comptent ce que la carte montre (territoire et filtres).
- Chaque carte a son propre zoom ; dans la page exportée, « Lier les vues » les déplace ensemble.
- La sélection d'une entité vaut pour toutes les cartes et les éléments de son onglet, pas pour les
  autres onglets.
- Un filtre posé dans l'onglet peut ne viser qu'une des cartes.
- Il faut une carte principale. Les valeurs comparées sont des champs de la même couche : deux
  années doivent être dans deux colonnes (ou filtrez chaque carte par un champ d'année).

### 7. Export

![Étape Exporter](assets/img/t1-09-export.png)

Avant d'écrire, la page affiche les **champs diffusés**, ceux qui **restent sur votre poste** et
le volume des attributs. Choisissez un dossier vide ou à créer : un dossier non vide est
refusé, rien n'est écrasé, sauf un export précédent de l'extension si vous cochez « Remplacer l'export précédent contenu dans ce dossier » : il n'est remplacé qu'une fois le nouveau écrit. Une copie ZIP peut être ajoutée. « Impression » fixe le format (A4, A3, A5, Lettre US) et
l'orientation utilisés par le bouton « Imprimer » du dashboard.

Après l'export, l'extension relit le dossier et le compare au manifeste. En cas d'écart, elle
retire ce qu'elle vient d'écrire et le signale. Le dashboard est aussi enregistré dans le
projet QGIS (`.qgz`).

**Générer en série.** « Générer en série : un dashboard par » écrit un dossier complet pour chaque valeur d'un
champ (par département, par région…) et une page `index.html` qui les liste ; 200 valeurs au plus. Chaque
dossier ne contient que ses entités et les lignes des tables jointes qui s'y rattachent. Les classes de la
carte sont calculées dossier par dossier : pour comparer les couleurs d'un dossier à l'autre, fixez des seuils
manuels (carte choroplèthe). Une série précédente se régénère au même endroit avec « Remplacer l'export
précédent » ; les dossiers de valeurs disparues sont laissés en place et signalés. La série n'est pas
disponible avec des niveaux géographiques.

<div class="galerie">
<figure>
<a href="assets/img/export-serie.png"><img src="assets/img/export-serie.png" alt="Le champ de la série, à l'étape Exporter" loading="lazy"></a>
<figcaption>Le champ de la série, à l'étape Exporter</figcaption>
</figure>
<figure>
<a href="assets/img/serie-index.png"><img src="assets/img/serie-index.png" alt="La page qui liste les dashboards produits" loading="lazy"></a>
<figcaption>La page qui liste les dashboards produits</figcaption>
</figure>
</div>

**Affichage** : barres (par défaut), camembert (parts d'un tout : barres par catégorie, répartition
entre champs ou barres groupées à une seule série ; au-delà de 15 parts, les plus petites sont regroupées
en « Autres » ; des valeurs qui sont déjà des parts ne sont pas répétées) ou courbe (catégories dans leur
ordre, des années étant remises dans l'ordre du temps ; une ligne par série).

**Nuage de points** (type « Nuage de points ») : un point par entité, placé selon deux champs
numériques (axe horizontal, axe vertical) ; « Nom des points » donne le texte affiché au survol.
Les entités sans l'une des deux valeurs sont écartées ; 5 000 points au plus.

**Série temporelle** (type « Série temporelle ») : une valeur (carte de chiffres ou nombre
d'entités) par année, mois ou jour d'un champ de dates, dans l'ordre du temps, dessinée en
courbe. Le champ doit avoir le rôle « date » (section Champs et nettoyage).

**Filtre temporel** : un filtre sur un champ de dates, en en-tête ou posé dans un onglet, propose
une plage « du … au … » au lieu d'une liste ; les dates sont comparées au jour près.

## Utiliser le dossier exporté

![Un dashboard exporté](assets/img/t1-10-dashboard-main.png)

**Chercher et comparer une entité.** Au-delà de 30 entités, la liste en haut de la carte devient un champ de
recherche par nom ; la carte se déplace sur l'entité trouvée. Une entité choisie (clic, liste ou recherche) fait
apparaître le bouton **Fiche** : ses chiffres à côté de ceux de l'ensemble, avec son rang et sa part du total,
à imprimer par « Imprimer la fiche ».

<div class="galerie">
<figure>
<a href="assets/img/recherche.png"><img src="assets/img/recherche.png" alt="La recherche par nom" loading="lazy"></a>
<figcaption>La recherche par nom</figcaption>
</figure>
<figure>
<a href="assets/img/fiche-entite.png"><img src="assets/img/fiche-entite.png" alt="La fiche d'une commune" loading="lazy"></a>
<figcaption>La fiche d'une commune</figcaption>
</figure>
</div>

Avec des niveaux géographiques, le bouton **Fiche** est à côté des listes de territoire : il vaut pour le
territoire choisi (région, département…), classé parmi ceux de son niveau, ou pour l'entité cliquée sur la
carte. La fiche d'un territoire regroupant plusieurs entités ne montre que les chiffres du dashboard : les
autres colonnes du tableau (parts, taux) ne se cumulent pas.

![La fiche d'une région, classée parmi les régions](assets/img/fiche-territoire.png)

Ouvrez `index.html` par double-clic. Les **onglets** (flèches gauche et droite au clavier) changent
de page ; l'adresse `index.html#analysis` ouvre directement un onglet. Sans la souris, la liste « Toutes les
entités » en haut de la carte choisit une entité comme le ferait un clic (avec des niveaux géographiques,
les listes de territoire en tiennent lieu). La molette fait défiler la page, même
au-dessus d'une carte : **Ctrl** (⌘ sur Mac) **+ molette** zoome, comme la molette seule sur une carte
agrandie. Le **clic sur une entité** la sélectionne : indicateurs et
tableau suivent. Le **filtre** restreint tout. « Réinitialiser » rétablit la vue. Le tableau
affiche 100 lignes au plus.

Quand toutes les tuiles d'un onglet citent la même source, elle est écrite une fois en bas de l'onglet. Sur un
écran large, la carte sans rien sous elle reste visible pendant que la colonne voisine défile.

Chaque bloc est une **tuile** avec son titre, sa ligne de source et ses actions : « Recentrer » et
« Agrandir » pour la carte (Échap pour réduire), « Tableau » pour lire un graphique en tableau. Le bouton
**⋯** ouvre le menu des exports de la tuile : « Image de la carte (SVG) » (la vue affichée, avec sa légende),
et pour un graphique « Données (CSV, tableur) », « Image vectorielle (SVG) » ou « Image (PNG) ». Le CSV
(séparateur « ; », UTF-8) s'ouvre directement dans un tableur ; celui d'un tableau contient toutes les lignes.
« Agrandir » redessine un graphique à la taille de l'écran. Les unités se renseignent dans l'éditeur : champ
« Unité » d'une carte de chiffres ou d'un graphique. La légende est posée sur la carte. « Imprimer » produit une
version papier sans filtres ni boutons.

**Lire sans la couleur ni la souris.** Le bouton « Motifs » de l'en-tête ajoute motifs et contours aux classes
et aux séries, sur les cartes, les légendes et les graphiques ; il est actif d'office quand le système demande
plus de contraste. Les listes « Lire l'infobulle » ouvrent sans survol l'infobulle d'une entité de couche
superposée, ou d'une unité d'un niveau géographique. Limites : les groupes d'un nuage de points ne se
distinguent encore que par la couleur, et les images de carte exportées en SVG n'ont pas de motifs.

Pour partager, copiez le dossier entier (ou le ZIP) : tout est dedans. Le fichier
`geodashboard-export.json` liste chaque fichier avec son empreinte SHA-256.

Le menu « ⋯ » d'une tuile réunit ses exports :

![Menu d'export d'un graphique](assets/img/menu-export.png)

## Ce qui quitte votre poste

Seuls les champs listés avant l'export sont écrits, avec les géométries (reprojetées en WGS 84
et simplifiées). Le texte de vos données est affiché comme du texte, jamais exécuté. Les
chemins locaux ne sont pas écrits. Le dossier contient la bibliothèque Leaflet (BSD-2,
licence incluse) et aucune requête réseau.

Attention : les géométries sont simplifiées (tolérance d'un cinq-millième de la diagonale de
l'emprise, réglage non exposé). Les limites sont conservées entre voisines, mais le tracé n'est
plus celui de la source.

## Limites connues

- L'aperçu dans QGIS n'empile pas les tuiles comme sur un écran étroit : seule la page
  exportée le fait.
- L'export se fait en arrière-plan avec une barre de progression et un bouton « Annuler l'export » ; une annulation
  ne laisse aucun fichier. L'étape de simplification des contours n'est pas interruptible : l'annulation peut
  mettre quelques secondes à prendre effet sur une grosse couche. Le dialogue ne permet pas de revenir en
  arrière pendant l'export, et sa fermeture annule l'export.
- Mesures de performance faites sur données synthétiques (10 000 entités : interface prête en
  moins de 2 s sur Edge), pas sur vos données.
- Deux langues : français et anglais. La documentation en ligne est en français.

## En cas de problème

| Message | Cause probable |
|---|---|
| « couche sans géométrie » / « lignes hors du MVP » | Couche non cartographiable ici |
| « Confirmez d'abord le rôle de … » | Cochez « Confirmé » (section Champs et nettoyage) |
| « le dossier … existe et n'est pas vide » | Choisissez un dossier vide ou nouveau |
| « modalités : au plus 12 » | Trop de catégories pour une carte par catégories |
| « classe(s) vide(s) » | Valeurs trop répétées pour ce nombre de classes : en demander moins |
| « contrôle de l'export en échec » | Le dossier ne correspond pas au manifeste ; rien n'est conservé |


## Couches statistiques décrites par un profil

![Un dashboard proposé à partir de tables statistiques (exemple fictif)](assets/img/t2-dashboard-main.png)

Accueil > « À partir de couches statistiques » : cochez les couches reconnues, choisissez au besoin un profil
(titres, onglets, traductions) et un dossier de sortie vide, puis « Proposer un dashboard ». « Préparer les
couches seulement » ajoute au projet des couches lisibles, un champ par statistique.

Les règles de lecture se créent sans écrire de code : « Gérer les profils… » > « Nouvelles règles de
lecture… », à partir d'une couche (une colonne par statistique, ou des emplacements numérotés). Une curation
(`curation.json`) et une table de traductions (`curation_libelles.csv`) règlent titres, onglets, graphiques,
chiffres et libellés ; « Importer… » les ajoute à un profil. Format détaillé : `docs/profils.md`.
