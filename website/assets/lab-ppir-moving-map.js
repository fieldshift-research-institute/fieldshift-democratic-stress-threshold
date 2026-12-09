/* Moving Map Explorer, browser simulator (FSRI-B39, preview only, experimental presentation model).
   Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
   real-world political actors. Port of lab/political-power-institutional-resilience/moving-map/model.py;
   website/tests/test_ppir_hub.py checks it against moving-map/reference_results.json.
   Rules: eight separate layers that are never combined; MISSING and UNKNOWN are never turned into 0; a difference
   exists only when both cells are numbers; occasions after the reference date are PLANNED, never observed. */
(function () {
  "use strict";

  var VERSION = "0.1.0";
  var LAYERS = ["formal_institutional_power", "electoral_mandate", "communicated_political_position",
                "coalition_negotiation_capacity", "realized_policy_influence", "perceived_political_power",
                "institutional_resilience", "evidence_confidence"];
  var OCCASIONS = ["pre_election", "certified_result", "government_formation", "government_vote", "day_30", "day_90", "day_180"];
  var ACTORS = ["actor_1", "actor_2", "actor_3", "actor_4"];
  var TOKENS = ["MISSING", "UNKNOWN"];
  var REFERENCE_DATE = "2026-12-09";
  var CASES = {
    "C2026": { anchor: ["government_vote", "2026-11-30"], verified: { government_vote: "2026-11-30" } },
    "PROVISIONAL-IL-POWER-2026": { anchor: null, verified: {} }
  };
  var OFFSETS = { day_30: 30, day_90: 90, day_180: 180 };

  function r12(x) { return Math.round(x * 1e12) / 1e12; }
  function isNumber(c) { return c !== null && typeof c === "object" && typeof c.value === "number"; }

  function addDays(iso, n) {
    var p = iso.split("-").map(Number), d = new Date(Date.UTC(p[0], p[1] - 1, p[2] + n));
    return d.toISOString().slice(0, 10);
  }

  function schedule(caseId, referenceDate) {
    if (!CASES.hasOwnProperty(caseId)) throw new Error("unknown case " + caseId);
    var c = CASES[caseId], ref = referenceDate || REFERENCE_DATE;
    return OCCASIONS.map(function (occ) {
      var date = null, status = "DATE_UNKNOWN";
      if (c.verified.hasOwnProperty(occ)) { date = c.verified[occ]; status = "VERIFIED_DATE"; }
      else if (c.anchor && OFFSETS.hasOwnProperty(occ)) { date = addDays(c.anchor[1], OFFSETS[occ]); status = date > ref ? "PLANNED" : "DUE_NOT_CODED"; }
      return { occasion: occ, date: date, status: status, observed_values: null };
    });
  }

  function checkCell(cell) {
    if (TOKENS.indexOf(cell) >= 0) return cell;
    if (!isNumber(cell)) throw new Error("cell must be MISSING, UNKNOWN or {value, half_width}");
    var v = cell.value, h = cell.half_width;
    if (!isFinite(v) || v < 0 || v > 1) throw new Error("value outside [0, 1]");
    if (typeof h !== "number" || !isFinite(h) || h < 0 || h > 0.5) throw new Error("half_width outside [0, 0.5]");
    return cell;
  }

  function value(li, ai, oi) {
    var base = 0.25 + 0.12 * ai + 0.03 * li;
    var wave = 0.12 * Math.sin(0.9 * oi + 0.7 * ai + 0.4 * li);
    return Math.min(1.0, Math.max(0.0, base + wave));
  }

  function scenario() {
    var out = {};
    LAYERS.forEach(function (layer, li) {
      out[layer] = {};
      ACTORS.forEach(function (actor, ai) {
        out[layer][actor] = OCCASIONS.map(function (_o, oi) {
          if ((li + ai + oi) % 11 === 5) return "MISSING";
          if ((li * 3 + ai + oi) % 13 === 7) return "UNKNOWN";
          return { value: r12(value(li, ai, oi)), half_width: r12(0.04 + 0.02 * ((li + oi) % 3)) };
        });
      });
    });
    return out;
  }

  function validate(sc) {
    var keys = Object.keys(sc).sort().join("|");
    if (keys !== LAYERS.slice().sort().join("|")) throw new Error("a scenario must have exactly the eight layers");
    LAYERS.forEach(function (layer) {
      Object.keys(sc[layer]).forEach(function (actor) {
        var cells = sc[layer][actor];
        if (cells.length !== OCCASIONS.length) throw new Error(layer + "/" + actor + ": one cell per occasion");
        cells.forEach(checkCell);
      });
    });
    return true;
  }

  function difference(sc, layer, actor, occA, occB) {
    if (LAYERS.indexOf(layer) < 0) throw new Error("unknown layer " + layer);
    var a = sc[layer][actor][OCCASIONS.indexOf(occA)], b = sc[layer][actor][OCCASIONS.indexOf(occB)];
    if (!(isNumber(a) && isNumber(b))) return "UNKNOWN";
    return { value: r12(b.value - a.value), half_width: r12(a.half_width + b.half_width) };
  }

  function coverage(sc, layer) {
    var counts = { number: 0, MISSING: 0, UNKNOWN: 0 };
    Object.keys(sc[layer]).forEach(function (actor) { sc[layer][actor].forEach(function (c) { counts[isNumber(c) ? "number" : c]++; }); });
    return counts;
  }

  var model = { VERSION: VERSION, LAYERS: LAYERS, OCCASIONS: OCCASIONS, ACTORS: ACTORS, REFERENCE_DATE: REFERENCE_DATE,
                schedule: schedule, checkCell: checkCell, scenario: scenario, validate: validate, difference: difference,
                coverage: coverage, isNumber: isNumber };
  if (typeof module !== "undefined" && module.exports) { module.exports = model; return; }
  if (typeof document === "undefined") return;

  var STYLES = ["mm-line-1", "mm-line-2", "mm-line-3", "mm-line-4"];

  function init() {
    var U = window.FSRIPPIR, box = document.getElementById("mm-tool");
    if (!U || !box) return;
    box.hidden = false;
    var nojs = box.parentNode.querySelector(".ws-nojs");
    if (nojs) nojs.hidden = true;
    var T = U.texts(box), lang = U.lang(), reset = U.defaults(box), sc = scenario();
    validate(sc);
    var actorNames = {};
    box.querySelectorAll("input[data-actor]").forEach(function (n) { actorNames[n.getAttribute("data-actor")] = n.parentNode.textContent.trim(); });
    function cellText(c) { return isNumber(c) ? U.fmt(c.value, lang, 2) + " ± " + U.fmt(c.half_width, lang, 2) : (c === "MISSING" ? T.missing : T.unknown); }
    function selected() { return ACTORS.filter(function (a) { var n = box.querySelector('input[data-actor="' + a + '"]'); return n && n.checked; }); }

    function draw() {
      var layer = document.getElementById("mm-layer").value, caseId = document.getElementById("mm-case").value;
      var occA = document.getElementById("mm-occ-a").value, occB = document.getElementById("mm-occ-b").value;
      var actors = selected(), svg = document.getElementById("mm-plot");
      U.clear(svg, true);
      var fr = U.frame(svg, { x0: 0, x1: OCCASIONS.length - 1, y0: 0, y1: 1, H: 280, lang: lang, B: 36 });
      actors.forEach(function (a) {
        var ai = ACTORS.indexOf(a), cells = sc[layer][a], cls = STYLES[ai];
        U.line(svg, cells.map(function (c, oi) { return [oi, isNumber(c) ? c.value : NaN]; }), fr, cls);
        cells.forEach(function (c, oi) {
          var x = fr.X(oi);
          if (isNumber(c)) {
            U.svg("line", { x1: x, x2: x, y1: fr.Y(Math.min(1, c.value + c.half_width)), y2: fr.Y(Math.max(0, c.value - c.half_width)), "class": cls + " mm-bar" }, svg);
            U.svg("circle", { cx: x, cy: fr.Y(c.value), r: 3, "class": cls + " mm-dot" }, svg);
          } else {
            var mark = U.svg("text", { x: x, y: fr.top + 14 + 13 * ai, "text-anchor": "middle", "class": "ws-label mm-token" }, svg);
            mark.textContent = c === "MISSING" ? "×" : "?";
          }
        });
      });
      var cov = coverage(sc, layer);
      U.out("mm-coverage", U.fill(T.coverage, { layer: U.optionText("mm-layer", layer), n: cov.number, m: cov.MISSING, u: cov.UNKNOWN }));
      var ul = document.getElementById("mm-diff");
      U.clear(ul);
      actors.forEach(function (a) {
        var d = difference(sc, layer, a, occA, occB);
        U.html("li", d === "UNKNOWN" ? U.fill(T.diff_unknown, { actor: actorNames[a] }) :
          U.fill(T.diff, { actor: actorNames[a], d: U.fmt(d.value, lang, 3), h: U.fmt(d.half_width, lang, 3) }), ul);
      });
      var thead = document.querySelector("#mm-table thead"), tbody = document.querySelector("#mm-table tbody");
      U.clear(thead); U.clear(tbody);
      var hr = U.html("tr", null, thead);
      U.html("th", T.actor, hr, { scope: "col" });
      OCCASIONS.forEach(function (o) { U.html("th", U.optionText("mm-occ-a", o), hr, { scope: "col" }); });
      actors.forEach(function (a) {
        var tr = U.html("tr", null, tbody);
        U.html("th", actorNames[a], tr, { scope: "row" });
        sc[layer][a].forEach(function (c) { U.html("td", cellText(c), tr, isNumber(c) ? {} : { "class": "mm-token-cell" }); });
      });
      var sb = document.querySelector("#mm-schedule tbody");
      U.clear(sb);
      schedule(caseId).forEach(function (o) {
        var tr = U.html("tr", null, sb);
        U.html("th", U.optionText("mm-occ-a", o.occasion), tr, { scope: "row" });
        U.html("td", o.date || T.unknown, tr);
        U.html("td", (T.schedule_states || {})[o.status] || o.status, tr);
      });
    }

    function exportMeta() {
      return U.meta("moving_map_explorer", VERSION, { presentation_model: "EXPERIMENTAL", case_template: document.getElementById("mm-case").value,
                                                     layer: document.getElementById("mm-layer").value, reference_date: REFERENCE_DATE });
    }
    box.querySelectorAll("input, select").forEach(function (n) { n.addEventListener("input", draw); n.addEventListener("change", draw); });
    document.getElementById("mm-reset").addEventListener("click", function () { reset(); draw(); });
    document.getElementById("mm-export-json").addEventListener("click", function () {
      var caseId = document.getElementById("mm-case").value;
      U.download("ppir-moving-map.json", "application/json", JSON.stringify({ meta: exportMeta(), layers: LAYERS, occasions: OCCASIONS,
        actors: ACTORS, schedule: schedule(caseId), cells: sc }, null, 1));
    });
    document.getElementById("mm-export-csv").addEventListener("click", function () {
      var rows = [["layer", "actor", "occasion", "value", "half_width", "token"]];
      LAYERS.forEach(function (layer) { ACTORS.forEach(function (a) { sc[layer][a].forEach(function (c, oi) {
        rows.push([layer, a, OCCASIONS[oi], isNumber(c) ? c.value : "", isNumber(c) ? c.half_width : "", isNumber(c) ? "" : c]);
      }); }); });
      U.download("ppir-moving-map.csv", "text/csv", U.csvWithMeta(exportMeta(), rows));
    });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
