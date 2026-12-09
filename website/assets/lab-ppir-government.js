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

  var DEFAULTS = { supportWeight: 0.5, tolerateWeight: 0.25, salience: true, surplusPenalty: 1, partyCost: 0.05, govShare: 0.5,
                   temperature: 3, maxGov: 4, maxTolerate: 2, maxSupportTolerated: 2 };
  function options(o) { var r = {}; for (var k in DEFAULTS) r[k] = o && o.hasOwnProperty(k) ? o[k] : DEFAULTS[k]; return r; }

  function widest(P, list, a) {
    var lo = list[0], hi = list[0];
    list.forEach(function (i) { if (P.pos[i][a] < P.pos[lo][a]) lo = i; if (P.pos[i][a] > P.pos[hi][a]) hi = i; });
    return { lo: lo, hi: hi, d: P.pos[hi][a] - P.pos[lo][a] };
  }

  /* One constellation: gov, sup and tol are lists of party indices (government, support parties that vote for the
     government, tolerating parties that abstain and so let it through); seats per party in the order of P.names.
     Per area: the spread of the government, of the government with its support parties and of everyone who lets the
     government through; agreement = 1 - max(government spread, supportWeight x spread with support,
     tolerateWeight x spread with tolerating parties) / 10. The score multiplies the salience-weighted mean agreement
     by four factors: surplus seats, number of parties, the government's share of everyone it relies on, and a
     deduction when the government has no budget majority of its own (it then depends on the tolerating parties). */
  function evaluate(P, seats, gov, sup, opts, tol) {
    var o = options(opts), total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1;
    tol = tol || [];
    var seatsOf = function (l) { return sum(l, function (i) { return seats[i]; }); };
    var govSeats = seatsOf(gov), base = gov.concat(sup), all = base.concat(tol);
    var baseSeats = govSeats + seatsOf(sup), reliedSeats = baseSeats + seatsOf(tol);
    var areas = P.areas.map(function (key, a) {
      var g = widest(P, gov, a), b = widest(P, base, a), w = widest(P, all, a);
      var conflict = Math.max(g.d, o.supportWeight * b.d, o.tolerateWeight * w.d);
      var sal = all.map(function (i) { return P.sal[i][a]; }).filter(function (v) { return v !== null; });
      var meanSal = sal.length ? sum(sal, function (v) { return v; }) / sal.length : null;
      var topSal = null;
      all.forEach(function (i) { var v = P.sal[i][a]; if (v !== null && (topSal === null || v > P.sal[topSal][a])) topSal = i; });
      return { key: key, agreement: 1 - conflict / 10, gov_spread: g.d, gov_low: g.lo, gov_high: g.hi,
               pair_low: w.lo, pair_high: w.hi, pair_distance: w.d,
               salience: meanSal, top_salience_party: topSal, weight: o.salience ? (meanSal === null ? 5 : meanSal) : 1 };
    });
    var wsum = sum(areas, function (x) { return x.weight; });
    var agreement = sum(areas, function (x) { return x.weight * x.agreement; }) / wsum;
    var surplus = Math.max(0, reliedSeats - need);
    var fSize = Math.max(0, 1 - o.surplusPenalty * surplus / total);
    var fParties = Math.pow(1 - o.partyCost, gov.length - 1) * Math.pow(1 - o.partyCost / 2, sup.length) * Math.pow(1 - o.partyCost / 2, tol.length);
    var fShare = reliedSeats > 0 ? Math.pow(govSeats / reliedSeats, o.govShare) : 0;
    var tolerated = baseSeats < need;
    var fBudget = tolerated ? 1 - o.partyCost : 1;
    return { gov: gov.slice(), sup: sup.slice(), tol: tol.slice(), gov_seats: govSeats, base_seats: baseSeats, relied_seats: reliedSeats,
             need: need, total: total, minority: govSeats < need, tolerated: tolerated, areas: areas, agreement: agreement,
             size_factor: fSize, party_factor: fParties, share_factor: fShare, budget_factor: fBudget,
             score: 100 * agreement * fSize * fParties * fShare * fBudget };
  }

  /* Every government of 1 to maxGov parties that can take office:
     - with its own budget majority: a minimal set of support parties (every one needed) reaching need seats, or none
       for a majority government; no tolerating parties;
     - tolerated: government and support parties below need, but with up to maxTolerate abstaining parties, every one of
       them needed, fewer than need seats vote against, so the prime minister is approved (negative parliamentarism).
     Forbidden pairs (party indices) may not both be among the parties the government relies on. With rules (compiled
     pre-election statements), constellations that go against any of them are left out.
     Sorted by score, with a softmax model weight. */
  /* Statements (riksdag-2026/statements.json) as rules on party indices: those made before the election, or, with
     after, also those made after it, with the statements they replaced (superseded_on) dropped. */
  function compile(statements, names, after) {
    return (statements || []).filter(function (st) {
      return st.type !== "no_rule" && (after ? !st.superseded_on : st.phase !== "after");
    }).map(function (st) {
      return { id: st.id, type: st.type, parties: st.parties.map(function (a) { return names.indexOf(a); }),
               target: st.target === null || st.target === undefined ? -1 : names.indexOf(st.target) };
    });
  }

  /* The statements a constellation goes against; roles per party: gov, sup, abstain or against.
     no_cooperation: never both in government or support, and the party votes against a government the target is in; votes_no_if_in_government: the party votes against every
     government with the target; government_or_no: the party is in the government or votes against it. */
  function breaches(rules, roles) {
    var out = [];
    (rules || []).forEach(function (r) {
      var broken = r.parties.some(function (p) {
        if (r.type === "no_cooperation") return ((roles[p] === "gov" || roles[p] === "sup") && (roles[r.target] === "gov" || roles[r.target] === "sup")) ||
                                                (roles[r.target] === "gov" && roles[p] !== "against");
        if (r.type === "votes_no_if_in_government") return roles[r.target] === "gov" && roles[p] !== "against";
        if (r.type === "government_or_no") return roles[p] !== "gov" && roles[p] !== "against";
        if (r.type === "not_in_government_together") return roles[p] === "gov" && roles[r.target] === "gov";
        return false;
      });
      if (broken) out.push(r.id);
    });
    return out;
  }
  function rolesFor(n, gov, sup, tol) {
    var r = [];
    for (var i = 0; i < n; i++) r.push(gov.indexOf(i) >= 0 ? "gov" : sup.indexOf(i) >= 0 ? "sup" : tol.indexOf(i) >= 0 ? "abstain" : "against");
    return r;
  }

  function rank(P, seats, forbidden, opts, includeMajority, includeTolerated, rules) {
    var o = options(opts), n = P.names.length, out = [];
    var total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1;
    var tolOn = includeTolerated !== false;
    var combos = Math.pow(4, n);
    for (var code = 0; code < combos; code++) {
      var gov = [], sup = [], tol = [], c = code;
      for (var i = 0; i < n; i++) { var r = c % 4; c = (c - r) / 4; if (r === 1) gov.push(i); else if (r === 2) sup.push(i); else if (r === 3) tol.push(i); }
      if (!gov.length || gov.length > o.maxGov) continue;
      var gs = sum(gov, function (j) { return seats[j]; }), bs = gs + sum(sup, function (j) { return seats[j]; });
      if (bs >= need) {
        if (tol.length) continue;
        if (gs >= need && (sup.length || !includeMajority)) continue;
        if (sup.some(function (j) { return bs - seats[j] >= need; })) continue;
      } else {
        if (!tolOn || !tol.length || tol.length > o.maxTolerate || sup.length > o.maxSupportTolerated) continue;
        var ts = bs + sum(tol, function (j) { return seats[j]; });
        if (ts < need) continue;
        if (tol.some(function (j) { return ts - seats[j] >= need; })) continue;
      }
      var relied = gov.concat(sup, tol);
      if ((forbidden || []).some(function (p) { return relied.indexOf(p[0]) >= 0 && relied.indexOf(p[1]) >= 0; })) continue;
      if (rules && rules.length && breaches(rules, rolesFor(n, gov, sup, tol)).length) continue;
      out.push(evaluate(P, seats, gov, sup, o, tol));
    }
    out.sort(function (a, b) { return b.score - a.score || a.gov.length - b.gov.length; });
    var top = out.length ? out[0].score : 0, z = sum(out, function (x) { return Math.exp((x.score - top) / o.temperature); });
    out.forEach(function (x) { x.model_weight = Math.exp((x.score - top) / o.temperature) / z; });
    return out;
  }

  /* Votes under negative parliamentarism: a prime minister is rejected only if a majority of all members (at least
     need) vote no. A budget has its own majority if the government and its support parties reach need; otherwise the
     abstaining parties whose votes alone would give it a majority are decisive. */
  function votes(seats, roles) {
    var total = sum(seats, function (s) { return s; }), need = Math.floor(total / 2) + 1, t = { gov: 0, sup: 0, abstain: 0, against: 0 };
    roles.forEach(function (r, i) { t[r] += seats[i]; });
    var yes = t.gov + t.sup, decisive = [];
    if (yes < need) roles.forEach(function (r, i) { if ((r === "abstain" || r === "against") && yes + seats[i] >= need) decisive.push(i); });
    return { totals: t, need: need, pm_approved: t.against < need, decisive: decisive,
             budget: yes >= need ? "own_majority" : (yes > t.against ? "if_abstainers_abstain" : "falls") };
  }

  var model = { VERSION: VERSION, ROLES: ROLES, scaled: scaled, prepare: prepare, evaluate: evaluate, rank: rank, votes: votes,
                compile: compile, breaches: breaches, rolesFor: rolesFor, DEFAULTS: DEFAULTS };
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
    /* One fixed decimal (85,0 / 85.0), so that columns and lists read alike. */
    function f1(x) { var t = U.fmt(x, lang, 1); return /^[−-]?\d+$/.test(t) ? t + (lang === "sv" ? ",0" : ".0") : t; }
    /* Whole numbers with thousands grouping: 3 943 / 3,943. */
    function count(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, lang === "sv" ? " " : ","); }
    /* Place in English as an ordinal (645th); Swedish "plats 645" needs none. */
    function place(n) {
      if (lang === "sv") return count(n);
      var t = n % 100, e = n % 10, suf = t >= 11 && t <= 13 ? "th" : e === 1 ? "st" : e === 2 ? "nd" : e === 3 ? "rd" : "th";
      return count(n) + suf;
    }
    function names(list) { return list.length ? list.map(function (i) { return P.names[i]; }).join(", ") : T.gv_none; }
    function areaName(key) { return T.gv_areas[key]; }
    function weight(w) { return w > 0 && w < 0.0005 ? "< " + U.fmt(0.1, lang, 1) + " %" : f1(100 * w) + " %"; }
    function cons(c) {
      var t = names(c.gov) + " " + (c.sup.length ? T.gv_with + " " + names(c.sup) : (c.tol && c.tol.length ? "" : T.gv_alone));
      if (c.tol && c.tol.length) t = t.replace(/ $/, "") + (c.sup.length ? ", " : " ") + T.gv_tolerated_by + " " + names(c.tol);
      return t;
    }

    function read() {
      var el = ELECTIONS[$("election").value];
      var seats = P.names.map(function (a) { return el.seats[a]; });
      var forbidden = [];
      box.querySelectorAll("input[data-gvpair]").forEach(function (n) {
        if (n.checked) forbidden.push(n.getAttribute("data-gvpair").split("-").map(function (a) { return P.names.indexOf(a); }));
      });
      var opts = { supportWeight: U.num("gv-support-weight"), salience: $("salience").checked, surplusPenalty: U.num("gv-surplus"),
                   partyCost: U.num("gv-party-cost") / 100, govShare: U.num("gv-share"), temperature: U.num("gv-temperature"),
                   tolerateWeight: U.num("gv-tolerate-weight") };
      U.out("gv-support-weight-out", f1(opts.supportWeight));
      U.out("gv-tolerate-weight-out", U.fmt(opts.tolerateWeight, lang, 2));
      U.out("gv-surplus-out", f1(opts.surplusPenalty));
      U.out("gv-party-cost-out", String(U.num("gv-party-cost")) + " %");
      U.out("gv-share-out", U.fmt(opts.govShare, lang, 2));
      U.out("gv-temperature-out", f1(opts.temperature));
      U.out("gv-top-out", String(U.num("gv-top")));
      var st = $("statements"), has = !!(el.statements && el.statements.length);
      st.disabled = !has;
      U.out("gv-statements-note", has ? "" : T.gv_statements_none);
      var after = $("after");
      after.disabled = !has;
      var rules = has ? compile(el.statements, P.names, after.checked) : [];
      return { key: $("election").value, el: el, seats: seats, forbidden: forbidden, opts: opts, majority: $("majority").checked,
               tolerated: $("tolerated").checked, top: U.num("gv-top"), rules: rules, filter: has && st.checked };
    }

    function rolesOf(c) {
      return P.names.map(function (_a, i) {
        return c.gov.indexOf(i) >= 0 ? "gov" : (c.sup.indexOf(i) >= 0 ? "sup" : ((c.tol || []).indexOf(i) >= 0 ? "abstain" : "against"));
      });
    }
    function formedRoles(f) { return P.names.map(function (a) { return f.gov.indexOf(a) >= 0 ? "gov" : (f.sup.indexOf(a) >= 0 ? "sup" : (f.tol.indexOf(a) >= 0 ? "abstain" : "against")); }); }
    function setRoles(roles) { roles.forEach(function (r, i) { $("role-" + i).value = r; }); }
    function isFormed(s, c) {
      var f = s.el.formed;
      if (!f) return false;
      function key(l) { return l.map(function (i) { return P.names[i]; }).sort().join(); }
      return key(c.gov) === f.gov.slice().sort().join() && key(c.sup) === f.sup.slice().sort().join() && key(c.tol || []) === f.tol.slice().sort().join();
    }

    function draw() {
      var s = read(), list = rank(P, s.seats, s.forbidden, s.opts, s.majority, s.tolerated, s.filter ? s.rules : null);
      var tbody = document.querySelector("#gv-table tbody");
      U.clear(tbody);
      compare(s, list);
      if (!list.length) {
        U.out("gv-result", T.gv_no_base);
        last = { s: s, list: list, analysis: null };
        analyse(s, null);
        return;
      }
      var best = list[0], at = -1;
      var msg = U.fill(T.gv_result, { n: count(list.length), need: best.need, total: best.total, cons: cons(best),
                                      score: f1(best.score), weight: f1(100 * best.model_weight) });
      if (s.el.formed) {
        list.forEach(function (c, k) { if (at < 0 && isFormed(s, c)) at = k; });
        msg += " " + (at >= 0 ? U.fill(T.gv_formed_rank, { rank: place(at + 1), n: count(list.length), label: s.el.formed.label[lang] })
                              : U.fill(T.gv_formed_absent, { label: s.el.formed.label[lang] }) + breachText(s, formedRoles(s.el.formed)));
      }
      U.out("gv-result", msg);
      function row(c, k) {
        var tr = U.html("tr", null, tbody);
        U.html("th", String(k + 1), tr, { scope: "row" });
        var g = U.html("td", names(c.gov), tr);
        if (isFormed(s, c)) U.html("strong", " " + s.el.formed.badge[lang], g, { "class": "ppir-badge" });
        [names(c.sup), c.tol.length ? names(c.tol) : T.gv_none, String(c.relied_seats) + " (" + String(c.gov_seats) + ")",
         c.minority ? (c.tolerated ? T.gv_tolerated_type : T.gv_minority) : T.gv_majority,
         f1(100 * c.agreement), f1(c.score), weight(c.model_weight)].forEach(function (v) { U.html("td", v, tr); });
        var td = U.html("td", null, tr);
        var b = U.html("button", T.gv_analyse, td, { type: "button", "class": "ppir-button secondary", "aria-label": T.gv_analyse + " " + (k + 1) });
        b.addEventListener("click", function () { chosen = rolesOf(c); setRoles(chosen); analyse(read(), chosen); $("analysis").focus(); });
      }
      list.slice(0, s.top).forEach(row);
      // the government that was actually formed is always shown, with its real place in the ranking
      if (at >= s.top) {
        var gap = U.html("tr", null, tbody);
        U.html("td", U.fill(T.gv_gap, { from: s.top + 1, to: at }), gap, { colspan: "10", "class": "meta" });
        row(list[at], at);
      }
      last = { s: s, list: list, analysis: null };
      var start = s.el.formed ? formedRoles(s.el.formed) : rolesOf(best);
      if (!chosen) setRoles(start);
      analyse(s, chosen || start);
    }

    function shortOf(s, id) {
      var st = (s.el.statements || []).filter(function (x) { return x.id === id; })[0];
      return st ? st.short[lang] : id;
    }
    function breachText(s, roles) {
      if (!s.filter) return "";
      var b = breaches(s.rules, roles);
      return b.length ? " " + U.fill(T.gv_breach, { list: b.map(function (id) { return shortOf(s, id); }).join("; ") }) : "";
    }

    /* The alternatives to the government that was formed (from the sources in statements.json), each with its votes,
       its place among all governments and its place among those that agree with the pre-election statements. */
    function compare(s, shown) {
      var tb = document.querySelector("#gv-compare tbody");
      if (!tb) return;
      U.clear(tb);
      var alts = s.el.alternatives || (s.el.formed ? [{ gov: s.el.formed.gov, sup: s.el.formed.sup, tol: s.el.formed.tol, label: s.el.formed.label, basis: null, url: null }] : []);
      if (!alts.length) return;
      var all = s.filter ? rank(P, s.seats, s.forbidden, s.opts, s.majority, s.tolerated) : shown;
      var kept = s.rules.length ? (s.filter ? shown : rank(P, s.seats, s.forbidden, s.opts, s.majority, s.tolerated, s.rules)) : null;
      function key(l) { return l.map(function (i) { return P.names[i]; }).sort().join(); }
      function placeIn(L, e) {
        var k = -1;
        L.forEach(function (c, j) { if (k < 0 && key(c.gov) === key(e.gov) && key(c.sup) === key(e.sup) && key(c.tol) === key(e.tol)) k = j; });
        return k;
      }
      function wouldBe(L, e) { return 1 + L.filter(function (c) { return c.score > e.score; }).length; }
      alts.forEach(function (a) {
        var gov = a.gov.map(function (x) { return P.names.indexOf(x); }), sup = a.sup.map(function (x) { return P.names.indexOf(x); }),
            tol = a.tol.map(function (x) { return P.names.indexOf(x); });
        var e = evaluate(P, s.seats, gov, sup, s.opts, tol), roles = rolesFor(N, gov, sup, tol), v = votes(s.seats, roles);
        var tr = U.html("tr", null, tb), th = U.html("th", null, tr, { scope: "row" });
        U.html("span", a.label[lang], th);
        if (a.basis) {
          U.html("br", null, th);
          var m = U.html("span", null, th, { "class": "meta" });
          if (a.url) U.html("a", a.basis[lang], m, { href: a.url, rel: "noopener noreferrer" }); else m.textContent = a.basis[lang];
        }
        var pm = v.pm_approved ? U.fill(T.gv_cmp_pm_yes, { against: v.totals.against }) : U.fill(T.gv_cmp_pm_no, { against: v.totals.against });
        var at = placeIn(all, e), whereAll;
        if (!v.pm_approved) whereAll = T.gv_cmp_cannot;
        else if (at >= 0) whereAll = U.fill(T.gv_cmp_place, { rank: place(at + 1), n: count(all.length) });
        else whereAll = U.fill(gov.length > s.opts.maxGov || gov.length > DEFAULTS.maxGov ? T.gv_cmp_too_many : T.gv_cmp_outside, { rank: place(wouldBe(all, e)) });
        var whereKept = "–";
        if (kept) {
          var b = breaches(s.rules, roles);
          if (b.length) whereKept = U.fill(T.gv_cmp_breach, { list: b.map(function (id) { return shortOf(s, id); }).join("; ") });
          else if (!v.pm_approved) whereKept = T.gv_cmp_cannot;
          else {
            var k = placeIn(kept, e);
            whereKept = k >= 0 ? U.fill(T.gv_cmp_place, { rank: place(k + 1), n: count(kept.length) })
                               : U.fill(T.gv_cmp_outside, { rank: place(wouldBe(kept, e)) });
          }
        }
        [String(e.relied_seats) + " (" + String(e.gov_seats) + ")", pm, T["gv_cmp_budget_" + v.budget], f1(100 * e.agreement), v.pm_approved ? f1(e.score) : "–", whereAll, whereKept]
          .forEach(function (x) { U.html("td", x, tr); });
        var td = U.html("td", null, tr);
        var btn = U.html("button", T.gv_analyse, td, { type: "button", "class": "ppir-button secondary", "aria-label": T.gv_analyse + " " + a.label[lang] });
        btn.addEventListener("click", function () { chosen = roles; setRoles(roles); analyse(read(), roles); $("analysis").focus(); });
      });
    }

    function analyse(s, roles) {
      var svg = $("plot"), tb = document.querySelector("#gv-areas tbody"), conf = $("conflicts"), agree = $("agree");
      U.clear(svg, true); U.clear(tb); U.clear(conf); U.clear(agree);
      if (!roles) { U.out("gv-analysis", T.gv_no_base); return; }
      var gov = [], sup = [], tol = [];
      roles.forEach(function (r, i) { if (r === "gov") gov.push(i); if (r === "sup") sup.push(i); if (r === "abstain") tol.push(i); });
      var v = votes(s.seats, roles);
      if (!gov.length) { U.out("gv-analysis", T.gv_no_gov); if (last) last.analysis = null; return; }
      var e = evaluate(P, s.seats, gov, sup, s.opts, tol);
      if (last) last.analysis = { roles: roles, votes: v, result: e };
      U.out("gv-analysis", U.fill(T.gv_analysis, {
        gov: names(gov), sup: names(sup), tol: names(tol), gov_seats: e.gov_seats, base: e.base_seats, need: v.need, total: e.total,
        type: e.minority ? T.gv_minority.toLowerCase() : T.gv_majority.toLowerCase(),
        against: v.totals.against, abstain: v.totals.abstain,
        pm: v.pm_approved ? T.gv_pm_yes : T.gv_pm_no, budget: T["gv_budget_" + v.budget],
        agreement: f1(100 * e.agreement), score: f1(e.score) }) + (v.decisive.length ? " " + U.fill(T.gv_decisive, { p: names(v.decisive) }) : "")
        + (s.rules.length ? (function () { var b = breaches(s.rules, roles);
             return " " + (b.length ? U.fill(T.gv_breach, { list: b.map(function (id) { return shortOf(s, id); }).join("; ") }) : T.gv_no_breach); })() : ""));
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
        seats: s.el.seats, options: s.opts, include_majority_governments: s.majority, include_tolerated_governments: s.tolerated, forbidden_pairs: s.forbidden.map(nm),
        pre_election_statements_applied: s.filter, pre_election_statements: s.filter ? (s.el.statements || []).map(function (x) { return x.id; }) : [],
        ranking: last.list.slice(0, s.top).map(function (c, k) { return { rank: k + 1, government: nm(c.gov), support: nm(c.sup), tolerating: nm(c.tol),
          base_seats: c.base_seats, relied_seats: c.relied_seats, government_seats: c.gov_seats, minority: c.minority, tolerated: c.tolerated, agreement: c.agreement, score: c.score, model_weight: c.model_weight }; }),
        constellations_counted: last.list.length,
        analysis: last.analysis && { roles: last.analysis.roles, votes: last.analysis.votes, agreement: last.analysis.result.agreement,
          score: last.analysis.result.score, areas: last.analysis.result.areas.map(function (x) { return { area: x.key, agreement: x.agreement,
            government_spread: x.gov_spread, base_spread: x.pair_distance, salience: x.salience }; }) } }, null, 1));
    });
    $("export-csv").addEventListener("click", function () {
      if (!last) return;
      var s = last.s, rows = [["rank", "government", "support", "tolerating", "relied_seats", "government_seats", "minority", "tolerated", "agreement", "score", "model_weight"]];
      last.list.slice(0, s.top).forEach(function (c, k) {
        rows.push([k + 1, c.gov.map(function (i) { return P.names[i]; }).join(" "), c.sup.map(function (i) { return P.names[i]; }).join(" "),
                   c.tol.map(function (i) { return P.names[i]; }).join(" "), c.relied_seats, c.gov_seats, c.minority, c.tolerated, c.agreement, c.score, c.model_weight]);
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
