// Position des barres d'une pyramide dans un dossier exporté, ouvert en file:// dans Edge ou Chrome.
// node --experimental-websocket tests/e2e/pyramid_origins.mjs NAVIGATEUR.exe DOSSIER
// Écrit un JSON : pour chaque pyramide et chaque largeur d'écran, l'écart entre origines et entre échelles.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), "gd-pyr-"));
const child = spawn(browser, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
// les derniers messages du navigateur, rapportés s'il ne démarre pas
let said = "";
child.stderr.on("data", (chunk) => { said = (said + chunk).slice(-4000); });

const measure = `(() => [...new Set([...document.querySelectorAll(".pyr")].map((row) => row.parentElement))].map((grid) => {
  const bars = [...grid.querySelectorAll(".pyr")].map((row) => [...row.querySelectorAll("i:not(.outline)")]);
  const spread = (values) => Math.max(...values) - Math.min(...values);
  const scales = bars.flat().filter((i) => parseFloat(i.style.width) > 5)
    .map((i) => i.getBoundingClientRect().width / parseFloat(i.style.width));
  return { rows: bars.length,
    left: spread(bars.map((b) => b[0].getBoundingClientRect().right)),
    right: spread(bars.map((b) => b[1].getBoundingClientRect().left)),
    scale: spread(scales) / Math.max(...scales) };
}))()`;

try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
  if (!existsSync(portFile)) throw new Error(`${browser} n'a pas démarré :\n${said}`);
  await sleep(400);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map();
  let id = 0;
  ws.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); }; };
  const send = (method, params = {}) => new Promise((ok) => { const i = ++id; pending.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => (await send("Runtime.evaluate", { expression, returnByValue: true })).result.result.value;
  const result = {};
  for (const width of [1366, 2560]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url: pathToFileURL(resolve(folder, "index.html")).href });
    for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
    await sleep(500);
    result[width] = await evaluate(measure);
  }
  console.log(JSON.stringify(result));
  ws.close();
} finally {
  child.kill();
  child.stderr.destroy();   // un processus fils du navigateur peut garder le tube ouvert
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* le navigateur garde parfois un verrou */ }
}
