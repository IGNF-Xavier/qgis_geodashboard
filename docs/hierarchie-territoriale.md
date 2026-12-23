---
title: "Niveaux géographiques (filtre imbriqué)"
---

# Niveaux géographiques

Un dashboard peut descendre d'un ensemble (pays) vers ses régions, ses départements, ses communes, puis
remonter. La carte montre le niveau affiché ; les chiffres, graphiques, tableaux et filtres portent sur le
territoire choisi ; un fil d'Ariane permet de revenir. Les noms et le nombre de niveaux sont libres :
gouvernorat, district et sous-district se déclarent de la même façon.

## Construire la donnée source

Une couche polygones (ou points) **par niveau**, dans le même projet QGIS, de préférence dans un même
GeoPackage et avec le même système de coordonnées.

| Couche | Ce qu'elle contient |
|---|---|
| La plus fine (communes) | un champ **nom**, un champ **code du parent** par chemin, et **les valeurs de base** (effectifs, surfaces, numérateurs et dénominateurs) |
| Chaque niveau au-dessus | un champ **code** (unique dans le niveau), un champ **nom** ; sauf le premier niveau d'un chemin, un champ **code du parent** (facultatif si la couche la plus fine le porte) |

Règles :

- Les codes sont comparés comme du texte : gardez les zéros (`01`, `2A`). Un code vide ou répété dans un
  niveau bloque l'export.
- Les valeurs additives (population, surface, montants) ne se saisissent qu'au niveau le plus fin : les niveaux
  supérieurs sont calculés.
- Les taux et densités se calculent comme **somme des numérateurs / somme des dénominateurs** (chiffre de
  type « Rapport »), jamais comme une moyenne de taux.
- Les valeurs qu'on ne peut pas calculer (médiane de revenu, taux officiel, classement) sont portées par la
  couche de chaque niveau, **sous le même nom de champ**, et cochées « à ne pas additionner ». Sans valeur
  fournie, le dashboard affiche « — » et le dit.

### Tous les codes dans la couche la plus fine

Si la table des communes porte aussi le code du département **et de la région**, les couches supérieures n'ont
besoin que d'un code, d'un nom et de leurs contours. Le parent d'un département est alors lu chez ses
communes : dans la colonne « Par le champ », c'est le choix « `code_region` (de la couche lue) », que
l'assistant propose quand la couche du niveau n'a pas de champ parent.

Si les communes d'un même département citent deux régions différentes, l'export le signale et rattache le
département à la plus fréquente : corrigez la donnée. Une unité sans aucune commune ne peut pas être rattachée
de cette façon ; comme elle n'apparaît ni sur la carte ni dans les listes, cela ne se voit que dans la
vérification.

### Niveau absent

- Un niveau qui n'existe pas dans un pays : ne le déclarez pas.
- Une unité sans parent (commune sans intercommunalité, code vide) : elle est regroupée sous
  « Sans intercommunalité ». Rien ne disparaît des totaux.

### Découpages qui ne s'emboîtent pas

Une intercommunalité peut s'étendre sur plusieurs départements. Déclarez alors un **second chemin** :
`Région > Département > Commune` d'un côté, `Intercommunalité > Commune` de l'autre. L'utilisateur choisit le
découpage en tête du dashboard ; les totaux sont exacts dans les deux.

## Déclarer les niveaux avec l'assistant

Choisissez la couche **la plus fine**, lisez les données (étape « Données »), puis ouvrez **Assistant des
niveaux géographiques…**.

**1. Les couches.** Les couches de surfaces du projet sont listées ; celles qui recouvrent la couche lue avec
moins d'entités sont déjà cochées. Rangez-les du plus grand au plus petit avec « Monter » et « Descendre »,
nommez chaque niveau, et mettez en « second chemin » un découpage qui ne s'emboîte pas.

![Assistant, les couches](assets/img/assistant-couches.png)

**2. Les rattachements.** Les champs code et nom sont proposés d'après leurs valeurs, ainsi que le champ qui
désigne le parent. La colonne « Retrouvées » compte les unités dont le parent existe : « 24 / 24 » est
complet, « 20 / 24 » veut dire que quatre unités n'en ont pas. Si la couche du niveau n'a pas de champ parent,
un champ « (de la couche lue) » est proposé quand il porte les bons codes ; sinon choisissez « (d'après la
géométrie) » : le parent est le contour qui contient un point intérieur de l'unité. Vos couches ne sont pas
modifiées.

