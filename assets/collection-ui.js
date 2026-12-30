/* Ouvrium preview: My collection (demo data) and backdrops (points display only).
   Demo data only, saved in this browser. Points are a display only: nothing is redeemed, bought or charged. */
(function () {
  "use strict";
  const O = window.OUV, D = window.OUV_DATA;
  if (!O) return;
  const T = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + '</span>';
  const esc = O.esc;
  const TIERS = [
    { k: "grey", en: "Floor", fr: "Plancher", c: "#9AA3B5" },
    { k: "blue", en: "Near", fr: "Proche", c: "#3D8BFF" },
    { k: "purple", en: "Hit", fr: "Carte forte", c: "#9B5CFF" },
    { k: "gold", en: "Big hit", fr: "Gros hit", c: "#F2C14E" },
    { k: "prism", en: "Top tier", fr: "Palier top", c: "#F5D0FF" }
  ];
  // An unknown tier is never shown as Floor: it gets no label and no edge.
  const tierOf = (k) => TIERS.find((t) => t.k === k) || { k: "", en: "", fr: "", c: "#5b6478" };
  const GAMES_ORDER = ["Pokémon", "Yu-Gi-Oh!", "One Piece", "Gundam"];
  const gameKey = (g) => (g || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  /* demo cards: a fixed sample from the published pack data, used when the browser has no demo pulls yet */
  function sampleCards() {
    const out = [];
    const packs = (D && D.packs) || [];
    const want = [["grey", 1], ["blue", 1], ["purple", 1], ["gold", 1], ["prism", 1]];
    packs.forEach((p, pi) => {
      want.forEach(([k, n]) => {
        const list = (p.own && p.own[k]) || [];
        for (let i = 0; i < Math.min(n, list.length); i++) {
          const c = list[(i * 7 + pi * 3) % list.length];
          out.push({ name: c[0], set: c[1], game: c[2], value: c[3], id: c[5], tier: k, pack: p.name, pack_fr: p.name_fr, ts: Date.now() - (out.length + 1) * 86400000, status: "kept", sample: true });
        }
      });
    });
    return out;
  }

  function collectionCards() {
    const mine = (O.collection ? O.collection() : []).filter((c) => c && c.name);
    if (mine.length) return { cards: mine, sample: false };
    return { cards: sampleCards(), sample: true };
  }

  /* ---------------- collection page ---------------- */
  function initCollection() {
    const root = document.getElementById("collApp");
    if (!root) return;
    const { cards, sample } = collectionCards();
    const state = { game: "all", tier: "all", set: "all", sort: "newest", sel: 0 };

    const sets = [...new Set(cards.map((c) => c.set).filter(Boolean))].sort();
    root.innerHTML =
      '<div class="coll-head"><div><div class="eyebrow">' + T("Collection", "Collection") + '</div>' +
      '<h1>' + T("My collection", "Ma collection") + '</h1>' +
      '<p class="lead">' + T("Cards you kept, from packs opened on Ouvrium.", "Les cartes que tu as gardées, tirées de paquets ouverts sur Ouvrium.") +
      ' <span class="pill">' + (sample ? T("Example data", "Données d'exemple") : T("Demo data from this browser", "Données démo de ce navigateur")) + '</span></p></div></div>' +
      '<div class="coll-stats" id="collStats"></div>' +
      '<div class="coll-filters" id="collFilters"></div>' +
      '<div class="coll-layout"><div class="coll-main"><div class="coll-bar"><span class="small muted" id="collCount"></span>' +
      '<label class="small">' + T("Sort", "Trier") + ' <select id="collSort">' +
      '<option value="newest" data-en="Newest" data-fr="Plus récentes"></option>' +
      '<option value="tier" data-en="Tier" data-fr="Palier"></option>' +
      '<option value="name" data-en="Name" data-fr="Nom"></option>' +
      '<option value="value" data-en="Listed value" data-fr="Valeur affichée"></option>' +
      '</select></label></div><div class="coll-grid" id="collGrid"></div></div>' +
      '<aside class="coll-detail" id="collDetail" aria-live="polite"></aside></div>' +
      '<p class="small muted" style="margin-top:14px">' + T("Demo only. Nothing is added, traded in or shipped from this page.", "Démo seulement. Rien n'est ajouté, échangé ni expédié depuis cette page.") +
      ' <a href="backdrops.html">' + T("Backdrops", "Toiles de fond") + ' →</a></p>';

    const kept = cards.filter((c) => c.status !== "sold");
    const gamesN = new Set(kept.map((c) => gameKey(c.game))).size;
    document.getElementById("collStats").innerHTML =
      '<div class="coll-stat"><span class="small muted">' + T("Cards", "Cartes") + '</span><b>' + kept.length + '</b><span class="small muted">' + T("in your collection", "dans ta collection") + '</span></div>' +
      '<div class="coll-stat"><span class="small muted">' + T("Games", "Jeux") + '</span><b>' + gamesN + '</b><span class="small muted">' + T("games represented", "jeux représentés") + '</span></div>' +
      '<div class="coll-stat"><span class="small muted">' + T("Top tier cards", "Cartes palier top") + '</span><b>' + kept.filter((c) => c.tier === "prism").length + '</b><span class="small muted">' + T("in your collection", "dans ta collection") + '</span></div>';

    function chip(kind, val, label, dot) {
      const on = state[kind] === val;
      return '<button type="button" class="coll-chip' + (on ? " on" : "") + '" data-kind="' + kind + '" data-val="' + esc(val) + '" aria-pressed="' + on + '">' + (dot ? '<i style="background:' + dot + '"></i>' : "") + label + '</button>';
    }

    function labelOptions() {
      const l = O.lang() === "fr" ? "fr" : "en";
      document.querySelectorAll("#collApp option[data-en]").forEach((o) => { o.textContent = o.dataset[l]; });
    }
    function drawFilters() {
      let h = chip("game", "all", T("All games", "Tous les jeux"));
      const present = [...new Set(cards.map((c) => c.game).filter(Boolean))];
      const games = GAMES_ORDER.filter((g) => present.includes(g)).concat(present.filter((g) => !GAMES_ORDER.includes(g)).sort());
      games.forEach((g) => { h += chip("game", gameKey(g), esc(g), "#8fa3c8"); });
      h += '<span class="coll-sep"></span>';
      TIERS.forEach((t) => { h += chip("tier", t.k, T(t.en, t.fr), t.c); });
      h += '<span class="coll-sep"></span><label class="small">' + T("Set", "Extension") + ' <select id="collSet"><option value="all" data-en="All sets" data-fr="Toutes les extensions"></option>' +
        sets.map((s) => '<option value="' + esc(s) + '"' + (state.set === s ? " selected" : "") + '>' + esc(s) + '</option>').join("") + '</select></label>';
      const f = document.getElementById("collFilters");
      f.innerHTML = h;
      f.querySelectorAll(".coll-chip").forEach((b) => b.onclick = () => { const k = b.dataset.kind; state[k] = state[k] === b.dataset.val && k === "tier" ? "all" : b.dataset.val; state.sel = 0; drawFilters(); drawGrid(); });
      f.querySelector("#collSet").onchange = (e) => { state.set = e.target.value; state.sel = 0; drawGrid(); };
      labelOptions();
      O.applyLang(O.lang(), false);
    }
    function visible() {
      let v = cards.filter((c) => (state.game === "all" || gameKey(c.game) === state.game) && (state.tier === "all" || (c.tier || "grey") === state.tier) && (state.set === "all" || c.set === state.set));
      const order = { prism: 4, gold: 3, purple: 2, blue: 1, grey: 0 };
      if (state.sort === "newest") v = v.slice().sort((a, b) => (b.ts || 0) - (a.ts || 0));
      if (state.sort === "tier") v = v.slice().sort((a, b) => (order[b.tier] || 0) - (order[a.tier] || 0));
      if (state.sort === "name") v = v.slice().sort((a, b) => String(a.name).localeCompare(String(b.name)));
      if (state.sort === "value") v = v.slice().sort((a, b) => (b.value || 0) - (a.value || 0));
      return v;
    }
    function drawGrid() {
      const v = visible();
      document.getElementById("collCount").innerHTML = v.length + " " + T(v.length === 1 ? "card" : "cards", v.length === 1 ? "carte" : "cartes");
      const g = document.getElementById("collGrid");
      if (!v.length) { g.innerHTML = '<p class="muted">' + T("No cards match these filters.", "Aucune carte ne correspond à ces filtres.") + '</p>'; document.getElementById("collDetail").innerHTML = ""; O.applyLang(O.lang(), false); return; }
      if (state.sel >= v.length) state.sel = 0;
      g.innerHTML = v.map((c, i) => {
        const t = tierOf(c.tier);
        return '<button type="button" class="coll-card' + (i === state.sel ? " sel" : "") + window.OUV_GLOW.cls(c.tier) + '" data-i="' + i + '" style="--c:' + t.c + '" aria-pressed="' + (i === state.sel) + '">' +
          (t.k ? '<span class="coll-tier">' + T(t.en, t.fr) + '</span>' : "") + '<span class="coll-art">' + O.cardHTML(c, { noValue: true }) + '</span>' +
          '<span class="coll-name">' + esc((c.name || "").split(" - ")[0]) + '</span><span class="coll-set small muted">' + esc(c.set || "") + '</span></button>';
      }).join("");
      g.querySelectorAll(".coll-card .tmeta").forEach((m) => m.remove());
      g.querySelectorAll(".coll-card").forEach((b) => b.onclick = () => { state.sel = +b.dataset.i; drawGrid(); if (window.innerWidth < 900) document.getElementById("collDetail").scrollIntoView({ behavior: O.reduced ? "auto" : "smooth", block: "start" }); });
      drawDetail(v[state.sel]);
      O.applyLang(O.lang(), false);
    }
    function drawDetail(c) {
      const t = tierOf(c.tier);
      const d = document.getElementById("collDetail");
      d.innerHTML = '<div class="coll-detail-art' + window.OUV_GLOW.cls(c.tier) + '" style="--c:' + t.c + '">' + O.cardHTML(c, { noValue: true }) + '</div>' +
        '<div class="small muted">' + T("In your collection", "Dans ta collection") + (c.status === "sold" ? " · " + T("traded in", "échangée") : "") + '</div>' +
        '<h2>' + esc((c.name || "").split(" - ")[0]) + '</h2>' +
        '<dl class="coll-dl"><dt>' + T("Tier", "Palier") + '</dt><dd style="color:' + t.c + '">' + (t.k ? T(t.en, t.fr) : "—") + '</dd>' +
        '<dt>' + T("Game", "Jeu") + '</dt><dd>' + esc(c.game || "") + '</dd>' +
        '<dt>' + T("Set", "Extension") + '</dt><dd>' + esc(c.set || "") + '</dd>' +
        '<dt>' + T("From pack", "Paquet d'origine") + '</dt><dd>' + esc(O.lang() === "fr" && c.pack_fr ? c.pack_fr : (c.pack || "")) + '</dd>' +
        '<dt>' + T("Listed value", "Valeur affichée") + '</dt><dd>' + (c.value != null ? O.money(c.value, 2) : "—") + (sample ? ' <span class="small muted">' + T("example", "exemple") + '</span>' : "") + '</dd></dl>' +
        (window.OUVDemo && c.proof ? '<a class="btn ghost verify-link" href="' + esc(window.OUVDemo.href(c.proof)) + '">' + T("Verify this pull", "Vérifier ce tirage") + '</a>' : "") +
        '<button type="button" class="btn gold" disabled>' + T("Keep in my collection", "Garder dans ma collection") + '</button>' +
        '<button type="button" class="btn ghost" disabled>' + T("Trade-in for store credit", "Échange contre du crédit en magasin") + '</button>' +
        '<p class="small muted">' + T("Preview: these actions are shown for layout only.", "Aperçu : ces actions sont montrées pour la mise en page seulement.") + '</p>';
      d.querySelectorAll(".coll-detail-art .tmeta").forEach((m) => m.remove());
    }
    const clr = document.getElementById("collClear");
    if (clr) clr.onclick = () => { ["ouv_collection", "ouv_vault", "ouv_credit", "ouv_daily", "ouv_session", "ouv_signup", "ouv_credit_hist", "ouv_cart", "ouv_orders", "ouv_shop_sold", "ouv_lastpay", "ouv_pulls"].forEach((k) => O.LS.del(k)); location.reload(); };
    document.getElementById("collSort").onchange = (e) => { state.sort = e.target.value; drawGrid(); };
    drawFilters(); drawGrid();
    document.addEventListener("ouv:lang", () => { drawFilters(); drawGrid(); labelOptions(); });
  }

  /* ---------------- backdrops page (points display only) ---------------- */
  const BACKDROPS = [
    { id: "tide", en: "Tide", fr: "Marée", price: 400 },
    { id: "harbor", en: "Harbor", fr: "Port", price: 600 },
    { id: "meadow", en: "Meadow", fr: "Prairie", price: 800 },
    { id: "dusk", en: "Dusk", fr: "Crépuscule", price: 1000 },
    { id: "ember", en: "Ember", fr: "Braise", price: 1200 },
    { id: "facet", en: "Facet", fr: "Facette", price: 1500 }
  ];
  function backdropPicture(b, kind) {
    const desk = "assets/backdrops/backdrop_" + b.id + "_desktop_2560x1440.png";
    const mob = "assets/backdrops/backdrop_" + b.id + "_mobile_1080x1920.png";
    if (kind === "mobile") return '<img class="bd-art" src="' + mob + '" alt="" width="1080" height="1920" loading="lazy">';
    return '<picture><source media="(max-width:700px)" srcset="' + mob + '"><img class="bd-art" src="' + desk + '" alt="" width="2560" height="1440" loading="lazy"></picture>';
  }
  function initBackdrops() {
    const root = document.getElementById("bdApp");
    if (!root) return;
    const points = 2400; // demo display value only, matches the Creative Studio example balance
    let preview = O.LS.get("ouv_backdrop_preview", null);
    const sample = collectionCards().cards.slice(0, 8);
    root.innerHTML =
      '<div class="eyebrow">' + T("Collection", "Collection") + '</div><h1>' + T("Backdrops", "Toiles de fond") + '</h1>' +
      '<p class="lead">' + T("Cosmetic backgrounds for your profile and collection. Prices are example values, fixed, with no timers.", "Des fonds décoratifs pour ton profil et ta collection. Les prix sont des valeurs d'exemple, fixes, sans minuteur.") + '</p>' +
      '<div class="bd-points"><img class="bd-points-icon" src="assets/backdrops/points_icon.png" alt="" width="28" height="28"><span class="small muted">' + T("Your points", "Tes points") + '</span><b>' + points.toLocaleString("en-CA") + '</b><span class="pill">' + T("Example balance", "Solde d'exemple") + '</span></div>' +
      '<div class="bd-grid bd-grid-6">' + BACKDROPS.map((b) =>
        '<div class="bd-card" data-id="' + b.id + '">' + backdropPicture(b) + '<b>' + T(b.en, b.fr) + '</b>' +
        '<span class="bd-price"><img src="assets/backdrops/points_icon.png" alt="" width="16" height="16"> ' + b.price.toLocaleString("en-CA") + ' ' + T("points", "points") + '</span>' +
        '<span class="small muted">' + T("Example price", "Prix d'exemple") + '</span>' +
        '<button type="button" class="btn ghost sm" data-preview="' + b.id + '">' + T("Preview", "Aperçu") + '</button>' +
        '<button type="button" class="btn gold sm" disabled title="Preview: no redemption">' + T("Redeem (preview only)", "Échanger (aperçu seulement)") + '</button></div>').join("") +
      '</div>' +
      '<section class="bd-collection" id="bdPreview" aria-live="polite"></section>' +
      '<p class="small muted" style="margin-top:14px">' + T("Preview only: no points are spent and no backdrop is redeemed. Points are never bought, cashed out or transferred, and are never used on packs.", "Aperçu seulement : aucun point n'est dépensé et aucune toile de fond n'est échangée. Les points ne sont jamais achetés, encaissés ni transférés, et ne servent jamais pour les paquets.") + '</p>';
    function drawPreview() {
      const b = BACKDROPS.find((x) => x.id === preview) || BACKDROPS[0];
      const cards = sample.map((c) => {
        const t = tierOf(c.tier);
        return '<div class="bd-coll-card' + window.OUV_GLOW.cls(c.tier) + '" style="--c:' + t.c + '">' + window.OUV_GLOW.label(c.tier) + O.cardHTML(c, { noValue: true }) + '</div>';
      }).join("");
      document.getElementById("bdPreview").innerHTML =
        '<div class="bd-coll-stage">' +
        '<picture><source media="(max-width:700px)" srcset="assets/backdrops/backdrop_' + b.id + '_mobile_1080x1920.png"><img class="bd-coll-bg" src="assets/backdrops/backdrop_' + b.id + '_desktop_2560x1440.png" alt=""></picture>' +
        '<div class="bd-coll-inner"><div class="bd-coll-head"><div><h2>' + T("My collection", "Ma collection") + '</h2><p class="small muted">' + T("Backdrop", "Toile de fond") + ': ' + T(b.en, b.fr) + '</p></div>' +
        '<div class="bd-coll-points"><img src="assets/backdrops/points_icon.png" alt="" width="18" height="18"> ' + points.toLocaleString("en-CA") + ' ' + T("points", "points") + '<span class="small muted"> · ' + T("example balance", "solde d'exemple") + '</span></div></div>' +
        '<div class="bd-coll-grid">' + cards + '</div></div></div>';
      document.querySelectorAll("#bdPreview .tmeta").forEach((m) => m.remove());
      root.querySelectorAll(".bd-card").forEach((c) => c.classList.toggle("on", c.dataset.id === b.id));
      O.applyLang(O.lang(), false);
    }

    function scrollPreviewIntoView() {
      const el = document.getElementById("bdPreview");
      const go = () => el.scrollIntoView({ behavior: "auto", block: "start" });
      go();
      requestAnimationFrame(() => requestAnimationFrame(go));
      const imgs = [...el.querySelectorAll("img")];
      Promise.all(imgs.map((img) => img.complete ? Promise.resolve() : new Promise((res) => { img.addEventListener("load", res, { once: true }); img.addEventListener("error", res, { once: true }); }))).then(() => setTimeout(go, 50));
    }
    root.querySelectorAll("[data-preview]").forEach((btn) => btn.onclick = () => { preview = btn.dataset.preview; O.LS.set("ouv_backdrop_preview", preview); drawPreview(); scrollPreviewIntoView(); });
    drawPreview();
    document.addEventListener("ouv:lang", drawPreview);
  }

  document.addEventListener("DOMContentLoaded", () => { initCollection(); initBackdrops(); });
})();
