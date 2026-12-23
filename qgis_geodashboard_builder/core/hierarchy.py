"""Niveaux géographiques emboîtés (pays, région, département… communes) : contrôles, arbre, agrégation.

La couche principale porte le niveau le plus fin et les valeurs de base. Chaque niveau supérieur est une autre
couche (code, nom) ; chaque unité désigne son parent par un code. Un « chemin » est une suite de niveaux qui
forme un arbre strict ; plusieurs chemins peuvent finir sur la même couche (administratif, intercommunal).

Déclaration (`dashboard.hierarchy`) ::

    {"rootLabel": "France",
     "finest": {"label": "Commune", "name": "nom"},
     "levels": [{"id": "region", "label": "Région", "layerName": "regions", "code": "code", "name": "nom"}],
     "paths": [{"id": "admin", "label": "Administratif",
                "steps": [{"level": "region", "parent": ""}],          # parent : champ de CE niveau
                "finestParent": "code_region"}],                       # champ de la couche principale
     "notAggregable": ["REVENU_MEDIAN"]}

À la place d'un champ parent, `"@geometry"` : le parent est le contour qui contient l'unité ; et
`"@finest:champ"` : le parent est lu dans ce champ de la couche principale, chez les unités fines de chacun
(une table de communes qui porte aussi le code de la région suffit à rattacher les départements).
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .i18n import colon, tr
from .indicators import compute
from .model import Indicator

MAX_LEVELS = 8
MAX_PATHS = 3
CHUNK_ABOVE = 2000          # au-delà, les contours fins sont découpés par parent et chargés à la demande
ADDITIVE_ROLES = ("count", "measure", "unknown")
GEOMETRY = "@geometry"      # parent trouvé par la géométrie : colonne calculée par l'appelant
FINEST = "@finest:"         # parent lu dans un champ de la couche principale


def finest_field(parent: str | None) -> str:
    """Champ de la couche principale qui désigne le parent d'un niveau (« » : ce n'est pas le cas)."""
    return parent[len(FINEST):] if parent and parent.startswith(FINEST) else ""


def check(spec: object) -> list[tuple[str, str]]:
    """Problèmes de la déclaration elle-même (les données sont contrôlées par `build_tree`)."""
    if not isinstance(spec, Mapping):
        return [("", tr("objet attendu"))]
    problems: list[tuple[str, str]] = []
    levels = spec.get("levels")
    if not isinstance(levels, list) or not 1 <= len(levels) <= MAX_LEVELS:
        return [("levels", tr("de 1 à {0} niveaux attendus").format(MAX_LEVELS))]
    ids = []
    for i, level in enumerate(levels):
        if not isinstance(level, Mapping) or not all(
                isinstance(level.get(k), str) and level.get(k) for k in ("id", "label", "layerName", "code",
                                                                         "name")):
            problems.append((f"levels[{i}]", tr("id, label, layerName, code et name obligatoires")))
            continue
        ids.append(level["id"])
    if len(set(ids)) != len(ids):
        problems.append(("levels", tr("identifiants en double")))
    finest = spec.get("finest")
    if not isinstance(finest, Mapping) or not finest.get("label") or not finest.get("name"):
        problems.append(("finest", tr("label et name du niveau le plus fin obligatoires")))
    paths = spec.get("paths")
    if not isinstance(paths, list) or not 1 <= len(paths) <= MAX_PATHS:
        return problems + [("paths", tr("de 1 à {0} chemins attendus").format(MAX_PATHS))]
    for i, path in enumerate(paths):
        where = f"paths[{i}]"
        steps = path.get("steps") if isinstance(path, Mapping) else None
        if not isinstance(steps, list) or not steps or not path.get("id") or not path.get("finestParent"):
            problems.append((where, tr("id, steps et finestParent obligatoires")))
            continue
        for k, step in enumerate(steps):
            if not isinstance(step, Mapping) or step.get("level") not in ids:
                problems.append((f"{where}.steps[{k}]", tr("niveau inconnu")))
            elif k and (not step.get("parent") or step["parent"] == FINEST):
                problems.append((f"{where}.steps[{k}]", tr("champ parent obligatoire sous le premier "
                                                           "niveau")))
    if not isinstance(spec.get("notAggregable", []), list):
        problems.append(("notAggregable", tr("liste de champs attendue")))
    return problems


def level_fields(spec: Mapping, level_id: str) -> list[str]:
    """Champs à lire dans la couche d'un niveau : code, nom, parents."""
    level = next(x for x in spec["levels"] if x["id"] == level_id)
    names = [level["code"], level["name"]]
    names += [s["parent"] for p in spec["paths"] for s in p["steps"]
              if s["level"] == level_id and s.get("parent") not in (None, "", GEOMETRY)
              and not finest_field(s["parent"])]
    return list(dict.fromkeys(names))