![Assistant, les rattachements](assets/img/assistant-rattachements.png)

**3. Les valeurs à ne pas additionner.** Les champs dont le nom évoque une médiane ou un taux sont cochés ;
corrigez au besoin.

![Assistant, les valeurs](assets/img/assistant-valeurs.png)

**4. Vérification.** Effectifs par niveau, exemple de descente, codes en double ou vides (qui bloquent),
parents introuvables. « Appliquer » remplit la déclaration.

![Assistant, la vérification](assets/img/assistant-verification.png)

### À la main

Le tableau « Niveaux géographiques (filtre imbriqué) », sous le bouton, montre la déclaration et permet de la
modifier : une ligne par niveau, **du plus grand au plus petit** (chemin, couche, nom, champs code, nom et
parent), puis le nom de l'ensemble, le niveau le plus fin et ses champs, les valeurs à ne pas additionner.
« Vérifier les codes » liste les problèmes. Relancer l'assistant reprend ce qui est déjà déclaré.

![Déclaration des niveaux](assets/img/niveaux-declaration.png)

## Exemple fictif

[niveaux_exemple.gpkg](assets/data/niveaux_exemple.gpkg) contient quatre couches inventées : `regions`,
`departements`, `intercommunalites` et `communes` (24 communes, dont 4 sans intercommunalité).

| Réglage | Valeur |
|---|---|
| Couche lue | `communes` |
| Chemin principal | `regions` (code `code`, nom `nom`), puis `departements` (parent `code_region`) |
| Second chemin | `intercommunalites` |
| Champs de `communes` | nom `NOM`, parents `code_departement` et `code_epci` |
| À ne pas additionner | `REVENU_MEDIAN` (fourni par `regions` et `departements`) |

## Ce que fait le dashboard exporté

- En tête de page, **une liste par niveau** (Région, Département, Commune…) : chacune ne propose que les
  unités du choix fait au-dessus. On peut choisir directement un département ; une liste qui dépasserait
  1 000 valeurs attend que le niveau au-dessus soit choisi. Choisir une commune limite tout le dashboard à
  cette commune.
- Cliquer une unité de la carte descend aussi d'un niveau. Le zoom ne change pas de niveau.
- Les cartes à comparer suivent le même niveau et le même territoire, avec leurs propres valeurs.
- Le bouton **Fiche**, à côté des listes, compare le territoire choisi à l'ensemble, avec son rang parmi ceux de
  son niveau.
- Les listes n'apparaissent que dans les onglets qu'elles changent (pas sur des tables nationales sans jointure).
- Les unités « Sans… », qui n'ont pas de contour, se choisissent dans la liste.
- « ‹ Remonter », le fil d'Ariane et le bouton Précédent du navigateur reviennent en arrière ; l'adresse de la
  page garde le territoire.
- Un graphique « par nom » montre les unités du niveau affiché. Les listes des filtres ne proposent que les
  valeurs présentes dans le territoire, et en affichent au plus 1 000 à la fois (la recherche trouve les
  autres).
- Au-delà de 2 000 unités fines, leurs contours sont découpés par parent et chargés à la demande : copiez
  toujours le dossier exporté en entier.

![Les listes de territoire et le bouton Fiche](assets/img/niveaux-listes.png)

## Limites

- Carte : aplats de couleurs, catégories ou cercles proportionnels. Les couleurs de chaque niveau sont
  classées sur toutes ses unités ; elles ne changent pas sous un filtre.
- L'aperçu dans QGIS montre le niveau le plus fin ; la navigation s'essaie avec « Aperçu » (navigateur).
- Au-delà de 2 000 unités fines, les cartes à comparer ne sont pas disponibles.
- Essai de volume : 35 150 unités fines fictives (carrés), 13 et 100 unités au-dessus : export 10 s, 7,5 Mo,
  ouverture 0,5 s et descente dans un département 50 ms sur un poste portable (Chrome). Des contours réels
  détaillés seront plus lourds.
