/* Mandate vs power, browser tool (FSRI-TOOL-POWER-INDEX). Synthetic demonstration model.
   Port of lab/power-index/model.py; website/tests/test_ppir_tools.py checks it against
   lab/power-index/reference_results.json. Runs only in the browser; nothing is sent or stored. */
(function () {
  "use strict";

  function compatible(mask, forbidden) {
    for (var k = 0; k < forbidden.length; k++) {
      var i = forbidden[k][0], j = forbidden[k][1];
      if ((mask >> i & 1) && (mask >> j & 1)) return false;
    }
    return true;
  }

  function valueTable(weights, quota, forbidden) {
    var n = weights.length, full = 1 << n, wsum = new Array(full), win = new Array(full), m, k, low;
    if (n < 1 || n > 10) throw new Error("between 1 and 10 players");
    if (!(quota > 0) || weights.some(function (w) { return w < 0; })) throw new Error("quota must be positive and weights non-negative");
    wsum[0] = 0;
    for (m = 1; m < full; m++) { low = m & -m; wsum[m] = wsum[m ^ low] + weights[31 - Math.clz32(low)]; }
    for (m = 0; m < full; m++) win[m] = (wsum[m] >= quota && compatible(m, forbidden)) ? 1 : 0;
    for (m = 0; m < full; m++) {
      if (win[m]) continue;
      k = m;
      while (k) { low = k & -k; if (win[m ^ low]) { win[m] = 1; break; } k ^= low; }
    }
    return win;
  }

  function popcount(m) { var c = 0; while (m) { m &= m - 1; c++; } return c; }

  function indices(weights, quota, forbidden) {
    forbidden = (forbidden || []).map(function (p) { return p[0] < p[1] ? [p[0], p[1]] : [p[1], p[0]]; });
    var n = weights.length, v = valueTable(weights, quota, forbidden), fact = [1], i, m;
    for (i = 1; i <= n; i++) fact.push(fact[i - 1] * i);
    var swings = [], shapley = [];
    for (i = 0; i < n; i++) { swings.push(0); shapley.push(0); }
    for (m = 0; m < (1 << n); m++) {
      var size = popcount(m);
      for (i = 0; i < n; i++) {
        if (m >> i & 1) continue;
        var gain = v[m | (1 << i)] - v[m];
        if (gain) { swings[i] += gain; shapley[i] += fact[size] * fact[n - size - 1] / fact[n] * gain; }
      }
    }
    var total = swings.reduce(function (a, b) { return a + b; }, 0);
    var wtot = weights.reduce(function (a, b) { return a + b; }, 0);
    return {
      weights: weights.slice(), quota: quota, forbidden: forbidden,
      grand_coalition_wins: v[(1 << n) - 1] === 1,
      weight_share: weights.map(function (w) { return wtot ? w / wtot : 0; }),
      swings: swings,
      banzhaf: swings.map(function (s) { return total ? s / total : 0; }),
      shapley_shubik: shapley,
      dummies: swings.map(function (s, j) { return s === 0 ? j : -1; }).filter(function (j) { return j >= 0; })
    };
  }

  var model = { indices: indices, valueTable: valueTable };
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
  var NAMES = "ABCDEFGH";

  function init() {
    var box = document.getElementById("pi-tool");
    if (!box) return;
    var lang = document.body.getAttribute("data-lang") === "sv" ? "sv-SE" : "en-GB";
    var T = JSON.parse(box.getAttribute("data-text"));
    function pct(x) { return (100 * x).toLocaleString(lang, { maximumFractionDigits: 1 }) + " %"; }
    function val(id) { return parseFloat(document.getElementById(id).value); }
    function out(id, v) { var n = document.getElementById(id); if (n) n.textContent = v; }

    function draw() {
      var weights = [], i;
      for (i = 0; i < 6; i++) { weights.push(val("pi-w" + i)); out("pi-w" + i + "-out", String(weights[i])); }
      var quotaPct = val("pi-quota"); out("pi-quota-out", quotaPct + " %");
      var wtot = weights.reduce(function (a, b) { return a + b; }, 0);
      var forbidden = [];
      box.querySelectorAll("input[data-pair]").forEach(function (c) {
        if (c.checked) forbidden.push(c.getAttribute("data-pair").split("-").map(Number));
      });
      var svg = document.getElementById("pi-plot");
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      if (wtot <= 0) { out("pi-result", T.no_weight); return; }
      var r = indices(weights, quotaPct / 100 * wtot, forbidden);
      var W = 480, H = 260, L = 34, B = 34, top = 12, gw = (W - L - 12) / 6, bw = gw / 4;
      var max = Math.max.apply(null, r.weight_share.concat(r.banzhaf, r.shapley_shubik, [0.01]));
      function Y(x) { return top + (1 - x / max) * (H - top - B); }
      el("rect", { x: L, y: top, width: W - L - 12, height: H - top - B, "class": "ws-frame" }, svg);
      [["weight_share", "pi-bar-seat"], ["banzhaf", "pi-bar-bz"], ["shapley_shubik", "pi-bar-ss"]].forEach(function (s, k) {
        r[s[0]].forEach(function (x, j) {
          el("rect", { x: L + j * gw + bw * (k + 0.5), y: Y(x), width: bw * 0.9, height: Y(0) - Y(x), "class": s[1] }, svg);
        });
      });
      for (i = 0; i < 6; i++) { var t = el("text", { x: L + i * gw + gw / 2, y: H - 12, "text-anchor": "middle", "class": "ws-label" }, svg); t.textContent = NAMES[i]; }
      var lines = [];
      if (!r.grand_coalition_wins) lines.push(T.no_majority);
      else for (i = 0; i < 6; i++) {
        lines.push(NAMES[i] + ": " + T.seats + " " + pct(r.weight_share[i]) + ", Banzhaf " + pct(r.banzhaf[i]) + ", Shapley–Shubik " + pct(r.shapley_shubik[i]));
      }
      if (r.grand_coalition_wins && r.dummies.length) lines.push(T.dummies.replace("{p}", r.dummies.map(function (j) { return NAMES[j]; }).join(", ")));
      out("pi-result", lines.join(" · "));
    }

    box.querySelectorAll("input").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    box.hidden = false;
    var nojs = document.querySelector(".ws-nojs"); if (nojs) nojs.hidden = true;
    draw();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
