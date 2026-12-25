// Browser check of the Normative Congruence & Protection Capacity Lab (FS-NVC-01).
// Usage: node nvc_check.mjs <chrome> <site_dir> <out_dir> [pages|en|sv|nav]
// Loads the built pages from file:// with all network blocked (the same transport as acr_check.mjs). Node 22+.
//
// The eight pages in both languages at 360, 390, 768 and 1440 px. Every tool: all presets by control and by deep link, chart and
// table parity, missing values, validation, exports, reset, keyboard, the Monte Carlo run and its Stop, back and refresh, dark
// theme, reduced motion, the way in from the Lab index, and that no page makes a network request.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";

const [chrome, siteDir, outDir, part] = process.argv.slice(2);
const on = (name) => !part || part === name; // optional fourth argument: pages, en, sv or nav, to run the parts side by side
if (!chrome || !siteDir || !outDir) { console.error("usage: node nvc_check.mjs <chrome> <site> <out>"); process.exit(2); }
const SUFFIX = { overview: "", moving_map: "-moving-map", capacity: "-capacity", commitment_action: "-commitment-action", boundary_cases: "-boundary-cases",
  case_observatory: "-case-observatory", methods: "-methods", simulation_bench: "-simulation-bench" };
const WIDTHS = [360, 390, 768, 1440];
const LABEL = { en: "SYNTHETIC DEMO", sv: "SYNTETISK DEMONSTRATION" };
const PREREG = { en: "NOT REGISTERED", sv: "INTE REGISTRERAD" };
const page = (key, lang) => `laboratory/normative-congruence-protection-capacity${SUFFIX[key]}${lang === "sv" ? "_sv" : ""}.html`;
const url = (p) => pathToFileURL(resolve(siteDir, p)).href;
mkdirSync(join(outDir, "screenshots"), { recursive: true });

const profile = mkdtempSync(join(tmpdir(), "fsri-nvc-"));
const args = ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
  "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update",
  "--disable-sync", "--disable-features=BackForwardCache", "--hide-scrollbars", "--force-color-profile=srgb", "--host-resolver-rules=MAP * ~NOTFOUND"];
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
const capture = `(() => { window.__out = []; FSRI_NVC_UI.download = (n, t, m) => window.__out.push({ name: n, text: t, type: m }); })()`;
const exported = () => evalJS("window.__out.splice(0)");
const n = (s) => Number(String(s).replace("−", "-").replace(",", ".").replace(/\s*%$/, ""));

// 1. Every page, both languages, four widths.
if (on("pages")) for (const key of Object.keys(SUFFIX)) for (const lang of ["en", "sv"]) for (const w of WIDTHS) {
  current = `${key}.${lang}@${w}`;
  if (!existsSync(resolve(siteDir, page(key, lang)))) { ok(false, "page missing"); continue; }
  await load(url(page(key, lang)), w);
  report.pages++;
  const m = await evalJS(`({ sw: document.documentElement.scrollWidth, iw: innerWidth, h1: document.querySelectorAll("h1").length,
    ids: [...document.querySelectorAll("main section")].slice(0, 2).map(s => s.id).join(), label: (document.querySelector(".nvc-banner") || {}).textContent || "",
    tags: document.querySelector(".nvc-tags").textContent, now: document.querySelectorAll('.nvc-subnav [aria-current="page"]').length,
    unlabelled: [...document.querySelectorAll(".nvc-tool input, .nvc-tool select")].filter(e => !e.labels || !e.labels.length).length,
    bad: /NaN|Infinity|undefined|\\{\\w+\\}/.test(document.querySelector("main").innerText),
    small: [...document.querySelectorAll(".nvc-chart > svg text")].filter(t => t.getBoundingClientRect().height < 9).length,
    charts: [...document.querySelectorAll(".nvc-chart > svg")].every(s => s.getAttribute("role") === "img" && s.querySelector("title").textContent && s.querySelector("desc").textContent),
    heads: [...document.querySelectorAll("main table")].every(t => t.querySelector("thead th[scope=col]") && [...t.querySelectorAll("tbody tr")].every(r => r.querySelector("th[scope=row]"))),
    dup: (() => { const a = [...document.querySelectorAll("[id]")].map(e => e.id); return a.length - new Set(a).size; })(),
    nojs: [...document.querySelectorAll(".ws-nojs")].every(e => e.hidden) })`);
  ok(m.sw <= m.iw, `horizontal overflow ${m.sw} > ${m.iw}`);
  ok(m.h1 === 1, `${m.h1} h1`); ok(m.ids === "about-module,practical-value", `first sections ${m.ids}`);
  ok(m.label.includes(LABEL[lang]) && m.tags.includes(PREREG[lang]), "label missing"); ok(m.now === 1, "current page not marked in the menu");
  ok(m.unlabelled === 0, "control without label"); ok(m.heads, "table without row or column headings");
  ok(!m.bad, "NaN, undefined or an unfilled placeholder in the text"); ok(m.charts, "chart without title or description");
  ok(m.small === 0, `${m.small} chart texts too small`); ok(m.dup === 0, "repeated id"); ok(m.nojs, "no-JavaScript note visible");
  if (w === 390 || w === 1440) await shot(`${key}_${lang}_${w}`, "main");
}

