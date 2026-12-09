/* Conflict feedback scenarios, browser simulator (FSRI-B39, preview only).
   Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
   real-world political actors. Port of lab/political-power-institutional-resilience/conflict-scenarios/model.py;
   website/tests/test_ppir_hub.py checks it against conflict-scenarios/reference_results.json.
   It uses the spectrum and fixed point of the existing, unchanged FSRI-B31 tool (lab-conflict-feedback.js), so the
   linear analysis has one source. Stability is read only from the spectral radius; clipping is counted apart. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var MAX_STEPS = 400;
  var LIMITS = { a: [-1.5, 1.5], b: [-1.5, 1.5], c: [-1.5, 1.5], d: [-1.5, 1.5], uA: [-1, 1], uB: [-1, 1],
                 A0: [0, 1], B0: [0, 1], upper: [0.05, 1] };
  var base = null;
  if (typeof window !== "undefined" && window.FSRIPPIR && window.FSRIPPIR.takeModel) base = window.FSRIPPIR.takeModel();
  else if (typeof require === "function") base = require("./lab-conflict-feedback.js");

  function isNum(x) { return typeof x === "number" && isFinite(x); }

  function check(p) {
    var out = {};
    Object.keys(LIMITS).forEach(function (k) {
      var x = p.hasOwnProperty(k) ? p[k] : (k === "upper" ? 1.0 : null);
      if (!isNum(x) || x < LIMITS[k][0] || x > LIMITS[k][1]) throw new Error(k + " must be a finite number in [" + LIMITS[k][0] + ", " + LIMITS[k][1] + "]");
      out[k] = x;
    });
    var steps = p.hasOwnProperty("steps") ? p.steps : 40;
    if (!(typeof steps === "number" && Math.floor(steps) === steps && steps >= 1 && steps <= MAX_STEPS)) throw new Error("steps must be an integer in [1, " + MAX_STEPS + "]");
    out.steps = steps;
    out.shocks = (p.shocks || []).map(function (s) {
      if (!(typeof s.t === "number" && Math.floor(s.t) === s.t && s.t >= 0 && s.t < steps) || (s.actor !== "A" && s.actor !== "B") ||
          !isNum(s.size) || s.size < -1 || s.size > 1) throw new Error("a shock is {t: step, actor: 'A' or 'B', size in [-1, 1]}");
      return { t: s.t, actor: s.actor, size: s.size };
    });
    return out;
  }

  function simulate(p) {
    p = check(p);
    var U = p.upper, sa = {}, sb = {};
    function clipU(x) { return x > U ? U : (x < 0 ? 0.0 : x); }
    p.shocks.forEach(function (s) { (s.actor === "A" ? sa : sb)[s.t] = ((s.actor === "A" ? sa : sb)[s.t] || 0) + s.size; });
    var A = clipU(p.A0), B = clipU(p.B0), path = [[A, B]];
    var clipped = { A_upper: 0, A_lower: 0, B_upper: 0, B_lower: 0, steps_with_clipping: 0 };
    for (var t = 0; t < p.steps; t++) {
      var ra = p.a * A + p.b * B + p.uA + (sa[t] || 0.0), rb = p.c * B + p.d * A + p.uB + (sb[t] || 0.0), hit = false;
      if (ra > U) { clipped.A_upper++; hit = true; } else if (ra < 0) { clipped.A_lower++; hit = true; }
      if (rb > U) { clipped.B_upper++; hit = true; } else if (rb < 0) { clipped.B_lower++; hit = true; }
      if (hit) clipped.steps_with_clipping++;
      A = clipU(ra); B = clipU(rb);
      path.push([A, B]);
    }
    return { path: path, clipping: clipped };
  }

  function dir(x) { return x > 0 ? "positive" : (x < 0 ? "negative" : "none"); }

  function analyse(p) {
    var q = check(p), sp = base.spectrum(q.a, q.b, q.c, q.d), fp = base.fixedPoint(q.a, q.b, q.c, q.d, q.uA, q.uB);
    var sim = simulate(q), at = {};
    [1, 5, 10, q.steps].forEach(function (k) { if (k < sim.path.length) at[String(k)] = sim.path[k]; });
    return {
      linear: { trace: sp.trace, determinant: sp.determinant, discriminant: sp.discriminant, eigenvalues: sp.eigenvalues,
                spectral_radius: sp.spectral_radius, linear_stable: sp.spectral_radius < 1, fixed_point_unclipped: fp },
      clipping: sim.clipping, shocks: q.shocks.length, upper: q.upper,
      direction: { A_to_B: dir(q.d), B_to_A: dir(q.b) }, path_at: at, path: sim.path
    };
  }

  function sensitivity(p, name, values) {
    return values.map(function (v) {
      var q = {}, k;
      for (k in p) q[k] = p[k];
      q[name] = v;
      var a = analyse(q);
      return { value: v, spectral_radius: a.linear.spectral_radius, steps_with_clipping: a.clipping.steps_with_clipping };
    });
  }

  var model = { VERSION: VERSION, LIMITS: LIMITS, MAX_STEPS: MAX_STEPS, check: check, simulate: simulate, analyse: analyse,
                sensitivity: sensitivity };
  if (typeof module !== "undefined" && module.exports) { module.exports = model; return; }
  if (typeof document === "undefined") return;

  function init() {
    var U = window.FSRIPPIR, box = document.getElementById("cs-tool");
    if (!U || !box || !base) return;
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), last = null, stored = null;
    var IDS = { a: "cs-a", b: "cs-b", c: "cs-c", d: "cs-d", uA: "cs-ua", uB: "cs-ub", A0: "cs-a0", B0: "cs-b0", upper: "cs-upper", steps: "cs-steps" };
    function f(x) { return U.fmt(x, lang, 3); }

    function params() {
      var p = {};
      Object.keys(IDS).forEach(function (k) { p[k] = U.num(IDS[k]); U.out(IDS[k] + "-out", U.fmt(p[k], lang, 2)); });
      p.steps = Math.round(p.steps);
      var st = document.getElementById("cs-shock-t");
      st.max = String(Math.max(0, p.steps - 1));
      if (parseFloat(st.value) > p.steps - 1) st.value = String(p.steps - 1);
      var t = Math.round(U.num("cs-shock-t")), size = U.num("cs-shock-size"), who = document.getElementById("cs-shock-actor").value;
      U.out("cs-shock-t-out", String(t)); U.out("cs-shock-size-out", U.fmt(size, lang, 2));
      p.shocks = size !== 0 ? [{ t: t, actor: who, size: size }] : [];
      return p;
    }

    function drawSeries(r) {
      var svg = document.getElementById("cs-series");
      U.clear(svg, true);
      var n = r.path.length - 1, fr = U.frame(svg, { x0: 0, x1: n, y0: 0, y1: 1, lang: lang });
      if (stored) [0, 1].forEach(function (k) {
        U.line(svg, stored.path.map(function (x, t) { return [t, x[k]]; }).filter(function (p) { return p[0] <= n; }), fr, "cs-line-compare");
      });
      U.line(svg, r.path.map(function (x, t) { return [t, x[0]]; }), fr, "cf-line-a");
      U.line(svg, r.path.map(function (x, t) { return [t, x[1]]; }), fr, "cf-line-b");
    }

    function drawPhase(r) {
      var svg = document.getElementById("cs-phase");
      U.clear(svg, true);
      var fr = U.frame(svg, { x0: 0, x1: 1, y0: 0, y1: 1, lang: lang });
      var d = r.path.map(function (x, t) { return (t ? "L" : "M") + fr.X(x[0]).toFixed(1) + " " + fr.Y(x[1]).toFixed(1); }).join(" ");
      U.svg("path", { d: d, "class": "cf-line-a" }, svg);
      var e = r.path[r.path.length - 1];
      U.svg("circle", { cx: fr.X(e[0]), cy: fr.Y(e[1]), r: 4, "class": "ws-stable" }, svg);
      var fp = r.linear.fixed_point_unclipped;
      if (fp && fp[0] >= 0 && fp[0] <= 1 && fp[1] >= 0 && fp[1] <= 1) U.svg("circle", { cx: fr.X(fp[0]), cy: fr.Y(fp[1]), r: 5, "class": "ws-unstable" }, svg);
      var tx = U.svg("text", { x: fr.W - fr.R, y: fr.H - 8, "text-anchor": "end", "class": "ws-label" }, svg); tx.textContent = "A";
      var ty = U.svg("text", { x: 4, y: fr.top + 10, "class": "ws-label" }, svg); ty.textContent = "B";
    }

    function drawGraph(p, r) {
      var svg = document.getElementById("cs-graph");
      U.clear(svg, true);
      [[130, "A"], [350, "B"]].forEach(function (n) {
        U.svg("circle", { cx: n[0], cy: 100, r: 30, "class": "cs-node" }, svg);
        var t = U.svg("text", { x: n[0], y: 106, "text-anchor": "middle", "class": "ws-label" }, svg); t.textContent = n[1];
      });
      [[p.d, "M160 88 Q240 40 320 88", 240, 52, "d"], [p.b, "M320 112 Q240 160 160 112", 240, 160, "b"]].forEach(function (e) {
        var cls = e[0] > 0 ? "cs-edge-pos" : (e[0] < 0 ? "cs-edge-neg" : "cs-edge-none");
        U.svg("path", { d: e[1], "class": cls }, svg);
        var t = U.svg("text", { x: e[2], y: e[3], "text-anchor": "middle", "class": "ws-label" }, svg);
        t.textContent = e[4] + " = " + f(e[0]);
      });
      var dn = { positive: T.dir_pos, negative: T.dir_neg, none: T.dir_none };
      U.out("cs-graph-text", U.fill(T.graph, { b: f(p.b), bd: dn[r.direction.B_to_A], d: f(p.d), dd: dn[r.direction.A_to_B], a: f(p.a), c: f(p.c) }));
    }

    function drawSens(p, r) {
      var svg = document.getElementById("cs-sens");
      U.clear(svg, true);
      var vals = [];
      for (var i = 0; i <= 40; i++) vals.push(-1 + i * 0.05);
      var q = {}, k;
      for (k in p) q[k] = p[k];
      q.shocks = [];
      var s = sensitivity(q, "b", vals), ymax = Math.max(1.2, Math.max.apply(null, s.map(function (x) { return x.spectral_radius; })));
      var fr = U.frame(svg, { x0: -1, x1: 1, y0: 0, y1: Math.ceil(ymax * 10) / 10, lang: lang });
      U.svg("line", { x1: fr.L, x2: fr.W - fr.R, y1: fr.Y(1), y2: fr.Y(1), "class": "ws-axis" }, svg);
      U.line(svg, s.map(function (x) { return [x.value, x.spectral_radius]; }), fr, "ws-curve");
      U.svg("circle", { cx: fr.X(p.b), cy: fr.Y(r.linear.spectral_radius), r: 5, "class": "ws-degenerate" }, svg);
    }

    function drawTable(r) {
      var tbody = document.querySelector("#cs-table tbody");
      U.clear(tbody);
      r.path.forEach(function (x, t) {
        var tr = U.html("tr", null, tbody), c = stored && stored.path[t];
        U.html("th", String(t), tr, { scope: "row" });
        [x[0], x[1], c ? c[0] : null, c ? c[1] : null].forEach(function (v) { U.html("td", v === null ? "–" : f(v), tr); });
      });
    }

    function draw() {
      var p = params(), r;
      try { r = analyse(p); } catch (e) { U.out("cs-result", T.invalid); last = null; return; }
      last = { params: p, result: r };
      var L = r.linear, ev = L.eigenvalues, lines = [];
      lines.push(U.fill(L.linear_stable ? T.stable : T.unstable, { rho: f(L.spectral_radius) }));
      lines.push(ev[0].im === 0 ? U.fill(T.eig_real, { l1: f(ev[0].re), l2: f(ev[1].re) }) : U.fill(T.eig_complex, { re: f(ev[0].re), im: f(Math.abs(ev[0].im)) }));
      var fp = L.fixed_point_unclipped;
      if (fp) {
        lines.push(U.fill(T.fixed, { a: f(fp[0]), b: f(fp[1]) }));
        if (!(fp[0] >= 0 && fp[0] <= p.upper && fp[1] >= 0 && fp[1] <= p.upper)) lines.push(T.fixed_outside);
      } else lines.push(T.fixed_none);
      var c = r.clipping;
      lines.push(c.steps_with_clipping ? U.fill(T.clip, { au: c.A_upper, al: c.A_lower, bu: c.B_upper, bl: c.B_lower }) : T.noclip);
      if (p.shocks.length) lines.push(U.fill(T.shock, { s: f(p.shocks[0].size), who: p.shocks[0].actor, t: p.shocks[0].t }));
      U.out("cs-result", lines.join(" "));
      drawSeries(r); drawPhase(r); drawGraph(p, r); drawSens(p, r); drawTable(r);
    }

    function exportMeta() { return U.meta("conflict_feedback_scenarios", VERSION, { base_model: "lab/conflict-feedback", params: last.params }); }
    box.querySelectorAll("input, select").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    document.getElementById("cs-reset").addEventListener("click", function () { reset(); stored = null; draw(); });
    document.getElementById("cs-store").addEventListener("click", function () {
      if (!last) return;
      stored = { params: last.params, path: last.result.path };
      draw();
      U.out("cs-result", T.stored + " " + document.getElementById("cs-result").textContent);
    });
    document.getElementById("cs-export-json").addEventListener("click", function () {
      if (!last) return;
      var r = last.result;
      U.download("ppir-conflict-scenario.json", "application/json", JSON.stringify({ meta: exportMeta(), linear: r.linear,
        clipping: r.clipping, direction: r.direction, path: r.path, comparison: stored }, null, 1));
    });
    document.getElementById("cs-export-csv").addEventListener("click", function () {
      if (!last) return;
      var rows = [["t", "A", "B", "compare_A", "compare_B"]];
      last.result.path.forEach(function (x, t) { var c = stored && stored.path[t]; rows.push([t, x[0], x[1], c ? c[0] : "", c ? c[1] : ""]); });
      U.download("ppir-conflict-scenario.csv", "text/csv", U.csvWithMeta(exportMeta(), rows));
    });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
