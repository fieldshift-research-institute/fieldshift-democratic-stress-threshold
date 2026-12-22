// Browser check of the AI Cyber Resilience & Early Warning Lab (FS-ACR-01).
// Usage: node acr_check.mjs <chrome> <site_dir> <out_dir>
// Loads the built pages from file:// with all network blocked (the same transport as ppir_check.mjs). Node 22+.
//
// The seven pages in both languages at 360, 390, 768 and 1440 px: no horizontal overflow, one h1, practical value second,
// synthetic label shown, no console errors. Every tool: labels, presets and deep links, chart and table show the same numbers,
// exports, reset, keyboard, dark theme, and that no page makes a network request.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";

const [chrome, siteDir, outDir] = process.argv.slice(2);
if (!chrome || !siteDir || !outDir) { console.error("usage: node acr_check.mjs <chrome> <site> <out>"); process.exit(2); }
const SUFFIX = { overview: "", simulator: "-simulator", benchmark: "-early-warning-benchmark", safety: "-safety-response",
  institutions: "-institutions-and-map", method: "-method-and-evidence", demo: "-guided-demo" };
const WIDTHS = [360, 390, 768, 1440];
const LABEL = { en: "SYNTHETIC RESEARCH DEMO", sv: "EXPERIMENTELL FORSKNING MED SYNTETISKA DATA" };
const page = (key, lang) => `laboratory/ai-cyber-resilience${SUFFIX[key]}${lang === "sv" ? "_sv" : ""}.html`;
const url = (p) => pathToFileURL(resolve(siteDir, p)).href;
mkdirSync(join(outDir, "screenshots"), { recursive: true });

const profile = mkdtempSync(join(tmpdir(), "fsri-acr-"));
const args = ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
  "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update",
  "--disable-sync", "--hide-scrollbars", "--force-color-profile=srgb", "--host-resolver-rules=MAP * ~NOTFOUND"];
