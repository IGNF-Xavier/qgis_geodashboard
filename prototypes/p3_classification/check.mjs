// Prototype P3 : compare les classes du navigateur à celles du rendu de QGIS.
// node check.mjs cases.json
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const candidates = require("./classify.js");
const data = JSON.parse(readFileSync(process.argv[2], "utf8"));

const rows = [];
for (const c of data.cases) {
  const row = { profile: c.profile, mode: c.mode, method: c.method, n: c.n };
  if (c.error) { row.error = c.error; rows.push(row); continue; }
  const values = data.profiles[c.profile];
  const present = values.filter((v) => v !== null);
  const low = Math.min(...present), high = Math.max(...present);
  row.classes = c.ranges.length;
  row.empty_classes = c.ranges.filter((r, i) => !c.truth.includes(i)).length;
  row.unclassified = c.truth.filter((t, i) => t === null && values[i] !== null).length;
  row.min_outside = c.ranges.length ? low < c.ranges[0][0] : null;
  row.max_outside = c.ranges.length ? high > c.ranges.at(-1)[1] : null;
  row.first_lower_is_zero_not_min = c.ranges.length ? (c.ranges[0][0] === 0 && low !== 0) : false;
  const sharedBounds = new Set(c.ranges.flatMap((r) => r));
  for (const [name, factory] of Object.entries(candidates)) {
    const assign = factory(c.ranges);
    let wrong = 0, wrongOnBound = 0;
    values.forEach((v, i) => {
      if (assign(v) !== c.truth[i]) {
        wrong++;
        if (sharedBounds.has(v)) wrongOnBound++;
      }
    });
    row[name] = { wrong, wrongOnBound };
  }
  rows.push(row);
}

const done = rows.filter((r) => !r.error);
const summary = {
  qgis: data.qgis,
  null_feature_has_symbol: data.null_feature_has_symbol,
  jenks_deterministic: data.jenks_deterministic,
  cases: rows.length,
  failed_in_qgis: rows.filter((r) => r.error).length,
  per_candidate: Object.fromEntries(Object.keys(candidates).map((name) => [name, {
    cases_with_mismatch: done.filter((r) => r[name].wrong > 0).length,
    values_wrong: done.reduce((s, r) => s + r[name].wrong, 0),
    values_wrong_on_a_bound: done.reduce((s, r) => s + r[name].wrongOnBound, 0),
  }])),
  nulls_shift_first_bound: done.filter((r) => r.first_lower_is_zero_not_min).length,
  cases_with_empty_classes: done.filter((r) => r.empty_classes > 0).length,
  cases_with_fewer_classes_than_requested: done.filter((r) => r.method !== "StdDev" && r.classes < r.n).length,
  cases_with_unclassified_values: done.filter((r) => r.unclassified > 0).length,
};
console.log(JSON.stringify(summary, null, 1));
console.log(JSON.stringify({ summary, rows }), "\n");
