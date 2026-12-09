/* Mandate vs power, browser simulator (FSRI-B39, preview only).
   Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
   real-world political actors. The power indices come from the existing, unchanged FSRI-B31 tool
   (lab-power-index.js, checked against lab/power-index/reference_results.json). This file adds the list of
   minimal winning coalitions under the chosen restrictions, a comparison between two time points and export.
   Bargaining power is not modelled and is shown as such. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var base = null;
  if (typeof window !== "undefined" && window.FSRIPPIR && window.FSRIPPIR.takeModel) base = window.FSRIPPIR.takeModel();
  else if (typeof require === "function") base = require("./lab-power-index.js");

  function compatible(mask, forbidden) {
    for (var k = 0; k < forbidden.length; k++) if ((mask >> forbidden[k][0] & 1) && (mask >> forbidden[k][1] & 1)) return false;
    return true;
  }

  /* Compatible coalitions that reach the quota by seats, and the minimal ones among them (every member needed). */
  function coalitions(weights, quota, forbidden) {
    var n = weights.length, all = [], minimal = [];
    if (n < 1 || n > 10) throw new Error("between 1 and 10 players");
    if (!(quota > 0) || weights.some(function (w) { return !(w >= 0); })) throw new Error("quota must be positive and weights non-negative");
    for (var m = 1; m < (1 << n); m++) {
      var w = 0, i;
      for (i = 0; i < n; i++) if (m >> i & 1) w += weights[i];
      if (w < quota || !compatible(m, forbidden || [])) continue;
      all.push(m);
      var isMin = true;
      for (i = 0; i < n; i++) if ((m >> i & 1) && w - weights[i] >= quota) { isMin = false; break; }
      if (isMin) minimal.push(m);
    }
    var membership = weights.map(function (_w, i) { return all.filter(function (m) { return m >> i & 1; }).length; });
    return { winning: all, minimal: minimal, membership: membership };
  }

  function analyse(weights, quotaShare, forbidden) {
    var total = weights.reduce(function (a, b) { return a + b; }, 0);
    if (!(total > 0)) throw new Error("no seats");
    var quota = total * quotaShare;
    var withR = base.indices(weights, quota, forbidden), without = base.indices(weights, quota, []);
    var c = coalitions(weights, quota, forbidden);
    return { total: total, quota: quota, indices: withR, unrestricted: without, coalitions: c, bargaining_power: null };
  }

  var model = { VERSION: VERSION, coalitions: coalitions, analyse: analyse };
  if (typeof module !== "undefined" && module.exports) { module.exports = model; return; }
  if (typeof document === "undefined") return;

  var NAMES = "ABCDEF";

  function init() {
    var U = window.FSRIPPIR, box = document.getElementById("mp-tool");
    if (!U || !box || !base) return;
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), last = null, stored = null;
    var compareEmpty = document.getElementById("mp-compare").textContent;
    function pct(x) { return U.fmt(100 * x, lang, 1) + " %"; }

    function draw() {
      var weights = [0, 1, 2, 3, 4, 5].map(function (i) { var v = Math.round(U.num("mp-w" + i)); U.out("mp-w" + i + "-out", String(v)); return v; });
      var q = U.num("mp-quota");
      U.out("mp-quota-out", String(q) + " %");
      var forbidden = [];
      box.querySelectorAll("input[data-pair]").forEach(function (n) {
        if (n.checked) forbidden.push(n.getAttribute("data-pair").split("-").map(Number));
      });
      var svg = document.getElementById("mp-plot"), tbody = document.querySelector("#mp-table tbody"), ul = document.getElementById("mp-coalitions");
      U.clear(svg, true); U.clear(tbody); U.clear(ul);
      if (!(weights.reduce(function (a, b) { return a + b; }, 0) > 0)) { U.out("mp-result", T.no_weight); last = null; return; }
      var r = analyse(weights, q / 100, forbidden), I = r.indices;
      last = { weights: weights, quota_share: q / 100, forbidden: forbidden, result: r };
      var W = 480, H = 260, L = 36, top = 12, B = 28, group = (W - L - 12) / 6, bw = group / 4;
      var max = Math.max(0.5, Math.max.apply(null, I.weight_share.concat(I.banzhaf, I.shapley_shubik)));
      function Y(x) { return top + (1 - x / max) * (H - top - B); }
      U.svg("rect", { x: L, y: top, width: W - L - 12, height: H - top - B, "class": "ws-frame" }, svg);
      [["weight_share", "pi-bar-seat"], ["banzhaf", "pi-bar-bz"], ["shapley_shubik", "pi-bar-ss"]].forEach(function (s, k) {
        I[s[0]].forEach(function (x, j) {
          U.svg("rect", { x: (L + j * group + (k + 0.5) * bw).toFixed(1), y: Y(x).toFixed(1), width: (bw - 1).toFixed(1), height: (Y(0) - Y(x)).toFixed(1), "class": s[1] }, svg);
        });
      });
      for (var j = 0; j < 6; j++) {
        var t = U.svg("text", { x: L + j * group + group / 2, y: H - 8, "text-anchor": "middle", "class": "ws-label" }, svg);
        t.textContent = NAMES[j];
      }
      if (!r.coalitions.winning.length) U.out("mp-result", T.no_majority);
      else {
        var msg = U.fill(T.result, { n: r.coalitions.winning.length });
        if (I.dummies.length) msg += " " + U.fill(T.dummy, { p: I.dummies.map(function (i) { return NAMES[i]; }).join(", ") });
        U.out("mp-result", msg);
      }
      for (var i = 0; i < 6; i++) {
        var tr = U.html("tr", null, tbody);
        U.html("th", T.actor + " " + NAMES[i], tr, { scope: "row" });
        [pct(I.weight_share[i]), String(I.swings[i]), pct(I.banzhaf[i]), pct(I.shapley_shubik[i]), pct(r.unrestricted.banzhaf[i]),
         String(r.coalitions.membership[i]), T.not_modelled].forEach(function (v) { U.html("td", v, tr); });
      }
      if (!r.coalitions.minimal.length) U.html("li", T.none, ul);
      r.coalitions.minimal.forEach(function (m) {
        var members = [], seats = 0;
        for (var i = 0; i < 6; i++) if (m >> i & 1) { members.push(NAMES[i]); seats += weights[i]; }
        U.html("li", members.join(" + ") + " (" + seats + ")", ul);
      });
      if (stored) {
        var list = I.banzhaf.map(function (b, i) {
          var d = 100 * (b - stored.banzhaf[i]);
          return NAMES[i] + " " + (d > 0 ? "+" : "") + U.fmt(d, lang, 1) + " pp";
        });
        U.out("mp-compare", U.fill(T.compare, { list: list.join(", ") }));
      }
    }

    function exportMeta() { return U.meta("mandate_vs_power", VERSION, { base_model: "lab/power-index", bargaining_power: "NOT_MODELLED" }); }
    box.querySelectorAll("input").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    document.getElementById("mp-reset").addEventListener("click", function () { reset(); stored = null; U.out("mp-compare", compareEmpty); draw(); });
    document.getElementById("mp-store").addEventListener("click", function () {
      if (!last) return;
      stored = { banzhaf: last.result.indices.banzhaf.slice(), weights: last.weights.slice() };
      U.out("mp-compare", T.stored);
    });
    document.getElementById("mp-export-json").addEventListener("click", function () {
      if (!last) return;
      var r = last.result;
      U.download("ppir-mandate-vs-power.json", "application/json", JSON.stringify({ meta: exportMeta(), weights: last.weights,
        quota_share: last.quota_share, forbidden_pairs: last.forbidden, indices: r.indices, banzhaf_without_restrictions: r.unrestricted.banzhaf,
        minimal_winning_coalitions: r.coalitions.minimal.map(function (m) { return NAMES.split("").filter(function (_n, i) { return m >> i & 1; }); }),
        bargaining_power: null, time_point_1: stored }, null, 1));
    });
    document.getElementById("mp-export-csv").addEventListener("click", function () {
      if (!last) return;
      var r = last.result, rows = [["actor", "seats", "seat_share", "swings", "banzhaf", "shapley_shubik", "banzhaf_without_restrictions", "in_possible_majorities", "bargaining_power"]];
      for (var i = 0; i < 6; i++) rows.push([NAMES[i], last.weights[i], r.indices.weight_share[i], r.indices.swings[i], r.indices.banzhaf[i],
        r.indices.shapley_shubik[i], r.unrestricted.banzhaf[i], r.coalitions.membership[i], "NOT_MODELLED"]);
      U.download("ppir-mandate-vs-power.csv", "text/csv", U.csvWithMeta(exportMeta(), rows));
    });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