const pick = (box, i, v) => evalJS(`(() => { const e = document.querySelectorAll("${box} select")[${i}]; e.value = ${JSON.stringify(v)}; e.dispatchEvent(new Event("change", { bubbles: true })); return e.value; })()`);
const put = (box, i, v, kind = "input[type=range]") => evalJS(`(() => { const e = document.querySelectorAll("${box} ${kind}")[${i}]; e.value = ${JSON.stringify(String(v))}; e.dispatchEvent(new Event("input", { bubbles: true })); return e.value; })()`);
const tick = (box, i) => evalJS(`document.querySelectorAll("${box} input[type=checkbox]")[${i}].click()`);
// The export row is the last button row of a tool: reset, JSON, CSV.
const end = (box, i) => evalJS(`[...document.querySelectorAll("${box} > .nvc-buttons")].at(-1).querySelectorAll("button")[${i}].click()`);
const open = async (key, lang, q = "", w = 1440) => { await load(url(page(key, lang)) + q, w); await evalJS(capture); };
const both = async (box) => { await exported(); await end(box, 1); await end(box, 2); const o = await exported(); return { json: JSON.parse(o[0].text), csv: o[1].text, names: o.map((x) => x.name), types: o.map((x) => x.type) }; };
const key = async (k, code) => { for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key: k, code: k, windowsVirtualKeyCode: code }); };
const NA = { en: "not measured", sv: "inte mätt" };

