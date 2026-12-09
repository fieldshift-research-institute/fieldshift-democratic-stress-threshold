// Browser check of the Political Power, Institutional Resilience & Conflict Dynamics entrance (FSRI-B39, preview only).
// Usage: node ppir_check.mjs <chrome> <site_dir> <out_dir>
// Loads the built preview pages from file:// with all network blocked, as lab_tool_check.mjs does. Node 22+.
//
// For the eight pages in both languages at 320, 375, 768 and 1440 px: no horizontal overflow outside tables, one h1,
// practical value as the second section, the synthetic label shown, no console errors. For the four simulators: the
// tool is shown and the no-JavaScript note hidden, every control has a label, results contain no NaN or Infinity,
// tables are filled, a parameter change changes the result, reset restores it, exports keep the model version, data
// category, label and empirical_data false, MISSING and UNKNOWN cells are shown as such, Swedish uses decimal commas,
// the keyboard moves a slider with a visible focus outline, and the dark theme keeps the same drawing.
// Screenshots go to <out_dir>/screenshots for human review (before and after: compare with a build of main).
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";

const [chrome, siteDir, outDir] = process.argv.slice(2);
if (!chrome || !siteDir || !outDir) { console.error("usage: node ppir_check.mjs <chrome> <site> <out>"); process.exit(2); }
const SLUG = "laboratory/political-power-institutional-resilience";
const SUFFIX = { overview: "", mandate: "-mandate-vs-power", recovery: "-democratic-recovery", conflict: "-conflict-feedback",
  moving_map: "-moving-map-explorer", contribution: "-contribution-and-next-steps", development: "-model-development", glossary: "-glossary", evidence: "-evidence-validation", methodology: "-research-methodology", roadmap: "-research-roadmap" };
const TOOLS = { mandate: { box: "mp-tool", result: "mp-result", table: "mp-table", slider: "mp-w0", prefix: "mp" },
  riksdag: { page: "mandate", official: true, box: "rd-tool", result: "rd-result", table: "rd-table", slider: "rd-w0", prefix: "rd" },
  riksdag_2022: { page: "mandate", official: true, box: "rd22-tool", result: "rd22-result", table: "rd22-table", slider: "rd22-w0", prefix: "rd22" },
  government: { page: "mandate", official: true, survey: true, box: "gv-tool", result: "gv-result", table: "gv-table", slider: "gv-support-weight", prefix: "gv" },
  recovery: { box: "rc-tool", result: "rc-result", table: "rc-table", slider: "rc-impl", prefix: "rc" },
  conflict: { box: "cs-tool", result: "cs-result", table: "cs-table", slider: "cs-b", prefix: "cs" },
  moving_map: { box: "mm-tool", result: "mm-coverage", table: "mm-table", slider: null, select: "mm-layer", prefix: "mm" } };
const WIDTHS = [320, 375, 768, 1440];
const LABEL = { en: "Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors." };
const page = (key, lang) => `${SLUG}${SUFFIX[key]}${lang === "sv" ? "_sv" : ""}.html`;
const url = (p) => pathToFileURL(resolve(siteDir, p)).href;
mkdirSync(join(outDir, "screenshots"), { recursive: true });

const profile = mkdtempSync(join(tmpdir(), "fsri-ppir-"));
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
// Capture downloads instead of writing files: the export text goes through FSRIPPIR.download.
const captureExports = `(() => { window.__exports = []; const U = window.FSRIPPIR; U.download = (n, m, t) => window.__exports.push({ name: n, mime: m, text: t }); return true; })()`;

process.on("unhandledRejection", (e) => { console.error(String(e && e.message || e)); try { proc.kill(); } catch {} process.exit(4); });
const report = { pages: {}, tools: {}, keyboard: null, dark: null, errors, failures: [] };
const fail = (m) => report.failures.push(m);

// 1. Every page, both languages, four widths.
for (const key of Object.keys(SUFFIX)) for (const lang of ["en", "sv"]) for (const w of WIDTHS) {
  current = `${key}.${lang}@${w}`;
  const p = page(key, lang);
  if (!existsSync(resolve(siteDir, p))) { fail(`${current}: ${p} missing`); continue; }
  await load(url(p), w);
  const m = await evalJS(`({ sw: document.documentElement.scrollWidth, iw: innerWidth, h1: document.querySelectorAll('h1').length,
    sections: [...document.querySelectorAll('main section')].slice(0, 2).map(s => s.id),
    notice: (document.querySelector('.ppir-notice') || {}).textContent || '',
    wide: [...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 1 && !e.closest('.table-wrap') && !e.closest('.ppir-formula'); }).slice(0, 5).map(e => e.tagName + '#' + e.id + '.' + e.className) })`);
  report.pages[current] = m;
  if (m.sw > m.iw) fail(`${current}: horizontal overflow ${m.sw} > ${m.iw} (${m.wide.join(", ")})`);
  if (m.h1 !== 1) fail(`${current}: ${m.h1} h1 elements`);
  if (m.sections.join(",") !== "about-module,practical-value") fail(`${current}: first sections are ${m.sections}`);
  if (lang === "en" && !m.notice.includes(LABEL.en)) fail(`${current}: synthetic label missing`);
  if (w === 375 || w === 1440 || w === 768) await shot(`${key}_${lang}_${w}`, "main");
}

