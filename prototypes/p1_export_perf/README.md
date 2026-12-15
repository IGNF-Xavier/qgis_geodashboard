# P1 : performance de l'export HTML

Code jetable, destiné à répondre à une question, pas à être repris tel quel.

## Question

L'export en dossier, ouvert par double-clic, tient-il 10 000 polygones ?

## Réponse

**Oui sur le poste de mesure**, avec géométries simplifiées : affichage en 2 s, filtre
en moins de 0,1 s, changement de zoom en 0,6 s.

**Le découpage en plusieurs fichiers n'accélère pas la page.** À données égales,
fichier unique et dossier donnent des temps comparables. Ce qui compte est le nombre
de sommets et d'entités.

## Mesures

Edge 158 sans fenêtre, ouverture en `file://`, Ryzen 5 5500U, 15 Go, graphiques
Radeon intégrés, fenêtre 1366 × 768. Médiane de 3 essais.

| Entités | Variante | Sommets | Poids | Affichage | Filtre | Retrait du filtre | Zoom | Mémoire JS |
|---|---|---|---|---|---|---|---|---|
| 1 000 | fichier unique | 101 000 | 2,4 Mo | 1,1 s | 33 ms | 34 ms | 0,10 s | 47 Mo |
| 1 000 | dossier | 101 000 | 2,4 Mo | 0,9 s | 34 ms | 39 ms | 0,12 s | 47 Mo |
| 1 000 | dossier simplifié | 90 000 | 2,0 Mo | 1,1 s | 33 ms | 36 ms | 0,11 s | 28 Mo |
| 10 000 | fichier unique | 1 010 000 | 23 Mo | 2,2 s | 69 ms | 114 ms | 1,0 s | 561 Mo |
| 10 000 | dossier | 1 010 000 | 23 Mo | 2,6 s | 73 ms | 120 ms | 1,0 s | 503 Mo |
| 10 000 | **dossier simplifié** | 441 000 | 10 Mo | **2,0 s** | 86 ms | 159 ms | **0,6 s** | 394 Mo |
| 50 000 | fichier unique (1 essai) | 5 050 000 | 113 Mo | 10,6 s | 244 ms | 492 ms | 4,8 s | 2,3 Go |
| 50 000 | dossier | 5 050 000 | 113 Mo | 9,5 s | 216 ms | 443 ms | 4,6 s | 2,3 Go |
| 50 000 | dossier simplifié | 630 000 | 18 Mo | 2,6 s | 198 ms | 470 ms | 1,1 s | 488 Mo |

- Les valeurs proches de 33 ms sont le plancher de la mesure (deux images à 60 Hz).
  Le clic sur la carte est à ce plancher dans tous les cas.
- Aucune requête réseau et aucune erreur JavaScript sur les mesures abouties.
- Le fichier unique à 50 000 entités a dépassé 180 s au premier essai, puis abouti
  en 10,6 s à la relance. Cause non établie.
- Données brutes : [results.json](results.json).

## Limites

- Données **synthétiques** : environ 100 sommets par polygone. Des limites réelles
  peuvent être bien plus détaillées.
- Simplification à tolérance fixe (200 m) : à 50 000 entités les polygones, plus
  petits, tombent à 13 sommets en moyenne. Le gain est alors obtenu au prix d'un
  détail visible au zoom. La tolérance doit dépendre de l'échelle des données.
- La continuité des limites après simplification n'a pas été contrôlée
  (`simplifyCoverageVW` est prévu pour la préserver).
- Non mesurés : Firefox, Chrome, déplacement et survol de la carte, poste plus
  modeste, couches de points, données réelles.
- Le graphique est en HTML simple : ECharts n'est pas inclus.

## Reproduire

Depuis la racine du dépôt, avec QGIS 3.44 et Node 20 :

```powershell
& "C:\Program Files\QGIS 3.44.16\bin\python-qgis-ltr.bat" prototypes\p1_export_perf\generate.py $env:TEMP\p1
```

```powershell
node --experimental-websocket prototypes\p1_export_perf\bench.mjs "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" $env:TEMP\p1
```

La mesure complète dépasse 10 minutes.
