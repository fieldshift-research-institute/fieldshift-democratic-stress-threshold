/* Normative Congruence & Protection Capacity Lab (FS-NVC-01): browser port of model.py and bench.py. Synthetic only.
   Same presets, rules, random sequence and estimators as the Python reference; reference() and the test bench are compared
   with the committed results in website/tests/test_nvc.py. No network, storage or page access. */
(function (root) {
  "use strict";
  var MODEL_VERSION = "0.1.0", DGP_VERSION = "1", SEED = 20261225, SYNTHETIC = "SYNTHETIC_ONLY";
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function isNumber(x) { return typeof x === "number" && isFinite(x); }
  function isCount(x) { return isNumber(x) && x >= 0 && x === Math.floor(x) && x <= 1e9; }
  function copy(o, more) { var r = {}, k; for (k in o) if (has(o, k)) r[k] = o[k]; for (k in (more || {})) if (has(more, k)) r[k] = more[k]; return r; }
  function plain(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }
  function sum(v) { var s = 0; for (var i = 0; i < v.length; i++) s += v[i]; return s; }

  /* ---------- 1. movement ---------- */
  var LAYERS = ["A", "O", "R_demo", "B_demo"];
  var MOVEMENT_PRESETS = {
    S1: { t0: [4, 3, 4, 6], t1: [6, 3, 5, 7] }, S2: { t0: [4, 3, 4, 6], t1: [4, 5, 4, 6] }, S3: { t0: [4, 3, 4, 6], t1: [5, 4, 5, 7] },
    S4: { t0: [4, 3, 4, 6], t1: [4, 3, 4, 6] }, S5: { t0: [4, 3, 4, null], t1: [6, 3, 5, 7] }
  };
  function diff(a, b) { return a === null || b === null ? null : b - a; }
  function movement(t0, t1) {
    var why = [], pair = [["t0", t0], ["t1", t1]];
    for (var i = 0; i < 2; i++) {
      var name = pair[i][0], v = pair[i][1];
      if (!Array.isArray(v) || v.length !== 4) return { status: "INVALID", reasons: ["SHAPE_" + name] };
      LAYERS.forEach(function (k, j) {
        if (v[j] === null) return;
        if (!isNumber(v[j])) why.push("NOT_FINITE_" + k + "_" + name);
        else if (v[j] < 0 || v[j] > 10) why.push("OUT_OF_SCALE_" + k + "_" + name);
      });
    }
    if (why.length) return { status: "INVALID", reasons: why };
    var delta = t0.map(function (a, j) { return diff(a, t1[j]); }), r0 = diff(t0[2], t0[1]), r1 = diff(t1[2], t1[1]), rc = diff(r0, r1);
    return { status: "OK", delta: delta, relative: [r0, r1], relative_change: rc,
      own_position_unchanged_but_relative_moved: delta[1] === null || rc === null ? null : delta[1] === 0 && rc !== 0 };
  }

  /* ---------- 2. capacity ---------- */
  function cohort(c) {
    var ex = c.excluded === undefined ? 0 : c.excluded, vals = { E: c.E, X: c.X, N: c.N, M: c.M, excluded: ex };
    var bad = function (keys) { return keys.filter(function (k) { return !isCount(vals[k]); }).map(function (k) { return "NOT_A_COUNT_" + k; }); }, why;
    if (c.eligibility_known === false) {
      why = bad(["X", "N", "M", "excluded"]);
      if (why.length) return { status: "INVALID", reasons: why };
      var seen = c.X + c.N + c.M;
      return { status: "DENOMINATOR_UNKNOWN", C: null, G: null, coverage: seen ? (c.X + c.N) / seen : null, excluded: ex };
    }
    why = bad(["E", "X", "N", "M", "excluded"]);
    if (!why.length && c.X + c.N + c.M !== c.E) why = ["SUM_MISMATCH"];
    if (why.length) return { status: "INVALID", reasons: why };
    if (c.E === 0) return { status: "UNDEFINED_E0", C: null, G: null, coverage: null, excluded: ex };
    var point = c.M === 0;
    return { status: point ? "POINT" : "BOUNDS", C: point ? c.X / c.E : null, G: point ? 1 - c.X / c.E : null, coverage: (c.X + c.N) / c.E,
      C_bounds: [c.X / c.E, (c.X + c.M) / c.E], G_bounds: [c.N / c.E, (c.N + c.M) / c.E], observed_share: c.X + c.N ? c.X / (c.X + c.N) : null, excluded: ex };
  }
  function compare(a, b, sameDefinition, sameMix) {
    var ra = cohort(a), rb = cohort(b), flags = (sameDefinition ? [] : ["DEFINITION_CHANGED"]).concat(sameMix ? [] : ["CASE_MIX_CHANGED"]);
    var usable = function (r) { return r.status === "POINT" || r.status === "BOUNDS"; };
    if (!usable(ra) || !usable(rb)) return { status: "NOT_COMPARABLE", flags: flags, reasons: [ra.status, rb.status] };
    if (!sameDefinition) return { status: "NOT_COMPARABLE", flags: flags, reasons: ["DEFINITION_CHANGED"] };
    return { status: ra.status === "POINT" && rb.status === "POINT" ? "POINT" : "BOUNDS", flags: flags,
      pp: [100 * (rb.C_bounds[0] - ra.C_bounds[1]), 100 * (rb.C_bounds[1] - ra.C_bounds[0])] };
  }
  function co(E, X, N, M, ex) { var r = { E: E, X: X, N: N, M: M }; if (ex !== undefined) r.excluded = ex; return r; }
  function cap(b, def, mix, s1) { return { t0: co(100, 80, 20, 0), t1: b, same_definition: def, same_mix: mix, state: { t0: [true, 100, 100], t1: s1 } }; }
  var CAPACITY_PRESETS = {
    A: cap(co(100, 60, 40, 0), true, true, [true, 100, 100]), B: cap(co(100, 80, 20, 0), true, true, [true, 140, 100]),
    C: cap(co(60, 54, 6, 0, 40), false, false, [true, 100, 60]), D: cap(co(100, 60, 20, 20), true, true, [true, 100, 100]),
    E: cap(co(0, 0, 0, 0, 100), true, true, [true, 100, 0])
  };

  /* ---------- 3. matching ---------- */
  var MATCH_FIELDS = ["actor", "policy", "target", "condition", "mandate"], VERDICTS = ["fulfilled", "partly", "contradicted", "undecidable", "not_applicable"];
  var SOURCE_STATUS = ["synthetic", "alleged", "primary_document", "unknown"], RECORD_SCHEMA = "fsri-nvc-records/1";
  var KEYS = {
    commitments: ["commitment_id", "event_id", "actor", "policy", "target", "condition", "mandate", "from", "to", "source_status", "text"],
    actions: ["action_id", "event_id", "actor", "policy", "target", "condition", "mandate", "date", "source_status", "text"],
    pairs: ["commitment_id", "action_id", "verdict", "reason"]
  };
  function sameKeys(o, keys) { return plain(o) && Object.keys(o).length === keys.length && keys.every(function (k) { return has(o, k); }); }
  /* Days since 1970 for a real calendar date YYYY-MM-DD, otherwise null. */
  function day(s) {
    if (typeof s !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s) || s.slice(0, 4) === "0000") return null;
    var t = Date.parse(s + "T00:00:00Z");
    return isNaN(t) || new Date(t).toISOString().slice(0, 10) !== s ? null : t / 864e5;
  }
  function nil(x) { return x === null || x === undefined; }
  function match(c, a) {
    var differs = [], unknown = [];
    MATCH_FIELDS.forEach(function (k) { if (nil(c[k]) || nil(a[k])) unknown.push(k); else if (c[k] !== a[k]) differs.push(k); });
    var lo = day(c.from), hi = day(c.to), d = day(a.date);
    if (lo === null || hi === null || d === null) unknown.push("time"); else if (d < lo || d > hi) differs.push("time");
    if (differs.length) return { match: "no_match", differs: differs, unknown: unknown };
    return { match: unknown.length ? "unknown" : "match", differs: [], unknown: unknown };
  }
  function judge(c, a, verdict) {
    var m = match(c, a);
    if (!nil(verdict) && VERDICTS.indexOf(verdict) < 0) return copy(m, { verdict: null, blocked: "UNKNOWN_VERDICT" });
    if (m.match !== "match") return copy(m, { verdict: null, blocked: m.match === "no_match" ? "NO_MATCH" : "MATCH_UNKNOWN" });
    return copy(m, { verdict: verdict || "undecidable", blocked: null });
  }
  function checkRecords(d) {
    if (!sameKeys(d, ["schema", "data_category", "commitments", "actions", "pairs"])) return ["FIELDS"];
    if (d.schema !== RECORD_SCHEMA || d.data_category !== SYNTHETIC) return ["SCHEMA_OR_CATEGORY"];
    var out = [], ids = { commitments: {}, actions: {} }, names = ["commitments", "actions", "pairs"];
    for (var n = 0; n < 3; n++) {
      var name = names[n], rows = d[name], idk = { commitments: "commitment_id", actions: "action_id" }[name];
      if (!Array.isArray(rows) || rows.length > 200) return ["LIST_" + name];
      rows.forEach(function (r, i) {
        var at = name + "_" + i;
        if (!sameKeys(r, KEYS[name])) { out.push("FIELDS_" + at); return; }
        if (KEYS[name].some(function (k) { return r[k] !== null && (typeof r[k] !== "string" || r[k].length > 300); })) { out.push("TEXT_" + at); return; }
        if (idk) {
          if (!r[idk] || ids[name]["$" + r[idk]]) out.push("ID_" + at);
          ids[name]["$" + r[idk]] = true;
          if (SOURCE_STATUS.indexOf(r.source_status) < 0) out.push("SOURCE_" + at);
        } else if (r.verdict !== null && VERDICTS.indexOf(r.verdict) < 0) out.push("VERDICT_" + at);
      });
    }
    if (!out.length) d.pairs.forEach(function (p, i) { if (!ids.commitments["$" + p.commitment_id] || !ids.actions["$" + p.action_id]) out.push("UNKNOWN_ID_pairs_" + i); });
    return out;
  }
  function find(rows, key, id) { return rows.filter(function (r) { return r[key] === id; })[0]; }
  function tally(d) {
    var seen = {}, order = [], duplicates = 0, conflicts = 0;
    d.pairs.forEach(function (p) {
      var c = find(d.commitments, "commitment_id", p.commitment_id), a = find(d.actions, "action_id", p.action_id), j = judge(c, a, p.verdict);
      var key = JSON.stringify([c.commitment_id, a.event_id || a.action_id]), old = seen[key];
      if (!old) { seen[key] = j; order.push(key); return; }
      duplicates++;
      if (j.verdict !== null && old.verdict === null) seen[key] = j;
      else if (j.verdict !== null && j.verdict !== old.verdict) { conflicts++; seen[key] = copy(old, { verdict: "undecidable" }); }
    });
    var js = order.map(function (k) { return seen[k]; }), n = {}, count = function (f) { return js.filter(f).length; };
    VERDICTS.forEach(function (v) { n[v] = count(function (j) { return j.verdict === v; }); });
    var dec = n.fulfilled + n.partly + n.contradicted, relevant = dec + n.undecidable;
    return { counts: n, decidable: dec, contradicted_share: dec ? n.contradicted / dec : null, partly_share: dec ? n.partly / dec : null,
      undecidable_share: relevant ? n.undecidable / relevant : null, no_match: count(function (j) { return j.match === "no_match"; }),
      match_unknown: count(function (j) { return j.match === "unknown"; }), duplicates: duplicates, conflicts: conflicts };
  }
  function com(i, actor, more) {
    return copy({ commitment_id: "C" + i, event_id: "EV-C" + i, actor: actor, policy: "review of decisions", target: "group G1", condition: "none", mandate: "national",
      from: "2030-01-01", to: "2033-12-31", source_status: "synthetic", text: "Everyone in the group shall be able to have a decision reviewed." }, more);
  }
  function act(i, actor, more) {
    return copy({ action_id: "H" + i, event_id: "EV-H" + i, actor: actor, policy: "review of decisions", target: "group G1", condition: "none", mandate: "national",
      date: "2031-05-01", source_status: "synthetic", text: "Adopted decision." }, more);
  }
  function pair(c, a, v, r) { return { commitment_id: "C" + c, action_id: "H" + a, verdict: v, reason: r }; }
  var G2 = "group G2";
  var RECORDS = {
    schema: RECORD_SCHEMA, data_category: SYNTHETIC,
    commitments: [com(1, "Actor P"), com(2, "Actor Q"), com(3, "Actor P", { target: G2 }), com(4, "Actor Q", { target: G2 }),
      com(5, "General public", { text: "A widely shared value, not a commitment by a party." })],
    actions: [act(1, "Actor P", { text: "The review right is kept and funded." }), act(2, "Actor Q", { text: "The review right is removed for the group." }),
      act(3, "Actor Q", { event_id: "EV-H2", text: "A second report of the same decision." }), act(4, "Actor P", { target: G2, text: "The right is kept, with a shorter time limit." }),
      act(5, "Actor Q", { target: G2, date: null, text: "A decision with an unknown date." }), act(6, "Actor P", { mandate: "local", text: "A local decision outside the national mandate." }),
      act(7, "Actor P", { date: "2036-02-01", text: "A decision after the period of the commitment." }), act(8, "Actor P", { target: G2, text: "A proposal that was never decided." })],
    pairs: [pair(1, 1, "fulfilled", "same actor, group, mandate and period"), pair(2, 2, "contradicted", "the right was removed"),
      pair(2, 3, "contradicted", "same event, second source"), pair(3, 4, "partly", "kept, but harder to use"),
      pair(4, 5, "contradicted", "date unknown, so the match is unknown"), pair(1, 6, "contradicted", "other mandate"),
      pair(1, 7, "contradicted", "outside the period"), pair(3, 8, "undecidable", "no decision was made"),
      pair(5, 2, "contradicted", "the public is not the acting party")]
  };
  var STAGES = ["statement", "proposal", "decision", "implementation", "outcome"];
  var TIMELINE = [["statement", "2030-02-01", "certain"], ["proposal", "2030-11-15", "certain"], ["decision", "2031-05-01", "certain"],
    ["implementation", "2031-09-01", "approximate"], ["outcome", null, "unknown"]];
  function orderKnown(events) {
    var days = events.slice().sort(function (a, b) { return STAGES.indexOf(a[0]) - STAGES.indexOf(b[0]); }).map(function (e) { return day(e[1]); });
    var known = days.filter(function (d) { return d !== null; });
    if (known.some(function (d, i) { return i > 0 && known[i - 1] > d; })) return false;
    return known.length < days.length ? null : true;
  }

  /* ---------- 4. boundary ---------- */
  var PROCEDURES = ["legal_certainty", "equal_treatment", "oversight", "participation"], PROC_STATES = ["preserved", "weakened", "unknown"];
  function boundary(c) { // c.policy is ignored on purpose
    var panels = {}, v = [];
    for (var i = 0; i < 4; i++) {
      var k = PROCEDURES[i], p = c.procedures[k] || { state: "unknown", independent_sources: [] };
      if (PROC_STATES.indexOf(p.state) < 0) return { status: "INVALID", reasons: ["STATE_" + k] };
      var src = p.independent_sources.some(function (s) { return typeof s === "string" && s.trim() !== ""; }), weak = p.state === "weakened";
      panels[k] = p.state === "unknown" ? "UNKNOWN" : !src ? (weak ? "ALLEGED_ONLY" : "CLAIMED_ONLY") : weak ? "DOCUMENTED_WEAKENED" : "DOCUMENTED_PRESERVED";
      v.push(panels[k]);
    }
    var kind = v.indexOf("DOCUMENTED_WEAKENED") >= 0 ? "PROCESS_EVIDENCE" : v.every(function (x) { return x === "DOCUMENTED_PRESERVED"; }) ? "NO_PROCESS_PROBLEM_FOUND"
      : c.institutional_act === false ? "DISCOURSE_ONLY" : "INSUFFICIENT_EVIDENCE";
    return { status: "OK", panels: panels, "class": kind, alarm: false, demshift_signal: null };
  }
  function pr(state, src) { return { state: state, independent_sources: src || [] }; }
  function four(state, src, more) { var r = {}; PROCEDURES.forEach(function (k) { r[k] = pr(state, src); }); return copy(r, more); }
  var BOUNDARY_PRESETS = {
    restrictive_ok: { policy: "more_restrictive", institutional_act: true, procedures: four("preserved", ["SYN-1"]) },
    generous_weakened: { policy: "less_restrictive", institutional_act: true, procedures: four("preserved", ["SYN-1"], { oversight: pr("weakened", ["SYN-1", "SYN-2"]) }) },
    analogy: { policy: "more_restrictive", institutional_act: false, procedures: four("unknown") },
    unknown: { policy: "more_restrictive", institutional_act: true, procedures: four("unknown", [], { legal_certainty: pr("weakened") }) }
  };

  /* ---------- reference ---------- */
  function mapValues(o, f) { var r = {}; Object.keys(o).forEach(function (k) { r[k] = f(o[k]); }); return r; }
  function reference() {
    return {
      movement: mapValues(MOVEMENT_PRESETS, function (v) { return movement(v.t0, v.t1); }),
      movement_invalid: [movement([1, 2, 3], [1, 2, 3, 4]), movement([11, 3, 4, 6], [4, 3, -1, 6])],
      capacity: mapValues(CAPACITY_PRESETS, function (v) { return { t0: cohort(v.t0), t1: cohort(v.t1), change: compare(v.t0, v.t1, v.same_definition, v.same_mix) }; }),
      capacity_edge: [cohort(co(10, 5, 5, 1)), cohort(co(10, 5.5, 4.5, 0)), cohort(co(10, -1, 11, 0)), cohort(co(10, 0, 0, 10)), cohort({ E: null, X: 6, N: 2, M: 2, eligibility_known: false })],
      judgements: RECORDS.pairs.map(function (p) { return judge(find(RECORDS.commitments, "commitment_id", p.commitment_id), find(RECORDS.actions, "action_id", p.action_id), p.verdict); }),
      tally: tally(RECORDS),
      order_known: [orderKnown(TIMELINE), orderKnown(TIMELINE.slice(0, 4)), orderKnown([["statement", "2031-01-01", "certain"], ["decision", "2030-01-01", "certain"]])],
      boundary: mapValues(BOUNDARY_PRESETS, boundary),
      presets: { movement: MOVEMENT_PRESETS, capacity: CAPACITY_PRESETS, boundary: BOUNDARY_PRESETS, records: RECORDS, timeline: TIMELINE }
    };
  }
  function close(a, b, tol) {
    if (isNumber(a) && isNumber(b)) return Math.abs(a - b) <= (tol || 1e-9) * Math.max(1, Math.abs(a), Math.abs(b));
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every(function (x, i) { return close(x, b[i], tol); });
    if (plain(a) && plain(b)) return Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(function (k) { return has(b, k) && close(a[k], b[k], tol); });
    return a === b;
  }

  /* ---------- test bench: port of bench.py ---------- */
  var T95 = { 6: 2.570582, 8: 2.364624, 12: 2.200985, 24: 2.068658, 48: 2.011741 };
  var STREAMS = { train: 0, test: 0x5BD1E995, permutation: 0x2545F491, calibration: 0x1B873593 };
  function Rng(seed) { this.a = seed | 0; this.spare = null; }
  Rng.prototype.u = function () { // mulberry32
    this.a = (this.a + 0x6D2B79F5) | 0;
    var a = this.a, t = Math.imul(a ^ (a >>> 15), a | 1);
    t = (t + Math.imul(t ^ (t >>> 7), t | 61)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  Rng.prototype.n = function () {
    if (this.spare !== null) { var z = this.spare; this.spare = null; return z; }
    var r = Math.sqrt(-2 * Math.log(1 - this.u())), w = 2 * Math.PI * this.u();
    this.spare = r * Math.sin(w);
    return r * Math.cos(w);
  };
  function stream(seed, rep, name) { return new Rng((seed + rep * 0x9E3779B1 + STREAMS[name]) % 4294967296); }
  function logistic(x) { return x >= 0 ? 1 / (1 + Math.exp(-x)) : Math.exp(x) / (1 + Math.exp(x)); }
  function zeros(k) { var v = []; for (var i = 0; i < k; i++) v.push(0); return v; }
  function square(k) { return zeros(k).map(function () { return zeros(k); }); }
  function inverse(a) {
    var n = a.length, m = a.map(function (row, i) { return row.concat(zeros(n).map(function (_x, j) { return i === j ? 1 : 0; })); }), c, r, j;
    for (c = 0; c < n; c++) {
      var p = c;
      for (r = c + 1; r < n; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
      if (Math.abs(m[p][c]) < 1e-10) return null;
      var t = m[c]; m[c] = m[p]; m[p] = t;
      var d = m[c][c];
      for (j = 0; j < 2 * n; j++) m[c][j] /= d;
      for (r = 0; r < n; r++) if (r !== c && m[r][c] !== 0) { var f = m[r][c]; for (j = 0; j < 2 * n; j++) m[r][j] -= f * m[c][j]; }
    }
    return m.map(function (row) { return row.slice(n); });
  }
  function dot(a, b) { var s = 0; for (var i = 0; i < b.length; i++) s += a[i] * b[i]; return s; }
  function matVec(a, v) { return a.map(function (row) { return dot(row, v); }); }
  function sandwich(inv, scores, last, factor) { return Math.sqrt(factor * sum(scores.map(function (sc) { var z = dot(inv[last], sc); return z * z; }))); }

  function moments() { return { n: 0, xx: square(4), xy: zeros(4), yy: 0 }; }
  function add(m, x, y) {
    m.n++; m.yy += y * y;
    for (var i = 0; i < 4; i++) { m.xy[i] += x[i] * y; for (var j = 0; j < 4; j++) m.xx[i][j] += x[i] * x[j]; }
  }
  /* cells: [[context, moments]] in context order */
  function ols(cells, d, k) {
    var by = [], last = null, n = 0, yy = 0, i, j;
    cells.forEach(function (cell, q) {
      var m = cell[1], dv = d[q];
      if (cell[0] !== last) { by.push([square(k), zeros(k)]); last = cell[0]; }
      var a = by[by.length - 1][0], b = by[by.length - 1][1];
      for (i = 0; i < 4; i++) { b[i] += m.xy[i]; for (j = 0; j < 4; j++) a[i][j] += m.xx[i][j]; }
      if (k === 5) {
        for (i = 0; i < 4; i++) { a[i][4] += dv * m.xx[0][i]; a[4][i] += dv * m.xx[0][i]; }
        a[4][4] += dv * dv * m.n; b[4] += dv * m.xy[0];
      }
      n += m.n; yy += m.yy;
    });
    var G = by.length, xx = square(k), xy = zeros(k);
    by.forEach(function (g) { for (i = 0; i < k; i++) { xy[i] += g[1][i]; for (j = 0; j < k; j++) xx[i][j] += g[0][i][j]; } });
    var inv = inverse(xx);
    if (!inv || n <= k) return null;
    var beta = matVec(inv, xy), sse = Math.max(0, yy - dot(beta, xy));
    var sc = by.map(function (g) { var f = matVec(g[0], beta); return g[1].map(function (v, q) { return v - f[q]; }); });
    return { b: beta, se: sandwich(inv, sc, k - 1, G / (G - 1) * (n - 1) / (n - k)), se_naive: Math.sqrt(sse / (n - k) * inv[k - 1][k - 1]) };
  }

  var PHI = 0.6, GAMMA = 0.15, BETA_B = 0.5, K_TEST = 12;
  function panel(rng, p, K, lastOnly, log) {
    var T = p.T, N = p.N, out = { R: [], B: [], d: [], rows: [], order: [] }, i, base = p.missing > 0 ? Math.log(p.missing / (1 - p.missing)) : null;
    for (var c = 0; c < K; c++) {
      var u = 0.3 * rng.n(), W = rng.n(), O = [], R = [], B = [], Ro = [];
      for (i = 0; i < N; i++) O.push(5 + 1.2 * rng.n());
      for (i = 0; i < N; i++) R.push(5 + 0.3 * (O[i] - 5) + 0.8 * rng.n());
      for (i = 0; i < N; i++) B.push(R[i] + 2 + 0.5 * rng.n());
      for (i = 0; i < N; i++) Ro.push(R[i] + p.error_R * rng.n());
      var prev = sum(R) / N, prevO = null;
      for (var t = 0; t < T; t++) {
        W = 0.6 * W + 0.8 * rng.n();
        var E = rng.n(), mean = sum(R) / N, meanO = sum(Ro) / N;
        var d = 0.3 * E + p.reverse * (mean - prev) + p.common * W + 0.5 * rng.n(), seen = d + p.error_A * rng.n();
        if (prevO !== null) out.order.push([c, meanO - prevO, seen]);
        prev = mean; prevO = meanO;
        var shock = p.context_shock * rng.n(), mr = moments(), mb = moments(), use = lastOnly ? t === T - 1 : t < T - 1;
        for (i = 0; i < N; i++) {
          var r1 = (5 + u) * (1 - PHI) - GAMMA * 5 + PHI * R[i] + p.beta * d + GAMMA * O[i] + p.event * E + p.common * W + shock + p.noise * rng.n();
          var b1 = 7 * 0.4 + 0.6 * B[i] + BETA_B * p.beta * d + p.event * E + shock + p.noise * rng.n(), ro = r1 + p.error_R * rng.n(), gone = false;
          if (base !== null) gone = rng.u() < logistic(base + (p.missing_type === "MAR" ? O[i] - 5 : p.missing_type === "MNAR" ? r1 - 5 : 0));
          if (log) log.push([c, t, i, Ro[i], B[i], O[i], E, seen, gone ? null : ro, gone ? null : b1]);
          if (use && !gone) {
            add(mr, [1, Ro[i], O[i], E], ro); add(mb, [1, B[i], O[i], E], b1);
            if (lastOnly) out.rows.push([Ro[i], O[i], E, seen, ro]);
          }
          O[i] += 0.1 * rng.n(); R[i] = r1; B[i] = b1; Ro[i] = ro;
        }
        if (use && mr.n) { out.R.push([c, mr]); out.B.push([c, mb]); out.d.push(seen); }
      }
    }
    return out;
  }
  function simpleSlope(points) {
    var n = points.length, mx = sum(points.map(function (p) { return p[1]; })) / n, my = sum(points.map(function (p) { return p[2]; })) / n;
    var xx = sum(points.map(function (p) { return (p[1] - mx) * (p[1] - mx); })), b = sum(points.map(function (p) { return (p[1] - mx) * (p[2] - my); })) / xx, by = {};
    points.forEach(function (p) { by[p[0]] = (by[p[0]] || 0) + (p[1] - mx) * (p[2] - my - b * (p[1] - mx)); });
    var v = Object.keys(by).map(function (k) { return by[k] * by[k]; }), G = v.length;
    return [b, Math.sqrt(G / (G - 1) * (n - 1) / (n - 2) * sum(v)) / xx];
  }
  function errors(rows, b) {
    var e = rows.map(function (r) { return r[4] - (b[0] + b[1] * r[0] + b[2] * r[1] + b[3] * r[2] + (b.length === 5 ? b[4] * r[3] : 0)); });
    return [Math.sqrt(sum(e.map(function (x) { return x * x; })) / e.length), sum(e.map(Math.abs)) / e.length];
  }
  function shuffle(rng, v) { for (var i = v.length - 1; i > 0; i--) { var j = Math.floor(rng.u() * (i + 1)), t = v[i]; v[i] = v[j]; v[j] = t; } return v; }
  function repH1(p, seed, rep) {
    var tr = panel(stream(seed, rep, "train"), p, p.K, false), te = panel(stream(seed, rep, "test"), p, K_TEST, true).rows;
    var m0 = ols(tr.R, tr.d, 4), m1 = ols(tr.R, tr.d, 5), mb = ols(tr.B, tr.d, 5);
    if (!m0 || !m1 || !mb || !te.length) return null;
    var crit = T95[p.K], b = m1.b[4], se = m1.se, e0 = errors(te, m0.b), e1 = errors(te, m1.b), rng = stream(seed, rep, "permutation");
    var persist = Math.sqrt(sum(te.map(function (r) { return (r[4] - r[0]) * (r[4] - r[0]); })) / te.length);
    var mp = ols(tr.R, shuffle(rng, tr.d.slice()), 5), sh = shuffle(rng, te.map(function (r) { return r[3]; }));
    var rp = errors(te.map(function (r, i) { return [r[0], r[1], r[2], sh[i], r[4]]; }), mp.b)[0], s = simpleSlope(tr.order);
    return { estimate: b, covered: Math.abs(b - p.beta) <= crit * se, rejected: Math.abs(b) > crit * se, rejected_naive: Math.abs(b) > 1.96 * m1.se_naive, estimate_B: mb.b[4],
      rmse_M0: e0[0], rmse_M1: e1[0], mae_M0: e0[1], mae_M1: e1[1], rmse_persistence: persist, gain: e0[0] - e1[0], gain_positive: e1[0] < e0[0],
      gain_permuted: e0[0] - rp, reverse_flag: Math.abs(s[0]) > crit * s[1] };
  }

  var RIDGE = 1e-3;
  /* rows: [[cluster, x, successes, failures]] */
  function logitFit(rows, k) {
    var b = zeros(k), i, j, inv;
    for (var it = 0; it < 30; it++) {
      var g = zeros(k), h = square(k);
      for (var q = 0; q < rows.length; q++) {
        var x = rows[q][1], n = rows[q][2] + rows[q][3], pr1 = logistic(dot(x, b)), w = n * pr1 * (1 - pr1), r = rows[q][2] - n * pr1;
        for (i = 0; i < k; i++) { g[i] += r * x[i]; for (j = 0; j < k; j++) h[i][j] += w * x[i] * x[j]; }
      }
      for (i = 1; i < k; i++) { g[i] -= RIDGE * b[i]; h[i][i] += RIDGE; }
      inv = inverse(h);
      if (!inv) return null;
      var step = matVec(inv, g), big = 0;
      for (i = 0; i < k; i++) { b[i] += Math.max(-5, Math.min(5, step[i])); big = Math.max(big, Math.abs(step[i])); }
      if (big < 1e-9) break;
    }
    var by = {};
    rows.forEach(function (row) {
      var n = row[2] + row[3], res = row[2] - n * logistic(dot(row[1], b)), sc = by[row[0]] || (by[row[0]] = zeros(k));
      for (i = 0; i < k; i++) sc[i] += res * row[1][i];
    });
    var list = Object.keys(by).map(function (c) { return by[c]; }), G = list.length;
    return { b: b, se: sandwich(inv, list, k - 1, G / (G - 1)) };
  }
  function scoresOf(rows, b) { return rows.map(function (r) { return [logistic(dot(r[1], b)), r[2], r[3]]; }); }
  function brier(sc) { return sum(sc.map(function (r) { return r[1] * (1 - r[0]) * (1 - r[0]) + r[2] * r[0] * r[0]; })) / sum(sc.map(function (r) { return r[1] + r[2]; })); }
  function averagePrecision(sc) {
    var pos = sum(sc.map(function (r) { return r[1]; }));
    if (!pos) return null;
    var v = sc.slice().sort(function (a, b) { return b[0] - a[0]; }), tp = 0, fp = 0, ap = 0;
    for (var i = 0; i < v.length;) {
      var q = v[i][0], s = 0;
      for (; i < v.length && v[i][0] === q; i++) { s += v[i][1]; fp += v[i][2]; }
      tp += s; ap += s / pos * tp / (tp + fp);
    }
    return ap;
  }
  function calibration(sc) {
    var fit = logitFit(sc.map(function (r) { return [0, [1, Math.log(r[0] / (1 - r[0]))], r[1], r[2]]; }).concat([[1, [1, 0], 0, 0]]), 2);
    return fit ? fit.b : [null, null];
  }

  function offices(rng, p, K, lastOnly, log) {
    var rows = [], chk = [0, 0, 0, 0];
    for (var c = 0; c < K; c++) {
      var u = 0.3 * rng.n(), prev = null;
      for (var t = 0; t <= p.T; t++) {
        var burden = rng.u(), staff = rng.n(), share = 0.2 + p.mix_with_burden * burden, cell = [[0, 0, 0], [0, 0, 0]], trueX = 0;
        for (var i = 0; i < p.size; i++) {
          var hard = rng.u() < share ? 1 : 0, good = rng.u() < logistic(1.2 - p.beta * burden + p.staffing * staff - p.difficult * hard + u);
          var miss = p.missing * (p.missing_type === "MCAR" ? 1 : good ? 0.4 : 2);
          if (good) trueX++;
          cell[hard][rng.u() < miss ? 2 : good ? 0 : 1]++;
        }
        var X = cell[0][0] + cell[1][0], N = cell[0][1] + cell[1][1], M = cell[0][2] + cell[1][2], E = X + N + M;
        if (log) log.push([c, t, burden, staff, E, X, N, M]);
        chk[0]++;
        if (E === p.size && X <= trueX && trueX <= X + M) chk[1]++;
        if (X + N) chk[2] += X / (X + N) - trueX / E;
        chk[3] += (X + N) / E;
        if (prev !== null && (lastOnly ? t === p.T : t < p.T)) for (var g = 0; g < 2; g++) if (cell[g][0] + cell[g][1])
          rows.push([c, [1, prev, staff].concat(p.omit_mix ? [] : [g], [burden]), cell[g][1], cell[g][0]]);
        prev = X + N ? X / (X + N) : 0.5;
      }
    }
    return [rows, chk];
  }
  function part(rows, k) { return sum(rows.map(function (r) { return r[k]; })); }
  function repH3(p, seed, rep) {
    var a = offices(stream(seed, rep, "train"), p, p.K, false), tr = a[0], chk = a[1], te = offices(stream(seed, rep, "test"), p, K_TEST, true)[0];
    var k = p.omit_mix ? 4 : 5, m0 = logitFit(tr, k - 1), m1 = logitFit(tr, k);
    if (!m0 || !m1 || !te.length) return null;
    var crit = T95[p.K], b = m1.b[k - 1], se = m1.se, s0 = scoresOf(te, m0.b), s1 = scoresOf(te, m1.b), b0 = brier(s0), b1 = brier(s1), cal = calibration(s1);
    var base = part(tr, 2) / (part(tr, 2) + part(tr, 3));
    return { estimate: b, covered: Math.abs(b - p.beta) <= crit * se, rejected: Math.abs(b) > crit * se, brier_M0: b0, brier_M1: b1,
      brier_base_rate: brier(s0.map(function (r) { return [base, r[1], r[2]]; })), gain: b0 - b1, gain_positive: b1 < b0, base_rate: part(te, 2) / (part(te, 2) + part(te, 3)),
      ap_M0: averagePrecision(s0), ap_M1: averagePrecision(s1), calibration_intercept: cal[0], calibration_slope: cal[1],
      truth_inside_bounds: chk[1] / chk[0], observed_share_bias: chk[2] / chk[0], coverage: chk[3] / chk[0] };
  }

  function cases(rng, p, n, drift) {
    var out = [];
    for (var i = 0; i < n; i++) {
      var hist = rng.u() < 0.2 ? 1 : 0, policy = rng.n(), event = rng.n(), proc = rng.u() < 0.3 ? 1 : 0, denial = rng.u() < 0.3 ? 1 : 0;
      var y = rng.u() < logistic(-2.2 + drift + hist + 0.3 * event + p.beta * proc * denial) ? 1 : 0;
      out.push([i, [1, hist, policy, event, proc, denial, proc * denial], y, 1 - y, 1 + Math.floor(rng.u() * p.horizon)]);
    }
    return out;
  }
  function repH4(p, seed, rep) {
    var tr = cases(stream(seed, rep, "train"), p, p.train, 0), ca = cases(stream(seed, rep, "calibration"), p, p.calibration, 0), te = cases(stream(seed, rep, "test"), p, p.test, p.drift);
    var out = {}, fit, sc, models = [["M0", 4], ["M1", 7]];
    for (var i = 0; i < 2; i++) {
      var name = models[i][0];
      fit = logitFit(tr, models[i][1]);
      if (!fit) return null;
      var risk = scoresOf(ca, fit.b).map(function (r) { return r[0]; }).sort(function (a, b) { return b - a; }), limit = risk[Math.floor(p.alarm_budget * risk.length)];
      sc = scoresOf(te, fit.b);
      var hit = sc.filter(function (r) { return r[0] > limit; }), tp = part(hit, 1), fp = part(hit, 2), ev = part(sc, 1), lead = te.filter(function (_r, j) { return sc[j][0] > limit && sc[j][1]; });
      out["brier_" + name] = brier(sc); out["ap_" + name] = averagePrecision(sc); out["precision_" + name] = tp + fp ? tp / (tp + fp) : null;
      out["recall_" + name] = ev ? tp / ev : null; out["false_alarms_per_100_" + name] = 100 * fp / te.length; out["lead_" + name] = lead.length ? part(lead, 4) / lead.length : null;
    }
    var b = fit.b[6], base = part(tr, 2) / tr.length, cal = calibration(sc);
    return copy(out, { estimate: b, covered: Math.abs(b - p.beta) <= 1.96 * fit.se, rejected: Math.abs(b) > 1.96 * fit.se, gain: out.brier_M0 - out.brier_M1, gain_positive: out.brier_M1 < out.brier_M0,
      brier_base_rate: brier(sc.map(function (r) { return [base, r[1], r[2]]; })), base_rate: part(te, 2) / te.length, calibration_intercept: cal[0], calibration_slope: cal[1] });
  }

  var COLUMNS = {
    h1: ["context", "period", "respondent", "R_demo_observed", "B_demo", "O", "shared_event", "dA_observed", "R_demo_next_observed", "B_demo_next"],
    h3: ["office", "period", "burden", "staffing", "E", "X", "N", "M"],
    h4: ["case", "history", "policy_direction", "shared_event", "procedure_weakened", "explicit_denial", "outcome_later", "outcome_time"]
  };
  /* The training rows of replication 0; null means missing. */
  function dataset(p, seed) {
    var rng = stream(seed, 0, "train"), log = [];
    if (p.family === "h1") panel(rng, p, p.K, false, log);
    else if (p.family === "h3") offices(rng, p, p.K, false, log);
    else log = cases(rng, p, p.train, 0).map(function (r) { return [r[0]].concat(r[1].slice(1, 6), [r[2], r[2] ? r[4] : null]); });
    return log;
  }

  var DEFAULTS = {
    h1: { family: "h1", beta: 0, K: 24, N: 12, T: 6, noise: 0.6, context_shock: 0.3, event: 0.15, reverse: 0, common: 0, error_R: 0.2, error_A: 0, missing: 0, missing_type: "MCAR" },
    h3: { family: "h3", beta: 0, K: 24, T: 4, size: 60, staffing: 0.4, difficult: 0.8, mix_with_burden: 0, omit_mix: false, missing: 0, missing_type: "MCAR" },
    h4: { family: "h4", beta: 0, train: 400, calibration: 200, test: 400, alarm_budget: 0.1, horizon: 4, drift: 0.3 }
  };
  var SCENARIOS = {
    h1_null: {}, h1_small: { beta: 0.15 }, h1_large: { beta: 0.4 }, h1_few_contexts_null: { K: 6 }, h1_few_contexts: { beta: 0.15, K: 6 }, h1_many_contexts: { beta: 0.15, K: 48 },
    h1_more_respondents: { beta: 0.15, K: 6, N: 48 }, h1_noisy: { beta: 0.15, noise: 1.2 }, h1_strong_shocks_null: { context_shock: 0.8 }, h1_reverse: { reverse: 1.5 },
    h1_common_cause: { common: 0.4 }, h1_error_in_A: { beta: 0.4, error_A: 0.5 }, h1_missing_mcar: { beta: 0.4, missing: 0.3 }, h1_missing_mar: { beta: 0.4, missing: 0.3, missing_type: "MAR" },
    h1_missing_mnar: { beta: 0.4, missing: 0.3, missing_type: "MNAR" },
    h3_null: {}, h3_effect: { beta: 1 }, h3_mix_adjusted: { mix_with_burden: 0.6 }, h3_mix_ignored: { mix_with_burden: 0.6, omit_mix: true }, h3_missing_mcar: { beta: 1, missing: 0.2 },
    h3_missing_mnar: { beta: 1, missing: 0.2, missing_type: "MNAR" },
    h4_null: {}, h4_effect: { beta: 1.5 }
  };
  var LIMITS = { beta: [-2, 2], N: [4, 60], T: [3, 12], noise: [0.1, 3], context_shock: [0, 2], event: [0, 1], reverse: [0, 3], common: [0, 1], error_R: [0, 1], error_A: [0, 2],
    missing: [0, 0.45], size: [10, 200], staffing: [0, 2], difficult: [0, 2], mix_with_burden: [0, 0.7], train: [100, 2000], calibration: [50, 1000], test: [50, 2000],
    alarm_budget: [0.02, 0.5], horizon: [1, 12], drift: [0, 1] };
  var WHOLE = { N: 1, T: 1, size: 1, train: 1, calibration: 1, test: 1, horizon: 1 }, REP = { h1: repH1, h3: repH3, h4: repH4 };
  function params(name, over) { return copy(copy(DEFAULTS[name.slice(0, 2)], SCENARIOS[name]), over); }
  function checkParams(p) {
    var d = plain(p) && has(DEFAULTS, p.family) ? DEFAULTS[p.family] : null;
    if (!d || !sameKeys(p, Object.keys(d))) return ["FIELDS"];
    return Object.keys(p).filter(function (k) {
      var v = p[k];
      if (k === "K") return !has(T95, String(v));
      if (k === "missing_type") return ["MCAR", "MNAR"].concat(p.family === "h1" ? ["MAR"] : []).indexOf(v) < 0;
      if (k === "omit_mix") return typeof v !== "boolean";
      return has(LIMITS, k) && (!isNumber(v) || v < LIMITS[k][0] || v > LIMITS[k][1] || (has(WHOLE, k) && v !== Math.floor(v)));
    });
  }
  function quantile(v, q) { var h = (v.length - 1) * q, i = Math.floor(h); return v[i] + (h - i) * (v[Math.min(i + 1, v.length - 1)] - v[i]); }
  function wilson(k, n) {
    var z = 1.959963984540054, c = (k / n + z * z / (2 * n)) / (1 + z * z / n), h = z * Math.sqrt(k / n * (1 - k / n) / n + z * z / (4 * n * n)) / (1 + z * z / n);
    return [Math.max(0, c - h), Math.min(1, c + h)];
  }
  function summarize(p, results) {
    var good = results.filter(function (r) { return r !== null; }), out = { replications: results.length, failed: results.length - good.length, measures: {} };
    Object.keys(good[0] || {}).forEach(function (k) {
      var v = good.map(function (r) { return r[k]; }).filter(function (x) { return x !== null; }), n = v.length;
      if (!n) { out.measures[k] = { n: 0 }; return; }
      if (typeof v[0] === "boolean") { var yes = v.filter(Boolean).length; out.measures[k] = { n: n, share: yes / n, interval: wilson(yes, n) }; return; }
      var m = sum(v) / n, s = v.slice().sort(function (a, b) { return a - b; });
      var sd = n > 1 ? Math.sqrt(sum(v.map(function (x) { return (x - m) * (x - m); })) / (n - 1)) : 0;
      out.measures[k] = { n: n, mean: m, sd: sd, mcse: sd / Math.sqrt(n), q025: quantile(s, 0.025), q975: quantile(s, 0.975) };
    });
    if (good.length) out.bias = out.measures.estimate.mean - p.beta;
    return out;
  }
  function replicate(p, seed, rep) { return REP[p.family](p, seed, rep); }
  function simulate(p, reps, seed) {
    var bad = checkParams(p), r = [];
    if (bad.length || !isCount(reps) || reps < 1 || reps > 100000) throw new Error("invalid input: " + (bad.length ? bad : ["reps"]).join(", "));
    for (var i = 0; i < reps; i++) r.push(replicate(p, seed === undefined ? SEED : seed, i));
    return summarize(p, r);
  }

  var api = { MODEL_VERSION: MODEL_VERSION, DGP_VERSION: DGP_VERSION, SEED: SEED, SYNTHETIC: SYNTHETIC, LAYERS: LAYERS, MOVEMENT_PRESETS: MOVEMENT_PRESETS, movement: movement,
    cohort: cohort, compare: compare, CAPACITY_PRESETS: CAPACITY_PRESETS, MATCH_FIELDS: MATCH_FIELDS, VERDICTS: VERDICTS, SOURCE_STATUS: SOURCE_STATUS, RECORD_SCHEMA: RECORD_SCHEMA,
    KEYS: KEYS, match: match, judge: judge, checkRecords: checkRecords, tally: tally, find: find, day: day, RECORDS: RECORDS, STAGES: STAGES, TIMELINE: TIMELINE, orderKnown: orderKnown,
    PROCEDURES: PROCEDURES, PROC_STATES: PROC_STATES, boundary: boundary, BOUNDARY_PRESETS: BOUNDARY_PRESETS, reference: reference, close: close,
    Rng: Rng, SCENARIOS: SCENARIOS, LIMITS: LIMITS, WHOLE: WHOLE, CONTEXTS: Object.keys(T95).map(Number), params: params, checkParams: checkParams, replicate: replicate, summarize: summarize, simulate: simulate, COLUMNS: COLUMNS, dataset: dataset };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.FSRI_NVC_MODEL = api;
})(typeof window !== "undefined" ? window : this);