def main_fields(spec: Mapping) -> list[str]:
    """Champs de la couche principale dont la hiérarchie a besoin."""
    read = [finest_field(s.get("parent")) for p in spec["paths"] for s in p["steps"]]
    return list(dict.fromkeys([spec["finest"]["name"],
                               *[p["finestParent"] for p in spec["paths"] if p["finestParent"] != GEOMETRY],
                               *filter(None, read)]))


def parent_key(field: str, above: str) -> str:
    """Nom de la colonne des codes parents : le champ, ou la colonne calculée pour ce niveau."""
    return f"{GEOMETRY}:{above}" if field == GEOMETRY else field


def geometry_links(spec: Mapping) -> list[tuple[str | None, str]]:
    """Rattachements par la géométrie : (niveau, ou None pour la couche principale ; niveau au-dessus)."""
    links = []
    for path in spec["paths"]:
        steps = path["steps"]
        links += [(step["level"], steps[k - 1]["level"]) for k, step in enumerate(steps)
                  if k and step.get("parent") == GEOMETRY]
        if path["finestParent"] == GEOMETRY:
            links.append((None, steps[-1]["level"]))
    return list(dict.fromkeys(links))


def normal_code(value: object) -> str:
    """Code comparable : texte sans espaces ; « 2.0 » lu comme nombre redevient « 2 »."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return "" if text in ("NULL", "NR") else text


@dataclass
class Level:
    id: str
    label: str
    codes: list[str]
    names: list[str]
    features: list[int]            # entité de la couche du niveau ; -1 pour « Sans <niveau> »


@dataclass
class Tree:
    levels: dict[str, Level]
    parents: list[list[list[int]]]       # par chemin, par étape : unité -> unité de l'étape au-dessus
    rows: list[list[list[int]]]          # par chemin, par étape : ligne fine -> unité de l'étape
    errors: list[str]
    warnings: list[str]


def _missing(level: Level) -> int:
    """Unité « Sans <niveau> », créée au besoin : rien ne disparaît des totaux."""
    if -1 not in level.features:
        level.codes.append("")
        level.names.append(tr("Sans {0}").format(level.label.lower()))
        level.features.append(-1)
    return level.features.index(-1)


def _codes_from_finest(column: Sequence, rows: Sequence[int], level: Level, above: Level, finest: str,
                       warnings: list[str]) -> list[str]:
    """Code du parent de chaque unité d'un niveau, lu chez ses unités fines : le plus fréquent, avec un
    avertissement quand elles n'en citent pas toutes le même."""
    seen: list[Counter] = [Counter() for _ in level.features]
    for row, unit in enumerate(rows):
        code = normal_code(column[row])
        if code:
            seen[unit][code] += 1
    codes, mixed, others = [], [], 0
    for unit, found in enumerate(seen):
        if level.features[unit] < 0 and len(found) != 1:    # « Sans … » : unités de parents divers
            codes.append("")
            continue
        codes.append(found.most_common(1)[0][0] if found else "")
        if len(found) > 1:
            mixed.append(f"{level.names[unit]}{colon()}{', '.join(sorted(found)[:4])}")
            others += sum(found.values()) - max(found.values())
    if mixed:
        warnings.append(tr("{0} « {1} » dont les unités citent plusieurs « {2} » (ex. {3}) : "
                           "rattachement au plus fréquent, {4} « {5} » comptée(s) sous un autre que le "
                           "leur").format(
                            len(mixed),
                            level.label,
                            above.label,
                            mixed[0],
                            others,
                            finest))
    return codes


