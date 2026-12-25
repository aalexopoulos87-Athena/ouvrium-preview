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
  const tierOf = (k) => TIERS.find((t) => t.k === k) || TIERS[0];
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
        return '<button type="button" class="coll-card' + (i === state.sel ? " sel" : "") + '" data-i="' + i + '" style="--c:' + t.c + '" aria-pressed="' + (i === state.sel) + '">' +
          '<span class="coll-tier">' + T(t.en, t.fr) + '</span><span class="coll-art">' + O.cardHTML(c, { noValue: true }) + '</span>' +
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
      d.innerHTML = '<div class="coll-detail-art" style="--c:' + t.c + '">' + O.cardHTML(c, { noValue: true }) + '</div>' +
        '<div class="small muted">' + T("In your collection", "Dans ta collection") + (c.status === "sold" ? " · " + T("traded in", "échangée") : "") + '</div>' +
        '<h2>' + esc((c.name || "").split(" - ")[0]) + '</h2>' +
        '<dl class="coll-dl"><dt>' + T("Tier", "Palier") + '</dt><dd style="color:' + t.c + '">' + T(t.en, t.fr) + '</dd>' +
        '<dt>' + T("Game", "Jeu") + '</dt><dd>' + esc(c.game || "") + '</dd>' +
        '<dt>' + T("Set", "Extension") + '</dt><dd>' + esc(c.set || "") + '</dd>' +
        '<dt>' + T("From pack", "Paquet d'origine") + '</dt><dd>' + esc(O.lang() === "fr" && c.pack_fr ? c.pack_fr : (c.pack || "")) + '</dd>' +
        '<dt>' + T("Listed value", "Valeur affichée") + '</dt><dd>' + (c.value != null ? O.money(c.value, 2) : "—") + (sample ? ' <span class="small muted">' + T("example", "exemple") + '</span>' : "") + '</dd></dl>' +
        '<button type="button" class="btn gold" disabled>' + T("Keep in my collection", "Garder dans ma collection") + '</button>' +
        '<button type="button" class="btn ghost" disabled>' + T("Trade-in for store credit", "Échange contre du crédit en magasin") + '</button>' +
        '<p class="small muted">' + T("Preview: these actions are shown for layout only.", "Aperçu : ces actions sont montrées pour la mise en page seulement.") + '</p>';
      d.querySelectorAll(".coll-detail-art .tmeta").forEach((m) => m.remove());
    }
    const clr = document.getElementById("collClear");
    if (clr) clr.onclick = () => { ["ouv_collection", "ouv_vault", "ouv_credit", "ouv_daily", "ouv_session", "ouv_signup", "ouv_credit_hist", "ouv_cart", "ouv_orders", "ouv_shop_sold", "ouv_lastpay"].forEach((k) => O.LS.del(k)); location.reload(); };
    document.getElementById("collSort").onchange = (e) => { state.sort = e.target.value; drawGrid(); };
    drawFilters(); drawGrid();
    document.addEventListener("ouv:lang", () => { drawFilters(); drawGrid(); labelOptions(); });
  }

  /* ---------------- backdrops page (points display only) ---------------- */
  const BACKDROPS = [
    { id: "backdrop_brand_blue", en: "Brand blue", fr: "Bleu de la marque", price: 100, a: "#1d3f8f", b: "#070d22", shape: "ring" },
    { id: "backdrop_brand_night", en: "Night", fr: "Nuit", price: 150, a: "#3a2a6b", b: "#06050f", shape: "spark" },
    { id: "backdrop_brand_gold", en: "Gold frame", fr: "Cadre doré", price: 250, a: "#8a6a1f", b: "#120d04", shape: "diamond" }
  ];
  function shapeSvg(kind, col) {
    if (kind === "ring") return '<circle cx="50" cy="50" r="26" fill="none" stroke="' + col + '" stroke-width="3"/><circle cx="50" cy="50" r="12" fill="none" stroke="' + col + '" stroke-width="2"/>';
    if (kind === "diamond") return '<path d="M50 18 L78 50 L50 82 L22 50 Z" fill="none" stroke="' + col + '" stroke-width="3"/>';
    return '<path d="M50 16 L57 42 L84 50 L57 58 L50 84 L43 58 L16 50 L43 42 Z" fill="none" stroke="' + col + '" stroke-width="3"/>';
  }
  function backdropArt(b) {
    return '<svg viewBox="0 0 100 140" class="bd-art" aria-hidden="true"><defs><radialGradient id="g-' + b.id + '" cx="50%" cy="35%" r="75%"><stop offset="0" stop-color="' + b.a + '"/><stop offset="1" stop-color="' + b.b + '"/></radialGradient></defs>' +
      '<rect width="100" height="140" rx="8" fill="url(#g-' + b.id + ')"/>' + shapeSvg(b.shape, "rgba(255,255,255,.55)") + '</svg>';
  }
  function initBackdrops() {
    const root = document.getElementById("bdApp");
    if (!root) return;
    const points = 320; // demo display value only
    let preview = O.LS.get("ouv_backdrop_preview", null);
    root.innerHTML =
      '<div class="eyebrow">' + T("Collection", "Collection") + '</div><h1>' + T("Backdrops", "Toiles de fond") + '</h1>' +
      '<p class="lead">' + T("Cosmetic backgrounds for your profile and collection. Points are earned only by the daily login and the 7-day streak.", "Des fonds décoratifs pour ton profil et ta collection. Les points s'obtiennent seulement par la connexion quotidienne et la série de 7 jours.") + '</p>' +
      '<div class="bd-points"><span class="small muted">' + T("Points", "Points") + '</span><b>' + points + '</b><span class="pill">' + T("Demo display only", "Affichage démo seulement") + '</span></div>' +
      '<div class="bd-layout"><div class="bd-grid">' + BACKDROPS.map((b) =>
        '<div class="bd-card" data-id="' + b.id + '">' + backdropArt(b) + '<b>' + T(b.en, b.fr) + '</b><span class="small muted">' + b.price + ' ' + T("points", "points") + '</span>' +
        '<button type="button" class="btn ghost sm" data-preview="' + b.id + '">' + T("Preview", "Aperçu") + '</button>' +
        '<button type="button" class="btn gold sm" disabled title="Preview: no redemption">' + T("Redeem (preview only)", "Échanger (aperçu seulement)") + '</button></div>').join("") +
      '</div><div class="bd-preview" id="bdPreview"></div></div>' +
      '<p class="small muted" style="margin-top:14px">' + T("Preview only: no points are spent and no backdrop is redeemed. Points are never bought, cashed out or transferred, and are never used on packs.", "Aperçu seulement : aucun point n'est dépensé et aucune toile de fond n'est échangée. Les points ne sont jamais achetés, encaissés ni transférés, et ne servent jamais pour les paquets.") + '</p>';
    function drawPreview() {
      const b = BACKDROPS.find((x) => x.id === preview) || BACKDROPS[0];
      document.getElementById("bdPreview").innerHTML = '<div class="small muted">' + T("Collection preview", "Aperçu de la collection") + '</div><div class="bd-stage">' + backdropArt(b) + '<div class="bd-stage-label">' + T(b.en, b.fr) + '</div></div>';
      root.querySelectorAll(".bd-card").forEach((c) => c.classList.toggle("on", c.dataset.id === b.id));
      O.applyLang(O.lang(), false);
    }
    root.querySelectorAll("[data-preview]").forEach((btn) => btn.onclick = () => { preview = btn.dataset.preview; O.LS.set("ouv_backdrop_preview", preview); drawPreview(); });
    drawPreview();
    document.addEventListener("ouv:lang", drawPreview);
  }

  document.addEventListener("DOMContentLoaded", () => { initCollection(); initBackdrops(); });
})();
