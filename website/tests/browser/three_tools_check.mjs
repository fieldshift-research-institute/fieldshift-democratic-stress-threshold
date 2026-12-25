// Browser and visual regression check of three synthetic lab tools (G5): FSRI-TOOL-POWER-INDEX,
// FSRI-TOOL-CONFLICT-FEEDBACK and FSRI-TOOL-TWO-STAGE.
// Usage: node three_tools_check.mjs <chrome> <site_dir> <out_dir> [--update-baselines]
// Loads the built pages from file:// with all network blocked, as lab_tool_check.mjs does. Node 22+.
//
// Browser checks: both languages at 320, 375, 768 and 1440 px; no horizontal overflow, one h1, no console errors,
// the tool is shown and the no-JavaScript note hidden, every input is labelled, sliders follow the keyboard with a
// visible focus outline. The shown results must equal those of the Python reference models for each state
// (baselines/three_tools_expected.json, regenerated and compared by website/tests/test_three_tools_expected.py).
// Visual regression: SHA-256 of the drawn SVG per state, and plot size (1 px tolerance) and mark colours per width.
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync, readFileSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL, fileURLToPath } from "node:url";

const argv = process.argv.slice(2);
const update = argv.includes("--update-baselines");
const [chrome, siteDir, outDir] = argv.filter((a) => !a.startsWith("--"));
if (!chrome || !siteDir || !outDir) { console.error("usage: node three_tools_check.mjs <chrome> <site> <out> [--update-baselines]"); process.exit(2); }
const DIR = join(dirname(fileURLToPath(import.meta.url)), "baselines");
const BASELINE = join(DIR, "three_tools.json");
const EXPECTED = JSON.parse(readFileSync(join(DIR, "three_tools_expected.json"), "utf8"));
const WIDTHS = [320, 375, 768, 1440];
const TOOLS = {
  "power-index": { box: "pi-tool", plot: "pi-plot", mark: ".pi-bar-seat", prop: "fill", inputs: 22, slider: "pi-w0", next: "31" },
  "conflict-feedback": { box: "cf-tool", plot: "cf-plot", mark: ".cf-line-a", prop: "stroke", inputs: 8, slider: "cf-a", next: "0.51" },
  "two-stage": { box: "ts-tool", plot: "ts-plot", mark: ".ws-unstable", prop: "fill", inputs: 7, slider: "ts-n", next: "310" },
};

// The result strings the page must show, built from the reference numbers and the page's own templates (data-text).
const loc = (lang, x, d) => x.toLocaleString(lang === "sv" ? "sv-SE" : "en-GB", { maximumFractionDigits: d });
const fixed = (lang, x) => { if (x === null) return "–"; const s = x.toFixed(3).replace("-", "−"); return lang === "sv" ? s.replace(".", ",") : s; };
const WANT = {
  "power-index": (e, T, lang) => {
    if (!e.grand_coalition_wins) return [T.no_majority];
    const pct = (x) => loc(lang, 100 * x, 1) + " %";
    const out = e.weight_share.map((w, i) => `${"ABCDEF"[i]}: ${T.seats} ${pct(w)}, Banzhaf ${pct(e.banzhaf[i])}, Shapley–Shubik ${pct(e.shapley_shubik[i])}`);
    if (e.dummies.length) out.push(T.dummies.replace("{p}", e.dummies.map((i) => "ABCDEF"[i]).join(", ")));
    return out;
  },
  "conflict-feedback": (e, T, lang) => {
    const f = (x) => loc(lang, x, 3), c = e.clipping, p = e.fixed_point_unclipped;
    return [`ρ(M) = ${f(e.spectral_radius)} (${e.linear_stable ? T.linear_stable : T.linear_unstable})`,
      `${T.fixed}: ` + (p ? `(${f(p[0])}, ${f(p[1])})${e.fixed_point_inside_box ? "" : " " + T.outside}` : T.no_fixed),
      T.clipping.replace("{n}", c.steps_with_clipping).replace("{au}", c.A_upper).replace("{al}", c.A_lower).replace("{bu}", c.B_upper).replace("{bl}", c.B_lower)];
  },
  "two-stage": (e, T, lang) => {
    const f = (x) => fixed(lang, x), s = e.fixed_sensitivity.at_0_80;
    return [...["risk", "decline", "stressed"].map((k) => [T.levels[k], e.levels[k].n, e.levels[k].events, f(e.levels[k].ppv)].join("|")),
      T.screen.replace("{caught}", e.events_flagged).replace("{events}", e.events).replace("{flagged}", e.flagged).replace("{n}", e.n).replace("{spec}", f(e.screen_specificity)),
      T.base.replace("{base}", f(e.base_rate_flagged)),
      T.ap.replace("{s2}", f(e.avg_precision_s2)).replace("{s1}", f(e.avg_precision_s1)),
      T.fixed.replace("{sens}", f(s.sensitivity_within_flagged)).replace("{spec}", f(s.specificity_within_flagged))];
  },
};

