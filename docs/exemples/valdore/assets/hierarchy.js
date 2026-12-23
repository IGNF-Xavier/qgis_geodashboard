/* Niveaux géographiques : territoire courant, fil d'Ariane, carte du niveau, chargement à la demande.
   Chargé avant app.js ; sans hiérarchie dans le dashboard, ne fait rien.
   Toutes les valeurs issues des données sont écrites avec textContent, jamais en HTML. */
(function () {
  "use strict";
  // texte dans la langue du dashboard ; sans catalogue, le français du code
  function txt(text) { var all = window.GD.dashboard.texts; return (all && all[text]) || text; }
  var D = window.GD.dashboard, H = D.hierarchy;
  if (!H) return;
  var A = window.GD.attributes, G = window.GD.geometry, N = D.count;
  var api = null, pathIndex = 0, trail = [], wanted = 0;
  var loaded = {}, geometries = H.chunked ? [] : G.slice();
  var offered = true;                  // l'onglet affiché montre-t-il quelque chose que le territoire change ?

  function path() { return H.paths[pathIndex]; }
  function depthMax() { return path().steps.length; }          // à cette profondeur : unités les plus fines
  function levelAt(step) { return H.levels[path().steps[step]]; }

  // trail[k] : l'unité choisie à l'étape k ; à la profondeur des unités fines, c'est la ligne elle-même
  function unitAt(step, i) { return step < depthMax() ? path().rows[step][i] : i; }
  function matches(i, steps) {
    for (var k = 0; k < steps; k++) if (unitAt(k, i) !== trail[k]) return false;
    return true;
  }
  function inside(i) { return matches(i, trail.length); }
  function nameOf(step, u) { return step < depthMax() ? levelAt(step).names[u] : H.finest.names[u] || txt("(sans nom)"); }
  function labelAt(step) { return step < depthMax() ? levelAt(step).label : H.finest.label; }
  var A11y = window.GDA11y;
  var collator = new Intl.Collator(D.locale || "fr-FR", { numeric: true });
  // unités proposées à l'étape « step » : celles du territoire choisi au-dessus, qui ont des unités fines
  function children(step) {
    var used = {}, above = Math.min(step, trail.length);
    for (var i = 0; i < N; i++) if (matches(i, above)) used[unitAt(step, i)] = true;
    return Object.keys(used).map(Number)
      .sort(function (a, b) { return collator.compare(nameOf(step, a), nameOf(step, b)); });
  }
  // choisir directement une unité : le chemin complet jusqu'à elle
  function chainTo(step, u) {
    for (var i = 0; i < N; i++) if (unitAt(step, i) === u) {
      var chain = [];
      for (var k = 0; k <= step; k++) chain.push(unitAt(k, i));
      return chain;
    }
    return [];
  }
  // colonne « nom de l'unité enfant » : un graphique par entité montre le niveau affiché
  function column(name, dataset) {
    if (dataset || name !== H.nameField || trail.length >= depthMax() - 0) return null;
    var step = trail.length, rows = path().rows[step], names = levelAt(step).names;
    return rows.map(function (u) { return names[u]; });
  }

  // ---- valeurs des chiffres : fournies par le niveau, calculées, ou non agrégeables ----
  var NOT_SUMMED = ["median", "min", "max"];
  function value(indicator, computed, rows, filtered) {
    var step = trail.length && trail.length <= depthMax() ? trail.length - 1 : null;
    return valueOf(indicator, computed, rows, step, trail[trail.length - 1],
                   !filtered && rows.length === countInside());
  }
  // step, unit : l'unité d'un niveau dont `rows` sont les lignes (step nul : ensemble ou unité la plus fine)
  function valueOf(indicator, computed, rows, step, unit, whole) {
    if (indicator.dataset) return { value: computed };
    var fields = indicator.type === "ratio" ? [indicator.numerator, indicator.denominator] : [indicator.field];
    var level = step === null || step === undefined ? null : levelAt(step);
    if (level && whole && indicator.type !== "ratio" && indicator.field) {
      var given = level.provided[indicator.field];
      var found = given ? given[unit] : null;
      if (typeof found === "number") return { value: found, note: txt("valeur fournie pour ce territoire") };
    }
    var fixed = NOT_SUMMED.indexOf(indicator.type) >= 0 ||
      fields.some(function (f) { return H.notAggregable.indexOf(f) >= 0; });
    if (fixed && rows.length > 1) return { value: null, note: txt("non agrégeable à ce niveau") };
    if (indicator.type === "count" || !rows.length) return { value: computed };
    var present = rows.filter(function (i) {
      return fields.every(function (f) { return A[f] && typeof A[f][i] === "number"; });
    }).length;
    return present < rows.length ? { value: computed, note: txt("calculé sur ") + present + txt(" sur ") + rows.length } :
      { value: computed };
  }
  function countInside() {
    var n = 0;
    for (var i = 0; i < N; i++) if (inside(i)) n++;
    return n;
  }

  // le territoire choisi, pour sa fiche : ses lignes, et toutes les unités du même niveau pour le classer
  function territory() {
    if (!trail.length) return null;
    var step = trail.length - 1, own = trail[step];
    if (step === depthMax()) return { row: own };                // unité la plus fine : une seule ligne
    var groups = {};
    for (var i = 0; i < N; i++) (groups[unitAt(step, i)] = groups[unitAt(step, i)] || []).push(i);
    return { step: step, unit: own, name: nameOf(step, own), rows: groups[own],
             label: labelAt(step) + " · " + groups[own].length + " × " + H.finest.label.toLowerCase(),
             peers: Object.keys(groups).map(function (u) { return { unit: Number(u), rows: groups[u] }; }) };
  }

  // ---- carte ----
  function chunkOf(i) { return "chunk_" + H.paths[0].rows[H.paths[0].steps.length - 1][i]; }
  function load(names, done) {
    var left = names.length;
    if (!left) { done(); return; }
    names.forEach(function (name) {
      var script = document.createElement("script");
      script.src = "data/" + name + ".js";
      script.onload = function () {
        window.GD[name].forEach(function (pair) { geometries[pair[0]] = pair[1]; });
        loaded[name] = true;
        if (!--left) done();
      };
      script.onerror = function () {
        api.status(txt("Contours introuvables : ") + script.src.split("/").pop() +
                   txt(" (le dossier doit être copié en entier)."));
      };
      document.head.appendChild(script);
    });
  }

  function colorOf(block, u) {
    var v = block.values[u];
    if (v === null || v === undefined) return block.noData;
    if (block.template === "categorical") return block.colors[block.categories.indexOf(v)] || block.noData;
    if (block.template === "proportional_symbols") return block.colors[0];
    for (var k = 0; k < block.ranges.length; k++) {
      if (v >= block.ranges[k][0] && v <= block.ranges[k][1]) return block.colors[k];
    }
    return block.noData;
  }

  // la principale et les cartes qui la comparent ont chacune leurs valeurs à chaque niveau
  function blockAt(view, level) { return view.cid === "map" ? level.map : (level.maps || {})[view.cid]; }
  function drawUnits(view, step) {
    var level = levelAt(step), block = blockAt(view, level), meta = view.block;
    var units = children(step), features = [], entries = [];
    if (block) { A11y.register(block.colors); A11y.registerNoData(block.noData); }
    units.forEach(function (u) {
      if (level.geometry[u]) features.push({ type: "Feature", properties: { u: u }, geometry: level.geometry[u] });
    });
    function tooltip(u) {
      var box = document.createElement("div"), name = document.createElement("b");
      name.textContent = level.names[u];
      box.appendChild(name);
      if (block && block.values[u] !== null && block.values[u] !== undefined) {
        var line = document.createElement("div");
        line.textContent = (meta.label || "") + txt(" : ") + api.format(block.values[u], meta.unit);
        box.appendChild(line);
      }
      return box;
    }
    function open(u) { go(trail.concat([u])); }
    var circles = [];
    var layer = L.geoJSON(features, {
      bubblingMouseEvents: false,
      style: function (f) {
        var symbols = block && block.template === "proportional_symbols";
        return { color: symbols ? "#9aa4b2" : A11y.on() ? "#222" : "#fff", weight: 1,
                 fillColor: !block || symbols ? "#e3e7ec" : A11y.fill(colorOf(block, f.properties.u)),
                 fillOpacity: 0.85 };
      },
      onEachFeature: function (f, shape) {
        var u = f.properties.u;
        var box = tooltip(u);
        shape.bindTooltip(box, { sticky: true });
        var lines = Array.prototype.map.call(box.childNodes, function (line) { return line.textContent; });
        entries.push({ name: lines[0], text: lines.join(". "), layer: shape });
        shape.on("click", function () { open(u); });
        if (block && block.template === "proportional_symbols" && block.values[u] > 0 && shape.getBounds) {
          var circle = L.circleMarker(shape.getBounds().getCenter(), {
            radius: Math.max(2, block.maxRadius * Math.sqrt(block.values[u] / block.maxValue)),
            color: "#fff", weight: 1, fillColor: block.colors[0], fillOpacity: 0.85, bubblingMouseEvents: false });
          circle.bindTooltip(tooltip(u), { sticky: true });
          circle.on("click", function () { open(u); });
          circles.push(circle);
        }
      }
    }).addTo(view.map);
    circles.forEach(function (c) { layer.addLayer(c); });
    entries.sort(function (a, b) { return collator.compare(a.name, b.name); });
    view.reader = A11y.reader(txt("Lire l'infobulle d'une unité de la carte"), txt("Infobulle…"), entries);
    var actions = view.tile.querySelector(".actions");
    actions.insertBefore(view.reader, actions.firstChild);
    view.units = layer;
    view.shownUnits = units;
    view.unitBlock = block ? Object.assign({}, block, {
      label: (meta.label || "") + txt(" — par ") + level.label.toLowerCase(), unit: meta.unit, note: meta.note,
      counts: block.counts || [] }) : null;
    api.front(view);
  }

  function showMap() {
    var step = trail.length, token = ++wanted;
    var views = api.views.filter(function (v) { return v.block; });
    views.forEach(function (view) {
      if (view.units) view.units.remove();
      if (view.reader) view.reader.remove();
      view.units = view.unitBlock = view.shownUnits = null;
      view.group.clearLayers();
      view.layers = new Array(N);
    });
    if (!views.length) return;
    if (step < depthMax()) {
      views.forEach(function (view) { drawUnits(view, step); fit(view, view.units); });
      return;
    }
    var rows = [], missing = {};
    for (var i = 0; i < N; i++) if (inside(i)) {
      rows.push(i);
      if (H.chunked && !loaded[chunkOf(i)]) missing[chunkOf(i)] = true;
    }
    load(Object.keys(missing), function () {
      if (token !== wanted) return;                        // on est déjà ailleurs
      views.forEach(function (view) {
        rows.forEach(function (i) {
          if (geometries[i]) view.group.addData({ type: "Feature", properties: { i: i }, geometry: geometries[i] });
        });
      });
      api.restyle();
      views.forEach(function (view) { fit(view, view.group); });
    });
  }
  function fit(view, layer) {
    var bounds = layer.getBounds();
    if (bounds.isValid()) view.bounds = bounds;
    api.fit(view);
  }

  // ---- territoire : une liste par niveau, chacune limitée au choix fait au-dessus ----
  var MAX_CHOICES = 1000;       // au-delà, la liste attend qu'on ait choisi le niveau supérieur
  function button(text, action, current) {
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    if (current) b.setAttribute("aria-current", "location");
    b.addEventListener("click", action);
    return b;
  }
  function select(label, options, chosen, change) {
    var box = document.createElement("select");
    box.setAttribute("aria-label", label);
    options.forEach(function (o) {
      var option = document.createElement("option");
      option.value = o[0];
      option.textContent = o[1];
      box.appendChild(option);
    });
    box.value = chosen;
    box.addEventListener("change", function () { change(box.value); });
    return box;
  }
  function choice(step) {
    var label = labelAt(step), units = children(step);
    var waiting = step > trail.length && units.length > MAX_CHOICES;
    var options = [["", waiting ? txt("D'abord : ") + labelAt(trail.length).toLowerCase() : txt("Au choix")]].concat(
      waiting ? [] : units.map(function (u) { return [u, nameOf(step, u)]; }));
    var box = select(label, options, step < trail.length ? trail[step] : "", function (value) {
      if (value === "") go(trail.slice(0, step));
      else go(step <= trail.length ? trail.slice(0, step).concat([Number(value)]) : chainTo(step, Number(value)));
    });
    box.disabled = waiting;
    var holder = document.createElement("label"), name = document.createElement("span");
    name.textContent = label;
    holder.append(name, box);
    return holder;
  }
  function breadcrumb() {
    var bar = document.getElementById("territory");
    bar.hidden = !offered;
    bar.textContent = "";
    if (H.paths.length > 1) {
      bar.appendChild(select(txt("Découpage"), H.paths.map(function (p, k) { return [k, p.label]; }), pathIndex,
                             function (k) { go([], Number(k)); }));
    }
    bar.appendChild(button(H.rootLabel, function () { go([]); }, !trail.length));
    for (var step = 0; step <= depthMax(); step++) bar.appendChild(choice(step));
    if (trail.length) bar.appendChild(button(txt("‹ Remonter"), function () { go(trail.slice(0, -1)); }));
  }

  // ---- navigation et adresse (#onglet/chemin:unité.unité) ----
  function apply(next, nextPath) {
    if (nextPath !== undefined) pathIndex = nextPath;
    trail = next;
    breadcrumb();
    showMap();
    api.filtersChanged();
  }
  function suffix() { return trail.length || pathIndex ? "/" + pathIndex + ":" + trail.join(".") : ""; }
  function go(next, nextPath) {
    apply(next, nextPath);
    try { history.pushState(null, "", "#" + api.page() + suffix()); } catch (e) { /* file:// restreint */ }
  }
  function fromAddress() {
    var found = /\/(\d+):([\d.]*)$/.exec(location.hash);
    var k = found && H.paths[Number(found[1])] ? Number(found[1]) : 0;
    var units = found && found[2] ? found[2].split(".").map(Number) : [];
    var steps = H.paths[k].steps, rows = H.paths[k].rows;
    var ok = units.length <= steps.length + 1;
    var found_row = false;                                 // le chemin doit exister dans les données
    for (var i = 0; ok && i < N && !found_row; i++) {
      found_row = units.every(function (u, s) { return (s < steps.length ? rows[s][i] : i) === u; });
    }
    ok = ok && (!units.length || found_row);
    return { path: k, trail: ok ? units : [] };
  }

  window.GDLevels = {
    inside: inside,
    value: value,
    valueOf: valueOf,
    territory: territory,
    column: column,
    suffix: suffix,
    offer: function (on) {
      offered = on;
      if (api) document.getElementById("territory").hidden = !on;
    },
    active: function () { return trail.length > 0; },
    init: function (bridge) {
      api = bridge;
      var start = fromAddress();
      apply(start.trail, start.path);
      window.addEventListener("popstate", function () {
        var at = fromAddress();
        if (at.path !== pathIndex || at.trail.join(".") !== trail.join(".")) apply(at.trail, at.path);
      });
    },
    state: function () { return { path: path().id, trail: trail.slice() }; },
    go: go,
    redraw: showMap
  };
}());
