# P3 : classification QGIS et navigateur

Code jetable, destiné à répondre à une question.

## Question

Les classes calculées par QGIS sont-elles reproduites à l'identique dans le HTML
exporté, nulls compris ?

## Réponse

**Oui, avec une règle précise.** Le navigateur doit attribuer à une valeur la
**première** classe telle que `bas <= valeur <= haut`. Cette règle reproduit le rendu
gradué de QGIS pour les 894 000 valeurs testées (298 cas × 3 000 valeurs), sans
aucun écart.

Trois pièges ont été trouvés. Les deux premiers sont à traiter dans le code d'export.

1. **Une valeur égale à une borne commune** va dans la classe **inférieure**. La règle
   « valeur >= borne » du prototype P1 la range dans la classe supérieure : 96 cas et
   92 148 valeurs fausses, dont 73 566 sur une borne (cas typique : des entiers).
2. **QGIS compte les NULL comme des zéros** pour les quantiles et Jenks (3.44.16).
   Avec 30 % de nulls, la première classe des quantiles devient [0 ; 6,2] au lieu de
   [0,6 ; 8,0], et les autres bornes se décalent. L'intervalle égal n'est pas touché.
   Classer les seules valeurs non nulles supprime le décalage. Les entités nulles
   n'ont aucun symbole dans le rendu de QGIS (vérifié par le chemin réel du rendu).
3. **Arrondir les bornes** (6 décimales) dans le JSON donne une classe fausse dans
   152 cas. Les bornes doivent être écrites à pleine précision.

## Rejeu sur QGIS 4.4.0

Les mêmes 306 cas, relancés sur [QGIS 4.4.0](results_qgis4.json) :

- La règle « première classe telle que `bas <= valeur <= haut` » reste exacte (0 écart).
- Les **NULL restent comptés comme des zéros** pour quantiles et Jenks : le piège 2 
  vaut aussi pour 4.4.
- Bornes et classes attribuées identiques à 3.44 dans 297 cas sur 298 (ceux qui aboutissent).
  L'écart : `Pretty` sur une valeur constante donne 0 classe en 3.44 et 1 classe en 4.4.
- Les 8 échecs (bornes NaN) sont les mêmes.

## Autres comportements de QGIS à gérer

| Constat | Ampleur |
|---|---|
| Classes vides | 54 cas sur 298 (valeurs peu nombreuses ou à égalités) |
| Classes de largeur nulle | 29 cas |
| Moins de classes que demandé | 52 cas, uniquement `Pretty` et `Logarithmic` |
| `StdDev` : nombre de classes imposé par les données | de 1 à 6 |
| Valeurs sans classe dans QGIS | 8 cas : `Logarithmic` avec zéros ou valeur constante, `Pretty` avec valeur constante ou très petite échelle |
| Bornes NaN, non écrivables en JSON | 8 cas : `Logarithmic` avec valeurs négatives, `StdDev` avec valeur constante |
| Jenks | Résultat identique sur 3 exécutions, à 3 000 et 20 000 valeurs |

Conséquences : prévoir une classe explicite « sans donnée », lire le nombre de classes
réellement calculé, et refuser ou signaler les combinaisons qui produisent des NaN.

## Limites

- Données synthétiques ; 13 profils de valeurs, 3 000 valeurs chacun, 3, 5 et 7 classes.
- La vérité est la décision du rendu gradué de QGIS (`symbolForValue`), pas des pixels
  dessinés. Deux versions : QGIS 3.44.16 et 4.4.0 (voir ci-dessous).
- Seul le **calcul des bornes** est fait par QGIS ; le navigateur n'a que l'attribution.
- Le déterminisme de Jenks n'est vérifié que sur une même machine.

Résultats agrégés : [results.json](results.json).

## Reproduire

```powershell
& "C:\Program Files\QGIS 3.44.16\bin\python-qgis-ltr.bat" prototypes\p3_classification\gen_cases.py $env:TEMP\cases.json
```

```powershell
node prototypes\p3_classification\check.mjs $env:TEMP\cases.json
```