for (const lang of ["en", "sv"].filter(on)) {
  // 2. Moving Map.
  const V = "#nvc-moving_map";
  const want = { S1: [2, 0, 1, 1, -1], S2: [0, 2, 0, 0, 2], S3: [1, 1, 1, 1, 0], S4: [0, 0, 0, 0, 0], S5: [2, 0, 1, null, -1] };
  for (const [name, delta] of Object.entries(want)) {
    current = `moving_map.${lang}?preset=${name}`;
    await open("moving_map", lang, `?preset=${name}`);
    ok(await evalJS(`document.querySelector("${V} select").value`) === name, "deep link did not select the preset");
    const t = (await rows("#nvc-map-out")).slice(0, 5);
    ok(t.every((r, i) => delta[i] === null ? r[3] === NA[lang] : n(r[3]) === delta[i]), `changes ${t.map((r) => r[3])}`);
    const g = await evalJS(`(() => { const s = document.querySelector("${V} .nvc-chart > svg"); return { m: [...s.querySelectorAll(".nvc-mark")].map(x => [x.dataset.layer, +x.dataset.y]), g: [...s.querySelectorAll("line.grid")].map(x => +x.getAttribute("y1")) }; })()`);
    const shown = g.m.map(([, y]) => 10 * (y - g.g[0]) / (g.g[5] - g.g[0])), table = t.slice(0, 4).flatMap((r) => [r[1], r[2]]).filter((x) => x !== NA[lang]).map(n);
    ok(shown.length === table.length && shown.every((v, i) => Math.abs(v - table[i]) < 0.01), `chart ${shown} and table ${table} differ`);
  }
  current = `moving_map.${lang}`;
  await open("moving_map", lang, "?preset=%3Cimg%3E");
  ok(await evalJS(`document.querySelector("${V} select").value`) === "S1", "an unknown preset must fall back to S1");
  for (const name of Object.keys(want)) { await pick(V, 0, name); ok(n((await rows("#nvc-map-out"))[0][3]) === want[name][0], `preset control ${name}`); }
  await pick(V, 0, "S4");
  for (let i = 0; i < 8; i++) { const old = await evalJS(`document.querySelectorAll("${V} input[type=range]")[${i}].value`); await put(V, i, 9.5); ok(n((await rows("#nvc-map-out"))[i % 4][i < 4 ? 1 : 2]) === 9.5, `slider ${i} has no effect`); await put(V, i, old); }
  await tick(V, 3);
  let t = await rows("#nvc-map-out");
  ok(t[3][1] === NA[lang] && t[3][3] === NA[lang], "a missing value must stay missing");
  let e = await both(V);
  ok(e.json.data.t0[3] === null && e.json.data.result.delta[3] === null && /\r\nB_demo,,6,\r\n/.test(e.csv), "missing value in the exports");
  ok(e.json.meta.data_category === "SYNTHETIC_ONLY" && e.json.meta.schema === "fsri-nvc-export/1" && e.json.meta.model_version && e.json.meta.label.startsWith("SYNTHETIC") && e.csv.includes("# data_category,SYNTHETIC_ONLY"), "export metadata");
  await end(V, 0);
  ok(await evalJS(`document.querySelector("${V} select").value`) === "S1" && n((await rows("#nvc-map-out"))[0][3]) === 2, "reset");
  await evalJS(`document.querySelector("${V} input[type=range]").focus()`); await key("ArrowRight", 39);
  ok(await evalJS("document.activeElement.value") === "4.5" && n((await rows("#nvc-map-out"))[0][1]) === 4.5, "arrow key does not move the slider");
  ok(await evalJS("getComputedStyle(document.activeElement).outlineStyle") === "solid", "no visible focus");

  // 3. Capacity.
  const C = "#nvc-capacity", cap = { A: "−20", B: "0", C: null, D: "−20", E: null };
  for (const [name, change] of Object.entries(cap)) {
    current = `capacity.${lang}?preset=${name}`;
    await open("capacity", lang, `?preset=${name}`);
    const s = await text("#nvc-cap-summary"), r = await rows("#nvc-cap-out");
    ok(await evalJS(`document.querySelector("${C} select").value`) === name, "deep link did not select the preset");
    ok(change === null ? !/[−+]\d/.test(s) : s.includes(change), `summary: ${s}`);
    ok([1, 2].every((c) => n(r[0][c]) === n(r[1][c]) + n(r[2][c]) + n(r[3][c])), "E is not X + N + M");
    const bars = await evalJS(`[...document.querySelectorAll("${C} .nvc-chart rect[data-part]")].map(x => [x.dataset.part, +x.dataset.share, +x.getAttribute("width")])`);
    const table = [1, 2].flatMap((c) => [1, 2, 3].map((i) => n(r[i][c]) / n(r[0][c]))).filter((x) => x > 0);
    ok(bars.length === table.length && bars.every((b, i) => Math.abs(b[1] - table[i]) < 1e-9), "bars and table differ");
    if (name === "E") ok(bars.length === 2 && (await evalJS(`document.querySelectorAll("${C} .nvc-empty").length`)) === 1, "E = 0 must give no bar and a stated reason");
  }
  current = `capacity.${lang}`;
  await open("capacity", lang);
  for (const name of Object.keys(cap)) await pick(C, 0, name);
  await pick(C, 0, "A");
  const steps = new Set(); for (let i = 0; i < await evalJS(`document.querySelectorAll("${C} select")[1].options.length`); i++) { await pick(C, 1, String(i)); steps.add((await text("#nvc-cap-summary")).split(".")[0]); }
  ok(steps.size === 3, "the step control has no effect");
  for (let i = 0; i < 8; i++) { await put(C, i, 33); ok(n((await rows("#nvc-cap-out"))[i % 4 + 1][i < 4 ? 1 : 2]) === 33, `slider ${i} has no effect`); }
  const before = await text("#nvc-cap-summary");
  await tick(C, 0); ok((await text("#nvc-cap-summary")) !== before, "definition control"); await tick(C, 0);
  await tick(C, 1); ok((await text("#nvc-cap-summary")) !== before, "case mix control"); await tick(C, 1);
  await tick(C, 2); t = await rows("#nvc-cap-out");
  ok(!/\d/.test(t[0][1]) && !/\d/.test(t[5][1]) && await evalJS(`document.querySelectorAll("${C} .nvc-chart").length`) === 0, "an unknown denominator must give no share and no bar"); await tick(C, 2);
  const share = JSON.stringify((await rows("#nvc-cap-out")).slice(5, 7));
  await put(C, 8, 300); await tick(C, 3);
  ok(JSON.stringify((await rows("#nvc-cap-out")).slice(5, 7)) === share && n((await rows("#nvc-inst-out"))[1][1]) === 300, "the institution's resources must not change the access measure");
  for (let i = 0; i < 4; i++) await put(C, i, 0);
  ok(!/NaN/.test(await text(C)), "zero entitled");
  e = await both(C);
  ok(e.json.data.t0.E === 0 && e.json.data.result_t0.status === "UNDEFINED_E0" && e.json.meta.same_definition === true && /\r\nC,,/.test(e.csv), "capacity export");
  await end(C, 0); ok(n((await rows("#nvc-cap-out"))[5][2]) === 60, "reset");

  // 4. Commitment and action.
  const X = "#nvc-commitment_action";
  current = `commitment_action.${lang}`;
  await open("commitment_action", lang);
  ok((await rows("#nvc-pairs")).length === 9, "nine example pairs expected");
  if (lang === "sv") ok(!/Actor|mandate\b|decision/.test(await text(X)), "English example text on the Swedish page");
  const F = `${X} select`, count = async () => (await rows("#nvc-pairs")).length;
  await pick(X, 0, "Actor P"); ok(await count() === 5, `actor filter: ${await count()}`); await pick(X, 0, "");
  for (const [m, k] of [["match", 5], ["no_match", 3], ["unknown", 1]]) { await pick(X, 1, m); ok(await count() === k, `match filter ${m}: ${await count()}`); } await pick(X, 1, "");
  await pick(X, 2, "contradicted"); ok(await count() === 2, "verdict filter"); await pick(X, 2, "not_applicable");
  ok(await count() === 0 && await evalJS(`document.querySelectorAll("#nvc-pairs .nvc-empty").length`) === 1, "an empty result must be stated");
  e = await both(X); ok(!/\r\nC1,/.test(e.csv), "the CSV must follow the filter"); await pick(X, 2, "");
  t = await rows("#nvc-tally"); ok(/33[.,]3/.test(t[0][1]) && n(t[3][1]) === 3 && n(t[5][1]) === 1, `tally ${t.map((r) => r[1])}`);
  await pick(X, 3, "4"); ok((await rows("#nvc-pair-detail")).length === 8, "pair detail");
  e = await both(X); const records = e.json;
  ok(records.schema === "fsri-nvc-records/1" && records.data_category === "SYNTHETIC_ONLY" && records.pairs.length === 9 && e.csv.trim().split("\r\n").filter((l) => /^C\d,/.test(l)).length === 9, "record export");
  // Own records: a commitment, an action and a pair, then a refused and an accepted import.
  const fillForm = (i, values) => evalJS(`(() => { const f = document.querySelectorAll("${X} form")[${i}]; f.closest("details").open = true; [...f.querySelectorAll("input")].forEach((x, k) => { x.value = ${JSON.stringify(values)}[k] ?? ""; }); f.requestSubmit(); return document.querySelector("#nvc-matrix-msg").textContent; })()`);
  await fillForm(0, ["Actor T", "topic", "group", "none", "national", "2030-01-01", "2031-01-01", "=1+1"]);
  await fillForm(1, ["Actor T", "topic", "group", "none", "national", "2032-01-01", "", "late"]);
  await evalJS(`(() => { const s = document.querySelectorAll("${X} form")[2].querySelectorAll("select"); s[0].value = "C6"; s[1].value = "H9"; s[2].value = "contradicted"; })()`);
  await fillForm(2, ["=cmd"]);
  t = await rows("#nvc-pairs"); ok(t.length === 10 && t[9][0].startsWith("C6") && !t[9][4].includes(lang === "sv" ? "motsagt" : "contradicted,"), "an action outside the period must block the verdict");
  e = await both(X); ok(e.csv.includes("'=cmd"), "formula text in the CSV is not neutralised");
  const load2 = (d) => evalJS(`FSRI_NVC_UI.loadRecords(${JSON.stringify(typeof d === "string" ? d : JSON.stringify(d))})`);
  ok(await load2("{") === false && await load2({ ...records, data_category: "REAL" }) === false && await load2({ ...records, person: "x" }) === false && await count() === 10, "a bad file must be refused and leave the records");
  ok(await load2({ ...records, pairs: records.pairs.slice(0, 2) }) === true && await count() === 2, "a valid file must load");
  await end(X, 0); ok(await count() === 9, "reset");
  ok(await evalJS(`document.querySelectorAll("${X} img, ${X} script").length`) === 0, "markup in the tool");

  // 5. Boundary cases: every preset and every control.
  const G = "#nvc-boundary_cases", kinds = new Set();
  for (const name of ["restrictive_ok", "generous_weakened", "analogy", "unknown"]) {
    current = `boundary_cases.${lang}?preset=${name}`;
    await open("boundary_cases", lang, `?preset=${name}`);
    const s = await text("#nvc-boundary-summary"); kinds.add(s);
    ok(await evalJS(`document.querySelector("${G} select").value`) === name, "deep link did not select the preset");
    const now = await evalJS(`document.querySelectorAll("${G} select")[1].value`);
    await pick(G, 1, now === "more_restrictive" ? "less_restrictive" : "more_restrictive");
    ok(await text("#nvc-boundary-summary") === s, "the policy direction changed the classification");
    e = await both(G); ok(e.json.data.result.alarm === false && e.json.data.result.demshift_signal === null && e.csv.includes("# alarm,false"), "no alarm may be exported");
  }
  ok(kinds.size === 4, "four classes expected");
  await open("boundary_cases", lang);
  const weak = () => evalJS(`document.querySelectorAll('${G} [data-class="DOCUMENTED_WEAKENED"]').length`);
  for (let i = 0; i < 4; i++) { await pick(G, 2 + 2 * i, "weakened"); ok(await weak() === 1, `procedure ${i}`); await pick(G, 3 + 2 * i, "0"); ok(await weak() === 0, "a weakness without an independent source counts"); await pick(G, 3 + 2 * i, "1"); await pick(G, 2 + 2 * i, "preserved"); }
  for (let i = 0; i < 4; i++) await pick(G, 2 + 2 * i, "unknown");
  const s1 = await text("#nvc-boundary-summary"); await tick(G, 0); ok(s1 !== await text("#nvc-boundary-summary"), "institutional act control");
  await end(G, 0); ok(kinds.has(await text("#nvc-boundary-summary")) && await evalJS(`document.querySelector("${G} select").value`) === "restrictive_ok", "reset");

  // 6. Source register.
  const O = "#nvc-case_observatory";
  current = `case_observatory.${lang}`;
  await open("case_observatory", lang);
  const seen = () => evalJS(`[...document.querySelectorAll(".nvc-source")].filter(x => !x.hidden && x.offsetHeight).length`), all = await seen();
  let sum = 0;
  for (const g of await evalJS(`[...document.querySelectorAll("${O} select")[0].options].map(o => o.value).filter(Boolean)`)) {
    await pick(O, 0, g); const k = await seen(); sum += k; e = await both(O);
    ok(k > 0 && e.json.data.length === k && e.csv.split("\r\n").filter((l) => /^NVC-S/.test(l)).length === k, `group ${g}: cards and export differ`);
  }
  ok(sum === all && all > 20, "the groups do not add up"); await end(O, 0); ok(await seen() === all, "reset");
  await pick(O, 1, "none"); ok(await seen() > 0 && await seen() < all, "reading level filter");
  ok(await evalJS(`[...document.querySelectorAll(".nvc-source p > a")].every(a => a.href.startsWith("https://") && a.rel.includes("noopener"))`), "source links");

  // 7. Self-check and dataset.
  const D = "#nvc-methods";
  current = `methods.${lang}`;
  await open("methods", lang);
  await click(D, 0);
  t = await rows("#nvc-check-out"); ok(t.length >= 6 && new Set(t.map((r) => r[1])).size === 1 && !/DIFFERENT|OLIKA|differ|skiljer/i.test(t[0][1]), "the browser model differs from the reference");
  for (const [k, cols] of [["h1", 10], ["h3", 8], ["h4", 8]]) {
    await pick(D, 0, k); e = await both(D);
    ok(e.json.meta.seed === 20261225 && e.json.meta.columns.length === cols && e.json.data.length > 100 && e.json.data[0].length === cols, `dataset ${k}`);
    ok(e.csv.trim().split("\r\n").filter((l) => !l.startsWith("#") && !l.startsWith('"#')).length === e.json.data.length + 1, `dataset ${k}: CSV rows`);
  }
  await put(D, 0, 5, "input[type=number]"); ok(JSON.stringify((await both(D)).json.data) !== JSON.stringify(e.json.data), "the seed has no effect");
  await put(D, 0, "", "input[type=number]"); await end(D, 1); ok((await exported()).length === 0 && await evalJS(`document.querySelectorAll("${D} .nvc-empty").length`) === 1, "a missing seed must be refused");

  // 8. Simulation bench: a real run, reproduction of a stored run, settings, validation, Stop.
  const B = "#nvc-simulation_bench";
  const done = async (ms = 25000) => { for (let i = 0; i < ms / 50; i++) { if (await evalJS(`document.querySelectorAll("#nvc-bench-out table").length`)) return true; await sleep(50); } return false; };
  current = `simulation_bench.${lang}`;
  await open("simulation_bench", lang);
  await end(B, 1); ok((await exported()).length === 0, "an export before the first run must be empty-handed");
  const names = [];
  for (const f of ["h1", "h3", "h4"]) { await pick(B, 0, f); names.push(...await evalJS(`[...document.querySelectorAll("${B} select")[1].options].map(o => o.value)`)); }
  ok(names.length === 23, `${names.length} scenarios`);
  for (const [f, s] of [["h1", "h1_common_cause"], ["h3", "h3_missing_mnar"], ["h4", "h4_effect"]]) {
    await pick(B, 0, f); await pick(B, 1, s); await pick(B, 2, "20"); await click(B, 0);
    ok(await done(), `${s}: no result`);
    ok(/20/.test(await text("#nvc-stored")) && !/differ|skiljer/i.test(await text("#nvc-stored")), `${s}: ${await text("#nvc-stored")}`);
    e = await both(B); t = await rows("#nvc-bench-out");
    ok(t.some((r) => Math.abs(n(r[1]) - e.json.data.measures.estimate.mean) < 6e-4) && e.json.meta.run_schema === "fsri-nvc-run/1" && e.json.meta.replications === 20 && e.json.meta.settings_changed === false && e.csv.includes("estimate,20,"), `${s}: table and export differ`);
    const bars = await evalJS(`[...document.querySelectorAll("#nvc-bench-out rect[data-n]")].reduce((a, r) => a + +r.dataset.n, 0)`); ok(bars === 20, `histogram holds ${bars} runs`);
  }
  ok((await rows("#nvc-bench-history")).length === 3, "history");
  await pick(B, 0, "h1"); await put(B, 1, 0.33, "input[type=number]");
  ok(await evalJS(`document.querySelectorAll("#nvc-bench-out *").length`) === 0, "a changed setting must clear the old result");
  await click(B, 0); await done(); e = await both(B); ok(e.json.meta.parameters.beta === 0.33 && e.json.meta.settings_changed === true && await text("#nvc-stored") === "", "own settings in the export");
  await put(B, 1, 99, "input[type=number]"); await click(B, 0); await sleep(150);
  ok(await evalJS(`document.querySelectorAll("#nvc-bench-out table").length`) === 0 && (await text("#nvc-bench-line")).length > 5, "a value out of range must be refused, not clamped");
  ok(await evalJS(`document.querySelectorAll("${B} input[type=number]")[1].value`) === "99", "the refused value was changed silently");
  await end(B, 0); await pick(B, 2, "1000"); await click(B, 0); await sleep(200);
  ok(await evalJS(`document.querySelectorAll("${B} button")[1].disabled`) === false, "Stop is not available during a run");
  const lag = await evalJS(`new Promise(r => { const t = performance.now(); setTimeout(() => r(performance.now() - t), 0); })`); ok(lag < 250, `the page was blocked for ${lag} ms`);
  await click(B, 1); await sleep(150);
  ok(/\d/.test(await text("#nvc-bench-line")) && await evalJS(`document.querySelectorAll("#nvc-bench-out table").length`) === 0 && await evalJS(`document.querySelectorAll("${B} button")[0].disabled`) === false, "Stop");
  if (lang === "en") { const t0 = Date.now(); await click(B, 0); ok(await done() && /1000/.test(await text("#nvc-stored")) && !/differ/i.test(await text("#nvc-stored")), `1000 runs: ${await text("#nvc-stored")}`); report.ms_1000_runs = Date.now() - t0; await shot("bench_run_en_1440", "#tool"); }
}

