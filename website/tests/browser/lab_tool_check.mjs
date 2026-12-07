// Browser and visual regression check of the Water Staircase tool page (FSRI-TOOL-WATER-STAIRCASE, G5).
// Usage: node lab_tool_check.mjs <chrome> <site_dir> <out_dir> [--update-baselines]
// Loads the built pages from file:// with all network blocked, as cdp_check.mjs does. Node 22+.
//
// Browser checks: both languages at 320, 375, 768 and 1440 px; no horizontal overflow, one h1, no console errors,
// the tool is shown and the no-JavaScript note hidden, sliders respond to input and to the keyboard, results match
// the reference model, Swedish uses decimal commas.
// Visual regression: for fixed parameter states the rendered SVG plots (geometry and classes) must equal the
// committed baseline exactly, and the plot size, curve stroke and marker colours must match the baseline at each
// width (1 px tolerance for layout rounding). Screenshots go to <out_dir>/screenshots for human review.
// The baseline is a rendering of the plots, not of fonts, so it is the same on Windows and Linux.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL, fileURLToPath } from "node:url";

const argv = process.argv.slice(2);
const update = argv.includes("--update-baselines");
const [chrome, siteDir, outDir] = argv.filter((a) => !a.startsWith("--"));
if (!chrome || !siteDir || !outDir) { console.error("usage: node lab_tool_check.mjs <chrome> <site> <out> [--update-baselines]"); process.exit(2); }
const BASELINE = join(dirname(fileURLToPath(import.meta.url)), "baselines", "water_staircase.json");
const WIDTHS = [320, 375, 768, 1440];
const PAGES = { en: "laboratory/water-staircase.html", sv: "laboratory/water-staircase_sv.html" };
const STATES = [
  { name: "default", set: {} },
  { name: "near_tipping", set: { "ws-mu": "0.04", "ws-q0": "0.5" } },
  { name: "tipped", set: { "ws-mu": "-0.1", "ws-q0": "0.5" } },
  { name: "three_equilibria", set: { "ws-a": "-3", "ws-b": "0" } },
  { name: "fold", set: { "ws-a": "-3", "ws-b": "2" } },
  { name: "one_equilibrium", set: { "ws-a": "1", "ws-b": "0.5" } },
];
// Expected result text, from lab/water-staircase/reference_results.json (rounded to 4 decimals as on the page).
const EXPECT = {
  en: { default: ["q = 0.5: f′(q) = -1 (stable)", "Recovery time: 1"], tipped: ["No equilibrium", "leaves the basin after 808 steps"],
        near_tipping: ["q = 0.2: f′(q) = -0.4 (stable)", "Recovery time: 2.5"],
        three_equilibria: ["Δ = 108", "q = -1.7321 (stable)", "q = 0 (unstable)", "Fold points: b = -2 and b = 2"],
        fold: ["Δ = 0", "q = -2 (stable)", "q = 1 (degenerate)"], one_equilibrium: ["Δ = -10.75", "q = -0.4239 (stable)", "No fold points"] },
  sv: { default: ["q = 0,5: f′(q) = −1 (stabil)", "Återhämtningstid: 1"], three_equilibria: ["Δ = 108", "q = −1,7321 (stabil)"] },
};
const url = (p) => pathToFileURL(resolve(siteDir, p)).href;
mkdirSync(join(outDir, "screenshots"), { recursive: true });

const profile = mkdtempSync(join(tmpdir(), "fsri-labtool-"));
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
const send = (method, params = {}) => new Promise((ok, bad) => { const id = ++seq; pending.set(id, { ok, bad }); ws.send(JSON.stringify({ id, method, params })); });
const evalJS = async (expr) => (await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true })).result.value;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let current = "";
const errors = [];
listeners.push((m) => {
  if (m.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(m.params.type)) errors.push({ page: current, text: m.params.args.map((a) => a.value ?? a.description).join(" ") });
  if (m.method === "Log.entryAdded" && ["error", "warning"].includes(m.params.entry.level)) errors.push({ page: current, text: m.params.entry.text });
  if (m.method === "Runtime.exceptionThrown") errors.push({ page: current, text: m.params.exceptionDetails.text });
});
await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
// The baseline is the light theme, whatever the machine's own colour setting is. The dark theme is checked below.
const scheme = (value) => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value }] });
await scheme("light");
async function load(href, width) {
  await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 768 });
  const done = new Promise((ok) => { const l = (m) => { if (m.method === "Page.loadEventFired") { listeners.splice(listeners.indexOf(l), 1); ok(); } }; listeners.push(l); });
  await send("Page.navigate", { url: href }); await Promise.race([done, sleep(8000)]); await sleep(200);
}
const setState = (set) => evalJS(`(() => { for (const [id, v] of Object.entries(${JSON.stringify(set)})) {
  const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input')); } return true; })()`);
