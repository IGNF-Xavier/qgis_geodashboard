/* Prototype P3 : trois façons d'attribuer une classe à une valeur dans le navigateur.
 * `ranges` : [[bas, haut], ...] tel que calculé par QGIS. Renvoie l'indice de classe,
 * ou null si la valeur est absente ou hors de toutes les classes.
 */
"use strict";

/** P1 : « v >= borne » sur les bornes intérieures. Une valeur égale à une borne
 *  commune est rangée dans la classe supérieure. */
function assignAtLeast(ranges) {
  var inner = ranges.slice(0, -1).map(function (r) { return r[1]; });
  return function (v) {
    if (v === null || v === undefined) return null;
    var k = 0;
    while (k < inner.length && v >= inner[k]) k++;
    return k;
  };
}

/** Règle observée sur le rendu de QGIS : première classe telle que bas <= v <= haut. */
function assignFirstMatch(ranges) {
  return function (v) {
    if (v === null || v === undefined) return null;
    for (var i = 0; i < ranges.length; i++) {
      if (ranges[i][0] <= v && v <= ranges[i][1]) return i;
    }
    return null;
  };
}

/** Variante : mêmes règles, bornes arrondies à 6 décimales avant écriture du JSON. */
function assignFirstMatchRounded(ranges) {
  var rounded = ranges.map(function (r) {
    return [Number(r[0].toFixed(6)), Number(r[1].toFixed(6))];
  });
  return assignFirstMatch(rounded);
}

module.exports = {
  atLeast: assignAtLeast,
  firstMatch: assignFirstMatch,
  firstMatchRounded: assignFirstMatchRounded
};
