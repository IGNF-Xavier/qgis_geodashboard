# H. Feuille de route

Les tailles (S, M, L) sont relatives ; aucune durée n'est engagée.

## Jalon 0 : prototypes (avant le MVP)

| Prototype | Question | Réussite | Taille |
|---|---|---|---|
| P1 Performance | Le dossier HTML tient-il 10 000 polygones ? | Mesures d'ouverture, de filtrage et de poids sur 1 000, 10 000 et 50 000 entités ; seuils fixés ensemble | S |
| P2 QGIS 4 | Squelette de plugin chargé sur 3.44 et 4.4 | Chargement et déchargement sans erreur | S |
| P3 Classification | Les classes calculées dans QGIS sont-elles reproduites à l'identique en HTML ? | Mêmes effectifs par classe, bornes et nulls compris | S |

Si P1 échoue à 10 000 entités : étudier MapLibre et les tuiles vectorielles, ce qui
imposerait un serveur HTTP et remettrait en cause l'ouverture par double-clic.

**P1 réalisé** : 10 000 polygones tenus avec simplification sur le poste de mesure
([résultats](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p1_export_perf/README.md)). **P3 réalisé** : règle d'attribution des classes validée, trois pièges identifiés
([résultats](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p3_classification/README.md)). **P2 réalisé** : squelette chargé et déchargé sur QGIS 3.44 et 4.4
([résultats](https://github.com/IGNF-Xavier/qgis_geodashboard/blob/main/prototypes/p2_qgis4/README.md)) ; P3 rejoué sur 4.4 sans changement de règle.

## Jalon 1 : MVP

| Étape | Contenu | Taille |
|---|---|---|
| 1.1 | Modèle, format de configuration, migrations (**fait**) | S |
| 1.2 | Profilage et règles (**fait**, avec indicateurs et attribution des classes) | M |
| 1.3 | Lecture des couches, classification, tâches (**fait** ; géométries reportées à 1.4) | M |
| 1.4 | Export HTML et moteur web (**fait** ; polices et cartes de fond hors MVP) | L |
| 1.5 | Assistant (**fait**, quatre pages ; pas d'aperçu intégré) | M |
| 1.6 | Sécurité de l'export, manifeste, adaptateur factice (**fait**) | S |
| 1.7 | Documentation utilisateur, ZIP installable (**fait**) | S |

L'ordre produit une chaîne testable sans interface dès l'étape 1.4.

## V1

Catalogue d'indicateurs, profils réutilisables, bibliothèque de templates,
plusieurs dashboards, adaptateurs spécialisés (extensions séparées), algorithme Processing.

## V2

Constructeur visuel, filtres croisés avancés, comparaisons, temporel, PDF et images,
publication web.

## V3

Recommandations avancées, production automatisée, catalogues partagés, travail
collaboratif.

## Livrables du §24 encore à produire

Cahier des charges fonctionnel consolidé, catalogue cartographique et maquettes
d'interface : après validation des décisions, avant l'étape 1.1.
