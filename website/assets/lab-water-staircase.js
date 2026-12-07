/* Water Staircase Lab, browser tool (FSRI-TOOL-WATER-STAIRCASE). Synthetic demonstration.
   Port of lab/water-staircase/model.py; website/tests/test_water_staircase.py checks it against
   lab/water-staircase/reference_results.json. Runs only in the browser; nothing is sent or stored. */
(function (root) {
  "use strict";

  function saddleNode(mu) {
    if (mu > 0) {
      var s = Math.sqrt(mu);
      return { mu: mu, equilibria: [{ q: s, derivative: -2 * s, stable: true }, { q: -s, derivative: 2 * s, stable: false }],
        recovery_time: 1 / (2 * s) };
    }
    if (mu === 0) return { mu: 0, equilibria: [{ q: 0, derivative: 0, stable: null }], recovery_time: null };
    return { mu: mu, equilibria: [], recovery_time: null };
  }

  function saddlePath(mu, q0, dt, steps, bound) {
    dt = dt === undefined ? 0.01 : dt; steps = steps === undefined ? 2000 : steps; bound = bound === undefined ? 10 : bound;
    var q = q0, out = [q0];
    for (var i = 0; i < steps; i++) {
      q = q + dt * (mu - q * q);
      out.push(q);
      if (Math.abs(q) > bound) break;
    }
    return out;
  }

  function cbrt(x) { return (x < 0 ? -1 : 1) * Math.pow(Math.abs(x), 1 / 3); }

  function cuspRoots(a, b) {
    var disc = -4 * Math.pow(a, 3) - 27 * b * b;
    if (a === 0 && b === 0) return [0];
    if (disc > 0) {
      var m = 2 * Math.sqrt(-a / 3);
      var arg = Math.max(-1, Math.min(1, 3 * b / (a * m)));
      var th = Math.acos(arg) / 3, out = [];
      for (var k = 0; k < 3; k++) out.push(m * Math.cos(th - 2 * Math.PI * k / 3));
      return out.sort(function (x, y) { return x - y; });
    }
    if (disc === 0) {
      var p = 3 * b / a, d = -3 * b / (2 * a);
      return p === d ? [p] : [p, d].sort(function (x, y) { return x - y; });
    }
    var s = Math.sqrt(-disc / 108);
    return [cbrt(-b / 2 + s) + cbrt(-b / 2 - s)];
  }

  function cusp(a, b) {
    var disc = -4 * Math.pow(a, 3) - 27 * b * b;
    var eq = cuspRoots(a, b).map(function (q) {
      var d = -(3 * q * q + a);
      return { q: q, derivative: d, stable: d < 0 ? true : (d > 0 ? false : null),
        potential: Math.pow(q, 4) / 4 + a * q * q / 2 + b * q };
    });
    return { a: a, b: b, discriminant: disc, equilibria: eq };
  }

  function foldPoints(a) {
    if (a >= 0) return null;
    var v = 2 * Math.pow(-a / 3, 1.5);
    return [-v, v];
  }

  var model = { saddleNode: saddleNode, saddlePath: saddlePath, cuspRoots: cuspRoots, cusp: cusp, foldPoints: foldPoints };
  if (typeof module !== "undefined" && module.exports) module.exports = model;
  if (typeof document === "undefined") return;

  /* ---------- page ---------- */
  var SVG = "http://www.w3.org/2000/svg";
  function el(name, attrs, parent) {
    var n = document.createElementNS(SVG, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  function plot(svg, xs, ys, points, xlabel, ylabel) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var W = 480, H = 260, L = 44, R = 12, T = 12, B = 34;
    var xmin = xs[0], xmax = xs[xs.length - 1];
    // Always include y = 0 so the zero line, where the equilibria lie, stays visible when the curve is entirely above or below it.
    var ymin = Math.min(0, Math.min.apply(null, ys)), ymax = Math.max(0, Math.max.apply(null, ys));
    if (ymax - ymin < 1e-9) { ymin -= 1; ymax += 1; }
    var pad = (ymax - ymin) * 0.08; ymin -= pad; ymax += pad;
    function X(x) { return L + (x - xmin) / (xmax - xmin) * (W - L - R); }
    function Y(y) { return T + (ymax - y) / (ymax - ymin) * (H - T - B); }
    el("rect", { x: L, y: T, width: W - L - R, height: H - T - B, "class": "ws-frame" }, svg);
    if (ymin <= 0 && ymax >= 0) el("line", { x1: L, x2: W - R, y1: Y(0), y2: Y(0), "class": "ws-axis" }, svg);
    if (xmin < 0 && xmax > 0) el("line", { x1: X(0), x2: X(0), y1: T, y2: H - B, "class": "ws-axis" }, svg);
    var d = xs.map(function (x, i) { return (i ? "L" : "M") + X(x).toFixed(1) + " " + Y(ys[i]).toFixed(1); }).join(" ");
    el("path", { d: d, "class": "ws-curve" }, svg);
    points.forEach(function (p) {
      el("circle", { cx: X(p.x), cy: Y(p.y), r: 5, "class": p.stable === true ? "ws-stable" : (p.stable === false ? "ws-unstable" : "ws-degenerate") }, svg);
    });
    var t1 = el("text", { x: W - R, y: H - 8, "text-anchor": "end", "class": "ws-label" }, svg); t1.textContent = xlabel;
    var t2 = el("text", { x: L + 4, y: T + 14, "class": "ws-label" }, svg); t2.textContent = ylabel;
  }

  function range(a, b, n) { var out = []; for (var i = 0; i <= n; i++) out.push(a + (b - a) * i / n); return out; }

  function init() {
    var box = document.getElementById("ws-tool");
    if (!box) return;
    var lang = document.body.getAttribute("data-lang") === "sv" ? "sv-SE" : "en-GB";
    var T = JSON.parse(box.getAttribute("data-text"));
    function fmt(x) { return x === null ? "–" : x.toLocaleString(lang, { maximumFractionDigits: 4 }); }
    function stab(s) { return s === true ? T.stable : (s === false ? T.unstable : T.degenerate); }
    function val(id) { return parseFloat(document.getElementById(id).value); }
    function out(id, v) { var n = document.getElementById(id); if (n) n.textContent = v; }

    function drawSaddle() {
      var mu = val("ws-mu"), q0 = val("ws-q0");
      out("ws-mu-out", fmt(mu)); out("ws-q0-out", fmt(q0));
      var r = saddleNode(mu);
      var qs = range(-2, 2, 200);
      plot(document.getElementById("ws-saddle-plot"), qs, qs.map(function (q) { return mu - q * q; }),
        r.equilibria.map(function (e) { return { x: e.q, y: 0, stable: e.stable }; }), "q", "dq/dt");
      var lines = r.equilibria.map(function (e) { return "q = " + fmt(e.q) + ": f′(q) = " + fmt(e.derivative) + " (" + stab(e.stable) + ")"; });
      if (!lines.length) lines.push(T.no_equilibrium);
      if (r.recovery_time !== null) lines.push(T.recovery + ": " + fmt(r.recovery_time));
      var p = saddlePath(mu, q0);
      lines.push(Math.abs(p[p.length - 1]) > 10 ? T.path_left.replace("{n}", String(p.length - 1))
        : T.path_end.replace("{q}", fmt(p[p.length - 1])));
      out("ws-saddle-result", lines.join(" · "));
    }

    function drawCusp() {
      var a = val("ws-a"), b = val("ws-b");
      out("ws-a-out", fmt(a)); out("ws-b-out", fmt(b));
      var r = cusp(a, b);
      var qs = range(-2.5, 2.5, 250);
      plot(document.getElementById("ws-cusp-plot"), qs, qs.map(function (q) { return Math.pow(q, 4) / 4 + a * q * q / 2 + b * q; }),
        r.equilibria.map(function (e) { return { x: e.q, y: e.potential, stable: e.stable }; }), "q", "U(q)");
      var lines = ["Δ = " + fmt(r.discriminant)];
      r.equilibria.forEach(function (e) { lines.push("q = " + fmt(e.q) + " (" + stab(e.stable) + ")"); });
      var f = foldPoints(a);
      lines.push(f ? T.folds.replace("{lo}", fmt(f[0])).replace("{hi}", fmt(f[1])) : T.no_folds);
      out("ws-cusp-result", lines.join(" · "));
    }

    ["ws-mu", "ws-q0"].forEach(function (id) { document.getElementById(id).addEventListener("input", drawSaddle); });
    ["ws-a", "ws-b"].forEach(function (id) { document.getElementById(id).addEventListener("input", drawCusp); });
    box.hidden = false;
    var nojs = document.querySelector(".ws-nojs"); if (nojs) nojs.hidden = true;
    drawSaddle(); drawCusp();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})(this);