// 9. The way in: Lab index, card, menu, preset link, back and refresh.
const nav = async (expr) => { const done = new Promise((r) => { const l = (m) => { if (m.method === "Page.loadEventFired") { listeners.splice(listeners.indexOf(l), 1); r(); } }; listeners.push(l); }); await evalJS(expr); await Promise.race([done, sleep(8000)]); await sleep(250); };
if (on("nav")) for (const lang of ["en", "sv"]) {
  current = `navigation.${lang}`;
  await send("Page.resetNavigationHistory"); // Chrome keeps 50 entries and drops those without a user gesture first
  await load(url(`laboratory/index${lang === "sv" ? "_sv" : ""}.html`), 390);
  await shot(`catalogue_${lang}_390`, "#nvc-card");
  await nav(`document.querySelector("#fsri-lab-capacityshift #nvc-card a").click()`);
  ok((await evalJS("location.href")).endsWith(page("overview", lang)), "the card does not open the lab");
  await nav(`document.querySelectorAll(".nvc-subnav a")[2].click()`);
  await nav(`[...document.querySelectorAll('main a[href*="preset=D"]')][0].click()`);
  const at = async () => [await evalJS("location.href"), await evalJS(`document.querySelector("#nvc-capacity select").value`)];
  ok((await at())[1] === "D", "preset link"); await nav("location.reload()"); ok((await at())[1] === "D", "refresh loses the preset");
  await nav("history.back()"); ok(!(await at())[0].includes("preset"), "back"); await nav("history.back()"); ok((await evalJS("location.href")).endsWith(page("overview", lang)), `back to the overview: ${await evalJS("location.href")}`);
  await nav(`document.querySelector('a[hreflang], a[lang]').click()`); ok((await evalJS("location.href")).endsWith(page("overview", lang === "sv" ? "en" : "sv")), `language switch: ${await evalJS("location.href")}`);
}

