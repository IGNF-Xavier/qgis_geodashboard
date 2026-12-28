// Prototype P1 : mesure les exports en file:// avec Edge ou Chrome sans fenêtre.
// node --experimental-websocket bench.mjs NAVIGATEUR.exe DOSSIER_EXPORTS [essais]
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [browser, folder, runsArg = "3"] = process.argv.slice(2);
const exportsList = JSON.parse(readFileSync(join(folder, "exports.json"), "utf8"));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function session(url, screenshot) {
  const profile = mkdtempSync(join(tmpdir(), "p1-"));
  const child = spawn(browser, [
    "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--window-size=1366,768", "--enable-precise-memory-info", "about:blank",
  ], { stdio: "ignore" });
  try {
    const portFile = join(profile, "DevToolsActivePort");
    for (let i = 0; i < 200 && !existsSync(portFile); i++) await sleep(100);
    await sleep(300);
    const port = readFileSync(portFile, "utf8").split("\n")[0];
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
    await new Promise((ok, ko) => { ws.onopen = ok; ws.onerror = ko; });
    const pending = new Map();
    const problems = { remote: [], errors: [] };
    let id = 0;
    ws.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      if (message.id) { const reply = pending.get(message.id); if (typeof reply === "function") reply(message); };
      if (message.method === "Network.requestWillBeSent"
          && !/^(file|data|blob|about):/.test(message.params.request.url)) {
        problems.remote.push(message.params.request.url);
      }
      if (message.method === "Runtime.exceptionThrown") {
        problems.errors.push(message.params.exceptionDetails.text);
      }
    };
    const send = (method, params = {}) => new Promise((ok, ko) => {
      const call = ++id;
      const timer = setTimeout(() => ko(new Error(`délai dépassé : ${method}`)), 180000);
      pending.set(call, (m) => { clearTimeout(timer); ok(m.result); });
      ws.send(JSON.stringify({ id: call, method, params }));
    });
    const evaluate = async (expression) => (await send("Runtime.evaluate",
      { expression, awaitPromise: true, returnByValue: true })).result.value;

    await send("Network.enable");
    await send("Runtime.enable");
    await send("Page.enable");
    await send("Page.navigate", { url });
    let ready;
    for (let i = 0; i < 900 && !ready; i++) {
      await sleep(200);
      ready = await evaluate("location.protocol === 'file:' && window.readyAt || 0");
    }
    if (!ready) throw new Error(`page jamais prête : ${problems.errors.join(" ; ")}`);
    if (screenshot) {
      const shot = await send("Page.captureScreenshot");
      writeFileSync(screenshot, Buffer.from(shot.data, "base64"));
    }
    const gpu = await evaluate(`(() => { const g = document.createElement('canvas').getContext('webgl');
      const e = g && g.getExtension('WEBGL_debug_renderer_info');
      return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'inconnu'; })()`);
    const result = await evaluate("window.bench()");
    ws.close();
    return { ready_ms: ready, ...result, gpu, ...problems };
  } finally {
    child.kill();
    await sleep(800);
    try { rmSync(profile, { recursive: true, force: true }); } catch { /* verrou Windows */ }
  }
}

const median = (v) => v.slice().sort((a, b) => a - b)[v.length >> 1];
const rows = [];
for (const item of exportsList) {
  const name = `${item.variant}_${item.features}`;
  const url = pathToFileURL(resolve(folder, name, "index.html")).href;
  const runs = [];
  try {
    for (let r = 0; r < Number(runsArg); r++) {
      runs.push(await session(url, r === 0 ? join(folder, `${name}.png`) : null));
    }
    const row = { ...item };
    for (const key of ["ready_ms", "filter_ms", "reset_ms", "zoom_ms", "click_ms", "heap_mb"]) {
      row[key] = Math.round(median(runs.map((x) => x[key])));
    }
    row.click_hit = runs.every((x) => x.click_hit);
    row.remote_requests = runs.flatMap((x) => x.remote).length;
    row.errors = runs.flatMap((x) => x.errors).length;
    row.gpu = runs[0].gpu;
    rows.push(row);
  } catch (error) {
    rows.push({ ...item, failure: String(error.message) });
  }
  console.log(JSON.stringify(rows.at(-1)));
  writeFileSync(join(folder, "results.json"), JSON.stringify(rows, null, 1));
}
process.exit(0);
