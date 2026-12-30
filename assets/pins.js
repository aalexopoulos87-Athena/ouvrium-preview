/* Pinned and recently opened packs. Saved only in this browser (localStorage).
   Lists what the visitor chose or opened, nothing about results. */
(function () {
  "use strict";
  const O = window.OUV;
  if (!O) return;
  const PIN = "ouv_pinned_packs", RECENT = "ouv_recent_packs", MAX_RECENT = 5;
  const T = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + "</span>";
  const ids = (k) => { const v = O.LS.get(k, []); return Array.isArray(v) ? v.filter((x) => typeof x === "string") : []; };

  /* pack pages: note the pack when a demo pack is actually opened (the reveal saves its session then) */
  const reveal = document.querySelector("#demoReveal[data-pack], #reveal[data-pack]");
  if (reveal && reveal.dataset.pack !== "custom") {
    const set = O.LS.set.bind(O.LS);
    O.LS.set = (k, v) => {
      set(k, v);
      if (k === "ouv_session") set(RECENT, [reveal.dataset.pack].concat(ids(RECENT).filter((x) => x !== reveal.dataset.pack)).slice(0, MAX_RECENT));
    };
  }

  /* packs page */
  const lineup = document.getElementById("lineup");
  if (!lineup) return;
  const items = new Map(); /* id -> { wrap, grid, button, name } , in the lineup's own order */
  lineup.querySelectorAll("a.pack-tile").forEach((a) => {
    const m = /^pack-([a-z0-9-]+)\.html(?:\?|$)/.exec(a.getAttribute("href") || "");
    if (!m) return;
    const wrap = document.createElement("div");
    wrap.className = "pin-wrap";
    wrap.dataset.pack = m[1];
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn ghost sm pin-btn";
    const grid = a.parentElement;
    grid.insertBefore(wrap, a);
    wrap.append(a, button);
    items.set(m[1], { wrap, grid, button, name: a.querySelector("h3").innerHTML, price: a.querySelector(".price").innerHTML });
  });

  const top = document.createElement("div");
  top.id = "pinArea";
  top.innerHTML =
    '<div id="recentRow" hidden><h3>' + T("Recently opened", "Ouverts récemment") + '</h3><div class="recent-row"></div></div>' +
    '<div id="pinnedRow" hidden><h3>' + T("Pinned", "Épinglés") + '</h3><div class="grid g3"></div></div>';
  lineup.prepend(top);
  const pinnedRow = top.querySelector("#pinnedRow"), pinnedGrid = pinnedRow.querySelector(".grid");
  const recentRow = top.querySelector("#recentRow"), recentList = recentRow.querySelector(".recent-row");

  function draw() {
    const pinned = ids(PIN).filter((id) => items.has(id));
    /* every tile back in its own group, in lineup order; then pinned ones move up, in the order pinned */
    items.forEach((it, id) => {
      it.grid.appendChild(it.wrap);
      const on = pinned.includes(id);
      it.button.setAttribute("aria-pressed", String(on));
      it.button.innerHTML = on ? "★ " + T("Unpin", "Désépingler") : "☆ " + T("Pin to top", "Épingler en haut");
    });
    pinned.forEach((id) => pinnedGrid.appendChild(items.get(id).wrap));
    pinnedRow.hidden = !pinned.length;
    lineup.querySelectorAll(":scope > .grid").forEach((g) => {
      g.hidden = !g.children.length;
      const h = g.previousElementSibling;
      if (h && h.tagName === "H3") h.hidden = !g.children.length;
    });
    const recent = ids(RECENT).filter((id) => items.has(id));
    recentRow.hidden = !recent.length;
    recentList.innerHTML = recent.map((id) => '<a class="recent-chip" data-pack="' + id + '" href="pack-' + id + '.html"><b>' + items.get(id).name + "</b> <span>" + items.get(id).price + "</span></a>").join("") +
      (recent.length ? '<button type="button" class="recent-clear">' + T("Clear", "Effacer") + "</button>" : "");
    const clear = recentList.querySelector(".recent-clear");
    if (clear) clear.onclick = () => { O.LS.del(RECENT); draw(); };
    O.applyLang(O.lang(), false);
  }
  items.forEach((it, id) => {
    it.button.onclick = () => {
      const now = ids(PIN);
      O.LS.set(PIN, now.includes(id) ? now.filter((x) => x !== id) : now.concat(id));
      draw();
      it.button.focus();
    };
  });
  document.addEventListener("DOMContentLoaded", draw);
  if (document.readyState !== "loading") draw();
  window.addEventListener("pageshow", draw);
})();
