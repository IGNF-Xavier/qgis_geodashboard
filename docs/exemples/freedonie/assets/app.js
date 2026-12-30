/* Moteur du dashboard exporté : carte, filtre, sélection, indicateurs, graphique, tableau.
   Toutes les valeurs issues des données sont écrites avec textContent, jamais en HTML. */
(function () {
  "use strict";
  // texte dans la langue du dashboard ; sans catalogue, le français du code
  function txt(text) { var all = window.GD.dashboard.texts; return (all && all[text]) || text; }
  var D = window.GD.dashboard;
  var A = window.GD.attributes;
  var G = window.GD.geometry;
  var T = window.GD.tables || {};
  var N = D.count;
  var M = D.map;
  var number = new Intl.NumberFormat(D.locale || "fr-FR", { maximumFractionDigits: 1 });
  var NULL_KEY = "\u0000vide";
  var MAX_TABLE_ROWS = 100;
  var MAX_BARS = 15;
  var MANY_CATEGORIES = 20;     // barres à une série : au-delà, triées et limitées aux premières
  var MAX_GROUPS = 60;          // barres groupées ou empilées : au-delà, illisible
  var SEARCH_FROM = 12;         // liste de filtre plus longue : un champ de recherche
  var MAX_CHOICES = 1000;       // valeurs affichées au plus dans une liste de filtre
  function fold(text) { return String(text).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  // espace de noms (un identifiant, pas une adresse consultée), écrit sans URL littérale
  var SVG_NS = ["http:", "", "www.w3.org", "2000", "svg"].join("/");

  var byType = {};
  D.components.forEach(function (c) { (byType[c.type] = byType[c.type] || []).push(c); });
  var componentById = {};
  D.components.forEach(function (c) { componentById[c.id] = c; });
  var indicators = {};
  D.indicators.forEach(function (i) { indicators[i.id] = i; });
  function wired(source, event) {
    return D.interactions.some(function (x) { return x.source === source && x.event === event; });
  }
  var canSelect = wired("map", "select");
  var canFilter = !!(byType.filter && wired("filter", "filter"));

  var selected = -1, selectedPage = null;    // la sélection ne vaut que dans l'onglet de la carte cliquée
  var A11y = window.GDA11y;
  var levels = window.GDLevels || null;      // niveaux géographiques (hierarchy.js), sinon rien

  // ---- pages (onglets) : chaque composant est affiché sur la page qui le cite ----
  function defaultPages() {
    var ids = D.components.filter(function (c) { return c.type !== "filter" && c.type !== "sources"; })
      .map(function (c) { return c.id; });
    return [{ id: "main", title: txt("Tableau de bord"), components: ids },
            { id: "sources", title: txt("Sources"), components: ["sources"] }];
  }
  var pages = D.pages && D.pages.length ? D.pages : defaultPages();
  var current = pages[0];
  var pageIndex = 0;
  function onPage(id) { return current.components.indexOf(id) >= 0; }

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function legendNumber(v) {
    if (v === 0) return "0";
    var digits = Math.min(6, Math.max(0, 2 - Math.floor(Math.log10(Math.abs(v)))));
    return new Intl.NumberFormat(D.locale || "fr-FR", { maximumFractionDigits: digits }).format(v);
  }
  // ---- tables complémentaires : colonnes et lignes concernées (jointure avec la couche principale) ----
  var MAIN = D.sources.length ? D.sources[0].id : null;
  var sourceById = {};
  D.sources.forEach(function (s) { sourceById[s.id] = s; });
  var FL = D.fieldLabels || {};
  // Les noms de champs viennent des données : « constructor » ou « toString » ne sont pas des libellés.
  function ownValue(o, k) { return o && Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined; }
  function labelOf(ds, name) {
    return ownValue(FL[isMain(ds) ? MAIN : ds], name) || (name === "Entite" ? txt("Entité") : name);
  }
  function headerOf(ds, name) {                     // en-tête de tableau : libellé (unité, année)
    var notes = (D.fieldNotes || {})[isMain(ds) ? MAIN : ds];
    var note = ownValue(notes, name);
    return labelOf(ds, name) + (note ? " (" + note + ")" : "");
  }
  function isMain(ds) { return !ds || ds === MAIN || !T[ds]; }
  function columnsOf(ds) { return isMain(ds) ? A : T[ds].columns; }
  function rowsFor(ds, mainRows, cid) {
    if (isMain(ds)) return mainRows;
    var table = T[ds], source = sourceById[ds] || {}, all = [], k;
    for (k = 0; k < table.count; k++) all.push(k);
    if (source.join && mainRows.length !== N) {     // couche restreinte : jointure
      var keys = Object.create(null), to = A[source.join.to], from = table.columns[source.join.field];
      mainRows.forEach(function (i) { if (to[i] !== null && to[i] !== undefined) keys[String(to[i])] = true; });
      all = all.filter(function (r) { return from[r] !== null && from[r] !== undefined && keys[String(from[r])]; });
    }
    if (!cid || typeof filters === "undefined") return all;
    var own = filters.filter(function (f) {
      return f.dataset === ds && appliesTo(f, cid) && !ownAxis(f, cid) && isActive(f);
    });
    return own.length ? all.filter(function (r) { return own.every(function (f) { return passes(f, r); }); }) : all;
  }
  function sourceName(ds) { return plainName((sourceById[ds || MAIN] || {}).name || ""); }

  // Le territoire choisi n'agit que sur la couche principale et les tables qui s'y joignent : un onglet qui
  // n'en montre rien ne propose pas ses listes.
  function follows(ds) { return isMain(ds) || !!(sourceById[ds] || {}).join; }
  function territorial(cid) {
    if (cid === "map" || cid === "legend") return !!M;
    var c = componentById[cid];
    if (!c) return false;
    if (c.type === "map") return !!(D.maps || {})[cid];
    if (c.type === "indicator") {
      var indicator = indicators[c.options.indicator];
      return !!indicator && follows(indicator.dataset);
    }
    return (c.type === "chart" || c.type === "table") && follows((c.options || {}).dataset);
  }

  var DAY_RE = /^\d{4}-\d{2}-\d{2}/;
  function dayOf(v) { return typeof v === "string" && DAY_RE.test(v) ? v.slice(0, 10) : null; }
  function dayLabel(d) { return d.slice(8, 10) + "/" + d.slice(5, 7) + "/" + d.slice(0, 4); }
  var MAX_POINTS = 5000;

  function show(id, on) { document.getElementById(id).hidden = !on; }
  function valid(v) { return typeof v === "number" && isFinite(v); }
  var formats = {};
  function formatter(decimals) {
    if (decimals === null || decimals === undefined) return number;
    if (!formats[decimals]) {
      formats[decimals] = new Intl.NumberFormat(D.locale || "fr-FR",
        { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    }
    return formats[decimals];
  }
  function format(v, unit, decimals) {
    if (v === null || v === undefined) return "—";
    if (typeof v === "number") return formatter(decimals).format(v) + (unit ? " " + unit : "");
    return String(v);
  }

  // ---- indicateurs : mêmes règles que le calcul Python (valeurs absentes écartées) ----
  function compute(indicator, rows) {
    var i, k, A = columnsOf(indicator.dataset);
    if (indicator.type === "count") return rows.length;
    if (indicator.type === "ratio") {
      var num = A[indicator.numerator], den = A[indicator.denominator], sn = 0, sd = 0, used = 0;
      for (k = 0; k < rows.length; k++) {
        i = rows[k];
        if (valid(num[i]) && valid(den[i])) { sn += num[i]; sd += den[i]; used++; }
      }
      return used && sd !== 0 ? sn / sd : null;
    }
    var column = A[indicator.field], values = [];
    for (k = 0; k < rows.length; k++) if (valid(column[rows[k]])) values.push(column[rows[k]]);
    if (!values.length) return null;
    switch (indicator.type) {
      case "sum": return values.reduce(function (a, b) { return a + b; }, 0);
      case "mean": return values.reduce(function (a, b) { return a + b; }, 0) / values.length;
      case "min": return values.reduce(function (a, b) { return Math.min(a, b); });
      case "max": return values.reduce(function (a, b) { return Math.max(a, b); });
      case "median":
        values.sort(function (a, b) { return a - b; });
        var mid = values.length >> 1;
        return values.length % 2 ? values[mid] : (values[mid - 1] + values[mid]) / 2;
      default: return null;
    }
  }

  // ---- évolution : le même calcul sur la période antérieure, sur les lignes renseignées aux deux ----
  function evolution(indicator, rows) {
    if (!indicator.previous || indicator.type === "count") return null;
    var A = columnsOf(indicator.dataset), ratio = indicator.type === "ratio";
    var before = Object.assign({}, indicator, ratio ? { numerator: indicator.previous,
      denominator: indicator.previousDenominator || indicator.denominator } : { field: indicator.previous });
    var names = ratio ? [indicator.numerator, indicator.denominator, before.numerator, before.denominator] :
      [indicator.field, before.field];
    var both = rows.filter(function (i) { return names.every(function (n) { return valid(A[n][i]); }); });
    var now = compute(indicator, both), then = compute(before, both);
    if (now === null || then === null) return null;
    if (indicator.points) return now - then;
    return then ? (now - then) / Math.abs(then) * 100 : null;
  }
  // « ▲ +4,7 % depuis 2014 » : sans couleur de jugement, une hausse n'est pas toujours une bonne nouvelle
  function evolutionText(indicator, delta) {
    var since = indicator.since ? txt("depuis ") + indicator.since :
      txt("par rapport à ") + indicator.previousLabel;
    if (Math.round(delta * 10) === 0) return txt("stable ") + since;
    return (delta > 0 ? "▲ +" : "▼ −") + formatter(1).format(Math.abs(delta)) +
      (indicator.points ? " pt " : " % ") + since;
  }

  // ---- cartes : la principale (« map ») et, à côté, celles qui la comparent ----
  // Une vue par carte : ses couleurs (bloc), ses entités retenues par les filtres, sa carte Leaflet.
  var views = [];
  function addView(cid, block, tile) {
    var view = { cid: cid, block: block, tile: tile, layers: new Array(N), visible: new Array(N).fill(true),
                 symbols: new Array(N), group: null, map: null, fitted: false };
    views.push(view);
    return view;
  }
  function colorOf(B, i) {
    var v = B.values[i];
    if (v === null || v === undefined) return B.noData;
    if (B.template === "proportional_symbols") return B.colors[0];
    if (B.template === "qgis" || B.template === "bivariate") return B.colors[v];
    if (B.template === "categorical") return B.colors[B.categories.indexOf(v)] || B.noData;
    for (var k = 0; k < B.ranges.length; k++) {
      if (v >= B.ranges[k][0] && v <= B.ranges[k][1]) return B.colors[k];
    }
    return B.noData;
  }
  function radiusOf(B, i) {
    var v = B.values[i];
    if (!valid(v) || v <= 0 || !B.maxValue) return 0;
    return Math.max(2, B.maxRadius * Math.pow(v / B.maxValue, B.exponent || 0.5));
  }
  // ---- symboles posés sur les entités : cercles colorés, camemberts, barres, points ----
  var OVERLAYS = ["colored_symbols", "pie", "bars", "stacked", "text", "dots"];
  function overlay(B) { return OVERLAYS.indexOf(B.template) >= 0; }
  function classColor(B, v) {
    if (v === null || v === undefined) return B.noData;
    for (var k = 0; k < B.ranges.length; k++) if (v >= B.ranges[k][0] && v <= B.ranges[k][1]) return B.colors[k];
    return B.noData;
  }
  function circleRadius(B, i) {
    var v = B.values[i];
    if (!valid(v) || v <= 0 || !B.maxValue) return 0;
    return Math.max(2, B.maxRadius * Math.sqrt(v / B.maxValue));
  }
  function pieShape(B, i) {
    var parts = B.parts[i];
    var radius = B.fixed ? B.fixedRadius : Math.max(4, B.radius * Math.sqrt(B.totals[i] / (B.maxTotal || 1)));
    var svg = svgEl("svg", { width: 2 * radius, height: 2 * radius, viewBox: "-1.05 -1.05 2.1 2.1" });
    var start = -Math.PI / 2;
    parts.forEach(function (v, s) {
      if (!v) return;
      var share = v / B.totals[i], end = start + share * 2 * Math.PI;
      var shape = share >= 0.9999 ? svgEl("circle", { r: 1 }) : svgEl("path", {
        d: "M0 0L" + Math.cos(start) + " " + Math.sin(start) + "A1 1 0 " + (share > 0.5 ? 1 : 0) + " 1 " +
           Math.cos(end) + " " + Math.sin(end) + "Z" });
      shape.setAttribute("fill", B.colors[s]);
      shape.setAttribute("stroke", "#333");
      shape.setAttribute("stroke-width", 0.05);
      svg.appendChild(tip(shape, B.series[s] + txt(" : ") + number.format(v)));
      start = end;
    });
    return { svg: svg, width: 2 * radius, height: 2 * radius };
  }
  function barShape(B, i) {
    var parts = B.parts[i], width = parts.length * 6 + 2, height = B.height + 2;
    var svg = svgEl("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height });
    parts.forEach(function (v, s) {
      var h = v ? Math.max(1, B.height * v / B.maxPart) : 0;
      svg.appendChild(tip(svgEl("rect", { x: 1 + s * 6, y: height - 1 - h, width: 6, height: h, fill: B.colors[s],
                                          stroke: "#333", "stroke-width": 0.4 }), B.series[s] + txt(" : ") + number.format(v)));
    });
    svg.appendChild(svgEl("line", { x1: 0, x2: width, y1: height - 1, y2: height - 1, stroke: "#333" }));
    return { svg: svg, width: width, height: height };
  }
  function stackShape(B, i) {
    var parts = B.parts[i], width = 14, height = B.height + 2, top = height - 1;
    var full = B.fixed ? B.height : B.height * B.totals[i] / (B.maxTotal || 1);
    var svg = svgEl("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height });
    parts.forEach(function (v, s) {
      if (!v) return;
      var h = full * v / B.totals[i];
      top -= h;
      svg.appendChild(tip(svgEl("rect", { x: 1, y: top, width: 12, height: h, fill: B.colors[s], stroke: "#333",
                                          "stroke-width": 0.4 }), B.series[s] + txt(" : ") + number.format(v)));
    });
    svg.appendChild(svgEl("line", { x1: 0, x2: width, y1: height - 1, y2: height - 1, stroke: "#333" }));
    return { svg: svg, width: width, height: height };
  }
  function darkText(color) {             // texte noir sur fond clair, blanc sur fond foncé
    var n = parseInt(color.slice(1), 16);
    return 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) > 140;
  }
  function textShape(B, i) {
    var parts = B.parts[i], width = 44, height = parts.length * 12;
    var svg = svgEl("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height });
    parts.forEach(function (v, s) {
      svg.appendChild(tip(svgEl("rect", { x: 0, y: s * 12, width: width, height: 12, fill: B.colors[s],
                                          stroke: "#333", "stroke-width": 0.4 }), B.series[s] + txt(" : ") + number.format(v)));
      var text = svgEl("text", { x: width / 2, y: s * 12 + 9.5, "text-anchor": "middle", "font-size": 9.5,
                                 "font-family": "sans-serif", fill: darkText(B.colors[s]) ? "#000" : "#fff" });
      text.textContent = number.format(v);
      svg.appendChild(text);
    });
    return { svg: svg, width: width, height: height };
  }
  var SHAPES = { pie: pieShape, bars: barShape, stacked: stackShape, text: textShape };
  function makeSymbol(view, i) {
    var B = view.block, at = B.anchors && B.anchors[i], layer = null;
    if (B.template === "dots") {
      var points = B.points[i] || [];
      if (!points.length) return null;
      return L.layerGroup(points.map(function (p) {
        return L.circleMarker([p[1], p[0]], { radius: 1.6, stroke: false, fillColor: B.color, fillOpacity: 0.9,
                                              interactive: false });
      }));
    }
    if (!at) return null;
    if (B.template === "colored_symbols") {
      var radius = circleRadius(B, i);
      if (!radius) return null;
      layer = L.circleMarker(at, { radius: radius, color: "#333333", weight: 0.7, fillOpacity: 0.9,
                                   fillColor: A11y.fill(classColor(B, B.colorValues[i])),
                                   bubblingMouseEvents: false });
    } else {
      if (!B.parts[i]) return null;
      var shape = SHAPES[B.template](B, i);
      layer = L.marker(at, { keyboard: false, icon: L.divIcon({
        html: shape.svg, className: "map-symbol", iconSize: [shape.width, shape.height],
        iconAnchor: [shape.width / 2, /^(pie|text)$/.test(B.template) ? shape.height / 2 : shape.height] }) });
    }
    if (canSelect) layer.on("click", function (e) { L.DomEvent.stopPropagation(e); select(i); });
    return layer;
  }
  function addSymbols(view) {
    var order = G.map(function (g, i) { return i; });
    if (view.block.template === "colored_symbols") {       // les petits cercles dessus
      order.sort(function (a, b) { return circleRadius(view.block, b) - circleRadius(view.block, a); });
    }
    order.forEach(function (i) {
      view.symbols[i] = makeSymbol(view, i);
      if (view.symbols[i]) view.symbols[i].addTo(view.map);
    });
  }
  function restyleSymbol(view, i) {
    var symbol = view.symbols[i], on = i === selected;
    if (!symbol) return;
    if (!view.visible[i]) { symbol.remove(); return; }
    if (!view.map.hasLayer(symbol)) symbol.addTo(view.map);
    if (view.block.template === "colored_symbols") {
      symbol.setStyle({ color: on ? "#d7191c" : "#333333", weight: on ? 3 : 0.7 });
    } else if (symbol.getElement && symbol.getElement()) {
      symbol.getElement().classList.toggle("selected", on);
    }
  }
  function styleOf(view, i) {
    var B = view.block, on = i === selected;
    if (overlay(B)) {                                       // fond discret sous les symboles
      if (G[i] && /Point$/.test(G[i].type)) return hiddenStyle();
      return { stroke: true, color: on ? "#d7191c" : "#9aa4b2", weight: on ? 3 : 0.6,
               fillColor: B.baseFill, fillOpacity: 1 };
    }
    var marked = A11y.on();                                  // motifs : contour sombre autour de chaque entité
    var style = { stroke: true, color: on ? "#d7191c" : marked ? "#222222" : "#ffffff",
                  weight: on ? 3 : marked ? 0.8 : 0.5, fillColor: A11y.fill(colorOf(B, i)), fillOpacity: 0.85 };
    if (B.template === "qgis") qgisStyle(B, style, B.values[i], on);
    if (B.template === "proportional_symbols") {
      var radius = radiusOf(B, i);
      if (!radius) return hiddenStyle();      // sans valeur ou nulle : pas de symbole
      style.radius = radius;
    }
    return style;
  }
  // Style repris de la couche QGIS : contour, opacité et taille de la classe de l'entité.
  function qgisStyle(B, style, k, on) {
    if (k === null || k === undefined) return;
    style.fillOpacity = B.opacities[k];
    if (B.radii[k]) style.radius = B.radii[k];
    if (on) return;
    style.stroke = !!B.strokes[k];
    if (B.strokes[k]) { style.color = B.strokes[k]; style.weight = B.widths[k]; }
  }
  // Leaflet ignore un rayon nul (il reprend son rayon par défaut) : on réduit à 1 et on cache.
  function hiddenStyle() { return { stroke: false, fillOpacity: 0, radius: 1 }; }
  function restyle(view, i) {
    var layer = view.layers[i];
    if (layer) layer.setStyle(view.visible[i] ? styleOf(view, i) : hiddenStyle());
    restyleSymbol(view, i);
  }

  // La molette fait défiler la page, même au-dessus d'une carte : le zoom se fait avec Ctrl (ou ⌘), et à la
  // molette seule quand la carte est agrandie, où il n'y a plus rien à faire défiler.
  var MAC = /Mac|iPhone|iPad/.test(navigator.platform);
  function guardWheel(view) {
    var container = view.map.getContainer(), timer = null;
    var hint = el("div", (MAC ? "⌘" : "Ctrl") + txt(" + molette pour zoomer"), "wheel-hint");
    container.appendChild(hint);
    view.tile.addEventListener("wheel", function (e) {
      if (!container.contains(e.target)) return;                  // la légende défile comme d'habitude
      var zooming = e.ctrlKey || e.metaKey || view.tile.classList.contains("expanded");
      if (!zooming) e.stopPropagation();                          // Leaflet ne la voit pas : la page défile
      hint.classList.toggle("shown", !zooming);
      clearTimeout(timer);
      timer = setTimeout(function () { hint.classList.remove("shown"); }, 1200);
    }, true);
  }

  function createMap(view, holder) {
    // zoom par dixièmes : le territoire remplit sa tuile au lieu de s'arrêter au palier entier inférieur
    view.map = L.map(holder, { renderer: L.canvas(), zoomAnimation: false, fadeAnimation: false,
                               zoomControl: false, zoomSnap: 0.1, zoomDelta: 0.5 });
    L.control.zoom({ zoomInTitle: txt("Zoom avant"), zoomOutTitle: txt("Zoom arrière") }).addTo(view.map);
    guardWheel(view);
    if (!view.block) return;
    // avec des niveaux géographiques, les cartes sont remplies au fil de la navigation (hierarchy.js)
    var features = levels ? [] : G.map(function (geometry, i) {
      return { type: "Feature", properties: { i: i }, geometry: geometry };
    });
    view.group = L.geoJSON(features, {
      bubblingMouseEvents: false,
      style: function (f) { return styleOf(view, f.properties.i); },
      pointToLayer: function (f, latlng) {
        return L.circleMarker(latlng, { bubblingMouseEvents: false });
      },
      onEachFeature: function (f, layer) {
        view.layers[f.properties.i] = layer;
        if (canSelect) layer.on("click", function () { select(f.properties.i); });
      }
    }).addTo(view.map);
    // après la vue initiale : un cercle ajouté avant précède la création du canevas
    if (overlay(view.block)) view.map.whenReady(function () { addSymbols(view); });
    if (canSelect) view.map.on("click", function () { select(-1); });
    view.map.on("moveend", function () { followView(view); });
  }

  // « ⋯ » : les exports d'une tuile, choisis dans un menu (flèches haut et bas, Échap pour fermer).
  var openMenu = null;
  function closeMenu(refocus) {
    if (!openMenu) return;
    openMenu.list.hidden = true;
    openMenu.button.setAttribute("aria-expanded", "false");
    openMenu.tile.classList.remove("menu-open");
    if (refocus) openMenu.button.focus();
    openMenu = null;
  }
  // choices : [[libellé, classe, action]] ; title : le titre de la tuile, qui complète le nom du bouton
  function exportMenu(tile, title, choices) {
    var box = el("div", null, "menu"), button = el("button", "⋯", "menu-button"), list = el("ul", null, "menu-list");
    button.type = "button";
    button.title = txt("Exporter");
    button.id = tile.id + "-more";
    if (!title.id) title.id = tile.id + "-title";
    button.setAttribute("aria-label", txt("Exporter"));
    button.setAttribute("aria-labelledby", button.id + " " + title.id);
    button.setAttribute("aria-expanded", "false");
    list.id = tile.id + "-menu";
    button.setAttribute("aria-controls", list.id);
    list.hidden = true;
    var items = choices.map(function (choice) {
      var item = el("button", choice[0], choice[1]), row = el("li");
      item.type = "button";
      item.addEventListener("click", function () { closeMenu(true); choice[2](); });
      row.appendChild(item);
      list.appendChild(row);
      return item;
    });
    button.addEventListener("click", function () {
      var opening = list.hidden;
      closeMenu(false);
      if (!opening) return;
      list.hidden = false;
      button.setAttribute("aria-expanded", "true");
      tile.classList.add("menu-open");
      list.style.left = list.style.right = "";                // à gauche du bouton, sauf s'il n'y a pas la place
      if (list.getBoundingClientRect().left < 8) { list.style.left = "0"; list.style.right = "auto"; }
      openMenu = { box: box, button: button, list: list, tile: tile };
      items[0].focus();
    });
    box.addEventListener("keydown", function (e) {
      if (!openMenu || openMenu.box !== box) return;
      var move = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();                                    // une tuile agrandie le reste
        closeMenu(true);
      } else if (move) {
        e.preventDefault();
        items[(items.indexOf(document.activeElement) + move + items.length) % items.length].focus();
      }
    });
    box.addEventListener("focusout", function (e) {
      if (openMenu && openMenu.box === box && e.relatedTarget && !box.contains(e.relatedTarget)) closeMenu(false);
    });
    box.append(button, list);
    return box;
  }
  document.addEventListener("click", function (e) {
    if (openMenu && !openMenu.box.contains(e.target)) closeMenu(false);
  });

  // Chaque carte a sa propre vue ; « Lier les vues » les déplace ensemble, pour comparer la même zone.
  var following = false, linkViews = false;
  function setLinked(on, source) {
    linkViews = on;
    Array.prototype.forEach.call(document.querySelectorAll(".link-views"), function (b) {
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (on) followView(source);
  }
  function followView(source) {
    if (!linkViews || following || !source.fitted || source.tile.hidden) return;
    following = true;
    views.forEach(function (view) {
      if (view !== source && view.fitted && !view.tile.hidden) {
        view.map.setView(source.map.getCenter(), source.map.getZoom(), { animate: false });
      }
    });
    following = false;
  }

  [M].concat(Object.keys(D.maps || {}).map(function (k) { return D.maps[k]; })).forEach(function (B) {
    if (B) { A11y.register(B.colors); A11y.registerNoData(B.noData); }
  });
  A11y.register((D.overlays || []).map(function (o) { return o.color; }));
  var mainView = addView("map", M, document.getElementById("map-tile"));
  createMap(mainView, "map");
  function buildExtraMaps() {
    var holder = document.querySelector("main");
    D.components.forEach(function (c) {
      var block = c.type === "map" && c.id !== "map" && (D.maps || {})[c.id];
      if (!block) return;
      var tile = el("section", null, "tile map-tile extra-map");
      tile.id = "tile-" + c.id;
      tile.hidden = true;
      var head = el("div", null, "tile-head"), actions = el("div", null, "actions");
      var view = addView(c.id, block, tile);
      var link = el("button", txt("Lier les vues"), "link-views");
      link.type = "button";
      link.setAttribute("aria-pressed", "false");
      link.title = txt("Déplacer et zoomer toutes les cartes de l'onglet ensemble");
      link.addEventListener("click", function () { setLinked(!linkViews, view); });
      actions.appendChild(link);
      [[txt("Recentrer"), function () { fitView(view); }],
       [txt("Agrandir"), null]].forEach(function (b) {
        var button = el("button", b[0], b[1] ? null : "expand");
        button.type = "button";
        if (b[1]) button.addEventListener("click", b[1]);
        else button.setAttribute("data-tile", tile.id);
        actions.appendChild(button);
      });
      var title = el("h2", block.label || txt("Carte"));
      actions.appendChild(exportMenu(tile, title, [[txt("Image de la carte (SVG)"), "map-svg",
                                                    function () { downloadSvg(view); }]]));
      head.append(title, actions);
      var canvas = el("div", null, "map-canvas");
      canvas.setAttribute("role", "application");
      canvas.setAttribute("aria-label", txt("Carte ") + (block.label || ""));
      var legend = el("div", null, "legend"), inner = el("div", null, "legend-content");
      legend.appendChild(inner);
      tile.append(head, canvas, el("div", txt("Source : ") + sourceName(MAIN), "tile-src"), legend);
      holder.appendChild(tile);
      createMap(view, canvas);
      view.legendBox = inner;
      fillLegend(inner, block);
      addOverlays(view, legend);
      addLegendControl(view.map, legend);
    });
  }

  // ---- couches superposées : repères nommés, masquables depuis la légende ----
  function addOverlays(view, legend) {
    view.overlays = [];
    (D.overlays || []).forEach(function (o) {
      var features = [], entries = [];
      o.geometry.forEach(function (geometry, i) {
        if (geometry) features.push({ type: "Feature", properties: { i: i }, geometry: geometry });
      });
      var layer = L.geoJSON(features, {
        style: function () { return { color: o.color, weight: 2, fillColor: A11y.fill(o.color), fillOpacity: 0.25 }; },
        pointToLayer: function (f, latlng) {
          return L.circleMarker(latlng, { radius: 5, color: "#fff", weight: 1, fillColor: o.color, fillOpacity: 1 });
        },
        onEachFeature: function (f, shape) {
          var i = f.properties.i, box = el("div"), name = o.names[i];
          box.appendChild(el("b", name === null || name === undefined ? o.label : name));
          o.fields.forEach(function (field, k) {
            var value = o.values[i] ? o.values[i][k] : null;
            box.appendChild(el("div", field + txt(" : ") + format(value)));
          });
          shape.bindTooltip(box, { sticky: true });
          var lines = Array.prototype.map.call(box.childNodes, function (line) { return line.textContent; });
          entries.push({ name: lines[0], text: lines.join(". "), layer: shape });
        }
      }).addTo(view.map);
      view.overlays.push({ layer: layer, overlay: o });
      var line = el("label", null, "overlay-key"), check = el("input"), swatch = el("i");
      check.type = "checkbox";
      check.checked = true;
      swatch.style.background = o.color;
      check.addEventListener("change", function () {
        if (check.checked) layer.addTo(view.map); else layer.remove();
      });
      line.append(check, swatch, document.createTextNode(o.label));
      legend.appendChild(line);
      if (entries.length) {                       // ce que montre le survol, pour le clavier
        entries.sort(function (a, b) { return a.name.localeCompare(b.name, D.locale || "fr-FR", { numeric: true }); });
        legend.appendChild(A11y.reader(txt("Lire l'infobulle : ") + o.label, txt("Infobulle…"), entries));
      }
    });
  }

  // un cercle ou un camembert posé au bord du territoire dépasse de son point : la marge qu'il lui faut
  function overhang(view) {
    var B = view.block, most = 0;
    if (view.group) view.group.eachLayer(function (layer) {
      if (layer.getRadius && layer.options.fillOpacity !== 0) most = Math.max(most, layer.getRadius());
    });
    if (B && B.template === "colored_symbols") most = Math.max(most, B.maxRadius || 0);
    if (B && B.template === "pie") most = Math.max(most, (B.fixed ? B.fixedRadius : B.radius) || 0);
    var size = view.map.getSize();
    return Math.min(Math.ceil(most), Math.floor(Math.min(size.x, size.y) / 8));
  }

  function fitView(view) {
    // avec des niveaux, le territoire choisi (ses contours peuvent encore être en cours de chargement)
    var bounds = view.bounds || (view.group ? view.group.getBounds() : null);
    if (bounds && bounds.isValid()) {                 // le territoire à côté ou au-dessus de la légende
      var legend = view.map.getContainer().querySelector(".legend"), size = view.map.getSize();
      var open = legend && !legend.classList.contains("collapsed");
      var side = open && legend.offsetWidth < 0.45 * size.x ? legend.offsetWidth + 10 : 0;
      var foot = open && legend.offsetHeight < 0.45 * size.y ? legend.offsetHeight + 10 : 0;
      // la place réservée à la légende est celle qui laisse le plus grand dessin
      var pad = overhang(view), both = 2 * pad;
      var below = foot && (!side || view.map.getBoundsZoom(bounds, false, L.point(both, both + foot)) >
                                    view.map.getBoundsZoom(bounds, false, L.point(both + side, both)));
      view.map.fitBounds(bounds, { paddingTopLeft: [pad + (below ? 0 : side), pad],
                                   paddingBottomRight: [pad, pad + (below ? foot : 0)] });
    }
    else view.map.setView([0, 0], 2);
    view.framed = { zoom: view.map.getZoom(), center: view.map.getCenter() };
  }
  function fitMap() { views.forEach(function (view) { if (!view.tile.hidden) fitView(view); }); }
  function mapVisible() { return views.some(function (view) { return !view.tile.hidden; }); }

  function selectionOf(cid) { return selected >= 0 && pageOfComponent[cid] === selectedPage ? selected : -1; }
  function rowsInScope() {
    if (selected >= 0 && current && current.id === selectedPage) return [selected];
    var rows = [];
    for (var i = 0; i < N; i++) if (mainView.visible[i]) rows.push(i);
    return rows;
  }

  // ---- panneaux ----
  var tableRows = [];
  var cards = document.getElementById("cards"), cardTiles = [];
  function refreshCards(rows) {
    cardTiles.forEach(function (card) { card.remove(); });       // elles ont pu être rangées ailleurs
    cardTiles = [];
    (byType.indicator || []).forEach(function (component) {
      if (!onPage(component.id)) return;
      var indicator = indicators[component.options.indicator];
      if (!indicator) return;
      var card = el("div", null, "tile card");
      card.id = "tile-" + component.id;
      var used = rowsFor(indicator.dataset, rowsOf(component.id, rows), component.id);
      var shownValue = compute(indicator, used), note = "", delta = evolution(indicator, used);
      if (levels) {
        var at = levels.value(indicator, shownValue, used, filters.some(isActive) || selected >= 0);
        if (at.value !== shownValue) delta = null;      // valeur fournie par un niveau : rien à comparer
        shownValue = at.value;
        note = at.note || "";
      }
      card.append(el("span", indicator.label), el("b", format(shownValue, indicator.unit, indicator.decimals)));
      if (delta !== null) card.appendChild(el("small", evolutionText(indicator, delta), "trend"));
      if (note) card.appendChild(el("small", note, "level-note"));
      if (indicator.subtitle) card.appendChild(el("small", indicator.subtitle));
      if (indicator.source) card.appendChild(el("small", txt("Source : ") + indicator.source, "src"));
      cards.appendChild(card);
      cardTiles.push(card);
    });
    placeTiles();
  }

  // ---- tuiles de présentation : titre, texte (affiché tel quel), image ou logo ----
  var decorTiles = [];
  // ---- texte mis en forme : titres (#), listes (- ou 1.), **gras**, *italique*, `code`, [lien](adresse) ----
  function inlineMarks(parent, text) {
    var pattern = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[[^\]]+\]\([^)\s]+\))/;
    text.split(pattern).forEach(function (part) {
      if (!part) return;
      var link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(part);
      if (link && /^(https?:\/\/|mailto:)/i.test(link[2])) {
        var a = el("a", link[1]);
        a.href = link[2];
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        parent.appendChild(a);
      } else if (/^\*\*[^*]+\*\*$/.test(part)) parent.appendChild(el("strong", part.slice(2, -2)));
      else if (/^\*[^*]+\*$/.test(part)) parent.appendChild(el("em", part.slice(1, -1)));
      else if (/^`[^`]+`$/.test(part)) parent.appendChild(el("code", part.slice(1, -1)));
      else parent.appendChild(document.createTextNode(part));
    });
  }
  function markdownBody(text) {
    var root = el("div", null, "markdown"), list = null, paragraph = null;
    function close() { list = null; paragraph = null; }
    text.split(/\r?\n/).forEach(function (raw) {
      var line = raw.replace(/\s+$/, ""), m;
      if (!line.trim()) { close(); return; }
      if ((m = /^(#{1,3})\s+(.*)$/.exec(line))) {
        close();
        var h = el("h" + (m[1].length + 1));
        inlineMarks(h, m[2]);
        root.appendChild(h);
      } else if ((m = /^\s*([-*]|\d+\.)\s+(.*)$/.exec(line))) {
        var ordered = /\d/.test(m[1]);
        if (!list || list.tagName !== (ordered ? "OL" : "UL")) {
          list = el(ordered ? "ol" : "ul");
          root.appendChild(list);
          paragraph = null;
        }
        var li = el("li");
        inlineMarks(li, m[2]);
        list.appendChild(li);
      } else {
        list = null;
        if (!paragraph) { paragraph = el("p"); root.appendChild(paragraph); }
        else paragraph.appendChild(document.createElement("br"));
        inlineMarks(paragraph, line);
      }
    });
    return root;
  }
  function factsBody(text) {                         // « Libellé : valeur », une information par ligne
    var root = el("div", null, "facts");
    text.split(/\r?\n/).forEach(function (line) {
      if (!line.trim()) return;
      var at = line.indexOf(":"), card = el("div", null, "fact");
      card.append(el("span", at > 0 ? line.slice(0, at).trim() : ""), el("b", at > 0 ? line.slice(at + 1).trim() : line.trim()));
      root.appendChild(card);
    });
    return root;
  }
  function buildDecor() {
    var holder = document.querySelector("main");
    D.components.forEach(function (c) {
      if (c.type !== "text" && c.type !== "image" && c.type !== "group") return;
      var o = c.options || {}, tile;
      if (c.type === "group") {                       // cadre titré, sous les tuiles posées dedans
        tile = el("section", null, "tile group-tile");
        tile.appendChild(el("h2", o.title || ""));
        tile.setAttribute("aria-label", o.title || txt("Groupe"));
      } else if (c.type === "image") {
        tile = el("section", null, "tile image-tile");
        var img = document.createElement("img");
        img.src = o.src;
        img.alt = o.alt || "";
        tile.appendChild(img);
      } else {
        var title = o.style === "title";
        tile = el("section", null, "tile text-tile" + (title ? " title-tile" : "") +
                  (o.style === "markdown" ? " markdown-tile" : o.style === "facts" ? " facts-tile" : ""));
        var body;
        if (o.style === "markdown") body = markdownBody(o.text || "");
        else if (o.style === "facts") body = factsBody(o.text || "");
        else body = el(title ? "h2" : "p", o.text || "");
        body.style.textAlign = o.align || "left";
        tile.appendChild(body);
      }
      tile.id = "tile-" + c.id;
      tile.hidden = true;
      holder.appendChild(tile);
      decorTiles.push({ id: c.id, tile: tile });
    });
  }

  // ---- disposition : cadres de la page (x, y, largeur, hauteur en unités de grille) ----
  var grid = D.grid || { columns: 12, row: 40, gap: 10 };
  var mainBox = document.querySelector("main");
  mainBox.style.setProperty("--cols", grid.columns);
  mainBox.style.setProperty("--row", grid.row + "px");
  mainBox.style.setProperty("--gap", grid.gap + "px");
  // format d'impression choisi dans l'éditeur (valeurs connues seulement, rien d'autre n'est écrit)
  (function () {
    var p = (D.metadata || {}).print || {};
    var size = { A4: "A4", A3: "A3", A5: "A5", letter: "letter" }[p.size || "A4"];
    var orientation = { portrait: "portrait", landscape: "landscape" }[p.orientation || "portrait"];
    if (!size || !orientation) return;
    var style = document.createElement("style");
    style.textContent = "@page { size: " + size + " " + orientation + "; margin: 10mm; }";
    document.head.appendChild(style);
    document.body.setAttribute("data-print", size + "-" + orientation);
  })();
  function tileOf(id) {
    if (id === "map") return mainView.tile;
    if (id === "sources") return document.getElementById("sources-box");
    var component = (D.components || []).filter(function (c) { return c.id === id; })[0];
    if (component && component.id === "table") return document.getElementById("table-box");
    return document.getElementById("tile-" + id);
  }
  function placeTiles() {
    var frames = (current && current.frames) || {};
    Object.keys(frames).forEach(function (id) {
      var tile = tileOf(id), f = frames[id];
      if (!tile) return;
      tile.style.gridColumn = (f[0] + 1) + " / span " + f[2];
      tile.style.gridRow = (f[1] + 1) + " / span " + f[3];
      tile.style.setProperty("--h", f[3]);
      tile.style.order = f[1] * grid.columns + f[0];
    });
  }

  // L'ordre dans la page suit l'ordre à l'écran : c'est celui du clavier, des lecteurs d'écran et de
  // l'impression. Les tuiles ne sont déplacées que si cet ordre change.
  function sortTiles() {
    var tiles = Object.keys((current && current.frames) || {}).map(tileOf)
      .filter(function (t) { return t && !t.hidden; });
    var at = function (t) { return [parseInt(t.style.gridRowStart, 10) || 0, parseInt(t.style.gridColumnStart, 10) || 0]; };
    tiles.sort(function (a, b) { return at(a)[0] - at(b)[0] || at(a)[1] - at(b)[1]; });
    var ordered = tiles.every(function (t, k) {
      return !k || (tiles[k - 1].compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING);
    });
    if (ordered) return;
    var focused = document.activeElement;
    tiles.forEach(function (t) { mainBox.appendChild(t); });
    if (focused && focused !== document.body && document.activeElement !== focused) focused.focus({ preventScroll: true });
  }

  // Sources : quand toutes les tuiles d'un onglet citent la même, elle est écrite une fois en bas de l'onglet.
  // Les mentions restent dans les tuiles (agrandissement, images exportées) et reviennent si elles diffèrent.
  var pageSource = el("p", null, "page-src");
  function pageSources(items) {
    var mentions = [], seen = Object.create(null), count = 0;
    items.forEach(function (t) {
      Array.prototype.forEach.call(t.tile.querySelectorAll(".tile-src, .card .src, :scope > .src"), function (line) {
        if (!line.textContent) return;
        mentions.push(line);
        if (!seen[line.textContent]) { seen[line.textContent] = true; count += 1; }
      });
    });
    var once = count === 1 && mentions.length > 1;
    mentions.forEach(function (line) { line.classList.toggle("shared", once); });
    pageSource.textContent = once ? mentions[0].textContent : "";
    pageSource.hidden = !once;
  }

  // Une couche nommée comme un fichier (« communes_exemple ») se lit mieux en clair.
  function plainName(name) {
    if (name.indexOf("_") < 0 || name.indexOf(" ") >= 0) return name;
    var text = name.replace(/_+/g, " ").trim();
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  // La carte ne laisse pas de trou sous elle quand la colonne voisine est plus longue : elle grandit jusqu'à la
  // hauteur de l'écran, puis reste visible pendant le défilement. Seulement si rien n'est posé sous elle.
  function stickMap(items) {
    var map = items.filter(function (t) { return t.tile === mainView.tile; })[0];
    mainView.tile.classList.remove("sticky");
    if (!map || map.tile.classList.contains("expanded")) return;
    var under = items.some(function (o) {
      return o !== map && o.newY >= map.newY + map.newH && o.x < map.x + map.w && map.x < o.x + o.w;
    });
    var bottom = Math.max.apply(null, items.map(function (o) { return o.newY + o.newH; }));
    var span = bottom - map.newY;
    var screen = Math.floor((mainBox.clientHeight - 2 * grid.gap + grid.gap) / (grid.row + grid.gap));
    if (under || span <= map.newH || map.newH > screen) return;
    var high = Math.max(map.newH, Math.min(span, screen - map.newY));
    map.tile.style.gridRow = (map.newY + 1) + " / span " + span;
    map.tile.style.setProperty("--h", high);
    map.tile.classList.add("sticky");
  }

  // une carte dont la tuile a changé de taille est recadrée, sauf si le lecteur l'a déjà déplacée
  function resizeMaps() {
    views.forEach(function (view) {
      if (view.tile.hidden || !view.map) return;
      var before = view.map.getSize(), still = view.framed && view.map.getZoom() === view.framed.zoom &&
        view.map.getCenter().equals(view.framed.center);
      view.map.invalidateSize();
      if (still && !view.map.getSize().equals(before)) fitView(view);
    });
  }

  // Barres, camembert, matrice, tableau : leur contenu a sa propre hauteur. La tuile la prend (plus courte
  // que prévu plutôt qu'un grand blanc ; un graphique peut aussi grandir, de GROW_ROWS rangées au plus,
  // plutôt que de défiler) et ce qui est dessous suit. Les tuiles côte à côte de même hauteur le restent.
  var MIN_FIT_ROWS = 2, GROW_ROWS = 16, MAX_FIT_ROWS = 40;
  function cardRows(tile) {                // un chiffre avec évolution et sous-titre demande plus de place
    var first = tile.firstElementChild, last = tile.lastElementChild;
    if (!first) return null;
    var style = window.getComputedStyle(tile);
    var high = last.getBoundingClientRect().bottom - first.getBoundingClientRect().top +
      parseFloat(style.paddingTop) + parseFloat(style.paddingBottom) + parseFloat(window.getComputedStyle(last).marginBottom);
    return Math.ceil((high + grid.gap) / (grid.row + grid.gap));
  }
  function textRows(tile) {
    var body = tile.firstElementChild, style = window.getComputedStyle(tile);
    if (!body) return null;
    var high = body.scrollHeight + parseFloat(style.paddingTop) + parseFloat(style.paddingBottom);
    return Math.max(1, Math.ceil((high + grid.gap) / (grid.row + grid.gap)));
  }
  function contentRows(tile) {
    var body = tile.querySelector(".tile-body");
    if (!body || !body.lastElementChild) return null;
    var top = body.getBoundingClientRect().top - body.scrollTop, bottom = 0;
    var end = body.appendChild(el("div"));       // repère : se place après la marge du dernier élément
    Array.prototype.forEach.call(body.children, function (child) {
      bottom = Math.max(bottom, child.getBoundingClientRect().bottom - top);
    });
    body.removeChild(end);
    var around = tile.offsetHeight - body.clientHeight;           // titre, source, marges
    return Math.max(MIN_FIT_ROWS, Math.ceil((bottom + around + grid.gap) / (grid.row + grid.gap)));
  }
  function fitTiles() {
    var frames = (current && current.frames) || {};
    var items = Object.keys(frames).map(function (id) {
      var tile = tileOf(id), f = frames[id];
      return tile && !tile.hidden ? { id: id, tile: tile, x: f[0], y: f[1], w: f[2], h: f[3] } : null;
    }).filter(Boolean);
    placeTiles();
    pageSources(items);
    var grouped = items.some(function (t) { return t.tile.classList.contains("group-tile"); });
    if (grouped) {                              // un cadre titré garde la disposition dessinée
      mainView.tile.classList.remove("sticky");
      sortTiles();
      placeSource(items.map(function (t) { return t.y + t.h; }));
      resizeMaps();
      return;
    }
    var graphs = {}, tables = tableTiles.map(function (s) { return s.tile; });
    chartTiles.forEach(function (s) { graphs[s.tile.id] = !s.asTable; });
    var main = document.getElementById("table-box");
    if (main) tables.push(main);
    items.forEach(function (t) {
      var graph = graphs[t.tile.id], fits = graph !== undefined || tables.indexOf(t.tile) >= 0;
      var need = fits && !t.tile.classList.contains("expanded") ? contentRows(t.tile) : null;
      var most = graph ? Math.min(MAX_FIT_ROWS, t.h + GROW_ROWS) : t.h;
      if (t.tile.classList.contains("text-tile") && !t.tile.classList.contains("title-tile")) {
        need = textRows(t.tile);
        most = Math.min(MAX_FIT_ROWS, t.h + GROW_ROWS);
      }
      t.fit = need === null ? t.h : Math.min(most, need);
      if (t.tile.classList.contains("card")) t.fit = Math.max(t.h, cardRows(t.tile) || t.h);
    });
    if (window.matchMedia("(max-width: 760px)").matches) {      // une colonne : seule la hauteur compte
      mainView.tile.classList.remove("sticky");
      items.forEach(function (t) { t.tile.style.setProperty("--h", t.fit); });
      sortTiles();
      placeSource([]);
      resizeMaps();
      return;
    }
    items.forEach(function (t) {              // côte à côte et de même hauteur : ils le restent
      t.newH = Math.max.apply(null, items.filter(function (o) { return o.y === t.y && o.h === t.h; })
        .map(function (o) { return o.fit; }));
    });
    items.sort(function (a, b) { return a.y - b.y || a.x - b.x; });
    items.forEach(function (t) {
      var above = items.filter(function (o) {
        return o !== t && o.y + o.h <= t.y && o.x < t.x + t.w && t.x < o.x + o.w;
      });
      t.newY = t.y;
      if (above.length) {
        var gap = t.y - Math.max.apply(null, above.map(function (o) { return o.y + o.h; }));
        t.newY = gap + Math.max.apply(null, above.map(function (o) { return o.newY + o.newH; }));
      }
      t.tile.style.gridRow = (t.newY + 1) + " / span " + t.newH;
      t.tile.style.setProperty("--h", t.newH);
    });
    stickMap(items);
    sortTiles();
    placeSource(items.map(function (t) { return t.newY + t.newH; }));
    resizeMaps();
  }
  function placeSource(bottoms) {                  // sous la dernière tuile, à la fin dans l'ordre de lecture
    mainBox.appendChild(pageSource);
    pageSource.style.gridRow = bottoms.length ? String(Math.max.apply(null, bottoms) + 1) : "auto";
  }

  // Lecteurs d'écran : chaque tableau porte le titre de sa tuile et la portée de ses en-têtes, chaque dessin
  // un nom qui renvoie à ses valeurs.
  function describe() {
    Array.prototype.forEach.call(mainBox.querySelectorAll(".tile"), function (tile) {
      var title = tile.querySelector("h2");
      if (!title) return;
      if (!title.id) title.id = (tile.id || "tile") + "-title";
      Array.prototype.forEach.call(tile.querySelectorAll(".tile-body table"), function (table) {
        table.setAttribute("aria-labelledby", title.id);
        Array.prototype.forEach.call(table.querySelectorAll("th"), function (th) {
          th.setAttribute("scope", th.parentNode.rowIndex === 0 ? "col" : "row");
        });
      });
      var drawings = ".tile-body.chart > svg, .tile-body.chart .pie-box > svg, .tile-body.chart .zoomed > svg";
      Array.prototype.forEach.call(tile.querySelectorAll(drawings), function (svg) {
        svg.setAttribute("role", svg.querySelector(".pick") ? "group" : "img");
        svg.setAttribute("aria-label", title.textContent + txt(" (graphique ; valeurs avec le bouton « Tableau »)"));
      });
    });
  }
  new MutationObserver(describe).observe(mainBox, { childList: true, subtree: true });

  // ---- graphiques : même calcul que core/charts.py (somme, valeurs absentes écartées) ----
  var PALETTE = ["#2f6db5", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#9c755f",
                 "#ff9da7", "#bab0ac", "#4e79a7", "#a0cbe8"];
  var PYRAMID = ["#2f6db5", "#f28e2b"];
  A11y.register(PALETTE);
  function sumOf(column, rows) {
    if (!column) return null;
    var s = 0, n = 0;
    for (var k = 0; k < rows.length; k++) if (valid(column[rows[k]])) { s += column[rows[k]]; n++; }
    return n ? s : null;
  }
  function groupRows(name, rows, C) {
    var column = C[name], groups = Object.create(null), order = [];
    rows.forEach(function (i) {
      var key = column[i] === null || column[i] === undefined ? "(vide)" : String(column[i]);
      if (!groups[key]) { groups[key] = []; order.push(key); }
      groups[key].push(i);
    });
    return { order: order, groups: groups };
  }
  function chartData(o, mainRows, cid) {
    return chartDataOf(o, columnsOf(o.dataset), rowsFor(o.dataset, mainRows, cid), mainRows, cid);
  }
  // « Total », « Sous-total », « Ensemble » : mêmes mots que core/totals.py
  var TOTAL_LABEL = /^(?:(?:grand|sous|sub)[ -]?)?(?:total|totale|totaux|totals)\b|\b(?:total|totale|totaux)$|^(?:ensemble|all|overall)$|\bensemble\)/;
  function isTotalLabel(value) {
    if (value === null || value === undefined) return false;
    return TOTAL_LABEL.test(String(value).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
      .replace(/_/g, " ").split(/\s+/).filter(Boolean).join(" "));
  }
  // lignes à tracer : sans celles que le graphique écarte (`exclude`, comme core/charts.py)
  var EXCLUDABLE = ["bar", "stacked", "grouped", "pyramid", "box", "sankey", "matrix"];
  function keptRows(o, A, rows) {
    var kind = o.kind || "bar", excluded = o.exclude || [];
    if (!excluded.length || EXCLUDABLE.indexOf(kind) < 0) return rows;
    var names = kind === "sankey" || kind === "matrix" ? [o.origin, o.destination] : [o.category];
    var read = names.map(function (n) { return A[n]; }).filter(Boolean);
    return rows.filter(function (i) {
      return !read.some(function (column) {
        var v = column[i];
        return excluded.indexOf(v === null || v === undefined ? "(vide)" : String(v)) >= 0;
      });
    });
  }
  function chartDataOf(o, A, rows, mainRows, cid) {
    var kind = o.kind || "bar", series = o.series || [], g, data;
    rows = keptRows(o, A, rows);
    var childNames = levels ? levels.column(o.category, o.dataset) : null;
    if (childNames) {                                       // « par entité » : les unités du niveau affiché
      A = Object.assign({}, A);
      A[o.category] = childNames;
    }
    if (o.skipTotals && A[o.category]) rows = rows.filter(function (i) { return !isTotalLabel(A[o.category][i]); });
    if (kind === "scatter") {                                // un point par entité
      var xs = A[o.x], ys = A[o.y], names = o.label ? A[o.label] : null;
      var points = rows.filter(function (i) { return valid(xs[i]) && valid(ys[i]); });
      data = { categories: [], series: [o.x, o.y], values: [], total: points.length };
      points.slice(0, MAX_POINTS).forEach(function (i) {
        data.categories.push(names ? (names[i] === null || names[i] === undefined ? "(vide)" : String(names[i])) : String(i + 1));
        data.values.push([xs[i], ys[i]]);
      });
      data.unit = o.unit; data.decimals = o.decimals;
      return data;
    }
    if (kind === "histogram" || kind === "box") return distribution(o, A, rows);
    if (kind === "ternary") return ternary(o, A, rows);
    if (kind === "sankey" || kind === "matrix") return flows(o, A, rows);
    if (kind === "lorenz") return lorenz(o, A, rows);
    if (kind === "rank") return rankSize(o, A, rows);
    if (kind === "pyramid" && (o.split || o.left2)) return twoPyramids(o, mainRows, cid);
    if (kind === "time") {                                   // une valeur par période, dans l'ordre du temps
      var size = { year: 4, month: 7, day: 10 }[o.period || "year"] || 4, periods = Object.create(null), ind = indicators[o.indicator];
      rows.forEach(function (i) {
        var day = dayOf(A[o.date][i]);
        if (day !== null) (periods[day.slice(0, size)] = periods[day.slice(0, size)] || []).push(i);
      });
      var keys = Object.keys(periods).sort();
      data = { categories: keys, series: [ind.label],
               values: keys.map(function (k) { return [compute(ind, periods[k])]; }),
               unit: ind.unit, decimals: ind.decimals };
      if (o.percent) {
        var sum = 0;
        data.values.forEach(function (r) { if (valid(r[0])) sum += r[0]; });
        data.values = data.values.map(function (r) { return [valid(r[0]) && sum ? 100 * r[0] / sum : null]; });
        data.unit = "%";
        if (data.decimals === null || data.decimals === undefined) data.decimals = 1;
      }
      return data;
    }
    if (kind === "bar") {
      var indicator = indicators[o.indicator];
      g = groupRows(o.category, rows, A);
      data = { categories: g.order, series: [indicator.label],
               values: g.order.map(function (k) { return [compute(indicator, g.groups[k])]; }) };
      var order = data.categories.map(function (c, k) { return k; })
        .sort(function (a, b) { return (data.values[b][0] || 0) - (data.values[a][0] || 0); });
      data.categories = order.map(function (k) { return data.categories[k]; });
      data.values = order.map(function (k) { return data.values[k]; });
      data.unit = indicator.unit; data.decimals = indicator.decimals;
    } else if (kind === "fields") {
      data = { categories: series.map(function (s) { return s.label; }), series: [o.unit || txt("valeur")],
               values: series.map(function (s) { return [sumOf(A[s.field], rows)]; }) };
    } else if (kind === "stacked" || kind === "grouped") {
      g = groupRows(o.category, rows, A);
      data = { categories: g.order, series: series.map(function (s) { return s.label; }),
               values: g.order.map(function (k) {
                 return series.map(function (s) { return sumOf(A[s.field], g.groups[k]); });
               }) };
    } else {
      var labels = [o.leftLabel || txt("Gauche"), o.rightLabel || txt("Droite")];
      if (o.bands && o.bands.length) {
        data = { categories: o.bands.map(function (b) { return b.label; }), series: labels,
                 values: o.bands.map(function (b) { return [sumOf(A[b.left], rows), sumOf(A[b.right], rows)]; }) };
      } else {
        g = groupRows(o.category, rows, A);
        data = { categories: g.order, series: labels,
                 values: g.order.map(function (k) {
                   return [sumOf(A[o.left], g.groups[k]), sumOf(A[o.right], g.groups[k])];
                 }) };
      }
    }
    if (o.display === "line" && kind !== "fields" && data.categories.length >= 4 &&
        data.categories.every(function (c) { return /^\s*(19|20)\d\d(\.0)?\s*$/.test(c); })) {
      var years = data.categories.map(function (c, k) { return k; })     // des années : dans l'ordre
        .sort(function (a, b) { return Number(data.categories[a]) - Number(data.categories[b]); });
      data.categories = years.map(function (k) { return data.categories[k]; });
      data.values = years.map(function (k) { return data.values[k]; });
    }
    if (kind !== "bar") { data.unit = o.unit; data.decimals = o.decimals; }
    if (o.percent) {
      data.unit = "%";
      if (kind === "stacked") {
        data.values = data.values.map(function (row) {
          var total = row.reduce(function (a, v) { return a + (valid(v) ? v : 0); }, 0);
          return row.map(function (v) { return valid(v) && total ? 100 * v / total : null; });
        });
      } else {
        var all = 0;
        data.values.forEach(function (row) { row.forEach(function (v) { if (valid(v)) all += v; }); });
        data.values = data.values.map(function (row) {
          return row.map(function (v) { return valid(v) && all ? 100 * v / all : null; });
        });
      }
      if (data.decimals === null || data.decimals === undefined) data.decimals = 1;
    }
    return data;
  }

  // ---- distributions : même calcul que core/charts.py (histogramme, boîtes à moustaches) ----
  var MAX_BOXES = 30, MAX_OUTLIERS = 100;
  var BOX_SERIES = [txt("Moustache basse"), "Q1", txt("Médiane"), "Q3", txt("Moustache haute"), txt("Effectif")];
  var measures = {};                                     // valeurs de toutes les lignes, par graphique
  function measure(o, A) {
    var key = [o.dataset || "", o.x, o.denominator || ""].join("\u0001");
    if (!measures[key]) {
      var xs = A[o.x], ds = o.denominator ? A[o.denominator] : null;
      var values = xs.map(function (v, i) {
        if (!valid(v)) return null;
        if (!ds) return v;
        return valid(ds[i]) && ds[i] ? v / ds[i] : null;
      });
      var low = null, high = null;
      values.forEach(function (v) {
        if (v === null) return;
        if (low === null || v < low) low = v;
        if (high === null || v > high) high = v;
      });
      measures[key] = { values: values, low: low, high: high };
    }
    return measures[key];
  }
  function quantile(ordered, share) {
    var position = (ordered.length - 1) * share, low = Math.floor(position);
    var high = Math.min(low + 1, ordered.length - 1);
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low);
  }
  function distribution(o, A, rows) {
    var m = measure(o, A), values = m.values;
    if (m.low === null) return { categories: [], series: [], values: [] };
    var span = m.high - m.low || Math.abs(m.high);
    var digits = o.decimals === null || o.decimals === undefined ?
      (span < 1 ? 3 : span < 10 ? 2 : span < 100 ? 1 : 0) : o.decimals;
    if (o.kind === "histogram") {
      var bins = m.high > m.low ? o.bins || 10 : 1, width = (m.high - m.low) / bins, counts = [], k;
      for (k = 0; k < bins; k++) counts.push(0);
      rows.forEach(function (i) {
        if (values[i] !== null) counts[width ? Math.min(bins - 1, Math.floor((values[i] - m.low) / width)) : 0]++;
      });
      var labels = counts.map(function (c, b) {
        return format(m.low + b * width, null, digits) + " – " +
          format(b < bins - 1 ? m.low + (b + 1) * width : m.high, null, digits);
      });
      var total = counts.reduce(function (a, b) { return a + b; }, 0);
      return { categories: labels, series: [txt("Entités")], low: m.low, high: m.high, digits: digits,
               unit: o.percent ? "%" : null, decimals: o.percent ? 1 : null,
               values: counts.map(function (c) { return [o.percent ? (total ? 100 * c / total : null) : c]; }) };
    }
    var groups = Object.create(null), order = [];
    rows.forEach(function (i) {
      if (values[i] === null) return;
      var v = o.category ? A[o.category][i] : txt("Ensemble");
      var key = v === null || v === undefined ? "(vide)" : String(v);
      if (!groups[key]) { groups[key] = []; order.push(key); }
      groups[key].push([values[i], i]);
    });
    var data = { categories: [], series: BOX_SERIES, values: [], outliers: [], low: m.low, high: m.high,
                 digits: digits, unit: o.unit, decimals: digits, total: order.length };
    order.slice(0, MAX_BOXES).forEach(function (key) {
      var members = groups[key].sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
      var ordered = members.map(function (p) { return p[0]; });
      var q1 = quantile(ordered, 0.25), median = quantile(ordered, 0.5), q3 = quantile(ordered, 0.75);
      var reach = 1.5 * (q3 - q1);
      var inside = ordered.filter(function (v) { return v >= q1 - reach && v <= q3 + reach; });
      var first = inside[0], last = inside[inside.length - 1];
      data.categories.push(key);
      data.values.push([first, q1, median, q3, last, ordered.length]);
      data.outliers.push(members.filter(function (p) { return p[0] < first || p[0] > last; })
        .slice(0, MAX_OUTLIERS).map(function (p) {
          var name = o.label ? A[o.label][p[1]] : p[1] + 1;
          return [name === null || name === undefined ? "(vide)" : String(name), p[0]];
        }));
    });
    return data;
  }
  // Les graphiques sont dessinés à la taille réelle de leur tuile : l'agrandissement les redessine,
  // et les textes gardent une taille lisible.
  var FONT = 11;
  function svgText(svg, x, y, text, anchor) {
    var node = svgEl("text", { x: x, y: y, "text-anchor": anchor || "start", "font-size": FONT, fill: "#555" });
    node.textContent = text;
    svg.appendChild(node);
  }
  function room(target, reserve, minW, minH) {      // place disponible sous ce qui est déjà dessiné
    var used = reserve || 0;
    Array.prototype.forEach.call(target.children, function (c) { used += c.offsetHeight; });
    return { W: Math.max(minW || 260, Math.floor(target.clientWidth || 400) - 2),
             H: Math.max(minH || 150, Math.floor(target.clientHeight || 240) - used - 4) };
  }
  function canvasSvg(W, H, kind) {
    return svgEl("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, "class": kind, role: "img" });
  }
  function ticks(low, high, count) {                // graduations rondes : 1, 2 ou 5 × 10^n
    var raw = (high - low) / Math.max(1, count);
    if (!(raw > 0)) return [low];
    var size = Math.pow(10, Math.floor(Math.log10(raw))), step = 10 * size, out = [], k;
    [5, 2, 1].forEach(function (s) { if (s * size >= raw) step = s * size; });
    for (k = Math.ceil(low / step - 1e-9); k * step <= high + step * 1e-9; k++) out.push(+(k * step).toFixed(10));
    return out;
  }
  function gridLine(svg, x1, y1, x2, y2, color) {
    svg.appendChild(svgEl("line", { x1: (+x1).toFixed(1), y1: (+y1).toFixed(1), x2: (+x2).toFixed(1),
                                    y2: (+y2).toFixed(1), stroke: color || "#e2e6ec", "stroke-width": 1 }));
  }
  function measureName(o) {                          // libellés saisis, pas les noms de champs
    var x = labelOf(o.dataset, o.x);
    return o.denominator ? x + " / " + labelOf(o.dataset, o.denominator) : x;
  }
  function drawHistogram(target, data, o) {
    if (!data.values.length) { target.appendChild(el("div", txt("Aucune donnée"), "warn")); return; }
    var size = room(target), W = size.W, H = size.H, L = 4 * FONT, B = 3 * FONT, T = FONT, R = FONT;
    var n = data.values.length, max = data.values.reduce(function (a, r) { return Math.max(a, r[0] || 0); }, 0) || 1;
    var levels = ticks(0, max, Math.max(2, Math.floor((H - T - B) / (4 * FONT))));
    if (data.values.every(function (r) { return Number.isInteger(r[0] || 0); }))       // des effectifs : entiers
      levels = levels.filter(Number.isInteger);
    var top = Math.max(max, levels[levels.length - 1]);
    function x(v) { return L + (W - L - R) * (data.high > data.low ? (v - data.low) / (data.high - data.low) : v - data.low); }
    function y(v) { return H - B - (H - T - B) * v / top; }
    var svg = canvasSvg(W, H, "scatter-chart");
    levels.forEach(function (v) {
      gridLine(svg, L, y(v), W - R, y(v));
      svgText(svg, L - 4, y(v) + FONT / 3, format(v, data.unit, 0), "end");
    });
    data.values.forEach(function (row, k) {
      var step = (W - L - R) / n, value = row[0] || 0;
      svg.appendChild(tip(svgEl("rect", { x: (L + k * step + 0.5).toFixed(1), y: y(value).toFixed(1),
                                          width: Math.max(1, step - 1).toFixed(1), height: (H - B - y(value)).toFixed(1),
                                          fill: PALETTE[0] }),
                          data.categories[k] + txt(" : ") + format(row[0], data.unit, data.decimals)));
    });
    gridLine(svg, L, H - B, W - R, H - B, "#999");
    var marks = data.high > data.low ? ticks(data.low, data.high, Math.max(2, Math.floor((W - L - R) / (7 * FONT)))) : [data.low];
    marks.forEach(function (v) {
      gridLine(svg, x(v), H - B, x(v), H - B + 4, "#999");
      svgText(svg, x(v), H - B + FONT + 4, format(v, null, data.digits), "middle");
    });
    svgText(svg, (L + W - R) / 2, H - 3, measureName(o), "middle");
    target.appendChild(svg);
  }
  function drawBoxes(target, data, o) {
    if (!data.values.length) { target.appendChild(el("div", txt("Aucune donnée"), "warn")); return; }
    var n = data.values.length, size = room(target, data.total > n ? 18 : 0, 260, n * 2 * FONT + 3 * FONT);
    var W = size.W, B = 3 * FONT, T = 6, R = 2 * FONT;
    var longest = data.categories.reduce(function (a, c) { return Math.max(a, c.length); }, 0);
    var L = Math.min(Math.round(W * 0.35), Math.round(longest * FONT * 0.6) + 12);
    var line = Math.min(5 * FONT, (size.H - T - B) / n), H = Math.round(T + n * line + B);
    var fmt = function (v) { return format(v, data.unit, data.digits); };
    var high = data.high > data.low ? data.high : data.low + 1;
    var marks = ticks(data.low, high, Math.max(2, Math.floor((W - L - R) / (7 * FONT))));
    var low = data.low, pad = (high - low) * 0.02;
    low -= pad; high += pad;
    function x(v) { return (L + (W - L - R) * (v - low) / (high - low)).toFixed(1); }
    var svg = canvasSvg(W, H, "box-chart"), room2 = Math.max(1, Math.floor(L / (FONT * 0.6)));
    marks.forEach(function (v) {
      gridLine(svg, x(v), T, x(v), H - B);
      svgText(svg, x(v), H - B + FONT + 3, format(v, data.unit, null), "middle");
    });
    gridLine(svg, L, H - B, W - R, H - B, "#999");
    svgText(svg, (L + W - R) / 2, H - 3, measureName(o), "middle");
    var half = Math.min(14, line * 0.35);
    data.values.forEach(function (row, k) {
      var y = T + k * line + line / 2, name = data.categories[k];
      var text = name + txt(" — médiane ") + fmt(row[2]) + txt(", quartiles ") + fmt(row[1]) + txt(" à ") + fmt(row[3]) +
        txt(", moustaches ") + fmt(row[0]) + txt(" à ") + fmt(row[4]) + " (" + number.format(row[5]) + txt(" valeurs)");
      svgText(svg, L - 6, y + FONT / 3, name.length > room2 ? name.slice(0, room2 - 1) + "…" : name, "end");
      pickable(svg.lastChild, name);
      svg.appendChild(svgEl("line", { x1: x(row[0]), x2: x(row[4]), y1: y, y2: y, stroke: "#555" }));
      [row[0], row[4]].forEach(function (v) {
        svg.appendChild(svgEl("line", { x1: x(v), x2: x(v), y1: y - half * 0.7, y2: y + half * 0.7, stroke: "#555" }));
      });
      svg.appendChild(tip(svgEl("rect", { x: x(row[1]), y: y - half, width: Math.max(1, x(row[3]) - x(row[1])),
                                          height: 2 * half, fill: PALETTE[0], "fill-opacity": 0.45, stroke: PALETTE[0] }), text));
      pickable(svg.lastChild, name, true);
      svg.appendChild(svgEl("line", { x1: x(row[2]), x2: x(row[2]), y1: y - half, y2: y + half, stroke: "#14365c", "stroke-width": 2.5 }));
      data.outliers[k].forEach(function (p) {
        svg.appendChild(tip(svgEl("circle", { cx: x(p[1]), cy: y, r: 3, fill: "none", stroke: "#d7191c" }),
                            p[0] + txt(" : ") + fmt(p[1])));
      });
    });
    target.appendChild(svg);
    if (data.total > data.values.length) {
      target.appendChild(el("div", data.values.length + txt(" boîtes affichées sur ") + data.total, "warn"));
    }
  }

  // ---- triangle, concentration, rang-taille, pyramides comparées : comme core/charts.py ----
  function textOf(A, name, i) {
    if (!name) return String(i + 1);
    var v = A[name][i];
    return v === null || v === undefined ? "(vide)" : String(v);
  }
  function ternary(o, A, rows) {
    var fields = o.series.map(function (s) { return s.field; }), skipped = 0;
    var data = { categories: [], series: o.series.map(function (s) { return s.label; }), values: [], groups: [] };
    rows.forEach(function (i) {
      var parts = fields.map(function (f) { return A[f][i]; });
      var total = parts.reduce(function (a, v) { return a + (valid(v) ? v : 0); }, 0);
      if (!parts.every(function (v) { return valid(v) && v >= 0; }) || !total) { skipped++; return; }
      if (data.values.length >= MAX_POINTS) return;
      data.values.push(parts.map(function (v) { return 100 * v / total; }));
      data.categories.push(textOf(A, o.label, i));
      data.groups.push(o.category ? textOf(A, o.category, i) : "");
    });
    data.unit = "%"; data.decimals = 1; data.skipped = skipped;
    return data;
  }
  function lorenz(o, A, rows) {
    var xs = A[o.x], ws = o.denominator ? A[o.denominator] : null, items = [];
    rows.forEach(function (i) {
      if (!(valid(xs[i]) && xs[i] >= 0)) return;
      if (!ws) items.push([xs[i], 1, xs[i]]);
      else if (valid(ws[i]) && ws[i] > 0) items.push([xs[i] / ws[i], ws[i], xs[i]]);
    });
    items.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1] || a[2] - b[2]; });
    var tw = 0, tx = 0;
    items.forEach(function (p) { tw += p[1]; tx += p[2]; });
    if (items.length < 2 || !tx) return { categories: [], series: [], values: [] };
    var points = [], sw = 0, sx = 0, area = 0, previous = [0, 0];
    items.forEach(function (p) {
      sw += p[1]; sx += p[2];
      var at = [sw / tw, sx / tx];
      area += (at[0] - previous[0]) * (at[1] + previous[1]);
      previous = at;
      points.push(at);
    });
    var step = Math.max(1, Math.floor(points.length / 200)), drawn = [], k;
    for (k = step - 1; k < points.length; k += step) drawn.push(points[k]);
    if (drawn[drawn.length - 1] !== points[points.length - 1]) drawn.push(points[points.length - 1]);
    var values = [[0, 0]].concat(drawn.map(function (p) { return [100 * p[0], 100 * p[1]]; }));
    return { categories: values.map(function () { return ""; }),
             series: [txt("Part cumulée des entités"), txt("Part cumulée des valeurs")], values: values, unit: "%", decimals: 1,
             note: txt("Indice de Gini : ") + format(1 - area, null, 3) + " (" + number.format(items.length) + txt(" entités)") };
  }
  function rankSize(o, A, rows) {
    var xs = A[o.x];
    var ordered = rows.filter(function (i) { return valid(xs[i]) && xs[i] > 0; })
      .sort(function (a, b) { return xs[b] - xs[a] || a - b; });
    var shown = ordered.slice(0, MAX_POINTS);
    var data = { categories: shown.map(function (i) { return textOf(A, o.label, i); }), series: [txt("Rang"), o.x],
                 values: shown.map(function (i, k) { return [k + 1, xs[i]]; }), total: ordered.length,
                 unit: o.unit, decimals: o.decimals };
    if (shown.length > 1) {
      var lx = data.values.map(function (p) { return Math.log10(p[0]); });
      var ly = data.values.map(function (p) { return Math.log10(p[1]); });
      var mx = 0, my = 0, up = 0, down = 0;
      lx.forEach(function (v) { mx += v / lx.length; });
      ly.forEach(function (v) { my += v / ly.length; });
      lx.forEach(function (v, k) { up += (v - mx) * (ly[k] - my); down += (v - mx) * (v - mx); });
      data.note = txt("Pente ajustée : ") + format(up / down, null, 2) + txt(" (loi rang-taille : -1)");
    }
    return data;
  }
  function twoPyramids(o, mainRows, cid) {
    var plain = {}, k;
    for (k in o) if (["split", "splitValues", "left2", "right2"].indexOf(k) < 0) plain[k] = o[k];
    var A = columnsOf(o.dataset), names, sides;
    if (o.split) {
      names = [o.splitValues[0], o.splitValues[0], o.splitValues[1], o.splitValues[1]];
      var rows = rowsFor(o.dataset, mainRows, cid);
      sides = o.splitValues.map(function (name) {
        return chartDataOf(plain, A, rows.filter(function (i) { return textOf(A, o.split, i) === name; }));
      });
    } else {
      names = [o.left, o.right, o.left2, o.right2];
      var all = rowsFor(o.dataset, mainRows, cid), second = {};
      for (k in plain) second[k] = plain[k];
      second.left = o.left2; second.right = o.right2;
      sides = [chartDataOf(plain, A, all), chartDataOf(second, A, all)];
    }
    var order = sides[0].categories.slice();
    sides[1].categories.forEach(function (c) { if (order.indexOf(c) < 0) order.push(c); });
    function at(side, c) { var j = side.categories.indexOf(c); return j < 0 ? [null, null] : side.values[j]; }
    var left = o.leftLabel || txt("Gauche"), right = o.rightLabel || txt("Droite"), series = [];
    names.forEach(function (n, k) { series.push((k % 2 ? right : left) + " (" + n + ")"); });
    return { categories: order, series: series, unit: sides[0].unit, decimals: sides[0].decimals,
             values: order.map(function (c) { return at(sides[0], c).concat(at(sides[1], c)); }) };
  }
  // ---- flux d'une table : sommes par couple origine-destination (comme core/charts.py) ----
  var MAX_NODES = 12;
  // des pourcentages ne s'additionnent pas
  function summable(o) { return o.total !== false && !/[%‰]/.test((o.unit || "") + " " + (o.value || "")); }
  function flows(o, A, rows) {
    var from = A[o.origin], to = A[o.destination], amounts = A[o.value], pairs = [], index = Object.create(null);
    var skipped = 0, total = 0;
    rows.forEach(function (i) {
      if (!(valid(amounts[i]) && amounts[i] > 0) || from[i] === null || from[i] === undefined ||
          to[i] === null || to[i] === undefined) { skipped++; return; }
      var key = String(from[i]) + "\u0001" + String(to[i]);
      if (!index[key]) { index[key] = { from: String(from[i]), to: String(to[i]), value: 0 }; pairs.push(index[key]); }
      index[key].value += amounts[i];
      total += amounts[i];
    });
    function nodes(side) {
      var totals = Object.create(null), names = [], of = Object.create(null);
      pairs.forEach(function (p) {
        if (totals[p[side]] === undefined) { totals[p[side]] = 0; names.push(p[side]); }
        totals[p[side]] += p.value;
      });
      names.sort(function (a, b) { return totals[b] - totals[a] || (a < b ? -1 : a > b ? 1 : 0); });
      var kept = names.length <= MAX_NODES ? names : names.slice(0, MAX_NODES - 1);
      names.forEach(function (n) { of[n] = kept.indexOf(n) >= 0 ? n : txt("Autres"); });
      return { list: names.length <= MAX_NODES ? kept : kept.concat([txt("Autres")]), of: of };
    }
    var left = nodes("from"), right = nodes("to");
    var matrix = left.list.map(function () { return right.list.map(function () { return 0; }); });
    pairs.forEach(function (p) {
      matrix[left.list.indexOf(left.of[p.from])][right.list.indexOf(right.of[p.to])] += p.value;
    });
    return { categories: left.list, series: right.list, unit: o.unit, decimals: o.decimals, skipped: skipped,
             values: matrix.map(function (r) { return r.map(function (v) { return v || null; }); }),
             note: pairs.length && summable(o)
               ? (o.kind === "sankey" ? txt("Total des flux : ") : txt("Total : ")) + format(total, o.unit, o.decimals) : "" };
  }
  // libellé sur deux lignes d'au plus « max » caractères (le nom entier reste dans l'infobulle)
  function wrapLabel(name, max) {
    if (name.length <= max) return [name];
    var words = name.split(/\s+/), first = "", k = 0;
    while (k < words.length && (first ? first.length + 1 : 0) + words[k].length <= max) {
      first += (first ? " " : "") + words[k];
      k++;
    }
    var rest = words.slice(k).join(" ");
    if (!first) { first = name.slice(0, max - 1) + "-"; rest = name.slice(max - 1); }
    return [first, rest.length > max ? rest.slice(0, max - 1) + "…" : rest];
  }
  // hauts des libellés d'une colonne : au niveau de leur nœud, sans se chevaucher ni sortir du dessin
  function spreadLabels(centers, heights, H) {
    var free = 0, tops = centers.map(function (c, k) {
      var top = Math.max(free, c - heights[k] / 2);
      free = top + heights[k];
      return top;
    });
    for (var k = tops.length - 1, limit = H; k >= 0; k--) {
      tops[k] = Math.min(tops[k], limit - heights[k]);
      limit = tops[k];
    }
    return tops;
  }
  function drawSankey(target, data) {
    if (!data.categories.length) { target.appendChild(el("div", txt("Aucun flux"), "warn")); return; }
    var space = room(target, 22, 320, 240), gap = 6, bar = 10, charW = FONT * 0.56, lineH = FONT * 1.15;
    var longest = data.categories.concat(data.series).reduce(function (a, n) { return Math.max(a, n.length); }, 0);
    var W = space.W, side = Math.min(Math.round(W * 0.3), Math.round(longest * charW) + 8);
    var chars = Math.max(6, Math.floor((side - 4) / charW));
    var wrapped = [data.categories, data.series].map(function (names) {
      return names.map(function (n) { return wrapLabel(n, chars); });
    });
    var heights = wrapped.map(function (names) {
      return names.map(function (lines) { return lines.length * lineH + 2; });
    });
    var H = Math.ceil(Math.max(space.H, heights[0].reduce(function (a, v) { return a + v; }, 0),
                               heights[1].reduce(function (a, v) { return a + v; }, 0)));
    var fmt = function (v) { return format(v, data.unit, data.decimals); };
    var out = data.values.map(function (r) { return r.reduce(function (a, v) { return a + (v || 0); }, 0); });
    var into = data.series.map(function (s, k) {
      return data.values.reduce(function (a, r) { return a + (r[k] || 0); }, 0); });
    var total = out.reduce(function (a, v) { return a + v; }, 0);
    var scale = (H - gap * (Math.max(out.length, into.length) - 1)) / total;
    function place(totals) {
      var y = (H - totals.reduce(function (a, v) { return a + v * scale; }, 0) - gap * (totals.length - 1)) / 2;
      return totals.map(function (v) { var at = y; y += v * scale + gap; return at; });
    }
    var leftAt = place(out), rightAt = place(into), used = into.map(function () { return 0; });
    var svg = canvasSvg(W, H, "sankey-chart");
    var x0 = side + bar, x1 = W - side - bar, middle = (x0 + x1) / 2;
    data.values.forEach(function (row, i) {
      var y = leftAt[i];
      row.forEach(function (v, k) {
        if (!v) return;
        var h = v * scale, top = y + h / 2, end = rightAt[k] + used[k] + h / 2;
        svg.appendChild(tip(svgEl("path", { d: "M" + x0 + " " + top + "C" + middle + " " + top + " " + middle + " " +
                                                end + " " + x1 + " " + end, fill: "none",
                                                stroke: PALETTE[i % PALETTE.length], "stroke-width": Math.max(0.5, h),
                                                "stroke-opacity": 0.45 }),
                                data.categories[i] + " → " + data.series[k] + txt(" : ") + fmt(v)));
        y += h;
        used[k] += h;
      });
    });
    [[data.categories, out, leftAt, side, "end", side - 4],
     [data.series, into, rightAt, x1, "start", x1 + bar + 4]].forEach(function (col, s) {
      var names = col[0], totals = col[1], at = col[2];
      var tops = spreadLabels(totals.map(function (v, k) { return at[k] + v * scale / 2; }), heights[s], H);
      totals.forEach(function (v, k) {
        var title = names[k] + txt(" : ") + fmt(v);
        svg.appendChild(tip(svgEl("rect", { x: col[3], y: at[k], width: bar, height: Math.max(1, v * scale),
                                            fill: s ? "#6b7480" : PALETTE[k % PALETTE.length] }), title));
        wrapped[s][k].forEach(function (line, j) {
          svgText(svg, col[5], tops[k] + (j + 1) * lineH - 2, line, col[4]);
        });
      });
    });
    target.appendChild(svg);
    target.appendChild(el("div", data.note, "chart-note"));
  }
  function drawMatrix(target, data, o) {
    if (!data.categories.length) { target.appendChild(el("div", txt("Aucun flux"), "warn")); return; }
    var max = data.values.reduce(function (a, r) {
      return r.reduce(function (b, v) { return Math.max(b, v || 0); }, a); }, 0) || 1;
    var table = el("table", null, "flow-matrix"), head = el("tr");
    head.appendChild(el("th", labelOf(o.dataset, o.origin) + " \\ " + labelOf(o.dataset, o.destination)));
    data.series.forEach(function (s) { head.appendChild(el("th", s)); });
    table.appendChild(head);
    data.categories.forEach(function (c, i) {
      var line = el("tr");
      line.appendChild(el("th", c));
      data.values[i].forEach(function (v) {
        var cell = el("td", v === null ? "" : format(v, data.unit, data.decimals));
        // fond plafonné : le texte foncé reste lisible (plus de 4,5:1) sur la case la plus chargée
        if (v !== null) cell.style.background = "rgba(47,109,181," + (0.08 + 0.57 * v / max).toFixed(3) + ")";
        line.appendChild(cell);
      });
      table.appendChild(line);
    });
    target.appendChild(table);
    target.appendChild(el("div", data.note, "chart-note"));
  }
  // Le triangle est zoomé sur la zone occupée (calculée sur toutes les entités : elle ne bouge pas au
  // filtrage) ; chaque côté porte les graduations de la part qu'il mesure.
  function ternaryWindow(values) {
    var mins = [100, 100, 100], maxs = [0, 0, 0];
    values.forEach(function (v) {
      v.forEach(function (p, k) { mins[k] = Math.min(mins[k], p); maxs[k] = Math.max(maxs[k], p); });
    });
    var origin = mins.map(function (m) { return values.length ? Math.max(0, Math.floor(m / 5) * 5) : 0; });
    var side = 100 - origin[0] - origin[1] - origin[2];
    var reach = Math.max.apply(null, maxs.map(function (m, k) { return Math.ceil(m / 5) * 5 - origin[k]; }));
    if (side > reach && reach > 0) {                 // resserrer autant que les maximums le permettent
      var spare = side - Math.max(reach, 10);
      origin = origin.map(function (v) { return v + Math.floor(spare / 15) * 5; });
      side = 100 - origin[0] - origin[1] - origin[2];
      var inside = values.every(function (v) { return v.every(function (p, k) { return p >= origin[k] - 1e-9; }); });
      if (!inside) { origin = mins.map(function (m) { return Math.floor(m / 5) * 5; }); side = 100 - origin[0] - origin[1] - origin[2]; }
    }
    return { origin: origin, side: side || 100 };
  }
  function drawTernary(target, data, o, context) {
    if (!data.values.length) { target.appendChild(el("div", txt("Aucune donnée"), "warn")); return; }
    var groups = [];
    context.groups.forEach(function (g) { if (groups.indexOf(g) < 0) groups.push(g); });
    if (o.category) target.appendChild(swatchLegend(groups, PALETTE));
    var view = ternaryWindow(context.values), size = room(target, data.skipped ? 40 : 20, 260, 240);
    var W = size.W, H = size.H, pad = 3 * FONT;
    var length = Math.min(W - 2 * pad - 6 * FONT, (H - 2 * pad) / 0.866);
    var x0 = (W - length) / 2, base = pad + length * 0.866;
    var left = [x0, base], right = [x0 + length, base], top = [W / 2, pad];
    var svg = canvasSvg(W, H, "triangle-chart");
    function at(a, b, c) {             // parts en % : sommet du haut = 1re, droite = 2e, gauche = 3e
      var u = (a - view.origin[0]) / view.side, v = (b - view.origin[1]) / view.side, w = (c - view.origin[2]) / view.side;
      return [u * top[0] + v * right[0] + w * left[0], u * top[1] + v * right[1] + w * left[1]];
    }
    function line(p, q, color) { gridLine(svg, p[0], p[1], q[0], q[1], color); }
    var step = view.side <= 30 ? 5 : view.side <= 60 ? 10 : 20, o0 = view.origin, k;
    for (k = 0; k <= view.side + 1e-9; k += step) {
      var a = o0[0] + k, b = o0[1] + k, c = o0[2] + k, rest = view.side - k;
      line(at(a, o0[1] + rest, o0[2]), at(a, o0[1], o0[2] + rest));
      line(at(o0[0] + rest, b, o0[2]), at(o0[0], b, o0[2] + rest));
      line(at(o0[0] + rest, o0[1], c), at(o0[0], o0[1] + rest, c));
      var pa = at(a, o0[1], o0[2] + rest), pb = at(o0[0] + rest, b, o0[2]), pc = at(o0[0], o0[1] + rest, c);
      svgText(svg, pa[0] - 6, pa[1] + FONT / 3, a + " %", "end");            // côté gauche : 1re part
      svgText(svg, pb[0] + 6, pb[1] + FONT / 3, b + " %", "start");          // côté droit : 2e
      svgText(svg, pc[0], pc[1] + FONT + 4, c + " %", "middle");             // base : 3e
    }
    line(left, right, "#666"); line(right, top, "#666"); line(top, left, "#666");
    svgText(svg, top[0], top[1] - FONT, data.series[0] + " ↑", "middle");
    svgText(svg, right[0], base + 2.6 * FONT, data.series[1] + " →", "end");
    svgText(svg, left[0], base + 2.6 * FONT, "← " + data.series[2], "start");
    data.values.forEach(function (v, i) {
      var p = at(v[0], v[1], v[2]);
      svg.appendChild(tip(svgEl("circle", { cx: p[0].toFixed(1), cy: p[1].toFixed(1), r: 3.6, "fill-opacity": 0.75,
                                            fill: PALETTE[groups.indexOf(data.groups[i]) % PALETTE.length] }),
                          data.categories[i] + " — " + data.series.map(function (s, j) {
                            return s + " " + format(v[j], "%", 1); }).join(", ")));
    });
    target.appendChild(svg);
    if (view.side < 100) target.appendChild(el("div", txt("Triangle agrandi sur la zone occupée."), "chart-scope"));
    if (data.skipped) target.appendChild(el("div", data.skipped + txt(" entité(s) sans les trois valeurs, écartées"), "warn"));
  }
  function drawLorenz(target, data) {
    if (!data.values.length) { target.appendChild(el("div", txt("Pas assez de valeurs positives"), "warn")); return; }
    var space = room(target, 22, 220, 200), L = 4 * FONT, B = 3 * FONT, T = FONT;
    var size = Math.max(150, Math.min(space.W - L - FONT, space.H - T - B)), W = L + size + 4 * FONT, H = T + size + B;
    var svg = canvasSvg(W, H, "triangle-chart");
    function x(v) { return (L + size * v / 100).toFixed(1); }
    function y(v) { return (T + size * (1 - v / 100)).toFixed(1); }
    svg.appendChild(svgEl("rect", { x: L, y: T, width: size, height: size, fill: "none", stroke: "#999" }));
    svg.appendChild(svgEl("line", { x1: x(0), y1: y(0), x2: x(100), y2: y(100), stroke: "#999", "stroke-dasharray": "4 3" }));
    svg.appendChild(svgEl("polyline", { points: data.values.map(function (p) { return x(p[0]) + "," + y(p[1]); }).join(" "),
                                        fill: "none", stroke: PALETTE[0], "stroke-width": 2.5 }));
    svgText(svg, L - 4, T + 10, "100 %", "end");
    svgText(svg, L - 4, H - B, "0", "end");
    svgText(svg, L + size, H - B + 14, "100 %", "end");
    svgText(svg, L + size / 2, H - 6, txt("Part cumulée des entités"), "middle");
    target.appendChild(svg);
    target.appendChild(el("div", data.note, "chart-note"));
  }
  function drawRank(target, data, o) {
    if (!data.values.length) { target.appendChild(el("div", txt("Aucune valeur positive"), "warn")); return; }
    var space = room(target, data.note ? 22 : 0), W = space.W, H = space.H, L = 6 * FONT, B = 3 * FONT, T = FONT, R = FONT;
    var high = data.values[0][1], low = data.values[data.values.length - 1][1];
    var x1 = Math.log10(Math.max(2, data.values.length)), y0 = Math.log10(low), y1 = Math.log10(high);
    if (y1 === y0) y1 = y0 + 1;
    function x(r) { return (L + (W - L - R) * Math.log10(r) / x1).toFixed(1); }
    function y(v) { return (T + (H - T - B) * (1 - (Math.log10(v) - y0) / (y1 - y0))).toFixed(1); }
    var svg = canvasSvg(W, H, "scatter-chart");
    for (var size = Math.pow(10, Math.floor(y0)); size <= high; size *= 10) {      // 1, 2, 5 × 10^n
      [1, 2, 5].forEach(function (m) {
        var v = m * size;
        if (v < low || v > high) return;
        gridLine(svg, L, y(v), W - R, y(v));
        svgText(svg, L - 4, +y(v) + FONT / 3, number.format(v), "end");
      });
    }
    for (var decade = 10; decade < data.values.length; decade *= 10) {
      if (W - R - x(decade) < 3 * FONT) continue;
      gridLine(svg, x(decade), T, x(decade), H - B);
      svgText(svg, x(decade), H - B + FONT + 3, number.format(decade), "middle");
    }
    gridLine(svg, L, H - B, W - R, H - B, "#999");
    gridLine(svg, L, T, L, H - B, "#999");
    svgText(svg, L, H - B + FONT + 3, "1", "middle");
    svgText(svg, W - R, H - B + FONT + 3, number.format(data.values.length), "end");
    svgText(svg, (L + W - R) / 2, H - 3, txt("Rang (échelle logarithmique)"), "middle");
    data.values.forEach(function (p, k) {
      svg.appendChild(tip(svgEl("circle", { cx: x(p[0]), cy: y(p[1]), r: 3, fill: PALETTE[0], "fill-opacity": 0.7 }),
                          p[0] + ". " + data.categories[k] + txt(" : ") + format(p[1], data.unit, data.decimals)));
    });
    target.appendChild(svg);
    if (data.note) target.appendChild(el("div", data.note, "chart-note"));
    if (data.total > data.values.length) {
      target.appendChild(el("div", number.format(data.values.length) + txt(" valeurs affichées sur ") +
                                   number.format(data.total), "warn"));
    }
  }
  // Une seule grille pour toute la pyramide : les colonnes sont communes à toutes les lignes, les barres
  // partent donc de la même origine et ont la même échelle des deux côtés, quelles que soient les longueurs
  // des libellés et des valeurs.
  function pyramidGrid(target, kind) {
    var grid = el("div", null, "pyramid " + kind);
    target.appendChild(grid);
    return grid;
  }
  function drawPyramids(target, data, fmt, max) {       // la seconde en contour sur la première
    var legend = swatchLegend(data.series.slice(0, 2), PYRAMID);
    legend.appendChild(el("span", txt("Contour noir : ") + data.series[2] + txt(" et ") + data.series[3]));
    target.appendChild(legend);
    var grid = pyramidGrid(target, "two");
    data.categories.forEach(function (c, k) {
      var line = el("div", null, "pyr"), left = el("div", null, "pyr-side left"), right = el("div", null, "pyr-side");
      [left, right].forEach(function (side, s) {
        var v = data.values[k][s], w = data.values[k][s + 2], stack = el("b", null, "pyr-two");
        var bar = el("i"), outline = el("i", null, "outline");
        bar.style.width = (100 * Math.abs(v || 0) / max) + "%";
        bar.style.background = PYRAMID[s];
        outline.style.width = (100 * Math.abs(w || 0) / max) + "%";
        stack.title = data.series[s] + txt(" : ") + fmt(v) + " — " + data.series[s + 2] + txt(" : ") + fmt(w);
        stack.append(bar, outline);
        side.appendChild(stack);
        pickable(stack, c, true);
      });
      line.append(left, pickable(el("span", c, "pyr-label"), c), right);
      grid.appendChild(line);
    });
  }
  function drawPyramid(target, data, fmt, max) {
    target.appendChild(swatchLegend(data.series, PYRAMID));
    var grid = pyramidGrid(target, "one");
    data.categories.forEach(function (c, k) {
      var line = el("div", null, "pyr"), sides = [0, 1].map(function (s) {
        var v = data.values[k][s], side = el("div", null, s ? "pyr-side" : "pyr-side left"), bar = el("i");
        bar.style.width = (100 * Math.abs(v || 0) / max) + "%";
        bar.style.background = PYRAMID[s];
        bar.title = data.series[s] + txt(" : ") + fmt(v);
        side.appendChild(bar);
        pickable(bar, c, true);
        return { track: side, value: pickable(el("small", fmt(v), s ? "right" : "left"), c, true) };
      });
      line.append(sides[0].value, sides[0].track, pickable(el("span", c, "pyr-label"), c), sides[1].track,
                  sides[1].value);
      grid.appendChild(line);
    });
  }

  function chartTitle(o) {
    if (o.title) return o.title;
    return autoTitle(o) + (o.period ? " (" + o.period + ")" : "");
  }
  function autoTitle(o) {
    var kind = o.kind || "bar";
    function L(name) { return name ? labelOf(o.dataset, name) : name; }
    if (kind === "bar") return (indicators[o.indicator] || {}).label + txt(" par ") + L(o.category);
    if (kind === "pyramid") return txt("Pyramide");
    if (kind === "fields") return txt("Répartition");
    if (kind === "ternary") return o.series.map(function (s) { return s.label; }).join(" / ");
    if (kind === "sankey" || kind === "matrix") return txt("Flux de ") + L(o.origin) + txt(" vers ") + L(o.destination);
    if (kind === "lorenz") return txt("Concentration de ") + L(o.x);
    if (kind === "rank") return txt("Rang-taille de ") + L(o.x);
    if (kind === "histogram" || kind === "box") {
      var what = o.denominator ? L(o.x) + " / " + L(o.denominator) : L(o.x);
      if (kind === "histogram") return txt("Distribution de ") + what;
      return txt("Dispersion de ") + what + (o.category ? txt(" par ") + L(o.category) : "");
    }
    if (kind === "scatter") return L(o.y) + txt(" selon ") + L(o.x);
    if (kind === "time") return (indicators[o.indicator] || {}).label + txt(" par ") +
      ({ year: txt("année"), month: txt("mois"), day: txt("jour") }[o.period || "year"]);
    return txt("Répartition par ") + L(o.category);
  }

  function swatchLegend(names, colors) {
    var box = el("div", null, "chart-legend");
    names.forEach(function (n, k) {
      var item = el("span"), sw = el("i");
      sw.style.background = colors[k % colors.length];
      item.append(sw, document.createTextNode(n));
      box.appendChild(item);
    });
    return box;
  }

  // ---- camembert et courbe : SVG construit élément par élément (aucun HTML injecté) ----
  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    return node;
  }
  function tip(node, text) { var t = svgEl("title"); t.textContent = text; node.appendChild(t); return node; }
  function drawPie(target, data, fmt) {
    var items = data.categories.map(function (c, k) {
      var v = data.values[k][0];
      return { label: c, value: valid(v) && v > 0 ? v : 0 };
    }).filter(function (d) { return d.value > 0; });
    if (items.length > MAX_BARS) {                     // au-delà : regroupées en « Autres »
      var rest = items.slice(MAX_BARS - 1).reduce(function (a, d) { return a + d.value; }, 0);
      items = items.slice(0, MAX_BARS - 1).concat([{ label: txt("Autres"), value: rest, grouped: true }]);
    }
    var total = items.reduce(function (a, d) { return a + d.value; }, 0);
    if (!total) { target.appendChild(el("div", txt("Aucune valeur positive"), "warn")); return; }
    var space = room(target, 0, 260, 120), side = Math.round(Math.max(120, Math.min(space.H, space.W * 0.5, 520)));
    var svg = svgEl("svg", { viewBox: "-1 -1 2 2", "class": "pie", role: "img", width: side, height: side });
    var angle = -Math.PI / 2;
    items.forEach(function (d, k) {
      var share = d.value / total, end = angle + share * 2 * Math.PI, color = PALETTE[k % PALETTE.length];
      // des valeurs qui sont déjà des parts (total 100) ne sont pas répétées : pas de « 20,3 (20,3 %) »
      var part = Math.round(share * 1000) / 10, same = Math.abs(total - 100) < 1 && Math.abs(d.value - part) < 0.5;
      var text = d.label + txt(" : ") + fmt(d.value) +
        (same ? "" : " (" + number.format(part) + (data.unit === "%" ? txt(" % du disque)") : " %)"));
      var shape = share >= 0.9999 ? svgEl("circle", { r: 1, fill: color }) : svgEl("path", {
        fill: color, stroke: "#fff", "stroke-width": 0.01,
        d: "M0 0L" + Math.cos(angle) + " " + Math.sin(angle) + "A1 1 0 " + (share > 0.5 ? 1 : 0) + " 1 " +
           Math.cos(end) + " " + Math.sin(end) + "Z" });
      svg.appendChild(tip(shape, text));
      if (!d.grouped) pickable(shape, d.label, true);
      d.text = text;
      angle = end;
    });
    var box = el("div", null, "pie-box"), legend = el("div", null, "pie-legend");
    items.forEach(function (d, k) {
      var line = el("div"), sw = el("i");
      sw.style.background = PALETTE[k % PALETTE.length];
      line.append(sw, document.createTextNode(d.text));
      if (!d.grouped) pickable(line, d.label);
      legend.appendChild(line);
    });
    box.append(svg, legend);
    target.appendChild(box);
  }
  // Valeurs écrites sur la courbe : la dernière, la première et les extrêmes d'abord, puis les autres tant
  // qu'elles ne se chevauchent pas (au-dessus du point, sinon au-dessous).
  // La couleur d'une série, assombrie jusqu'à rester lisible en texte (4,5:1 sur blanc).
  function readable(hex) {
    var c = [1, 3, 5].map(function (k) { return parseInt(hex.slice(k, k + 2), 16); });
    function linear(v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }
    while (1.05 / (0.2126 * linear(c[0]) + 0.7152 * linear(c[1]) + 0.0722 * linear(c[2]) + 0.05) < 4.5) {
      c = c.map(function (v) { return Math.floor(v * 0.9); });
    }
    return "rgb(" + c.join(",") + ")";
  }
  function lineValues(svg, data, fmt, x, y, W, floor) {
    var wanted = [], placed = [];
    data.series.forEach(function (name, s) {
      var values = data.values.map(function (row) { return row[s]; });
      var present = values.filter(valid);
      if (!present.length) return;
      var high = Math.max.apply(null, present), low = Math.min.apply(null, present);
      var first = values.indexOf(present[0]), last = values.lastIndexOf(present[present.length - 1]);
      values.forEach(function (v, k) {
        if (!valid(v)) return;
        var rank = k === last ? 0 : k === first ? 1 : v === high || v === low ? 2 : 3;
        wanted.push({ rank: rank, order: wanted.length, x: x(k), y: y(v), text: fmt(v),
                      color: data.series.length > 1 ? readable(PALETTE[s % PALETTE.length]) : "#1f2733" });
      });
    });
    wanted.sort(function (a, b) { return a.rank - b.rank || a.order - b.order; });
    wanted.forEach(function (w) {
      var width = w.text.length * FONT * 0.56, left = Math.max(0, Math.min(W - width, w.x - width / 2));
      [w.y - 7, w.y + FONT + 6].some(function (base) {
        var box = [left - 2, base - FONT, left + width + 2, base + 2];
        if (box[1] < 0 || box[3] > floor || placed.some(function (p) {
          return box[0] < p[2] && p[0] < box[2] && box[1] < p[3] && p[1] < box[3];
        })) return false;
        placed.push(box);
        var node = svgEl("text", { x: left.toFixed(1), y: base.toFixed(1), "font-size": FONT, fill: w.color,
                                   "class": "value" });
        node.textContent = w.text;
        svg.appendChild(node);
        return true;
      });
    });
  }
  function drawLine(target, data, fmt) {
    var space = room(target, data.series.length > 1 ? 22 : 0), W = space.W, H = space.H;
    var L = 8, B = 2 * FONT, T = 2 * FONT, n = data.categories.length;
    var all = [];
    data.values.forEach(function (row) { row.forEach(function (v) { if (valid(v)) all.push(v); }); });
    if (!all.length) { target.appendChild(el("div", txt("Aucune donnée"), "warn")); return; }
    var lo = Math.min(0, Math.min.apply(null, all)), hi = Math.max.apply(null, all);
    if (hi === lo) hi = lo + 1;
    function x(k) { return L + (n > 1 ? k * (W - 2 * L) / (n - 1) : (W - 2 * L) / 2); }
    function y(v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); }
    if (data.series.length > 1) target.appendChild(swatchLegend(data.series, PALETTE));
    var svg = canvasSvg(W, H, "line-chart");
    svg.appendChild(svgEl("line", { x1: L, x2: W - L, y1: y(lo), y2: y(lo), stroke: "#999", "stroke-width": 1 }));
    data.series.forEach(function (name, s) {
      var color = PALETTE[s % PALETTE.length], points = [];
      data.categories.forEach(function (c, k) {
        var v = data.values[k][s];
        if (!valid(v)) return;
        points.push(x(k).toFixed(1) + "," + y(v).toFixed(1));
        var label = (data.series.length > 1 ? name + " — " : "") + c + txt(" : ") + fmt(v);
        svg.appendChild(pickable(tip(svgEl("circle", { cx: x(k), cy: y(v), r: 9, fill: "transparent" }), label), c, true));
        svg.appendChild(pickable(tip(svgEl("circle", { cx: x(k), cy: y(v), r: 3, fill: color }), label), c, s > 0));
      });
      svg.insertBefore(svgEl("polyline", { points: points.join(" "), fill: "none", stroke: color, "stroke-width": 2 }),
                       svg.firstChild.nextSibling);
    });
    var step = Math.max(1, Math.ceil(n / 8));
    data.categories.forEach(function (c, k) {
      if (k !== n - 1 && (k % step || n - 1 - k < step)) return;
      svgText(svg, x(k), H - 6, c, k === 0 ? "start" : k === n - 1 ? "end" : "middle");
    });
    lineValues(svg, data, fmt, x, y, W, H - B);
    target.appendChild(svg);
  }

  function drawScatter(target, data, o, context) {
    if (!context.values.length) { target.appendChild(el("div", txt("Aucune donnée"), "warn")); return; }
    var size = room(target, data.total > data.values.length ? 18 : 0), W = size.W, H = size.H;
    var L = 5 * FONT, B = 3 * FONT, T = 2 * FONT, R = 2 * FONT;
    var short = function (v) { return number.format(Math.round(v * 100) / 100); };
    function bounds(k) {                             // sur toutes les entités : les axes ne bougent pas
      var all = context.values.map(function (p) { return p[k]; });
      var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
      if (hi === lo) { lo -= 1; hi += 1; }
      return [lo - (hi - lo) * 0.03, hi + (hi - lo) * 0.03];
    }
    var bx = bounds(0), by = bounds(1);
    function x(v) { return L + (W - L - R) * (v - bx[0]) / (bx[1] - bx[0]); }
    function y(v) { return T + (H - T - B) * (1 - (v - by[0]) / (by[1] - by[0])); }
    var svg = canvasSvg(W, H, "scatter-chart");
    ticks(bx[0], bx[1], Math.max(3, Math.floor((W - L - R) / (7 * FONT)))).forEach(function (v) {
      gridLine(svg, x(v), T, x(v), H - B);
      svgText(svg, x(v), H - B + FONT + 3, short(v), "middle");
    });
    ticks(by[0], by[1], Math.max(3, Math.floor((H - T - B) / (4 * FONT)))).forEach(function (v) {
      gridLine(svg, L, y(v), W - R, y(v));
      svgText(svg, L - 4, y(v) + FONT / 3, short(v), "end");
    });
    gridLine(svg, L, H - B, W - R, H - B, "#999");
    gridLine(svg, L, T, L, H - B, "#999");
    var nameX = labelOf(o.dataset, o.x), nameY = labelOf(o.dataset, o.y);
    svgText(svg, (L + W - R) / 2, H - 3, nameX, "middle");
    svgText(svg, 4, FONT, nameY, "start");
    if (context.values.length !== data.values.length) {      // les entités écartées restent en repère
      context.values.forEach(function (p) {
        svg.appendChild(svgEl("circle", { cx: x(p[0]).toFixed(1), cy: y(p[1]).toFixed(1), r: 3, fill: "#c3c8d0" }));
      });
    }
    var alone = data.values.length <= 3;
    data.values.forEach(function (p, k) {
      svg.appendChild(tip(svgEl("circle", { cx: x(p[0]).toFixed(1), cy: y(p[1]).toFixed(1), r: alone ? 6 : 3,
                                            fill: alone ? "#d7191c" : PALETTE[0], "fill-opacity": alone ? 1 : 0.6 }),
                          data.categories[k] + " — " + nameX + txt(" : ") + short(p[0]) + ", " + nameY + txt(" : ") + short(p[1])));
      if (alone) svgText(svg, x(p[0]) + 9, y(p[1]) - 6, data.categories[k] + " (" + short(p[0]) + " ; " + short(p[1]) + ")");
    });
    target.appendChild(svg);
    if (data.total > data.values.length) {
      target.appendChild(el("div", number.format(data.values.length) + txt(" points affichés sur ") +
                                   number.format(data.total), "warn"));
    }
  }

  function drawChart(target, o, data, context) {
    var kind = o.kind || "bar";
    var fmt = function (v) { return format(v, data.unit, data.decimals); };
    if (kind === "scatter") { drawScatter(target, data, o, context); return; }
    if (kind === "histogram") { drawHistogram(target, data, o); return; }
    if (kind === "box") { drawBoxes(target, data, o); return; }
    if (kind === "ternary") { drawTernary(target, data, o, context); return; }
    if (kind === "sankey") { drawSankey(target, data); return; }
    if (kind === "matrix") { drawMatrix(target, data, o); return; }
    if (kind === "lorenz") { drawLorenz(target, data); return; }
    if (kind === "rank") { drawRank(target, data, o); return; }
    if (kind === "time") { drawLine(target, data, fmt); return; }
    if (o.display === "pie") { drawPie(target, data, fmt); return; }
    if (o.display === "line") { drawLine(target, data, fmt); return; }
    var max = 0;
    data.values.forEach(function (row) {
      var total = 0;
      row.forEach(function (v) { if (valid(v)) { max = Math.max(max, Math.abs(v)); total += Math.abs(v); } });
      if (kind === "stacked") max = Math.max(max, total);
    });
    max = max || 1;
    if (kind === "pyramid" && data.series.length === 4) { drawPyramids(target, data, fmt, max); return; }
    if (kind === "pyramid") { drawPyramid(target, data, fmt, max); return; }
    var many = data.series.length > 1;
    var spread = { low: 0, high: 0, span: max, zero: 0 };     // étendue des barres groupées (valeurs négatives comprises)
    data.values.forEach(function (row) {
      row.forEach(function (v) { if (valid(v)) { spread.low = Math.min(spread.low, v); spread.high = Math.max(spread.high, v); } });
    });
    spread.span = (spread.high - spread.low) || max;
    spread.zero = spread.low < 0 ? -spread.low / spread.span : 0;
    // barres groupées : la plus longue laisse toujours la place à la plus longue valeur, qui la suit
    var written = data.values.reduce(function (most, row) {
      return row.reduce(function (m, v) { return Math.max(m, fmt(v).length); }, most);
    }, 1);
    function along(share) { return "calc(min(80%, 100% - " + (written + 1) + "ch) * " + share + ")"; }
    if (many) target.appendChild(swatchLegend(data.series, PALETTE));
    var limit = kind === "bar" ? MAX_BARS : MAX_GROUPS;
    if (kind === "grouped" && data.series.length === 1 && data.categories.length > MANY_CATEGORIES) {
      var order = data.categories.map(function (c, k) { return k; })     // une seule série : les plus grandes
        .sort(function (a, b) { return (data.values[b][0] || 0) - (data.values[a][0] || 0); });
      data = Object.assign({}, data, { categories: order.map(function (k) { return data.categories[k]; }),
        values: order.map(function (k) { return data.values[k]; }) });
      limit = MAX_BARS;
    }
    data.categories.slice(0, limit).forEach(function (c, k) {
      var row = data.values[k];
      if (kind === "grouped") {
        var group = pickable(el("div", null, "group"), c), stack = el("div", null, "group-bars");
        group.appendChild(el("div", c, "group-label"));
        group.appendChild(stack);
        if (spread.low < 0) {                         // valeurs négatives : l'origine commune passe au milieu
          stack.style.borderLeft = "0";
          stack.style.backgroundImage = "linear-gradient(#8a93a0, #8a93a0)";
          stack.style.backgroundRepeat = "no-repeat";
          stack.style.backgroundSize = "1px 100%";
          stack.style.backgroundPosition = along(spread.zero) + " 0";
        }
        row.forEach(function (v, s) {
          var line = el("div", null, (v || 0) < 0 ? "bar negative" : "bar"), bar = el("i");
          bar.style.width = along(Math.abs(v || 0) / spread.span);
          bar.style.marginLeft = along((v || 0) >= 0 ? spread.zero : spread.zero - Math.abs(v) / spread.span);
          bar.style.background = PALETTE[s % PALETTE.length];
          bar.title = data.series[s] + txt(" : ") + fmt(v);
          line.append(bar, el("small", fmt(v)));
          stack.appendChild(line);
        });
        target.appendChild(group);
        return;
      }
      var line = pickable(el("div", null, "bar"), c);
      var track = el("b", null, "track");
      row.forEach(function (v, s) {
        var seg = el("i");
        seg.style.width = (65 * Math.abs(v || 0) / max) + "%";
        seg.style.background = PALETTE[(many ? s : 0) % PALETTE.length];
        seg.title = (many ? data.series[s] + txt(" : ") : "") + fmt(v);
        track.appendChild(seg);
      });
      var total = row.reduce(function (a, v) { return a + (valid(v) ? v : 0); }, 0);
      var label = el("span", c);
      label.title = c;
      label.style.setProperty("--label",           // colonne à la taille du libellé le plus long
        Math.max.apply(null, data.categories.map(function (t) { return String(t).length; })) + 2 + "ch");
      line.append(label, track, el("small", many ? (o.percent ? "" : fmt(total)) : fmt(row[0])));
      target.appendChild(line);
    });
    if (data.categories.length > limit) {
      target.appendChild(el("div", limit + txt(" premières sur ") + data.categories.length, "warn"));
    }
  }

  var chartTiles = [];
  function buildCharts() {
    var holder = document.getElementById("charts");
    (byType.chart || []).forEach(function (component, n) {
      var tile = el("section", null, "tile chart-tile");
      tile.id = "tile-" + component.id;
      var head = el("div", null, "tile-head"), title = el("h2"), actions = el("div", null, "actions");
      var mode = el("button", txt("Tableau"), "chart-mode"), expand = el("button", txt("Agrandir"), "expand");
      [mode, expand].forEach(function (b) { b.type = "button"; });
      expand.setAttribute("data-tile", tile.id);
      var more = exportMenu(tile, title, [
        [txt("Données (CSV, tableur)"), "chart-csv", function () {
          downloadCsv("graphique-" + (n + 1), state.header, state.rows);
        }],
        [txt("Image vectorielle (SVG)"), "chart-svg", function () {
          downloadBlob("graphique-" + (n + 1) + ".svg",
                       new Blob([chartSvg(state).text], { type: "image/svg+xml;charset=utf-8" }));
        }],
        [txt("Image (PNG)"), "chart-png", function () { savePng(chartSvg(state), "graphique-" + (n + 1) + ".png"); }]]);
      actions.append(mode, expand, more);
      head.append(title, actions);
      var body = el("div", null, "tile-body chart"), chips = el("div", null, "click-chips");
      chips.hidden = true;
      tile.append(head, chips, body, el("div", txt("Source : ") + (component.options.source || sourceName(component.options.dataset)),
                                 "tile-src chart-src"));
      holder.appendChild(tile);
      var state = { component: component, tile: tile, title: title, body: body, chips: chips, asTable: false,
                    header: [], rows: [] };
      // un seul écouteur par tuile : son contenu est redessiné à chaque filtre
      body.addEventListener("click", function (e) { pickFrom(state, e); });
      body.addEventListener("keydown", function (e) {
        if (e.key !== "Enter" && e.key !== " ") return;
        if (pickFrom(state, e)) e.preventDefault();
      });
      mode.addEventListener("click", function () {
        state.asTable = !state.asTable;
        mode.textContent = state.asTable ? txt("Graphique") : txt("Tableau");
        refresh();
      });
      chartTiles.push(state);
    });
  }

  function refreshChart(rows) {
    chartTiles.forEach(function (state) {
      var o = state.component.options;
      state.tile.hidden = !onPage(state.component.id);
      if (state.tile.hidden) return;
      var data = chartData(o, rowsOf(state.component.id, rows), state.component.id);
      var category = (o.kind === "fields") ? txt("Champ") : (o.kind === "histogram" || (o.kind === "pyramid" && o.bands)) ?
        txt("Classe") : o.category || o.origin || txt("Groupe");
      var suffix = data.unit === "%" && o.kind !== "ternary" && o.kind !== "lorenz";
      state.title.textContent = chartTitle(o) + (suffix ? " (%)" : "");
      state.header = [category].concat(data.series.map(function (s) { return s + (data.unit ? " (" + data.unit + ")" : ""); }));
      state.rows = data.categories.map(function (c, k) { return [c].concat(data.values[k]); });
      state.body.textContent = "";
      var expanded = state.tile.classList.contains("expanded");
      FONT = expanded ? 14 : 11;
      if (state.asTable) {
        var table = el("table"), headRow = el("tr");
        state.header.forEach(function (h) { headRow.appendChild(el("th", h)); });
        table.appendChild(headRow);
        state.rows.forEach(function (r) {
          var tr = pickable(el("tr"), r[0], true);
          r.forEach(function (v, k) {
            var digits = o.kind === "box" && k === r.length - 1 ? 0 : data.decimals;      // effectif entier
            var cell = el("td", k ? format(v, null, digits) : v);
            tr.appendChild(k ? cell : pickable(cell, v));
          });
          table.appendChild(tr);
        });
        state.body.appendChild(table);
        showPicks(state);
        return;
      }
      var context = o.kind === "scatter" || o.kind === "ternary" ?
        chartData(o, everyRow(), state.component.id) : null;
      drawChart(state.body, o, data, context);
      if (expanded && !state.body.querySelector(":scope > svg")) enlarge(state.body);
      showPicks(state);
    });
  }

  // ---- cliquer une valeur d'un graphique : le même filtre que la liste, un second clic l'annule ----
  var PICKABLE = ["bar", "stacked", "grouped", "pyramid", "box"];
  function pickField(o) {
    var kind = o.kind || "bar";
    if (o.click === false || PICKABLE.indexOf(kind) < 0 || !o.category || (kind === "pyramid" && o.bands)) return null;
    if (levels && levels.column(o.category, o.dataset)) return null;     // « par entité » : des territoires
    return columnsOf(o.dataset)[o.category] ? o.category : null;
  }
  // repère posé par les dessins ; `also` : cliquable, sans être un arrêt de tabulation de plus
  function pickable(node, category, also) {
    node.setAttribute("data-category", category);
    if (also) node.setAttribute("data-also", "");
    return node;
  }
  function keyFor(category) { return category === "(vide)" ? NULL_KEY : category; }
  function filterFor(cid, name, ds) {
    var dataset = isMain(ds) ? null : ds;
    return filters.filter(function (f) {
      return f.kind === "list" && f.name === name && (f.dataset || null) === dataset && appliesTo(f, cid);
    })[0] || null;
  }
  // un graphique qui classe selon le champ cliqué garde toutes ses valeurs : on voit ce qu'on écarte
  function ownAxis(f, cid) {
    var c = componentById[cid];
    if (!f.clicked || !c || c.type !== "chart") return false;
    var o = c.options || {};
    return pickField(o) === f.name && (isMain(o.dataset) ? null : o.dataset) === (f.dataset || null);
  }
  // Le clic ne se propose que s'il change autre chose dans l'onglet (un élément filtré, ou la même valeur
  // mise en évidence dans un autre graphique) : sinon il souligne la valeur et semble être sans effet.
  function datasetShown(c) {              // jeu de données montré par un élément ; undefined : aucun
    var o = c.options || {};
    if (c.type === "map") return null;
    if (c.type === "indicator") return indicators[o.indicator] ? indicators[o.indicator].dataset || null : undefined;
    return c.type === "chart" || c.type === "table" ? o.dataset || null : undefined;
  }
  function reaches(state) {
    var cid = state.component.id, o = state.component.options, name = pickField(o);
    if (!name) return false;
    var ds = isMain(o.dataset) ? null : o.dataset, list = filterFor(cid, name, o.dataset);
    if (list && !list.cid) return true;                                   // filtre d'en-tête : tout le dashboard
    var spreads = ds === null || !!(sourceById[ds] || {}).join;           // atteint la couche principale
    return current.components.some(function (other) {
      var c = componentById[other];
      if (other === cid || !c || (list && !appliesTo(list, other))) return false;
      var theirs = datasetShown(c);
      if (theirs === undefined) return false;
      if (isMain(theirs)) return spreads;
      return theirs === ds || (spreads && follows(theirs));
    });
  }
  function toggle(state, key) {
    var o = state.component.options, cid = state.component.id, name = pickField(o);
    var f = filterFor(cid, name, o.dataset);
    if (!f) {                                 // aucune liste sur ce champ : un filtre de l'onglet, sans liste
      f = { name: name, label: labelOf(o.dataset, name), column: columnsOf(o.dataset)[name], kind: "list",
            chosen: Object.create(null), items: [], dataset: isMain(o.dataset) ? null : o.dataset,
            cid: "clic:" + name, page: pageOfComponent[cid], targets: null };
      f.reset = function () { f.chosen = Object.create(null); f.clicked = false; };
      filters.push(f);
    }
    if (f.chosen[key]) delete f.chosen[key]; else f.chosen[key] = true;
    f.clicked = chosenCount(f) > 0;
    f.items.forEach(function (item) { item.box.checked = f.chosen[item.key] === true; });
    applyFilters();
  }
  function pickFrom(state, e) {
    var node = e.target.closest ? e.target.closest("[data-category]") : null;
    if (!node || !state.body.contains(node) || !reaches(state)) return false;
    var category = node.getAttribute("data-category"), keyboard = e.type === "keydown";
    toggle(state, keyFor(category));
    if (keyboard) {                           // le dessin a été refait : le clavier reste sur la même valeur
      Array.prototype.some.call(state.body.querySelectorAll("[data-category]:not([data-also])"), function (n) {
        if (n.getAttribute("data-category") !== category) return false;
        n.focus();
        return true;
      });
    }
    return true;
  }
  function showPicks(state) {
    var o = state.component.options, name = reaches(state) ? pickField(o) : null;
    var f = name ? filterFor(state.component.id, name, o.dataset) : null;
    var chosen = f && chosenCount(f) ? f.chosen : null;
    if (name) {
      Array.prototype.forEach.call(state.body.querySelectorAll("[data-category]"), function (node) {
        var on = !!chosen && chosen[keyFor(node.getAttribute("data-category"))] === true;
        node.classList.add("pick");
        if (chosen) node.classList.add(on ? "chosen" : "faded");
        if (node.hasAttribute("data-also")) return;
        node.setAttribute("role", "button");
        node.setAttribute("tabindex", "0");
        node.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }
    state.chips.textContent = "";
    state.chips.hidden = !(chosen && f.clicked);
    if (state.chips.hidden) return;
    Object.keys(chosen).forEach(function (key) {
      var value = key === NULL_KEY ? "(vide)" : key, chip = el("button", value + " ×");
      chip.type = "button";
      chip.setAttribute("aria-label", txt("Retirer le filtre : ") + f.label + " = " + value);
      chip.addEventListener("click", function () { toggle(state, key); });
      state.chips.appendChild(chip);
    });
  }
  function everyRow() {
    var rows = [];
    for (var i = 0; i < N; i++) rows.push(i);
    return rows;
  }
  function enlarge(body) {                           // barres et tableaux : grossis jusqu'à remplir
    var wrap = el("div", null, "zoomed");
    while (body.firstChild) wrap.appendChild(body.firstChild);
    body.appendChild(wrap);
    var factor = Math.max(1, Math.min(2, (body.clientHeight - 8) / (wrap.offsetHeight || 1)));
    wrap.style.zoom = factor.toFixed(2);
    wrap.setAttribute("data-zoom", factor.toFixed(2));
  }

  // ---- image d'un graphique : SVG reconstitué d'après ce qui est affiché (aucune requête) ----
  function chartSvg(state) {
    var body = state.body, box = body.getBoundingClientRect(), pad = 12, head = 30;
    var zoomed = body.querySelector(".zoomed"), zoom = zoomed ? +zoomed.getAttribute("data-zoom") : 1;
    var W = Math.max(body.clientWidth, body.scrollWidth) + 2 * pad, H = body.scrollHeight + head + 2 * pad + 18;
    var svg = svgEl("svg", { xmlns: SVG_NS, width: W, height: H, viewBox: "0 0 " + W + " " + H,
                             "font-family": getComputedStyle(body).fontFamily });
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: W, height: H, fill: "#fff" }));
    if (A11y.defs()) svg.appendChild(A11y.defs());          // les motifs voyagent avec l'image
    var dx = pad - box.left + body.scrollLeft, dy = pad + head - box.top + body.scrollTop;
    function write(x, y, text, size, color, weight) {
      var node = svgEl("text", { x: x.toFixed(1), y: y.toFixed(1), "font-size": size, fill: color, "font-weight": weight });
      node.textContent = text;
      svg.appendChild(node);
    }
    function visit(node) {
      if (node.nodeType === 3) {                     // texte : mot par mot, là où le navigateur l'a mis
        var style = getComputedStyle(node.parentNode), words = /\S+/g, found;
        while ((found = words.exec(node.textContent))) {
          var range = document.createRange();
          range.setStart(node, found.index);
          range.setEnd(node, found.index + found[0].length);
          var r = range.getBoundingClientRect();
          if (r.width) write(r.left + dx, r.top + dy + r.height * 0.78, found[0], parseFloat(style.fontSize) * zoom,
                             style.color, style.fontWeight);
        }
        return;
      }
      if (node.nodeType !== 1) return;
      var rect = node.getBoundingClientRect();
      if (node.namespaceURI === SVG_NS) {
        var copy = node.cloneNode(true);
        copy.setAttribute("x", (rect.left + dx).toFixed(1));
        copy.setAttribute("y", (rect.top + dy).toFixed(1));
        copy.setAttribute("width", rect.width.toFixed(1));
        copy.setAttribute("height", rect.height.toFixed(1));
        svg.appendChild(copy);
        return;
      }
      var cs = getComputedStyle(node), filled = cs.backgroundColor !== "rgba(0, 0, 0, 0)";
      var edge = parseFloat(cs.borderBottomWidth) > 0 && cs.borderBottomStyle !== "none";
      if ((filled || edge) && rect.width && rect.height) {
        svg.appendChild(svgEl("rect", { x: (rect.left + dx).toFixed(1), y: (rect.top + dy).toFixed(1),
                                        width: rect.width.toFixed(1), height: rect.height.toFixed(1),
                                        fill: filled ? cs.backgroundColor : "none",
                                        stroke: edge ? cs.borderBottomColor : "none" }));
      }
      Array.prototype.forEach.call(node.childNodes, visit);
    }
    write(pad, pad + 14, state.title.textContent, 15, "#1f2733", "600");
    Array.prototype.forEach.call(body.childNodes, visit);
    var source = state.tile.querySelector(".tile-src");
    write(pad, H - pad, source ? source.textContent : "", 11, "#6a7280", "400");
    return { text: new XMLSerializer().serializeToString(svg), width: W, height: H };
  }
  function savePng(image, name) {
    var picture = new Image();
    picture.onload = function () {
      var canvas = document.createElement("canvas");
      canvas.width = 2 * image.width;
      canvas.height = 2 * image.height;
      var context = canvas.getContext("2d");
      context.scale(2, 2);
      context.drawImage(picture, 0, 0);
      canvas.toBlob(function (blob) { downloadBlob(name, blob); }, "image/png");
    };
    picture.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(image.text);
  }
  window.geodashboardChartSvg = function (id) {      // contrôle automatique de l'export
    var found = chartTiles.filter(function (s) { return s.component.id === id; })[0];
    return found ? chartSvg(found).text : null;
  };

  // ---- tableaux : recherche et pages (MAX_TABLE_ROWS lignes affichées à la fois) ----
  function plainText(value) {
    return String(value).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  // cells(ligne) -> textes affichés ; draw() est rappelé quand la recherche ou la page changent
  function tablePager(wrap, draw) {
    var bar = el("div", null, "table-tools"), search = el("input"), previous = el("button", txt("‹ Précédent"));
    var next = el("button", txt("Suivant ›")), where = el("span", null, "table-page");
    var state = { page: 0, rows: [] };
    search.type = "search";
    search.placeholder = txt("Rechercher dans le tableau");
    search.setAttribute("aria-label", search.placeholder);
    previous.type = next.type = "button";
    bar.append(search, previous, where, next);
    wrap.parentNode.insertBefore(bar, wrap);
    search.addEventListener("input", function () { state.page = 0; draw(); });
    previous.addEventListener("click", function () { state.page -= 1; draw(); });
    next.addEventListener("click", function () { state.page += 1; draw(); });
    state.shown = function (rows, cells) {          // lignes retenues par la recherche, et page affichée
      var needle = plainText(search.value.trim());
      state.rows = !needle ? rows : rows.filter(function (r) {
        return cells(r).some(function (text) { return plainText(text).indexOf(needle) >= 0; });
      });
      var pages = Math.max(1, Math.ceil(state.rows.length / MAX_TABLE_ROWS));
      state.page = Math.max(0, Math.min(state.page, pages - 1));
      var first = state.page * MAX_TABLE_ROWS;
      var slice = state.rows.slice(first, first + MAX_TABLE_ROWS);
      bar.hidden = rows.length <= 10;
      previous.hidden = next.hidden = where.hidden = pages === 1;
      previous.disabled = state.page === 0;
      next.disabled = state.page === pages - 1;
      where.textContent = txt("Page ") + (state.page + 1) + txt(" sur ") + number.format(pages);
      state.title = pages === 1 ? number.format(state.rows.length) +
        txt(state.rows.length === 1 ? " ligne sur " : " lignes sur ") + number.format(rows.length) :
        txt("lignes ") + number.format(first + 1) + txt(" à ") + number.format(first + slice.length) + txt(" sur ") +
        number.format(state.rows.length);
      return slice;
    };
    return state;
  }
  var mainPager = null;

  // ---- tableaux ajoutés dans un onglet : couche principale ou table complémentaire ----
  var tableTiles = [];
  function buildTables() {
    (byType.table || []).forEach(function (c, n) {
      if (c.id === "table") return;
      var tile = el("section", null, "tile table-tile");
      tile.id = "tile-" + c.id;
      tile.hidden = true;
      var head = el("div", null, "tile-head"), title = el("h2"), actions = el("div", null, "actions");
      var expand = el("button", txt("Agrandir"), "expand");
      expand.type = "button";
      expand.setAttribute("data-tile", tile.id);
      actions.append(expand, exportMenu(tile, title, [[txt("Données (CSV, tableur)"), "table-csv", function () {
        var fields = c.options.fields || [], cols = columnsOf(c.options.dataset);
        downloadCsv("tableau-" + (n + 1), fields.map(function (f) { return labelOf(c.options.dataset, f); }),
                    state.rows.map(function (r) { return fields.map(function (f) { return cols[f][r]; }); }));
      }]]));
      head.append(title, actions);
      var body = el("div", null, "tile-body table-wrap"), table = el("table");
      body.appendChild(table);
      tile.append(head, body, el("div", txt("Source : ") + sourceName(c.options.dataset), "tile-src chart-src"));
      document.querySelector("main").appendChild(tile);
      var state = { component: c, tile: tile, title: title, table: table, rows: [], all: [] };
      state.pager = tablePager(body, function () { drawTable(state); });
      tableTiles.push(state);
    });
  }
  function drawTable(state) {
    var c = state.component, ds = c.options.dataset, fields = c.options.fields || [], cols = columnsOf(ds);
    var cells = function (r) { return fields.map(function (f) { return format(cols[f] ? cols[f][r] : null); }); };
    var slice = state.pager.shown(state.all, cells);
    state.rows = state.pager.rows;
    state.title.textContent = (c.options.title || txt("Tableau")) + " (" + state.pager.title + ")";
    state.table.textContent = "";
    var headRow = el("tr");
    fields.forEach(function (f) { headRow.appendChild(el("th", headerOf(ds, f))); });
    state.table.appendChild(headRow);
    slice.forEach(function (r) {
      var tr = el("tr");
      cells(r).forEach(function (text) { tr.appendChild(el("td", text)); });
      if (isMain(ds)) rowPick(tr, r);
      state.table.appendChild(tr);
    });
  }
  function refreshTables(rows) {
    tableTiles.forEach(function (state) {
      var c = state.component;
      state.tile.hidden = !onPage(c.id);
      if (state.tile.hidden) return;
      state.all = rowsFor(c.options.dataset, rowsOf(c.id, rows), c.id);
      drawTable(state);
    });
  }

  var mainRows = [];
  function drawMainTable() {
    var component = (byType.table || []).filter(function (c) { return c.id === "table"; })[0];
    var fields = component.options.fields || [];
    var cells = function (i) { return fields.map(function (f) { return format(A[f][i]); }); };
    if (!mainPager) mainPager = tablePager(document.getElementById("table-head").parentNode.parentNode, drawMainTable);
    var slice = mainPager.shown(mainRows, cells);
    tableRows = mainPager.rows;
    document.getElementById("table-title").textContent = txt("Tableau (") + mainPager.title + ")";
    var head = document.getElementById("table-head");
    head.textContent = "";
    var headRow = el("tr");
    fields.forEach(function (f) { headRow.appendChild(el("th", headerOf(null, f))); });
    head.appendChild(headRow);
    var body = document.getElementById("table-body");
    body.textContent = "";
    slice.forEach(function (i) {
      var tr = el("tr");
      cells(i).forEach(function (text) { tr.appendChild(el("td", text)); });
      rowPick(tr, i);
      body.appendChild(tr);
    });
  }
  // une ligne de la couche principale fait ce que fait un clic sur la carte ; un second clic annule
  function rowPick(tr, i) {
    if (!canSelect) return;
    var on = selected === i && !!current && current.id === selectedPage;
    tr.tabIndex = 0;
    tr.className = on ? "row-pick chosen" : "row-pick";
    tr.setAttribute("data-row", i);
    if (on) tr.setAttribute("aria-current", "true");
    function choose(keyboard) {
      var body = tr.closest(".tile");
      select(on ? -1 : i);
      if (!on) showEntity(i);
      var next = keyboard && body ? body.querySelector("tr[data-row=\"" + i + "\"]") : null;
      if (next) next.focus();
    }
    tr.addEventListener("click", function () { choose(false); });
    tr.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" && e.key !== " ") return;
      e.preventDefault();
      choose(true);
    });
  }
  function refreshTable(rows) {
    refreshTables(rows);
    var component = (byType.table || []).filter(function (c) { return c.id === "table"; })[0];
    show("table-box", !!component && onPage(component.id));
    if (!component) return;
    mainRows = rowsOf(component.id, rows);
    drawMainTable();
  }

  function refresh() {
    var rows = rowsInScope();
    refreshCards(rows);
    placeTiles();                       // les graphiques se dessinent dans leur cadre d'origine
    refreshChart(rows);
    refreshTable(rows);
    fitTiles();
    refreshLegends();
    syncPicker();
    syncSheet();
    var status = number.format(rows.length) + " / " + number.format(N) + txt(" entités");
    document.getElementById("status").textContent =
      selected >= 0 && current && current.id === selectedPage ? txt("1 entité sélectionnée sur ") + number.format(N) : status;
  }

  // effectifs de la légende : ce que la carte montre (territoire et filtres), pas toute la couche
  function recount(block, rows) {
    var out = Object.assign({}, block), t = block.template;
    function at(values) { return rows.map(function (i) { return values[i]; }); }
    if (t === "categorical") { out.values = at(block.values); return out; }
    if (t === "bivariate") {
      out.missing = at(block.values).filter(function (v) { return v === null || v === undefined; }).length;
      return out;
    }
    var n = t === "qgis" ? block.categories.length : (block.ranges || []).length;
    if (!block.counts || !n) return out;
    var counts = [], k;
    for (k = 0; k <= n; k++) counts.push(0);
    at(t === "colored_symbols" ? block.colorValues : block.values).forEach(function (v) {
      var found = n;
      if (v !== null && v !== undefined) {
        if (t === "qgis") found = v;
        else for (var j = n - 1; j >= 0; j--) if (v >= block.ranges[j][0] && v <= block.ranges[j][1]) found = j;
      }
      counts[found]++;
    });
    out.counts = counts;
    return out;
  }
  function refreshLegends() {
    views.forEach(function (view) {
      if (!view.block || !view.legendBox) return;
      var rows = view.unitBlock ? view.shownUnits : [];
      if (!view.unitBlock) for (var i = 0; i < N; i++) if (view.visible[i]) rows.push(i);
      fillLegend(view.legendBox, recount(view.unitBlock || view.block, rows));
    });
  }
  // classe sans entité et de largeur nulle à l'affichage (« -10 – -10 (0) ») : elle n'apprend rien
  function hollow(block, k) {
    var r = block.ranges[k];
    return !block.counts[k] && legendNumber(r[0]) === legendNumber(r[1]);
  }

  function rangeText(ranges, k) {
    var r = ranges[Math.min(k, ranges.length - 1)];
    return legendNumber(r[0]) + " – " + legendNumber(r[1]);
  }
  function buildLegend() {
    if (!M) { show("legend-box", false); return; }
    mainView.legendBox = document.getElementById("legend");
    fillLegend(mainView.legendBox, M);
  }
  function roundValue(v) {               // 1, 2, 2,5 ou 5 fois une puissance de dix, au plus près
    var p = Math.pow(10, Math.floor(Math.log10(v)));
    return [1, 2, 2.5, 5, 10].reduce(function (best, m) {
      return Math.abs(m * p - v) < Math.abs(best - v) ? m * p : best;
    }, p);
  }
  // cercles emboîtés, posés sur la même base, à l'échelle de ceux de la carte
  function circleLegend(box, max, maxRadius, exponent, color, minRadius) {
    if (!max || max <= 0) return;
    function radius(v) { return Math.max(minRadius || 2, maxRadius * Math.pow(v / max, exponent)); }
    var p = Math.pow(10, Math.floor(Math.log10(max)) - 1);
    var values = [Math.floor(max / p) * p];
    [0.5, 0.25, 0.1, 0.025].forEach(function (share) {
      var v = roundValue(max * share), last = values[values.length - 1];
      if (v < last && 2 * (radius(last) - radius(v)) >= 11) values.push(v);   // place pour l'étiquette
    });
    var R = radius(values[0]), width = 2 * R + 70, height = 2 * R + 14, base = height - 2;
    var svg = svgEl("svg", { "class": "circles", width: width, height: height,
                             viewBox: "0 0 " + width + " " + height, "font-family": "sans-serif", "font-size": 11 });
    values.forEach(function (v) {
      var r = radius(v), top = base - 2 * r;
      svg.appendChild(svgEl("circle", { cx: R + 1, cy: base - r, r: r, fill: color, stroke: "#fff",
                                        "stroke-width": 1.2 }));
      svg.appendChild(svgEl("line", { x1: R + 1, x2: 2 * R + 8, y1: top, y2: top, stroke: "#555",
                                      "stroke-width": 0.6 }));
      var text = svgEl("text", { x: 2 * R + 11, y: top + 4, fill: "#222" });
      text.textContent = legendNumber(v);
      svg.appendChild(text);
    });
    box.appendChild(svg);
  }
  function fillLegend(box, M) {
    box.textContent = "";
    function key(color, text) {
      var line = el("div", null, "key");
      var swatch = el("i");
      swatch.style.background = color;
      line.append(swatch, el("span", text));
      box.appendChild(line);
    }
    box.appendChild(el("div", M.label));
    if (M.template === "colored_symbols") {
      box.appendChild(el("div", (M.exponent > 0.5 ? txt("Taille (compensation de Flannery) : ") : txt("Surface : ")) + M.sizeLabel +
                         txt(" (maximum : ") + legendNumber(M.maxValue) + ")"));
      circleLegend(box, M.maxValue, M.maxRadius, M.exponent || 0.5, "#8a9099");
      box.appendChild(el("div", txt("Couleur : ") + M.colorLabel));
      M.ranges.forEach(function (r, k) {
        if (hollow(M, k)) return;
        key(M.colors[k], legendNumber(r[0]) + " – " + legendNumber(r[1]) + " (" + number.format(M.counts[k]) + ")");
      });
      if (M.counts[M.ranges.length]) key(M.noData, txt("Sans donnée (") + number.format(M.counts[M.ranges.length]) + ")");
    } else if (SHAPES[M.template]) {
      M.series.forEach(function (s, k) { key(M.colors[k], s); });
      var note = M.template === "bars" ? txt("Hauteur maximale : ") + legendNumber(M.maxPart) :
        M.template === "text" ? "" : M.fixed ? txt("Symboles de même taille") :
        (M.template === "pie" ? txt("Surface") : txt("Hauteur")) + txt(" proportionnelle au total (maximum : ") +
        legendNumber(M.maxTotal) + ")";
      if (note) box.appendChild(el("div", note));
      if (M.template === "pie" && !M.fixed) circleLegend(box, M.maxTotal, M.radius, 0.5, "#8a9099", 4);
    } else if (M.template === "dots") {
      key(M.color, "1 point = " + legendNumber(M.dotValue));
      box.appendChild(el("div", txt("Points placés au hasard dans chaque entité"), "warn"));
    } else if (M.template === "bivariate") {
      var grid = el("div", null, "bivariate-grid");
      [2, 1, 0].forEach(function (y) {
        [0, 1, 2].forEach(function (x) {
          var cell = el("i");
          cell.style.background = M.colors[3 * y + x];
          cell.title = M.xLabel + txt(" : ") + rangeText(M.xRanges, x) + " ; " + M.yLabel + txt(" : ") + rangeText(M.yRanges, y);
          grid.appendChild(cell);
        });
      });
      box.append(el("div", "↑ " + M.yLabel), grid, el("div", M.xLabel + " →"));
      if (M.missing) key(M.noData, txt("Sans donnée (") + number.format(M.missing) + ")");
    } else if (M.template === "qgis") {
      M.categories.forEach(function (c, k) {
        key(M.opacities[k] ? M.colors[k] : M.strokes[k] || M.colors[k], c + " (" + number.format(M.counts[k]) + ")");
      });
      var rest = M.counts[M.categories.length];
      if (rest) key(M.noData, M.notDrawn + " (" + number.format(rest) + ")");
      (M.warnings || []).forEach(function (w) { box.appendChild(el("div", w, "warn")); });
    } else if (M.template === "choropleth" || M.template === "dorling" || M.template === "cartogram") {
      if (M.note) box.appendChild(el("div", M.note));
      M.ranges.forEach(function (r, k) {
        if (hollow(M, k)) return;
        key(M.colors[k], legendNumber(r[0]) + " – " + legendNumber(r[1]) + " (" + number.format(M.counts[k]) + ")");
      });
      if (M.counts[M.ranges.length]) key(M.noData, txt("Sans donnée (") + number.format(M.counts[M.ranges.length]) + ")");
      (M.warnings || []).forEach(function (w) { box.appendChild(el("div", w, "warn")); });
    } else if (M.template === "categorical") {
      M.categories.forEach(function (c, k) { key(M.colors[k], c); });
      var unmatched = M.values.filter(function (v) {
        return v === null || v === undefined || M.categories.indexOf(v) < 0;
      }).length;
      if (unmatched) key(M.noData, txt("Sans donnée (") + number.format(unmatched) + ")");
    } else {
      if (M.note) box.appendChild(el("div", M.note));
      box.appendChild(el("div", (M.exponent > 0.5 ? txt("Tailles compensées (Flannery)") : txt("Surface proportionnelle à la valeur")) +
                         txt(" (maximum : ") + legendNumber(M.maxValue) + ")"));
      circleLegend(box, M.maxValue, M.maxRadius, M.exponent || 0.5, M.colors[0]);
    }
  }

  // ---- interactions ----
  function buildSourcesBox() {
    var list = document.getElementById("sources-list");
    var refs = D.references || [], cited = Object.create(null);
    if (refs.length) {
      var ul = el("ul", null, "references");
      refs.forEach(function (r) {
        var li = el("li", r.text);
        li.appendChild(el("small", (r.layers.length > 1 ? txt("Couches : ") : txt("Couche : ")) + r.layers.join(" ; "), "ref-layers"));
        r.layers.forEach(function (name) { cited[name] = true; });
        ul.appendChild(li);
      });
      list.appendChild(ul);
    }
    var others = D.sources.map(function (s) { return s.name; })
      .filter(function (name, k, all) { return !cited[name] && all.indexOf(name) === k; });
    if (others.length) {
      list.appendChild(el("div", txt("Couches sans source renseignée : ") + others.join(" ; "), "ref-none"));
    }
    if (list.getAttribute("data-export")) list.appendChild(el("small", list.getAttribute("data-export"), "export-line"));
  }

  var tabBar = document.getElementById("tabs");
  function buildTabs() {
    if (pages.length < 2) return;
    tabBar.hidden = false;
    pages.forEach(function (page, k) {
      var tab = el("button", page.title);
      tab.type = "button";
      tab.id = "tab-" + page.id;
      tab.addEventListener("click", function () { showPage(k); });
      tab.addEventListener("keydown", function (e) {
        var move = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!move) return;
        e.preventDefault();
        showPage((k + move + pages.length) % pages.length);
        tabBar.children[pageIndex].focus();
      });
      tabBar.appendChild(tab);
    });
  }

  function showPage(index) {
    closeSheet();
    index = Math.max(0, Math.min(index, pages.length - 1));
    current = pages[index];
    pageIndex = index;
    document.getElementById("page-title").textContent = current.title || txt("Tableau de bord");
    views.forEach(function (view) { view.tile.hidden = !(view.block && onPage(view.cid)); });
    placeTiles();
    show("legend-box", !!M && onPage("legend"));
    show("sources-box", onPage("sources"));
    decorTiles.forEach(function (d) { d.tile.hidden = !onPage(d.id); });
    if (filterTiles) filterTiles.forEach(function (d) { d.tile.hidden = !onPage(d.id); });
    Array.prototype.forEach.call(tabBar.children, function (tab, k) {
      if (k === index) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    });
    var placed = views.filter(function (view) { return !view.tile.hidden; });
    placed.forEach(function (view) {
      view.map.invalidateSize();
      if (!view.fitted) { fitView(view); view.fitted = true; }
    });
    if (placed.length) followView(placed[0]);
    if (levels) levels.offer(current.components.some(territorial));
    refresh();
    try { history.replaceState(null, "", "#" + current.id + (levels ? levels.suffix() : "")); } catch (e) { /* file:// restreint */ }
  }

  // ---- choisir une entité sans la souris : une liste fait ce que fait le clic sur la carte ----
  // Avec des niveaux géographiques, les listes de territoire en tiennent lieu.
  var picker = null, pickerKey = null, pickerNames = null;
  // le champ déclaré « Nom », sinon la première colonne diffusée faite de textes presque tous différents
  function entityNames() {
    if (D.nameField && A[D.nameField]) return A[D.nameField];
    var table = (byType.table || [])[0];
    var wanted = ((table && !table.options.dataset && table.options.fields) || []).concat(Object.keys(A));
    for (var k = 0; k < wanted.length; k++) {
      var column = A[wanted[k]];
      if (!column) continue;
      var texts = column.filter(function (v) { return typeof v === "string" && v !== ""; });
      var distinct = texts.filter(function (v, i) { return texts.indexOf(v) === i; });
      if (texts.length && distinct.length > column.length / 2) return column;
    }
    return null;
  }
  function nameOf(i) {
    if (!pickerNames) {
      var names = entityNames(), seen = Object.create(null);
      pickerNames = [];
      for (var k = 0; k < N; k++) {
        var name = names && names[k] !== null && names[k] !== "" ? String(names[k]) : txt("Entité ") + (k + 1);
        seen[name] = (seen[name] || 0) + 1;                       // homonymes : numérotés
        pickerNames.push(seen[name] > 1 ? name + " (" + seen[name] + ")" : name);
      }
    }
    return pickerNames[i];
  }
  // au-delà de quelques dizaines d'entités, on tape le nom au lieu de dérouler une longue liste
  var SEARCH_FROM = 30, byName = [];
  function plain(text) { return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); }
  function found(typed) {                    // nom exact, sinon le seul qui commence par, ou contient, la saisie
    var wanted = plain(typed);
    var exact = byName.filter(function (r) { return plain(nameOf(r)) === wanted; });
    if (exact.length) return exact[0];
    var start = byName.filter(function (r) { return plain(nameOf(r)).indexOf(wanted) === 0; });
    if (start.length === 1) return start[0];
    var inside = byName.filter(function (r) { return plain(nameOf(r)).indexOf(wanted) >= 0; });
    return inside.length === 1 ? inside[0] : null;
  }
  function showEntity(i) {                            // la carte va à l'entité trouvée
    views.forEach(function (view) {
      var layer = view.layers[i];
      if (view.tile.hidden || !layer) return;
      var bounds = layer.getBounds ? layer.getBounds() : L.latLngBounds([layer.getLatLng()]);
      if (!bounds.isValid()) return;
      var near = Math.min(view.map.getBoundsZoom(bounds) - 1, view.map.getZoom() + 3);
      view.map.setView(bounds.getCenter(), Math.max(near, view.map.getZoom()), { animate: false });
    });
  }
  function buildPicker() {
    if (!canSelect || levels || !M) return;
    if (N > SEARCH_FROM) {
      picker = el("input", null, "entity-picker");
      picker.type = "search";
      picker.placeholder = txt("Chercher un nom…");
      picker.setAttribute("aria-label", txt("Chercher une entité de la carte par son nom"));
      picker.setAttribute("list", "entity-names");
      document.body.appendChild(el("datalist")).id = "entity-names";
      picker.addEventListener("input", function () { picker.setCustomValidity(""); });
      picker.addEventListener("change", function () {
        if (!picker.value.trim()) { select(-1); return; }
        var r = found(picker.value);
        if (r === null) {
          picker.setCustomValidity(txt("Aucune entité de ce nom, ou plusieurs : précisez."));
          picker.reportValidity();
          return;
        }
        select(r);
        showEntity(r);
      });
      return;
    }
    picker = el("select", null, "entity-picker");
    picker.setAttribute("aria-label", txt("Choisir une entité de la carte"));
    picker.addEventListener("change", function () {
      var r = picker.value === "" ? -1 : Number(picker.value);
      select(r);
      if (r >= 0) showEntity(r);
    });
  }
  // posée sur la première carte de l'onglet ; elle propose les entités que cette carte montre
  function syncPicker() {
    if (!picker) return;
    var view = views.filter(function (v) { return v.block && !v.tile.hidden; })[0];
    if (!view) return;
    var actions = view.tile.querySelector(".actions");
    if (picker.parentNode !== actions) actions.insertBefore(picker, actions.firstChild);
    var rows = [];
    for (var i = 0; i < N; i++) if (view.visible[i]) rows.push(i);
    var key = rows.join(",");
    if (key !== pickerKey) {
      pickerKey = key;
      var collator = new Intl.Collator(D.locale || "fr-FR", { numeric: true });
      rows.sort(function (a, b) { return collator.compare(nameOf(a), nameOf(b)); });
      byName = rows;
      var search = picker.tagName === "INPUT";
      var list = search ? document.getElementById("entity-names") : picker;
      list.textContent = "";
      (search ? [] : [["", txt("Toutes les entités")]])
        .concat(rows.map(function (r) { return [r, nameOf(r)]; })).forEach(function (o) {
          var option = el("option", search ? "" : o[1]);
          option.value = search ? o[1] : o[0];
          list.appendChild(option);
        });
    }
    var chosen = selected >= 0 && current && current.id === selectedPage;
    if (picker.tagName === "INPUT") picker.value = chosen ? nameOf(selected) : "";
    else picker.value = chosen ? String(selected) : "";
  }

  function select(i) {
    var previous = selected;
    selected = i;
    selectedPage = i >= 0 && current ? current.id : null;
    views.forEach(function (view) {
      if (previous >= 0) restyle(view, previous);
      if (i >= 0 && view.layers[i]) {
        restyle(view, i);
        if (!overlay(view.block)) view.layers[i].bringToFront();   // le fond passerait sur les symboles
        (view.overlays || []).forEach(function (entry) { entry.layer.bringToFront(); });
      }
    });
    refresh();
  }

  // ---- fiche d'une entité ou d'un territoire : ses chiffres à côté de ceux de l'ensemble, imprimable ----
  var sheet = null, sheetButton = null;
  // l'entité sélectionnée, sinon le territoire choisi dans les niveaux géographiques
  function sheetSubject() {
    if (selected >= 0 && current && current.id === selectedPage) return { row: selected };
    return levels ? levels.territory() : null;
  }
  function subjectName(subject) { return subject.row === undefined ? subject.name : nameOf(subject.row); }
  function syncSheet() {
    if (!M || (!canSelect && !levels)) return;
    var subject = sheetSubject();
    // avec des niveaux, le bouton est dans la barre du territoire ; sinon dans les actions de la carte
    var view = views.filter(function (v) { return v.block && !v.tile.hidden; })[0];
    var bar = levels ? document.getElementById("territory") : view && view.tile.querySelector(".actions");
    if (!sheetButton) {
      sheetButton = el("button", txt("Fiche"), "sheet-button");
      sheetButton.type = "button";
      sheetButton.addEventListener("click", function () { openSheet(sheetSubject()); });
    }
    sheetButton.hidden = !subject || !bar;
    if (!bar) return;
    if (sheetButton.parentNode !== bar) {
      if (levels) bar.appendChild(sheetButton);
      else bar.insertBefore(sheetButton, bar.firstChild);
    }
    if (subject) sheetButton.setAttribute("aria-label", txt("Ouvrir la fiche : ") + subjectName(subject));
  }

  function rankOf(values, own) {
    var known = values.filter(function (v) { return v !== null; });
    return txt("rang ") + (1 + known.filter(function (v) { return v > own; }).length) + txt(" sur ") + known.length;
  }

  function sheetRows(subject) {
    var all = [], lines = [], seen = {}, covered = {}, single = subject.row !== undefined;
    for (var k = 0; k < N; k++) all.push(k);
    var own = single ? [subject.row] : subject.rows, step = single ? null : subject.step;
    var peers = single ? all.map(function (r) { return { rows: [r] }; }) : subject.peers;
    // la même valeur que sur les cartes : celle fournie pour le territoire, ou rien si elle ne s'agrège pas
    function valueOn(ind, rows, at, unit) {
      var computed = compute(ind, rows);
      return levels ? levels.valueOf(ind, computed, rows, at, unit, true) : { value: computed };
    }
    function change(ind, rows, shown) {
      if (shown.value !== compute(ind, rows)) return "";          // valeur d'une autre source : rien à comparer
      var delta = evolution(ind, rows);
      return delta === null ? "" : evolutionText(ind, delta);
    }
    (byType.indicator || []).forEach(function (component) {
      var ind = indicators[component.options.indicator];
      if (!ind || seen[ind.id] || ind.dataset || ind.type === "count") return;
      seen[ind.id] = true;
      if (ind.field) covered[ind.field] = true;
      var here = valueOn(ind, own, step, subject.unit), whole = valueOn(ind, all, null), position = [];
      if (here.value !== null) {
        if (ind.type === "sum" && whole.value > 0 && here.value >= 0)
          position.push(formatter(1).format(here.value / whole.value * 100) + txt(" % du total"));
        position.push(rankOf(peers.map(function (p) { return valueOn(ind, p.rows, step, p.unit).value; }),
                             here.value));
      }
      lines.push([ind.label, format(here.value, ind.unit, ind.decimals),
                  [change(ind, own, here), here.note].filter(Boolean).join(" · "),
                  format(whole.value, ind.unit, ind.decimals), change(ind, all, whole), position.join(" · ")]);
    });
    // les autres champs numériques du tableau principal, comparés à la médiane
    // (une entité seulement : des parts ou des taux ne se cumulent pas sur un territoire)
    var table = (byType.table || []).filter(function (c) { return !c.options.dataset; })[0];
    ((single && table && table.options.fields) || []).forEach(function (name) {
      var column = A[name], i = subject.row;
      if (!column || covered[name] || !valid(column[i])) return;
      var known = column.filter(valid);
      known.sort(function (a, b) { return a - b; });
      var mid = known.length >> 1, median = known.length % 2 ? known[mid] : (known[mid - 1] + known[mid]) / 2;
      lines.push([labelOf(undefined, name), format(column[i]), "", txt("médiane : ") + format(median), "",
                  rankOf(column.map(function (v) { return valid(v) ? v : null; }), column[i])]);
    });
    return lines;
  }

  function closeSheet() {
    if (!sheet) return;
    sheet.node.remove();
    sheet.others.forEach(function (n) { n.inert = false; });
    document.body.classList.remove("printing-sheet");
    if (sheet.opener && sheet.opener.focus) sheet.opener.focus();
    sheet = null;
  }

  function openSheet(subject) {
    if (!subject) return;
    closeSheet();
    var node = el("div", null, "sheet"), box = el("div", null, "sheet-box"), head = el("div", null, "sheet-head");
    node.id = "sheet";
    node.setAttribute("role", "dialog");
    node.setAttribute("aria-modal", "true");
    node.setAttribute("aria-labelledby", "sheet-title");
    var name = subjectName(subject);
    var title = el("h2", name);
    title.id = "sheet-title";
    var print = el("button", txt("Imprimer la fiche")), close = el("button", txt("Fermer"));
    print.type = close.type = "button";
    print.addEventListener("click", function () {
      document.body.classList.add("printing-sheet");
      window.print();
      document.body.classList.remove("printing-sheet");
    });
    close.addEventListener("click", closeSheet);
    head.append(title, print, close);
    var table = el("table"), header = table.createTHead().insertRow(), body = table.createTBody();
    [txt("Chiffre"), name, txt("Ensemble (") + number.format(N) + ")", txt("Position")].forEach(function (label) {
      var th = el("th", label);
      th.scope = "col";
      header.appendChild(th);
    });
    sheetRows(subject).forEach(function (line) {
      var row = body.insertRow(), th = el("th", line[0]);
      th.scope = "row";
      row.appendChild(th);
      [[line[1], line[2]], [line[3], line[4]], [line[5], ""]].forEach(function (cell) {
        var td = row.insertCell();
        td.appendChild(el("span", cell[0]));
        if (cell[1]) td.appendChild(el("small", cell[1]));
      });
    });
    var about = [subject.label, D.title, txt("Source : ") + sourceName(MAIN)].filter(Boolean).join(" — ");
    box.append(head, el("p", about, "sheet-source"), table);
    node.appendChild(box);
    var others = Array.prototype.filter.call(document.body.children, function (n) { return !n.inert; });
    others.forEach(function (n) { n.inert = true; });
    sheet = { node: node, others: others, opener: document.activeElement };
    node.addEventListener("click", function (e) { if (e.target === node) closeSheet(); });
    node.addEventListener("keydown", function (e) { if (e.key === "Escape") closeSheet(); });
    document.body.appendChild(node);
    close.focus();
  }

  // ---- filtres : listes à cocher (avec effectifs) et curseurs pour les champs numériques ----
  var filters = [];
  var filterBar = document.getElementById("filters");
  var filterComponent = (byType.filter || [])[0];
  function keyOf(v) { return v === null || v === undefined ? NULL_KEY : String(v); }
  function chosenCount(f) { return Object.keys(f.chosen).length; }
  function rangeActive(f) { return f.lo > f.min || f.hi < f.max; }
  function isActive(f) { return f.kind === "range" || f.kind === "dates" ? rangeActive(f) : chosenCount(f) > 0; }
  function passes(f, i) {
    var v = f.column[i];
    if (f.kind === "dates") { var d = dayOf(v); return !rangeActive(f) || (d !== null && d >= f.lo && d <= f.hi); }
    if (f.kind === "range") return !rangeActive(f) || (valid(v) && v >= f.lo && v <= f.hi);
    return !chosenCount(f) || f.chosen[keyOf(v)] === true;
  }
  // Filtre d'en-tête : tout le dashboard. Filtre posé dans un onglet : les éléments de cet onglet, ou
  // seulement ceux qu'il vise (graphiques, cartes…). Chaque élément ne tient compte que de ses filtres.
  var pageOfComponent = {};
  pages.forEach(function (p) { p.components.forEach(function (cid) { pageOfComponent[cid] = p.id; }); });
  function appliesTo(f, cid) {
    if (!f.cid) return true;
    if (f.targets) return f.targets.indexOf(cid) >= 0;
    return pageOfComponent[cid] === f.page;
  }
  function passesFor(cid, i) {
    if (levels && !levels.inside(i)) return false;
    for (var k = 0; k < filters.length; k++) {
      var f = filters[k];
      if (!appliesTo(f, cid) || ownAxis(f, cid)) continue;
      if (f.dataset ? !joinAllows(f, i) : !passes(f, i)) return false;
    }
    return true;
  }
  // filtre sur une table complémentaire : une entité reste si une de ses lignes jointes passe le filtre
  function joinAllows(f, i) {
    if (!isActive(f)) return true;
    var source = sourceById[f.dataset] || {};
    if (!source.join) return true;
    if (f.version !== filterVersion) {
      var from = T[f.dataset].columns[source.join.field];
      f.allowed = Object.create(null);
      for (var r = 0; r < T[f.dataset].count; r++) {
        if (passes(f, r) && from[r] !== null && from[r] !== undefined) f.allowed[String(from[r])] = true;
      }
      f.version = filterVersion;
    }
    var key = A[source.join.to][i];
    return key !== null && key !== undefined && f.allowed[String(key)] === true;
  }
  var filterVersion = 0;
  function rowsOf(cid, base) {
    var chosen = selectionOf(cid);
    if (chosen >= 0) return [chosen];
    var rows = [];
    for (var i = 0; i < N; i++) if (passesFor(cid, i)) rows.push(i);
    return rows;
  }
  // effectifs d'un filtre : selon les autres filtres de même portée (en-tête, ou même onglet)
  function passesExcept(skip, i) {
    if (levels && !(skip && skip.dataset) && !levels.inside(i)) return false;
    for (var k = 0; k < filters.length; k++) {
      var f = filters[k];
      if (f === skip || (f.dataset || null) !== ((skip && skip.dataset) || null)) continue;
      if ((!f.cid || (skip && skip.cid && f.page === skip.page)) && !passes(f, i)) return false;
    }
    return true;
  }

  function applyFilters() {
    filterVersion++;
    var previous = selected;
    selected = -1;
    views.forEach(function (view) {
      if (previous >= 0) restyle(view, previous);
      for (var i = 0; i < N; i++) {
        var on = passesFor(view.cid, i);
        if (on === view.visible[i]) continue;
        view.visible[i] = on;
        if (view.layers[i]) view.layers[i].options.interactive = on;
        restyle(view, i);
      }
    });
    refreshFilterUi();
    refresh();
  }

  function refreshFilterUi() {
    filterBar.hidden = !filters.some(function (f) { return !f.cid; });
    filters.forEach(function (f) {
      if (!f.box) return;                     // filtre posé par un clic, sans liste
      f.box.className = isActive(f) ? "active" : "";
      if (f.kind === "dates") {
        f.text.textContent = dayLabel(f.lo) + " – " + dayLabel(f.hi);
        f.summary.textContent = f.label + (rangeActive(f) ? txt(" : ") + f.text.textContent : "");
        return;
      } else if (f.kind === "range") {
        f.text.textContent = number.format(f.lo) + " – " + number.format(f.hi);
        f.summary.textContent = f.label + (rangeActive(f) ? txt(" : ") + f.text.textContent : "");
        return;
      }
      var counts = Object.create(null);
      var n = f.dataset ? T[f.dataset].count : N;
      for (var i = 0; i < n; i++) if (passesExcept(f, i)) { var k = keyOf(f.column[i]); counts[k] = (counts[k] || 0) + 1; }
      f.items.forEach(function (item) {
        item.count.textContent = number.format(counts[item.key] || 0);
        // filtres en cascade : seules les valeurs présentes dans le territoire sont proposées
        item.outside = !!levels && levels.active() && !counts[item.key];
        if (levels) item.box.parentNode.classList.toggle("out-of-territory", item.outside);
      });
      f.show();
      var n = chosenCount(f);
      f.summary.textContent = f.label + (n ? " (" + n + ")" : "");
    });
  }

  function buildFilter(name, holder, ds) {
    var column = columnsOf(ds)[name];
    if (!column) return null;
    var seen = Object.create(null), numeric = true, lo = Infinity, hi = -Infinity, integer = true;
    column.forEach(function (v) {
      seen[keyOf(v)] = true;
      if (v === null || v === undefined) return;
      if (!valid(v)) { numeric = false; return; }
      if (v < lo) lo = v;
      if (v > hi) hi = v;
      if (v % 1 !== 0) integer = false;
    });
    var keys = Object.keys(seen);
    if (keys.length === 1 && keys[0] === NULL_KEY) return null;   // champ vide : rien à choisir
    var f = { name: name, label: labelOf(ds, name), column: column, chosen: Object.create(null), items: [], dataset: isMain(ds) ? null : ds };
    f.box = document.createElement("details");
    f.summary = el("summary", f.label);
    var panel = el("div", null, "filter-panel");
    f.box.append(f.summary, panel);
    var days = [], allDays = true;
    column.forEach(function (v) {
      if (v === null || v === undefined) return;
      var d = dayOf(v);
      if (d === null) allDays = false; else days.push(d);
    });
    days.sort();
    if (allDays && days.length && days[0] !== days[days.length - 1]) {      // filtre temporel
      f.kind = "dates";
      f.min = f.lo = days[0];
      f.max = f.hi = days[days.length - 1];
      var start = document.createElement("input"), end = document.createElement("input");
      [start, end].forEach(function (input) {
        input.type = "date"; input.min = f.min; input.max = f.max;
      });
      start.setAttribute("aria-label", name + txt(" : début"));
      end.setAttribute("aria-label", name + txt(" : fin"));
      start.value = f.min; end.value = f.max;
      f.text = el("div");
      start.addEventListener("change", function () {
        f.lo = start.value && start.value >= f.min ? start.value : f.min;
        if (f.lo > f.hi) f.lo = f.hi;
        start.value = f.lo; applyFilters();
      });
      end.addEventListener("change", function () {
        f.hi = end.value && end.value <= f.max ? end.value : f.max;
        if (f.hi < f.lo) f.hi = f.lo;
        end.value = f.hi; applyFilters();
      });
      f.reset = function () { f.lo = f.min; f.hi = f.max; start.value = f.min; end.value = f.max; };
      var from = el("label", txt("du ")), to = el("label", txt("au "));
      from.appendChild(start); to.appendChild(end);
      panel.append(f.text, from, to);
    } else if (numeric && keys.length > 12 && isFinite(lo) && hi > lo) {
      f.kind = "range";
      f.min = f.lo = lo;
      f.max = f.hi = hi;
      var step = integer ? 1 : (hi - lo) / 200;
      var from = document.createElement("input"), to = document.createElement("input");
      [from, to].forEach(function (input) {
        input.type = "range"; input.min = lo; input.max = hi; input.step = step;
        input.setAttribute("aria-label", name);
      });
      from.value = lo; to.value = hi;
      f.text = el("div");
      from.addEventListener("input", function () { f.lo = Math.min(Number(from.value), f.hi); from.value = f.lo; applyFilters(); });
      to.addEventListener("input", function () { f.hi = Math.max(Number(to.value), f.lo); to.value = f.hi; applyFilters(); });
      f.reset = function () { f.lo = f.min; f.hi = f.max; from.value = lo; to.value = hi; };
      panel.append(f.text, from, to);
    } else {
      f.kind = "list";
      keys.sort(function (a, b) {
        if (a === NULL_KEY) return 1;
        if (b === NULL_KEY) return -1;
        return numeric ? Number(a) - Number(b) : a.localeCompare(b, D.locale || "fr-FR");
      });
      if (keys.length > SEARCH_FROM) {                  // longue liste (communes...) : on cherche dedans
        var search = document.createElement("input");
        search.type = "search"; search.placeholder = txt("Rechercher…");
        search.setAttribute("aria-label", txt("Rechercher : ") + f.label);
        search.addEventListener("input", function () { f.typed = fold(search.value); f.show(); });
        panel.appendChild(search);
      }
      keys.forEach(function (key) {
        var label = document.createElement("label");
        var box = document.createElement("input");
        box.type = "checkbox";
        var count = el("em");
        label.append(box, el("span", key === NULL_KEY ? "(vide)" : key), count);
        box.addEventListener("change", function () {
          if (box.checked) f.chosen[key] = true; else delete f.chosen[key];
          f.clicked = false;
          applyFilters();
        });
        f.items.push({ key: key, box: box, count: count });
        panel.appendChild(label);
      });
      var more = el("small", null, "filter-more");
      panel.appendChild(more);
      f.typed = "";
      f.show = function () {                  // recherche, territoire, puis MAX_CHOICES au plus
        var shown = 0, left = 0;
        f.items.forEach(function (item) {
          var on = !item.outside && (!f.typed || fold(item.key).indexOf(f.typed) >= 0);
          if (on && shown >= MAX_CHOICES && !f.chosen[item.key]) { on = false; left++; } else if (on) shown++;
          item.box.parentNode.hidden = !on;
        });
        more.hidden = !left;
        more.textContent = number.format(shown) + txt(" valeurs sur ") + number.format(shown + left) +
          txt(" : cherchez") + (levels ? txt(" ou choisissez un territoire") : "") + ".";
      };
      f.show();
      f.reset = function () {
        f.chosen = Object.create(null);
        f.clicked = false;
        f.items.forEach(function (item) { item.box.checked = false; });
        var typed = panel.querySelector("input[type=search]");
        if (typed) typed.value = "";
        f.typed = "";
        f.show();
      };
    }
    (holder || filterBar).appendChild(f.box);
    return f;
  }

  if (filterComponent && canFilter) {
    var names = filterComponent.options.fields || [filterComponent.options.field];
    names.forEach(function (name) { var f = buildFilter(name); if (f) filters.push(f); });
  }
  // filtres posés dans un onglet : une tuile, avec la liste de ce qu'ils filtrent
  var filterTiles = [];
  var titleOf = {};
  D.components.forEach(function (c) { titleOf[c.id] = (c.options || {}).title || c.id; });
  (byType.filter || []).forEach(function (c) {
    if (c.id === "filter" || !pageOfComponent[c.id]) return;
    var tile = el("section", null, "tile filter-tile"), row = el("div", null, "filters tile-filters");
    tile.id = "tile-" + c.id;
    tile.hidden = true;
    var names = c.options.fields || [c.options.field];
    names.forEach(function (name) {
      var f = buildFilter(name, row, c.options.dataset);
      if (!f) return;
      f.cid = c.id;
      f.page = pageOfComponent[c.id];
      f.targets = c.options.targets && c.options.targets.length ? c.options.targets : null;
      filters.push(f);
    });
    if (!row.children.length) return;
    tile.appendChild(row);
    if (c.options.targets && c.options.targets.length) {
      var labels = c.options.targets.map(function (id) {
        var target = componentById[id];
        if (target && target.type === "table") return target.options.title || "tableau";
        return id === "map" ? "carte" : titleOf[id] || id;
      });
      tile.appendChild(el("small", txt("Filtre : ") + labels.join(", "), "filter-scope"));
    }
    document.querySelector("main").appendChild(tile);
    filterTiles.push({ id: c.id, tile: tile });
  });
  if (filters.length) refreshFilterUi();
  // liste ouverte près du bas ou du bord droit : elle s'ouvre du côté où il y a la place
  document.addEventListener("toggle", function (e) {
    var box = e.target;
    if (!box.open || !box.closest || !box.closest(".filters")) return;
    var panel = box.querySelector(".filter-panel"), summary = box.querySelector("summary").getBoundingClientRect();
    panel.classList.remove("up", "left");
    panel.style.maxHeight = "";
    var need = panel.getBoundingClientRect(), below = window.innerHeight - summary.bottom - 8, above = summary.top - 8;
    var up = need.height > below && above > below;
    panel.classList.toggle("up", up);
    panel.style.maxHeight = Math.max(120, Math.min(320, up ? above : below)) + "px";
    panel.classList.toggle("left", need.right > window.innerWidth - 4);
  }, true);
  function clearFilters() {
    filters.forEach(function (f) { f.reset(); });
    applyFilters();
  }
  // Compatibilité : un seul choix sur le premier filtre en liste (utilisé par les contrôles automatiques).
  function setFilter(value) {
    var f = filters.filter(function (x) { return x.kind === "list"; })[0];
    if (!f) return;
    f.reset();
    if (value) {
      f.chosen[value] = true;
      f.items.forEach(function (item) { item.box.checked = item.key === value; });
    }
    applyFilters();
  }
  function setRange(name, low, high) {
    var f = filters.filter(function (x) { return x.name === name && x.kind === "range"; })[0];
    if (!f) return;
    f.lo = Math.max(f.min, low);
    f.hi = Math.min(f.max, high);
    applyFilters();
  }
  document.getElementById("reset").addEventListener("click", function () {
    clearFilters();
    if (mapVisible()) fitMap();
  });

  // ---- actions des tuiles : agrandir, recentrer, tableau, CSV, imprimer ----
  function csvCell(v) {
    var s = v === null || v === undefined ? "" : typeof v === "number" ? String(v).replace(".", ",") : String(v);
    if (/^[=+\-@\t\r]/.test(s) && typeof v !== "number") s = "'" + s;   // pas de formule dans un tableur
    return /[";\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function downloadBlob(name, blob) {
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.appendChild(link);
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); link.remove(); }, 0);
  }
  function downloadCsv(name, header, rows) {
    var lines = [header].concat(rows).map(function (r) { return r.map(csvCell).join(";"); });
    downloadBlob(name + ".csv", new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  }
  // ---- carte en SVG : la vue affichée (entités visibles), son titre et sa légende ----
  function xml(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function mapSvg(view) {
    view = view || mainView;
    var map = view.map, size = map.getSize(), parts = [];
    function attrs(o) {
      var paint = (o.fillColor && o.fillColor.gdColor) || o.fillColor;
      return ' fill="' + xml(o.fill === false ? "none" : paint || o.color || "#888") +
        '" fill-opacity="' + (o.fillOpacity === undefined ? 0.2 : o.fillOpacity) + '" stroke="' +
        xml(o.stroke === false ? "none" : o.color || "#333") + '" stroke-width="' + (o.weight || 1) +
        '" stroke-opacity="' + (o.opacity === undefined ? 1 : o.opacity) + '"';
    }
    function rings(latlngs, out) {
      if (!latlngs.length) return out;
      if (latlngs[0].lat === undefined) { latlngs.forEach(function (l) { rings(l, out); }); return out; }
      out.push("M" + latlngs.map(function (ll) {
        var p = map.latLngToContainerPoint(ll);
        return p.x.toFixed(1) + " " + p.y.toFixed(1);
      }).join("L") + "Z");
      return out;
    }
    function draw(layer) {
      var o = layer.options;
      if (layer.getRadius) {
        var p = map.latLngToContainerPoint(layer.getLatLng());
        parts.push('<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + layer.getRadius() + '"' +
                   attrs(o) + "/>");
      } else {
        parts.push('<path fill-rule="evenodd" d="' + rings(layer.getLatLngs(), []).join("") + '"' + attrs(o) + "/>");
      }
    }
    Object.keys(view.layers).forEach(function (k) {
      var layer = view.layers[k], o = layer.options;
      if (view.visible[k] && !(o.fillOpacity === 0 && o.stroke === false)) draw(layer);
    });
    if (view.units) view.units.eachLayer(draw);             // unités d'un niveau géographique
    var overlaid = (view.overlays || []).filter(function (entry) { return map.hasLayer(entry.layer); });
    Object.keys(view.symbols).forEach(function (k) {
      var symbol = view.symbols[k];
      if (!symbol || !view.visible[k]) return;
      var circles = symbol.getLayers ? symbol.getLayers() : symbol.getRadius ? [symbol] : [];
      circles.forEach(function (circle) {
        var p = map.latLngToContainerPoint(circle.getLatLng());
        parts.push('<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + circle.getRadius() + '"' +
                   attrs(circle.options) + "/>");
      });
      var element = symbol.getElement && symbol.getElement();
      if (element) {
        var at = map.latLngToContainerPoint(symbol.getLatLng()), anchor = symbol.options.icon.options.iconAnchor;
        var shape = element.firstChild.cloneNode(true);
        shape.setAttribute("x", (at.x - anchor[0]).toFixed(1));
        shape.setAttribute("y", (at.y - anchor[1]).toFixed(1));
        parts.push(new XMLSerializer().serializeToString(shape));
      }
    });
    overlaid.forEach(function (entry) { entry.layer.eachLayer(draw); });   // par-dessus tout le reste
    var defs = A11y.defs();
    if (defs) parts.unshift(new XMLSerializer().serializeToString(defs));
    var B = view.block, y = 44, legend = [];
    function write(x, text) {                     // lignes d'environ 38 caractères
      var line = "";
      text.split(" ").concat([null]).forEach(function (word) {
        if (line && (word === null || (line + " " + word).length > 38)) {
          legend.push('<text x="' + x + '" y="' + y + '">' + xml(line) + "</text>");
          y += 18;
          line = "";
        }
        if (word !== null) line = line ? line + " " + word : word;
      });
    }
    // toute la légende de la page, sauf son titre : pastilles et notes
    var box = view.tile.querySelector(".legend-content, #legend");
    Array.prototype.forEach.call(box ? box.children : [], function (entry) {
      if (entry.textContent === B.label) return;
      if (entry.classList.contains("circles")) {
        var copy = entry.cloneNode(true);
        copy.setAttribute("x", size.x + 16);
        copy.setAttribute("y", y - 8);
        legend.push(new XMLSerializer().serializeToString(copy));
        y += Number(entry.getAttribute("height")) + 6;
        return;
      }
      if (entry.classList.contains("key")) {
        legend.push('<rect x="' + (size.x + 16) + '" y="' + (y - 11) + '" width="14" height="14" fill="' +
                    xml(entry.querySelector("i").style.backgroundColor) + '"/>');
        write(size.x + 36, entry.textContent);
        y += 2;
      } else if (B.template !== "bivariate" && entry.textContent) {
        write(size.x + 16, entry.textContent);
        y += 2;
      }
    });
    if (B.template === "bivariate") {
      [2, 1, 0].forEach(function (row, r) {
        [0, 1, 2].forEach(function (col) {
          legend.push('<rect x="' + (size.x + 16 + col * 22) + '" y="' + (y + r * 22) + '" width="22" height="22" fill="' +
                      xml(B.colors[3 * row + col]) + '"/>');
        });
      });
      legend.push('<text x="' + (size.x + 16) + '" y="' + (y - 6) + '">↑ ' + xml(B.yLabel) + '</text><text x="' +
                  (size.x + 16) + '" y="' + (y + 82) + '">' + xml(B.xLabel) + " →</text>");
      y += 90;
    }
    overlaid.forEach(function (entry) {
      legend.push('<rect x="' + (size.x + 16) + '" y="' + (y - 11) + '" width="14" height="14" rx="7" fill="' +
                  xml(entry.overlay.color) + '"/>');
      write(size.x + 36, entry.overlay.label);
      y += 2;
    });
    var width = size.x + (legend.length ? 260 : 0), height = Math.max(size.y + 34, y);
    return '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="' + SVG_NS + '" width="' + width +
      '" height="' + height + '" viewBox="0 0 ' + width + " " + height + '" font-family="sans-serif" font-size="12">' +
      '<rect width="100%" height="100%" fill="#fff"/><text x="0" y="18" font-size="15" font-weight="bold">' +
      xml(view.tile.querySelector("h2").textContent) + "</text>" +
      '<svg x="0" y="30" width="' + size.x + '" height="' + size.y + '" overflow="hidden">' + parts.join("") +
      '</svg><g class="legend">' + legend.join("") + "</g></svg>";
  }
  function downloadSvg(view) {
    var blob = new Blob([mapSvg(view)], { type: "image/svg+xml;charset=utf-8" });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "carte.svg";
    document.body.appendChild(link);
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); link.remove(); }, 0);
  }
  window.geodashboardMapSvg = mapSvg;                 // contrôle automatique de l'export

  function setExpanded(tile, on) {
    tile.classList.toggle("expanded", on);
    Array.prototype.forEach.call(document.querySelectorAll("main .tile, .banner, .filters, #tabs, #territory"),
      function (other) { other.inert = on && other !== tile && !other.contains(tile) && !tile.contains(other); });
    var button = tile.querySelector(".expand");
    if (button) button.textContent = on ? txt("Réduire") : txt("Agrandir");
    if (tile.classList.contains("chart-tile")) refresh();          // redessiné à la nouvelle taille
    views.forEach(function (view) {
      if (view.tile === tile) setTimeout(function () { view.map.invalidateSize(); }, 0);
    });
  }
  // Légende repliable ; repliée d'emblée quand elle couvrirait plus du tiers de la carte.
  function makeCollapsible(map, node) {
    var button = el("button", null, "legend-toggle");
    button.type = "button";
    node.insertBefore(button, node.firstChild);
    function set(collapsed) {
      node.classList.toggle("collapsed", collapsed);
      button.textContent = collapsed ? txt("Légende ▸") : txt("Légende ▾");
      button.setAttribute("aria-expanded", collapsed ? "false" : "true");
    }
    var chosen = false;
    function refit() { views.forEach(function (view) { if (view.map === map && !view.tile.hidden) fitView(view); }); }
    button.addEventListener("click", function () {
      chosen = true;
      set(!node.classList.contains("collapsed"));
      refit();
    });
    set(false);
    function fit() {
      if (chosen) return;
      var size = map.getSize();
      if (!size.x || !size.y || !node.offsetWidth) return;
      set(false);
      set(node.offsetWidth * node.offsetHeight > size.x * size.y / 3 || node.offsetHeight > 0.75 * size.y);
      refit();
    }
    map.on("resize", fit);
    map.whenReady(function () { setTimeout(fit, 0); });
  }
  function addLegendControl(map, node) {
    var control = L.control({ position: "bottomleft" });
    control.onAdd = function () {
      L.DomEvent.disableClickPropagation(node);
      L.DomEvent.disableScrollPropagation(node);
      return node;
    };
    control.addTo(map);
    makeCollapsible(map, node);
  }
  buildExtraMaps();
  buildCharts();
  buildDecor();
  buildTables();
  buildPicker();
  function addMenu(tileId, titleId, choices) {
    var tile = document.getElementById(tileId);
    tile.querySelector(".actions").appendChild(exportMenu(tile, document.getElementById(titleId), choices));
  }
  if (M) {
    addMenu("map-tile", "map-title", [[txt("Image de la carte (SVG)"), "map-svg", function () { downloadSvg(mainView); }]]);
  }
  addMenu("table-box", "table-title", [[txt("Données (CSV, tableur)"), "table-csv", function () {
    var component = (byType.table || [])[0];
    var fields = component ? component.options.fields || [] : [];
    downloadCsv("tableau", fields.map(function (f) { return labelOf(null, f); }),
                tableRows.map(function (i) { return fields.map(function (f) { return A[f][i]; }); }));
  }]]);
  Array.prototype.forEach.call(document.querySelectorAll(".expand"), function (button) {
    button.addEventListener("click", function () {
      var tile = document.getElementById(button.getAttribute("data-tile"));
      setExpanded(tile, !tile.classList.contains("expanded"));
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    Array.prototype.forEach.call(document.querySelectorAll(".tile.expanded"), function (t) { setExpanded(t, false); });
  });
  document.getElementById("map-fit").addEventListener("click", function () { fitView(mainView); });
  document.getElementById("print").addEventListener("click", function () { window.print(); });
  // à l'impression la page est plus étroite que l'écran : la carte est recadrée à la largeur du papier
  var beforePrint = [];
  window.addEventListener("beforeprint", function () {
    if (beforePrint.length || document.body.classList.contains("printing-sheet")) return;
    var paper = (document.body.getAttribute("data-print") || "A4-portrait").split("-");
    var sides = { A4: [210, 297], A3: [297, 420], A5: [148, 210], letter: [216, 279] }[paper[0]];
    var width = "calc(" + (sides[paper[1] === "landscape" ? 1 : 0] - 20) + "mm - 22px)";   // marges de 10 mm
    views.forEach(function (view) {
      if (view.tile.hidden || !view.map) return;
      beforePrint.push({ view: view, center: view.map.getCenter(), zoom: view.map.getZoom() });
      view.tile.style.width = width;
      view.tile.style.height = "120mm";                      // comme dans la feuille d'impression
      view.map.invalidateSize({ animate: false, pan: false });
      fitView(view);
      var canvas = view.map.options.renderer;                // sans attendre l'image suivante
      if (canvas && canvas._redraw) canvas._redraw();
    });
  });
  window.addEventListener("afterprint", function () {
    beforePrint.splice(0).forEach(function (was) {
      was.view.tile.style.width = was.view.tile.style.height = "";
      was.view.map.invalidateSize({ animate: false, pan: false });
      was.view.map.setView(was.center, was.zoom, { animate: false });
    });
  });
  document.querySelector(".skip").addEventListener("click", function (e) {
    e.preventDefault();                                   // l'adresse sert à retenir la page affichée
    mainBox.focus();
  });
  var sourceLine = txt("Source : ") + sourceName(MAIN);
  Array.prototype.forEach.call(document.querySelectorAll(".tile-src:not(.chart-src)"), function (line) {
    line.textContent = sourceLine;
  });
  if (M) document.getElementById("map-title").textContent = M.label || txt("Carte");
  if (M) addOverlays(mainView, document.getElementById("legend-box"));
  addLegendControl(mainView.map, document.getElementById("legend-box"));

  document.title = D.title;
  document.getElementById("title").textContent = D.title;
  if (D.header) {                                   // logo et marque, à côté du titre
    var brand = el("div", null, "brand"), banner = document.querySelector(".banner");
    if (D.header.src) {
      var logo = el("img", null, "brand-logo");
      logo.src = D.header.src;
      logo.alt = D.header.alt || D.header.brand || "";
      brand.appendChild(logo);
    }
    if (D.header.brand) brand.appendChild(el("span", D.header.brand, "brand-name"));
    banner.insertBefore(brand, banner.firstChild);
  }
  var exported = [];                                 // date et version : en pied de la page Sources
  if (D.environment && D.environment.generatedAt) exported.push(txt("export du ") + D.environment.generatedAt);
  if (D.environment && D.environment.qgis) exported.push("QGIS " + D.environment.qgis);
  document.getElementById("sources-list").setAttribute("data-export", exported.join(" — "));
  buildSourcesBox();
  buildLegend();
  buildTabs();
  var wanted = pages.map(function (p) { return p.id; }).indexOf(location.hash.slice(1).split("/")[0]);
  var address = location.hash;
  showPage(wanted >= 0 ? wanted : 0);
  if (levels) {
    try { history.replaceState(null, "", address || location.hash); } catch (e) { /* file:// restreint */ }
    var front = function (view) {
      (view.overlays || []).forEach(function (entry) { if (view.map.hasLayer(entry.layer)) entry.layer.bringToFront(); });
    };
    levels.init({
      views: views, format: format,
      page: function () { return current.id; },
      front: front,
      fit: function (view) {                    // une carte d'un autre onglet sera cadrée à son affichage
        view.fitted = !view.tile.hidden;
        if (!view.fitted) return;
        view.map.invalidateSize();
        fitView(view);
      },
      restyle: function () {
        views.forEach(function (view) {
          for (var i = 0; i < N; i++) if (view.layers[i]) restyle(view, i);
          front(view);
        });
      },
      filtersChanged: applyFilters,
      status: function (text) { document.getElementById("status").textContent = text; }
    });
  }
  var resizing = null;                                     // graphiques redessinés à la nouvelle largeur
  window.addEventListener("resize", function () {
    clearTimeout(resizing);
    resizing = setTimeout(refresh, 200);
  });
  window.addEventListener("hashchange", function () {      // précédent / suivant du navigateur
    var k = pages.map(function (p) { return p.id; }).indexOf(location.hash.slice(1).split("/")[0]);
    if (k >= 0 && k !== pageIndex) showPage(k);
  });

  A11y.onChange(function () {                    // cartes redessinées avec ou sans motifs
    views.forEach(function (view) {
      for (var i = 0; i < N; i++) if (view.layers[i]) restyle(view, i);
      (view.overlays || []).forEach(function (entry) {
        entry.layer.setStyle({ fillColor: A11y.fill(entry.overlay.color) });
      });
    });
    if (levels) levels.redraw();
    refresh();
  });
  A11y.start();

  var loading = document.getElementById("load-error");     // tout est dessiné : plus d'avertissement
  if (loading) loading.remove();
  window.GDApp = {
    state: function () {
      var first = filters.filter(function (x) { return x.kind === "list"; })[0];
      return { selected: selected, filter: first ? Object.keys(first.chosen).join("|") : "",
               visible: mainView.visible.filter(Boolean).length };
    },
    filters: function () {
      return filters.map(function (f) {
        return { field: f.name, kind: f.kind, active: isActive(f),
                 values: f.items.map(function (i) { return i.key + ":" + i.count.textContent; }) };
      });
    },
    setRange: setRange,
    select: select,
    setFilter: setFilter,
    pages: function () { return pages.map(function (p) { return p.id; }); },
    page: function () { return current.id; },
    showPage: showPage,
    mapVisible: mapVisible,
    layerCount: function () { return mainView.layers.filter(Boolean).length; },
    mapsState: function () {
      return views.filter(function (v) { return v.block; }).map(function (v) {
        return { id: v.cid, shown: !v.tile.hidden, layers: v.layers.filter(Boolean).length,
                 visible: v.visible.filter(Boolean).length,
                 symbols: v.symbols.filter(function (s) { return s && v.map.hasLayer(s); }).length,
                 units: v.units ? v.units.getLayers().length : 0,      // niveau géographique affiché
                 zoom: v.fitted ? v.map.getZoom() : null };
      });
    },
    clickLayer: function (i) { mainView.layers[i].fire("click"); }
  };
}());
