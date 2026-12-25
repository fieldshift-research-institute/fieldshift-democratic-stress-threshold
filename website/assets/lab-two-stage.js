/* Two-stage resilience lab, browser tool (FSRI-TOOL-TWO-STAGE, FSRI-DEM-004). Synthetic demonstration only.
   Port of lab/two-stage-resilience/model.py; website/tests/test_two_stage.py checks it against
   lab/two-stage-resilience/reference_results.json. Everything runs in this browser; nothing is sent or stored. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var LABEL = "SYNTHETIC DEMONSTRATION: not real countries, not a result of FSRI-DEM-004";
  var DEFAULTS = { n: 300, rate: 0.05, flag_share: 0.5, noise1: 0.6, mix: 1.0, signal: 0.8, seed: 2026 };
  var LIMITS = { n: [50, 2000], rate: [0.01, 0.3], flag_share: [0.05, 1.0], noise1: [0.0, 3.0], mix: [0.0, 3.0],
                 signal: [0.0, 3.0], seed: [0, 999999] };
  var LEVELS = ["risk", "decline", "stressed"];

  /* mulberry32, identical to model.py */
  function Rng(seed) { this.s = seed >>> 0; }
  Rng.prototype.u = function () {
    this.s = (this.s + 0x6D2B79F5) >>> 0;
    var a = this.s;
    var t = Math.imul(a ^ (a >>> 15), 1 | a) >>> 0;
    t = ((t + (Math.imul(t ^ (t >>> 7), 61 | t) >>> 0)) >>> 0) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  Rng.prototype.z = function () {
    var s = 0.0;
    for (var i = 0; i < 12; i++) s += this.u();
    return s - 6.0;
  };

  function validate(p) {
    var out = {}, k;
    for (k in DEFAULTS) out[k] = DEFAULTS[k];
    for (k in p) {
      if (!Object.prototype.hasOwnProperty.call(DEFAULTS, k)) throw new Error("unknown parameter " + k);
      var v = p[k];
      if (typeof v !== "number" || !isFinite(v)) throw new Error(k + " must be a finite number");
      if (v < LIMITS[k][0] || v > LIMITS[k][1]) throw new Error(k + " must be between " + LIMITS[k][0] + " and " + LIMITS[k][1]);
      out[k] = v;
    }
    ["n", "seed"].forEach(function (key) {
      if (out[key] !== Math.floor(out[key])) throw new Error(key + " must be an integer");
    });
    return out;
  }

  function top(values, k) {
    var order = values.map(function (_, i) { return i; });
    order.sort(function (a, b) { return values[b] - values[a] || a - b; });
    var set = {};
    for (var i = 0; i < k; i++) set[order[i]] = true;
    return set;
  }

  function world(p, seed) {
    var n = p.n, r = new Rng(seed), f = [], g = [], ey = [], e1 = [], v = [[], [], [], []], i, j;
    for (i = 0; i < n; i++) {
      f.push(r.z()); g.push(r.z()); ey.push(r.z()); e1.push(r.z());
      for (j = 0; j < 4; j++) v[j].push(r.z());
    }
    var kEvents = Math.max(1, Math.floor(p.rate * n + 0.5)), kFlag = Math.max(1, Math.floor(p.flag_share * n + 0.5));
    var ySet = top(f.map(function (x, k) { return x + p.mix * g[k] + 0.5 * ey[k]; }), kEvents);
    var s1 = f.map(function (x, k) { return x + p.noise1 * e1[k]; });
    var flag = top(s1, kFlag);
    var vars = [0, 1, 2, 3].map(function (jj) { return g.map(function (x, k) { return p.signal * x + v[jj][k]; }); });
    var idx = [];
    for (i = 0; i < n; i++) if (flag[i]) idx.push(i);
    var zs = [];
    for (j = 0; j < 4; j++) {
      var m = 0, xs = idx.map(function (k) { return vars[j][k]; });
      for (i = 0; i < xs.length; i++) m += xs[i];
      m = m / xs.length;
      var vv = 0;
      for (i = 0; i < xs.length; i++) vv += (xs[i] - m) * (xs[i] - m);
      vv = vv / xs.length;
      var sd = vv > 0 ? Math.sqrt(vv) : 1.0, zj = {};
      for (i = 0; i < idx.length; i++) zj[idx[i]] = (vars[j][idx[i]] - m) / sd;
      zs.push(zj);
    }
    var s2 = {};
    idx.forEach(function (k) { s2[k] = (zs[0][k] + zs[1][k] + zs[2][k] + zs[3][k]) / 4.0; });
    var y = [], fl = [];
    for (i = 0; i < n; i++) { y.push(ySet[i] ? 1 : 0); fl.push(flag[i] ? 1 : 0); }
    return { y: y, s1: s1, flag: fl, s2: s2 };
  }

  function thresholdFor(pos, share) {
    if (!pos.length) return null;
    var s = pos.slice().sort(function (a, b) { return a - b; });
    return s[Math.floor((1.0 - share) * s.length + 1e-12)];
  }

  function avgPrecision(scores, ys) {
    var order = scores.map(function (_, i) { return i; });
    order.sort(function (a, b) { return scores[b] - scores[a] || a - b; });
    var total = 0, hits = 0, s = 0.0, i;
    for (i = 0; i < ys.length; i++) total += ys[i];
    if (!total) return null;
    for (i = 0; i < order.length; i++) if (ys[order[i]]) { hits += 1; s += hits / (i + 1); }
    return s / total;
  }

  function level(s, hi, lo) { return s >= hi ? "risk" : (s >= lo ? "decline" : "stressed"); }

  function evaluate(w, hi, lo) {
    var n = w.y.length, events = 0, flagged = [], i;
    for (i = 0; i < n; i++) { events += w.y[i]; if (w.flag[i]) flagged.push(i); }
    var caught = 0;
    flagged.forEach(function (k) { caught += w.y[k]; });
    var levels = {};
    LEVELS.forEach(function (name) {
      var members = flagged.filter(function (k) { return level(w.s2[k], hi, lo) === name; });
      var ev = 0;
      members.forEach(function (k) { ev += w.y[k]; });
      levels[name] = { n: members.length, events: ev, ppv: members.length ? ev / members.length : null };
    });
    var ys = flagged.map(function (k) { return w.y[k]; }), stable = flagged.length - caught, spec = {};
    [["at_0_80", hi], ["at_0_95", lo]].forEach(function (pair) {
      var fp = 0, tp = 0;
      flagged.forEach(function (k) {
        if (w.s2[k] >= pair[1]) { if (w.y[k]) tp += 1; else fp += 1; }
      });
      spec[pair[0]] = { sensitivity_within_flagged: caught ? tp / caught : null,
                        specificity_within_flagged: stable ? (stable - fp) / stable : null };
    });
    return {
      n: n, events: events, flagged: flagged.length, events_flagged: caught,
      screen_sensitivity: events ? caught / events : null,
      screen_specificity: (n - events - (flagged.length - caught)) / (n - events),
      base_rate_flagged: caught / flagged.length, levels: levels,
      avg_precision_s2: avgPrecision(flagged.map(function (k) { return w.s2[k]; }), ys),
      avg_precision_s1: avgPrecision(flagged.map(function (k) { return w.s1[k]; }), ys),
      fixed_sensitivity: spec
    };
  }

  function run(params) {
    var p = validate(params || {});
    var cal = world(p, p.seed), test = world(p, p.seed + 1), pos = [];
    Object.keys(cal.s2).forEach(function (k) { if (cal.y[k]) pos.push(cal.s2[k]); });
    var hi = thresholdFor(pos, 0.80), lo = thresholdFor(pos, 0.95);
    if (hi === null) return { params: p, label: LABEL, status: "NO_CALIBRATION_EVENTS" };
    return { params: p, label: LABEL, status: "OK", tau_hi: hi, tau_lo: lo,
             calibration: evaluate(cal, hi, lo), test: evaluate(test, hi, lo), _test_world: test };
  }

  var core = { VERSION: VERSION, LABEL: LABEL, DEFAULTS: DEFAULTS, Rng: Rng, run: run, validate: validate };
  if (typeof module !== "undefined" && module.exports) module.exports = core;
  if (typeof document === "undefined") return;

  /* ------------------------------------------------------------------------------------------ page (browser) */
  var NS = "http://www.w3.org/2000/svg";
  function byId(id) { return document.getElementById(id); }

  function init() {
    var box = byId("ts-tool");
    if (!box) return;
    var T = JSON.parse(box.getAttribute("data-text"));
    var sv = document.documentElement.lang === "sv";
    function fmt(x, d) {
      if (x === null || x === undefined) return "–";
      var s = x.toFixed(d === undefined ? 3 : d);
      return sv ? s.replace(".", ",").replace("-", "−") : s.replace("-", "−");
    }
    var keys = ["n", "rate", "flag_share", "noise1", "mix", "signal"];
    function params() {
      var p = {};
      keys.forEach(function (k) { p[k] = Number(byId("ts-" + k).value); });
      p.seed = Number(byId("ts-seed").value);
      return p;
    }
    function el(name, attrs, text) {
      var e = document.createElementNS(NS, name);
      for (var a in attrs) e.setAttribute(a, attrs[a]);
      if (text !== undefined) e.textContent = text;
      return e;
    }
    function plot(res) {
      var svg = byId("ts-plot"), w = res._test_world;
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      var W = 520, H = 300, L = 46, R = 12, Tp = 12, B = 34, xs = [], ys = [];
      Object.keys(w.s2).forEach(function (k) { xs.push(w.s1[k]); ys.push(w.s2[k]); });
      var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
      if (x1 === x0) x1 = x0 + 1; if (y1 === y0) y1 = y0 + 1;
      function X(v) { return L + (v - x0) / (x1 - x0) * (W - L - R); }
      function Y(v) { return H - B - (v - y0) / (y1 - y0) * (H - Tp - B); }
      svg.appendChild(el("rect", { x: L, y: Tp, width: W - L - R, height: H - Tp - B, "class": "ws-frame" }));
      [[res.tau_hi, T.tau_hi], [res.tau_lo, T.tau_lo]].forEach(function (pair) {
        if (pair[0] < y0 || pair[0] > y1) return;
        svg.appendChild(el("line", { x1: L, x2: W - R, y1: Y(pair[0]), y2: Y(pair[0]), "class": "ws-axis" }));
        svg.appendChild(el("text", { x: W - R - 4, y: Y(pair[0]) - 4, "text-anchor": "end", "class": "ws-label" }, pair[1]));
      });
      Object.keys(w.s2).forEach(function (k) {
        var ev = w.y[k] === 1;
        svg.appendChild(el("circle", { cx: X(w.s1[k]), cy: Y(w.s2[k]), r: ev ? 5 : 3,
                                       "class": ev ? "ws-unstable" : "ws-stable", "fill-opacity": ev ? 1 : 0.45 }));
      });
      svg.appendChild(el("text", { x: (L + W - R) / 2, y: H - 8, "text-anchor": "middle", "class": "ws-label" }, T.x_axis));
      svg.appendChild(el("text", { x: 14, y: (Tp + H - B) / 2, "text-anchor": "middle", "class": "ws-label",
                                   transform: "rotate(-90 14 " + (Tp + H - B) / 2 + ")" }, T.y_axis));
    }
    function show() {
      var status = byId("ts-status"), res;
      try { res = run(params()); } catch (e) { status.textContent = T.invalid + " " + e.message; return; }
      if (res.status !== "OK") { status.textContent = T.no_events; byId("ts-results").hidden = true; return; }
      var t = res.test, body = byId("ts-levels-body");
      while (body.firstChild) body.removeChild(body.firstChild);
      LEVELS.forEach(function (name) {
        var lv = t.levels[name], tr = document.createElement("tr"), th = document.createElement("th");
        th.scope = "row"; th.textContent = T.levels[name]; tr.appendChild(th);
        [String(lv.n), String(lv.events), fmt(lv.ppv)].forEach(function (c) {
          var td = document.createElement("td"); td.textContent = c; tr.appendChild(td);
        });
        body.appendChild(tr);
      });
      var lines = [
        T.screen.replace("{caught}", t.events_flagged).replace("{events}", t.events).replace("{flagged}", t.flagged)
          .replace("{n}", t.n).replace("{spec}", fmt(t.screen_specificity)),
        T.base.replace("{base}", fmt(t.base_rate_flagged)),
        T.ap.replace("{s2}", fmt(t.avg_precision_s2)).replace("{s1}", fmt(t.avg_precision_s1)),
        T.fixed.replace("{sens}", fmt(t.fixed_sensitivity.at_0_80.sensitivity_within_flagged))
          .replace("{spec}", fmt(t.fixed_sensitivity.at_0_80.specificity_within_flagged))
      ];
      var ul = byId("ts-summary");
      while (ul.firstChild) ul.removeChild(ul.firstChild);
      lines.forEach(function (s) { var li = document.createElement("li"); li.textContent = s; ul.appendChild(li); });
      plot(res);
      byId("ts-results").hidden = false;
      status.textContent = T.done;
    }
    function showValue(k) {
      var v = byId("ts-" + k).value;
      byId("ts-" + k + "-out").textContent = sv ? v.replace(".", ",") : v;
    }
    keys.forEach(function (k) {
      byId("ts-" + k).addEventListener("input", function () { showValue(k); });
      showValue(k);
    });
    byId("ts-run").addEventListener("click", show);
    byId("ts-reset").addEventListener("click", function () {
      keys.forEach(function (k) { byId("ts-" + k).value = DEFAULTS[k]; showValue(k); });
      byId("ts-seed").value = DEFAULTS.seed;
      show();
    });
    box.hidden = false;
    var nojs = document.querySelector(".ws-nojs"); if (nojs) nojs.hidden = true;
    show();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