const snapshot = () => evalJS(`(() => {
  const plot = (id) => { const s = document.getElementById(id); const r = s.getBoundingClientRect();
    const curve = s.querySelector('.ws-curve'), dot = s.querySelector('circle');
    return { markup: s.innerHTML, width: Math.round(r.width), height: Math.round(r.height),
      stroke: curve ? getComputedStyle(curve).stroke : null, stroke_width: curve ? getComputedStyle(curve).strokeWidth : null,
      marker_fill: dot ? getComputedStyle(dot).fill : null }; };
  return { saddle: plot('ws-saddle-plot'), cusp: plot('ws-cusp-plot'),
    saddle_text: document.getElementById('ws-saddle-result').textContent, cusp_text: document.getElementById('ws-cusp-result').textContent }; })()`);

const report = { widths: WIDTHS, pages: {}, states: {}, keyboard: {}, errors, failures: [] };
const fail = (m) => report.failures.push(m);
const base = !update && existsSync(BASELINE) ? JSON.parse(readFileSync(BASELINE, "utf8")) : null;
if (!update && !base) fail(`baseline ${BASELINE} is missing`);
const newBase = { note: "Water Staircase tool visual baseline. Regenerate only with a written reason (FSRI_LAB_QUALITY_GATE.md section 4).", svg: {}, layout: {} };

for (const [lang, page] of Object.entries(PAGES)) {
  for (const w of WIDTHS) {
    current = `${lang}@${w}`;
    await load(url(page), w);
    const m = await evalJS(`({sw: document.documentElement.scrollWidth, iw: window.innerWidth, h1: document.querySelectorAll('h1').length,
      tool: !document.getElementById('ws-tool').hidden, nojs_hidden: document.querySelector('.ws-nojs').hidden,
      inputs: document.querySelectorAll('#ws-tool input[type=range]').length,
      labelled: [...document.querySelectorAll('#ws-tool input[type=range]')].every(i => document.querySelector('label[for=' + i.id + ']')),
      wide: [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > window.innerWidth + 1 && getComputedStyle(e).position !== 'fixed' && !e.closest('.table-wrap'); }).slice(0,5).map(e => e.tagName + '.' + e.className)})`);
    report.pages[current] = m;
    if (m.sw > m.iw) fail(`${current}: horizontal overflow ${m.sw} > ${m.iw} (${m.wide.join(", ")})`);
    if (m.h1 !== 1) fail(`${current}: ${m.h1} h1 elements`);
    if (!m.tool || !m.nojs_hidden) fail(`${current}: tool not shown or no-JavaScript note still visible`);
    if (m.inputs !== 4 || !m.labelled) fail(`${current}: expected 4 labelled sliders`);
    const snap = await snapshot();
    const key = `${lang}@${w}`;
    newBase.layout[key] = { saddle: [snap.saddle.width, snap.saddle.height], cusp: [snap.cusp.width, snap.cusp.height],
      stroke: snap.saddle.stroke, stroke_width: snap.saddle.stroke_width, marker_fill: snap.saddle.marker_fill };
    if (base) {
      const b = base.layout[key];
      if (!b) fail(`${key}: no layout baseline`);
      else {
        const n = newBase.layout[key];
        for (const k of ["saddle", "cusp"]) if (Math.abs(n[k][0] - b[k][0]) > 1 || Math.abs(n[k][1] - b[k][1]) > 1) fail(`${key}: ${k} plot is ${n[k]} px, baseline ${b[k]}`);
        for (const k of ["stroke", "stroke_width", "marker_fill"]) if (n[k] !== b[k]) fail(`${key}: ${k} is ${n[k]}, baseline ${b[k]}`);
      }
    }
    if (w === 1440 || w === 375) {
      const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
        clip: await evalJS(`(() => { const r = document.getElementById('ws-tool').getBoundingClientRect(); return {x: 0, y: r.top + scrollY, width: innerWidth, height: r.height, scale: 1}; })()`) });
      writeFileSync(join(outDir, "screenshots", `water-staircase_${lang}_${w}.png`), Buffer.from(shot.data, "base64"));
    }
  }
  // Parameter states: result text and exact plot geometry.
  for (const s of STATES) {
    current = `${lang}:${s.name}`;
    await load(url(page), 1440);
    await setState(s.set);
    const snap = await snapshot();
    report.states[current] = { saddle_text: snap.saddle_text, cusp_text: snap.cusp_text };
    for (const want of (EXPECT[lang] || {})[s.name] || []) {
      if (!snap.saddle_text.includes(want) && !snap.cusp_text.includes(want)) fail(`${current}: result does not contain "${want}"`);
    }
    if (lang === "en") {
      newBase.svg[s.name] = { saddle: snap.saddle.markup, cusp: snap.cusp.markup };
      if (base) for (const k of ["saddle", "cusp"]) {
        if (!base.svg[s.name] || base.svg[s.name][k] !== snap[k].markup) fail(`${current}: ${k} plot differs from the visual baseline`);
      }
    }
  }
}

