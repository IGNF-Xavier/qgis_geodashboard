// Descente et remontée dans les niveaux géographiques d'un dossier exporté (Edge ou Chrome sans fenêtre).
// node --experimental-websocket tests/e2e/levels.mjs NAVIGATEUR.exe DOSSIER
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), "gd-lvl-"));
const child = spawn(browser, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "about:blank"], { stdio: "ignore" });

const measure = `(async () => {
  const wait = () => new Promise((r) => setTimeout(r, 500));
  const read = () => ({ status: document.getElementById("status").textContent, drawn: GDApp.layerCount(),
    cards: [...document.querySelectorAll(".tile.card b")].map((b) => b.textContent), at: location.hash });
  const lists = () => [...document.querySelectorAll("#territory label select")]
    .map((s) => ({ choices: s.options.length - 1, off: s.disabled, chosen: s.value !== "" }));
  const pick = async (i, last) => {
    const box = document.querySelectorAll("#territory label select")[i];
    box.value = last ? box.options[1].value : "";
    box.dispatchEvent(new Event("change"));
    await wait();
  };
  // la fiche du territoire choisi : titre, rappel et, par ligne, [chiffre, territoire, ensemble, position]
  const sheet = async () => {
    const button = document.querySelector("#territory .sheet-button");
    if (!button || button.hidden) return null;
    button.click(); await wait();
    const seen = { title: document.getElementById("sheet-title").textContent,
      about: document.querySelector("#sheet .sheet-source").textContent,
      rows: [...document.querySelectorAll("#sheet tbody tr")].map((row) =>
        [...row.cells].map((c) => (c.firstElementChild || c).textContent)) };
    [...document.querySelectorAll("#sheet button")].pop().click();
    return seen;
  };
  const out = { root: read(), lists: lists(), rootSheet: await sheet() };
  await pick(2, true); out.unit = read(); out.unitLists = lists(); out.unitSheet = await sheet();
  await pick(1, false); out.above = read();
  GDLevels.go([]); await wait();
  GDLevels.go([0]); await wait(); out.first = read(); out.firstSheet = await sheet();
  GDLevels.go([0, 0]); await wait(); out.second = read(); out.secondSheet = await sheet();
  // cliquer une unité fine sur la carte : la fiche est alors la sienne
  for (let i = 0; i < 24; i++) { try { GDApp.clickLayer(i); break; } catch { /* hors du territoire */ } }
  await wait(); out.clickedSheet = await sheet();
  GDApp.select(-1);
  history.back(); await wait(); out.back = read();
  return out;
})()`;

try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
  await sleep(400);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map();
  let id = 0;
  ws.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); }; };
  const send = (method, params = {}) => new Promise((ok) => { const i = ++id; pending.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => (await send("Runtime.evaluate",
    { expression, returnByValue: true, awaitPromise: true })).result.result.value;
  await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: pathToFileURL(resolve(folder, "index.html")).href });
  for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
  await sleep(500);
  console.log(JSON.stringify(await evaluate(measure)));
  ws.close();
} finally {
  child.kill();
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* le navigateur garde parfois un verrou */ }
}
