/* FSRI colour theme, applied before the first paint so a chosen theme never flashes the other one.
   The visitor's choice ("light" or "dark") is kept in localStorage under "fs-theme", shared with the start page.
   No choice, or "auto": the page follows the device setting (prefers-color-scheme). No network requests. */
(function () {
  "use strict";
  try {
    var t = window.localStorage.getItem("fs-theme");
    if (t === "light" || t === "dark") { document.documentElement.setAttribute("data-theme", t); }
  } catch (e) { /* storage blocked: follow the device setting */ }
})();
