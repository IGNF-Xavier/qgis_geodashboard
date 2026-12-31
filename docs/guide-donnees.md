---
title: Données et champs
---

# Données et champs

## 1. Données

![Étape Données, après la lecture de la couche](assets/img/t1-02-donnees-lues.png)

Choisissez la couche. L'extension indique le nombre d'entités, de champs, le système de
coordonnées et les problèmes bloquants (couche invalide, sans géométrie, de lignes, vide).
« Lire les données » charge les valeurs en arrière-plan (60 champs au plus). Votre couche
n'est jamais modifiée.

### Décrire ses données (facultatif)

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

### Niveaux géographiques (filtre imbriqué)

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

## 2. Champs et nettoyage

![Champs : rôles et libellés](assets/img/t1-04-champs-confirmes.png)

Chaque champ reçoit un **rôle** proposé, avec la raison : identifiant, code, nom, catégorie,
effectif, taux, mesure, date ou « ignorer ». Les propositions peu sûres sont marquées « à
confirmer ». Les unités ne sont jamais devinées. La proposition lit le nom du champ et son alias
QGIS, avec des mots français, anglais, espagnols, portugais et allemands.

Un texte vide ou fait seulement d'espaces compte comme une valeur absente, comme NULL : une seule
ligne « (vide) » dans les filtres et les graphiques. Un champ sans aucune valeur ne donne pas de
filtre.

Cochez « Confirmé » quand le rôle vous convient ; modifier le rôle coche la case. Un champ à
confirmer ne peut pas être cartographié tant qu'il n'est pas confirmé : l'aperçu reste entier,
mais la carte attend la confirmation et le dit.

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

### Champs calculés et totaux de tables liées

![Une expression et le total d'une table liée](assets/img/champs-calcules.png)

Le bouton « Champs calculés… » ajoute à la couche lue des champs qui s'utilisent comme les autres : carte,
chiffres, graphiques, filtres, tableau, export. La couche n'est **pas modifiée** : les valeurs sont calculées
à chaque lecture et à chaque export, et seule la définition est enregistrée avec le dashboard.

- **Une expression** QGIS, saisie ou composée avec le constructeur d'expression : `"actifs" / "pop" * 100`,
  `$area / 10000`, `if("pop" > 2000, 'urbain', 'rural')`, `"pop" / sum("pop")`.
- **Le total d'une table liée** (relation 1-N) : pour chaque entité, le nombre de lignes d'une autre couche
  du projet qui la désignent, ou la somme, la moyenne, le minimum ou le maximum d'un de leurs champs
  (les écoles d'une commune, les logements d'un quartier). Si le projet QGIS définit une **relation** vers la
  couche, elle est préremplie ; sinon, choisissez les deux champs qui se correspondent. Une entité sans ligne
  compte zéro (nombre, somme) ou « sans donnée » (moyenne, minimum, maximum).

Un champ nouveau reçoit un rôle proposé, à confirmer comme les autres. Retirer un champ retire du dashboard
ce qui l'utilisait, et la liste en est donnée. Un champ impossible à calculer (table retirée, champ renommé)
est expliqué sous le bouton, et l'export s'arrête s'il en a besoin. Une table liée retirée du projet est
signalée aussitôt par un bandeau.

À savoir : les champs calculés portent sur la couche principale ; une expression ne lit pas un autre champ
calculé ; les valeurs sont calculées dans la fenêtre, avant la lecture, ce qui se sent sur une grosse
couche. Préférez un total de table liée à `relation_aggregate` ou `aggregate` : il est plus rapide et le
dossier de travail emporte la table avec lui.

### Rapport de qualité des données

![Rapport de qualité des données](assets/img/rapport-qualite.png)

Le bouton « Rapport de qualité des données… » est au bas de l'étape Champs et nettoyage. En un clic, toutes les couches lues sont
contrôlées telles qu'elles sont : champs vides ou incomplets, codes et textes d'absence, nombres en texte,
totaux et lignes de total incohérents, pourcentages hors de 0 à 100, lignes, noms et codes en double,
géométries absentes, non valides ou identiques, système de coordonnées, couches sans source (mentions, champ
de citation ou métadonnées), champs sans unité ou sans année. Chaque constat donne sa gravité, les couches
concernées, l'effet sur le dashboard et une action proposée. « Exporter » l'enregistre en page HTML
imprimable ou en CSV pour un tableur. Rien n'est modifié. Ces contrôles ne remplacent pas la relecture par le
producteur, et un constat peut être voulu.