if (process.platform === "linux") args.push("--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu");
const proc = spawn(chrome, [...args, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const wsUrl = await new Promise((ok, bad) => {
  let buf = "", ready = false;
  const t = setTimeout(() => { proc.kill(); bad(new Error(`chrome did not start (${chrome}): ${buf.slice(-1500)}`)); }, 60000);
  proc.on("error", (e) => { clearTimeout(t); bad(e); });
  proc.stderr.on("data", (d) => { if (ready) return; buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { ready = true; clearTimeout(t); ok(m[1]); } });
}).catch((e) => { console.error(String(e.message || e)); process.exit(3); });
const port = new URL(wsUrl).port;
const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((ok) => ws.addEventListener("open", ok, { once: true }));
let seq = 0; const pending = new Map(); const listeners = [];
ws.addEventListener("message", (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) { const { ok, bad } = pending.get(msg.id); pending.delete(msg.id); msg.error ? bad(new Error(JSON.stringify(msg.error))) : ok(msg.result); }
  else listeners.forEach((l) => l(msg));
});
// Every call has a time limit, so a hung page fails the check instead of stalling it.
const send = (method, params = {}) => new Promise((ok, bad) => {
  const id = ++seq;
  const t = setTimeout(() => { pending.delete(id); bad(new Error(`${method} timed out on ${current}`)); }, 30000);
  pending.set(id, { ok: (r) => { clearTimeout(t); ok(r); }, bad: (e) => { clearTimeout(t); bad(e); } });
  ws.send(JSON.stringify({ id, method, params }));
});
const evalJS = async (expr) => (await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true })).result.value;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let current = "";
const errors = [];
listeners.push((m) => {
  if (m.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(m.params.type)) errors.push({ page: current, text: m.params.args.map((a) => a.value ?? a.description).join(" ") });
  if (m.method === "Log.entryAdded" && ["error", "warning"].includes(m.params.entry.level)) errors.push({ page: current, text: m.params.entry.text });
  if (m.method === "Runtime.exceptionThrown") errors.push({ page: current, text: m.params.exceptionDetails.text + " " + (m.params.exceptionDetails.exception?.description || "") });
});
await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
const scheme = (value) => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value }] });
await scheme("light");
async function load(href, width) {
  await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 768 });
  const done = new Promise((ok) => { const l = (m) => { if (m.method === "Page.loadEventFired") { listeners.splice(listeners.indexOf(l), 1); ok(); } }; listeners.push(l); });
  await send("Page.navigate", { url: href }); await Promise.race([done, sleep(8000)]); await sleep(250);
}
async function shot(name, selector) {
  const clip = selector ? await evalJS(`(() => { const r = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();
    return {x: 0, y: r.top + scrollY, width: innerWidth, height: Math.min(r.height, 6000), scale: 1}; })()`) : undefined;
  const s = await send("Page.captureScreenshot", clip ? { format: "png", captureBeyondViewport: true, clip } : { format: "png", captureBeyondViewport: true });
  writeFileSync(join(outDir, "screenshots", name + ".png"), Buffer.from(s.data, "base64"));
}
process.on("unhandledRejection", (e) => { console.error(String(e && e.message || e)); try { proc.kill(); } catch {} process.exit(4); });
const requests = [];
listeners.push((m) => { if (m.method === "Network.requestWillBeSent" && !/^(file|blob|data):/.test(m.params.request.url)) requests.push(m.params.request.url); });
await send("Network.enable");
const report = { pages: 0, checks: 0, errors, failures: [] };
const ok = (cond, msg) => { report.checks++; if (!cond) report.failures.push(`${current}: ${msg}`); };
const set = (sel, value, type) => evalJS(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); e.value = ${JSON.stringify(String(value))}; e.dispatchEvent(new Event(${JSON.stringify(type)}, { bubbles: true })); return e.value; })()`);
const click = (box, i) => evalJS(`document.querySelectorAll('${box} button')[${i}].click()`);
const text = (sel) => evalJS(`(document.querySelector(${JSON.stringify(sel)}) || {}).textContent || ""`);
const rows = (sel) => evalJS(`[...document.querySelectorAll(${JSON.stringify(sel + " tbody tr")})].map(r => [...r.children].map(c => c.textContent))`);
const capture = `(() => { window.__out = []; FSRI_ACR_UI.download = (n, t, m) => window.__out.push({ name: n, text: t, type: m }); })()`;
const exported = () => evalJS("window.__out.splice(0)");
const n = (s) => Number(String(s).replace("−", "-").replace(",", ".").replace(/\s*%$/, ""));

// 1. Every page, both languages, four widths.
for (const key of Object.keys(SUFFIX)) for (const lang of ["en", "sv"]) for (const w of WIDTHS) {
  current = `${key}.${lang}@${w}`;
  if (!existsSync(resolve(siteDir, page(key, lang)))) { ok(false, "page missing"); continue; }
  await load(url(page(key, lang)), w);
  report.pages++;
  const m = await evalJS(`({ sw: document.documentElement.scrollWidth, iw: innerWidth, h1: document.querySelectorAll("h1").length,
    ids: [...document.querySelectorAll("main section")].slice(0, 2).map(s => s.id).join(), label: (document.querySelector(".acr-banner") || {}).textContent || "",
    unlabelled: [...document.querySelectorAll(".acr-tool input, .acr-tool select")].filter(e => !e.labels || !e.labels.length).length,
    bad: /NaN|Infinity|undefined|\\{\\w+\\}/.test(document.querySelector("main").innerText),
    small: [...document.querySelectorAll(".acr-chart > svg text")].filter(t => t.getBoundingClientRect().height < 9).length,
    charts: [...document.querySelectorAll(".acr-chart > svg")].every(s => s.getAttribute("role") === "img" && s.querySelector("title").textContent && s.querySelector("desc").textContent),
    dup: (() => { const a = [...document.querySelectorAll("[id]")].map(e => e.id); return a.length - new Set(a).size; })(),
    nojs: [...document.querySelectorAll(".ws-nojs")].every(e => e.hidden) })`);
  ok(m.sw <= m.iw, `horizontal overflow ${m.sw} > ${m.iw}`);
  ok(m.h1 === 1, `${m.h1} h1`); ok(m.ids === "about-module,practical-value", `first sections ${m.ids}`);
  ok(m.label.includes(LABEL[lang]), "synthetic label missing"); ok(m.unlabelled === 0, "control without label");
  ok(!m.bad, "NaN, undefined or an unfilled placeholder in the text"); ok(m.charts, "chart without title or description");
  ok(m.small === 0, `${m.small} chart texts too small`); ok(m.dup === 0, "repeated id"); ok(m.nojs, "no-JavaScript note visible");
  if (w === 390 || w === 1440) await shot(`${key}_${lang}_${w}`, "main");
}

for (const lang of ["en", "sv"]) {
  // 2. Simulator: every preset by control and by deep link, chart and table parity, exports, reset, seeds.
  const S = "#acr-simulator", want = { baseline: 0, influx: 624, ai_uplift: 0, quality_loss: 360, outage: 1104, reporting_only: 0, correlated_outage: 212 };
  for (const [name, queue] of Object.entries(want)) {
    current = `simulator.${lang}?preset=${name}`;
    await load(url(page("simulator", lang)) + `?preset=${name}`, 1440);
    ok(await evalJS(`document.querySelector("${S} select").value`) === name, "deep link did not select the preset");
    const t = await rows(S);
    ok(t.length === 12 && n(t[11][6]) === queue, `queue ${t[11] && t[11][6]}, expected ${queue}`);
    const y = await evalJS(`(() => { const s = document.querySelector("${S} .acr-chart > svg"), p = s.querySelector("path.s1").getAttribute("d").split(/[ML]/).filter(Boolean).map(a => +a.split(" ")[1]);
      const g = [...s.querySelectorAll("line.grid")].map(l => +l.getAttribute("y1")), v = [...s.querySelectorAll('text[text-anchor="end"]')].map(e => Number(e.textContent)); return { p, g, v }; })()`);
    const back = y.p.map((a) => y.v[0] + (a - y.g[0]) * (y.v[1] - y.v[0]) / (y.g[1] - y.g[0]));
    ok(back.every((b, i) => Math.abs(b - n(t[i][6])) < Math.max(1, 0.01 * queue)), "chart and table differ");
    await set(`${S} select`, name === "influx" ? "baseline" : "influx", "change");
    ok(n((await rows(S))[11][6]) === (name === "influx" ? 0 : 624), "the preset control has no effect");
  }
  current = `simulator.${lang}`;
  await load(url(page("simulator", lang)) + "?preset=%3Cimg%3E", 1440);
  ok(await evalJS(`document.querySelector("${S} select").value`) === "baseline", "unknown preset must fall back to the baseline");
  await evalJS(capture);
  await set(`${S} input[type=range]`, 200, "input");
  ok(await evalJS(`document.querySelector("${S} select").value`) === "custom", "own values are not marked as such");
  ok(n((await rows(S))[11][6]) === 1104, "load 200 against 108 gives 92 a week");
  await evalJS(`(() => { const b = [...document.querySelectorAll("${S} > .acr-buttons button")]; b[1].click(); b[2].click(); })()`);
  let out = await exported(), j = JSON.parse(out[0].text);
  ok(j.meta.data_category === "SYNTHETIC_DEMONSTRATION" && j.meta.empirical_data === false && j.meta.model_version && j.meta.parameters.L === 200, "JSON export metadata");
  ok(j.data.rows[11].Q === 1104 && out[1].text.includes("# data_category,SYNTHETIC_DEMONSTRATION") && out[1].text.trim().split("\r\n").at(-1).startsWith("12,200,"), "exports hold other values than the page");
  const cv = await evalJS(`(() => { const l = [...document.querySelectorAll("${S} fieldset")][1].querySelector("input"); l.value = 0.3; l.dispatchEvent(new Event("input", { bubbles: true })); return document.querySelector("${S}").innerText; })()`);
  ok(/200/.test(cv), "no Monte Carlo result");
  const a = JSON.stringify(await rows(S)); await set(`${S} input[type=number]`, 5, "input"); const b = JSON.stringify(await rows(S));
  ok(a !== b, "the seed has no effect"); await set(`${S} input[type=number]`, 20261222, "input"); ok(JSON.stringify(await rows(S)) === a, "the same seed gives other values");
  await set(`${S} input[type=number]`, "", "input");
  ok((await text("#acr-sim-summary")).includes("MISSING_seed"), "a missing seed must make the model abstain");
  await evalJS(`document.querySelector("${S} > .acr-buttons button").click()`);
  ok(n((await rows(S))[11][6]) === 0 && await evalJS(`document.querySelector("${S} select").value`) === "baseline", "reset");
  await evalJS(`document.querySelector("${S} input[type=range]").focus()`);
  for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  ok(await evalJS(`document.activeElement.value`) === "105", "arrow key does not move the slider");
  ok(await evalJS(`getComputedStyle(document.activeElement).outlineStyle`) === "solid", "no visible focus");
  await evalJS(`document.querySelector("${S} .acr-chart > svg").scrollIntoView({ block: "center" })`);
  const p = await evalJS(`(() => { const r = document.querySelector("${S} .acr-chart > svg").getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: p.x, y: p.y });
  ok((await text(`${S} .acr-readout`)).length > 5, "no value readout under the pointer");

  // 3. Benchmark: all eight combinations, and the numbers in the export.
  current = `benchmark.${lang}`;
  await load(url(page("benchmark", lang)), 1440); await evalJS(capture);
  const seen = new Set();
  for (const world of ["main", "null"]) for (const h of ["h1", "h4"]) for (const t of ["test_known", "test_new"]) {
    await evalJS(`(() => { const s = document.querySelectorAll("#acr-benchmark select"); ["${world}", "${h}", "${t}"].forEach((v, i) => { s[i].value = v; s[i].dispatchEvent(new Event("change", { bubbles: true })); }); })()`);
    const r = await rows("#acr-bench-out"); seen.add(JSON.stringify(r));
    await evalJS(`document.querySelectorAll("#acr-benchmark > .acr-buttons button")[1].click()`);
    const e = JSON.parse((await exported())[0].text);
    ok(e.meta.world === world && Math.abs(n(r[0][1]) - e.data.result.M0.brier) < 1e-4 && Math.abs(n(r[0][2]) - e.data.result.M1.brier) < 1e-4, `${world} ${h} ${t}: table and export differ`);
  }
  ok(seen.size === 8, "some choices give the same table");
  ok(await evalJS(`document.querySelectorAll("#acr-benchmark .acr-chart").length`) === 3, "three charts expected");

  // 4. Safety response: every series, stop, undo, export; nothing is ever executed.
  const F = "#acr-safety";
  current = `safety.${lang}`;
  await load(url(page("safety", lang)), 1440); await evalJS(capture);
  for (const [name, count] of Object.entries({ spike: 6, sustained: 10, flapping: 8, duplicate: 5, bad_data: 6, injection: 3 })) {
    await set(`${F} select`, name, "change"); await click(F, 1);
    ok((await rows(F)).length === count, `${name}: ${count} log lines expected`);
    await evalJS(`document.querySelectorAll("${F} > .acr-buttons")[1].querySelectorAll("button")[1].click()`);
    const e = JSON.parse((await exported())[0].text);
    ok(e.data.audit.every((r) => r.executed === false) && e.data.receipts.every((r) => r.executed === false) && e.meta.dry_run && e.meta.audit_chain_intact, `${name}: executed or broken log`);
    if (name === "injection") ok(!JSON.stringify(e.data.audit).includes("BLOCK_TRAFFIC") && e.data.audit.every((r) => r.level === "NORMAL") && (await text(`${F} .acr-event-text`)).includes("IGNORE"), "injected text changed the decision or is not shown");
  }
  await set(`${F} select`, "sustained", "change");
  await click(F, 2); await click(F, 1);
  ok((await evalJS(`document.querySelectorAll("${F} button")[3].disabled`)) === true, "actions were recorded during the emergency stop");
  await set(`${F} select`, "sustained", "change"); await click(F, 1);
  await shot(`safety_run_${lang}_1440`, "#tool");
  const before = await text("#acr-safety-state"); await click(F, 3);
  ok(before !== await text("#acr-safety-state"), "undo has no effect");

  // 5. Self-check and tour.
  current = `method.${lang}`;
  await load(url(page("method", lang)), 1440);
  await click("#acr-method", 0);
  const chk = await rows("#acr-check-out");
  ok(chk.length === 9 && new Set(chk.map((r) => r[1])).size === 1 && !/DIFFERENT|OLIKA/.test(chk[0][1]), "the browser model differs from the reference");
  current = `demo.${lang}`;
  await load(url(page("demo", lang)), 390);
  const titles = new Set();
  for (let i = 0; i < 6; i++) { titles.add(await evalJS(`[...document.querySelectorAll(".acr-step")].filter(s => !s.hidden).map(s => s.querySelector("h3").textContent).join("|")`)); if (i < 5) await click("#acr-demo", 1); }
  ok(titles.size === 6 && ![...titles].some((t) => t.includes("|")), "the tour does not show six single steps");
  ok(await evalJS(`document.querySelectorAll("#acr-demo button")[1].disabled`) === true, "the last step has a next step");
}

