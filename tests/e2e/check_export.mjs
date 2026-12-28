// Contrôle d'un dossier exporté, ouvert en file:// dans Edge ou Chrome sans fenêtre.
// node --experimental-websocket tests/e2e/check_export.mjs NAVIGATEUR.exe DOSSIER [capture.png [page]]
// Sort avec un code non nul si une exception, une requête réseau ou un contrôle échoue.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder, screenshot, page] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// valeur insérée dans du code évalué par la page : rien qui puisse le refermer
const literal = (value) => JSON.stringify(value).replace(/[<>\u2028\u2029]/g,
  (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
const profile = mkdtempSync(join(tmpdir(), "gd-e2e-"));
const child = spawn(browser, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "--window-size=1366,768", "about:blank"], { stdio: "ignore" });
const problems = { remote: [], exceptions: [], console: [] };
const checks = [];
const check = (name, ok, detail = "") => checks.push({ name, ok: !!ok, detail });
let failed = true;

try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
  await sleep(300);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map();
  let id = 0;
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); };
    if (m.method === "Network.requestWillBeSent" && !/^(file|data|blob|about):/.test(m.params.request.url)) {
      problems.remote.push(m.params.request.url);
    }
    if (m.method === "Runtime.exceptionThrown") problems.exceptions.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") problems.console.push(JSON.stringify(m.params.args.map((a) => a.value ?? a.description)));
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") problems.console.push(m.params.entry.text + " " + (m.params.entry.url ?? ""));
  };
  const send = (method, params = {}) => new Promise((ok) => { const i = ++id; pending.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description ?? "evaluate");
    return r.result.result.value;
  };
  for (const d of ["Network", "Runtime", "Page", "Log"]) await send(`${d}.enable`);
  const start = Date.now();
  const nav = await send("Page.navigate", { url: pathToFileURL(resolve(folder, "index.html")).href });
  for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
  if (!(await evaluate("!!window.GDApp"))) {
    console.log("Le moteur ne démarre pas.", JSON.stringify(nav.result), problems.exceptions, problems.console, problems.remote);
    process.exit(2);
  }
  const loadMs = Date.now() - start;
  const settle = () => evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
  await settle();

  // l'onglet d'accueil n'a pas de carte : on part du premier onglet qui en porte une
  await evaluate(`(() => { const pages = window.GD.dashboard.pages || []; const k = pages.findIndex((p) => p.components.includes("map"));
    const tabs = document.querySelectorAll("#tabs button"); if (k > 0 && tabs[k]) tabs[k].click(); })()`);
  await settle();
  const count = await evaluate("window.GD.dashboard.count");
  check("moteur démarré", await evaluate("!!window.GDApp"));
  const hasMap = await evaluate("!!window.GD.dashboard.map");
  check("titre renseigné", (await evaluate("document.getElementById('title').textContent")).length > 0);
  check("cartes d'indicateurs", (await evaluate("document.querySelectorAll('.card').length")) > 0);
  const first = await evaluate("document.getElementById('status').textContent");
  if (hasMap) {
    check("une couche par entité", (await evaluate("GDApp.layerCount()")) > 0 && (await evaluate("GDApp.layerCount()")) <= count,
          `${await evaluate("GDApp.layerCount()")} / ${count}`);
    check("légende", (await evaluate("document.querySelectorAll('#legend > div').length")) > 0);
    check("canevas de carte dessiné", await evaluate("!!document.querySelector('#map canvas')"));
    const maps = await evaluate("GDApp.mapsState()");
    for (const m of maps.filter((x) => x.id !== "map" && x.shown)) {
      check(`carte ${m.id} : une couche par entité, canevas et légende`, m.layers === maps[0].layers &&
        await evaluate(`!!document.querySelector('#tile-${m.id} .map-canvas canvas') &&
          document.querySelectorAll('#tile-${m.id} .legend-content > div').length > 0`));
    }
    const other = maps.find((x) => x.id !== "map" && x.shown);
    if (maps[0].shown && other) {
      const zooms = () => evaluate("GDApp.mapsState()").then((s) => [s[0].zoom, s.find((x) => x.id === other.id).zoom]);
      const zoomIn = async () => { await evaluate("document.querySelector('#map .leaflet-control-zoom-in').click()"); await sleep(600); };
      const [, alone] = await zooms();
      await zoomIn();
      let [main, second] = await zooms();
      check("chaque carte garde son zoom", second === alone && main !== second, `${main} / ${second}`);
      await evaluate(`document.querySelector('#tile-${other.id} .link-views').click()`);
      await sleep(600);
      await zoomIn();
      [main, second] = await zooms();
      check("« Lier les vues » déplace les cartes ensemble", main === second, `${main} / ${second}`);
      await evaluate(`document.querySelector('#tile-${other.id} .link-views').click()`);
    }
    const svg = await evaluate("window.geodashboardMapSvg()");
    const parsed = await evaluate(`(() => { const d = new DOMParser().parseFromString(${literal(svg)}, "image/svg+xml");
      return !d.querySelector("parsererror") && d.querySelectorAll("path, circle").length; })()`);
    const legend = /<g class="legend">.*<text /.test(svg);
    check("carte en SVG (entités et légende)", parsed > 0 && legend, `${parsed} formes`);
    // graphiques : image SVG, agrandissement qui redessine à la nouvelle taille
    const startTab = await evaluate("[...document.querySelectorAll('#tabs button')].findIndex((b) => b.getAttribute('aria-current') === 'page')");
    const tabsCount = await evaluate("document.querySelectorAll('#tabs button').length");
    let chartTile = null;
    for (let k = 0; k < tabsCount && !chartTile; k++) {        // premier onglet qui porte un graphique dessiné en SVG
      await evaluate(`document.querySelectorAll('#tabs button')[${k}].click()`);
      await sleep(300);
      chartTile = await evaluate("(() => { const t = [...document.querySelectorAll('.chart-tile')].find((n) => n.offsetParent && n.querySelector('.tile-body > svg')); return t ? t.id : null; })()");
    }
    if (chartTile) {
      const chartId = chartTile.replace("tile-", "");
      const picture = await evaluate(`window.geodashboardChartSvg(${literal(chartId)})`);
      const shapes = await evaluate(`(() => { const d = new DOMParser().parseFromString(${literal(picture)}, "image/svg+xml");
        return !d.querySelector("parsererror") && d.querySelectorAll("text").length; })()`);
      check("graphique exportable en SVG (titre, axes, formes)", shapes > 3, `${shapes} textes`);
      const small = await evaluate(`document.querySelector('#${chartTile} .tile-body > svg').getBoundingClientRect().width`);
      await evaluate(`document.querySelector('#${chartTile} .expand').click()`);
      await sleep(400);
      const large = await evaluate(`document.querySelector('#${chartTile} .tile-body > svg').getBoundingClientRect().width`);
      check("l'agrandissement redessine le graphique", large > small * 1.2, `${Math.round(small)} → ${Math.round(large)} px`);
      await evaluate(`document.querySelector('#${chartTile} .expand').click()`);
      await sleep(300);
    }
    // texte mis en forme : titres et listes, sans HTML injecté
    for (let k = 0; k < tabsCount; k++) {
      await evaluate(`document.querySelectorAll('#tabs button')[${k}].click()`);
      await sleep(200);
      const md = await evaluate(`(() => { const m = [...document.querySelectorAll('.markdown')].find((n) => n.offsetParent);
        return m ? { h: m.querySelectorAll('h2, h3, h4').length, li: m.querySelectorAll('li').length,
                     bad: m.querySelectorAll('script, img, iframe, a[href^=javascript]').length } : null; })()`);
      if (md) {
        check("texte mis en forme rendu (titres, listes) sans balise dangereuse", md.h + md.li > 0 && md.bad === 0, JSON.stringify(md));
        break;
      }
    }
    // barres groupées : une valeur négative part à gauche de l'origine commune
    for (let k = 0; k < tabsCount; k++) {
      await evaluate(`document.querySelectorAll('#tabs button')[${k}].click()`);
      await sleep(200);
      const neg = await evaluate(`(() => { const n = [...document.querySelectorAll('.group-bars .bar.negative i')].find((i) => i.offsetParent);
        if (!n) return null; const stack = n.closest('.group-bars');
        const pos = [...stack.querySelectorAll('.bar:not(.negative) i')].map((i) => i.getBoundingClientRect().left);
        const here = n.getBoundingClientRect();
        return here.width > 0 && (!pos.length || here.right <= Math.min(...pos) + 2); })()`);
      if (neg !== null) { check("barres négatives dessinées", neg === true); break; }
    }
    if (tabsCount) await evaluate(`document.querySelectorAll('#tabs button')[${Math.max(0, startTab)}].click()`);
    // sélection
    const cardsText = "[...document.querySelectorAll('.card')].map((c) => c.textContent).join('|')";
    const cardsBefore = await evaluate(cardsText);
    await evaluate("GDApp.clickLayer(1)");
    await settle();
    check("sélection", (await evaluate("GDApp.state().selected")) === 1, await evaluate("document.getElementById('status').textContent"));
    check("les indicateurs suivent la sélection", (await evaluate(cardsText)) !== cardsBefore);
    const tabs = await evaluate("document.querySelectorAll('#tabs button').length");
    if (tabs > 1) {
      const selectedStatus = await evaluate("document.getElementById('status').textContent");
      const here = await evaluate("[...document.querySelectorAll('#tabs button')].findIndex((t) => t.getAttribute('aria-current') === 'page')");
      await evaluate(`document.querySelectorAll('#tabs button')[${(here + 1) % tabs}].click()`);
      await settle();
      check("la sélection ne suit pas dans un autre onglet",
            (await evaluate("document.getElementById('status').textContent")) !== selectedStatus);
      await evaluate(`document.querySelectorAll('#tabs button')[${here}].click()`);
      await settle();
    }
  } else {
    check("pas de carte affichée", !(await evaluate("GDApp.mapVisible()")));
  }
  // filtres : liste à cocher avec effectifs, puis curseur numérique s'il y en a un
  const filters = await evaluate("GDApp.filters()");
  const list = filters.find((f) => f.kind === "list");
  if (list) {
    check("effectifs affichés dans la liste", list.values.every((v) => /:\d/.test(v)), JSON.stringify(list.values));
    const chartsBefore = await evaluate("[...document.querySelectorAll('.chart-tile:not([hidden]) .chart')].map((c) => c.textContent)");
    await evaluate("(() => { const b = [...document.querySelectorAll('.filter-panel input[type=checkbox]')].find((i) => i.closest('details').offsetParent); b.checked = true; b.dispatchEvent(new Event('change')); })()");
    await settle();
    const chartsAfter = await evaluate("[...document.querySelectorAll('.chart-tile:not([hidden]) .chart')].map((c) => c.textContent)");
    check("les graphiques suivent le filtre (tables jointes comprises)",
          chartsBefore.every((text, k) => text !== chartsAfter[k]), `${chartsBefore.length} graphique(s)`);
    await settle();
    const filtered = await evaluate("GDApp.state()");
    // sans filtre d'en-tête, le premier filtre posé peut ne viser que d'autres éléments
    const aimed = await evaluate("GD.dashboard.components.some((c) => c.id === 'filter') ? null : ((GD.dashboard.components.find((c) => c.type === 'filter') || {}).options || {}).targets || null");
    if (!aimed || aimed.includes("map")) check("filtre réduit l'ensemble", filtered.visible > 0 && filtered.visible < count && filtered.selected === -1, JSON.stringify(filtered));
    const symbols = await evaluate("GDApp.mapsState ? GDApp.mapsState() : []");
    for (const m of symbols.filter((x) => x.shown && x.symbols)) {
      check(`carte ${m.id} : les symboles suivent le filtre`, m.symbols <= m.visible && m.visible < count, `${m.symbols} / ${m.visible}`);
    }
    check("filtre signalé actif", await evaluate("!!document.querySelector('.filters details.active')"));
    const rows = await evaluate("document.querySelectorAll('#table-body tr').length");
    if (await evaluate("GD.dashboard.components.some((c) => c.id === 'table')")) check("tableau borné à 100 lignes", rows > 0 && rows <= 100, String(rows));
  }
  const range = filters.find((f) => f.kind === "range");
  if (range) {
    await evaluate(`(() => { const r = document.querySelectorAll('.filter-panel input[type=range]'); const panels = document.querySelectorAll('#filters details:not([hidden]) .filter-panel'); const i = [...panels].findIndex((p) => p.querySelector('input[type=range]')); const inputs = panels[i].querySelectorAll('input[type=range]'); inputs[0].value = (Number(inputs[0].min) + Number(inputs[0].max)) / 2; inputs[0].dispatchEvent(new Event('input')); })()`);
    await settle();
    check("curseur numérique filtre", (await evaluate("GDApp.state().visible")) < count);
  }
  // filtres posés dans un onglet : ils n'agissent que sur leurs cibles (ou sur leur onglet)
  await evaluate("document.getElementById('reset').click()");
  const tiles = await evaluate(`GD.dashboard.components.filter((c) => c.type === 'filter' && c.id !== 'filter')
    .map((c) => [c.id, GD.dashboard.pages.findIndex((p) => p.components.includes(c.id)), c.options.targets || null])
    .filter((x) => x[1] >= 0)`);
  for (const [fid, k, targets] of tiles) {
    await evaluate(`GDApp.showPage(${k})`);
    await settle();
    check(`filtre ${fid} affiché dans sa tuile`, await evaluate(`!!document.querySelector('#tile-${fid}:not([hidden]) details')`));
    const maps = await evaluate("GD.dashboard.components.filter((c) => c.type === 'map').map((c) => c.id)");
    const watched = (targets || []).filter((t) => !maps.includes(t));
    const compared = (targets || []).filter((t) => t !== "map" && maps.includes(t));
    const mapsBefore = await evaluate("GDApp.mapsState()");
    const text = `${JSON.stringify(watched)}.map((t) => (document.getElementById('tile-' + t) || {}).textContent).join('|')`;
    const before = await evaluate(text);
    const mapBefore = await evaluate("GDApp.state().visible");
    const dates = await evaluate(`!!document.querySelector('#tile-${fid} input[type=date]')`);
    if (dates) {                                        // filtre temporel : début ramené à la dernière date
      const page = "[...document.querySelectorAll('.chart-tile:not([hidden])')].map((t) => t.textContent).join('|')";
      const pageBefore = await evaluate(page);
      await evaluate(`(() => { const s = document.querySelector('#tile-${fid} input[type=date]'); s.value = s.max; s.dispatchEvent(new Event('change')); })()`);
      await settle();
      check(`filtre de dates ${fid} : les graphiques de l'onglet suivent`, (await evaluate(page)) !== pageBefore);
      check(`filtre de dates ${fid} : résumé de la plage`, /\d\d\/\d\d\/\d{4}/.test(await evaluate(`document.querySelector('#tile-${fid} summary').textContent`)));
      await evaluate("document.getElementById('reset').click()");
      await settle();
      check(`filtre de dates ${fid} : réinitialisé`, (await evaluate(page)) === pageBefore);
      continue;
    }
    await evaluate(`document.querySelector('#tile-${fid} input[type=checkbox]').click()`);
    await settle();
    if (watched.length) check(`filtre ${fid} : ses cibles suivent`, (await evaluate(text)) !== before);
    for (const id of compared) {
      const at = mapsBefore.findIndex((m) => m.id === id);
      check(`filtre ${fid} : la carte ${id} suit`, (await evaluate("GDApp.mapsState()"))[at].visible < mapsBefore[at].visible);
    }
    if (targets && !targets.includes("map")) {
      check(`filtre ${fid} : la carte non visée n'est pas filtrée`, (await evaluate("GDApp.state().visible")) === mapBefore);
    }
    await evaluate(`document.querySelector('#tile-${fid} input[type=checkbox]').click()`);
    await settle();
  }
  // tuiles : bascule graphique/tableau, agrandissement, légende posée sur la carte
  const charts = await evaluate("document.querySelectorAll('.chart-tile:not([hidden])').length");
  for (let k = 0; k < charts; k++) {
    const tile = `document.querySelectorAll('.chart-tile:not([hidden])')[${k}]`;
    check(`graphique ${k + 1} dessiné`, (await evaluate(`${tile}.querySelectorAll('.chart i, .chart svg circle, .chart svg path, .chart svg rect, .chart .flow-matrix td').length`)) > 0);
    await evaluate(`${tile}.querySelector('.chart-mode').click()`);
    check(`graphique ${k + 1} affiché en tableau`, (await evaluate(`${tile}.querySelectorAll('tr').length`)) > 1);
    await evaluate(`${tile}.querySelector('.chart-mode').click()`);
  }
  if (await evaluate("GDApp.mapVisible()")) {
    await evaluate("document.querySelector('#map-tile .expand').click()");
    check("carte agrandie", await evaluate("document.getElementById('map-tile').classList.contains('expanded')"));
    await evaluate("document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))");
    check("Échap réduit la tuile", !(await evaluate("document.getElementById('map-tile').classList.contains('expanded')")));
    check("légende sur la carte", await evaluate("!!document.querySelector('#map .leaflet-control #legend')"));
  }
  await evaluate("document.getElementById('reset').click()");
  await settle();
  check("réinitialisation", (await evaluate("GDApp.state().visible")) === count && (await evaluate("GDApp.state().selected")) === -1);
  check("état initial retrouvé", (await evaluate("document.getElementById('status').textContent")) === first);

  // groupes : cadre titré affiché sous ses tuiles ; format d'impression appliqué
  const groups = await evaluate(`GD.dashboard.components.filter((c) => c.type === 'group')
    .map((c) => [c.id, GD.dashboard.pages.findIndex((p) => p.components.includes(c.id))]).filter((x) => x[1] >= 0)`);
  for (const [gid, k] of groups) {
    await evaluate(`GDApp.showPage(${k})`);
    await settle();
    check(`groupe ${gid} affiché avec son titre`, await evaluate(`(() => { const g = document.getElementById('tile-${gid}'); return !!g && !g.hidden && g.querySelector('h2').textContent.length > 0; })()`));
    check(`groupe ${gid} sous les autres tuiles`, await evaluate(`Number(getComputedStyle(document.getElementById('tile-${gid}')).zIndex) < Number(getComputedStyle(document.querySelector('main > .tile:not(.group-tile):not([hidden])')).zIndex)`));
  }
  const printing = await evaluate("(GD.dashboard.metadata || {}).print || null");
  if (printing) {
    check("format d'impression appliqué", await evaluate(`document.body.getAttribute('data-print') === '${printing.size || "A4"}-${printing.orientation || "portrait"}' && [...document.querySelectorAll('style')].some((s) => s.textContent.includes('@page'))`));
  }
  await evaluate("GDApp.showPage(0)");
  await settle();

  const html = await evaluate("document.documentElement.innerHTML");
  check("aucun script ni image injecté", !/onerror|<img/i.test(await evaluate("document.getElementById('table-body').innerHTML")));
  if (screenshot) {
    if (page) { await evaluate(`GDApp.showPage(GDApp.pages().indexOf(${JSON.stringify(page)}))`); await settle(); }
    const shot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(screenshot, Buffer.from(shot.result.data, "base64"));
  }
  check("aucune exception", problems.exceptions.length === 0, problems.exceptions.join(" | "));
  check("aucune erreur de console", problems.console.length === 0, problems.console.join(" | "));
  check("aucune requête réseau", problems.remote.length === 0, problems.remote.join(" | "));
  console.log(`chargement jusqu'à l'interface : ${loadMs} ms, ${count} entités`);
  failed = checks.some((c) => !c.ok);
  ws.close();
} finally {
  child.kill();
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* profil verrouillé : sans importance */ }
}
for (const c of checks) console.log(`${c.ok ? "OK  " : "ÉCHEC"} ${c.name}${c.detail ? " — " + c.detail : ""}`);
process.exit(failed ? 1 : 0);
