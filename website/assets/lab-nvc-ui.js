/* Normative Congruence & Protection Capacity Lab (FS-NVC-01): browser interface. Synthetic only.
   Texts and data come from data attributes written by tools/fsri_engine/nvc.py. Nothing is sent or stored; exports are built in
   the browser. No inline styles (CSP). The small helpers follow lab-acr-ui.js, in this lab's own namespace. */
(function () {
  "use strict";
  var M = window.FSRI_NVC_MODEL, NS = "http://www.w3.org/2000/svg", uid = 0;
  var LABEL = "SYNTHETIC. Generated or made-up values. Not measurements of any person, party, authority or country.";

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
      var url = URL.createObjectURL(new Blob([text], { type: type + ";charset=utf-8" })), a = el("a", { href: url, download: name });
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    }
  };
  window.FSRI_NVC_UI = api;
  function meta(view, extra) {
    var m = { lab: "FS-NVC-01", schema: "fsri-nvc-export/1", view: view, model_version: M.MODEL_VERSION, data_category: M.SYNTHETIC, empirically_validated: false, label: LABEL };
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
    var id = "nvc-c" + (++uid), p = el("p", { "class": "nvc-control" });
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
    var b = el("button", { type: "button", "class": "nvc-button" + (secondary ? " secondary" : "") }, text);
    b.addEventListener("click", fn); parent.appendChild(b);
    return b;
  }
  function check(parent, text) {
    var id = "nvc-c" + (++uid), p = el("p", { "class": "nvc-check" }), i = el("input", { type: "checkbox", id: id });
    p.appendChild(i); p.appendChild(el("label", { "for": id }, text)); parent.appendChild(p);
    return { input: i, get: function () { return i.checked; }, set: function (v) { i.checked = !!v; } };
  }
  function number(parent, text, lo, hi, step) {
    var i = el("input", { type: "number", min: lo, max: hi, step: step, inputmode: "decimal" });
    control(parent, text, i);
    return { input: i, get: function () { return i.value === "" ? null : +i.value; }, set: function (v) { i.value = v; } };
  }
  function group(parent, title) { var f = el("fieldset"); f.appendChild(el("legend", null, title)); parent.appendChild(f); return f; }
  function exportsRow(box, c, reset, json, csv, note) {
    var p = el("p", { "class": "nvc-buttons" });
    if (reset) button(p, c.reset, reset);
    button(p, c.json, json, true); button(p, c.csv, csv, true);
    box.appendChild(p); box.appendChild(el("p", { "class": "nvc-note" }, (note ? note + " " : "") + c.note));
  }
  function askedPreset(list, fallback) {
    var a = /[?&]preset=([A-Za-z0-9_]+)/.exec(window.location.search);
    return a && Object.prototype.hasOwnProperty.call(list, a[1]) ? a[1] : fallback;
  }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function onChange(ctl, fn) { ctl.input.addEventListener(ctl.input.tagName === "SELECT" || ctl.input.type === "checkbox" ? "change" : "input", fn); }

  function table(caption, head, rows, numbers) {
    var wrap = el("div", { "class": "table-wrap" + (numbers ? " nvc-numbers" : ""), tabindex: "0", role: "region", "aria-label": caption }), t = el("table"), tr = el("tr"), thead = el("thead"), tb = el("tbody");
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

  function ticks(lo, hi, n) {
    var raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), m = raw / p;
    var s = p * (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10), out = [];
    for (var i = Math.ceil(lo / s - 1e-9); i * s <= hi + s * 1e-9; i++) out.push(+(i * s).toPrecision(12));
    return out;
  }
  function reveal(box) {
    box.hidden = false;
    [].forEach.call(box.parentNode.querySelectorAll(".ws-nojs"), function (n) { n.hidden = true; });
  }
  /* Redraw when the width changes, so that chart text keeps its size on narrow screens. */
  function onWidth(box, render) {
    var w = box.clientWidth, t = null;
    window.addEventListener("resize", function () {
      clearTimeout(t);
      t = setTimeout(function () { if (box.clientWidth !== w) { w = box.clientWidth; render(); } }, 120);
    });
  }

  /* ---------- drawing ---------- */
  function figure(host, title, desc, W, H, kind) {
    var tid = "nvc-t" + (++uid), did = "nvc-d" + uid, fig = el("figure", { "class": "nvc-chart" }), s = svg("svg", { "class": "nvc-plot " + kind, viewBox: "0 0 " + W + " " + H, role: "img", "aria-labelledby": tid + " " + did });
    fig.appendChild(el("figcaption", null, title));
    s.appendChild(svg("title", { id: tid }, title)); s.appendChild(svg("desc", { id: did }, desc));
    fig.appendChild(s); host.appendChild(fig);
    return { fig: fig, s: s, width: W, height: H };
  }
  function widthOf(host) { return Math.max(270, Math.min(736, host.clientWidth || 640)); }
  function symbol(k, x, y) { // circle, square, triangle, diamond
    var d = [null, "M-5 -5H5V5H-5Z", "M0 -6.5L6 5H-6Z", "M0 -7L7 0L0 7L-7 0Z"][k];
    return d ? svg("path", { "class": "m" + (k + 1), d: d, transform: "translate(" + x + " " + y + ")" }) : svg("circle", { "class": "m1", cx: x, cy: y, r: 5.5 });
  }
  function legend(fig, items) {
    var ul = el("ul", { "class": "nvc-legend" });
    items.forEach(function (it) { var li = el("li"), g = svg("svg", { "class": "nvc-plot nvc-key", viewBox: "0 0 34 16", "aria-hidden": "true" }); it[1](g); li.appendChild(g); li.appendChild(document.createTextNode(it[0])); ul.appendChild(li); });
    fig.appendChild(ul);
  }
  function tip(node, text) { node.appendChild(svg("title", null, text)); }

  /* ---------- Moving Map ---------- */
  function movingMap(box) {
    var t = data(box, "text"), c = data(box, "controls"), names = data(box, "names"), f = formatter(box.getAttribute("data-lang"));
    reveal(box);
    var P = M.MOVEMENT_PRESETS, start = askedPreset(P, "S1");
    var preset = choice(box, c.preset, Object.keys(P).map(function (k) { return [k, names[k]]; }).concat([["custom", c.custom]]));
    var panels = el("div", { "class": "nvc-panels" }), ctl = { t0: [], t1: [] };
    box.appendChild(panels);
    ["t0", "t1"].forEach(function (time) {
      var g = group(panels, t[time]);
      M.LAYERS.forEach(function (k, i) {
        var s = slider(g, t.names[k], 0, 10, 0.5, function (v) { return f(v); }), m = check(g, t.missing);
        m.input.setAttribute("aria-label", t.names[k] + ", " + t[time] + ": " + t.missing);
        ctl[time].push({ s: s, m: m });
        s.input.addEventListener("input", function () { preset.set("custom"); render(); });
        m.input.addEventListener("change", function () { preset.set("custom"); render(); });
      });
    });
    var sum = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-map-summary" }), out = el("div", { "class": "stack", id: "nvc-map-out" });
    box.appendChild(sum); box.appendChild(out);
    function values(time) { return ctl[time].map(function (x) { return x.m.get() ? null : x.s.get(); }); }
    function choose(name) {
      preset.set(name);
      ["t0", "t1"].forEach(function (time) { P[name][time].forEach(function (v, i) { ctl[time][i].m.set(v === null); ctl[time][i].s.set(v === null ? 5 : v); }); });
      render();
    }
    function val(v) { return v === null ? c.na : f(v); }
    function draw(a, b) {
      var W = widthOf(out), H = Math.round(Math.max(250, Math.min(330, W * 0.6))), L = 34, R = 16, T = 12, B = 30, o = figure(out, t.chart, t.desc + " " + t.y + ".", W, H, "nvc-map"), s = o.s;
      var Y = function (v) { return T + (H - T - B) * (10 - v) / 10; }, X = [L + (W - L - R) * 0.2, L + (W - L - R) * 0.8];
      for (var g = 0; g <= 10; g += 2) { s.appendChild(svg("line", { "class": "grid", x1: L, x2: W - R, y1: Y(g), y2: Y(g) })); s.appendChild(svg("text", { x: L - 6, y: Y(g) + 4, "text-anchor": "end" }, String(g))); }
      [t.t0, t.t1].forEach(function (n, i) { s.appendChild(svg("text", { x: X[i], y: H - 8, "text-anchor": "middle" }, n)); });
      M.LAYERS.forEach(function (k, i) { // side by side, so that equal values stay visible
        var dx = (i - 1.5) * 16, x0 = X[0] + dx, x1 = X[1] + dx;
        if (a[i] !== null && b[i] !== null) s.appendChild(svg("path", { "class": "l" + (i + 1), d: "M" + x0 + " " + Y(a[i]) + "L" + x1 + " " + Y(b[i]) }));
        [[x0, a[i], t.t0], [x1, b[i], t.t1]].forEach(function (p) { if (p[1] !== null) { var g1 = svg("g", { "class": "nvc-mark", "data-layer": k, "data-y": Y(p[1]) }); g1.appendChild(symbol(i, p[0], Y(p[1]))); tip(g1, t.names[k] + ", " + p[2] + ": " + f(p[1])); s.appendChild(g1); } });
      });
      legend(o.fig, M.LAYERS.map(function (k, i) { return [t.names[k], function (g1) { g1.appendChild(svg("path", { "class": "l" + (i + 1), d: "M1 8H33" })); g1.appendChild(symbol(i, 17, 8)); }]; }));
      o.fig.appendChild(el("p", { "class": "nvc-note" }, t.y));
    }
    var last;
    function render() {
      ["t0", "t1"].forEach(function (time) { ctl[time].forEach(function (x) { x.s.input.disabled = x.m.get(); }); });
      var a = values("t0"), b = values("t1"), r = M.movement(a, b);
      last = { t0: a, t1: b, result: r };
      out.textContent = "";
      if (r.status !== "OK") { sum.textContent = fill(c.invalid, { r: r.reasons.join(", ") }); return; }
      var v = { a: f(r.relative[0]), b: f(r.relative[1]), d: f(r.delta[1]) };
      sum.textContent = r.relative_change === null || r.delta[1] === null ? t.s_na : r.own_position_unchanged_but_relative_moved ? fill(t.s_rel, v) : r.delta[1] === 0 ? t.s_same : fill(t.s_own, v);
      draw(a, b);
      out.appendChild(table(t.caption, t.cols, M.LAYERS.map(function (k, i) { return [t.names[k], val(a[i]), val(b[i]), val(r.delta[i])]; }).concat([[t.rel, val(r.relative[0]), val(r.relative[1]), val(r.relative_change)]]), true));
      var rows = Object.keys(P).map(function (k) { return [names[k], M.movement(P[k].t0, P[k].t1)]; });
      if (preset.get() === "custom") rows.push([c.custom, r]);
      out.appendChild(table(t.compare, t.cmp_cols, rows.map(function (x) { return [x[0]].concat(x[1].delta.map(val), [val(x[1].relative_change)]); }), true));
    }
    preset.input.addEventListener("change", function () { if (preset.get() === "custom") render(); else choose(preset.get()); });
    var info = function () { return meta("moving_map", { scenario: preset.get(), scale: [0, 10], note: "R_demo and B_demo are demonstration values, not the survey instrument" }); };
    exportsRow(box, c, function () { choose(start); }, function () { exportJson("fs-nvc-moving-map", info(), last); }, function () {
      var r = last.result;
      exportCsv("fs-nvc-moving-map", info(), [["quantity", "t0", "t1", "change"]].concat(M.LAYERS.map(function (k, i) { return [k, last.t0[i], last.t1[i], r.delta[i]]; }), [["O_minus_R_demo", r.relative[0], r.relative[1], r.relative_change]]));
    });
    choose(start); onWidth(box, render);
  }

  /* ---------- capacity ---------- */
  function capacity(box) {
    var t = data(box, "text"), c = data(box, "controls"), names = data(box, "names"), f = formatter(box.getAttribute("data-lang")), P = M.CAPACITY_PRESETS, start = askedPreset(P, "A");
    reveal(box);
    var top = el("div", { "class": "nvc-panels" }), panels = el("div", { "class": "nvc-panels" }), n0 = function (v) { return f(v, 0); }, ctl = {}, PARTS = ["X", "N", "M"];
    box.appendChild(top);
    var preset = choice(top, c.preset, Object.keys(P).map(function (k) { return [k, names[k]]; }).concat([["custom", c.custom]])), step = choice(top, t.step, t.steps.map(function (s, i) { return [String(i), s]; }));
    box.appendChild(panels);
    ["t0", "t1"].forEach(function (time) {
      var g = group(panels, t[time]), x = ctl[time] = {};
      PARTS.concat("excluded").forEach(function (k) { x[k] = slider(g, t[k], 0, 200, 1, n0); });
    });
    var g = group(panels, t.comparable), same = { definition: check(g, t.def), mix: check(g, t.mix), known: check(g, t.known) };
    var inst = el("div", { "class": "nvc-panels" });
    var sum = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-cap-summary" }), out = el("div", { "class": "stack", id: "nvc-cap-out" }), out2 = el("div", { "class": "stack", id: "nvc-inst-out" });
    box.appendChild(sum); box.appendChild(out); box.appendChild(el("h3", null, t.state)); box.appendChild(inst); box.appendChild(out2);
    ["t0", "t1"].forEach(function (time) {
      var h = group(inst, t[time]);
      ctl[time].mandate = check(h, t.mandate); ctl[time].resources = slider(h, t.resources, 0, 300, 10, n0); ctl[time].workload = slider(h, t.workload, 0, 300, 10, n0);
    });
    function cohortOf(time) {
      var x = ctl[time], r = {}; PARTS.concat("excluded").forEach(function (k) { r[k] = x[k].get(); });
      r.E = same.known.get() ? r.X + r.N + r.M : null; r.eligibility_known = same.known.get();
      return r;
    }
    function choose(name) {
      var p = P[name]; preset.set(name);
      ["t0", "t1"].forEach(function (time) {
        PARTS.forEach(function (k) { ctl[time][k].set(p[time][k]); }); ctl[time].excluded.set(p[time].excluded || 0);
        ctl[time].mandate.set(p.state[time][0]); ctl[time].resources.set(p.state[time][1]); ctl[time].workload.set(p.state[time][2]);
      });
      same.definition.set(p.same_definition); same.mix.set(p.same_mix); same.known.set(true); render();
    }
    function range(b) { return b ? f.pct(b[0]) + " – " + f.pct(b[1]) : t.na; }
    function value(r, k) { return r.status === "POINT" ? f.pct(r[k]) : r.status === "BOUNDS" ? range(r[k + "_bounds"]) : c.undefined; }
    function why(r) { return r.status === "UNDEFINED_E0" ? t.E0 : r.status === "DENOMINATOR_UNKNOWN" ? t.UNK : null; }
    function draw(co, res) {
      var ok = res.map(function (r) { return r.status === "POINT" || r.status === "BOUNDS"; });
      if (ok[0] || ok[1]) {
        var W = widthOf(out), L = 8, bar = 34, gap = 30, H = 24 + 2 * (bar + gap), o = figure(out, t.chart, t.desc, W, H, "nvc-bars"), s = o.s;
        var pid = "nvc-p" + (++uid), defs = svg("defs"), pat = svg("pattern", { id: pid, width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
        pat.appendChild(svg("rect", { "class": "hatch-bg", width: 7, height: 7 })); pat.appendChild(svg("rect", { "class": "hatch", width: 2, height: 7 })); defs.appendChild(pat); s.appendChild(defs);
        var paint = function (node, k) { if (k === "M") node.setAttribute("fill", "url(#" + pid + ")"); node.setAttribute("class", "f" + k); return node; };
        co.forEach(function (d, i) {
          var y = 18 + i * (bar + gap), x = L;
          s.appendChild(svg("text", { x: L, y: y - 5 }, [t.t0, t.t1][i] + (ok[i] ? "" : ": " + t["short_" + res[i].status])));
          if (ok[i]) PARTS.forEach(function (k) {
            if (!d[k]) return;
            var w = (W - 2 * L) * d[k] / d.E, r = paint(svg("rect", { x: x, y: y, width: Math.max(1, w - 2), height: bar, rx: 3, "data-part": k, "data-share": d[k] / d.E }), k);
            tip(r, t[k] + ": " + n0(d[k]) + " (" + f.pct(d[k] / d.E) + ")"); s.appendChild(r);
            if (w > 44) s.appendChild(svg("text", { "class": "in" + k, x: x + w / 2 - 1, y: y + bar / 2 + 4.5, "text-anchor": "middle" }, f.pct(d[k] / d.E, 0)));
            x += w;
          });
        });
        legend(o.fig, PARTS.map(function (k) { return [t[k], function (q) { q.appendChild(paint(svg("rect", { x: 3, y: 1, width: 28, height: 14, rx: 2 }), k)); }]; }));
      }
      res.forEach(function (r, i) { if (why(r)) out.appendChild(el("p", { "class": "nvc-empty" }, fill(t.nobar, { t: [t.t0, t.t1][i], why: why(r) }))); });
    }
    var last;
    function render() {
      var a = cohortOf("t0"), b = cohortOf("t1"), ra = M.cohort(a), rb = M.cohort(b), d = M.compare(a, b, same.definition.get(), same.mix.get()), co = [a, b], res = [ra, rb];
      var state = ["t0", "t1"].map(function (x) { return { mandate: ctl[x].mandate.get(), resources: ctl[x].resources.get(), workload: ctl[x].workload.get() }; });
      last = { step: t.steps[+step.get()], t0: a, t1: b, result_t0: ra, result_t1: rb, change: d, institution: state };
      out.textContent = ""; out2.textContent = "";
      var text = d.status === "POINT" ? fill(t.point, { d: (d.pp[0] > 0 ? "+" : "") + f(d.pp[0]) }) : d.status === "BOUNDS" ? fill(t.bounds, { a: f(d.pp[0]), b: f(d.pp[1]) }) : t.nocmp;
      if (!same.definition.get()) text += " " + t.flag_def;
      if (d.reasons && d.reasons[0] !== "DEFINITION_CHANGED") text += " " + t.flag_den;
      if (!same.mix.get()) text += " " + t.flag_mix;
      sum.textContent = t.steps[+step.get()] + ". " + text;
      draw(co, res);
      var cnt = function (k) { return [t[k]].concat(co.map(function (x) { return x[k] === null ? c.unknown : n0(x[k]); })); };
      out.appendChild(table(t.caption, t.cols, [cnt("E"), cnt("X"), cnt("N"), cnt("M"), cnt("excluded"), [t.C].concat(res.map(function (r) { return value(r, "C"); })), [t.G].concat(res.map(function (r) { return value(r, "G"); })),
        [t.cov].concat(res.map(function (r) { return r.coverage === null ? c.undefined : f.pct(r.coverage); })), [t.obs].concat(res.map(function (r) { return r.observed_share === undefined || r.observed_share === null ? c.undefined : f.pct(r.observed_share); }))], true));
      out.appendChild(el("p", { "class": "nvc-note" }, t.obs_note));
      out2.appendChild(table(t.state_cap, t.cols, [[t.mandate].concat(state.map(function (s) { return s.mandate ? c.yes : c.no; })), [t.resources].concat(state.map(function (s) { return n0(s.resources); })), [t.workload].concat(state.map(function (s) { return n0(s.workload); })),
        [t.ratio].concat(state.map(function (s) { return s.workload ? f.pct(s.resources / s.workload, 0) : c.undefined; }))], true));
      out2.appendChild(el("p", { "class": "nvc-note" }, t.state_note));
    }
    var own = function () { preset.set("custom"); render(); };
    ["t0", "t1"].forEach(function (time) { Object.keys(ctl[time]).forEach(function (k) { onChange(ctl[time][k], own); }); });
    Object.keys(same).forEach(function (k) { onChange(same[k], own); });
    step.input.addEventListener("change", render);
    preset.input.addEventListener("change", function () { if (preset.get() === "custom") render(); else choose(preset.get()); });
    var info = function () { return meta("capacity", { scenario: preset.get(), same_definition: same.definition.get(), same_case_mix: same.mix.get(), eligibility_known: same.known.get() }); };
    exportsRow(box, c, function () { step.set("0"); choose(start); }, function () { exportJson("fs-nvc-capacity", info(), last); }, function () {
      var two = function (k) { return function (r) { return r[k + "_bounds"] || [null, null]; }; }, rs = [last.result_t0, last.result_t1], row = function (n, g) { return [n].concat(rs.map(g)); };
      exportCsv("fs-nvc-capacity", info(), [["quantity", "t0", "t1"]].concat(["E", "X", "N", "M", "excluded"].map(function (k) { return [k, last.t0[k], last.t1[k]]; }),
        [row("status", function (r) { return r.status; }), row("C", function (r) { return r.C; }), row("G", function (r) { return r.G; }), row("C_low", function (r) { return two("C")(r)[0]; }), row("C_high", function (r) { return two("C")(r)[1]; }),
          row("G_low", function (r) { return two("G")(r)[0]; }), row("G_high", function (r) { return two("G")(r)[1]; }), row("coverage", function (r) { return r.coverage; })],
        ["mandate", "resources", "workload"].map(function (k) { return ["institution_" + k, String(last.institution[0][k]), String(last.institution[1][k])]; })));
    });
    choose(start); onWidth(box, render);
  }

  /* ---------- commitment and action ---------- */
  function matrix(box) {
    var t = data(box, "text"), c = data(box, "controls"), f = formatter(box.getAttribute("data-lang")), d, F = t.fields;
    reveal(box);
    box.appendChild(el("p", { "class": "nvc-note" }, t.warn));
    var bar = el("div", { "class": "nvc-panels" }), fa, fm, fv, out = el("div", { "class": "stack", id: "nvc-pairs" }), msg = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-matrix-msg" });
    box.appendChild(bar); box.appendChild(msg); box.appendChild(out);
    var pickBox = el("div"), det = el("div", { id: "nvc-pair-detail" }), sum = el("div", { "class": "stack", id: "nvc-tally" }), forms = el("div", { "class": "stack" }), pick;
    [pickBox, det, sum, forms].forEach(function (x) { box.appendChild(x); });
    function opts(o) { return Object.keys(o).map(function (k) { return [k, o[k]]; }); }
    fa = choice(bar, t.f_actor, [["", t.all]]); fm = choice(bar, t.f_match, [["", t.all]].concat(opts(t.matches))); fv = choice(bar, t.f_verdict, [["", t.all]].concat(opts(t.verdicts), [["none", t.none]]));
    pick = choice(pickBox, t.detail, []);
    function com(p) { return M.find(d.commitments, "commitment_id", p.commitment_id); }
    function act(p) { return M.find(d.actions, "action_id", p.action_id); }
    function refill(sel, options, keep) {
      var old = sel.get(); sel.input.textContent = "";
      options.forEach(function (o) { sel.input.appendChild(el("option", { value: o[0] }, o[1])); });
      if (options.some(function (o) { return o[0] === old; })) sel.set(old); else if (keep !== undefined) sel.set(keep);
    }
    function word(k) { return F[k] || k; }
    /* The example records are stored in English; only their display is translated. Own text is shown as written. */
    function say(v) { return v === null || v === undefined ? c.unknown : Object.prototype.hasOwnProperty.call(t.examples, v) ? t.examples[v] : v; }
    function rowsNow() { return d.pairs.map(function (p, i) { return { i: i, p: p, c: com(p), a: act(p), j: M.judge(com(p), act(p), p.verdict) }; }); }
    function visible() {
      return rowsNow().filter(function (r) { return (!fa.get() || r.c.actor === fa.get()) && (!fm.get() || r.j.match === fm.get()) && (!fv.get() || (r.j.verdict || "none") === fv.get()); });
    }
    function verdict(j) { return j.blocked ? t.blocked[j.blocked] : t.verdicts[j.verdict]; }
    function render() {
      var rows = visible(), seen = {}, all = rowsNow();
      all.forEach(function (r) { var k = r.c.commitment_id + "|" + (r.a.event_id || r.a.action_id); r.twice = !!seen[k]; seen[k] = true; });
      var twice = {}; all.forEach(function (r) { twice[r.i] = r.twice; });
      out.textContent = "";
      out.appendChild(el("p", { "class": "nvc-note", id: "nvc-shown" }, fill(t.shown, { a: rows.length, b: d.pairs.length })));
      if (!rows.length) out.appendChild(el("p", { "class": "nvc-empty" }, t.empty));
      else out.appendChild(table(t.caption, t.cols, rows.map(function (r) {
        return [r.p.commitment_id + " – " + r.p.action_id, say(r.c.actor) + " / " + say(r.a.actor), t.matches[r.j.match], r.j.differs.concat(r.j.unknown.map(function (k) { return k + "?"; })).map(function (k) { return k.slice(-1) === "?" ? word(k.slice(0, -1)) + " (" + c.unknown + ")" : word(k); }).join(", ") || "–",
          verdict(r.j), (r.a.event_id || "–") + (twice[r.i] ? " (" + t.twice + ")" : ""), t.sources[r.c.source_status] + " / " + t.sources[r.a.source_status], r.p.reason ? say(r.p.reason) : "–"];
      })));
      refill(pick, d.pairs.map(function (p, i) { return [String(i), p.commitment_id + " – " + p.action_id]; }), "0");
      detail();
      var s = M.tally(d), of = function (share, a, n) { return share === null ? t.no_dec : fill(t.of, { p: f.pct(share), a: a, n: n }); }, rel = s.decidable + s.counts.undecidable;
      sum.textContent = "";
      sum.appendChild(table(t.sum_cap, t.sum_cols, [[t.share_c, of(s.contradicted_share, s.counts.contradicted, s.decidable)], [t.share_p, of(s.partly_share, s.counts.partly, s.decidable)], [t.share_u, of(s.undecidable_share, s.counts.undecidable, rel)],
        [t.no_match, String(s.no_match)], [t.unk_match, String(s.match_unknown)], [t.dup, String(s.duplicates)], [t.conf, String(s.conflicts)]]));
      sum.appendChild(el("p", { "class": "nvc-note" }, t.sum_note));
    }
    function detail() {
      det.textContent = "";
      var p = d.pairs[+pick.get()];
      if (!p) return;
      var a = com(p), b = act(p), j = M.judge(a, b, p.verdict), show = say;
      det.appendChild(table(t.d_caption + " " + p.commitment_id + " – " + p.action_id, t.d_cols, M.MATCH_FIELDS.map(function (k) { return [word(k) + (j.differs.indexOf(k) >= 0 ? " ≠" : ""), show(a[k]), show(b[k])]; })
        .concat([[word("time") + (j.differs.indexOf("time") >= 0 ? " ≠" : ""), show(a.from) + " – " + show(a.to), show(b.date)], [word("text"), show(a.text), show(b.text)], [word("source_status"), t.sources[a.source_status], t.sources[b.source_status]]])));
      det.appendChild(el("p", { "class": "nvc-note" }, verdict(j)));
    }
    function actors() { var s = {}; d.commitments.forEach(function (x) { if (x.actor) s[x.actor] = 1; }); refill(fa, [["", t.all]].concat(Object.keys(s).map(function (k) { return [k, say(k)]; })), ""); }
    /* Every change passes the same strict check as an imported file; a refused change leaves the records as they were. */
    function accept(next, text) {
      var bad = M.checkRecords(next);
      if (bad.length) { msg.textContent = fill(t.refused, { r: bad.slice(0, 5).join(", ") }); return false; }
      d = next; msg.textContent = text; actors(); lists(); render(); return true;
    }
    function nextId(rows, key, letter) { var n = 1; while (M.find(rows, key, letter + n)) n++; return letter + n; }
    var TEXT = { actor: 1, policy: 1, target: 1, condition: 1, mandate: 1, text: 1, event_id: 1, reason: 1 };
    function form(title, keys, submit) {
      var de = el("details"), fo = el("form", { "class": "nvc-form" }), ctl = {}, wrap = el("div", { "class": "nvc-panels" });
      de.appendChild(el("summary", null, title)); de.appendChild(fo); fo.appendChild(wrap);
      keys.forEach(function (k) {
        if (k === "source_status") { ctl[k] = choice(wrap, F[k], opts(t.sources)); return; }
        var i = el("input", TEXT[k] ? { type: "text", maxlength: 300 } : { type: "date" }); control(wrap, F[k], i);
        ctl[k] = { get: function () { return i.value.trim() === "" ? null : i.value.trim(); }, clear: function () { i.value = ""; } };
      });
      fo.appendChild(el("p", { "class": "nvc-note" }, t.blank));
      var p = el("p", { "class": "nvc-buttons" }), b = el("button", { type: "submit", "class": "nvc-button" }, t.add); p.appendChild(b); fo.appendChild(p); forms.appendChild(de);
      fo.addEventListener("submit", function (e) { e.preventDefault(); var v = {}; keys.forEach(function (k) { v[k] = ctl[k].get(); }); if (submit(v)) keys.forEach(function (k) { if (ctl[k].clear) ctl[k].clear(); }); });
      return wrap;
    }
    var BASE = ["actor", "policy", "target", "condition", "mandate"];
    form(t.add_c, BASE.concat("from", "to", "source_status", "text"), function (v) { var n = clone(d); v.commitment_id = nextId(d.commitments, "commitment_id", "C"); v.event_id = "EV-" + v.commitment_id; n.commitments.push(v); return accept(n, fill(t.added, { id: v.commitment_id })); });
    form(t.add_a, BASE.concat("date", "source_status", "event_id", "text"), function (v) { var n = clone(d); v.action_id = nextId(d.actions, "action_id", "H"); v.event_id = v.event_id || "EV-" + v.action_id; n.actions.push(v); return accept(n, fill(t.added, { id: v.action_id })); });
    var w = form(t.add_p, ["reason"], function (v) { var n = clone(d), p = { commitment_id: pc.get(), action_id: pa.get(), verdict: pv.get(), reason: v.reason }; n.pairs.push(p); return accept(n, fill(t.added, { id: p.commitment_id + " – " + p.action_id })); });
    var pc = choice(w, t.com, []), pa = choice(w, t.act, []), pv = choice(w, t.verdict, opts(t.verdicts));
    function lists() { refill(pc, d.commitments.map(function (x) { return [x.commitment_id, x.commitment_id + ": " + say(x.actor) + ", " + (x.text ? say(x.text) : "")]; })); refill(pa, d.actions.map(function (x) { return [x.action_id, x.action_id + ": " + say(x.actor) + ", " + (x.text ? say(x.text) : "")]; })); }
    var file = el("input", { type: "file", accept: "application/json,.json" }); control(forms, t["import"], file);
    api.loadRecords = function (text) {
      var n; try { n = JSON.parse(text); } catch (e) { msg.textContent = fill(t.refused, { r: t.badjson }); return false; }
      return accept(n, fill(t.loaded, { n: n && n.pairs ? n.pairs.length : 0 }));
    };
    file.addEventListener("change", function () {
      var x = file.files[0]; if (!x) return;
      if (x.size > 1048576) { msg.textContent = fill(t.refused, { r: t.toobig }); return; }
      x.text().then(api.loadRecords); file.value = "";
    });
    [fa, fm, fv].forEach(function (s) { s.input.addEventListener("change", render); }); pick.input.addEventListener("change", detail);
    function reset() { [fa, fm, fv].forEach(function (s) { s.set(""); }); d = clone(M.RECORDS); msg.textContent = ""; actors(); lists(); render(); }
    exportsRow(box, c, reset, function () { api.download("fs-nvc-records.json", JSON.stringify(d, null, 1), "application/json"); }, function () {
      exportCsv("fs-nvc-pairs", meta("commitment_action", { records_schema: M.RECORD_SCHEMA, filter: { actor: fa.get(), match: fm.get(), verdict: fv.get() }, tally_of_all_pairs: M.tally(d) }),
        [["commitment_id", "action_id", "event_id", "actor_commitment", "actor_action", "match", "differs", "unknown", "verdict", "blocked", "source_commitment", "source_action", "reason"]].concat(visible().map(function (r) {
          return [r.p.commitment_id, r.p.action_id, r.a.event_id, r.c.actor, r.a.actor, r.j.match, r.j.differs.join(" "), r.j.unknown.join(" "), r.j.verdict, r.j.blocked, r.c.source_status, r.a.source_status, r.p.reason]; })));
    }, t.note);
    reset();
  }

  /* ---------- boundary cases ---------- */
  function boundaryLab(box) {
    var t = data(box, "text"), c = data(box, "controls"), names = data(box, "names"), P = M.BOUNDARY_PRESETS, start = askedPreset(P, "restrictive_ok");
    reveal(box);
    var top = el("div", { "class": "nvc-panels" }), panels = el("div", { "class": "nvc-panels" }), ctl = {}, ICON = { DOCUMENTED_WEAKENED: "▼", DOCUMENTED_PRESERVED: "■", ALLEGED_ONLY: "?", CLAIMED_ONLY: "?", UNKNOWN: "–" };
    box.appendChild(top); box.appendChild(panels);
    var preset = choice(top, c.preset, Object.keys(P).map(function (k) { return [k, names[k]]; }).concat([["custom", c.custom]]));
    var policy = choice(top, t.policy, Object.keys(t.policies).map(function (k) { return [k, t.policies[k]]; })), acted = check(top, t.act);
    M.PROCEDURES.forEach(function (k) {
      var g = group(panels, t.procs[k]), r = el("p", { "class": "nvc-panel-result", "data-proc": k });
      ctl[k] = { state: choice(g, t.state, M.PROC_STATES.map(function (s) { return [s, t.states[s]]; })), src: choice(g, t.sources, [["0", "0"], ["1", "1"], ["2", "2"]]), out: r };
      g.appendChild(r);
    });
    var sum = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-boundary-summary" }), out = el("div", { "class": "stack", id: "nvc-boundary-out" });
    box.appendChild(sum); box.appendChild(out);
    var last;
    function caseNow(dir) { var p = {}; M.PROCEDURES.forEach(function (k) { p[k] = { state: ctl[k].state.get(), independent_sources: ["SYN-1", "SYN-2"].slice(0, +ctl[k].src.get()) }; }); return { policy: dir, institutional_act: acted.get(), procedures: p }; }
    function render() {
      var input = caseNow(policy.get()), r = M.boundary(input), other = M.boundary(caseNow(policy.get() === "more_restrictive" ? "less_restrictive" : "more_restrictive"));
      last = { input: input, result: r };
      M.PROCEDURES.forEach(function (k) { ctl[k].out.textContent = ICON[r.panels[k]] + " " + t.panels[r.panels[k]]; ctl[k].out.setAttribute("data-class", r.panels[k]); });
      sum.textContent = t.classes[r["class"]];
      out.textContent = "";
      out.appendChild(el("p", { id: "nvc-flip" }, M.close(r, other) ? t.flip_same : t.flip_diff));
      var weak = r["class"] === "PROCESS_EVIDENCE";
      out.appendChild(table(t.grid, t.grid_cols, Object.keys(t.policies).map(function (k) { var here = k === policy.get(); return [t.policies[k], here && !weak ? t.here : "", here && weak ? t.here : ""]; })));
      out.appendChild(el("p", { "class": "nvc-note" }, t.never));
    }
    function choose(name) { var p = P[name]; preset.set(name); policy.set(p.policy); acted.set(p.institutional_act); M.PROCEDURES.forEach(function (k) { ctl[k].state.set(p.procedures[k].state); ctl[k].src.set(String(p.procedures[k].independent_sources.length)); }); render(); }
    preset.input.addEventListener("change", function () { if (preset.get() === "custom") render(); else choose(preset.get()); });
    var own = function () { preset.set("custom"); render(); };
    [policy, acted].concat(M.PROCEDURES.map(function (k) { return ctl[k].state; }), M.PROCEDURES.map(function (k) { return ctl[k].src; })).forEach(function (x) { onChange(x, own); });
    var info = function () { return meta("boundary_cases", { scenario: preset.get(), alarm: false, demshift_signal: null }); };
    exportsRow(box, c, function () { choose(start); }, function () { exportJson("fs-nvc-boundary", info(), last); }, function () {
      exportCsv("fs-nvc-boundary", info(), [["item", "state", "independent_sources", "classification"], ["policy", last.input.policy, null, "not used"], ["institutional_act", String(last.input.institutional_act), null, null]].concat(M.PROCEDURES.map(function (k) {
        var p = last.input.procedures[k]; return [k, p.state, p.independent_sources.length, last.result.panels[k]]; }), [["overall", null, null, last.result["class"]]]));
    });
    choose(start);
  }

  /* ---------- source register: the cards are in the page; without JavaScript all are shown ---------- */
  function observatory(box) {
    var t = data(box, "text"), c = data(box, "controls"), groups = data(box, "groups"), read = data(box, "read"), src = data(box, "sources"), cards = [].slice.call(document.querySelectorAll(".nvc-source"));
    reveal(box);
    var bar = el("div", { "class": "nvc-panels" }); box.appendChild(bar);
    var used = {}; src.forEach(function (s) { used[s.read_level] = 1; });
    var g = choice(bar, t.group, [["", t.all]].concat(Object.keys(groups).map(function (k) { return [k, groups[k]]; }))), r = choice(bar, t.read, [["", t.all]].concat(Object.keys(read).filter(function (k) { return used[k]; }).map(function (k) { return [k, read[k]]; })));
    var n = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-source-count" }); box.appendChild(n);
    function shown() { return src.filter(function (s) { return (!g.get() || s.group === g.get()) && (!r.get() || s.read_level === r.get()); }); }
    function render() { var ids = shown().map(function (s) { return s.id; }); cards.forEach(function (x) { x.hidden = ids.indexOf(x.getAttribute("data-id")) < 0; }); n.textContent = fill(t.shown, { a: ids.length, b: src.length }); }
    [g, r].forEach(function (s) { s.input.addEventListener("change", render); });
    var info = function () { return meta("source_register", { data_category: "BIBLIOGRAPHIC_METADATA", label: "Source register. Not a truth index.", filter: { group: g.get(), read_level: r.get() } }); }, KEYS = ["id", "group", "type", "authors", "year", "title", "venue", "doi", "url", "read_level", "status", "strength", "version_hash"];
    exportsRow(box, { reset: c.reset, json: c.json, csv: c.csv, note: t.note }, function () { g.set(""); r.set(""); render(); }, function () { exportJson("fs-nvc-sources", info(), shown()); }, function () { exportCsv("fs-nvc-sources", info(), [KEYS].concat(shown().map(function (s) { return KEYS.map(function (k) { return s[k]; }); }))); });
    render();
  }

  /* ---------- self-check and dataset ---------- */
  function seedOf(x) { var v = x.get(); return finite(v) && v >= 0 && v <= 4294967295 && v === Math.floor(v) ? v : null; }
  function methods(box) {
    var t = data(box, "text"), c = data(box, "controls"), ref = data(box, "reference"), f = formatter(box.getAttribute("data-lang"));
    reveal(box);
    var p = el("p", { "class": "nvc-buttons" }), out = el("div", { "class": "stack", "aria-live": "polite", id: "nvc-check-out" });
    button(p, t.check, function () {
      var got = M.reference(), keys = Object.keys(t.parts), bad = keys.filter(function (k) { return !M.close(got[k], ref[k], 1e-9); });
      out.textContent = "";
      out.appendChild(el("p", { "class": "nvc-summary" }, fill(bad.length ? t.some : t.all, { n: keys.length, k: bad.length })));
      out.appendChild(table(t.cap, t.cols, keys.map(function (k) { return [t.parts[k], bad.indexOf(k) < 0 ? t.same : t.different]; })));
    });
    box.appendChild(p); box.appendChild(out); box.appendChild(el("h3", null, t.data));
    var bar = el("div", { "class": "nvc-panels" }), prev = el("div", { "class": "stack", id: "nvc-data-out" }); box.appendChild(bar);
    var kind = choice(bar, t.data, Object.keys(t.kinds).map(function (k) { return [k, t.kinds[k]]; })), seed = number(bar, t.seed, 0, 4294967295, 1), START = { h1: "h1_small", h3: "h3_missing_mnar", h4: "h4_effect" };
    box.appendChild(prev);
    var last;
    function render() {
      var s = seedOf(seed), name = START[kind.get()], pr = M.params(name); prev.textContent = "";
      if (s === null) { last = null; prev.appendChild(el("p", { "class": "nvc-empty" }, t.badseed)); return; }
      last = { name: name, params: pr, seed: s, columns: M.COLUMNS[kind.get()], rows: M.dataset(pr, s) };
      prev.appendChild(el("p", null, fill(t.rows, { n: last.rows.length, k: last.columns.length })));
      prev.appendChild(table(t.preview, last.columns, last.rows.slice(0, 5).map(function (r) { return r.map(function (v) { return v === null ? "NA" : f(v, 2); }); }), true));
    }
    [kind, seed].forEach(function (x) { onChange(x, render); });
    var info = function () { return meta("dataset", { data_schema: "fsri-nvc-data/1", dgp_version: M.DGP_VERSION, scenario: last.name, seed: last.seed, parameters: last.params, columns: last.columns }); };
    function reset() { kind.set("h1"); seed.set(M.SEED); render(); }
    exportsRow(box, c, reset, function () { if (last) exportJson("fs-nvc-dataset-" + last.name, info(), last.rows); }, function () { if (last) exportCsv("fs-nvc-dataset-" + last.name, info(), [last.columns].concat(last.rows)); });
    reset();
  }

  /* ---------- simulation bench ---------- */
  function bench(box) {
    var t = data(box, "text"), c = data(box, "controls"), names = data(box, "names"), stored = data(box, "stored"), f = formatter(box.getAttribute("data-lang"));
    reveal(box);
    var top = el("div", { "class": "nvc-panels" }); box.appendChild(top);
    var family = choice(top, t.family, Object.keys(t.families).map(function (k) { return [k, t.families[k]]; })), scen = choice(top, t.scenario, []), reps = choice(top, t.reps, [["20", "20"], ["100", "100"], ["200", "200"], ["500", "500"], ["1000", "1000"]]), seed = number(top, t.seed, 0, 4294967295, 1);
    var ps = group(box, t.params_h), grid = el("div", { "class": "nvc-panels nvc-tight" }), ctl = {}; ps.appendChild(grid);
    var note = el("p", { "class": "nvc-note" }); box.appendChild(note);
    var bar = el("p", { "class": "nvc-buttons" }), go = button(bar, t.run, run), stop = button(bar, t.stop, function () { halt(true); }, true); box.appendChild(bar);
    var prog = el("progress", { max: 1, value: 0, "aria-label": t.run_h }); box.appendChild(prog);
    var line = el("p", { "class": "nvc-summary", "aria-live": "polite", id: "nvc-bench-line" }), out = el("div", { "class": "stack", id: "nvc-bench-out" }), hist = el("div", { id: "nvc-bench-history" });
    box.appendChild(line); box.appendChild(out); box.appendChild(hist);
    var job = null, last = null, runs = [];
    function build() {
      var p = M.params(scen.get()); grid.textContent = ""; ctl = {};
      Object.keys(p).forEach(function (k) {
        if (k === "family") return;
        if (k === "K") ctl[k] = choice(grid, t.params[k], M.CONTEXTS.map(function (v) { return [String(v), String(v)]; }));
        else if (k === "missing_type") ctl[k] = choice(grid, t.params[k], ["MCAR", "MAR", "MNAR"].filter(function (v) { return v !== "MAR" || p.family === "h1"; }).map(function (v) { return [v, t.mtypes[v]]; }));
        else if (k === "omit_mix") ctl[k] = check(grid, t.params[k]);
        else ctl[k] = number(grid, t.params[k], M.LIMITS[k][0], M.LIMITS[k][1], M.WHOLE[k] ? 1 : "any");
        ctl[k].set(typeof p[k] === "boolean" ? p[k] : String(p[k]));
        onChange(ctl[k], stale);
      });
      note.textContent = p.family === "h4" ? t.m4 : t.m;
    }
    function params() { var p = { family: family.get() }; Object.keys(ctl).forEach(function (k) { var v = ctl[k].get(); p[k] = k === "K" ? +v : v; }); return p; }
    function same(p) { return M.close(p, M.params(scen.get())); }
    function clear(text) { out.textContent = ""; last = null; line.textContent = text; prog.value = 0; }
    function stale() { halt(false); clear(t.stale); }
    function halt(tell) {
      if (!job) return;
      clearTimeout(job.timer); var a = job.rows.length, b = job.reps; job = null; go.disabled = false; stop.disabled = true;
      if (tell) clear(fill(t.stopped, { a: a, b: b }));
    }
    /* Short slices of work between events, so that the page stays responsive and Stop takes effect. */
    function run() {
      if (job) return;
      var p = params(), s = seedOf(seed), bad = M.checkParams(p).map(function (k) { return t.params[k] || k; });
      if (s === null) bad.push(t.seed);
      if (bad.length) { clear(fill(c.invalid, { r: bad.join(", ") })); return; }
      clear(""); go.disabled = true; stop.disabled = false;
      job = { p: p, seed: s, reps: +reps.get(), rows: [], name: scen.get(), timer: 0 };
      var slice = function () {
        var end = Date.now() + 25;
        while (job.rows.length < job.reps && Date.now() < end) job.rows.push(M.replicate(job.p, job.seed, job.rows.length));
        prog.value = job.rows.length / job.reps;
        if (job.rows.length < job.reps) { job.timer = setTimeout(slice, 0); if (job.rows.length % 50 < 5) line.textContent = fill(t.progress, { a: job.rows.length, b: job.reps }); return; }
        var j = job; job = null; go.disabled = false; stop.disabled = true;
        last = { name: j.name, p: j.p, seed: j.seed, reps: j.reps, estimates: j.rows.filter(Boolean).map(function (r) { return r.estimate; }), summary: M.summarize(j.p, j.rows) };
        runs.push(last); if (runs.length > 12) runs.shift(); show();
      };
      job.timer = setTimeout(slice, 0);
    }
    function digits(k) { return /^gain|^brier|^bias/.test(k) ? 4 : /^false/.test(k) ? 1 : 3; }
    function histogram(v, truth) {
      var lo = Math.min.apply(null, v.concat(truth)), hi = Math.max.apply(null, v.concat(truth)); if (hi - lo < 1e-9) { lo -= 0.5; hi += 0.5; }
      var n = 21, w = (hi - lo) / n, bins = []; for (var i = 0; i < n; i++) bins.push(0);
      v.forEach(function (x) { bins[Math.min(n - 1, Math.floor((x - lo) / w))]++; });
      var W = widthOf(out), H = Math.round(Math.max(200, Math.min(270, W * 0.42))), L = 44, R = 12, T = 22, B = 42, o = figure(out, t.chart, t.cdesc, W, H, "nvc-hist"), s = o.s, yt = ticks(0, Math.max.apply(null, bins), 4).filter(function (y) { return y === Math.round(y); }), top = Math.max(yt[yt.length - 1], Math.max.apply(null, bins));
      var X = function (x) { return L + (W - L - R) * (x - lo) / (hi - lo); }, Y = function (y) { return T + (H - T - B) * (1 - y / top); };
      yt.forEach(function (y) { s.appendChild(svg("line", { "class": "grid", x1: L, x2: W - R, y1: Y(y), y2: Y(y) })); s.appendChild(svg("text", { x: L - 6, y: Y(y) + 4, "text-anchor": "end" }, f(y, 0))); });
      bins.forEach(function (b, i) { if (!b) return; var r = svg("rect", { "class": "fX", x: X(lo + i * w) + 1, width: Math.max(1, X(lo + w) - L - 2), y: Y(b), height: Y(0) - Y(b), rx: 2, "data-n": b }); tip(r, f(lo + i * w, 2) + " – " + f(lo + (i + 1) * w, 2) + ": " + b + " " + t.y); s.appendChild(r); });
      s.appendChild(svg("line", { "class": "axis", x1: L, x2: W - R, y1: Y(0), y2: Y(0) }));
      ticks(lo, hi, W < 420 ? 4 : 7).forEach(function (x) { s.appendChild(svg("text", { x: X(x), y: H - B + 16, "text-anchor": "middle" }, f(x, 2))); });
      s.appendChild(svg("text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle" }, t.x));
      s.appendChild(svg("line", { "class": "truth", x1: X(truth), x2: X(truth), y1: T - 6, y2: Y(0) }));
      s.appendChild(svg("text", { x: X(truth) + (X(truth) > W * 0.7 ? -5 : 5), y: T - 8, "text-anchor": X(truth) > W * 0.7 ? "end" : "start" }, t.truth + " " + f(truth, 2)));
    }
    function show() {
      out.textContent = "";
      if (last) {
        var r = last.summary, m = r.measures;
        line.textContent = fill(t.sum, { b: f(last.p.beta, 2), e: f(m.estimate.mean, 3), bias: f(r.bias, 3), r: f.pct(m.rejected.share), n: m.rejected.n, g: f.pct(m.gain_positive.share) });
        var ref = stored[last.name], k = ref && last.seed === M.SEED && M.close(last.p, M.params(last.name)) ? (last.reps === 1000 ? "full" : last.reps === 20 ? "smoke" : null) : null;
        if (k) { var now = [m.estimate.mean, m.estimate.sd, m.rejected.share, m.gain.mean]; out.appendChild(el("p", { "class": "nvc-note", id: "nvc-stored" }, fill(M.close(now, ref[k], 1e-6) ? t.stored_same : t.stored_diff, { n: last.reps }))); }
        histogram(last.estimates, last.p.beta);
        out.appendChild(table(t.caption, t.cols, Object.keys(m).map(function (q) {
          var x = m[q], name = t.measures[q], d = digits(q), part = x.n && x.n < last.reps ? " (" + fill(t.skipped, { a: x.n, n: last.reps }) + ")" : "";
          if (!x.n) return [name, t.undefined, "–", "–"];
          if (x.share !== undefined) return [name + part, f.pct(x.share), fill(t.ci, { a: f.pct(x.interval[0]), b: f.pct(x.interval[1]) }), "–"];
          return [name + part, f(x.mean, d), f(x.q025, d) + " – " + f(x.q975, d), f(x.mcse, d + 1)];
        }), true));
      }
      hist.textContent = "";
      if (runs.length) hist.appendChild(table(t.history, t.hcols, runs.map(function (x) { var m = x.summary.measures; return [names[x.name], M.close(x.p, M.params(x.name)) ? c.no : c.yes, String(x.reps), String(x.seed), f(x.p.beta, 2), f(m.estimate.mean, 3), f.pct(m.rejected.share), f.pct(m.gain_positive.share)]; }), true));
    }
    function pickFamily(name) {
      halt(false); scen.input.textContent = "";
      Object.keys(M.SCENARIOS).filter(function (k) { return k.indexOf(family.get()) === 0; }).forEach(function (k) { scen.input.appendChild(el("option", { value: k }, names[k])); });
      if (name) scen.set(name);
      build(); clear(t.idle);
    }
    family.input.addEventListener("change", function () { pickFamily(); });
    scen.input.addEventListener("change", function () { halt(false); build(); clear(t.idle); });
    [reps, seed].forEach(function (x) { onChange(x, stale); });
    var start = askedPreset(M.SCENARIOS, "h1_null");
    function reset() { halt(false); runs = []; hist.textContent = ""; family.set(start.slice(0, 2)); reps.set("200"); seed.set(M.SEED); pickFamily(start); }
    var info = function () { return meta("simulation_bench", { run_schema: "fsri-nvc-run/1", dgp_version: M.DGP_VERSION, scenario: last.name, settings_changed: !M.close(last.p, M.params(last.name)), parameters: last.p, replications: last.reps, seed: last.seed,
      command: "python -I bench.py --run " + last.name + " --reps " + last.reps + " --seed " + last.seed + (M.close(last.p, M.params(last.name)) ? "" : " (changed parameters: use simulate() in bench.py)") }); };
    exportsRow(box, c, reset, function () { if (last) exportJson("fs-nvc-bench-" + last.name, info(), last.summary); else line.textContent = t.idle; }, function () {
      if (!last) { line.textContent = t.idle; return; }
      var m = last.summary.measures;
      exportCsv("fs-nvc-bench-" + last.name, info(), [["measure", "n", "mean_or_share", "q025_or_interval_low", "q975_or_interval_high", "mcse"]].concat(Object.keys(m).map(function (k) { var x = m[k]; return x.share !== undefined ? [k, x.n, x.share, x.interval[0], x.interval[1], null] : [k, x.n, x.mean, x.q025, x.q975, x.mcse]; })));
    });
    stop.disabled = true; reset(); onWidth(box, show);
  }

  function start() {
    [["moving_map", movingMap], ["capacity", capacity], ["commitment_action", matrix], ["boundary_cases", boundaryLab], ["case_observatory", observatory], ["methods", methods], ["simulation_bench", bench]].forEach(function (p) {
      var box = document.getElementById("nvc-" + p[0]);
      if (box && M) p[1](box);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
