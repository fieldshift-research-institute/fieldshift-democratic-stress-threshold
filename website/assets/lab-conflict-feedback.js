/* Conflict feedback, browser tool (FSRI-TOOL-CONFLICT-FEEDBACK). Synthetic demonstration model.
   Port of lab/conflict-feedback/model.py; website/tests/test_ppir_tools.py checks it against
   lab/conflict-feedback/reference_results.json. Runs only in the browser; nothing is sent or stored. */
(function () {
  "use strict";

  function clip(x) { return x > 1 ? 1 : (x < 0 ? 0 : x); }

  function spectrum(a, b, c, d) {
    var tr = a + c, det = a * c - b * d, disc = tr * tr - 4 * det, lam, s;
    if (disc >= 0) { s = Math.sqrt(disc); lam = [{ re: (tr + s) / 2, im: 0 }, { re: (tr - s) / 2, im: 0 }]; }
    else { s = Math.sqrt(-disc); lam = [{ re: tr / 2, im: s / 2 }, { re: tr / 2, im: -s / 2 }]; }
    var rho = Math.max(Math.hypot(lam[0].re, lam[0].im), Math.hypot(lam[1].re, lam[1].im));
    return { trace: tr, determinant: det, discriminant: disc, eigenvalues: lam, spectral_radius: rho };
  }

  function fixedPoint(a, b, c, d, ua, ub) {
    var det = (1 - a) * (1 - c) - b * d;
    if (Math.abs(det) < 1e-12) return null;
    return [((1 - c) * ua + b * ub) / det, (d * ua + (1 - a) * ub) / det];
  }

  function simulate(a, b, c, d, ua, ub, a0, b0, steps) {
    steps = steps === undefined ? 40 : steps;
    var A = clip(a0), B = clip(b0), path = [[A, B]];
    var clipped = { A_upper: 0, A_lower: 0, B_upper: 0, B_lower: 0, steps_with_clipping: 0 };
    for (var t = 0; t < steps; t++) {
      var ra = a * A + b * B + ua, rb = c * B + d * A + ub, hit = false;
      if (ra > 1) { clipped.A_upper++; hit = true; } else if (ra < 0) { clipped.A_lower++; hit = true; }
      if (rb > 1) { clipped.B_upper++; hit = true; } else if (rb < 0) { clipped.B_lower++; hit = true; }
      if (hit) clipped.steps_with_clipping++;
      A = clip(ra); B = clip(rb);
      path.push([A, B]);
    }
    return { path: path, clipping: clipped };
  }

  function analyse(a, b, c, d, ua, ub, a0, b0, steps) {
    steps = steps === undefined ? 40 : steps;
    var sp = spectrum(a, b, c, d), fp = fixedPoint(a, b, c, d, ua, ub), sim = simulate(a, b, c, d, ua, ub, a0, b0, steps);
    var at = {};
    [1, 5, 10, steps].forEach(function (k) { if (k < sim.path.length) at[String(k)] = sim.path[k]; });
    return {
      trace: sp.trace, determinant: sp.determinant, discriminant: sp.discriminant, eigenvalues: sp.eigenvalues,
      spectral_radius: sp.spectral_radius, linear_stable: sp.spectral_radius < 1, cross_feedback_positive: b > 0 && d > 0,
      fixed_point_unclipped: fp, fixed_point_inside_box: fp !== null && fp.every(function (x) { return x >= 0 && x <= 1; }),
      row_sum_norm: Math.max(Math.abs(a) + Math.abs(b), Math.abs(d) + Math.abs(c)),
      clipping: sim.clipping, path_at: at, path: sim.path
    };
  }

  var model = { clip: clip, spectrum: spectrum, fixedPoint: fixedPoint, simulate: simulate, analyse: analyse };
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

  function init() {
    var box = document.getElementById("cf-tool");
    if (!box) return;
    var lang = document.body.getAttribute("data-lang") === "sv" ? "sv-SE" : "en-GB";
    var T = JSON.parse(box.getAttribute("data-text"));
    function fmt(x) { return x === null ? "–" : x.toLocaleString(lang, { maximumFractionDigits: 3 }); }
    function val(id) { return parseFloat(document.getElementById(id).value); }
    function out(id, v) { var n = document.getElementById(id); if (n) n.textContent = v; }
    var IDS = ["cf-a", "cf-b", "cf-c", "cf-d", "cf-ua", "cf-ub", "cf-a0", "cf-b0"];

    function draw() {
      var p = IDS.map(function (id) { var v = val(id); out(id + "-out", fmt(v)); return v; });
      var r = analyse(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], 40);
      var svg = document.getElementById("cf-plot");
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      var W = 480, H = 260, L = 34, R = 12, top = 12, B = 34, n = r.path.length - 1;
      function X(t) { return L + t / n * (W - L - R); }
      function Y(y) { return top + (1 - y) * (H - top - B); }
      el("rect", { x: L, y: top, width: W - L - R, height: H - top - B, "class": "ws-frame" }, svg);
      [0, 1].forEach(function (k) {
        var dd = r.path.map(function (x, t) { return (t ? "L" : "M") + X(t).toFixed(1) + " " + Y(x[k]).toFixed(1); }).join(" ");
        el("path", { d: dd, "class": k ? "cf-line-b" : "cf-line-a" }, svg);
      });
      var la = el("text", { x: W - R, y: H - 8, "text-anchor": "end", "class": "ws-label" }, svg); la.textContent = "t";
      var lb = el("text", { x: L + 4, y: top + 14, "class": "ws-label" }, svg); lb.textContent = T.legend;
      var ev = r.eigenvalues.map(function (e) { return e.im === 0 ? fmt(e.re) : fmt(e.re) + (e.im > 0 ? " + " : " − ") + fmt(Math.abs(e.im)) + "i"; });
      var lines = [
        "λ = " + ev.join(", "),
        T.rho + " ρ(M) = " + fmt(r.spectral_radius) + " (" + (r.linear_stable ? T.linear_stable : T.linear_unstable) + ")",
        T.fixed + ": " + (r.fixed_point_unclipped ? "(" + fmt(r.fixed_point_unclipped[0]) + ", " + fmt(r.fixed_point_unclipped[1]) + ")" +
          (r.fixed_point_inside_box ? "" : " " + T.outside) : T.no_fixed),
        T.clipping.replace("{n}", String(r.clipping.steps_with_clipping)).replace("{au}", String(r.clipping.A_upper))
          .replace("{al}", String(r.clipping.A_lower)).replace("{bu}", String(r.clipping.B_upper)).replace("{bl}", String(r.clipping.B_lower))
      ];
      if (r.row_sum_norm < 1) lines.push(T.contraction);
      out("cf-result", lines.join(" · "));
    }

    IDS.forEach(function (id) { document.getElementById(id).addEventListener("input", draw); });
    box.hidden = false;
    var nojs = document.querySelector(".ws-nojs"); if (nojs) nojs.hidden = true;
    draw();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