def build_tree(spec: Mapping, columns: Mapping[str, Mapping[str, Sequence]],
               main: Mapping[str, Sequence]) -> Tree:
    """`columns` : par niveau, les colonnes lues ; `main` : colonnes de la couche principale."""
    errors: list[str] = []
    warnings: list[str] = []
    levels: dict[str, Level] = {}
    index: dict[str, dict[str, int]] = {}
    for declared in spec["levels"]:
        data = columns[declared["id"]]
        codes = [normal_code(v) for v in data[declared["code"]]]
        names = [str(v) if v is not None else codes[i] for i, v in enumerate(data[declared["name"]])]
        empty = sum(not c for c in codes)
        double = sorted(c for c, n in Counter(codes).items() if c and n > 1)
        if empty:
            errors.append(tr("{0} : {1} code(s) vide(s)").format(declared['label'], empty))
        if double:
            errors.append(tr("{0} : codes en double ({1})").format(
                              declared['label'],
                              ', '.join(double[:5])))
        features = list(range(len(codes)))
        levels[declared["id"]] = Level(declared["id"], declared["label"], codes, names, features)
        index[declared["id"]] = {c: i for i, c in enumerate(codes) if c}
    size = len(next(iter(main.values()))) if main else 0
    all_parents, all_rows = [], []
    for path in spec["paths"]:                          # de bas en haut : les unités fines d'abord
        steps = path["steps"]
        parents: list[list[int]] = [[] for _ in steps]
        last = levels[steps[-1]["level"]]
        declared = main[parent_key(path["finestParent"], last.id)]
        leaf, unknown, orphans = [], [], 0
        for i in range(size):
            code = normal_code(declared[i])
            found = index[last.id].get(code)
            if found is None:
                orphans += 1
                if code:
                    unknown.append(code)
                found = _missing(last)
            leaf.append(found)
        if unknown:
            warnings.append(tr("{0} : {1} parent(s) introuvable(s) dans « {2} » ({3})").format(
                                spec['finest']['label'],
                                len(unknown),
                                last.label,
                                ', '.join(sorted(set(unknown))[:5])))
        if orphans:
            warnings.append(tr("{0} unité(s) « {1} » sans « {2} »").format(
                                orphans,
                                spec['finest']['label'],
                                last.label))
        rows: list[list[int]] = [[] for _ in steps]
        rows[-1] = leaf
        for k in range(len(steps) - 1, 0, -1):
            level, above = levels[steps[k]["level"]], levels[steps[k - 1]["level"]]
            field = finest_field(steps[k]["parent"])
            if field:
                declared = _codes_from_finest(main[field], rows[k], level, above, spec["finest"]["label"],
                                              warnings)
            else:
                declared = columns[level.id][parent_key(steps[k]["parent"], above.id)]
            unknown = []
            for unit, feature in enumerate(list(level.features)):
                if field:
                    code = declared[unit]
                else:
                    code = normal_code(declared[feature]) if feature >= 0 else ""
                found = index[above.id].get(code)
                if found is None:
                    if code:
                        unknown.append(code)
                    found = _missing(above)
                parents[k].append(found)
            if unknown:
                shown = ", ".join(sorted(set(unknown))[:5])
                warnings.append(tr("{0} : {1} parent(s) introuvable(s) dans « {2} » ({3})").format(
                                    level.label,
                                    len(unknown),
                                    above.label,
                                    shown))
            rows[k - 1] = [parents[k][u] for u in rows[k]]
        for k, step in enumerate(steps):
            used = set(rows[k])
            barren = sum(1 for u, f in enumerate(levels[step["level"]].features) if f >= 0 and u not in used)
            if barren:
                warnings.append(tr("{0} : {1} unité(s) sans « {2} »").format(
                                    levels[step['level']].label,
                                    barren,
                                    spec['finest']['label']))
        all_parents.append(parents)
        all_rows.append(rows)
    for p, path in enumerate(spec["paths"]):             # une unité « Sans … » ajoutée par un autre chemin
        for k in range(1, len(path["steps"])):
            level = levels[path["steps"][k]["level"]]
            while len(all_parents[p][k]) < len(level.features):
                all_parents[p][k].append(_missing(levels[path["steps"][k - 1]["level"]]))
    return Tree(levels, all_parents, all_rows, errors, warnings)


def unit_values(indicator: Indicator, main: Mapping[str, Sequence], rows_of_unit: Sequence[int],
                units: int, *, provided: Sequence | None = None,
                additive: bool = True) -> list[float | None]:
    """Valeur de chaque unité d'un niveau : fournie par sa couche, sinon calculée depuis les unités fines
    (somme, ou somme des numérateurs sur somme des dénominateurs), sinon absente."""
    members: list[list[int]] = [[] for _ in range(units)]
    for row, unit in enumerate(rows_of_unit):
        members[unit].append(row)
    out: list[float | None] = []
    for u in range(units):
        value = provided[u] if provided is not None else None
        if value is None and additive and members[u]:
            picked = {name: [column[i] for i in members[u]] for name, column in main.items()}
            value = compute(indicator, picked).value
        out.append(value)
    return out
