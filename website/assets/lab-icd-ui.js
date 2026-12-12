/* Economic Security & Transition Capacity: browser interface (FSRI-B45, preview only).
   Synthetic demonstration models from lab-icd-model.js. Nothing is sent or stored; exports are built in the browser.
   Texts and data come from data attributes written by tools/fsri_engine/icd.py. No inline styles (CSP). */
(function () {
  "use strict";
  var M = window.FSRI_ICD_MODEL;
  var SVGNS = "http://www.w3.org/2000/svg";
  var MODULE_KEY = "lab.economic_security_transition_capacity";
  var LABEL = "Synthetic demonstration model. Parameters are illustrative and are not empirical estimates for any person, group or country.";

  function data(box, name) { var v = box.getAttribute("data-" + name); return v ? JSON.parse(v) : null; }
  function finite(x) { return typeof x === "number" && isFinite(x); }
  function fmt(x, lang, d) {
    if (!finite(x)) return "–";
    d = d === undefined ? 3 : d;
    var s = x.toFixed(d);
    if (d > 0 && s.indexOf(".") >= 0) s = s.replace(/0+$/, "").replace(/\.$/, "");
    if (s === "-0" || s === "") s = "0";
    if (lang === "sv") s = s.replace(".", ",");
    return s.replace("-", "−");
  }
  function sek(x) {
    if (!finite(x)) return "–";
    var s = String(Math.round(Math.abs(x))).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return (x < -0.5 ? "−" : "") + s;
  }
  function fill(t, v) { return String(t).replace(/\{(\w+)\}/g, function (m, k) { return v.hasOwnProperty(k) ? String(v[k]) : m; }); }
  function el(tag, attrs, text) {
    var e = document.createElement(tag), k;
    for (k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function svg(tag, attrs, text) {
    var e = document.createElementNS(SVGNS, tag), k;
    for (k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function csvCell(v) {
    if (v === null || v === undefined) return "";
    if (typeof v === "number") return finite(v) ? String(v) : "";
    var s = String(v);
    if (/^[=+\-@\t\r]/.test(s) && !/^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(s)) s = "'" + s;
    if (/[",\r\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
    return s;
  }
  function download(name, text, type) {
    var url = URL.createObjectURL(new Blob([text], { type: type }));
    var a = el("a", { href: url, download: name });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  function meta(simulator, extra) {
    var m = { module_key: MODULE_KEY, simulator: simulator, model_version: M.MODEL_VERSION, label: LABEL,
      data_category: "SYNTHETIC_DEMONSTRATION", empirical_data: false, presentation: "PREVIEW_ONLY",
      not_a_benefit_calculator: true };
    for (var k in (extra || {})) m[k] = extra[k];
    return m;
  }
  function exportCsv(name, m, rows) {
    var head = [["# data_category", m.data_category], ["# label", m.label], ["# model_version", m.model_version],
      ["# simulator", m.simulator], ["# empirical_data", "false"]];
    if (m.rule_set) head.push(["# rule_set", m.rule_set]);
    download(name, head.concat(rows).map(function (r) { return r.map(csvCell).join(","); }).join("\r\n") + "\r\n", "text/csv");
  }

  /* ---------- controls ---------- */
  var uid = 0;
  function slider(parent, text, lo, hi, step, value, lang, digits) {
    var id = "icd-c" + (++uid);
    var p = el("p", { "class": "ws-control" });
    p.appendChild(el("label", { "for": id }, text));
    var input = el("input", { type: "range", id: id, min: lo, max: hi, step: step, value: value });
    var out = el("output", { "for": id, id: id + "-out" });
    var show = function () { out.textContent = digits === "sek" ? sek(+input.value) : fmt(+input.value, lang, digits); };
    input.addEventListener("input", show); show();
    p.appendChild(input); p.appendChild(out); parent.appendChild(p);
    return { input: input, get: function () { return +input.value; }, set: function (v) { input.value = v; show(); } };
  }
  function choice(parent, text, options, value) {
    var id = "icd-c" + (++uid);
    var p = el("p", { "class": "ws-control" });
    p.appendChild(el("label", { "for": id }, text));
    var s = el("select", { id: id });
    options.forEach(function (o) { var op = el("option", { value: o[0] }, o[1]); if (o[0] === value) op.selected = true; s.appendChild(op); });
    p.appendChild(s); parent.appendChild(p);
    return { input: s, get: function () { return s.value; }, set: function (v) { s.value = v; } };
  }
  function buttons(parent, controls, handlers) {
    var p = el("p", { "class": "icd-buttons" });
    [["reset", controls.reset, ""], ["json", controls.export_json, " secondary"], ["csv", controls.export_csv, " secondary"]].forEach(function (b) {
      if (!handlers[b[0]]) return;
      var btn = el("button", { type: "button", "class": "icd-button" + b[2] }, b[1]);
      btn.addEventListener("click", handlers[b[0]]);
      p.appendChild(btn);
    });
    parent.appendChild(p);
    parent.appendChild(el("p", { "class": "meta" }, controls.export_note));
  }
  function table(caption, head, rows) {
    var wrap = el("div", { "class": "table-wrap" }), t = el("table");
    if (caption) t.appendChild(el("caption", null, caption));
    var thead = el("thead"), tr = el("tr");
    head.forEach(function (h) { tr.appendChild(el("th", { scope: "col" }, h)); });
    thead.appendChild(tr); t.appendChild(thead);
    var tb = el("tbody");
    rows.forEach(function (r) {
      var row = el("tr");
      r.forEach(function (c, i) {
        var cell = el(i === 0 ? "th" : "td", i === 0 ? { scope: "row" } : null);
        if (c && typeof c === "object" && c.text !== undefined) { cell.textContent = c.text; if (c.cls) cell.className = c.cls; }
        else cell.textContent = c;
        row.appendChild(cell);
      });
      tb.appendChild(row);
    });
    t.appendChild(tb); wrap.appendChild(t);
    return wrap;
  }
  function legend(items) {
    var ul = el("ul", { "class": "icd-legend" });
    items.forEach(function (it, i) {
      var li = el("li"); li.appendChild(el("span", { "class": "icd-key" + (i ? " k" + (i + 1) : ""), "aria-hidden": "true" }));
      li.appendChild(document.createTextNode(it)); ul.appendChild(li);
    });
    return ul;
  }
  /* Line chart: series = [[y0, y1, ...], ...] on a shared x axis labelled x0 .. x0+n-1. */
  function lineChart(title, desc, series, fmtY, x0) {
    x0 = x0 || 0;
    var W = 640, H = 260, L = 64, R = 12, T = 12, B = 28;
    var all = [].concat.apply([], series).filter(finite);
    var lo = Math.min(0, Math.min.apply(null, all)), hi = Math.max(0, Math.max.apply(null, all));
    if (hi === lo) hi = lo + 1;
    var n = series[0].length;
    var x = function (i) { return L + (W - L - R) * i / Math.max(1, n - 1); };
    var y = function (v) { return T + (H - T - B) * (hi - v) / (hi - lo); };
    var tid = "icd-t" + (++uid), did = "icd-d" + uid;
    var s = svg("svg", { "class": "icd-plot", viewBox: "0 0 " + W + " " + H, role: "img", "aria-labelledby": tid + " " + did });
    s.appendChild(svg("title", { id: tid }, title));
    s.appendChild(svg("desc", { id: did }, desc));
    s.appendChild(svg("rect", { "class": "icd-frame", x: L, y: T, width: W - L - R, height: H - T - B }));
    if (lo < 0) s.appendChild(svg("line", { "class": "icd-zero", x1: L, x2: W - R, y1: y(0), y2: y(0) }));
    [lo, (lo + hi) / 2, hi].forEach(function (v) {
      s.appendChild(svg("text", { "class": "icd-tick", x: L - 6, y: y(v) + 4, "text-anchor": "end" }, fmtY(v)));
    });
    [0, Math.floor((n - 1) / 2), n - 1].forEach(function (i) {
      s.appendChild(svg("text", { "class": "icd-tick", x: x(i), y: H - 8, "text-anchor": "middle" }, String(i + x0)));
    });
    series.forEach(function (ys, k) {
      var d = ys.map(function (v, i) { return (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1); }).join(" ");
      s.appendChild(svg("path", { "class": "icd-s" + (k + 1), d: d }));
    });
    return s;
  }
  function barChart(title, desc, labels, values, lang) {
    var W = 480, H = 220, L = 12, R = 12, T = 16, B = 36;
    var m = Math.max(1e-9, Math.max.apply(null, values.map(Math.abs)));
    var y0 = T + (H - T - B) / 2, half = (H - T - B) / 2, bw = (W - L - R) / values.length;
    var tid = "icd-t" + (++uid), did = "icd-d" + uid;
    var s = svg("svg", { "class": "icd-plot", viewBox: "0 0 " + W + " " + H, role: "img", "aria-labelledby": tid + " " + did });
    s.appendChild(svg("title", { id: tid }, title));
    s.appendChild(svg("desc", { id: did }, desc));
    s.appendChild(svg("line", { "class": "icd-zero", x1: L, x2: W - R, y1: y0, y2: y0 }));
    values.forEach(function (v, i) {
      var h = Math.abs(v) / m * half, x = L + i * bw + bw * 0.2;
      s.appendChild(svg("rect", { "class": "icd-bar-" + (i + 1), x: x, width: bw * 0.6, y: v >= 0 ? y0 - h : y0, height: Math.max(h, 0.5) }));
      s.appendChild(svg("text", { "class": "icd-tick", x: x + bw * 0.3, y: H - 20, "text-anchor": "middle" }, labels[i]));
      s.appendChild(svg("text", { "class": "icd-tick", x: x + bw * 0.3, y: H - 6, "text-anchor": "middle" }, fmt(v, lang, 4)));
    });
    return s;
  }
  function reveal(box) {
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
  }
  function rulesFor(policies, id) { return policies[id]; }
  function otherRules(id) { return id === "SE-UI-2025-10" ? "HYPOTHETICAL-NO-STEP-DOWN" : "SE-UI-2025-10"; }

  /* ---------- Simulator 1: rules and margins ---------- */
  function policySim(box) {
    var t = data(box, "text"), c = data(box, "controls"), policies = data(box, "policies"), lang = box.getAttribute("data-lang");
    var D = M.assign(M.DEFAULT_MARGIN, { horizon: 24 });
    var fs = el("fieldset"); fs.appendChild(el("legend", null, t.rules));
    var rules = choice(fs, t.rules, [["SE-UI-2025-10", t.rules_verified], ["HYPOTHETICAL-NO-STEP-DOWN", t.rules_hypothetical]], "SE-UI-2025-10");
    var months = slider(fs, t.months, 0, 12, 1, D.qualifying_months, lang, 0);
    var consec = slider(fs, t.consecutive, 0, 12, 1, D.consecutive_months, lang, 0);
    var income = slider(fs, t.income, 0, 600000, 6000, D.total_income, lang, "sek");
    var memb = choice(fs, t.membership, [["MEMBER_12", t.member12], ["MEMBER_6", t.member6], ["OTHER", t.other]], D.membership);
    var net = slider(fs, t.net_share, 0.5, 1, 0.05, D.net_share, lang, 2);
    var exp = slider(fs, t.expenses, 0, 40000, 500, D.expenses, lang, "sek");
    var srch = slider(fs, t.search, 0, 5000, 100, D.search_costs, lang, "sek");
    var buf = slider(fs, t.buffer, 0, 200000, 5000, D.buffer, lang, "sek");
    box.appendChild(fs);
    box.appendChild(el("p", { "class": "icd-notice" }, t.warn));
    var out = el("div", { "class": "stack", "aria-live": "polite" });
    box.appendChild(out);
    var last = null;
    function params() {
      return M.assign(D, { qualifying_months: months.get(), consecutive_months: consec.get(), total_income: income.get(),
        membership: memb.get(), net_share: net.get(), expenses: exp.get(), search_costs: srch.get(), buffer: buf.get() });
    }
    function render() {
      var p = params(), id = rules.get(), r = rulesFor(policies, id), o = rulesFor(policies, otherRules(id));
      var a = M.marginPath(r, p), b = M.marginPath(o, p);
      last = { inputs: p, rule_set: id, sources: r.sources, result: a, other_rule_set: otherRules(id), other_result: b };
      out.textContent = "";
      var when = a.buffer_exhausted_month === null ? t.never : fill(t.month_word, { m: a.buffer_exhausted_month });
      out.appendChild(el("p", { "class": "icd-summary" }, a.days === 0 ? t.not_eligible :
        fill(t.summary, { days: a.days, base: sek(a.base), when: when })));
      out.appendChild(lineChart(t.chart_title, t.chart_desc, [a.months.map(function (m) { return m.buffer; }),
        b.months.map(function (m) { return m.buffer; })], sek, 1));
      out.appendChild(legend([t.legend_selected, t.legend_other]));
      var dpm = r.days_per_month;
      var rows = a.months.map(function (m) {
        var paid = a.days ? Math.max(0, Math.min(dpm, a.days - (m.month - 1) * dpm)) : 0;
        var level = paid > 0 && a.base > 0 ? m.gross * dpm * 100 / (a.base * paid) : null;
        return [String(m.month), String(paid), level === null ? "–" : fmt(level, lang, 1), sek(m.gross), sek(m.net), sek(m.margin), sek(m.buffer)];
      });
      out.appendChild(table(t.table_caption, t.cols.split("|"), rows));
    }
    [rules, months, consec, income, memb, net, exp, srch, buf].forEach(function (ctl) { ctl.input.addEventListener("input", render); ctl.input.addEventListener("change", render); });
    buttons(box, c, {
      reset: function () { rules.set("SE-UI-2025-10"); months.set(D.qualifying_months); consec.set(D.consecutive_months); income.set(D.total_income);
        memb.set(D.membership); net.set(D.net_share); exp.set(D.expenses); srch.set(D.search_costs); buf.set(D.buffer); render(); },
      json: function () { download("icd-rules-and-margins.json", JSON.stringify({ meta: meta("rules_and_margins", { rule_set: last.rule_set }), data: last }, null, 1), "application/json"); },
      csv: function () {
        exportCsv("icd-rules-and-margins.csv", meta("rules_and_margins", { rule_set: last.rule_set }),
          [["month", "gross", "net", "margin", "buffer"]].concat(last.result.months.map(function (m) { return [m.month, m.gross, m.net, m.margin, m.buffer]; })));
      }
    });
    render(); reveal(box);
  }

  /* ---------- Simulator 2: transitions ---------- */
  function transitionsSim(box) {
    var t = data(box, "text"), c = data(box, "controls"), policies = data(box, "policies"), lang = box.getAttribute("data-lang");
    var D = M.DEFAULT_PROFILE;
    var fs = el("fieldset"); fs.appendChild(el("legend", null, t.rules));
    var rules = choice(fs, t.rules, [["SE-UI-2025-10", t.rules_verified], ["HYPOTHETICAL-NO-STEP-DOWN", t.rules_hypothetical]], "SE-UI-2025-10");
    var bI = slider(fs, t.beta_I, 0, 2, 0.1, D.beta_I, lang, 1);
    var bC = slider(fs, t.beta_C, 0, 2, 0.1, D.beta_C, lang, 1);
    var buf = slider(fs, t.buffer, 0, 200000, 5000, D.buffer, lang, "sek");
    var shift = slider(fs, t.alt_shift, 0, 2, 0.1, 0, lang, 1);
    box.appendChild(fs);
    var out = el("div", { "class": "stack", "aria-live": "polite" });
    box.appendChild(out);
    var last = null;
    function profile() {
      return M.assign(D, { beta_I: bI.get(), beta_C: bC.get(), buffer: buf.get(), a: M.assign(D.a, { A: D.a.A + shift.get() }) });
    }
    function render() {
      var p = profile(), id = rules.get();
      var rows = M.transitions(rulesFor(policies, id), p, 36), other = M.transitions(rulesFor(policies, otherRules(id)), p, 36);
      last = { inputs: p, rule_set: id, rows: rows };
      out.textContent = "";
      var r12 = rows[12], o12 = other[12];
      out.appendChild(el("p", { "class": "icd-summary" }, fill(t.compare, { u: fmt(r12.U, lang), w: fmt(r12.E + r12.T, lang),
        du: fmt(r12.U - o12.U, lang), dw: fmt(r12.E + r12.T - o12.E - o12.T, lang) })));
      out.appendChild(lineChart(t.chart_title, t.chart_desc, [rows.map(function (r) { return r.U; }), rows.map(function (r) { return r.E + r.T; }),
        rows.map(function (r) { return r.A + r.X; })], function (v) { return fmt(v, lang, 2); }));
      out.appendChild(legend([t.legend_U, t.legend_W, t.legend_O]));
      out.appendChild(table(t.table_caption, t.cols.split("|"), [0, 3, 6, 12, 24, 36].map(function (m) {
        var r = rows[m];
        return [String(m), fmt(r.U, lang), fmt(r.E, lang), fmt(r.T, lang), fmt(r.K, lang), fmt(r.A, lang), fmt(r.X, lang), fmt(r.recurrent, lang)];
      })));
      var s = rows[36].U + rows[36].E + rows[36].T + rows[36].K + rows[36].A + rows[36].X;
      out.appendChild(el("p", { "class": "meta" }, fill(t.mass, { s: fmt(s, lang, 12) })));
    }
    [rules, bI, bC, buf, shift].forEach(function (ctl) { ctl.input.addEventListener("input", render); ctl.input.addEventListener("change", render); });
    buttons(box, c, {
      reset: function () { rules.set("SE-UI-2025-10"); bI.set(D.beta_I); bC.set(D.beta_C); buf.set(D.buffer); shift.set(0); render(); },
      json: function () { download("icd-transitions.json", JSON.stringify({ meta: meta("transitions", { rule_set: last.rule_set }), data: last }, null, 1), "application/json"); },
      csv: function () {
        exportCsv("icd-transitions.csv", meta("transitions", { rule_set: last.rule_set }),
          [["month", "U", "E", "T", "K", "A", "X", "recurrent"]].concat(last.rows.map(function (r) { return [r.t, r.U, r.E, r.T, r.K, r.A, r.X, r.recurrent]; })));
      }
    });
    render(); reveal(box);
  }

  /* ---------- Simulator 3: channels ---------- */
  var PRESETS = [{}, { bC: 0 }, { bI: 0 }, { bI: 0, bC: 0 }, { bC: 0.3 }, { bC: 1.4 }];
  function percentile(sorted, q) { var i = (sorted.length - 1) * q, lo = Math.floor(i), hi = Math.ceil(i); return sorted[lo] + (sorted[hi] - sorted[lo]) * (i - lo); }
  function channelsSim(box) {
    var t = data(box, "text"), c = data(box, "controls"), lang = box.getAttribute("data-lang");
    var D = M.DEFAULT_CHANNELS;
    var fs = el("fieldset"); fs.appendChild(el("legend", null, t.preset));
    var names = t.presets.split("|");
    var preset = choice(fs, t.preset, names.map(function (n, i) { return [String(i), n]; }), "0");
    var ctl = {
      bI: slider(fs, t.bI, -1.5, 1.5, 0.1, D.bI, lang, 2), bC: slider(fs, t.bC, -1.5, 1.5, 0.1, D.bC, lang, 2),
      dI: slider(fs, t.dI, -0.5, 0.5, 0.05, D.dI, lang, 2), dC: slider(fs, t.dC, -0.5, 0.5, 0.05, D.dC, lang, 2),
      I: slider(fs, t.I, 0, 1, 0.05, D.I, lang, 2), C: slider(fs, t.C, 0, 1, 0.05, D.C, lang, 2),
      alpha: slider(fs, t.alpha, -2, 2, 0.1, D.alpha, lang, 2)
    };
    var sd = slider(fs, t.sd, 0, 0.5, 0.05, 0.1, lang, 2);
    box.appendChild(fs);
    var out = el("div", { "class": "stack", "aria-live": "polite" });
    box.appendChild(out);
    var last = null;
    function q() { var o = M.assign(D, {}); for (var k in ctl) o[k] = ctl[k].get(); return o; }
    function render() {
      var p = q(), r = M.channels(p), rem = r.total - r.incentive_marginal - r.capacity_marginal;
      var rng = new M.Rng(2026), totals = [];
      for (var i = 0; i < 500; i++) {
        var z1 = rng.normal(), z2 = rng.normal();
        totals.push(M.channels(M.assign(p, { bI: p.bI + sd.get() * z1, bC: p.bC + sd.get() * z2 })).total);
      }
      totals.sort(function (a, b) { return a - b; });
      var band = { p5: percentile(totals, 0.05), p50: percentile(totals, 0.5), p95: percentile(totals, 0.95) };
      var steps = [-0.4, -0.2, 0, 0.2, 0.4];
      var grid = steps.map(function (di) { return [fmt(di, lang, 1)].concat(steps.map(function (dc) { return fmt(M.channels(M.assign(p, { dI: di, dC: dc })).total, lang, 3); })); });
      last = { inputs: p, result: r, remainder: rem, uncertainty: { sd: sd.get(), seed: 2026, draws: 500, total: band } };
      out.textContent = "";
      out.appendChild(el("p", { "class": "icd-summary" }, fill(t.out_p, { p0: fmt(r.p0, lang), p1: fmt(r.p1, lang), t: fmt(r.total, lang, 4) })));
      out.appendChild(el("p", null, fill(t.out_ch, { i: fmt(r.incentive_marginal, lang, 4), c: fmt(r.capacity_marginal, lang, 4), r: fmt(rem, lang, 4) })));
      out.appendChild(el("p", null, r.divergence ? t.divergence_yes : t.divergence_no));
      out.appendChild(barChart(t.chart_title, t.chart_desc, [t.bar_i, t.bar_c, t.bar_t], [r.incentive_marginal, r.capacity_marginal, r.total], lang));
      out.appendChild(el("p", { "class": "meta" }, fill(t.band, { t5: fmt(band.p5, lang, 4), t50: fmt(band.p50, lang, 4), t95: fmt(band.p95, lang, 4) })));
      out.appendChild(table(t.grid_caption, ["ΔI \\ ΔC"].concat(steps.map(function (s) { return fmt(s, lang, 1); })), grid));
    }
    preset.input.addEventListener("change", function () {
      var pr = M.assign(D, PRESETS[+preset.get()]);
      for (var k in ctl) ctl[k].set(pr[k]);
      render();
    });
    for (var k in ctl) { ctl[k].input.addEventListener("input", render); }
    sd.input.addEventListener("input", render);
    buttons(box, c, {
      reset: function () { preset.set("0"); for (var k in ctl) ctl[k].set(D[k]); sd.set(0.1); render(); },
      json: function () { download("icd-channels.json", JSON.stringify({ meta: meta("incentive_capacity_channels"), data: last }, null, 1), "application/json"); }
    });
    render(); reveal(box);
  }

  /* ---------- Test panel ---------- */
  function close(a, b, tol) {
    if (a === b) return true;
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every(function (x, i) { return close(x, b[i], tol); });
    if (a && b && typeof a === "object" && typeof b === "object") {
      var ka = Object.keys(a).sort(), kb = Object.keys(b).sort();
      return close(ka, kb, tol) && ka.every(function (k) { return close(a[k], b[k], tol); });
    }
    if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= tol * Math.max(1, Math.abs(a), Math.abs(b));
    return false;
  }
  function plain(x) { return JSON.parse(JSON.stringify(x)); }

  function testTasks(policies, ref) {
    var R = policies["SE-UI-2025-10"], H = policies["HYPOTHETICAL-NO-STEP-DOWN"];
    var tasks = [], live = { falsification: null, recovery: [] };
    function add(id, cat, fn) { tasks.push({ id: id, cat: cat, fn: fn }); }
    function exact(expected, actual, inputs) { return { expected: expected, actual: actual, tolerance: 0, ok: close(expected, actual, 0), inputs: inputs }; }

    add("M1-LEVEL-BOUNDARIES", "math", function () {
      return exact([80, 70, 70, 65], [100, 101, 200, 201].map(function (d) { return M.levelPct(R, "MEMBER_12", d); }),
        { rule_set: "SE-UI-2025-10", membership: "MEMBER_12", days: [100, 101, 200, 201] });
    });
    add("M1-DAYS-BOUNDARIES", "math", function () {
      var m = [3, 4, 7, 8, 10, 11];
      var actual = m.map(function (q) { return M.benefitDays(R, q, 132000, q); }).concat([M.benefitDays(R, 4, 60000, 4), M.benefitDays(R, null, 132000, 12)]);
      return exact([0, 100, 100, 200, 200, 300, 66, null], actual, { months: m, income: 132000, alternative_rule: [4, 60000, 4], missing: true });
    });
    add("M1-CAP", "math", function () {
      return exact([10000, 34000, 34000], [120000, 408000, 600000].map(function (i) { return M.monthlyBase(R, i); }), { incomes: [120000, 408000, 600000] });
    });
    add("M1-MONOTONE-AND-BOUND", "math", function () {
      var ok = true, worst = 0;
      ["MEMBER_12", "MEMBER_6", "OTHER"].forEach(function (cl) {
        for (var d = 2; d <= 400; d++) if (M.levelPct(R, cl, d) > M.levelPct(R, cl, d - 1)) ok = false;
      });
      [R, H].forEach(function (rules) {
        var path = M.marginPath(rules, M.assign(M.DEFAULT_MARGIN, { horizon: 24 }));
        path.months.forEach(function (m) { worst = Math.max(worst, m.gross - path.base * 0.8); });
      });
      return { expected: "levels non-increasing; gross <= base * 0.80", actual: { non_increasing: ok, max_excess: worst }, tolerance: 1e-9, ok: ok && worst <= 1e-9, inputs: { days: "1..400" } };
    });
    add("M2-VALID-PROBABILITIES", "math", function () {
      var bad = 0, n = 0;
      [-0.5, 0, 1, 5].forEach(function (bi) {
        for (var d = 0; d < 24; d += 3) [0, 0.5, 1].forEach(function (s) {
          var pr = M.exitProbs(M.assign(M.DEFAULT_PROFILE, { beta_I: bi, beta_C: bi }), d, s, 1 - s), sum = 0;
          pr.forEach(function (x) { sum += x; if (!(x > 0 && x < 1)) bad++; });
          if (!(sum < 1)) bad++;
          n++;
        });
      });
      return { expected: "0 < p_j < 1 and sum < 1 in every case", actual: { cases: n, violations: bad }, tolerance: 0, ok: bad === 0, inputs: { beta: [-0.5, 0, 1, 5] } };
    });
    add("M2-MASS-CONSERVATION", "math", function () {
      var worst = 0, neg = 0;
      [R, H].forEach(function (rules) {
        M.transitions(rules, M.DEFAULT_PROFILE, 36).forEach(function (r) {
          var s = r.U + r.E + r.T + r.K + r.A + r.X;
          worst = Math.max(worst, Math.abs(s - 1));
          ["U", "E", "T", "K", "A", "X"].forEach(function (k) { if (r[k] < -1e-15) neg++; });
        });
      });
      return { expected: "|sum - 1| <= 1e-12, no negative share", actual: { max_deviation: worst, negative: neg }, tolerance: 1e-12, ok: worst <= 1e-12 && neg === 0, inputs: { months: 36 } };
    });
    add("M2-ANALYTIC-BENCHMARK", "math", function () {
      var p = M.assign(M.DEFAULT_PROFILE, { delta: { E: 0, T: 0, K: 0, A: 0, X: 0 }, beta_I: 0, beta_C: 0, sep_E: 0, sep_T: 0, perm_T: 0, end_K: 0, to_E_K: 0, back_A: 0 });
      var pr = M.exitProbs(p, 0, 0, 0), h = pr.reduce(function (a, b) { return a + b; }, 0);
      var rows = M.transitions(R, p, 24), worst = 0;
      rows.forEach(function (r) {
        var S = Math.pow(1 - h, r.t);
        worst = Math.max(worst, Math.abs(r.first_spell_survival - S));
        M.STATES.forEach(function (j, i) { worst = Math.max(worst, Math.abs(r["cif_" + j] - pr[i] / h * (1 - S))); });
      });
      return { expected: "S(t) = (1-h)^t and F_j(t) = p_j/h (1 - S(t))", actual: { max_abs_error: worst }, tolerance: 1e-12, ok: worst <= 1e-12, inputs: { h: h, months: 24 } };
    });
    add("M2-SELECTION", "math", function () {
      var hz = M.selectionHazards([0.25, 0.05], [0.5, 0.5], 12), ok = true;
      for (var i = 1; i < hz.length; i++) if (!(hz[i] < hz[i - 1])) ok = false;
      return { expected: "aggregate hazard strictly decreasing", actual: hz, tolerance: 0, ok: ok, inputs: { hazards: [0.25, 0.05], weights: [0.5, 0.5] } };
    });
    add("M3-CHANNEL-SPLIT", "math", function () {
      var rng = new M.Rng(31), worstLin = 0, worstRem = 0, bound = 1 / (6 * Math.sqrt(3));
      for (var i = 0; i < 200; i++) {
        var q = { alpha: rng.normal(), bI: rng.normal(), bC: rng.normal(), bO: rng.normal(), bM: rng.normal(), I: rng.uniform(), C: rng.uniform(),
          O: rng.normal(), M: rng.normal(), dI: 0.4 * (rng.uniform() - 0.5), dC: 0.4 * (rng.uniform() - 0.5) };
        var r = M.channels(q), deta = q.bI * q.dI + q.bC * q.dC;
        var eta0 = q.alpha + q.bI * q.I + q.bC * q.C + q.bO * q.O + q.bM * q.M;
        worstLin = Math.max(worstLin, Math.abs(r.incentive_linear + r.capacity_linear - deta));
        var rem = Math.abs(r.total - r.incentive_marginal - r.capacity_marginal), lim = 0.5 * bound * deta * deta;
        worstRem = Math.max(worstRem, rem - lim);
        if (!finite(eta0)) worstLin = Infinity;
      }
      return { expected: "linear split exact; |remainder| <= max|Λ''| (Δη)^2 / 2", actual: { linear_error: worstLin, remainder_excess: worstRem }, tolerance: 1e-12,
        ok: worstLin <= 1e-12 && worstRem <= 1e-12, inputs: { draws: 200, seed: 31 } };
    });

    var F = M.falsificationTests(20261212, 40, 800, function () { return M.displacementCheck(R); });
    F.ids.forEach(function (id) {
      add("F-" + id, "fals", function () {
        var r = F.run(id);
        live.falsification = F.results;
        if (r.status === "NOT_APPLICABLE") return { status: "NOT_APPLICABLE", expected: null, actual: null, inputs: {}, reason: r.reason, limitations: r.reason };
        return { expected: r.expected, actual: r.actual, tolerance: "threshold in expected", ok: r.status === "PASS", inputs: r.params, seed: r.seed,
          reps: r.reps, n: r.n, name: r.name };
      });
    });
    M.RECOVERY_SCENARIOS.forEach(function (sc, k) {
      add("PR-" + sc.id, "recovery", function () {
        var row = M.recoveryScenario(7, 100, k, sc);
        live.recovery.push(row);
        var res = { expected: sc.me > 0 ? "attenuation expected (reported, not a pass)" : (sc.n < 2000 ? "information only" : M.ACCEPTANCE),
          actual: { bias: row.bias, rmse: row.rmse, coverage: row.coverage, rejection_rate: row.rejection_rate, converged: row.converged },
          tolerance: "acceptance limits fixed before the run", inputs: sc, seed: row.seed, reps: 100, status: row.status };
        if (row.status === "LIMITATION_SHOWN") res.limitations = "Measurement error in capacity biases its coefficient towards zero.";
        return res;
      });
    });

    var simple = {
      "R-RNG": function () { var g = new M.Rng(12345), h = new M.Rng(99); return [ref.rng_first_five, [0, 1, 2, 3, 4].map(function () { return g.uniform(); }),
        ref.rng_normals, [0, 1, 2, 3].map(function () { return h.normal(); })]; },
      "R-MARGINS": function () { return [ref.margins, { "SE-UI-2025-10": M.marginPath(R, M.DEFAULT_MARGIN), "HYPOTHETICAL-NO-STEP-DOWN": M.marginPath(H, M.DEFAULT_MARGIN) }]; },
      "R-TRANSITIONS": function () {
        var pick = function (rows) { return [0, 3, 6, 12, 24, 36].map(function (t) { return rows[t]; }); };
        return [ref.transitions, { "SE-UI-2025-10": pick(M.transitions(R, M.DEFAULT_PROFILE, 36)), "HYPOTHETICAL-NO-STEP-DOWN": pick(M.transitions(H, M.DEFAULT_PROFILE, 36)) }];
      },
      "R-CHANNELS": function () { return [ref.channels, M.channels(M.DEFAULT_CHANNELS)]; },
      "R-FALSIFICATION": function () { return [ref.falsification, live.falsification]; },
      "R-RECOVERY": function () { return [ref.parameter_recovery, live.recovery]; }
    };
    Object.keys(simple).forEach(function (id) {
      add(id, "repro", function () {
        var pair = simple[id]();
        if (id === "R-RNG") return { expected: [pair[0], pair[2]], actual: [pair[1], pair[3]], tolerance: 1e-9,
          ok: close(pair[0], pair[1], 1e-9) && close(pair[2], pair[3], 1e-9), inputs: { seeds: [12345, 99] } };
        var e = pair[0], a = pair[1] === null ? null : plain(pair[1]);
        if (a === null || (Array.isArray(a) && a.length === 0)) return { status: "NOT_APPLICABLE", expected: "reference_results.json", actual: null, inputs: {},
          limitations: "The live run it compares was not complete." };
        return { expected: "reference_results.json (Python)", actual: close(e, a, 1e-9) ? "reproduced" : "differs", tolerance: 1e-9, ok: close(e, a, 1e-9), inputs: { compared: id } };
      });
    });
    return tasks;
  }

  function testsPanel(box) {
    var t = data(box, "text"), policies = data(box, "policies"), ref = data(box, "reference"), build = data(box, "build");
    var cats = { math: t.cat_math, repro: t.cat_repro, fals: t.cat_fals, recovery: t.cat_recovery };
    var p = el("p", { "class": "icd-buttons" });
    var run = el("button", { type: "button", "class": "icd-button" }, t.run);
    var exp = el("button", { type: "button", "class": "icd-button secondary", disabled: "disabled" }, t.export);
    p.appendChild(run); p.appendChild(exp); box.appendChild(p);
    var status = el("p", { "class": "meta", "aria-live": "polite" }, t.not_run);
    box.appendChild(status);
    var holder = el("div", { "class": "icd-tests" });
    box.appendChild(holder);
    var results = [];
    function show(v) { return v === undefined || v === null ? "–" : (typeof v === "string" ? v : JSON.stringify(v)); }
    function redraw() {
      holder.textContent = "";
      holder.appendChild(table(null, t.cols.split("|"), results.map(function (r) {
        return [r.id, cats[r.category], show(r.expected), show(r.actual), { text: r.status, cls: "icd-status-" + r.status }, String(r.duration_ms)];
      })));
    }
    run.addEventListener("click", function () {
      run.disabled = true; exp.disabled = true; results = [];
      var tasks = testTasks(policies, ref), i = 0, t0 = performance.now();
      function next() {
        if (i >= tasks.length) {
          var pass = results.filter(function (r) { return r.status === "PASS"; }).length, fail = results.filter(function (r) { return r.status === "FAIL" || r.status === "ERROR"; }).length;
          status.textContent = fill(t.done, { pass: pass, fail: fail, other: results.length - pass - fail, ms: Math.round(performance.now() - t0) });
          run.disabled = false; exp.disabled = false; redraw();
          return;
        }
        var task = tasks[i];
        status.textContent = fill(t.running, { i: i + 1, n: tasks.length, id: task.id });
        setTimeout(function () {
          var start = performance.now(), rec = { id: task.id, category: task.cat, model_version: M.MODEL_VERSION, code_digest: build.code_digest,
            timestamp: new Date().toISOString(), environment: navigator.userAgent, error: null, limitations: null };
          try {
            var r = task.fn();
            rec.inputs = r.inputs; rec.seed = r.seed === undefined ? null : r.seed; rec.expected = r.expected; rec.actual = r.actual;
            rec.tolerance = r.tolerance === undefined ? null : r.tolerance; rec.limitations = r.limitations || null;
            rec.status = r.status || (r.ok ? "PASS" : "FAIL");
          } catch (e) {
            rec.status = "ERROR"; rec.error = String(e && e.message || e);
          }
          rec.duration_ms = Math.round(performance.now() - start);
          results.push(rec); i++; redraw(); next();
        }, 0);
      }
      next();
    });
    exp.addEventListener("click", function () {
      download("icd-test-results.json", JSON.stringify({ meta: meta("test_panel", { code_digest: build.code_digest }), results: results }, null, 1), "application/json");
    });
    reveal(box);
  }

  function init() {
    if (!M) return;
    var map = { "icd-policy": policySim, "icd-transitions": transitionsSim, "icd-channels": channelsSim, "icd-tests": testsPanel };
    Object.keys(map).forEach(function (id) { var box = document.getElementById(id); if (box) map[id](box); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
