---
title: Guide : prise en main
---

# Guide : prise en main

Version 1.1.3, expérimentale. Ce guide décrit ce que l'extension fait aujourd'hui, y compris
ses limites. Il n'a pas été relu par une personne extérieure au projet.

**Aide intégrée.** Ce guide est aussi dans l'éditeur : le bouton « Aide » (ou la touche F1) ouvre un volet à
droite, qui affiche le chapitre de la section ouverte. Le sommaire permet de changer de chapitre, et la
zone de recherche trouve un mot dans tout le guide. Le volet reste ouvert ou fermé d'une session à l'autre.

> **Pas à pas** : [tutoriel 1](tutoriel-premier-dashboard.md), [tutoriel 2](tutoriel-tables-statistiques.md). **Un réglage précis** : [aide-mémoire](reference-editeur.md).

## À quoi sert l'extension

À partir d'**une couche** de polygones ou de points de votre projet QGIS, elle produit un
**dossier** que vous ouvrez par double-clic dans un navigateur : une carte, des indicateurs,
un filtre, un graphique et un tableau. Le dossier fonctionne hors ligne et n'a besoin ni de
QGIS ni d'internet. Il n'y a pas de fond de carte.

Ne sont pas pris en charge : les lignes, les rasters, l'export PDF (utilisez « Imprimer ») et la publication
en ligne intégrée. Une seule couche porte la carte ; d'autres tables peuvent l'accompagner, avec une jointure.

## Les chapitres

| Chapitre | On y trouve |
|---|---|
| [Données et champs](guide-donnees.md) | lire la couche, niveaux, rôles, valeurs manquantes, qualité |
| [La carte](guide-carte.md) | variable, représentations, classification, couches superposées |
| [Chiffres et graphiques](guide-chiffres-graphiques.md) | chiffres clés, évolution, types de graphiques |
| [Mise en page et export](guide-mise-en-page.md) | onglets, filtres, grille, impression, export, séries |

## Accueil

![L'accueil](assets/img/accueil.png)

La fenêtre s'ouvre sur un accueil : des cartes illustrées pour créer un dashboard ou l'essayer, puis
« Reprendre » et « Profils ».

- **Créer un dashboard** : « À partir d'une couche » ; « À partir de couches statistiques » (des tables que
  reconnaît un profil) ; « Essayer : communes fictives » et « Essayer : statistiques fictives », qui chargent
  des données inventées et ouvrent un dashboard prêt à modifier.
- **Reprendre** : « Ouvrir » le dashboard enregistré dans le projet, le « Réexporter » à la place du précédent
  export, ou « Ouvrir un dossier de travail… ».
- **Profils** : « Gérer les profils… ».

**Fermer l'éditeur.** S'il reste des réglages non enregistrés, l'éditeur demande avant de fermer :
enregistrer dans le projet, abandonner ou annuler. « Reprendre » ne s'applique qu'à la couche du dashboard ;
si son fichier a été déplacé, renommé ou supprimé, l'accueil le dit : rétablissez la source dans QGIS.
Un dashboard écrit par une version plus récente peut porter des réglages inconnus : ils sont nommés à la
reprise et perdus au prochain enregistrement.

## L'écran de travail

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

## Travailler dans QGIS pendant ce temps

L'éditeur est une fenêtre à part : il ne bloque pas QGIS. Vous pouvez le réduire, passer derrière, filtrer ou
corriger vos couches ; l'icône de l'extension le ramène devant. Il suit le projet :

- une couche **ajoutée** apparaît dans ses listes, sans toucher à vos réglages ;
- une couche lue **modifiée** (saisie, filtre de couche, rechargement) affiche un bandeau avec « Relire les
  données » : l'aperçu montre les anciennes valeurs tant que vous n'avez pas relu, l'export relit toujours.
  À la relecture, les rôles et les choix faits restent, même si le filtre ne laisse qu'une seule valeur ;
- une couche **retirée** emporte ce qui s'appuyait sur elle, et l'éditeur le dit ;
- avant de **fermer ou remplacer le projet**, ou de **quitter QGIS**, il demande que faire d'un travail non
  enregistré. À la fermeture du projet, c'est la dernière occasion d'en faire un dossier de travail : la
  question revient tant qu'il n'est ni enregistré ni abandonné, et une table liée déjà retirée du projet
  n'empêche pas l'enregistrement (ses données n'y sont pas recopiées).

## Profils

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