// 10. Dark theme and reduced motion: the same drawing, other colours, nothing moves.
current = "dark";
await load(url(page("moving_map", "en")), 1440);
const probe = `(() => { const p = document.querySelector("#nvc-moving_map path.l1"); return { d: p.getAttribute("d"), c: getComputedStyle(p).stroke }; })()`;
const light = await evalJS(probe); await scheme("dark"); await sleep(150);
const dark = await evalJS(probe);
ok(light.d === dark.d && light.c !== dark.c, "dark theme"); await shot("moving_map_en_dark", "main");
await load(url(page("capacity", "sv")) + "?preset=D", 390); await shot("capacity_sv_390_dark", "#tool"); await scheme("light");
await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
await load(url(page("simulation_bench", "en")), 1440);
ok(await evalJS(`document.getAnimations().length === 0`), "animation with reduced motion");
report.requests = requests;
current = "all"; ok(requests.length === 0, `network requests: ${requests.slice(0, 3)}`); ok(errors.length === 0, `console errors: ${JSON.stringify(errors.slice(0, 3))}`);
writeFileSync(join(outDir, "report.json"), JSON.stringify(report, null, 1));
console.log(`pages ${report.pages}  checks ${report.checks}  failures ${report.failures.length}`);
report.failures.slice(0, 40).forEach((f) => console.log("FAIL " + f));
ws.close(); proc.kill();
await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch {}
process.exit(report.failures.length ? 1 : 0);
