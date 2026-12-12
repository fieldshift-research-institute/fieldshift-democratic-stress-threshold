/* Economic Security & Transition Capacity, model version 0.1.0 (FSRI-B45). Browser port of
   lab/economic-security-transition-capacity/model.py. The tests in website/tests/test_icd.py require it to reproduce
   reference_results.json. Synthetic demonstration only: not a benefit calculator and not an estimate for anyone. */
(function (root) {
  "use strict";
  var MODEL_VERSION = "0.1.0";

  // ------------------------------------------------------------ random numbers (identical to model.py)
  function Rng(seed) { this.a = seed >>> 0; this.spare = null; }
  Rng.prototype.uniform = function () {
    this.a = (this.a + 0x6D2B79F5) >>> 0;
    var a = this.a;
    var t = Math.imul(a ^ (a >>> 15), a | 1) >>> 0;
    t = ((t + (Math.imul(t ^ (t >>> 7), t | 61) >>> 0)) >>> 0) ^ t;
    t = t >>> 0;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  Rng.prototype.normal = function () {
    if (this.spare !== null) { var z = this.spare; this.spare = null; return z; }
    var u1 = 1.0 - this.uniform(), u2 = this.uniform();
    var r = Math.sqrt(-2.0 * Math.log(u1));
    this.spare = r * Math.sin(2.0 * Math.PI * u2);
    return r * Math.cos(2.0 * Math.PI * u2);
  };

  function logistic(x) {
    if (x >= 0) return 1.0 / (1.0 + Math.exp(-x));
    var e = Math.exp(x);
    return e / (1.0 + e);
  }
  function sum(a) { var s = 0; for (var i = 0; i < a.length; i++) s += a[i]; return s; }
  function assign(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }

  // ------------------------------------------------------------ M1: policy engine and margins
  function benefitDays(rules, qm, total, consec) {
    if (qm === null || total === null || consec === null || qm === undefined || total === undefined || consec === undefined) return null;
    var ic = rules.income_condition;
    if (total >= ic.total_min_sek && qm >= ic.min_qualifying_months) {
      for (var i = 0; i < rules.period_days.length; i++) if (qm >= rules.period_days[i].min_months) return rules.period_days[i].days;
    }
    if (consec >= rules.alternative_rule.consecutive_months) return rules.alternative_rule.days;
    return 0;
  }
  function levelPct(rules, membership, day) {
    var pct = rules.levels_pct[membership];
    for (var i = 0; i < rules.step_downs.length; i++) if (day > rules.step_downs[i].after_days) pct -= rules.step_downs[i].minus_pct_points;
    return pct;
  }
  function monthlyBase(rules, total) {
    if (total === null || total === undefined) return null;
    var base = total / rules.reference_period_months, cap = rules.monthly_base_cap_sek;
    return cap !== null ? Math.min(base, cap) : base;
  }
  function marginPath(rules, p) {
    var days = benefitDays(rules, p.qualifying_months, p.total_income, p.consecutive_months);
    var base = monthlyBase(rules, p.total_income), dpm = rules.days_per_month;
    var out = [], buffer = +p.buffer, exhausted = null;
    for (var m = 1; m <= p.horizon; m++) {
      var gross = 0.0;
      for (var day = (m - 1) * dpm + 1; day <= m * dpm; day++) {
        if (days && day <= days) gross += base * levelPct(rules, p.membership, day) / 100.0 / dpm;
      }
      var net = gross * p.net_share, margin = net - p.expenses - p.search_costs;
      buffer += margin;
      if (exhausted === null && buffer < 0) exhausted = m;
      out.push({month: m, gross: gross, net: net, margin: margin, buffer: buffer});
    }
    return {days: days, base: base, months: out, buffer_exhausted_month: exhausted};
  }

  // ------------------------------------------------------------ M2: transitions
  var STATES = ["E", "T", "K", "A", "X"];
  function exitProbs(p, d, inc, cap) {
    var eta = [], i;
    for (i = 0; i < STATES.length; i++) {
      var j = STATES[i], e = p.a[j] + p.delta[j] * d / 12.0;
      if (j === "E" || j === "T") e += p.beta_I * inc + p.beta_C * cap;
      eta.push(e);
    }
    var m = Math.max(0.0, Math.max.apply(null, eta)), w = [];
    for (i = 0; i < eta.length; i++) w.push(Math.exp(eta[i] - m));
    var den = Math.exp(-m) + sum(w);
    return w.map(function (x) { return x / den; });
  }
  function signals(rules, p, months) {
    var path = marginPath(rules, assign(p, {horizon: months}));
    var prior = p.total_income ? p.total_income / 12.0 : null, inc = [], cap = [];
    path.months.forEach(function (row) {
      var r = prior ? row.gross / prior : 0.0;
      inc.push(Math.min(1.0, Math.max(0.0, 1.0 - r)));
      var left = p.expenses > 0 ? Math.max(0.0, row.buffer) / p.expenses : 1.0;
      cap.push(Math.min(1.0, Math.max(0.0, left / p.buffer_scale)));
    });
    return {inc: inc, cap: cap};
  }
  function transitions(rules, p, horizon) {
    var D = p.max_duration, sg = signals(rules, p, D), inc = sg.inc, cap = sg.cap;
    var u = [], d, i, t;
    for (d = 0; d < D; d++) u.push(0.0);
    u[0] = 1.0;
    var s = {E: 0, T: 0, K: 0, A: 0, X: 0}, rows = [], recurrent = 0.0, first = {E: 0, T: 0, K: 0, A: 0, X: 0}, still = 1.0;
    for (t = 0; t <= horizon; t++) {
      var row = {t: t, U: sum(u), recurrent: recurrent, first_spell_survival: still};
      STATES.forEach(function (j) { row[j] = s[j]; row["cif_" + j] = first[j]; });
      rows.push(row);
      var nu = [], ns = {E: 0, T: 0, K: 0, A: 0, X: 0};
      for (d = 0; d < D; d++) nu.push(0.0);
      var dt = Math.min(t, D - 1), pf = exitProbs(p, dt, inc[dt], cap[dt]);
      for (i = 0; i < STATES.length; i++) first[STATES[i]] += still * pf[i];
      still *= 1.0 - sum(pf);
      for (d = 0; d < D; d++) {
        if (u[d] === 0.0) continue;
        var pr = exitProbs(p, d, inc[d], cap[d]);
        for (i = 0; i < STATES.length; i++) ns[STATES[i]] += u[d] * pr[i];
        nu[Math.min(d + 1, D - 1)] += u[d] * (1.0 - sum(pr));
      }
      var back = s.E * p.sep_E + s.T * p.sep_T + s.K * p.end_K + s.A * p.back_A;
      recurrent += s.E * p.sep_E + s.T * p.sep_T;
      ns.E += s.E * (1 - p.sep_E) + s.T * p.perm_T;
      ns.T += s.T * (1 - p.sep_T - p.perm_T);
      ns.K += s.K * (1 - p.end_K - p.to_E_K);
      ns.E += s.K * p.to_E_K;
      ns.A += s.A * (1 - p.back_A);
      ns.X += s.X;
      nu[0] += back;
      u = nu; s = ns;
    }
    return rows;
  }

  // ------------------------------------------------------------ M3: channels
  function channels(q) {
    var eta0 = q.alpha + q.bI * q.I + q.bC * q.C + q.bO * q.O + q.bM * q.M;
    var eta1 = eta0 + q.bI * q.dI + q.bC * q.dC;
    var p0 = logistic(eta0), p1 = logistic(eta1), slope = p0 * (1 - p0);
    return {p0: p0, p1: p1, total: p1 - p0, incentive_linear: q.bI * q.dI, capacity_linear: q.bC * q.dC,
      incentive_marginal: slope * q.bI * q.dI, capacity_marginal: slope * q.bC * q.dC, divergence: q.dI > 0 && q.dC < 0};
  }

  // ------------------------------------------------------------ estimation
  function solve(a, b) {
    var n = b.length, m = a.map(function (row, i) { return row.slice().concat([b[i]]); }), c, r, k;
    for (c = 0; c < n; c++) {
      var piv = c;
      for (r = c + 1; r < n; r++) if (Math.abs(m[r][c]) > Math.abs(m[piv][c])) piv = r;
      if (Math.abs(m[piv][c]) < 1e-300) throw new Error("singular");
      var tmp = m[c]; m[c] = m[piv]; m[piv] = tmp;
      for (r = 0; r < n; r++) {
        if (r === c) continue;
        var f = m[r][c] / m[c][c];
        for (k = c; k <= n; k++) m[r][k] -= f * m[c][k];
      }
    }
    var out = [];
    for (var i = 0; i < n; i++) out.push(m[i][n] / m[i][i]);
    return out;
  }
  function inverse(a) {
    var n = a.length, cols = [];
    for (var j = 0; j < n; j++) { var e = []; for (var i = 0; i < n; i++) e.push(i === j ? 1.0 : 0.0); cols.push(solve(a, e)); }
    return a.map(function (_r, i) { return cols.map(function (col) { return col[i]; }); });
  }
  function dot(b, x) { var s = 0; for (var i = 0; i < b.length; i++) s += b[i] * x[i]; return s; }
  function fitLogit(X, y, iters, tol) {
    iters = iters || 50; tol = tol || 1e-10;
    var k = X[0].length, b = [], i, a, c, it = 0, converged = false;
    for (i = 0; i < k; i++) b.push(0.0);
    for (it = 1; it <= iters; it++) {
      var g = [], h = [];
      for (a = 0; a < k; a++) { g.push(0.0); h.push(new Array(k).fill(0.0)); }
      for (i = 0; i < X.length; i++) {
        var xi = X[i], pi = logistic(dot(b, xi)), w = pi * (1 - pi), r = y[i] - pi;
        for (a = 0; a < k; a++) { g[a] += xi[a] * r; var xa = xi[a] * w; for (c = a; c < k; c++) h[a][c] += xa * xi[c]; }
      }
      for (a = 0; a < k; a++) for (c = 0; c < a; c++) h[a][c] = h[c][a];
      var step = solve(h, g);
      for (a = 0; a < k; a++) b[a] += step[a];
      if (Math.max.apply(null, step.map(Math.abs)) < tol) { converged = true; break; }
    }
    if (it > iters) it = iters;
    var H = [];
    for (a = 0; a < k; a++) H.push(new Array(k).fill(0.0));
    for (i = 0; i < X.length; i++) {
      var p2 = logistic(dot(b, X[i])), w2 = p2 * (1 - p2);
      for (a = 0; a < k; a++) for (c = 0; c < k; c++) H[a][c] += X[i][a] * w2 * X[i][c];
    }
    var cov = inverse(H);
    return {b: b, se: cov.map(function (row, j) { return Math.sqrt(Math.max(row[j], 0.0)); }), converged: converged, iterations: it};
  }
  function logLoss(X, y, b) {
    var s = 0;
    for (var i = 0; i < X.length; i++) {
      var pi = Math.min(1 - 1e-12, Math.max(1e-12, logistic(dot(b, X[i]))));
      s -= y[i] * Math.log(pi) + (1 - y[i]) * Math.log(1 - pi);
    }
    return s / y.length;
  }
  var Z95 = 1.959963984540054;
  function covers(est, se, v) { return est - Z95 * se <= v && v <= est + Z95 * se; }
  function significant(est, se) { return Math.abs(est) > Z95 * se; }

  // ------------------------------------------------------------ synthetic data
  var BASE_DGP = {alpha: -0.4, bI: 0.0, bC: 0.0, bO: 0.6, gI: 1.0, gC: 1.0, rhoCO: 0.0, sd: 1.0, me: 0.0, het: 0.0};
  function simulate(rng, n, g) {
    var rows = [];
    for (var i = 0; i < n; i++) {
      var P = rng.uniform() < 0.5 ? 1.0 : 0.0, G = rng.uniform() < 0.5 ? 1.0 : 0.0, O = rng.normal();
      var I = g.gI * P + g.sd * rng.normal();
      var C = -g.gC * P + g.rhoCO * O + g.sd * rng.normal();
      var Cobs = C + g.me * rng.normal();
      var het = g.het * (G === 0.0 ? 1.0 : -1.0) * P;
      var eta = g.alpha + g.bI * I + g.bC * C + g.bO * O + het;
      var Y = rng.uniform() < logistic(eta) ? 1.0 : 0.0;
      rows.push({P: P, G: G, O: O, I: I, C: Cobs, Y: Y});
    }
    return rows;
  }
  function design(rows, cols) {
    return {X: rows.map(function (r) { return [1.0].concat(cols.map(function (c) { return r[c]; })); }), y: rows.map(function (r) { return r.Y; })};
  }
  function fitRows(rows, cols) { var d = design(rows, cols); return fitLogit(d.X, d.y); }
  function rate(flags) { return flags.filter(Boolean).length / flags.length; }

  function selectionHazards(hazards, weights, months) {
    var out = [];
    for (var t = 0; t < months; t++) {
      var surv = hazards.map(function (h, i) { return weights[i] * Math.pow(1 - h, t); });
      out.push(sum(surv.map(function (s, i) { return s * hazards[i]; })) / sum(surv));
    }
    return out;
  }

  // Each test is a step function so that the page can run it without blocking (one data set per step).
  function mechanismCheck(seed, reps, n, dgp, check) {
    var rng = new Rng(seed), flags = [], conv = 0;
    for (var r = 0; r < reps; r++) {
      var rows = simulate(rng, n, dgp), f = fitRows(rows, ["I", "C", "O"]), ft = fitRows(rows, ["P", "O"]);
      conv += f.converged ? 1 : 0;
      flags.push(check(f, ft));
    }
    return {share: rate(flags), converged: conv / reps};
  }

  function falsificationTests(seed, reps, n, displacement) {
    var d = BASE_DGP, out = [];
    function add(id, name, expected, actual, ok, params) {
      out.push({id: id, name: name, expected: expected, actual: actual, status: ok ? "PASS" : "FAIL", params: params, seed: seed, reps: reps, n: n});
    }
    var tests = {
      A: function () {
        var a = mechanismCheck(seed + 1, reps, n, assign(d, {bI: 0.8}), function (f) { return significant(f.b[2], f.se[2]); });
        add("A", "incentive_only", "false capacity findings <= 0.15", a.share, a.share <= 0.15, {bI: 0.8, bC: 0.0});
      },
      B: function () {
        var b = mechanismCheck(seed + 2, reps, n, assign(d, {bC: 0.8}), function (f) { return significant(f.b[1], f.se[1]); });
        add("B", "capacity_only", "false incentive findings <= 0.15", b.share, b.share <= 0.15, {bI: 0.0, bC: 0.8});
      },
      C: function () {
        var c = mechanismCheck(seed + 3, reps, n, d, function (f, ft) { return significant(ft.b[1], ft.se[1]); });
        add("C", "null_mechanism", "false total effects <= 0.15", c.share, c.share <= 0.15, {bI: 0.0, bC: 0.0});
      },
      D: function () {
        var g = assign(d, {bI: 0.8, bC: 0.8});
        var dd = mechanismCheck(seed + 4, reps, n, g, function (f) { return significant(f.b[1], f.se[1]) && significant(f.b[2], f.se[2]); });
        var dt = mechanismCheck(seed + 4, reps, n, g, function (f, ft) { return significant(ft.b[1], ft.se[1]); });
        add("D", "opposing_mechanisms", "both channels found >= 0.70; total effect found <= 0.20", [dd.share, dt.share],
          dd.share >= 0.70 && dt.share <= 0.20, {bI: 0.8, bC: 0.8, gI: 1, gC: 1});
      },
      E: function () {
        var rng = new Rng(seed + 5), naive = [], adj = [];
        for (var r = 0; r < reps; r++) {
          var rows = [];
          [0.0, 1.0].forEach(function (t) {
            var part = simulate(rng, Math.floor(n / 2), assign(d, {bO: 0.8}));
            part.forEach(function (row) {
              row.P = t; row.O = row.O - 0.8 * t;
              row.Y = rng.uniform() < logistic(d.alpha + 0.8 * row.O) ? 1.0 : 0.0;
            });
            rows = rows.concat(part);
          });
          var fn = fitRows(rows, ["P"]), fa = fitRows(rows, ["P", "O"]);
          naive.push(significant(fn.b[1], fn.se[1]) && fn.b[1] < 0);
          adj.push(significant(fa.b[1], fa.se[1]));
        }
        add("E", "common_external_shock", "naive before-after finds a 'reform effect' >= 0.70; adjusted <= 0.15",
          [rate(naive), rate(adj)], rate(naive) >= 0.70 && rate(adj) <= 0.15, {shock: -0.8});
      },
      F: function () {
        var h = selectionHazards([0.25, 0.05], [0.5, 0.5], 12);
        add("F", "selection_after_day_100", "aggregate hazard falls although no individual hazard changes", [h[0], h[5]],
          h[5] < h[0] - 0.02, {hazards: [0.25, 0.05], weights: [0.5, 0.5]});
      },
      G: function () {
        var g = displacement();
        add("G", "displacement", "unemployment share falls while the employment share does not rise", g,
          g.unemployed_change < -0.001 && g.employed_change <= 1e-12, {logit_shift_A: 1.0});
      },
      H: function () {
        var rng = new Rng(seed + 8), agg = [], sub = [];
        for (var r = 0; r < reps; r++) {
          var rows = simulate(rng, n, assign(d, {het: 0.8}));
          var fa = fitRows(rows, ["P"]);
          agg.push(significant(fa.b[1], fa.se[1]));
          var f0 = fitRows(rows.filter(function (x) { return x.G === 0.0; }), ["P"]);
          var f1 = fitRows(rows.filter(function (x) { return x.G === 1.0; }), ["P"]);
          sub.push(f0.b[1] > 0 && f1.b[1] < 0 && significant(f0.b[1], f0.se[1]) && significant(f1.b[1], f1.se[1]));
        }
        add("H", "heterogeneous_effects", "aggregate found <= 0.20; both subgroups found with opposite signs >= 0.70",
          [rate(agg), rate(sub)], rate(agg) <= 0.20 && rate(sub) >= 0.70, {het: 0.8});
      },
      I: function () {
        out.push({id: "I", name: "democratic_mobilization", expected: null, actual: null, status: "NOT_APPLICABLE", params: {},
          seed: null, reps: 0, n: 0, reason: "The democratic capacity model waits for an owner decision (FSRI-B45 (3))."});
      },
      J: function () {
        var rng = new Rng(seed + 10), gains = [], cf = [];
        for (var r = 0; r < reps; r++) {
          var g = assign(d, {bI: 0.8, rhoCO: 0.6});
          var train = simulate(rng, n, g), test = simulate(rng, n, g);
          var f0 = fitRows(train, ["I", "O"]), f3 = fitRows(train, ["I", "O", "C"]);
          var d0 = design(test, ["I", "O"]), d3 = design(test, ["I", "O", "C"]);
          gains.push(logLoss(d0.X, d0.y, f0.b) - logLoss(d3.X, d3.y, f3.b));
          cf.push(significant(f3.b[3], f3.se[3]));
        }
        var mg = sum(gains) / gains.length;
        add("J", "absorption_failure", "mean out-of-sample log-loss gain of adding C < 0.005; C found <= 0.15",
          [mg, rate(cf)], mg < 0.005 && rate(cf) <= 0.15, {bI: 0.8, bC: 0.0, rhoCO: 0.6});
      }
    };
    return {ids: ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"], run: function (id) { tests[id](); return out[out.length - 1]; }, results: out};
  }

  var RECOVERY_SCENARIOS = [
    {id: "N500-bC0", n: 500, bC: 0.0, me: 0.0}, {id: "N500-bC05", n: 500, bC: 0.5, me: 0.0},
    {id: "N2000-bC0", n: 2000, bC: 0.0, me: 0.0}, {id: "N2000-bC05", n: 2000, bC: 0.5, me: 0.0},
    {id: "N2000-bC05-me05", n: 2000, bC: 0.5, me: 0.5}];
  var ACCEPTANCE = {abs_bias_max: 0.05, rmse_max: 0.12, coverage_min: 0.88, coverage_max: 0.99, type1_max: 0.10, power_min: 0.80};

  function recoveryScenario(seed, reps, k, sc) {
    var rng = new Rng(seed + 101 * k), dgp = assign(BASE_DGP, {bI: 0.6, bC: sc.bC, me: sc.me});
    var ests = [], cov = [], rej = [], conv = 0;
    for (var r = 0; r < reps; r++) {
      var f = fitRows(simulate(rng, sc.n, dgp), ["I", "C", "O"]);
      conv += f.converged ? 1 : 0;
      ests.push(f.b[2]); cov.push(covers(f.b[2], f.se[2], sc.bC)); rej.push(significant(f.b[2], f.se[2]));
    }
    var bias = sum(ests.map(function (e) { return e - sc.bC; })) / reps;
    var rmse = Math.sqrt(sum(ests.map(function (e) { return (e - sc.bC) * (e - sc.bC); })) / reps);
    var row = assign(sc, {reps: reps, seed: seed + 101 * k, true_bC: sc.bC, bias: bias, rmse: rmse, coverage: rate(cov),
      rejection_rate: rate(rej), converged: conv / reps});
    if (sc.me > 0) row.status = Math.abs(bias) > ACCEPTANCE.abs_bias_max ? "LIMITATION_SHOWN" : "PASS";
    else if (sc.n < 2000) row.status = "INFORMATION";
    else {
      var ok = Math.abs(bias) <= ACCEPTANCE.abs_bias_max && rmse <= ACCEPTANCE.rmse_max &&
        row.coverage >= ACCEPTANCE.coverage_min && row.coverage <= ACCEPTANCE.coverage_max;
      ok = ok && (sc.bC === 0 ? row.rejection_rate <= ACCEPTANCE.type1_max : row.rejection_rate >= ACCEPTANCE.power_min);
      row.status = ok ? "PASS" : "FAIL";
    }
    return row;
  }

  var DEFAULT_MARGIN = {qualifying_months: 12, total_income: 360000, consecutive_months: 12, membership: "MEMBER_12",
    net_share: 0.75, expenses: 16000, search_costs: 800, buffer: 30000, horizon: 18};
  var DEFAULT_PROFILE = assign(DEFAULT_MARGIN, {buffer_scale: 6.0, max_duration: 24,
    a: {E: -2.6, T: -3.2, K: -4.0, A: -4.6, X: -5.0}, delta: {E: -0.4, T: -0.2, K: 0.0, A: 0.4, X: 0.4},
    beta_I: 0.8, beta_C: 0.8, sep_E: 0.01, sep_T: 0.08, perm_T: 0.03, end_K: 0.08, to_E_K: 0.05, back_A: 0.03});
  var DEFAULT_CHANNELS = {alpha: -0.5, bI: 0.8, bC: 0.8, bO: 0.6, bM: 0.4, I: 0.3, C: 0.6, O: 0.0, M: 0.0, dI: 0.2, dC: -0.2};

  function displacementCheck(rules) {
    var p = DEFAULT_PROFILE, base = transitions(rules, p, 12)[12];
    var q = assign(p, {a: assign(p.a, {A: p.a.A + 1.0})}), alt = transitions(rules, q, 12)[12];
    return {unemployed_change: alt.U - base.U, employed_change: (alt.E + alt.T) - (base.E + base.T)};
  }

  root.FSRI_ICD_MODEL = {
    MODEL_VERSION: MODEL_VERSION, Rng: Rng, logistic: logistic, benefitDays: benefitDays, levelPct: levelPct,
    monthlyBase: monthlyBase, marginPath: marginPath, STATES: STATES, exitProbs: exitProbs, transitions: transitions,
    channels: channels, fitLogit: fitLogit, logLoss: logLoss, simulate: simulate, design: design, fitRows: fitRows,
    selectionHazards: selectionHazards, falsificationTests: falsificationTests, displacementCheck: displacementCheck,
    recoveryScenario: recoveryScenario, RECOVERY_SCENARIOS: RECOVERY_SCENARIOS, ACCEPTANCE: ACCEPTANCE,
    BASE_DGP: BASE_DGP, DEFAULT_MARGIN: DEFAULT_MARGIN, DEFAULT_PROFILE: DEFAULT_PROFILE, DEFAULT_CHANNELS: DEFAULT_CHANNELS,
    covers: covers, significant: significant, assign: assign
  };
  if (typeof module !== "undefined" && module.exports) module.exports = root.FSRI_ICD_MODEL;
})(typeof window !== "undefined" ? window : this);
