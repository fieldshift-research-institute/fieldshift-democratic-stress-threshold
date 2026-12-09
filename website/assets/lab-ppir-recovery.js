/* Democratic Recovery, browser simulator (FSRI-B39, preview only, experimental).
   Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
   real-world political actors. Port of lab/political-power-institutional-resilience/recovery/model.py;
   website/tests/test_ppir_hub.py checks it against recovery/reference_results.json. Three series per dimension
   (formal rules, practice, perception) are never merged, and there is no composite index. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var MAX_STEPS = 240;
  var DIMENSIONS = [
    ["judicial_independence", "institutional", 0.40, 0.85, 0.35, 0.45],
    ["electoral_integrity", "institutional", 0.60, 0.90, 0.55, 0.50],
    ["legislative_oversight", "institutional", 0.45, 0.80, 0.40, 0.40],
    ["executive_constraints", "institutional", 0.35, 0.80, 0.30, 0.35],
    ["accountability", "institutional", 0.40, 0.80, 0.35, 0.40],
    ["media_independence", "institutional", 0.50, 0.85, 0.45, 0.45],
    ["civil_society_capacity", "institutional", 0.55, 0.80, 0.50, 0.55],
    ["institutional_autonomy", "institutional", 0.40, 0.85, 0.35, 0.40],
    ["public_trust", "perception", null, null, null, 0.35],
    ["correction_capacity", "institutional", 0.35, 0.80, 0.30, 0.35]
  ];
  var KEYS = DIMENSIONS.map(function (d) { return d[0]; });
  var TRUST_REFERENCE = "accountability";
  var LEADER_CHANGE_STEP = 6;
  var SCENARIOS = {
    leader_change_only: { r_P: 0.15, r_Q: 0.10, implementation: 0.0, leader_signal: 0.15 },
    gradual_recovery: { r_P: 0.15, r_Q: 0.10, implementation: 0.6, leader_signal: 0.05 },
    formal_reform_without_practice: { r_P: 0.15, r_Q: 0.10, implementation: 0.0, leader_signal: 0.08 },
    recovery_then_backsliding: { r_P: 0.15, r_Q: 0.10, implementation: 0.6, leader_signal: 0.05 },
    recovery_despite_instability: { r_P: 0.15, r_Q: 0.10, implementation: 0.5, leader_signal: 0.0 }
  };
  var SHOCKS_P = { recovery_despite_instability: { 12: -0.05, 20: -0.05 } };
  var SHOCKS_Q = { recovery_despite_instability: { 10: -0.10, 16: -0.10, 22: -0.10 } };

  function clip(x) { return x > 1 ? 1 : (x < 0 ? 0 : x); }
  function ramp(t, t0, t1, a, b) { return t <= t0 ? a : (t >= t1 ? b : a + (b - a) * (t - t0) / (t1 - t0)); }

  function progress(s, t) {
    if (s === "leader_change_only") return 0.0;
    if (s === "gradual_recovery") return ramp(t, 6, 30, 0.0, 1.0);
    if (s === "formal_reform_without_practice") return t < 6 ? 0.0 : 1.0;
    if (s === "recovery_then_backsliding") return t < 24 ? ramp(t, 6, 18, 0.0, 0.9) : -0.2;
    if (s === "recovery_despite_instability") return ramp(t, 6, 30, 0.0, 1.0);
    throw new Error("unknown scenario " + s);
  }

  function isNum(x) { return typeof x === "number" && isFinite(x); }

  function checkParams(p, steps) {
    ["r_P", "r_Q", "implementation"].forEach(function (k) {
      if (!isNum(p[k]) || p[k] < 0 || p[k] > 1) throw new Error(k + " must be a finite number in [0, 1]");
    });
    if (!isNum(p.leader_signal) || p.leader_signal < -0.5 || p.leader_signal > 0.5) throw new Error("leader_signal must be a finite number in [-0.5, 0.5]");
    if (!(typeof steps === "number" && Math.floor(steps) === steps && steps >= 1 && steps <= MAX_STEPS)) throw new Error("steps must be an integer in [1, " + MAX_STEPS + "]");
  }

  function simulate(scenario, params, steps) {
    if (!SCENARIOS.hasOwnProperty(scenario)) throw new Error("unknown scenario " + scenario);
    steps = steps === undefined ? 36 : steps;
    var p = {}, k;
    for (k in SCENARIOS[scenario]) p[k] = SCENARIOS[scenario][k];
    for (k in (params || {})) p[k] = params[k];
    checkParams(p, steps);
    var sp = SHOCKS_P[scenario] || {}, sq = SHOCKS_Q[scenario] || {}, state = {};
    DIMENSIONS.forEach(function (d) { state[d[0]] = { F: [d[2]], P: [d[4]], Q: [d[5]] }; });
    for (var t = 0; t < steps; t++) {
      var g = progress(scenario, t), v = t === LEADER_CHANGE_STEP ? p.leader_signal : 0.0;
      var practiceNow = {};
      KEYS.forEach(function (key) { practiceNow[key] = state[key].P[state[key].P.length - 1]; });
      DIMENSIONS.forEach(function (d) {
        var s = state[d[0]], ref;
        if (d[1] === "institutional") {
          var F = clip(d[2] + (d[3] - d[2]) * g), P = s.P[s.P.length - 1];
          s.P.push(clip(P + p.r_P * p.implementation * (F - P) + (sp[t] || 0.0)));
          s.F.push(clip(d[2] + (d[3] - d[2]) * progress(scenario, t + 1)));
          ref = P;
        } else {
          s.F.push(null); s.P.push(null);
          ref = practiceNow[TRUST_REFERENCE];
        }
        var Q = s.Q[s.Q.length - 1];
        s.Q.push(clip(Q + p.r_Q * (ref - Q) + v + (sq[t] || 0.0)));
      });
    }
    return state;
  }

  function gaps(state, t) {
    var out = {};
    KEYS.forEach(function (key) {
      var s = state[key], F = s.F[t], P = s.P[t], Q = s.Q[t];
      out[key] = { formal_minus_practice: F === null || P === null ? null : F - P,
                   perception_minus_practice: P === null ? null : Q - P };
    });
    return out;
  }

  var model = { VERSION: VERSION, DIMENSIONS: DIMENSIONS, KEYS: KEYS, SCENARIOS: SCENARIOS, MAX_STEPS: MAX_STEPS,
                LEADER_CHANGE_STEP: LEADER_CHANGE_STEP, progress: progress, simulate: simulate, gaps: gaps,
                composite_index: null };
  if (typeof module !== "undefined" && module.exports) { module.exports = model; return; }
  if (typeof document === "undefined") return;

  function init() {
    var U = window.FSRIPPIR, box = document.getElementById("rc-tool");
    if (!U || !box) return;
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), last = null;
    function f(x) { return x === null ? (T.na || "–") : U.fmt(x, lang, 3); }

    function applyScenarioDefaults() {
      var s = SCENARIOS[document.getElementById("rc-scenario").value];
      document.getElementById("rc-impl").value = s.implementation;
      document.getElementById("rc-rp").value = s.r_P;
      document.getElementById("rc-rq").value = s.r_Q;
    }

    function draw() {
      var scen = document.getElementById("rc-scenario").value, dim = document.getElementById("rc-dim").value;
      var steps = Math.round(U.num("rc-steps"));
      var params = { implementation: U.num("rc-impl"), r_P: U.num("rc-rp"), r_Q: U.num("rc-rq") };
      ["rc-impl", "rc-rp", "rc-rq", "rc-steps"].forEach(function (id) { U.out(id + "-out", U.fmt(U.num(id), lang, 2)); });
      U.out("rc-scenario-text", (T.scenarios || {})[scen] || "");
      var tSlider = document.getElementById("rc-t");
      tSlider.max = String(steps);
      if (parseFloat(tSlider.value) > steps) tSlider.value = String(steps);
      var tNow = Math.round(U.num("rc-t"));
      U.out("rc-t-out", String(tNow));
      var st;
      try { st = simulate(scen, params, steps); } catch (e) { U.out("rc-result", e.message); return; }
      last = { scenario: scen, params: params, steps: steps, state: st };
      var svg = document.getElementById("rc-plot");
      U.clear(svg, true);
      var fr = U.frame(svg, { x0: 0, x1: steps, y0: 0, y1: 1, lang: lang });
      U.svg("line", { x1: fr.X(LEADER_CHANGE_STEP), x2: fr.X(LEADER_CHANGE_STEP), y1: fr.top, y2: fr.H - fr.B, "class": "ws-axis" }, svg);
      var s = st[dim];
      [["F", "rc-line-f"], ["P", "rc-line-p"], ["Q", "rc-line-q"]].forEach(function (pair) {
        U.line(svg, s[pair[0]].map(function (y, t) { return [t, y]; }), fr, pair[1]);
      });
      var dimName = U.optionText("rc-dim", dim);
      var g = gaps(st, steps)[dim];
      var msg;
      if (s.F[steps] === null) msg = U.fill(T.perception_only, { dim: dimName }) + " " + U.fill(T.summary, { dim: dimName, t: steps, f: f(null), p: f(null), q: f(s.Q[steps]) });
      else {
        msg = U.fill(T.summary, { dim: dimName, t: steps, f: f(s.F[steps]), p: f(s.P[steps]), q: f(s.Q[steps]) });
        msg += " " + (g.formal_minus_practice > 0.05 ? U.fill(T.gap_note, { g: f(g.formal_minus_practice) }) : T.no_gap);
      }
      U.out("rc-result", msg);
      var tbody = document.querySelector("#rc-table tbody"), gt = gaps(st, tNow);
      U.clear(tbody);
      KEYS.forEach(function (key) {
        var tr = U.html("tr", null, tbody), x = st[key];
        U.html("th", U.optionText("rc-dim", key), tr, { scope: "row" });
        [x.F[tNow], x.P[tNow], x.Q[tNow], gt[key].formal_minus_practice, gt[key].perception_minus_practice].forEach(function (v) { U.html("td", f(v), tr); });
      });
    }

    function exportRows() {
      var rows = [["step", "dimension", "formal_rules", "practice", "perception"]];
      for (var t = 0; t <= last.steps; t++) KEYS.forEach(function (k) {
        var s = last.state[k];
        rows.push([t, k, s.F[t] === null ? "NOT_APPLICABLE" : s.F[t], s.P[t] === null ? "NOT_APPLICABLE" : s.P[t], s.Q[t]]);
      });
      return rows;
    }
    function exportMeta() { return U.meta("democratic_recovery", VERSION, { scenario: last.scenario, params: last.params, steps: last.steps, composite_index: null }); }

    box.querySelectorAll("input, select").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    document.getElementById("rc-scenario").addEventListener("change", function () { applyScenarioDefaults(); draw(); });
    document.getElementById("rc-reset").addEventListener("click", function () { reset(); draw(); });
    document.getElementById("rc-export-json").addEventListener("click", function () {
      if (!last) return;
      var series = {};
      KEYS.forEach(function (k) { series[k] = { formal_rules: last.state[k].F, practice: last.state[k].P, perception: last.state[k].Q }; });
      U.download("ppir-democratic-recovery.json", "application/json", JSON.stringify({ meta: exportMeta(), series: series }, null, 1));
    });
    document.getElementById("rc-export-csv").addEventListener("click", function () {
      if (last) U.download("ppir-democratic-recovery.csv", "text/csv", U.csvWithMeta(exportMeta(), exportRows()));
    });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
