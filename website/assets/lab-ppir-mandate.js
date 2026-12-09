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

  /* One simulator box: the invented parliament (prefix mp, parties A-F) or a box with real seats
     (data-prefix, data-names and data-source set by the page: the Riksdag 2026 and 2022). */
  function initBox(box) {
    var U = window.FSRIPPIR;
    var P = box.getAttribute("data-prefix") || "mp";
    var NAMES = box.getAttribute("data-names") ? JSON.parse(box.getAttribute("data-names")) : "ABCDEF".split("");
    var N = NAMES.length, SOURCE = box.getAttribute("data-source");
    function $(id) { return document.getElementById(P + "-" + id); }
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), last = null, stored = null;
    var compareEmpty = $("compare").textContent;
    function pct(x) { return U.fmt(100 * x, lang, 1) + " %"; }
    function idx() { var a = []; for (var i = 0; i < N; i++) a.push(i); return a; }

    function draw() {
      var weights = idx().map(function (i) { var v = Math.round(U.num(P + "-w" + i)); U.out(P + "-w" + i + "-out", String(v)); return v; });
      var q = U.num(P + "-quota");
      U.out(P + "-quota-out", String(q) + " %");
      var forbidden = [];
      box.querySelectorAll("input[data-pair]").forEach(function (n) {
        if (n.checked) forbidden.push(n.getAttribute("data-pair").split("-").map(Number));
      });
      var svg = $("plot"), tbody = document.querySelector("#" + P + "-table tbody"), ul = $("coalitions");
      U.clear(svg, true); U.clear(tbody); U.clear(ul);
      if (!(weights.reduce(function (a, b) { return a + b; }, 0) > 0)) { U.out(P + "-result", T.no_weight); last = null; return; }
      var r = analyse(weights, q / 100, forbidden), I = r.indices;
      last = { weights: weights, quota_share: q / 100, forbidden: forbidden, result: r };
      var W = 480, H = 260, L = 36, top = 12, B = 28, group = (W - L - 12) / N, bw = group / 4;
      var max = Math.max(0.5, Math.max.apply(null, I.weight_share.concat(I.banzhaf, I.shapley_shubik)));
      function Y(x) { return top + (1 - x / max) * (H - top - B); }
      U.svg("rect", { x: L, y: top, width: W - L - 12, height: H - top - B, "class": "ws-frame" }, svg);
      [["weight_share", "pi-bar-seat"], ["banzhaf", "pi-bar-bz"], ["shapley_shubik", "pi-bar-ss"]].forEach(function (s, k) {
        I[s[0]].forEach(function (x, j) {
          U.svg("rect", { x: (L + j * group + (k + 0.5) * bw).toFixed(1), y: Y(x).toFixed(1), width: (bw - 1).toFixed(1), height: (Y(0) - Y(x)).toFixed(1), "class": s[1] }, svg);
        });
      });
      for (var j = 0; j < N; j++) {
        var t = U.svg("text", { x: L + j * group + group / 2, y: H - 8, "text-anchor": "middle", "class": "ws-label" }, svg);
        t.textContent = NAMES[j];
      }
      var seats = weights.reduce(function (a, b) { return a + b; }, 0);
      var need = Math.ceil(r.quota - 1e-9);
      if (!r.coalitions.winning.length) U.out(P + "-result", T.no_majority);
      else {
        var msg = U.fill(T.result, { n: r.coalitions.winning.length });
        if (SOURCE && T.real_result) msg = U.fill(T.real_result, { n: r.coalitions.winning.length, need: need, total: seats });
        if (I.dummies.length) msg += " " + U.fill(T.dummy, { p: I.dummies.map(function (i) { return NAMES[i]; }).join(", ") });
        U.out(P + "-result", msg);
      }
      for (var i = 0; i < N; i++) {
        var tr = U.html("tr", null, tbody);
        U.html("th", T.actor + " " + NAMES[i], tr, { scope: "row" });
        [pct(I.weight_share[i]), String(I.swings[i]), pct(I.banzhaf[i]), pct(I.shapley_shubik[i]), pct(r.unrestricted.banzhaf[i]),
         String(r.coalitions.membership[i]), T.not_modelled].forEach(function (v) { U.html("td", v, tr); });
      }
      if (!r.coalitions.minimal.length) U.html("li", T.none, ul);
      r.coalitions.minimal.forEach(function (m) {
        var members = [], seats = 0;
        for (var i = 0; i < N; i++) if (m >> i & 1) { members.push(NAMES[i]); seats += weights[i]; }
        U.html("li", members.join(" + ") + " (" + seats + ")", ul);
      });
      if (stored) {
        var list = I.banzhaf.map(function (b, i) {
          var d = 100 * (b - stored.banzhaf[i]);
          return NAMES[i] + " " + (d > 0 ? "+" : "") + U.fmt(d, lang, 1) + " pp";
        });
        U.out(P + "-compare", U.fill(T.compare, { list: list.join(", ") }));
      }
    }

    function exportMeta() {
      var extra = { base_model: "lab/power-index", bargaining_power: "NOT_MODELLED" };
      if (SOURCE) {
        extra.data_category = "OFFICIAL_SEAT_DISTRIBUTION";
        extra.seat_source = SOURCE;
        extra.label = "Seats: official result. Power indices: arithmetic on the seats, not measured influence or a research finding.";
        extra.empirical_data = "OFFICIAL_SEATS_ONLY";
      }
      return U.meta("mandate_vs_power", VERSION, extra);
    }
    var file = P === "mp" ? "ppir-mandate-vs-power" : "ppir-mandate-vs-power-" + P;
    box.querySelectorAll("input").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    $("reset").addEventListener("click", function () { reset(); stored = null; U.out(P + "-compare", compareEmpty); draw(); });
    $("store").addEventListener("click", function () {
      if (!last) return;
      stored = { banzhaf: last.result.indices.banzhaf.slice(), weights: last.weights.slice() };
      U.out(P + "-compare", T.stored);
    });
    $("export-json").addEventListener("click", function () {
      if (!last) return;
      var r = last.result;
      U.download(file + ".json", "application/json", JSON.stringify({ meta: exportMeta(), actors: NAMES, weights: last.weights,
        quota_share: last.quota_share, forbidden_pairs: last.forbidden, indices: r.indices, banzhaf_without_restrictions: r.unrestricted.banzhaf,
        minimal_winning_coalitions: r.coalitions.minimal.map(function (m) { return NAMES.filter(function (_n, i) { return m >> i & 1; }); }),
        bargaining_power: null, time_point_1: stored }, null, 1));
    });
    $("export-csv").addEventListener("click", function () {
      if (!last) return;
      var r = last.result, rows = [["actor", "seats", "seat_share", "swings", "banzhaf", "shapley_shubik", "banzhaf_without_restrictions", "in_possible_majorities", "bargaining_power"]];
      for (var i = 0; i < N; i++) rows.push([NAMES[i], last.weights[i], r.indices.weight_share[i], r.indices.swings[i], r.indices.banzhaf[i],
        r.indices.shapley_shubik[i], r.unrestricted.banzhaf[i], r.coalitions.membership[i], "NOT_MODELLED"]);
      U.download(file + ".csv", "text/csv", U.csvWithMeta(exportMeta(), rows));
    });
    draw();
  }

  function init() {
    if (!window.FSRIPPIR || !base) return;
    ["mp-tool", "rd-tool", "rd22-tool"].forEach(function (id) { var box = document.getElementById(id); if (box) initBox(box); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