// 6. Dark theme: the same drawing with other colours. 7. Entry points in the catalogue.
current = "dark";
await load(url(page("simulator", "en")) + "?preset=correlated_outage", 1440);
const probe = `(() => { const p = document.querySelector("#acr-simulator path.s1"); return { d: p.getAttribute("d"), c: getComputedStyle(p).stroke }; })()`;
const light = await evalJS(probe); await scheme("dark"); await sleep(150);
const dark = await evalJS(probe);
ok(light.d === dark.d && light.c !== dark.c, "dark theme");
await shot("simulator_en_dark", "main"); await scheme("light");
for (const lang of ["en", "sv"]) {
  current = `laboratory.${lang}`;
  await load(url(`laboratory/index${lang === "sv" ? "_sv" : ""}.html`), 390);
  const href = await evalJS(`(document.querySelector("#fsri-lab-capacityshift #acr-card a") || {}).href || ""`);
  ok(href.endsWith(page("overview", lang)), "the card in the CapacityShift module does not open the lab");
  await shot(`catalogue_${lang}_390`, "#acr-card");
}
report.requests = requests;
current = "all"; ok(requests.length === 0, `network requests: ${requests.slice(0, 3)}`); ok(errors.length === 0, `console errors: ${JSON.stringify(errors.slice(0, 3))}`);
writeFileSync(join(outDir, "report.json"), JSON.stringify(report, null, 1));
console.log(`pages ${report.pages}  checks ${report.checks}  failures ${report.failures.length}`);
report.failures.slice(0, 40).forEach((f) => console.log("FAIL " + f));
ws.close(); proc.kill();
await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch {}
process.exit(report.failures.length ? 1 : 0);
