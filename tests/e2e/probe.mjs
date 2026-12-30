// Évalue un script dans un dossier exporté, ouvert en file:// (Edge, Chrome ou Firefox sans fenêtre).
// node --experimental-websocket tests/e2e/probe.mjs NAVIGATEUR.exe DOSSIER SCRIPT.js [CAPTURE.png | IMPRESSION.pdf]
// GD_SIZE=480x850 : autre taille de fenêtre (1366x900 par défaut).
// Écrit un JSON : le résultat du script (une expression, éventuellement asynchrone) et les erreurs de page.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder, script, picture] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const url = pathToFileURL(resolve(folder, "index.html")).href;
const [width, height] = (process.env.GD_SIZE || "1366x900").split("x").map(Number);
const firefox = /firefox/i.test(browser.split(/[\\/]/).pop());
const profile = mkdtempSync(join(tmpdir(), "gd-probe-"));
const child = firefox
  // « -no-remote » et un profil neuf : jamais le Firefox déjà ouvert de l'utilisateur
  ? spawn(browser, ["-headless", "-no-remote", "-width", String(width), "-height", String(height), "-profile", profile, "--remote-debugging-port=0", "about:blank"],
    { stdio: ["ignore", "ignore", "pipe"] })
  : spawn(browser, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
// les derniers messages du navigateur, rapportés s'il ne démarre pas
let said = "";
child.stderr.on("data", (chunk) => { said = (said + chunk).slice(-4000); });

async function channel(address, onEvent) {
  const ws = new WebSocket(address);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map();
  let id = 0;
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); }
    else onEvent(m);
  };
  const send = (method, params = {}) => new Promise((ok) => {
    const i = ++id;
    pending.set(i, ok);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  return { ws, send };
}

/** WebDriver BiDi : le protocole de Firefox. */
async function inFirefox() {
  const listening = () => said.match(/WebDriver BiDi listening on (ws:\/\/\S+)/);
  for (let i = 0; i < 300 && !listening(); i++) await sleep(100);
  if (!listening()) throw new Error(`${browser} n'a pas démarré :\n${said}`);
  const errors = [];
  const { ws, send } = await channel(listening()[1] + "/session", (m) => {
    if (m.method === "log.entryAdded" && m.params.type === "javascript" && m.params.level === "error") {
      errors.push(m.params.text);
    }
  });
  const command = async (method, params) => {
    const reply = await send(method, params);
    if (reply.type === "error") throw new Error(`${method} : ${reply.message}`);
    return reply.result;
  };
  await command("session.new", { capabilities: {} });
  await command("session.subscribe", { events: ["log.entryAdded"] });
  const context = (await command("browsingContext.getTree", {})).contexts[0].context;
  await command("browsingContext.navigate", { context, url, wait: "complete" });
  const evaluate = async (expression) => {
    const reply = await command("script.evaluate", {
      expression: `(async () => JSON.stringify(await (${expression})))()`,
      target: { context }, awaitPromise: true, userActivation: true,
    });
    if (reply.type === "exception") errors.push(reply.exceptionDetails.text);
    return reply.result?.value === undefined ? undefined : JSON.parse(reply.result.value);
  };
  for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
  await sleep(500);
  const value = await evaluate(readFileSync(script, "utf8").trim().replace(/;$/, ""));
  if (picture) {
    const shot = await command(picture.endsWith(".pdf") ? "browsingContext.print"
      : "browsingContext.captureScreenshot", { context, ...(picture.endsWith(".pdf") && { background: true }) });
    writeFileSync(picture, Buffer.from(shot.data, "base64"));
  }
  console.log(JSON.stringify({ value, errors }));
  await send("browser.close");
  ws.close();
}

/** Protocole de débogage de Chromium (Edge, Chrome). */
async function inChromium() {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
  if (!existsSync(portFile)) throw new Error(`${browser} n'a pas démarré :\n${said}`);
  await sleep(400);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
  const pending = new Map(), errors = [];
  let id = 0;
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { const reply = pending.get(m.id); if (typeof reply === "function") reply(m); }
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
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url });
  for (let i = 0; i < 300 && !(await evaluate("!!window.GDApp")); i++) await sleep(100);
  await sleep(500);
  const value = await evaluate(readFileSync(script, "utf8"));
  if (picture) {
    const shot = picture.endsWith(".pdf") ? await send("Page.printToPDF", { printBackground: true,
      preferCSSPageSize: true }) : await send("Page.captureScreenshot");
    writeFileSync(picture, Buffer.from(shot.result.data, "base64"));
  }
  console.log(JSON.stringify({ value, errors }));
  ws.close();
}

try {
  await (firefox ? inFirefox() : inChromium());
} finally {
  child.kill();
  child.stderr.destroy();   // un processus fils du navigateur peut garder le tube ouvert
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* le navigateur garde parfois un verrou */ }
}
