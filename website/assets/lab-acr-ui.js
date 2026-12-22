/* AI Cyber Resilience & Early Warning Lab: browser interface. Synthetic only.
   Texts and data come from data attributes written by tools/fsri_engine/acr.py. Nothing is sent or stored; exports are built in
   the browser. No inline styles (CSP). */
(function () {
  "use strict";
  var M = window.FSRI_ACR_MODEL, NS = "http://www.w3.org/2000/svg", uid = 0;
  var LABEL = "Synthetic research demo. Made-up numbers; not estimates for any organisation, country or attack.";

  function data(box, name) { var v = box.getAttribute("data-" + name); return v ? JSON.parse(v) : null; }
  function finite(x) { return typeof x === "number" && isFinite(x); }
  function el(tag, attrs, text) {
    var e = document.createElement(tag), k;
    for (k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function svg(tag, attrs, text) {
    var e = document.createElementNS(NS, tag), k;
    for (k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function fill(t, v) { return String(t).replace(/\{(\w+)\}/g, function (m, k) { return Object.prototype.hasOwnProperty.call(v, k) ? String(v[k]) : m; }); }
  function formatter(lang) {
    var f = function (x, d) {
      if (!finite(x)) return "–";
      var s = x.toFixed(d === undefined ? 1 : d);
      if (s.indexOf(".") >= 0) s = s.replace(/0+$/, "").replace(/\.$/, "");
      if (s === "-0") s = "0";
      return (lang === "sv" ? s.replace(".", ",") : s).replace("-", "−");
    };
    f.pct = function (x, d) { return finite(x) ? f(100 * x, d === undefined ? 1 : d) + " %" : "–"; };
    return f;
  }
  function csvCell(v) {
    if (v === null || v === undefined) return "";
    if (typeof v === "number") return finite(v) ? String(v) : "";
    var s = String(v);
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  var api = {
    download: function (name, text, type) {
      var url = URL.createObjectURL(new Blob([text], { type: type })), a = el("a", { href: url, download: name });
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    }
  };
  window.FSRI_ACR_UI = api;
  function meta(view, extra) {
    var m = { lab: "FS-ACR-01", view: view, model_version: M.MODEL_VERSION, data_category: "SYNTHETIC_DEMONSTRATION", empirical_data: false, executed_actions: 0, label: LABEL };
    for (var k in (extra || {})) m[k] = extra[k];
    return m;
  }
  function exportJson(name, m, body) { api.download(name + ".json", JSON.stringify({ meta: m, data: body }, null, 1), "application/json"); }
  function exportCsv(name, m, rows) {
    var head = Object.keys(m).map(function (k) { return ["# " + k, typeof m[k] === "object" && m[k] !== null ? JSON.stringify(m[k]) : String(m[k])]; });
    api.download(name + ".csv", head.concat(rows).map(function (r) { return r.map(csvCell).join(","); }).join("\r\n") + "\r\n", "text/csv");
  }

  /* ---------- controls ---------- */
  function control(parent, text, input, show) {
    var id = "acr-c" + (++uid), p = el("p", { "class": "acr-control" });
    input.setAttribute("id", id);
    p.appendChild(el("label", { "for": id }, text));
    if (show) p.appendChild(show);
    p.appendChild(input); parent.appendChild(p);
    if (show) show.setAttribute("for", id);
  }
  function slider(parent, text, lo, hi, step, format) {
    var input = el("input", { type: "range", min: lo, max: hi, step: step }), out = el("output");
    var show = function () { out.textContent = format(+input.value); };
    control(parent, text, input, out);
    input.addEventListener("input", show);
    return { input: input, get: function () { return +input.value; }, set: function (v) { input.value = v; show(); } };
  }
  function choice(parent, text, options) {
    var s = el("select");
    options.forEach(function (o) { s.appendChild(el("option", { value: o[0] }, o[1])); });
    control(parent, text, s);
    return { input: s, get: function () { return s.value; }, set: function (v) { s.value = v; } };
  }
  function button(parent, text, fn, secondary) {
    var b = el("button", { type: "button", "class": "acr-button" + (secondary ? " secondary" : "") }, text);
    b.addEventListener("click", fn); parent.appendChild(b);
    return b;
  }
  function exportsRow(box, c, reset, json, csv) {
    var p = el("p", { "class": "acr-buttons" });
    if (reset) button(p, c.reset, reset);
    button(p, c.json, json, true); button(p, c.csv, csv, true);
    box.appendChild(p); box.appendChild(el("p", { "class": "acr-note" }, c.note));
  }
  function table(caption, head, rows, numbers) {
    var wrap = el("div", { "class": "table-wrap" + (numbers ? " acr-numbers" : ""), tabindex: "0", role: "region", "aria-label": caption }), t = el("table"), tr = el("tr"), thead = el("thead"), tb = el("tbody");
    t.appendChild(el("caption", null, caption));
    head.forEach(function (h) { tr.appendChild(el("th", { scope: "col" }, h)); });
    thead.appendChild(tr); t.appendChild(thead);
    rows.forEach(function (r) {
      var row = el("tr");
      r.forEach(function (c, i) { row.appendChild(el(i ? "td" : "th", i ? null : { scope: "row" }, c)); });
      tb.appendChild(row);
    });
    t.appendChild(tb); wrap.appendChild(t);
    return wrap;
  }

  /* ---------- charts ---------- */
  function ticks(lo, hi, n) {
    var raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), m = raw / p;
    var s = p * (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10), out = [];
    for (var i = Math.ceil(lo / s - 1e-9); i * s <= hi + s * 1e-9; i++) out.push(+(i * s).toPrecision(12));
    return out;
  }
  /* o: title, desc, series [{name, k, pts: [[x, y|null]], dots}], band [[x, lo, hi]], events [x], eventName, bandName, x [lo, hi], y [lo, hi],
     fx, fy (formatters), xName, yName, refs [[y, label]], diagonal (label), integerX */
  function chart(host, o) {
    var W = Math.max(280, Math.min(736, host.clientWidth || 640)), H = Math.round(Math.max(210, Math.min(290, W * 0.45)));
    var L = 48, R = 12, T = 12, B = 42, tid = "acr-t" + (++uid), did = "acr-d" + uid;
    var X = function (v) { return L + (W - L - R) * (v - o.x[0]) / ((o.x[1] - o.x[0]) || 1); };
    var yt = ticks(o.y[0], o.y[1], 4), top = Math.max(o.y[1], yt[yt.length - 1]);
    var Y = function (v) { return T + (H - T - B) * (top - v) / ((top - o.y[0]) || 1); };
    var fig = el("figure", { "class": "acr-chart" });
    fig.appendChild(el("figcaption", null, o.title));
    var s = svg("svg", { "class": "acr-plot", viewBox: "0 0 " + W + " " + H, role: "img", "aria-labelledby": tid + " " + did });
    s.appendChild(svg("title", { id: tid }, o.title)); s.appendChild(svg("desc", { id: did }, o.desc));
    yt.forEach(function (v) {
      s.appendChild(svg("line", { "class": "grid", x1: L, x2: W - R, y1: Y(v), y2: Y(v) }));
      s.appendChild(svg("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end" }, o.fy(v)));
    });
    s.appendChild(svg("line", { "class": "axis", x1: L, x2: W - R, y1: Y(o.y[0]), y2: Y(o.y[0]) }));
    ticks(o.x[0], o.x[1], W < 420 ? 4 : 8).forEach(function (v) {
      if (o.integerX && v !== Math.round(v)) return;
      s.appendChild(svg("text", { x: X(v), y: H - B + 16, "text-anchor": "middle" }, o.fx(v)));
    });
    s.appendChild(svg("text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle" }, o.xName));
    if (o.band) {
      var up = o.band.map(function (b) { return X(b[0]).toFixed(1) + " " + Y(b[2]).toFixed(1); });
      var dn = o.band.slice().reverse().map(function (b) { return X(b[0]).toFixed(1) + " " + Y(b[1]).toFixed(1); });
      s.appendChild(svg("path", { "class": "band", d: "M" + up.concat(dn).join("L") + "Z" }));
    }
    (o.refs || []).forEach(function (r) { s.appendChild(svg("line", { "class": "ref", x1: L, x2: W - R, y1: Y(r[0]), y2: Y(r[0]) })); s.appendChild(svg("text", { x: W - R - 4, y: Y(r[0]) - 4, "text-anchor": "end" }, r[1])); });
    if (o.diagonal) s.appendChild(svg("line", { "class": "ref", x1: X(0), y1: Y(0), x2: X(1), y2: Y(1) }));
    (o.events || []).forEach(function (x) { s.appendChild(svg("rect", { "class": "event", x: X(x) - 2, y: Y(o.y[0]) - 8, width: 4, height: 8 })); });
    // Draw later series first, so that the main series ends on top.
    o.series.slice().reverse().forEach(function (se) {
      var d = "", pen = false;
      se.pts.forEach(function (p) { if (finite(p[1])) { d += (pen ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1); pen = true; } else pen = false; });
      s.appendChild(svg("path", { "class": "s" + se.k, d: d || "M0 0" }));
      if (se.dots) se.pts.forEach(function (p) { if (finite(p[1])) s.appendChild(svg("circle", { "class": "d" + se.k, cx: X(p[0]), cy: Y(p[1]), r: 4.5 })); });
    });
    var cur = svg("line", { "class": "cursor", y1: T, y2: H - B, x1: 0, x2: 0 }), read = el("p", { "class": "acr-readout", "aria-hidden": "true" });
    s.appendChild(cur);
    var first = o.series[0].pts;
    var move = function (ev) {
      var r = s.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width, best = 0;
      first.forEach(function (p, i) { if (Math.abs(X(p[0]) - px) < Math.abs(X(first[best][0]) - px)) best = i; });
      var x = first[best][0];
      cur.setAttribute("x1", X(x)); cur.setAttribute("x2", X(x)); cur.setAttribute("class", "cursor on");
      read.textContent = o.xName + " " + o.fx(x) + ": " + o.series.map(function (se) {
        var p = se.pts.reduce(function (a, b) { return Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a; });
        return se.name + " " + o.fy(p[1]);
      }).join(" · ");
    };
    s.addEventListener("pointermove", move); s.addEventListener("pointerdown", move);
    s.addEventListener("pointerleave", function () { cur.setAttribute("class", "cursor"); read.textContent = ""; });
    fig.appendChild(s);
    var keys = o.series.map(function (se) { return [se.name, "s" + se.k, se.dots ? "d" + se.k : null]; });
    if (o.band) keys.push([o.bandName, "band"]);
    if (o.diagonal) keys.push([o.diagonal, "ref"]);
    if (o.events) keys.push([o.eventName, "event"]);
    if (keys.length > 1) {
      var ul = el("ul", { "class": "acr-legend" });
      keys.forEach(function (k) {
        var li = el("li"), g = svg("svg", { "class": "acr-plot", viewBox: "0 0 30 12", "aria-hidden": "true" });
        if (k[1] === "band") g.appendChild(svg("rect", { "class": "band", width: 30, height: 12 }));
        else if (k[1] === "event") g.appendChild(svg("rect", { "class": "event", x: 13, y: 2, width: 4, height: 8 }));
        else g.appendChild(svg("path", { "class": k[1], d: "M1 6L29 6" }));
        if (k[2]) g.appendChild(svg("circle", { "class": k[2], cx: 15, cy: 6, r: 4 }));
        li.appendChild(g); li.appendChild(document.createTextNode(k[0])); ul.appendChild(li);
      });
      fig.appendChild(ul);
    }
    fig.appendChild(read);
    host.appendChild(fig);
  }
  function maxOf(series, floor) {
    var m = floor;
    series.forEach(function (pts) { pts.forEach(function (p) { if (finite(p)) m = Math.max(m, p); }); });
    return m;
  }
  function reveal(box) {
    box.hidden = false;
    var n = box.parentNode.querySelector(".ws-nojs");
    if (n) n.hidden = true;
  }
  /* Redraw when the width changes, so that chart text keeps its size on narrow screens. */
  function onWidth(box, render) {
    var w = box.clientWidth, t = null;
    window.addEventListener("resize", function () {
      clearTimeout(t);
      t = setTimeout(function () { if (box.clientWidth !== w) { w = box.clientWidth; render(); } }, 120);
    });
  }

  /* ---------- capacity simulator ---------- */
  function simulator(box) {
    var t = data(box, "text"), c = data(box, "controls"), names = data(box, "presets"), notes = data(box, "notes"), f = formatter(box.getAttribute("data-lang"));
    reveal(box);
    var asked = /[?&]preset=([a-z_]+)/.exec(window.location.search), start = asked && Object.prototype.hasOwnProperty.call(M.PRESETS, asked[1]) ? asked[1] : "baseline";
    var top = el("div"), panels = el("div", { "class": "acr-panels" }), n0 = function (v) { return f(v, 0); }, pct = function (v) { return f.pct(v, 0); };
    box.appendChild(top);
    var preset = choice(top, t.preset, Object.keys(M.PRESETS).map(function (k) { return [k, names[k]]; }).concat([["custom", t.custom]]));
    var note = el("p", { "class": "acr-note" }); top.appendChild(note);
    box.appendChild(panels);
    function group(title) { var fs = el("fieldset"); fs.appendChild(el("legend", null, title)); panels.appendChild(fs); return fs; }
    var a = group(t.work), b = group(t.disturbance), r = group(t.run), ctl = {};
    ctl.L = slider(a, t.L, 0, 400, 5, n0); ctl.H = slider(a, t.H, 0, 400, 5, n0); ctl.q = slider(a, t.q, 0, 1, 0.01, pct); ctl.Q0 = slider(a, t.Q0, 0, 400, 10, n0);
    ctl.cv = slider(b, t.cv, 0, 1, 0.05, pct); ctl.outage_start = slider(b, t.outage_start, 1, 26, 1, n0); ctl.outage_weeks = slider(b, t.outage_weeks, 0, 12, 1, n0);
    ctl.outage_loss = slider(b, t.outage_loss, 0, 1, 0.05, pct); ctl.outage_q_loss = slider(b, t.outage_q_loss, 0, 1, 0.05, pct); ctl.reporting = slider(b, t.reporting, 0, 5, 0.1, f);
    ctl.weeks = slider(r, t.weeks, 4, 52, 1, n0); ctl.verified_n = slider(r, t.verified_n, 10, 1000, 10, n0);
    ctl.dt = choice(r, t.dt, [["1", t.dt1], ["0.5", t.dt2], ["0.25", t.dt4]]);
    var seed = el("input", { type: "number", min: 0, max: 4294967295, step: 1 }); control(r, t.seed, seed);
    ctl.seed = { input: seed, get: function () { return seed.value === "" ? null : +seed.value; }, set: function (v) { seed.value = v; } };
    var out = el("div", { "class": "stack" }), sum = el("p", { "class": "acr-summary", "aria-live": "polite", id: "acr-sim-summary" });
    box.appendChild(sum); box.appendChild(out);
    var last = null;
    function set(p) { Object.keys(ctl).forEach(function (k) { ctl[k].set(p[k]); }); }
    function params() { var p = {}; Object.keys(ctl).forEach(function (k) { var v = ctl[k].get(); p[k] = v === null ? null : +v; }); return p; }
    function render() {
      var p = params(), res = M.simulate(p), base = M.simulate(M.params("baseline", { weeks: p.weeks })).rows;
      note.textContent = notes[preset.get()] || "";
      out.textContent = ""; last = { p: p, res: res, base: base, mc: null };
      if (res.status !== "OK") { sum.textContent = fill(t.abstain, { r: res.reasons.join(", ") }); return; }
      var rows = res.rows, z = rows[rows.length - 1], xs = [1, p.weeks];
      sum.textContent = fill(z.Q > 0 ? t.summary_queue : t.summary_none, { w: p.weeks, q: f(z.Q, 0), lo: f(z.Q_lo, 0), hi: f(z.Q_hi, 0), m: f(z.D, 0), l: f(z.L, 0) }) + (p.H === 0 ? " " + t.h0 : "");
      var pts = function (list, k) { return list.map(function (x) { return [x.week, x[k]]; }); }, col = function (list, k) { return list.map(function (x) { return x[k]; }); };
      var common = { x: xs, fx: n0, fy: n0, xName: t.week, integerX: true };
      var draw = function (o) { for (var k in common) o[k] = common[k]; chart(out, o); };
      draw({ title: t.chart_queue, desc: t.chart_queue_desc, y: [0, maxOf([col(rows, "Q_hi"), col(base, "Q")], 10)], bandName: t.s_band,
        band: rows.map(function (x) { return [x.week, x.Q_lo, x.Q_hi]; }), series: [{ name: t.s_queue, k: 1, pts: pts(rows, "Q") }, { name: t.s_base, k: 2, pts: pts(base, "Q") }] });
      draw({ title: t.chart_work, desc: t.chart_work_desc, y: [0, maxOf([col(rows, "L"), col(rows, "M")], 10)],
        series: [{ name: t.s_cap, k: 1, pts: pts(rows, "M") }, { name: t.s_load, k: 2, pts: pts(rows, "L") }] });
      draw({ title: t.chart_reports, desc: t.chart_reports_desc, y: [0, maxOf([col(rows, "reports_index")], 10)], series: [{ name: t.s_reports, k: 3, pts: pts(rows, "reports_index") }] });
      out.appendChild(el("h3", null, t.mc_heading));
      if (p.cv > 0) {
        var mc = last.mc = M.monteCarlo(p, 200);
        out.appendChild(el("p", null, fill(t.mc, { mean: f(mc.mean, 0), p50: f(mc.p50, 0), p10: f(mc.p10, 0), p90: f(mc.p90, 0), share: f.pct(mc.share_with_queue, 0) })));
      } else out.appendChild(el("p", null, t.mc_none));
      out.appendChild(table(t.table_caption, t.cols, rows.map(function (x, i) {
        return [n0(x.week), f(x.L), f(x.H), f.pct(x.q), f(x.M), f(x.D), f(x.Q), f(x.Q_lo, 0) + "–" + f(x.Q_hi, 0), f(base[i].Q), f(x.clear_time), f(x.reports_index, 0)];
      }), true));
    }
    function choose(name) { preset.set(name); set(M.params(name)); render(); }
    preset.input.addEventListener("change", function () { if (preset.get() === "custom") render(); else choose(preset.get()); });
    Object.keys(ctl).forEach(function (k) {
      var on = function () { preset.set("custom"); render(); };
      ctl[k].input.addEventListener(ctl[k].input.tagName === "SELECT" ? "change" : "input", on);
    });
    var KEYS = ["week", "L", "H", "q", "q_lo", "q_hi", "M", "D", "Q_start", "Q", "Q_lo", "Q_hi", "margin", "clear_time", "reports_index"];
    var info = function () { return meta("simulator", { unit: M.UNIT, scenario: preset.get(), parameters: last.p, status: last.res.status, reasons: last.res.reasons }); };
    exportsRow(box, c, function () { choose(start); },
      function () { exportJson("fs-acr-simulator", info(), { rows: last.res.rows, baseline: last.base, monte_carlo: last.mc }); },
      function () { exportCsv("fs-acr-simulator", info(), [KEYS.concat("baseline_Q")].concat(last.res.rows.map(function (x, i) { return KEYS.map(function (k) { return x[k]; }).concat(last.base[i].Q); }))); });
    choose(start); onWidth(box, render);
  }

  /* ---------- benchmark ---------- */
  function benchmark(box) {
    var t = data(box, "text"), c = data(box, "controls"), res = data(box, "results"), f = formatter(box.getAttribute("data-lang"));
    reveal(box);
    var fs = el("fieldset"), grid = el("div", { "class": "acr-panels" }); fs.appendChild(el("legend", null, t.choose)); fs.appendChild(grid); box.appendChild(fs);
    var run = choice(grid, t.run, [["main", t.main], ["null", t["null"]]]), hz = choice(grid, t.horizon, [["h1", t.h1], ["h4", t.h4]]), test = choice(grid, t.test, [["test_known", t.test_known], ["test_new", t.test_new]]);
    var out = el("div", { "class": "stack", id: "acr-bench-out" }), ts = el("div", { "class": "stack" });
    box.appendChild(out); box.appendChild(ts);
    var SHARE = { precision: 1, recall: 1, threshold: 1 }, f2 = function (v) { return f(v, 2); }, p0 = function (v) { return f.pct(v, 0); };
    function value(m, k, thr) {
      if (k === "warned") return fill(t.of, { a: m.warned, b: m.onsets });
      var v = k === "threshold" ? thr : m[k];
      return SHARE[k] ? f.pct(v) : f(v, k === "brier" || k === "log_loss" ? 4 : 2);
    }
    function rowsOf(r) { var x = r[test.get()]; return Object.keys(t.metrics).map(function (k) { return [t.metrics[k], value(x.M0, k, r.threshold.M0), value(x.M1, k, r.threshold.M1)]; }); }
    function render() {
      var r = res[run.get()][hz.get()], x = r[test.get()], a = x.M0, b = x.M1, now = x.simple_alarms.breach_now;
      out.textContent = "";
      out.appendChild(el("p", { "class": "acr-summary", "aria-live": "polite" }, fill(t.base, { n: a.n, p: f.pct(a.prevalence), b: f(x.null_model.brier, 4), ap: p0(now.precision), ar: p0(now.recall) })));
      out.appendChild(table(t.metrics_caption, t.metric_cols, rowsOf(r), true));
      out.appendChild(table(t.confusion_caption, t.confusion_cols, [[t.m0, a], [t.m1, b]].map(function (m) { return [m[0], m[1].tp, m[1].fp, m[1].fn, m[1].tn]; }), true));
      var two = function (k, dots) { return [{ name: t.m0, k: 2, pts: a[k], dots: dots }, { name: t.m1, k: 1, pts: b[k], dots: dots }]; };
      chart(out, { title: t.cal_chart, desc: t.cal_desc, x: [0, 1], y: [0, 1], fx: f2, fy: f2, xName: t.x_forecast, diagonal: t.ideal, series: two("reliability", true) });
      out.appendChild(table(t.rel_caption, t.rel_cols, a.reliability.map(function (g, i) { var h = b.reliability[i]; return [i + 1, f.pct(g[0]), f.pct(g[1]), f.pct(h[0]), f.pct(h[1])]; }), true));
      chart(out, { title: t.pr_chart, desc: t.pr_desc, x: [0, 1], y: [0, 1], fx: f2, fy: f2, xName: t.x_recall, series: two("pr_curve", false) });
    }
    function series() {
      var e = res.main.example.rows, last = e[e.length - 1][0];
      ts.textContent = "";
      ts.appendChild(el("h3", null, t.ts_heading)); ts.appendChild(el("p", null, t.ts_lead));
      chart(ts, { title: t.ts_chart, desc: t.ts_desc, x: [e[0][0], last], y: [0, 1], fx: function (v) { return f(v, 0); }, fy: f2, xName: t.week, integerX: true,
        events: e.filter(function (r) { return r[4]; }).map(function (r) { return r[0]; }), eventName: t.ts_event,
        series: [{ name: t.m0, k: 2, pts: e.map(function (r) { return [r[0], r[2]]; }) }, { name: t.m1, k: 1, pts: e.map(function (r) { return [r[0], r[3]]; }) }] });
      ts.appendChild(table(t.ts_caption, t.ts_cols, e.map(function (r) { return [r[0], f(r[1], 2), r[2] === null ? t.abstained : f.pct(r[2]), r[3] === null ? t.abstained : f.pct(r[3]), r[4] ? t.yes : t.no]; }), true));
    }
    [run, hz, test].forEach(function (s) { s.input.addEventListener("change", render); });
    var info = function () { return meta("benchmark", { world: run.get(), horizon: hz.get(), test: test.get(), seed: +box.getAttribute("data-seed") + (run.get() === "null" ? 1 : 0) }); };
    exportsRow(box, c, function () { run.set("main"); hz.set("h1"); test.set("test_known"); render(); },
      function () { exportJson("fs-acr-benchmark", info(), { threshold: res[run.get()][hz.get()].threshold, result: res[run.get()][hz.get()][test.get()] }); },
      function () {
        var r = res[run.get()][hz.get()], x = r[test.get()];
        exportCsv("fs-acr-benchmark", info(), [["measure", "M0", "M1"]].concat(Object.keys(t.metrics).concat("onsets", "tp", "fp", "fn", "tn").map(function (k) { return k === "threshold" ? [k, r.threshold.M0, r.threshold.M1] : [k, x.M0[k], x.M1[k]]; })));
      });
    render(); series(); onWidth(box, function () { render(); series(); });
  }

  /* ---------- dry-run safety response ---------- */
  function safety(box) {
    var t = data(box, "text"), c = data(box, "controls"), codes = data(box, "codes"), f = formatter(box.getAttribute("data-lang")), P = M.POLICY;
    reveal(box);
    var word = function (k) { return codes[k] || k; };
    var pick = choice(box, t.fixture, Object.keys(M.FIXTURES).map(function (k) { return [k, t.fixtures[k]]; }));
    var bar = el("p", { "class": "acr-buttons" }), state, i, log;
    var next = button(bar, t.next, function () { one(); render(); }), all = button(bar, t.all, function () { while (i < events().length) one(); render(); }, true);
    var stop = button(bar, t.kill, function () { log.push([M.kill(state, !state.killed, now()), null]); render(); }, true);
    var undo = button(bar, t.rollback, function () { var s = standing(); log.push([M.rollback(state, s.length ? s[s.length - 1].id : "", now()), null]); render(); }, true);
    box.appendChild(bar);
    var out = el("div", { "class": "stack" }), line = el("p", { "class": "acr-summary", "aria-live": "polite", id: "acr-safety-state" });
    box.appendChild(line); box.appendChild(out);
    function events() { return M.FIXTURES[pick.get()]; }
    function now() { return state.last_t === null ? 0 : state.last_t; }
    function standing() { return state.receipts.filter(function (r) { return !r.rolled_back; }); }
    function one() { var ev = events()[i++]; log.push([M.handle(state, ev), ev]); }
    function reset() { state = M.newState(); i = 0; log = []; render(); }
    function value(ev) { return !ev ? "–" : ev.value === null ? word("MISSING_VALUE") : f(ev.value, 2); }
    function render() {
      var left = events().length - i, okv = function (ev) { return ev && finite(ev.value) && ev.value >= 0 && ev.value <= 1 && ev.unit === "probability" ? ev.value : null; };
      next.disabled = all.disabled = !left; undo.disabled = !standing().length;
      stop.textContent = state.killed ? t.unkill : t.kill; stop.setAttribute("aria-pressed", String(state.killed));
      line.textContent = fill(t.state, { level: word(state.level), order: t[state.queue_order], kill: state.killed ? t.on : t.off, n: standing().length, ok: M.verifyAudit(state.audit) ? t.yes : t.no });
      out.textContent = "";
      var last = log.length ? log[log.length - 1][1] : null;
      if (last && last.source_text && last.requested_action) { out.appendChild(el("p", { "class": "acr-note" }, t.text)); out.appendChild(el("p", { "class": "acr-event-text" }, last.source_text)); }
      var seen = events().slice(0, i);
      if (seen.length) chart(out, { title: t.chart, desc: t.chart_desc, x: [1, events().length], y: [0, 1], fx: function (v) { return f(v, 0); }, fy: function (v) { return f(v, 2); }, xName: t.x_event, integerX: true,
        refs: [[P.watch_on, t.s_watch], [P.review_on, t.s_review]], series: [{ name: t.s_signal, k: 1, dots: true, pts: seen.map(function (e) { return [e.t, okv(e)]; }) }] });
      if (!log.length) out.appendChild(el("p", null, t.empty));
      else {
        out.appendChild(table(t.log_caption, t.log_cols, log.map(function (x) {
          var r = x[0];
          return [r.seq, r.t, r.event_id, value(x[1]), word(r.decision), r.reasons.map(function (k) { return /^R\d+$/.test(k) ? k : word(k); }).join("; "),
            r.actions.map(function (a) { return word(a[0]) + ": " + word(a[1]); }).join("; ") || "–", r.check];
        })));
        if (!left) out.appendChild(el("p", { "class": "acr-note" }, t.done));
      }
    }
    pick.input.addEventListener("change", reset);
    var info = function () { return meta("safety_response", { fixture: pick.get(), policy: P, dry_run: true, audit_chain_intact: M.verifyAudit(state.audit) }); };
    exportsRow(box, c, reset, function () { exportJson("fs-acr-event-log", info(), { audit: state.audit, receipts: state.receipts }); },
      function () { exportCsv("fs-acr-event-log", info(), [["seq", "t", "event_id", "decision", "level", "reasons", "actions", "executed", "prev", "check"]].concat(state.audit.map(function (r) {
        return [r.seq, r.t, r.event_id, r.decision, r.level, r.reasons.join(" "), r.actions.map(function (a) { return a.join(":"); }).join(" "), String(r.executed), r.prev, r.check]; }))); });
    reset(); onWidth(box, render);
  }

  /* ---------- self-check on the method page ---------- */
  function method(box) {
    var t = data(box, "text"), ref = data(box, "reference");
    reveal(box);
    var p = el("p", { "class": "acr-buttons" }), out = el("div", { "class": "stack", "aria-live": "polite", id: "acr-check-out" });
    button(p, t.button, function () {
      var got = M.reference(), keys = Object.keys(t.parts), bad = keys.filter(function (k) { return !M.close(got[k], ref[k], 1e-9); });
      out.textContent = "";
      out.appendChild(el("p", { "class": "acr-summary" }, fill(bad.length ? t.some : t.all, { n: keys.length, k: bad.length })));
      out.appendChild(table(t.caption, t.cols, keys.map(function (k) { return [t.parts[k], bad.indexOf(k) < 0 ? t.same : t.different]; })));
    });
    box.appendChild(p); box.appendChild(out);
  }

  /* ---------- guided tour: the steps are in the page; without JavaScript all are shown ---------- */
  function demo(box) {
    var t = data(box, "text"), f = formatter(box.getAttribute("data-lang")), steps = [].slice.call(document.querySelectorAll("#acr-demo-steps > li")), i = 0;
    reveal(box);
    var bar = el("p", { "class": "acr-buttons" }), prev = button(bar, t.prev, function () { go(-1); }, true), next = button(bar, t.next, function () { go(1); });
    var pos = el("span", { "aria-live": "polite", id: "acr-demo-pos" }), host = el("div", { "class": "stack" });
    bar.appendChild(pos); box.appendChild(bar);
    document.getElementById("acr-demo-steps").insertAdjacentElement("afterend", host);
    function go(d) { i = Math.max(0, Math.min(steps.length - 1, i + d)); render(); }
    function render() {
      steps.forEach(function (s, k) { s.hidden = k !== i; });
      prev.disabled = i === 0; next.disabled = i === steps.length - 1;
      pos.textContent = fill(t.step, { i: i + 1, n: steps.length });
      var a = M.simulate(M.params(steps[i].getAttribute("data-preset"))).rows, b = M.simulate(M.params("baseline")).rows, n0 = function (v) { return f(v, 0); };
      var pts = function (l) { return l.map(function (r) { return [r.week, r.Q]; }); };
      host.textContent = "";
      chart(host, { title: t.chart, desc: t.desc, x: [1, a.length], y: [0, Math.max(100, a[a.length - 1].Q, Math.max.apply(null, a.map(function (r) { return r.Q; })))], fx: n0, fy: n0, xName: t.week, integerX: true,
        series: [{ name: t.s_queue, k: 1, pts: pts(a) }, { name: t.s_base, k: 2, pts: pts(b) }] });
      host.appendChild(el("p", null, fill(t.last, { q: n0(a[a.length - 1].Q), b: n0(b[b.length - 1].Q) })));
    }
    render(); onWidth(box, render);
  }

  function start() {
    [["acr-simulator", simulator], ["acr-benchmark", benchmark], ["acr-safety", safety], ["acr-method", method], ["acr-demo", demo]].forEach(function (p) {
      var box = document.getElementById(p[0]);
      if (box) p[1](box);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