// Keyboard: a slider takes focus with a visible outline and moves with the arrow keys.
current = "keyboard";
await load(url(PAGES.en), 1440);
await evalJS("document.getElementById('ws-mu').focus()");
const before = await evalJS("document.getElementById('ws-mu-out').textContent");
for (let i = 0; i < 5; i++) {
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
}
await sleep(100);
report.keyboard = await evalJS(`(() => { const e = document.activeElement, s = getComputedStyle(e);
  return { focused: e.id, value: e.value, output: document.getElementById('ws-mu-out').textContent,
    outline: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 }; })()`);
report.keyboard.output_before = before;
if (report.keyboard.focused !== "ws-mu" || report.keyboard.value !== "0.3" || report.keyboard.output !== "0.3")
  fail(`keyboard: arrow keys did not move the slider as expected ${JSON.stringify(report.keyboard)}`);
if (!report.keyboard.outline) fail("keyboard: the focused slider has no visible outline");

// Dark theme (device setting): the plots switch to the dark palette and keep exactly the same drawing.
current = "dark";
await scheme("dark");
await load(url(PAGES.en), 1440);
const dark = await snapshot();
report.dark = { stroke: dark.saddle.stroke, marker_fill: dark.saddle.marker_fill,
  background: await evalJS("getComputedStyle(document.body).backgroundColor"),
  toggle: await evalJS("(() => { const b = document.querySelector('.theme-toggle'); return b ? { hidden: b.hidden, label: b.getAttribute('aria-label') } : null; })()") };
if (dark.saddle.stroke !== "rgb(223, 231, 245)") fail(`dark: curve stroke is ${dark.saddle.stroke}`);
if (report.dark.background !== "rgb(16, 21, 29)") fail(`dark: page background is ${report.dark.background}`);
if (!report.dark.toggle || report.dark.toggle.hidden || !/Auto/.test(report.dark.toggle.label || "")) fail(`dark: theme switch ${JSON.stringify(report.dark.toggle)}`);
await scheme("light");
await load(url(PAGES.en), 1440);
const light = await snapshot();
if (dark.saddle.markup !== light.saddle.markup || dark.cusp.markup !== light.cusp.markup) fail("dark: the plots are drawn differently from the light theme");

if (errors.length) fail(`${errors.length} console errors or warnings`);
if (update) { writeFileSync(BASELINE, JSON.stringify(newBase, null, 1) + "\n"); report.baseline_written = BASELINE; }
writeFileSync(join(outDir, "lab-tool-report.json"), JSON.stringify(report, null, 1) + "\n");
ws.close(); proc.kill();
await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch {}
console.log(JSON.stringify({ failures: report.failures, errors: errors.length, baseline_written: update }, null, 1));
process.exit(report.failures.length ? 1 : 0);
