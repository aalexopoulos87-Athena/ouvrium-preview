/* Daily home spotlight. Showcase only: every live pack stays available every day. */
(function (root) {
  "use strict";
  var ORDER = ["yugioh", "onepiece", "pokemon", "gundam"];
  var DEFAULT = ORDER[0];
  var DAY = 86400000;
  var ANCHOR = Date.UTC(2026, 11, 31);
  var formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Toronto", year: "numeric", month: "2-digit", day: "2-digit"
  });

  function brandForDate(date) {
    var parts = {};
    formatter.formatToParts(date).forEach(function (p) { parts[p.type] = p.value; });
    // Compare calendar dates, not elapsed local hours, so DST does not shift the rotation.
    var day = Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day));
    var offset = Math.round((day - ANCHOR) / DAY);
    return ORDER[((offset % ORDER.length) + ORDER.length) % ORDER.length];
  }

  function brandForPage(date, search) {
    var query = new URLSearchParams(search || "");
    var requested = query.get("spotlight");
    if (requested) {
      var key = requested.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
      if (ORDER.indexOf(key) !== -1) return key;
    }
    return brandForDate(date);
  }

  var api = { order: ORDER, defaultBrand: DEFAULT, brandForDate: brandForDate, brandForPage: brandForPage };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (!root.document) return;
  root.OUV_SPOTLIGHT = api;

  function render() {
    var panels = root.document.querySelectorAll("#spotlight [data-spotlight]");
    if (!panels.length) return;
    var brand;
    try {
      brand = brandForPage(new Date(), root.location.search);
    } catch (e) {
      brand = DEFAULT;
    }
    var found = false;
    panels.forEach(function (p) { if (p.getAttribute("data-spotlight") === brand) found = true; });
    if (!found) brand = DEFAULT;
    panels.forEach(function (p) {
      var active = p.getAttribute("data-spotlight") === brand;
      p.hidden = !active;
      if (active) {
        var img = p.querySelector(".sp-char");
        if (img) img.loading = "eager";
      }
    });
  }
  render();
  root.addEventListener("pageshow", render);
  root.addEventListener("popstate", render);
  root.document.addEventListener("visibilitychange", function () {
    if (!root.document.hidden) render();
  });
})(typeof window !== "undefined" ? window : globalThis);
