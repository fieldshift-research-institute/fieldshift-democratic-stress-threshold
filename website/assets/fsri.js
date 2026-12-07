/* FSRI site script: progressive enhancement only. The site works without JavaScript.
   1. Historical language parameters (?lang=en|sv from the former single-page site) go to the right language page,
      keeping the #anchor. 2. Mobile menu toggle with aria-expanded. 3. Colour theme switch (Auto/Light/Dark).
   No tracking, no network requests. */
(function () {
  "use strict";
  var doc = document.documentElement;
  doc.className += " js";
  try {
    var params = new URLSearchParams(window.location.search);
    var want = params.get("lang");
    var lang = document.body ? document.body.getAttribute("data-lang") : null;
    if ((want === "sv" || want === "en") && lang && want !== lang) {
      var rel = document.body.getAttribute("data-alt-" + want);
      if (rel && /^[A-Za-z0-9_./-]+$/.test(rel)) {
        params.delete("lang");
        var rest = params.toString();
        window.location.replace(rel + (rest ? "?" + rest : "") + window.location.hash);
        return;
      }
    }
  } catch (e) { /* old browsers: the visible language link still works */ }

  // 3. Colour theme switch: Auto (device setting) -> Light -> Dark -> Auto. The choice is kept in
  //    localStorage "fs-theme" (shared with the start page); fsri-theme.js applies it before the first paint.
  document.addEventListener("DOMContentLoaded", function () {
    var tb = document.querySelector(".theme-toggle");
    if (!tb) { return; }
    var order = ["auto", "light", "dark"];
    var icons = { auto: "◐", light: "☀", dark: "☾" };
    function current() {
      var t = doc.getAttribute("data-theme");
      return t === "light" || t === "dark" ? t : "auto";
    }
    function show(t) {
      var name = tb.getAttribute("data-" + t);
      var label = tb.getAttribute("data-label") + ": " + name +
        (t === "auto" ? " (" + tb.getAttribute("data-auto-hint") + ")" : "");
      tb.querySelector(".theme-icon").textContent = icons[t];
      tb.querySelector(".theme-text").textContent = name;
      tb.setAttribute("aria-label", label);
      tb.setAttribute("title", label);
    }
    tb.addEventListener("click", function () {
      var next = order[(order.indexOf(current()) + 1) % order.length];
      if (next === "auto") { doc.removeAttribute("data-theme"); } else { doc.setAttribute("data-theme", next); }
      try {
        if (next === "auto") { window.localStorage.removeItem("fs-theme"); } else { window.localStorage.setItem("fs-theme", next); }
      } catch (e) { /* storage blocked: the choice lasts for this page only */ }
      show(next);
    });
    show(current());
    tb.hidden = false;
  });

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.querySelector(".nav-toggle");
    var nav = document.getElementById("site-nav");
    if (!btn || !nav) { return; }
    btn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
        btn.focus();
      }
    });
  });
})();