mkdirSync(join(outDir, "screenshots"), { recursive: true });
const profile = mkdtempSync(join(tmpdir(), "fsri-threetools-"));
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
const targets = await (await fetch(`http://127.0.0.1:${new URL(wsUrl).port}/json/list`)).json();
const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((ok) => ws.addEventListener("open", ok, { once: true }));
let seq = 0; const pending = new Map(); const listeners = [];
ws.addEventListener("message", (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) { const { ok, bad } = pending.get(msg.id); pending.delete(msg.id); msg.error ? bad(new Error(JSON.stringify(msg.error))) : ok(msg.result); }
  else listeners.forEach((l) => l(msg));
});
const send = (method, params = {}) => new Promise((ok, bad) => { const id = ++seq; pending.set(id, { ok, bad }); ws.send(JSON.stringify({ id, method, params })); });
const evalJS = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(`${current}: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
  return r.result.value;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let current = "";
const errors = [];
listeners.push((m) => {
  if (m.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(m.params.type)) errors.push({ page: current, text: m.params.args.map((a) => a.value ?? a.description).join(" ") });
  if (m.method === "Log.entryAdded" && ["error", "warning"].includes(m.params.entry.level)) errors.push({ page: current, text: m.params.entry.text });
  if (m.method === "Runtime.exceptionThrown") errors.push({ page: current, text: m.params.exceptionDetails.text });
});
await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
const scheme = (value) => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value }] });
await scheme("light");
async function load(tool, lang, width) {
  await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width < 768 });
  const done = new Promise((ok) => { const l = (m) => { if (m.method === "Page.loadEventFired") { listeners.splice(listeners.indexOf(l), 1); ok(); } }; listeners.push(l); });
  await send("Page.navigate", { url: pathToFileURL(resolve(siteDir, `laboratory/${tool}${lang === "sv" ? "_sv" : ""}.html`)).href });
  await Promise.race([done, sleep(8000)]); await sleep(150);
}
const snapshot = (t) => evalJS(`(() => { const s = document.getElementById('${t.plot}'), r = s.getBoundingClientRect(), m = s.querySelector('${t.mark}');
  return { markup: s.innerHTML, size: [Math.round(r.width), Math.round(r.height)], colour: m ? getComputedStyle(m).${t.prop} : null }; })()`);

const report = { widths: WIDTHS, pages: {}, states: {}, keyboard: {}, dark: {}, errors, failures: [] };
const fail = (m) => report.failures.push(m);
const base = !update && existsSync(BASELINE) ? JSON.parse(readFileSync(BASELINE, "utf8")) : null;
if (!update && !base) fail(`baseline ${BASELINE} is missing`);
const newBase = { note: "Visual baseline of three lab tools. Regenerate only with a written reason (FSRI_LAB_QUALITY_GATE.md section 4).", svg: {}, layout: {} };

for (const [tool, t] of Object.entries(TOOLS)) {
  for (const lang of ["en", "sv"]) {
    for (const w of WIDTHS) {
      const key = current = `${tool}:${lang}@${w}`;
      await load(tool, lang, w);
      const m = await evalJS(`(() => { const box = document.getElementById('${t.box}'), inp = [...box.querySelectorAll('input')];
        return { sw: document.documentElement.scrollWidth, iw: window.innerWidth, h1: document.querySelectorAll('h1').length,
          tool: !box.hidden, nojs_hidden: document.querySelector('.ws-nojs').hidden, inputs: inp.length, labelled: inp.every((i) => i.labels.length > 0) }; })()`);
      report.pages[key] = m;
      if (m.sw > m.iw) fail(`${key}: horizontal overflow ${m.sw} > ${m.iw}`);
      if (m.h1 !== 1) fail(`${key}: ${m.h1} h1 elements`);
      if (!m.tool || !m.nojs_hidden) fail(`${key}: tool not shown or no-JavaScript note still visible`);
      if (m.inputs !== t.inputs || !m.labelled) fail(`${key}: ${m.inputs} inputs (expected ${t.inputs}), all labelled: ${m.labelled}`);
      const s = await snapshot(t);
      const n = newBase.layout[key] = { size: s.size, colour: s.colour };
      if (base) {
        const b = base.layout[key];
        if (!b) fail(`${key}: no layout baseline`);
        else if (s.size.some((x, i) => Math.abs(x - b.size[i]) > 1) || n.colour !== b.colour) fail(`${key}: plot is ${JSON.stringify(n)}, baseline ${JSON.stringify(b)}`);
      }
      if (w === 1440 || w === 375) {
        const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
          clip: await evalJS(`(() => { const r = document.getElementById('${t.box}').getBoundingClientRect(); return {x: 0, y: r.top + scrollY, width: innerWidth, height: r.height, scale: 1}; })()`) });
        writeFileSync(join(outDir, "screenshots", `${tool}_${lang}_${w}.png`), Buffer.from(shot.data, "base64"));
      }
    }
    for (const [name, st] of Object.entries(EXPECTED[tool])) {
      const key = current = `${tool}:${lang}:${name}`;
      await load(tool, lang, 1440);
      const got = await evalJS(`(() => { const box = document.getElementById('${t.box}');
        for (const [id, v] of Object.entries(${JSON.stringify(st.set)})) { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input')); }
        for (const p of ${JSON.stringify(st.pairs || [])}) box.querySelector('[data-pair="' + p + '"]').click();
        const run = document.getElementById('ts-run'); if (run) run.click();
        const rows = [...document.querySelectorAll('#ts-levels-body tr')].map((r) => [...r.children].map((c) => c.textContent).join('|'));
        const text = [...document.querySelectorAll('#pi-result, #cf-result, #ts-summary li')].map((e) => e.textContent);
        const outputs = [...box.querySelectorAll('output, [id$="-out"]')].map((e) => e.textContent);
        return { outputs, T: JSON.parse(box.getAttribute('data-text')), text: rows.concat(text).join('\\n') }; })()`);
      report.states[key] = got.text;
      if (lang === "sv" && got.outputs.some((o) => /\d\.\d/.test(o))) fail(`${key}: a slider value uses a decimal point in Swedish`);
      for (const want of WANT[tool](st.result, got.T, lang)) if (!got.text.includes(want)) fail(`${key}: result does not contain "${want}"`);
      if (lang === "en") {
        const h = newBase.svg[`${tool}:${name}`] = createHash("sha256").update((await snapshot(t)).markup).digest("hex");
        if (base && base.svg[`${tool}:${name}`] !== h) fail(`${key}: the plot differs from the visual baseline`);
      }
    }
  }
  // Keyboard: the first slider takes focus with a visible outline and moves one step with the arrow key.
  current = `${tool}:keyboard`;
  await load(tool, "en", 1440);
  await evalJS(`document.getElementById('${t.slider}').focus()`);
  for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
  await sleep(100);
  const k = report.keyboard[tool] = await evalJS(`(() => { const e = document.activeElement, s = getComputedStyle(e);
    return { focused: e.id, value: e.value, output: document.getElementById('${t.slider}-out').textContent, outline: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 }; })()`);
  if (k.focused !== t.slider || k.value !== t.next || k.output !== t.next || !k.outline) fail(`${current}: ${JSON.stringify(k)}`);
  // Dark theme: same drawing on the dark page background.
  current = `${tool}:dark`;
  await load(tool, "en", 1440);
  const light = await snapshot(t);
  await scheme("dark"); await load(tool, "en", 1440);
  const dark = await snapshot(t);
  report.dark[tool] = { colour: dark.colour, background: await evalJS("getComputedStyle(document.body).backgroundColor") };
  if (dark.markup !== light.markup) fail(`${current}: the plot is drawn differently from the light theme`);
  if (report.dark[tool].background !== "rgb(16, 21, 29)") fail(`${current}: page background is ${report.dark[tool].background}`);
  await scheme("light");
}

if (errors.length) fail(`${errors.length} console errors or warnings`);
if (update) writeFileSync(BASELINE, JSON.stringify(newBase, null, 1) + "\n");
writeFileSync(join(outDir, "three-tools-report.json"), JSON.stringify(report, null, 1) + "\n");
ws.close(); proc.kill();
await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch {}
console.log(JSON.stringify({ failures: report.failures, errors: errors.length, states: Object.keys(report.states).length, baseline_written: update }, null, 1));
process.exit(report.failures.length ? 1 : 0);