// 2. Simulators.
for (const [key, t] of Object.entries(TOOLS)) for (const lang of ["en", "sv"]) {
  current = `${key}.${lang}:tool`;
  await load(url(page(t.page || key, lang)), 1440);
  await evalJS(captureExports);
  const read = () => evalJS(`(() => { const box = document.getElementById('${t.box}');
    const ctrls = [...box.querySelectorAll('input, select')];
    return { shown: !box.hidden, nojs_hidden: box.parentNode.querySelector('.ws-nojs').hidden,
      unlabelled: ctrls.filter(c => !(c.labels && c.labels.length)).map(c => c.id || c.getAttribute('data-pair') || c.getAttribute('data-actor')),
      result: document.getElementById('${t.result}').textContent, rows: document.querySelectorAll('#${t.table} tbody tr').length,
      text: box.textContent, svgs: [...box.querySelectorAll('svg')].map(s => s.querySelectorAll('path, rect, circle, line').length) }; })()`);
  const r0 = await read();
  report.tools[current] = { result: r0.result, rows: r0.rows, svgs: r0.svgs, unlabelled: r0.unlabelled };
  if (!r0.shown || !r0.nojs_hidden) fail(`${current}: tool not shown or no-JavaScript note visible`);
  if (r0.unlabelled.length) fail(`${current}: controls without a label: ${r0.unlabelled}`);
  if (!r0.result.trim()) fail(`${current}: empty result`);
  if (/NaN|Infinity|undefined/.test(r0.text)) fail(`${current}: NaN, Infinity or undefined in the tool`);
  if (r0.rows < 1) fail(`${current}: empty table`);
  if (r0.svgs.some((n) => n < 2)) fail(`${current}: a plot is empty (${r0.svgs})`);
  if (lang === "sv" && !/\d,\d/.test(r0.text)) fail(`${current}: no decimal comma in Swedish`);
  // change a parameter, then reset
  if (t.slider) await evalJS(`(() => { const e = document.getElementById('${t.slider}'); e.value = e.min; e.dispatchEvent(new Event('input')); return 1; })()`);
  else await evalJS(`(() => { const e = document.getElementById('${t.select}'); e.value = e.options[3].value; e.dispatchEvent(new Event('change')); return 1; })()`);
  const r1 = await read();
  if (r1.result === r0.result && r1.text === r0.text) fail(`${current}: changing a parameter changed nothing`);
  if (/NaN|Infinity|undefined/.test(r1.text)) fail(`${current}: NaN, Infinity or undefined after a change`);
  await evalJS(`document.getElementById('${t.prefix}-reset').click()`);
  const r2 = await read();
  if (r2.result !== r0.result) fail(`${current}: reset did not restore the result ("${r2.result}" vs "${r0.result}")`);
  // exports
  await evalJS(`document.getElementById('${t.prefix}-export-json').click(); document.getElementById('${t.prefix}-export-csv').click(); 1`);
  const ex = await evalJS("window.__exports");
  if (!ex || ex.length !== 2) fail(`${current}: expected 2 exports, got ${ex && ex.length}`);
  else {
    let meta = null;
    try { meta = JSON.parse(ex[0].text).meta; } catch (e) { fail(`${current}: JSON export does not parse`); }
    if (t.survey) {
      // real seats and published expert-survey positions: both sources named, never the synthetic label
      if (meta && (meta.data_category !== "OFFICIAL_SEATS_AND_PUBLISHED_EXPERT_SURVEY" || meta.label === LABEL.en || !/^https:\/\/www\.val\.se\//.test(meta.seat_source) || !/^https:\/\/doi\.org\//.test(meta.position_source)))
        fail(`${current}: JSON export metadata ${JSON.stringify(meta)}`);
      if (!ex[1].text.includes("OFFICIAL_SEATS_AND_PUBLISHED_EXPERT_SURVEY") || !ex[1].text.includes("doi.org")) fail(`${current}: CSV export lacks the metadata`);
    } else if (t.official) {
      // real seats: the export says so and names the source, never the synthetic label
      if (meta && (meta.data_category !== "OFFICIAL_SEAT_DISTRIBUTION" || meta.empirical_data !== "OFFICIAL_SEATS_ONLY" || meta.label === LABEL.en || !/^https:\/\/www\.val\.se\//.test(meta.seat_source)))
        fail(`${current}: JSON export metadata ${JSON.stringify(meta)}`);
      if (!ex[1].text.includes("OFFICIAL_SEAT_DISTRIBUTION") || !ex[1].text.includes("val.se")) fail(`${current}: CSV export lacks the metadata`);
    } else {
      if (meta && (meta.data_category !== "SYNTHETIC_DEMONSTRATION" || meta.label !== LABEL.en || meta.empirical_data !== false || !/^\d+\.\d+\.\d+$/.test(meta.model_version)))
        fail(`${current}: JSON export metadata ${JSON.stringify(meta)}`);
      if (!ex[1].text.includes("SYNTHETIC_DEMONSTRATION") || !ex[1].text.includes(LABEL.en)) fail(`${current}: CSV export lacks the metadata`);
    }
    if (/NaN|Infinity/.test(ex[0].text + ex[1].text)) fail(`${current}: NaN or Infinity in an export`);
    report.tools[current].exports = ex.map((e) => ({ name: e.name, bytes: e.text.length }));
  }
}

// 3. Moving Map: tokens are shown, never as 0; unknown differences stay UNKNOWN.
current = "moving_map:tokens";
await load(url(page("moving_map", "en")), 1440);
const tok = await evalJS(`(() => { const out = {}; for (const o of document.getElementById('mm-layer').options) {
  document.getElementById('mm-layer').value = o.value; document.getElementById('mm-layer').dispatchEvent(new Event('change'));
  out[o.value] = { cells: [...document.querySelectorAll('#mm-table tbody td')].map(td => td.textContent),
    marks: [...document.querySelectorAll('#mm-plot .mm-token')].map(t => t.textContent), diff: document.getElementById('mm-diff').textContent }; }
  return out; })()`);
const allCells = Object.values(tok).flatMap((v) => v.cells);
if (!allCells.includes("MISSING") || !allCells.includes("UNKNOWN")) fail(`${current}: MISSING or UNKNOWN never shown`);
if (allCells.some((c) => /^0( ±|$)/.test(c))) fail(`${current}: a cell is shown as 0`);
if (!Object.values(tok).some((v) => /UNKNOWN/.test(v.diff))) fail(`${current}: no UNKNOWN difference shown`);
if (!Object.values(tok).some((v) => v.marks.length)) fail(`${current}: no token marks in the plot`);
report.tools[current] = { layers: Object.keys(tok).length, missing: allCells.filter((c) => c === "MISSING").length, unknown: allCells.filter((c) => c === "UNKNOWN").length };

// 4. Keyboard on the recovery simulator.
current = "keyboard";
await load(url(page("recovery", "en")), 1440);
await evalJS("document.getElementById('rc-rp').focus()");
const before = await evalJS("document.getElementById('rc-result').textContent");
for (let i = 0; i < 5; i++) {
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
}
await sleep(100);
report.keyboard = await evalJS(`(() => { const e = document.activeElement, s = getComputedStyle(e);
  return { focused: e.id, value: e.value, outline: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0,
    result: document.getElementById('rc-result').textContent }; })()`);
if (report.keyboard.focused !== "rc-rp" || report.keyboard.value !== "0.2") fail(`keyboard: ${JSON.stringify(report.keyboard)}`);
if (!report.keyboard.outline) fail("keyboard: no visible focus outline");
if (report.keyboard.result === before) fail("keyboard: the result did not change");

// 5. Dark theme: same drawing, dark background.
current = "dark";
const drawing = () => evalJS("[...document.querySelectorAll('#cs-tool svg')].map(s => s.innerHTML).join('|')");
await load(url(page("conflict", "en")), 1440);
const light = await drawing();
await scheme("dark");
await load(url(page("conflict", "en")), 1440);
const dark = await drawing();
report.dark = { background: await evalJS("getComputedStyle(document.body).backgroundColor"), same_drawing: light === dark };
if (!report.dark.same_drawing) fail("dark: the plots are drawn differently");
if (report.dark.background !== "rgb(16, 21, 29)") fail(`dark: background ${report.dark.background}`);
await shot("conflict_en_1440_dark", "main");
await scheme("light");

// 6. The card in the CapacityShift module on the preview lab page.
current = "laboratory";
for (const lang of ["en", "sv"]) {
  await load(url(`laboratory/index${lang === "sv" ? "_sv" : ""}.html`), 1440);
  const c = await evalJS(`(() => { const card = document.getElementById('ppir-hub-card'); const art = card && card.closest('article');
    return { card: !!card, parent: art ? art.id : null, link: card ? card.querySelector('a[href*="political-power"]') !== null : false }; })()`);
  if (!c.card || c.parent !== "fsri-lab-capacityshift" || !c.link) fail(`laboratory.${lang}: card ${JSON.stringify(c)}`);
  await shot(`laboratory_${lang}_1440_card`, "#fsri-lab-capacityshift");
}

if (errors.length) fail(`${errors.length} console errors or warnings: ${JSON.stringify(errors.slice(0, 5))}`);
writeFileSync(join(outDir, "ppir-report.json"), JSON.stringify(report, null, 1) + "\n");
ws.close(); proc.kill();
await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch {}
console.log(JSON.stringify({ failures: report.failures, errors: errors.length, pages: Object.keys(report.pages).length }, null, 1));
process.exit(report.failures.length ? 1 : 0);
