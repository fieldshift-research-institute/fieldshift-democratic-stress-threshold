/* Government formation in the Riksdag: minority and majority governments (FSRI-B39, preview only, owner request).
   Seats: the official results of the 2022 and 2026 Riksdag elections (Valmyndigheten).
   Party positions: Chapel Hill Expert Survey 2024, means file version 2 (published expert judgements of the
   positions of each party's leadership during 2024), copied unchanged.
   Everything else is model arithmetic under stated, adjustable assumptions: the ranking and the "model weight"
   are not a forecast and not a research finding. Nothing is sent or stored; exports are built in the browser. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var ROLES = ["gov", "sup", "abstain", "against"];

  /* Position on a 0-10 scale: eu_position runs from 1 to 7 and is rescaled linearly; the rest are 0-10 already. */
  function scaled(area, v) { return area.scale === "1-7" ? (v - 1) / 6 * 10 : v; }

  /* Positions and salience per party (in the order of data.parties) and area. Missing salience stays null. */
  function prepare(data) {
    var areas = data.areas;
    return {
      names: data.parties.map(function (p) { return p.abbr; }),
      areas: areas.map(function (a) { return a.key; }),
      pos: data.parties.map(function (p) { return areas.map(function (a) { return scaled(a, p.values[a.variable]); }); }),
      sal: data.parties.map(function (p) { return areas.map(function (a) { return a.salience ? p.values[a.salience] : null; }); })
    };
  }

  function sum(list, f) { var s = 0; list.forEach(function (x) { s += f(x); }); return s; }

  var DEFAULTS = { supportWeight: 0.5, salience: true, surplusPenalty: 1, partyCost: 0.05, govShare: 0.5, temperature: 3, maxGov: 4 };
  function options(o) { var r = {}; for (var k in DEFAULTS) r[k] = o && o.hasOwnProperty(k) ? o[k] : DEFAULTS[k]; return r; }

  /* One constellation: gov and sup are lists of party indices, seats the seats per party (same order as P.names).
     Per area: the government's spread (largest minus smallest position) and the spread of the whole base (government
     and support parties); agreement = 1 - max(government spread, supportWeight x base spread) / 10. The score
     multiplies the salience-weighted mean agreement by three factors: surplus seats, number of parties and the
     government's share of the base (a small government carried by much larger support parties scores lower). */
  function evaluate(P, seats, gov, sup, opts) {
    var o = options(opts), total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1;
    var govSeats = sum(gov, function (i) { return seats[i]; }), base = gov.concat(sup);
    var baseSeats = govSeats + sum(sup, function (i) { return seats[i]; });
    var areas = P.areas.map(function (key, a) {
      var lo = gov[0], hi = gov[0];
      gov.forEach(function (i) { if (P.pos[i][a] < P.pos[lo][a]) lo = i; if (P.pos[i][a] > P.pos[hi][a]) hi = i; });
      var spread = P.pos[hi][a] - P.pos[lo][a];
      // the widest pair in the whole base (government and support)
      var pa = base[0], pb = base[0];
      base.forEach(function (i) { if (P.pos[i][a] < P.pos[pa][a]) pa = i; if (P.pos[i][a] > P.pos[pb][a]) pb = i; });
      var conflict = Math.max(spread, o.supportWeight * (P.pos[pb][a] - P.pos[pa][a]));
      var sal = base.map(function (i) { return P.sal[i][a]; }).filter(function (v) { return v !== null; });
      var meanSal = sal.length ? sum(sal, function (v) { return v; }) / sal.length : null;
      var topSal = null;
      base.forEach(function (i) { var v = P.sal[i][a]; if (v !== null && (topSal === null || v > P.sal[topSal][a])) topSal = i; });
      return { key: key, agreement: 1 - conflict / 10, gov_spread: spread, gov_low: lo, gov_high: hi, pair_low: pa, pair_high: pb, pair_distance: P.pos[pb][a] - P.pos[pa][a],
               salience: meanSal, top_salience_party: topSal, weight: o.salience ? (meanSal === null ? 5 : meanSal) : 1 };
    });
    var wsum = sum(areas, function (x) { return x.weight; });
    var agreement = sum(areas, function (x) { return x.weight * x.agreement; }) / wsum;
    var surplus = Math.max(0, baseSeats - need);
    var fSize = Math.max(0, 1 - o.surplusPenalty * surplus / total);
    var fParties = Math.pow(1 - o.partyCost, gov.length - 1) * Math.pow(1 - o.partyCost / 2, sup.length);
    var fShare = baseSeats > 0 ? Math.pow(govSeats / baseSeats, o.govShare) : 0;
    return { gov: gov.slice(), sup: sup.slice(), gov_seats: govSeats, base_seats: baseSeats, need: need, total: total,
             minority: govSeats < need, areas: areas, agreement: agreement, size_factor: fSize, party_factor: fParties,
             share_factor: fShare, score: 100 * agreement * fSize * fParties * fShare };
  }

  /* Every government (1 to maxGov parties) with a minimal set of support parties that together reach a majority.
     A support set is minimal when every support party is needed; a majority government has no support parties.
     Forbidden pairs (party indices) may not both be in the base. Sorted by score, with a softmax model weight. */
  function rank(P, seats, forbidden, opts, includeMajority) {
    var o = options(opts), n = P.names.length, out = [];
    var total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1;
    var combos = Math.pow(3, n);
    for (var code = 0; code < combos; code++) {
      var gov = [], sup = [], c = code;
      for (var i = 0; i < n; i++) { var r = c % 3; c = (c - r) / 3; if (r === 1) gov.push(i); else if (r === 2) sup.push(i); }
      if (!gov.length || gov.length > o.maxGov) continue;
      var gs = sum(gov, function (j) { return seats[j]; }), bs = gs + sum(sup, function (j) { return seats[j]; });
      if (bs < need) continue;
      if (gs >= need && (sup.length || !includeMajority)) continue;
      if (sup.some(function (j) { return bs - seats[j] >= need; })) continue;
      var inBase = gov.concat(sup);
      if ((forbidden || []).some(function (p) { return inBase.indexOf(p[0]) >= 0 && inBase.indexOf(p[1]) >= 0; })) continue;
      out.push(evaluate(P, seats, gov, sup, o));
    }
    out.sort(function (a, b) { return b.score - a.score || a.gov.length - b.gov.length; });
    var top = out.length ? out[0].score : 0, z = sum(out, function (x) { return Math.exp((x.score - top) / o.temperature); });
    out.forEach(function (x) { x.model_weight = Math.exp((x.score - top) / o.temperature) / z; });
    return out;
  }

  /* Votes under negative parliamentarism: a prime minister is rejected only if a majority of all members (at least
     need) vote no. A budget has its own majority if the government and its support parties reach need. */
  function votes(seats, roles) {
    var total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1, t = { gov: 0, sup: 0, abstain: 0, against: 0 };
    roles.forEach(function (r, i) { t[r] += seats[i]; });
    var yes = t.gov + t.sup;
    return { totals: t, need: need, pm_approved: t.against < need,
             budget: yes >= need ? "own_majority" : (yes > t.against ? "if_abstainers_abstain" : "falls") };
  }

  var model = { VERSION: VERSION, ROLES: ROLES, scaled: scaled, prepare: prepare, evaluate: evaluate, rank: rank, votes: votes, DEFAULTS: DEFAULTS };
  if (typeof module !== "undefined" && module.exports) { module.exports = model; return; }
  if (typeof document === "undefined") return;

  function init() {
    var U = window.FSRIPPIR, box = document.getElementById("gv-tool");
    if (!U || !box) return;
    var DATA = JSON.parse(box.getAttribute("data-positions")), ELECTIONS = JSON.parse(box.getAttribute("data-elections"));
    var P = prepare(DATA), N = P.names.length;
    function $(id) { return document.getElementById("gv-" + id); }
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), chosen = null, last = null;
    function f1(x) { return U.fmt(x, lang, 1); }
    function names(list) { return list.length ? list.map(function (i) { return P.names[i]; }).join(", ") : T.gv_none; }
    function areaName(key) { return T.gv_areas[key]; }
    function cons(c) { return names(c.gov) + " " + (c.sup.length ? T.gv_with + " " + names(c.sup) : T.gv_alone); }

    function read() {
      var el = ELECTIONS[$("election").value];
      var seats = P.names.map(function (a) { return el.seats[a]; });
      var forbidden = [];
      box.querySelectorAll("input[data-gvpair]").forEach(function (n) {
        if (n.checked) forbidden.push(n.getAttribute("data-gvpair").split("-").map(function (a) { return P.names.indexOf(a); }));
      });
      var opts = { supportWeight: U.num("gv-support-weight"), salience: $("salience").checked, surplusPenalty: U.num("gv-surplus"),
                   partyCost: U.num("gv-party-cost") / 100, govShare: U.num("gv-share"), temperature: U.num("gv-temperature") };
      U.out("gv-support-weight-out", f1(opts.supportWeight));
      U.out("gv-surplus-out", f1(opts.surplusPenalty));
      U.out("gv-party-cost-out", String(U.num("gv-party-cost")) + " %");
      U.out("gv-share-out", U.fmt(opts.govShare, lang, 2));
      U.out("gv-temperature-out", f1(opts.temperature));
      U.out("gv-top-out", String(U.num("gv-top")));
      return { key: $("election").value, el: el, seats: seats, forbidden: forbidden, opts: opts, majority: $("majority").checked, top: U.num("gv-top") };
    }

    function rolesOf(c) { return P.names.map(function (_a, i) { return c.gov.indexOf(i) >= 0 ? "gov" : (c.sup.indexOf(i) >= 0 ? "sup" : "against"); }); }
    function setRoles(roles) { roles.forEach(function (r, i) { $("role-" + i).value = r; }); }
    function isFormed(s, c) {
      var f = s.el.formed;
      if (!f) return false;
      var g = c.gov.map(function (i) { return P.names[i]; }).sort().join(), u = c.sup.map(function (i) { return P.names[i]; }).sort().join();
      return g === f.gov.slice().sort().join() && u === f.sup.slice().sort().join();
    }

    function draw() {
      var s = read(), list = rank(P, s.seats, s.forbidden, s.opts, s.majority);
      var tbody = document.querySelector("#gv-table tbody");
      U.clear(tbody);
      if (!list.length) {
        U.out("gv-result", T.gv_no_base);
        last = { s: s, list: list, analysis: null };
        analyse(s, null);
        return;
      }
      var best = list[0];
      var msg = U.fill(T.gv_result, { n: list.length, need: best.need, total: best.total, cons: cons(best),
                                      score: f1(best.score), weight: f1(100 * best.model_weight) });
      if (s.el.formed) {
        var at = -1;
        list.forEach(function (c, k) { if (at < 0 && isFormed(s, c)) at = k; });
        msg += " " + (at >= 0 ? U.fill(T.gv_formed_rank, { rank: at + 1, n: list.length, label: s.el.formed.label[lang] })
                              : U.fill(T.gv_formed_absent, { label: s.el.formed.label[lang] }));
      }
      U.out("gv-result", msg);
      list.slice(0, s.top).forEach(function (c, k) {
        var tr = U.html("tr", null, tbody);
        U.html("th", String(k + 1), tr, { scope: "row" });
        var g = U.html("td", names(c.gov), tr);
        if (isFormed(s, c)) U.html("span", " " + T.gv_formed_badge, g, { "class": "ppir-badge" });
        [names(c.sup), String(c.base_seats) + " (" + String(c.gov_seats) + ")", c.minority ? T.gv_minority : T.gv_majority,
         f1(100 * c.agreement), f1(c.score), f1(100 * c.model_weight) + " %"].forEach(function (v) { U.html("td", v, tr); });
        var td = U.html("td", null, tr);
        var b = U.html("button", T.gv_analyse, td, { type: "button", "class": "ppir-button secondary", "aria-label": T.gv_analyse + " " + (k + 1) });
        b.addEventListener("click", function () { chosen = rolesOf(c); setRoles(chosen); analyse(read(), chosen); $("analysis").focus(); });
      });
      last = { s: s, list: list, analysis: null };
      if (!chosen) setRoles(rolesOf(best));
      analyse(s, chosen || rolesOf(best));
    }

    function analyse(s, roles) {
      var svg = $("plot"), tb = document.querySelector("#gv-areas tbody"), conf = $("conflicts"), agree = $("agree");
      U.clear(svg, true); U.clear(tb); U.clear(conf); U.clear(agree);
      if (!roles) { U.out("gv-analysis", T.gv_no_base); return; }
      var gov = [], sup = [];
      roles.forEach(function (r, i) { if (r === "gov") gov.push(i); if (r === "sup") sup.push(i); });
      var v = votes(s.seats, roles);
      if (!gov.length) { U.out("gv-analysis", T.gv_no_gov); if (last) last.analysis = null; return; }
      var e = evaluate(P, s.seats, gov, sup, s.opts);
      if (last) last.analysis = { roles: roles, votes: v, result: e };
      U.out("gv-analysis", U.fill(T.gv_analysis, {
        gov: names(gov), sup: names(sup), gov_seats: e.gov_seats, base: e.base_seats, need: v.need, total: e.total,
        type: e.minority ? T.gv_minority.toLowerCase() : T.gv_majority.toLowerCase(),
        against: v.totals.against, abstain: v.totals.abstain,
        pm: v.pm_approved ? T.gv_pm_yes : T.gv_pm_no, budget: T["gv_budget_" + v.budget],
        agreement: f1(100 * e.agreement), score: f1(e.score) }));
      var sorted = e.areas.slice().sort(function (a, b) { return b.agreement - a.agreement; });
      var W = 480, row = 18, L = 150, top = 8, H = top + row * sorted.length + 22;
      svg.setAttribute("viewBox", "0 0 " + W + " " + H);
      U.svg("rect", { x: L, y: top, width: W - L - 12, height: row * sorted.length, "class": "ws-frame" }, svg);
      sorted.forEach(function (x, k) {
        var w = Math.max(0, x.agreement) * (W - L - 12);
        U.svg("rect", { x: L, y: (top + k * row + 3).toFixed(1), width: w.toFixed(1), height: row - 6, "class": "pi-bar-bz" }, svg);
        var t = U.svg("text", { x: L - 6, y: top + k * row + row / 2 + 4, "text-anchor": "end", "class": "ws-label" }, svg);
        t.textContent = T.gv_short[x.key];
        var t2 = U.svg("text", { x: L + w + 4 > W - 40 ? L + w - 4 : L + w + 4, y: top + k * row + row / 2 + 4,
                                 "text-anchor": L + w + 4 > W - 40 ? "end" : "start", "class": "ws-label" }, svg);
        t2.textContent = f1(100 * x.agreement);
      });
      [0, 50, 100].forEach(function (p) {
        var t = U.svg("text", { x: L + p / 100 * (W - L - 12), y: H - 6, "text-anchor": "middle", "class": "ws-label" }, svg);
        t.textContent = String(p);
      });
      sorted.forEach(function (x, k) {
        var tr = U.html("tr", null, tb);
        U.html("th", String(k + 1) + ". " + areaName(x.key), tr, { scope: "row" });
        var pair = x.pair_distance > 0 ? P.names[x.pair_low] + " " + f1(P.pos[x.pair_low][P.areas.indexOf(x.key)]) + " – " +
          P.names[x.pair_high] + " " + f1(P.pos[x.pair_high][P.areas.indexOf(x.key)]) + " (" + f1(x.pair_distance) + ")" : "–";
        [f1(100 * x.agreement), f1(x.gov_spread), pair,
         x.salience === null ? T.gv_no_salience : f1(x.salience)].forEach(function (val) { U.html("td", val, tr); });
      });
      sorted.slice().reverse().slice(0, 3).forEach(function (x) {
        var a = P.areas.indexOf(x.key), txt;
        if (x.pair_distance <= 0) txt = U.fill(T.gv_conflict_none, { area: areaName(x.key) });
        else txt = U.fill(T.gv_conflict, { area: areaName(x.key), a: P.names[x.pair_low], av: f1(P.pos[x.pair_low][a]),
          b: P.names[x.pair_high], bv: f1(P.pos[x.pair_high][a]), d: f1(x.pair_distance), low: T.gv_ends[x.key][0], high: T.gv_ends[x.key][1] });
        if (x.top_salience_party !== null && P.sal[x.top_salience_party][a] >= 7)
          txt += " " + U.fill(T.gv_salient, { p: P.names[x.top_salience_party], s: f1(P.sal[x.top_salience_party][a]) });
        U.html("li", txt, conf);
      });
      sorted.slice(0, 3).forEach(function (x) {
        U.html("li", U.fill(T.gv_agree_item, { area: areaName(x.key), agreement: f1(100 * x.agreement), d: f1(x.pair_distance) }), agree);
      });
    }

    function exportMeta(s) {
      return U.meta("government_formation", VERSION, {
        data_category: "OFFICIAL_SEATS_AND_PUBLISHED_EXPERT_SURVEY", empirical_data: "OFFICIAL_SEATS_AND_PUBLISHED_EXPERT_SURVEY",
        label: "Seats: official election result. Party positions: Chapel Hill Expert Survey 2024 (published expert judgements of party leadership positions during 2024). Ranking, agreement and model weight: model arithmetic under stated assumptions, not a forecast or a research finding.",
        seat_source: s.el.source, position_source: DATA.doi, position_dataset: DATA.dataset });
    }
    box.querySelectorAll("input, select").forEach(function (n) {
      if (/^gv-role-/.test(n.id)) n.addEventListener("change", function () { chosen = P.names.map(function (_a, i) { return $("role-" + i).value; }); analyse(read(), chosen); });
      else if (n.id === "gv-election") n.addEventListener("change", function () { chosen = null; draw(); });
      else { n.addEventListener("input", draw); n.addEventListener("change", draw); }
    });
    $("reset").addEventListener("click", function () { reset(); chosen = null; draw(); });
    $("export-json").addEventListener("click", function () {
      if (!last) return;
      var s = last.s, nm = function (l) { return l.map(function (i) { return P.names[i]; }); };
      U.download("ppir-government-formation-" + s.key + ".json", "application/json", JSON.stringify({ meta: exportMeta(s), election: s.key,
        seats: s.el.seats, options: s.opts, include_majority_governments: s.majority, forbidden_pairs: s.forbidden.map(nm),
        ranking: last.list.slice(0, s.top).map(function (c, k) { return { rank: k + 1, government: nm(c.gov), support: nm(c.sup),
          base_seats: c.base_seats, government_seats: c.gov_seats, minority: c.minority, agreement: c.agreement, score: c.score, model_weight: c.model_weight }; }),
        constellations_counted: last.list.length,
        analysis: last.analysis && { roles: last.analysis.roles, votes: last.analysis.votes, agreement: last.analysis.result.agreement,
          score: last.analysis.result.score, areas: last.analysis.result.areas.map(function (x) { return { area: x.key, agreement: x.agreement,
            government_spread: x.gov_spread, base_spread: x.pair_distance, salience: x.salience }; }) } }, null, 1));
    });
    $("export-csv").addEventListener("click", function () {
      if (!last) return;
      var s = last.s, rows = [["rank", "government", "support", "base_seats", "government_seats", "minority", "agreement", "score", "model_weight"]];
      last.list.slice(0, s.top).forEach(function (c, k) {
        rows.push([k + 1, c.gov.map(function (i) { return P.names[i]; }).join(" "), c.sup.map(function (i) { return P.names[i]; }).join(" "),
                   c.base_seats, c.gov_seats, c.minority, c.agreement, c.score, c.model_weight]);
      });
      if (last.analysis) {
        rows.push([]); rows.push(["area", "agreement", "government_spread", "base_spread", "salience"]);
        last.analysis.result.areas.forEach(function (x) { rows.push([x.key, x.agreement, x.gov_spread, x.pair_distance, x.salience === null ? "" : x.salience]); });
      }
      U.download("ppir-government-formation-" + s.key + ".csv", "text/csv", U.csvWithMeta(exportMeta(s), rows));
    });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
