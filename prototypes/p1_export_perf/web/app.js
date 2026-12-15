/* Prototype P1 : carte, filtre, sélection, indicateurs, graphique, tableau. */
(function () {
  "use strict";
  var A = window.GD.attributes;
  var N = window.GD.dashboard.count;
  var BREAKS = window.GD.dashboard.breaks;
  var COLORS = ["#fde725", "#5ec962", "#21918c", "#3b528b", "#440154"];
  var HIDDEN = { stroke: false, fillOpacity: 0 };
  var number = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
  var zone = "";
  var selected = -1;
  var visible = new Array(N).fill(true);
  var layers = new Array(N);

  function styleOf(i) {
    var k = 0;
    while (k < BREAKS.length && A.densite[i] >= BREAKS[k]) k++;
    return { stroke: true, color: i === selected ? "#d7191c" : "#fff",
             weight: i === selected ? 3 : 0.5, fillColor: COLORS[k], fillOpacity: 0.85 };
  }

  var map = L.map("map", { renderer: L.canvas(), zoomAnimation: false,
                           fadeAnimation: false });
  var features = window.GD.geometry.map(function (geometry, i) {
    return { type: "Feature", properties: { i: i }, geometry: geometry };
  });
  var group = L.geoJSON(features, {
    style: function (f) { return styleOf(f.properties.i); },
    onEachFeature: function (f, layer) {
      layers[f.properties.i] = layer;
      layer.on("click", function () { select(f.properties.i); });
    }
  }).addTo(map);
  map.fitBounds(group.getBounds());

  function rowsInScope() {
    if (selected >= 0) return [selected];
    var rows = [];
    for (var i = 0; i < N; i++) if (visible[i]) rows.push(i);
    return rows;
  }

  function cell(row, text) {
    var td = document.createElement("td");
    td.textContent = text;
    row.appendChild(td);
  }

  function refreshPanels() {
    var rows = rowsInScope();
    var population = 0, area = 0, byZone = {};
    rows.forEach(function (i) {
      population += A.population[i];
      area += A.superficie[i];
      byZone[A.zone[i]] = (byZone[A.zone[i]] || 0) + A.population[i];
    });
    document.getElementById("kpi-count").textContent = number.format(rows.length);
    document.getElementById("kpi-pop").textContent = number.format(population);
    document.getElementById("kpi-density").textContent =
      area ? number.format(population / area) : "—";

    var max = Math.max.apply(null, Object.values(byZone).concat(1));
    var chart = document.getElementById("chart");
    chart.textContent = "";
    Object.keys(byZone).sort().forEach(function (name) {
      var line = document.createElement("div");
      line.className = "bar";
      var label = document.createElement("span");
      label.textContent = name;
      var bar = document.createElement("i");
      bar.style.width = (300 * byZone[name] / max) + "px";
      line.append(label, bar);
      chart.appendChild(line);
    });

    var body = document.getElementById("rows");
    body.textContent = "";
    rows.slice(0, 100).forEach(function (i) {
      var tr = document.createElement("tr");
      cell(tr, A.nom[i]);
      cell(tr, A.zone[i]);
      cell(tr, number.format(A.population[i]));
      cell(tr, number.format(A.densite[i]));
      body.appendChild(tr);
    });
  }

  function select(i) {
    var previous = selected;
    selected = i;
    if (previous >= 0) layers[previous].setStyle(styleOf(previous));
    if (i >= 0) layers[i].setStyle(styleOf(i));
    refreshPanels();
  }

  function setZone(value) {
    zone = value;
    select(-1);
    for (var i = 0; i < N; i++) {
      var show = !zone || A.zone[i] === zone;
      if (show === visible[i]) continue;
      visible[i] = show;
      layers[i].options.interactive = show;
      layers[i].setStyle(show ? styleOf(i) : HIDDEN);
    }
    refreshPanels();
  }

  var choice = document.getElementById("zone");
  Array.from(new Set(A.zone)).sort().forEach(function (name) {
    choice.add(new Option(name, name));
  });
  choice.addEventListener("change", function () { setZone(choice.value); });
  document.getElementById("reset").addEventListener("click", function () {
    choice.value = "";
    setZone("");
    map.fitBounds(group.getBounds());
  });
  refreshPanels();

  // ---- mesure ----
  function painted() {
    return new Promise(function (resolve) {
      requestAnimationFrame(function () { requestAnimationFrame(resolve); });
    });
  }

  async function timed(action) {
    await painted();
    var start = performance.now();
    action();
    // Lire un pixel force l'exécution du dessin mis en file par le canvas.
    await painted();
    var canvas = document.querySelector("#map canvas");
    canvas.getContext("2d").getImageData(0, 0, 1, 1);
    return performance.now() - start;
  }

  function median(values) {
    return values.slice().sort(function (a, b) { return a - b; })[values.length >> 1];
  }

  function clickMap() {
    var canvas = document.querySelector("#map canvas");
    var box = document.getElementById("map").getBoundingClientRect();
    canvas.dispatchEvent(new MouseEvent("click", {
      bubbles: true, clientX: box.left + box.width / 2, clientY: box.top + box.height / 2 }));
  }

  window.bench = async function () {
    var filter = [], reset = [], zoom = [], click = [];
    var base = map.getZoom();
    var hit = false;
    for (var k = 0; k < 5; k++) {
      filter.push(await timed(function () { setZone("Zone 0" + (k + 1)); }));
      reset.push(await timed(function () { setZone(""); }));
      zoom.push(await timed(function () { map.setZoom(base + 2, { animate: false }); }));
      zoom.push(await timed(function () { map.setZoom(base, { animate: false }); }));
      select(-1);
      click.push(await timed(clickMap));
      hit = hit || selected >= 0;
    }
    return { filter_ms: median(filter), reset_ms: median(reset), zoom_ms: median(zoom),
             click_ms: median(click), click_hit: hit,
             heap_mb: performance.memory ? performance.memory.usedJSHeapSize / 1048576 : null };
  };

  painted().then(function () {
    document.querySelector("#map canvas").getContext("2d").getImageData(0, 0, 1, 1);
    window.readyAt = performance.now();
    document.getElementById("status").textContent =
      number.format(N) + " entités affichées en " + number.format(window.readyAt / 1000) + " s";
  });
}());
