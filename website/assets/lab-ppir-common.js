/* Political Power, Institutional Resilience & Conflict Dynamics: shared browser helpers (FSRI-B39, preview only).
   Synthetic demonstration models. Nothing is sent or stored; exports are built in the browser.
   This file is loaded first on the simulator pages. It offers a "module" object so that the next script, an
   existing and unchanged FSRI-B31 tool (lab-power-index.js or lab-conflict-feedback.js), hands over its model
   object; takeModel() then removes the shim again. */
(function () {
  "use strict";

  var LABEL = "Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.";
  var DATA_CATEGORY = "SYNTHETIC_DEMONSTRATION";
  var MODULE_KEY = "lab.political_power_institutional_resilience";

  function finite(x) { return typeof x === "number" && isFinite(x); }

  /* Number for display: "–" for anything that is not a finite number, decimal comma and true minus in Swedish. */
  function fmt(x, lang, digits) {
    if (!finite(x)) return "–";
    var d = digits === undefined ? 3 : digits;
    var s = (Math.round(x * Math.pow(10, d)) / Math.pow(10, d)).toFixed(d);
    if (s.indexOf(".") >= 0) s = s.replace(/0+$/, "").replace(/\.$/, "");
    if (/^-0$/.test(s) || s === "") s = "0";
    if (lang === "sv") s = s.replace(".", ",");
    return s.replace("-", "−");
  }

  function fill(template, values) {
    return String(template).replace(/\{(\w+)\}/g, function (m, k) { return values.hasOwnProperty(k) ? String(values[k]) : m; });
  }

  /* CSV with a guard against formula injection: a text cell that is not a plain number and starts with
     = + - @ tab or carriage return gets a leading apostrophe. */
  function csvCell(v) {
    if (v === null || v === undefined) return "";
    if (typeof v === "number") return finite(v) ? String(v) : "";
    var s = String(v);
    if (/^[=+\-@\t\r]/.test(s) && !/^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(s)) s = "'" + s;
    if (/[",\r\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function csv(rows) { return rows.map(function (r) { return r.map(csvCell).join(","); }).join("\r\n") + "\r\n"; }

  function meta(simulator, version, extra) {
    var m = { module_key: MODULE_KEY, simulator: simulator, model_version: version, label: LABEL,
              data_category: DATA_CATEGORY, empirical_data: false, presentation: "PREVIEW_ONLY" };
    for (var k in (extra || {})) m[k] = extra[k];
    return m;
  }

  /* The CSV export starts with the same metadata as comment-like rows, so a spreadsheet never loses the label. */
  function csvWithMeta(m, rows) {
    var head = [["# data_category", m.data_category], ["# label", m.label], ["# model_version", m.model_version],
                ["# simulator", m.simulator], ["# empirical_data", String(m.empirical_data)]];
    if (m.seat_source) head.push(["# seat_source", m.seat_source]);
    if (m.position_source) head.push(["# position_source", m.position_source]);
    return csv(head.concat(rows));
  }

  var api = { LABEL: LABEL, DATA_CATEGORY: DATA_CATEGORY, MODULE_KEY: MODULE_KEY, finite: finite, fmt: fmt,
              fill: fill, csvCell: csvCell, csv: csv, csvWithMeta: csvWithMeta, meta: meta };

  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }
  if (typeof document === "undefined") return;

  var SVG = "http://www.w3.org/2000/svg";
  api.svg = function (name, attrs, parent) {
    var n = document.createElementNS(SVG, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  };
  api.html = function (name, text, parent, attrs) {
    var n = document.createElement(name);
    if (text !== undefined && text !== null) n.textContent = text;
    for (var k in (attrs || {})) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  };
  api.clear = function (node, keepTitle) {
    Array.prototype.slice.call(node.childNodes).forEach(function (c) {
      if (!(keepTitle && c.nodeName.toLowerCase() === "title")) node.removeChild(c);
    });
  };
  api.lang = function () { return document.documentElement.getAttribute("lang") === "sv" || document.body.getAttribute("data-lang") === "sv" ? "sv" : "en"; };
  api.texts = function (box) { try { return JSON.parse(box.getAttribute("data-text")) || {}; } catch (e) { return {}; } };
  api.num = function (id) { var n = document.getElementById(id); var v = n ? parseFloat(n.value) : NaN; return v; };
  api.out = function (id, text) { var n = document.getElementById(id); if (n) n.textContent = text; };
  api.optionText = function (selectId, value) {
    var s = document.getElementById(selectId);
    for (var i = 0; s && i < s.options.length; i++) if (s.options[i].value === value) return s.options[i].textContent;
    return value;
  };
  api.download = function (name, mime, text) {
    var url = URL.createObjectURL(new Blob([text], { type: mime }));
    var a = document.createElement("a");
    a.href = url; a.download = name; a.hidden = true;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  };
  /* Store the defaults of every control in a box so the reset button can restore them. */
  api.defaults = function (box) {
    var saved = [];
    box.querySelectorAll("input, select").forEach(function (n) {
      saved.push([n, n.type === "checkbox" ? n.defaultChecked : (n.tagName === "SELECT" ? n.querySelector("option[selected]") ? n.querySelector("option[selected]").value : n.options[0].value : n.defaultValue)]);
    });
    return function () { saved.forEach(function (p) { if (p[0].type === "checkbox") p[0].checked = p[1]; else p[0].value = p[1]; }); };
  };
  /* Axes frame for a plot: returns X(x) and Y(y) mapping functions. */
  api.frame = function (svgNode, opts) {
    var W = opts.W || 480, H = opts.H || 260, L = opts.L || 42, R = opts.R || 12, top = opts.top || 12, B = opts.B || 28;
    var x0 = opts.x0, x1 = opts.x1, y0 = opts.y0, y1 = opts.y1, lang = opts.lang;
    function X(x) { return L + (x - x0) / ((x1 - x0) || 1) * (W - L - R); }
    function Y(y) { return top + (1 - (y - y0) / ((y1 - y0) || 1)) * (H - top - B); }
    api.svg("rect", { x: L, y: top, width: W - L - R, height: H - top - B, "class": "ws-frame" }, svgNode);
    [y0, (y0 + y1) / 2, y1].forEach(function (v) {
      var t = api.svg("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end", "class": "ws-label" }, svgNode);
      t.textContent = fmt(v, lang, 2);
    });
    [x0, x1].forEach(function (v) {
      var t = api.svg("text", { x: X(v), y: H - 8, "text-anchor": "middle", "class": "ws-label" }, svgNode);
      t.textContent = fmt(v, lang, 2);
    });
    return { X: X, Y: Y, W: W, H: H, L: L, R: R, top: top, B: B };
  };
  /* Polyline through the finite points only; a non-finite point breaks the line (never drawn as zero). */
  api.line = function (svgNode, pts, f, cls) {
    var d = "", pen = false;
    pts.forEach(function (p) {
      if (!finite(p[1])) { pen = false; return; }
      d += (pen ? "L" : "M") + f.X(p[0]).toFixed(1) + " " + f.Y(p[1]).toFixed(1) + " ";
      pen = true;
    });
    if (d) api.svg("path", { d: d.trim(), "class": cls }, svgNode);
  };
  /* Shim for the existing tool scripts (see the comment at the top). */
  if (document.getElementById("mp-tool") || document.getElementById("cs-tool")) window.module = { exports: {} };
  api.takeModel = function () {
    var m = window.module && window.module.exports;
    try { delete window.module; } catch (e) { window.module = undefined; }
    return m && (m.indices || m.spectrum) ? m : null;
  };
  window.FSRIPPIR = api;
})();
