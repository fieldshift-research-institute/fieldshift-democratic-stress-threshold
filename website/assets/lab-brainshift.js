/* BrainShift method lab, browser tool (FSRI-TOOL-BRAINSHIFT, FSRI-B33). Synthetic demonstration model.
   Port of lab/brainshift/model.py; website/tests/test_brainshift.py checks it against
   lab/brainshift/reference_results.json. Everything runs in this browser; nothing is sent or stored. */
(function () {
  "use strict";

  var VERSION = "0.1.0", SCHEMA = "brainshift-run/1";
  var LABEL = "Synthetic demonstration model. Parameters are illustrative and are not estimates of real people's " +
    "cognition, personality, empathy or intentions.";
  var SQRT3 = Math.sqrt(3), QUANTILES = [0.1, 0.3, 0.5, 0.7, 0.9], MIN_CATEGORY = 5;
  var DELTA = 0.01, Z_CRIT = 2.0, MARGIN_M3 = 0.05, MIN_ORIGINS = 8, MIN_TRAIN = 40, MIN_TEST = 20;
  var REGIME_RATIO = 0.5, MIN_SEGMENT = 2, LAM_GRID = [2, 4, 8];
  var DTS = [0.001, 0.0025, 0.005, 0.01, 0.02];
  var LIMITS = { n_per_condition: [10, 2000], t_max: [0.5, 5], blocks: [4, 40], block_trials: [10, 400] };
  var BOUNDS = { v: [-4, 12], a: [0.5, 3], zr: [0.2, 0.8], ter: [0.1, 0.6], lam: [0, 10] };
  var STEPS = { v: 0.5, a: 0.25, ter: 0.05 };
  var MAX_IMPORT_BYTES = 1048576;

  /* ---------------------------------------------------------------------------------------------- random numbers */
  function Rng(seed) { this.s = seed >>> 0; }
  Rng.prototype.u = function () {
    this.s = (this.s + 0x6D2B79F5) >>> 0;
    var a = this.s;
    var t = Math.imul(a ^ (a >>> 15), 1 | a) >>> 0;
    t = ((t + (Math.imul(t ^ (t >>> 7), 61 | t) >>> 0)) >>> 0) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  Rng.prototype.z = function () {
    var acc = 0.0;
    for (var i = 0; i < 4; i++) acc = acc + this.u();
    return (acc - 2.0) * SQRT3;
  };

  /* -------------------------------------------------------------------------------------------------- simulation */
  function num(x) { return typeof x === "number" && isFinite(x); }
  function inRange(x, b) { return num(x) && x >= b[0] && x <= b[1]; }

  function checkParams(p, model) {
    ["a", "zr", "ter"].forEach(function (k) {
      if (!inRange(p[k], BOUNDS[k])) throw new Error(k + " must be a number in [" + BOUNDS[k][0] + ", " + BOUNDS[k][1] + "]");
    });
    if (!Array.isArray(p.v) || !p.v.every(function (x) { return inRange(x, BOUNDS.v); }))
      throw new Error("v must be numbers in [" + BOUNDS.v[0] + ", " + BOUNDS.v[1] + "]");
    var lam = p.lam === undefined ? 0 : p.lam;
    if (model === "M1" && lam !== 0) throw new Error("M1 has no leak");
    if (!inRange(lam, BOUNDS.lam)) throw new Error("lam must be in [0, 10]");
  }

  function checkNumerics(dt, tMax) {
    if (DTS.indexOf(dt) < 0) throw new Error("dt must be one of " + DTS.join(", "));
    if (!inRange(tMax, LIMITS.t_max)) throw new Error("t_max must be in [0.5, 5]");
  }

  function trial(rng, v, a, zr, ter, lam, dt, nmax, sq) {
    var x = zr * a, k = 0;
    while (k < nmax) {
      k += 1;
      x = x + (v - lam * x) * dt + sq * rng.z();
      if (x >= a) return [1, ter + k * dt];
      if (x <= 0) return [0, ter + k * dt];
    }
    return [null, null];
  }

  function simulate(model, p, conditions, n, seed, dt, tMax) {
    dt = dt === undefined ? 0.005 : dt; tMax = tMax === undefined ? 2.5 : tMax;
    checkParams(p, model);
    checkNumerics(dt, tMax);
    if (p.v.length !== conditions.length) throw new Error("one drift per condition");
    if (!(Number.isInteger(n) && n >= LIMITS.n_per_condition[0] && n <= LIMITS.n_per_condition[1]))
      throw new Error("n_per_condition must be in [10, 2000]");
    var rng = new Rng(seed), nmax = Math.round(tMax / dt), sq = Math.sqrt(dt);
    var lam = model === "M2" ? (p.lam || 0) : 0, out = [];
    for (var i = 0; i < n; i++) {
      for (var c = 0; c < conditions.length; c++) {
        var r = trial(rng, p.v[c], p.a, p.zr, p.ter, lam, dt, nmax, sq);
        out.push({ trial: out.length, condition: conditions[c], choice: r[0], rt: r[1] });
      }
    }
    return out;
  }

  /* ----------------------------------------------------------------------------------------------------- summary */
  function total(xs) { var t = 0.0; for (var i = 0; i < xs.length; i++) t += xs[i]; return t; }
  function asc(a, b) { return a - b; }

  function quantile(xs, q) {
    var h = (xs.length - 1) * q, lo = Math.floor(h);
    if (lo + 1 >= xs.length) return xs[xs.length - 1];
    return xs[lo] + (h - lo) * (xs[lo + 1] - xs[lo]);
  }

  function summarise(data, conditions) {
    var out = {};
    conditions.forEach(function (name) {
      var rows = data.filter(function (d) { return d.condition === name; }), n = rows.length;
      var cor = rows.filter(function (d) { return d.choice === 1; }).map(function (d) { return d.rt; }).sort(asc);
      var err = rows.filter(function (d) { return d.choice === 0; }).map(function (d) { return d.rt; }).sort(asc);
      var om = n - cor.length - err.length;
      out[name] = {
        n: n, p_correct: n ? cor.length / n : 0, p_error: n ? err.length / n : 0, p_omission: n ? om / n : 0,
        q_correct: cor.length >= MIN_CATEGORY ? QUANTILES.map(function (q) { return quantile(cor, q); }) : null,
        q_error: err.length >= MIN_CATEGORY ? QUANTILES.map(function (q) { return quantile(err, q); }) : null,
        mean_rt_correct: cor.length ? total(cor) / cor.length : null
      };
    });
    return out;
  }

  function binEdges(train, conditions) {
    var out = {};
    conditions.forEach(function (name) {
      var rows = train.filter(function (d) { return d.condition === name; }), e = {};
      [["correct", 1], ["error", 0]].forEach(function (kc) {
        var xs = rows.filter(function (d) { return d.choice === kc[1]; }).map(function (d) { return d.rt; }).sort(asc);
        var qs = xs.length >= 20 ? QUANTILES : xs.length >= 10 ? [0.5] : [];
        e[kc[0]] = qs.map(function (q) { return quantile(xs, q); });
      });
      out[name] = e;
    });
    return out;
  }

  function nBins(e) { return e.correct.length + 1 + e.error.length + 1 + 1; }

  function binOf(d, e) {
    if (d.choice === null) return nBins(e) - 1;
    var edges = d.choice === 1 ? e.correct : e.error, j = 0;
    while (j < edges.length && d.rt > edges[j]) j++;
    return d.choice === 1 ? j : e.correct.length + 1 + j;
  }

  function binProbs(data, conditions, edges) {
    var out = {};
    conditions.forEach(function (name) {
      var e = edges[name], k = nBins(e), counts = [], n = 0, i;
      for (i = 0; i < k; i++) counts.push(0);
      for (i = 0; i < data.length; i++) if (data[i].condition === name) { counts[binOf(data[i], e)] += 1; n += 1; }
      out[name] = counts.map(function (c) { return (c + 0.5) / (n + 0.5 * k); });
    });
    return out;
  }

  function trialScores(data, probs, edges) {
    return data.map(function (d) { return Math.log(probs[d.condition][binOf(d, edges[d.condition])]); });
  }

  function negLogScore(data, probs, edges) { return -total(trialScores(data, probs, edges)); }

  /* ----------------------------------------------------------------------------------------------------- fitting */
  function clamp(k, x) { var b = BOUNDS[k]; return x < b[0] ? b[0] : x > b[1] ? b[1] : x; }
  function round3(x) { return Math.floor(x * 1000 + 0.5) / 1000; }

  function momentStart(obs, conditions) {
    var q10 = conditions.filter(function (c) { return obs[c].q_correct !== null; }).map(function (c) { return obs[c].q_correct[0]; });
    var ter = q10.length ? clamp("ter", round3(0.75 * Math.min.apply(null, q10))) : 0.3, ls = [], aa = [];
    conditions.forEach(function (c) {
      var o = obs[c], resp = o.p_correct + o.p_error;
      var pc = (o.p_correct * o.n + 0.5) / (resp * o.n + 1.0), L = Math.log(pc / (1 - pc));
      if (Math.abs(L) < 0.05) L = L >= 0 ? 0.05 : -0.05;
      var mdt = (o.mean_rt_correct !== null ? o.mean_rt_correct : 1.0) - ter;
      if (mdt < 0.05) mdt = 0.05;
      var e = Math.exp(L);
      aa.push(Math.sqrt(2 * L * mdt * (e + 1) / (e - 1)));
      ls.push(L);
    });
    var a = clamp("a", round3(total(aa) / aa.length)), out = { a: a, ter: ter };
    for (var i = 0; i < conditions.length; i++) out["v" + i] = clamp("v", round3(ls[i] / a));
    return out;
  }

  /* Generator: yields after every evaluation so that the page can show progress and cancel. */
  function* fitGen(model, train, conditions, fitSeed, o) {
    var budget = o.budget, sims = o.sims, dt = o.dt, tMax = o.tMax, lam = o.lam || 0, zr = 0.5, i;
    var names = [];
    for (i = 0; i < conditions.length; i++) names.push("v" + i);
    names.push("a", "ter");
    function params(xx) {
      var v = []; for (var c = 0; c < conditions.length; c++) v.push(xx["v" + c]);
      return { v: v, a: xx.a, zr: zr, ter: xx.ter, lam: lam };
    }
    var edges = binEdges(train, conditions);
    function f(xx) { return negLogScore(train, binProbs(simulate(model, params(xx), conditions, sims, fitSeed, dt, tMax), conditions, edges), edges); }
    var start = o.start || momentStart(summarise(train, conditions), conditions), x = {};
    names.forEach(function (k) { x[k] = start[k]; });
    var best = f(x), evals = 1, step = {};
    names.forEach(function (k) { step[k] = STEPS[k.charAt(0) === "v" ? "v" : k]; });
    yield evals;
    while (evals < budget) {
      var improved = false;
      for (var ni = 0; ni < names.length; ni++) {
        var k = names[ni], key = k.charAt(0) === "v" ? "v" : k;
        for (var si = 0; si < 2; si++) {
          if (evals >= budget) break;
          var cand = Object.assign({}, x);
          cand[k] = clamp(key, x[k] + (si === 0 ? 1.0 : -1.0) * step[k]);
          if (cand[k] === x[k]) continue;
          var val = f(cand);
          evals += 1;
          yield evals;
          if (val < best) { best = val; x = cand; improved = true; break; }
        }
      }
      if (!improved) names.forEach(function (k) { step[k] = step[k] / 2.0; });
    }
    return { params: params(x), train_neg_log_score: best, evaluations: evals };
  }

  function* fitM2Gen(train, conditions, fitSeed, m1, o) {
    var best = Object.assign({}, m1, { evaluations: 0 }), sum = 0;
    for (var li = 0; li < LAM_GRID.length; li++) {
      var lam = LAM_GRID[li], st = { a: m1.params.a, ter: m1.params.ter };
      for (var c = 0; c < conditions.length; c++) st["v" + c] = clamp("v", round3(m1.params.v[c] + lam * m1.params.a / 2));
      var m = yield* fitGen("M2", train, conditions, fitSeed, Object.assign({}, o, { start: st, lam: lam }));
      sum += m.evaluations;
      if (m.train_neg_log_score < best.train_neg_log_score) best = m;
    }
    return Object.assign({}, best, { evaluations: sum });
  }

  function decide(simple, complex, nTrain, nTest, a, b, delta, z) {
    delta = delta === undefined ? DELTA : delta; z = z === undefined ? Z_CRIT : z;
    var diffs = [], i;
    for (i = 0; i < simple.length; i++) diffs.push(complex[i] - simple[i]);
    var n = diffs.length, mean = total(diffs) / n, v = 0.0;
    for (i = 0; i < n; i++) v += (diffs[i] - mean) * (diffs[i] - mean);
    var se = n > 1 ? Math.sqrt(v / (n - 1) / n) : Infinity, verdict;
    if (nTrain < MIN_TRAIN || nTest < MIN_TEST) verdict = "INSUFFICIENT_DATA";
    else if (se === 0) verdict = "NOT_DISTINGUISHABLE";
    else if (mean > delta && mean / se > z) verdict = b;
    else if (mean < -delta && -mean / se > z) verdict = a;
    else verdict = "NOT_DISTINGUISHABLE";
    return { mean_difference: mean, standard_error: se, verdict: verdict };
  }

  function defaults(o) {
    return Object.assign({ budget: 60, sims: 500, evalSims: 2000, dt: 0.005, tMax: 2.5 }, o || {});
  }

  function* compareGen(data, conditions, fitSeed, evalSeed, o) {
    o = defaults(o);
    var rounds = Math.floor(data.length / conditions.length);
    var cut = Math.floor(rounds * 2 / 3) * conditions.length;
    var train = data.slice(0, cut), test = data.slice(cut), edges = binEdges(train, conditions);
    function count(rows, c) { return rows.filter(function (d) { return d.condition === c; }).length; }
    var nTrain = Math.min.apply(null, conditions.map(function (c) { return count(train, c); }));
    var nTest = Math.min.apply(null, conditions.map(function (c) { return count(test, c); }));
    var res = { split: { rule: "time-ordered; first 2/3 of rounds train, last 1/3 test", train_trials: train.length, test_trials: test.length } };
    var scores = { m0: trialScores(test, binProbs(train, conditions, edges), edges) };
    var m1 = yield* fitGen("M1", train, conditions, fitSeed, o);
    var m2 = yield* fitM2Gen(train, conditions, fitSeed, m1, o);
    res.m0 = {};
    [["m1", m1, "M1"], ["m2", m2, "M2"]].forEach(function (t) {
      var pred = simulate(t[2], t[1].params, conditions, o.evalSims, evalSeed, o.dt, o.tMax);
      scores[t[0]] = trialScores(test, binProbs(pred, conditions, edges), edges);
      res[t[0]] = Object.assign({}, t[1]);
    });
    ["m0", "m1", "m2"].forEach(function (k) { res[k].test_mean_log_score = total(scores[k]) / scores[k].length; });
    res.h1 = decide(scores.m0, scores.m1, nTrain, nTest, "M0", "M1");
    res.h2 = decide(scores.m1, scores.m2, nTrain, nTest, "M1", "M2");
    res.edges = edges;
    return res;
  }

  function run(gen) { var r = gen.next(); while (!r.done) r = gen.next(); return r.value; }
  function fit(model, train, conditions, fitSeed, o) { return run(fitGen(model, train, conditions, fitSeed, defaults(o))); }
  function compare(data, conditions, fitSeed, evalSeed, o) {
    var r = run(compareGen(data, conditions, fitSeed, evalSeed, o)); delete r.edges; return r;
  }

  /* ----------------------------------------------------------------------------------------------- M3: blocks */
  function blockSeries(kind, v0, v1, a, ter, blocks, blockTrials, seed, changeBlock, dt, tMax) {
    dt = dt === undefined ? 0.005 : dt; tMax = tMax === undefined ? 2.5 : tMax;
    if (!(blocks >= LIMITS.blocks[0] && blocks <= LIMITS.blocks[1])) throw new Error("blocks must be in [4, 40]");
    if (!(blockTrials >= LIMITS.block_trials[0] && blockTrials <= LIMITS.block_trials[1])) throw new Error("block_trials must be in [10, 400]");
    checkNumerics(dt, tMax);
    var rng = new Rng(seed), nmax = Math.round(tMax / dt), sq = Math.sqrt(dt), drifts = [], ys = [];
    for (var b = 0; b < blocks; b++) {
      var v;
      if (kind === "stable") v = v0;
      else if (kind === "gradual") v = v0 + (v1 - v0) * b / (blocks - 1);
      else if (kind === "regime") v = b < changeBlock ? v0 : v1;
      else throw new Error("kind must be stable, gradual or regime");
      var cor = 0, resp = 0;
      for (var i = 0; i < blockTrials; i++) {
        var r = trial(rng, v, a, 0.5, ter, 0.0, dt, nmax, sq);
        if (r[0] !== null) { resp += 1; cor += r[0]; }
      }
      drifts.push(v);
      ys.push(Math.log((cor + 0.5) / (resp - cor + 0.5)));
    }
    return { drift: drifts, y: ys };
  }

  function forecast(rule, ys) {
    var b = ys.length, mean = total(ys) / b, i;
    if (rule === "stable" || b < 2) return mean;
    if (rule === "gradual") {
      var xm = (b - 1) / 2.0, sxx = 0.0, sxy = 0.0;
      for (i = 0; i < b; i++) { sxx += (i - xm) * (i - xm); sxy += (i - xm) * (ys[i] - mean); }
      return mean + sxy / sxx * (b - xm);
    }
    if (rule === "regime") {
      var sse1 = 0.0;
      for (i = 0; i < b; i++) sse1 += (ys[i] - mean) * (ys[i] - mean);
      var best = sse1, bestS = null;
      for (var s = MIN_SEGMENT; s < b - MIN_SEGMENT + 1; s++) {
        var m1 = total(ys.slice(0, s)) / s, m2 = total(ys.slice(s)) / (b - s), sse = 0.0;
        for (i = 0; i < s; i++) sse += (ys[i] - m1) * (ys[i] - m1);
        for (i = s; i < b; i++) sse += (ys[i] - m2) * (ys[i] - m2);
        if (sse < best) { best = sse; bestS = s; }
      }
      if (bestS !== null && best <= REGIME_RATIO * sse1) return total(ys.slice(bestS)) / (b - bestS);
      return mean;
    }
    throw new Error("unknown rule");
  }

  function compareM3(ys, firstOrigin) {
    firstOrigin = firstOrigin === undefined ? 4 : firstOrigin;
    var origins = [], sq = {}, mse = {}, t;
    for (t = firstOrigin; t < ys.length; t++) origins.push(t);
    ["stable", "gradual", "regime"].forEach(function (rule) {
      sq[rule] = origins.map(function (tt) { var e = forecast(rule, ys.slice(0, tt)) - ys[tt]; return -(e * e); });
      mse[rule] = sq[rule].length ? -total(sq[rule]) / sq[rule].length : null;
    });
    var ref = mse.stable <= mse.gradual ? "stable" : "gradual", enough = origins.length >= MIN_ORIGINS;
    var d = decide(sq[ref], sq.regime, enough ? MIN_TRAIN : 0, MIN_TEST, ref.toUpperCase(), "M3", MARGIN_M3);
    return { mse: mse, reference_rule: ref, h3: d };
  }

  /* ---------------------------------------------------------------------------------------- analytic and export */
  function ddmUpperProbability(v, a, x0) { return v === 0 ? x0 / a : (1 - Math.exp(-2 * v * x0)) / (1 - Math.exp(-2 * v * a)); }
  function ddmMeanDecisionTime(v, a) { return v === 0 ? a * a / 4 : a / (2 * v) * Math.tanh(v * a / 2); }

  function csvText(data) {
    var lines = ["trial,condition,choice,rt_ms"];
    data.forEach(function (d) {
      lines.push(d.trial + "," + d.condition + "," + (d.choice === null ? "" : String(d.choice)) + "," +
        (d.rt === null ? "" : String(Math.floor(d.rt * 1000 + 0.5))));
    });
    return lines.join("\n") + "\n";
  }

  /* SHA-256 (FIPS 180-4) over an ASCII string, so the same hash can be computed without a secure context. */
  var K = [0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98,
    0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6,
    0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3,
    0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e,
    0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
    0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814,
    0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2];

  function sha256Hex(str) {
    var bytes = [], i;
    for (i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c > 127) throw new Error("ASCII only");
      bytes.push(c);
    }
    var bitLen = bytes.length * 8;
    bytes.push(0x80);
    while (bytes.length % 64 !== 56) bytes.push(0);
    var hi = Math.floor(bitLen / 4294967296), lo = bitLen >>> 0;
    bytes.push(hi >>> 24 & 255, hi >>> 16 & 255, hi >>> 8 & 255, hi & 255, lo >>> 24 & 255, lo >>> 16 & 255, lo >>> 8 & 255, lo & 255);
    var H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19], w = new Array(64);
    function rotr(x, n) { return (x >>> n) | (x << (32 - n)); }
    for (var off = 0; off < bytes.length; off += 64) {
      for (i = 0; i < 16; i++) w[i] = (bytes[off + 4 * i] << 24 | bytes[off + 4 * i + 1] << 16 | bytes[off + 4 * i + 2] << 8 | bytes[off + 4 * i + 3]) >>> 0;
      for (i = 16; i < 64; i++) {
        var s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
        var s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      var a = H[0], b = H[1], c2 = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
      for (i = 0; i < 64; i++) {
        var t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
        var t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c2) ^ (b & c2))) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c2; c2 = b; b = a; a = (t1 + t2) >>> 0;
      }
      H = [H[0] + a, H[1] + b, H[2] + c2, H[3] + d, H[4] + e, H[5] + f, H[6] + g, H[7] + h].map(function (x) { return x >>> 0; });
    }
    return H.map(function (x) { return ("00000000" + x.toString(16)).slice(-8); }).join("");
  }

  function dataSha256(data) { return sha256Hex(csvText(data)); }

  /* Run manifest (schema brainshift-run/1). run_started_at is the time of this run, not build metadata. */
  function manifest(run, data, analysis, startedAt) {
    return {
      schema: SCHEMA, label: LABEL, module_id: "FSRI-LAB-BRAINSHIFT", tool_id: "FSRI-TOOL-BRAINSHIFT", decision: "FSRI-B33",
      model_version: VERSION, algorithm_version: VERSION,
      code_reference: "lab/brainshift/model.py version " + VERSION + " (git commit not available in the browser)",
      algorithm: { rng: "mulberry32", increment: "(u1+u2+u3+u4-2)*sqrt(3)", scheme: "Euler with absorbing bounds", sigma: 1 },
      run: run,
      data: { type: "SYNTHETIC", source: "simulated in the browser from run", trials: data.length, csv_sha256: dataSha256(data) },
      analysis: analysis || null,
      warnings: analysis ? [] : ["No model comparison in this export."],
      run_started_at: startedAt
    };
  }

  var RUN_KEYS = ["model", "params", "conditions", "n_per_condition", "seed", "dt", "t_max"];
  var TOP_KEYS = ["schema", "label", "module_id", "tool_id", "decision", "model_version", "algorithm_version", "code_reference",
    "algorithm", "run", "data", "analysis", "warnings", "run_started_at"];

  /* Strict import of this tool's own export. Returns {run, expect} or throws with a plain reason. */
  function parseImport(text) {
    if (typeof text !== "string") throw new Error("not text");
    if (text.length > MAX_IMPORT_BYTES) throw new Error("file larger than 1 MB");
    var m;
    try { m = JSON.parse(text); } catch (e) { throw new Error("not valid JSON"); }
    if (!m || typeof m !== "object" || Array.isArray(m)) throw new Error("not a run manifest");
    Object.keys(m).forEach(function (k) { if (TOP_KEYS.indexOf(k) < 0) throw new Error("unknown field " + k); });
    if (m.schema !== SCHEMA) throw new Error("schema must be " + SCHEMA);
    if (m.model_version !== VERSION) throw new Error("model version " + m.model_version + " is not " + VERSION);
    if (!m.data || m.data.type !== "SYNTHETIC") throw new Error("only SYNTHETIC data can be imported");
    if (!/^[0-9a-f]{64}$/.test(String(m.data.csv_sha256))) throw new Error("csv_sha256 missing");
    var r = m.run;
    if (!r || typeof r !== "object") throw new Error("run missing");
    Object.keys(r).forEach(function (k) { if (RUN_KEYS.indexOf(k) < 0) throw new Error("unknown run field " + k); });
    if (r.model !== "M1" && r.model !== "M2") throw new Error("model must be M1 or M2");
    if (!Array.isArray(r.conditions) || r.conditions.length < 1 || r.conditions.length > 4 ||
        !r.conditions.every(function (c) { return typeof c === "string" && /^[a-z]{1,12}$/.test(c); }))
      throw new Error("conditions must be 1 to 4 short lower-case names");
    if (!Number.isInteger(r.seed) || r.seed < 0 || r.seed > 4294967295) throw new Error("seed must be an integer in [0, 2^32)");
    if (!r.params || typeof r.params !== "object") throw new Error("params missing");
    Object.keys(r.params).forEach(function (k) { if (["v", "a", "zr", "ter", "lam"].indexOf(k) < 0) throw new Error("unknown parameter " + k); });
    checkParams(r.params, r.model);
    checkNumerics(r.dt, r.t_max);
    if (!(Number.isInteger(r.n_per_condition) && r.n_per_condition >= 10 && r.n_per_condition <= 2000)) throw new Error("n_per_condition must be in [10, 2000]");
    if (r.params.v.length !== r.conditions.length) throw new Error("one drift per condition");
    return { run: r, expect: m.data.csv_sha256, analysis: m.analysis || null };
  }

  var core = {
    VERSION: VERSION, LABEL: LABEL, Rng: Rng, simulate: simulate, summarise: summarise, binEdges: binEdges, binProbs: binProbs,
    trialScores: trialScores, momentStart: momentStart, fit: fit, fitGen: fitGen, compare: compare, compareGen: compareGen,
    decide: decide, blockSeries: blockSeries, forecast: forecast, compareM3: compareM3, csvText: csvText, sha256Hex: sha256Hex,
    dataSha256: dataSha256, manifest: manifest, parseImport: parseImport, ddmUpperProbability: ddmUpperProbability,
    ddmMeanDecisionTime: ddmMeanDecisionTime
  };
  if (typeof module !== "undefined" && module.exports) module.exports = core;
  if (typeof document === "undefined") return;

  /* --------------------------------------------------------------------------------------------- page (browser) */
  var NS = "http://www.w3.org/2000/svg", CONDS = ["easy", "hard"];
  var SCENARIOS = {
    s1_cautious: { model: "M1", params: { v: [2.0, 2.0], a: 2.0, zr: 0.5, ter: 0.3, lam: 0 }, n: 200, seed: 101 },
    s1_fast: { model: "M1", params: { v: [2.0, 2.0], a: 0.9, zr: 0.5, ter: 0.3, lam: 0 }, n: 200, seed: 101 },
    s2_m1: { model: "M1", params: { v: [1.2, 1.2], a: 1.4, zr: 0.5, ter: 0.3, lam: 0 }, n: 200, seed: 202 },
    s2_m2: { model: "M2", params: { v: [1.8, 1.8], a: 1.4, zr: 0.5, ter: 0.3, lam: 1.0 }, n: 200, seed: 202 },
    s3_speed: { model: "M1", params: { v: [2.5, 1.0], a: 0.9, zr: 0.5, ter: 0.3, lam: 0 }, n: 200, seed: 303 },
    s3_accuracy: { model: "M1", params: { v: [2.5, 1.0], a: 1.8, zr: 0.5, ter: 0.3, lam: 0 }, n: 200, seed: 303 },
    s4_few: { model: "M2", params: { v: [6.0, 3.0], a: 1.0, zr: 0.5, ter: 0.3, lam: 8.0 }, n: 30, seed: 23 },
    leak_strong: { model: "M2", params: { v: [6.0, 3.0], a: 1.0, zr: 0.5, ter: 0.3, lam: 8.0 }, n: 600, seed: 31 }
  };

  function el(tag, attrs, parent, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }
  function h(tag, text, parent) { var n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (parent) parent.appendChild(n); return n; }
  function byId(id) { return document.getElementById(id); }

  function init() {
    var box = byId("bs-tool");
    if (!box) return;
    var T = JSON.parse(box.getAttribute("data-text"));
    var lang = document.documentElement.lang === "sv" ? "sv" : "en";
    function fmt(x, d) {
      if (x === null || x === undefined || !isFinite(x)) return "–";
      return x.toLocaleString(lang === "sv" ? "sv-SE" : "en-GB", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
    }
    function verdictText(v) { return T.verdicts[v] || v; }
    var state = { run: null, data: null, analysis: null, busy: null };

    function readRun() {
      var model = byId("bs-model").value;
      return {
        model: model,
        params: { v: [parseFloat(byId("bs-v0").value), parseFloat(byId("bs-v1").value)], a: parseFloat(byId("bs-a").value), zr: 0.5,
          ter: parseFloat(byId("bs-ter").value), lam: model === "M2" ? parseFloat(byId("bs-lam").value) : 0 },
        conditions: CONDS.slice(), n_per_condition: parseInt(byId("bs-n").value, 10), seed: parseInt(byId("bs-seed").value, 10),
        dt: 0.005, t_max: 2.5
      };
    }

    function writeRun(r) {
      byId("bs-model").value = r.model;
      byId("bs-v0").value = r.params.v[0]; byId("bs-v1").value = r.params.v[1];
      byId("bs-a").value = r.params.a; byId("bs-ter").value = r.params.ter; byId("bs-lam").value = r.params.lam || 0;
      byId("bs-n").value = r.n_per_condition; byId("bs-seed").value = r.seed;
      outputs();
    }

    function outputs() {
      ["bs-v0", "bs-v1", "bs-a", "bs-ter", "bs-lam", "bs-n"].forEach(function (id) {
        var o = byId(id + "-out"); if (o) o.textContent = byId(id).value;
      });
      byId("bs-lam").disabled = byId("bs-model").value !== "M2";
    }

    function status(id, text) { byId(id).textContent = text; }

    function drawHist(data) {
      var svg = byId("bs-plot");
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      var W = 520, H = 300, L = 40, R = 10, top = 14, mid = 160, bottom = 270, binW = 0.1, nb = 25;
      el("rect", { x: L, y: top, width: W - L - R, height: bottom - top, "class": "ws-frame" }, svg);
      el("line", { x1: L, x2: W - R, y1: mid, y2: mid, "class": "ws-axis" }, svg);
      var maxc = 1, hist = {};
      CONDS.forEach(function (c) {
        hist[c] = { up: [], down: [] };
        for (var i = 0; i < nb; i++) { hist[c].up.push(0); hist[c].down.push(0); }
        data.forEach(function (d) {
          if (d.condition !== c || d.choice === null) return;
          var b = Math.min(nb - 1, Math.floor(d.rt / binW));
          (d.choice === 1 ? hist[c].up : hist[c].down)[b] += 1;
        });
        maxc = Math.max(maxc, Math.max.apply(null, hist[c].up), Math.max.apply(null, hist[c].down));
      });
      var bw = (W - L - R) / nb;
      CONDS.forEach(function (c, ci) {
        for (var i = 0; i < nb; i++) {
          var u = hist[c].up[i] / maxc * (mid - top - 4), dn = hist[c].down[i] / maxc * (bottom - mid - 4);
          el("rect", { x: L + i * bw + ci * bw / 2, y: mid - u, width: bw / 2 - 1, height: u, "class": ci ? "bs-bar-hard" : "bs-bar-easy" }, svg);
          el("rect", { x: L + i * bw + ci * bw / 2, y: mid, width: bw / 2 - 1, height: dn, "class": ci ? "bs-bar-hard" : "bs-bar-easy" }, svg);
        }
      });
      for (var s = 0; s <= 2.5; s += 0.5) {
        el("text", { x: L + s / binW * bw, y: H - 14, "text-anchor": "middle", "class": "ws-label" }, svg, fmt(s, 1));
      }
      el("text", { x: W / 2, y: H - 1, "text-anchor": "middle", "class": "ws-label" }, svg, T.axis_rt);
      el("text", { x: L + 4, y: top + 14, "class": "ws-label" }, svg, T.axis_correct);
      el("text", { x: L + 4, y: bottom - 6, "class": "ws-label" }, svg, T.axis_error);
    }

    function summaryTable(data) {
      var s = summarise(data, CONDS), tb = byId("bs-summary-body");
      while (tb.firstChild) tb.removeChild(tb.firstChild);
      CONDS.forEach(function (c) {
        var o = s[c], tr = h("tr", undefined, tb);
        var th = h("th", T.conditions[c], tr); th.setAttribute("scope", "row");
        h("td", String(o.n), tr); h("td", fmt(o.p_correct, 3), tr); h("td", fmt(o.p_error, 3), tr); h("td", fmt(o.p_omission, 3), tr);
        h("td", o.q_correct ? o.q_correct.map(function (q) { return fmt(q, 3); }).join(" · ") : T.too_few, tr);
        h("td", o.q_error ? o.q_error.map(function (q) { return fmt(q, 3); }).join(" · ") : T.too_few, tr);
      });
    }

    function analyticLine(r) {
      if (r.model !== "M1") { status("bs-analytic", T.analytic_m2); return; }
      var parts = CONDS.map(function (c, i) {
        return T.conditions[c] + ": P = " + fmt(ddmUpperProbability(r.params.v[i], r.params.a, r.params.a / 2), 3) +
          ", E[T] = " + fmt(ddmMeanDecisionTime(r.params.v[i], r.params.a) + r.params.ter, 3) + " s";
      });
      status("bs-analytic", T.analytic_m1 + " " + parts.join("; "));
    }

    function setBusy(name) {
      state.busy = name;
      ["bs-run", "bs-compare", "bs-recovery-run", "bs-m3-run", "bs-import"].forEach(function (id) { var n = byId(id); if (n) n.disabled = !!name; });
      byId("bs-cancel").disabled = !name;
      var p = byId("bs-progress");
      p.hidden = !name;
      if (!name) p.removeAttribute("value");
    }

    /* Drive a generator in slices of about 25 ms so the page stays responsive; stop when cancelled. */
    function drive(gen, total, onDone, onFail) {
      var token = {}; state.token = token;
      var p = byId("bs-progress"); p.max = total; p.value = 0;
      function slice() {
        if (state.token !== token) return;
        var t0 = Date.now(), r;
        try {
          do { r = gen.next(); if (!r.done) p.value = Math.min(total, r.value || p.value); } while (!r.done && Date.now() - t0 < 25);
        } catch (e) { setBusy(null); onFail(e); return; }
        if (r.done) { setBusy(null); onDone(r.value); } else setTimeout(slice, 0);
      }
      setTimeout(slice, 0);
    }

    function cancel() {
      if (!state.busy) return;
      state.token = null;
      var what = state.busy;
      setBusy(null);
      status(what === "m3" ? "bs-m3-status" : what === "compare" || what === "recovery" ? "bs-compare-status" : "bs-run-status", T.cancelled);
    }

    function simulateNow(r, done) {
      setBusy("run");
      status("bs-run-status", T.running);
      function* g() { yield 1; return simulate(r.model, r.params, r.conditions, r.n_per_condition, r.seed, r.dt, r.t_max); }
      drive(g(), 1, function (data) {
        state.run = r; state.data = data; state.analysis = null; state.startedAt = new Date().toISOString();
        drawHist(data); summaryTable(data); analyticLine(r);
        byId("bs-results").hidden = false;
        status("bs-run-status", T.done_run.replace("{n}", String(data.length)).replace("{h}", dataSha256(data).slice(0, 12)));
        byId("bs-compare-body").textContent = "";
        status("bs-compare-status", "");
        if (done) done(data);
      }, function (e) { status("bs-run-status", T.error + " " + e.message); });
    }

    function showComparison(res) {
      var tb = byId("bs-compare-body");
      while (tb.firstChild) tb.removeChild(tb.firstChild);
      [["M0", res.m0, null], ["M1", res.m1, res.m1.params], ["M2", res.m2, res.m2.params]].forEach(function (row) {
        var tr = h("tr", undefined, tb), th = h("th", row[0], tr); th.setAttribute("scope", "row");
        var p = row[2];
        h("td", p ? "v = " + p.v.map(function (x) { return fmt(x, 2); }).join(" / ") + ", a = " + fmt(p.a, 2) + ", Ter = " + fmt(p.ter, 3) + (row[0] === "M2" ? ", λ = " + fmt(p.lam, 0) : "") : T.m0_params, tr);
        h("td", row[1].evaluations !== undefined ? String(row[1].evaluations) : "–", tr);
        h("td", fmt(row[1].test_mean_log_score, 4), tr);
      });
      var lines = [["H1", res.h1], ["H2", res.h2]].map(function (x) {
        return x[0] + ": " + verdictText(x[1].verdict) + " (" + T.diff + " " + fmt(x[1].mean_difference, 4) + ", " + T.se + " " + fmt(x[1].standard_error, 4) + ")";
      });
      var truth = state.run ? T.truth.replace("{m}", state.run.model) + (state.run.model === "M2" ? " λ = " + fmt(state.run.params.lam, 1) : "") : "";
      var decided = [res.h1.verdict, res.h2.verdict].some(function (v) { return v !== "NOT_DISTINGUISHABLE" && v !== "INSUFFICIENT_DATA"; });
      status("bs-compare-status", lines.join(" · ") + " · " + truth + (decided && T.caveat_short ? " · " + T.caveat_short : ""));
    }

    function compareNow() {
      if (!state.data) { status("bs-compare-status", T.run_first); return; }
      var o = { budget: 60, sims: 500, evalSims: 2000 }, nEval = 1 + o.budget * (1 + LAM_GRID.length);
      setBusy("compare");
      status("bs-compare-status", T.fitting);
      drive(compareGen(state.data, CONDS, 555, 556, o), nEval, function (res) {
        delete res.edges;
        state.analysis = { method: "time-ordered split; binned log score estimated by simulation; paired decision rule",
          fit_seed: 555, eval_seed: 556, budget: o.budget, sims: o.sims, eval_sims: o.evalSims, delta: DELTA, z_crit: Z_CRIT,
          lam_grid: LAM_GRID, result: res };
        showComparison(res);
      }, function (e) { status("bs-compare-status", T.error + " " + e.message); });
    }

    function recoveryNow() {
      var n = parseInt(byId("bs-n").value, 10), gens = [["M1", SCENARIOS.s3_speed.params], ["M2", SCENARIOS.leak_strong.params]];
      var o = { budget: 30, sims: 300, evalSims: 1000 }, jobs = [];
      gens.forEach(function (g) { [41, 42].forEach(function (seed) { jobs.push([g[0], g[1], seed]); }); });
      var per = 1 + o.budget * (1 + LAM_GRID.length);
      function* all() {
        var counts = {}, done = 0;
        for (var j = 0; j < jobs.length; j++) {
          var data = simulate(jobs[j][0], jobs[j][1], CONDS, n, jobs[j][2]);
          var g = compareGen(data, CONDS, 555, 556, o), r = g.next();
          while (!r.done) { yield done + r.value; r = g.next(); }
          done += per;
          var key = jobs[j][0] + "→" + r.value.h2.verdict;
          counts[key] = (counts[key] || 0) + 1;
        }
        return counts;
      }
      setBusy("recovery");
      status("bs-compare-status", T.recovery_running);
      drive(all(), per * jobs.length, function (counts) {
        var tb = byId("bs-recovery-body");
        while (tb.firstChild) tb.removeChild(tb.firstChild);
        ["M1", "M2"].forEach(function (g) {
          var tr = h("tr", undefined, tb), th = h("th", T.generated_by.replace("{m}", g), tr); th.setAttribute("scope", "row");
          ["M1", "M2", "NOT_DISTINGUISHABLE", "INSUFFICIENT_DATA"].forEach(function (v) { h("td", String(counts[g + "→" + v] || 0), tr); });
        });
        byId("bs-recovery").hidden = false;
        status("bs-compare-status", T.recovery_done.replace("{n}", String(n)));
      }, function (e) { status("bs-compare-status", T.error + " " + e.message); });
    }

    function m3Now() {
      var kind = byId("bs-m3-kind").value;
      setBusy("m3");
      status("bs-m3-status", T.running);
      function* g() { yield 1; var bs = blockSeries(kind, 2.0, 0.4, 1.5, 0.3, 30, 80, parseInt(byId("bs-seed").value, 10), 15); return { bs: bs, c: compareM3(bs.y) }; }
      drive(g(), 1, function (r) {
        var svg = byId("bs-m3-plot");
        while (svg.firstChild) svg.removeChild(svg.firstChild);
        var W = 520, H = 240, L = 40, R = 10, top = 10, bottom = 210, ys = r.bs.y;
        var lo = Math.min.apply(null, ys) - 0.5, hi = Math.max.apply(null, ys) + 0.5;
        function X(i) { return L + i / (ys.length - 1) * (W - L - R); }
        function Y(y) { return top + (hi - y) / (hi - lo) * (bottom - top); }
        el("rect", { x: L, y: top, width: W - L - R, height: bottom - top, "class": "ws-frame" }, svg);
        el("polyline", { points: ys.map(function (y, i) { return X(i) + "," + Y(y); }).join(" "), "class": "ws-curve" }, svg);
        var fc = [];
        for (var t = 4; t < ys.length; t++) fc.push(X(t) + "," + Y(forecast("regime", ys.slice(0, t))));
        el("polyline", { points: fc.join(" "), "class": "cf-line-b" }, svg);
        el("text", { x: W / 2, y: H - 6, "text-anchor": "middle", "class": "ws-label" }, svg, T.axis_block);
        var c = r.c;
        status("bs-m3-status", T.m3_result.replace("{s}", fmt(c.mse.stable, 3)).replace("{g}", fmt(c.mse.gradual, 3)).replace("{r}", fmt(c.mse.regime, 3)) +
          " " + T.verdict + ": " + verdictText(c.h3.verdict) + " · " + T.truth_m3.replace("{k}", T.kinds[kind]));
      }, function (e) { status("bs-m3-status", T.error + " " + e.message); });
    }

    function download(name, type, text) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: type }));
      a.download = name;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    }

    function exportJson() {
      if (!state.data) { status("bs-io-status", T.nothing_to_export); return; }
      var m = manifest(state.run, state.data, state.analysis, state.startedAt);
      byId("bs-manifest").textContent = JSON.stringify(m, null, 1);
      download("brainshift-run-" + m.data.csv_sha256.slice(0, 12) + ".json", "application/json", JSON.stringify(m, null, 1) + "\n");
      status("bs-io-status", T.exported);
    }

    function exportCsv() {
      if (!state.data) { status("bs-io-status", T.nothing_to_export); return; }
      download("brainshift-trials-" + dataSha256(state.data).slice(0, 12) + ".csv", "text/csv", csvText(state.data));
      status("bs-io-status", T.exported);
    }

    function importJson(file) {
      if (!file) return;
      if (file.size > MAX_IMPORT_BYTES) { status("bs-io-status", T.import_failed + " file larger than 1 MB"); return; }
      var reader = new FileReader();
      reader.onload = function () {
        var parsed;
        try { parsed = parseImport(String(reader.result)); } catch (e) { status("bs-io-status", T.import_failed + " " + e.message); return; }
        writeRun(parsed.run);
        simulateNow(parsed.run, function (data) {
          var ok = dataSha256(data) === parsed.expect;
          status("bs-io-status", ok ? T.reproduced.replace("{h}", parsed.expect.slice(0, 12)) : T.mismatch);
          if (ok && parsed.analysis) {
            var want = parsed.analysis.result;
            var o = { budget: parsed.analysis.budget, sims: parsed.analysis.sims, evalSims: parsed.analysis.eval_sims };
            if (!(o.budget >= 5 && o.budget <= 400 && o.sims >= 50 && o.sims <= 2000 && o.evalSims >= 50 && o.evalSims <= 5000)) {
              status("bs-io-status", T.import_failed + " analysis settings out of range"); return;
            }
            setBusy("compare");
            drive(compareGen(data, CONDS, parsed.analysis.fit_seed, parsed.analysis.eval_seed, o), 1 + o.budget * 4, function (res) {
              delete res.edges;
              state.analysis = parsed.analysis;
              showComparison(res);
              var same = want && ["m0", "m1", "m2"].every(function (k) { return Math.abs(res[k].test_mean_log_score - want[k].test_mean_log_score) <= 1e-9; }) &&
                res.h1.verdict === want.h1.verdict && res.h2.verdict === want.h2.verdict;
              status("bs-io-status", same ? T.reproduced_analysis : T.mismatch_analysis);
            }, function (e) { status("bs-io-status", T.error + " " + e.message); });
          }
        });
      };
      reader.onerror = function () { status("bs-io-status", T.import_failed + " " + T.read_error); };
      reader.readAsText(file);
    }

    function loadScenario() {
      var s = SCENARIOS[byId("bs-scenario").value];
      writeRun({ model: s.model, params: s.params, n_per_condition: s.n, seed: s.seed });
      status("bs-scenario-note", T.scenario_notes[byId("bs-scenario").value] || "");
    }

    box.querySelectorAll("input[type=range]").forEach(function (n) { n.addEventListener("input", outputs); });
    byId("bs-model").addEventListener("change", outputs);
    byId("bs-scenario").addEventListener("change", loadScenario);
    byId("bs-run").addEventListener("click", function () {
      var r = readRun();
      try { checkParams(r.params, r.model); } catch (e) { status("bs-run-status", T.error + " " + e.message); return; }
      simulateNow(r);
    });
    byId("bs-reset").addEventListener("click", function () { cancel(); byId("bs-scenario").value = "s1_cautious"; loadScenario(); status("bs-run-status", T.reset_done); });
    byId("bs-cancel").addEventListener("click", cancel);
    byId("bs-compare").addEventListener("click", compareNow);
    byId("bs-recovery-run").addEventListener("click", recoveryNow);
    byId("bs-m3-run").addEventListener("click", m3Now);
    byId("bs-export-json").addEventListener("click", exportJson);
    byId("bs-export-csv").addEventListener("click", exportCsv);
    byId("bs-import").addEventListener("change", function (ev) { importJson(ev.target.files[0]); ev.target.value = ""; });

    box.hidden = false;
    var nojs = document.querySelector(".ws-nojs"); if (nojs) nojs.hidden = true;
    loadScenario();
    setBusy(null);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
