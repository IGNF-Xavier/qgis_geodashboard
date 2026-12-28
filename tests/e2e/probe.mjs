// Évalue un script dans un dossier exporté, ouvert en file:// (Edge ou Chrome sans fenêtre).
// node --experimental-websocket tests/e2e/probe.mjs NAVIGATEUR.exe DOSSIER SCRIPT.js
// Écrit un JSON : le résultat du script (une expression, éventuellement asynchrone) et les erreurs de page.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder, script] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), "gd-probe-"));
const child = spawn(browser, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "about:blank"], { stdio: "ignore" });

try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
  await sleep(400);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map(), errors = [];
  let id = 0;
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); };
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      errors.push(d.exception?.description || d.text);
    }
  };
  const send = (method, params = {}) => new Promise((ok) => { const i = ++id; pending.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => {
    const reply = (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result;
    if (reply.exceptionDetails) errors.push(reply.exceptionDetails.exception?.description || reply.exceptionDetails.text);
    return reply.result.value;
  };
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: pathToFileURL(resolve(folder, "index.html")).href });
  for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
  await sleep(500);
  const value = await evaluate(readFileSync(script, "utf8"));
  console.log(JSON.stringify({ value, errors }));
  ws.close();
} finally {
  child.kill();
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* le navigateur garde parfois un verrou */ }
}
