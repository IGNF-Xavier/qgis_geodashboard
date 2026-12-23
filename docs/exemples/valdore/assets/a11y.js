// Aides à la lecture : motifs et contours, pour ne pas se fier à la seule couleur (bouton « Motifs ») ;
// liste qui ouvre les infobulles, pour les lire sans survol de la souris.
(function () {
  "use strict";
  var SIZE = 8, NO_DATA = 8;                       // motifs 0 (plein) à 7 pour les classes, 8 sans donnée
  var DASHES = ["", "7 3", "2 2", "8 3 2 3", "4 2", "12 3", "2 4", "6 2 2 2 2 2", "1 3"];
  var SVG_NS = "http://www.w3.org/2000/svg";
  var index = {}, tiles = {}, fills = {}, listeners = [], on = false, pending = false, defs = null;

  // « #abc », « #aabbcc » ou « rgb(…) » → « aabbcc » ; autre chose : null
  function hex(color) {
    var text = String(color || "").trim().toLowerCase(), found = /^#([0-9a-f]{3}|[0-9a-f]{6})$/.exec(text);
    if (found) return found[1].length === 3 ? found[1].replace(/(.)/g, "$1$1") : found[1];
    found = /^rgb\(\s*(\d+),\s*(\d+),\s*(\d+)\s*\)$/.exec(text);
    return found ? found.slice(1).map(function (v) { return (256 + Number(v)).toString(16).slice(1); }).join("") : null;
  }
  // le motif d'une couleur vient de son rang dans la palette qui l'a déclarée la première
  function register(colors) {
    (colors || []).forEach(function (color, k) {
      var key = hex(color);
      if (key && index[key] === undefined) index[key] = k % NO_DATA;
    });
  }
  function registerNoData(color) {
    var key = hex(color);
    if (key) index[key] = NO_DATA;
  }

  function tile(key) {
    if (tiles[key]) return tiles[key];
    var canvas = document.createElement("canvas"), ctx;
    canvas.width = canvas.height = SIZE;
    ctx = canvas.getContext("2d");
    ctx.fillStyle = "#" + key;
    ctx.fillRect(0, 0, SIZE, SIZE);
    var light = 0.299 * parseInt(key.slice(0, 2), 16) + 0.587 * parseInt(key.slice(2, 4), 16) +
                0.114 * parseInt(key.slice(4), 16);
    ctx.strokeStyle = ctx.fillStyle = light > 110 ? "#000000" : "#ffffff";
    ctx.lineWidth = 1.3;
    function line(x1, y1, x2, y2) { ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); }
    function rising() { line(-1, 9, 9, -1); line(-1, 1, 1, -1); line(7, 9, 9, 7); }
    function falling() { line(-1, -1, 9, 9); line(7, -1, 9, 1); line(-1, 7, 1, 9); }
    var kind = index[key];
    if (kind === 1) rising();
    else if (kind === 2) line(0, 4, 8, 4);
    else if (kind === 3) ctx.fillRect(2.5, 2.5, 3, 3);
    else if (kind === 4) falling();
    else if (kind === 5) line(4, 0, 4, 8);
    else if (kind === 6) { rising(); falling(); }
    else if (kind === 7) { line(0, 4, 8, 4); line(4, 0, 4, 8); }
    else if (kind === NO_DATA) { ctx.fillRect(0, 0, 4, 4); ctx.fillRect(4, 4, 4, 4); }
    tiles[key] = canvas;
    return canvas;
  }
  // remplissage d'une forme de carte (canevas) : la couleur, ou son motif
  function fill(color) {
    var key = hex(color);
    if (!on || !key || index[key] === undefined) return color;
    if (!fills[key]) {
      fills[key] = document.createElement("canvas").getContext("2d").createPattern(tile(key), "repeat");
      fills[key].gdColor = color;                      // l'image SVG de la carte reprend la couleur
    }
    return fills[key];
  }

  // scale : unités du dessin par pixel, pour que le motif garde sa taille à l'écran
  function paint(key, scale) {
    if (!defs) {
      defs = document.createElementNS(SVG_NS, "svg");
      defs.setAttribute("class", "gd-defs");
      defs.setAttribute("aria-hidden", "true");
      defs.setAttribute("width", "0");
      defs.setAttribute("height", "0");
      document.body.appendChild(defs);
    }
    var id = "gd-p-" + key + (scale === 1 ? "" : "-" + String(scale).replace(".", "_"));
    if (!defs.querySelector("#" + id)) {
      var pattern = document.createElementNS(SVG_NS, "pattern"), image = document.createElementNS(SVG_NS, "image");
      pattern.setAttribute("id", id);
      pattern.setAttribute("width", SIZE);
      pattern.setAttribute("height", SIZE);
      pattern.setAttribute("patternUnits", "userSpaceOnUse");
      if (scale !== 1) {
        pattern.setAttribute("width", SIZE * scale);
        pattern.setAttribute("height", SIZE * scale);
      }
      image.setAttribute("href", tile(key).toDataURL());
      image.setAttribute("width", SIZE * scale);
      image.setAttribute("height", SIZE * scale);
      pattern.appendChild(image);
      defs.appendChild(pattern);
    }
    return "url(#" + id + ")";
  }

  function unitsPerPixel(node) {
    var svg = node.ownerSVGElement, box = svg && svg.viewBox.baseVal;
    if (!box || !box.width) return 1;
    var width = svg.getBoundingClientRect().width || Number(svg.getAttribute("width"));
    if (!width) return 1;
    var scale = box.width / width;
    return Math.abs(scale - 1) < 0.05 ? 1 : Number(scale.toPrecision(2));
  }
  // formes des graphiques, symboles et pastilles de légende déjà dans la page
  function decorate(root) {
    Array.prototype.forEach.call(root.querySelectorAll("rect[fill], path[fill], polygon[fill], circle[fill]"), function (node) {
      var key = hex(node.getAttribute("fill"));
      if (!key || index[key] === undefined || (node.tagName === "circle" && Number(node.getAttribute("r")) < 6)) return;
      node.setAttribute("data-gd-fill", node.getAttribute("fill"));
      var scale = unitsPerPixel(node);
      node.setAttribute("fill", paint(key, scale));
      if (!node.getAttribute("stroke")) {
        node.setAttribute("stroke", "#222222");
        node.setAttribute("stroke-width", scale);
        node.setAttribute("data-gd-edge", "1");
      }
    });
    Array.prototype.forEach.call(root.querySelectorAll("path[stroke], polyline[stroke]"), function (node) {
      var key = hex(node.getAttribute("stroke"));
      if (!key || !index[key] || Number(node.getAttribute("stroke-width") || 1) > 4 || node.hasAttribute("stroke-dasharray")) return;
      node.setAttribute("stroke-dasharray", DASHES[index[key]]);      // courbes : un tireté par série
      node.setAttribute("data-gd-dash", "1");
    });
    Array.prototype.forEach.call(root.querySelectorAll("[style*='background']:not([data-gd-css])"), function (node) {
      var key = hex(node.style.backgroundColor);
      if (!key || index[key] === undefined) return;
      node.style.backgroundImage = "url(" + tile(key).toDataURL() + ")";
      node.style.boxShadow = "inset 0 0 0 1px #222";
      node.setAttribute("data-gd-css", "1");
    });
  }
  function restore() {
    var each = function (selector, undo) { Array.prototype.forEach.call(document.querySelectorAll(selector), undo); };
    each("[data-gd-fill]", function (node) {
      node.setAttribute("fill", node.getAttribute("data-gd-fill"));
      node.removeAttribute("data-gd-fill");
      if (node.hasAttribute("data-gd-edge")) {
        node.removeAttribute("stroke");
        node.removeAttribute("stroke-width");
        node.removeAttribute("data-gd-edge");
      }
    });
    each("[data-gd-dash]", function (node) { node.removeAttribute("stroke-dasharray"); node.removeAttribute("data-gd-dash"); });
    each("[data-gd-css]", function (node) {
      node.style.backgroundImage = node.style.boxShadow = "";
      node.removeAttribute("data-gd-css");
    });
  }

  var watcher = new MutationObserver(function () {
    if (pending) return;
    pending = true;
    setTimeout(function () {
      pending = false;
      if (!on) return;
      decorate(document.body);
      watcher.takeRecords();                           // nos propres changements
    }, 0);
  });

  function set(value) {
    on = value;
    document.documentElement.classList.toggle("patterns", on);
    var button = document.getElementById("patterns");
    if (button) button.setAttribute("aria-pressed", on ? "true" : "false");
    if (on) {
      decorate(document.body);
      watcher.observe(document.body, { subtree: true, childList: true, attributes: true,
                                       attributeFilter: ["fill", "style", "stroke"] });
    } else {
      watcher.disconnect();
      restore();
    }
    listeners.forEach(function (listener) { listener(on); });
    if (on) decorate(document.body);
  }
  // à la fin du démarrage de la page : choix mémorisé, sinon la préférence de contraste du système
  function start() {
    var button = document.getElementById("patterns"), stored = null;
    try { stored = window.localStorage.getItem("gd-patterns"); } catch (e) { /* file:// restreint */ }
    if (button) {
      button.addEventListener("click", function () {
        set(!on);
        try { window.localStorage.setItem("gd-patterns", on ? "1" : "0"); } catch (e) { /* idem */ }
      });
    }
    var asked = stored === null ? window.matchMedia("(prefers-contrast: more)").matches : stored === "1";
    if (asked) set(true);
  }

  // ---- infobulles sans survol : une liste ouvre celle de l'entité choisie et la lit ----
  var opened = null, live = null;
  function close() {
    if (opened) opened.closeTooltip();
    opened = null;
  }
  // entries : [{ name, text, layer }]
  function reader(label, placeholder, entries) {
    var box = document.createElement("select");
    box.className = "entity-picker reader";
    box.setAttribute("aria-label", label);
    [placeholder].concat(entries.map(function (e) { return e.name; })).forEach(function (name, k) {
      var option = document.createElement("option");
      option.value = k ? String(k - 1) : "";
      option.textContent = name;
      box.appendChild(option);
    });
    if (!live) {
      live = document.createElement("div");
      live.id = "tooltip-read";
      live.className = "sr-only";
      live.setAttribute("aria-live", "polite");
      document.body.appendChild(live);
    }
    box.addEventListener("change", function () {
      close();
      var entry = box.value === "" ? null : entries[Number(box.value)];
      live.textContent = entry ? entry.text : "";
      if (!entry) return;
      opened = entry.layer;
      opened.openTooltip(opened.getBounds ? opened.getBounds().getCenter() : opened.getLatLng());
    });
    box.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { box.value = ""; live.textContent = ""; close(); }
    });
    box.addEventListener("blur", close);
    return box;
  }

  window.GDA11y = {
    register: register, registerNoData: registerNoData, fill: fill, reader: reader, start: start,
    on: function () { return on; },
    set: set,
    defs: function () { return on && defs ? defs.cloneNode(true) : null; },
    onChange: function (listener) { listeners.push(listener); }
  };
}());
