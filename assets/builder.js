/* Build-your-own page (fixes-2). Reads window.OUV_BUILDER (assets/builder-data.js) and OUVB2 (assets/builder-core.js).
   The price of every build is computed from its pool: price = expected card value / 0.90.
   A build that no longer meets the floors, tier ranges or the 0.88-0.92 EV band on current stock is
   paused (auto-pause message); nothing is tweaked. Pools with no valid build are hidden. */
(function () {
  const D = window.OUV_BUILDER, root = document.getElementById("builder");
  if (!root) return;
  if (!D || !window.OUVB2) { root.innerHTML = '<p class="muted">Builder data unavailable.</p>'; return; }
  const TIERS = {
    Floor: ["Floor", "Plancher", "#9AA3B5"], Near: ["Near", "Proche", "#3D8BFF"], Hit: ["Hit", "Carte forte", "#9B5CFF"],
    Big: ["Big hit", "Carte phare", "#F2C14E"], Top: ["Top tier", "Palier top", "#F5D0FF"]
  };
  const GAMES_FR = {};
  const lang = () => (window.O && O.lang ? O.lang() : (document.documentElement.lang || "en")).slice(0, 2);
  const t = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + '</span>';
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  function money(v, l) {
    const n = Number(v);
    if (l === "fr") return n.toLocaleString("fr-CA", {minimumFractionDigits: 2, maximumFractionDigits: 2}).replace(/\u00a0/g, " ") + " $";
    return "$" + n.toLocaleString("en-CA", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  }
  function moneyShort(v, l) {
    const n = Number(v), s = Number.isInteger(n) ? String(n) : n.toFixed(2);
    return l === "fr" ? s.replace(".", ",") + " $" : "$" + s;
  }
  function pct(v, l, d) { const s = (v * 100).toFixed(d === undefined ? 1 : d); return l === "fr" ? s.replace(".", ",") + " %" : s + "%"; }
  const byId = {};
  for (const [id, c] of Object.entries(D.stock)) byId[id] = {copies: c, value: null};
  for (const [id, c] of Object.entries(D.cards)) byId[id] = {copies: c[4], value: c[3], name: c[0], set: c[1], game: c[2]};

  const state = {pool: null, build: null};

  function poolStatus(p) {
    // live check of every published build against current stock
    const live = [], paused = [];
    for (const b of p.builds) (OUVB2.checkBuild(byId, b).problems.length ? paused : live).push(b);
    return {live, paused};
  }

  function render() {
    const pools = D.pools.map(p => [p, poolStatus(p)]);
    const shown = pools.filter(([p, s]) => p.available && s.live.length);
    if (!state.pool || !shown.some(([p]) => p.id === state.pool)) state.pool = shown.length ? shown[0][0].id : null;
    let h = "";
    h += '<div class="bld-step"><h2 style="margin-top:0">' + t("1 · Choose a pool", "1 · Choisis un bassin") + "</h2>";
    h += '<div class="bld-pools" role="group" aria-label="Pool">';
    for (const [p] of shown) h += '<button type="button" class="btn ' + (p.id === state.pool ? "gold" : "ghost") + '" data-pool="' + p.id + '" aria-pressed="' + (p.id === state.pool) + '">' + t(esc(p.en), esc(p.fr)) + "</button>";
    h += "</div>";
    const hidden = pools.filter(([p, s]) => !(p.available && s.live.length)).map(([p]) => p);
    if (hidden.length) h += '<p class="small muted" style="margin-top:10px">' + t(
      "Not offered right now: " + hidden.map(p => esc(p.en)).join(", ") + ". The stock not reserved to the 11 packs cannot fill every tier of the template for these pools, so those builds are hidden.",
      "Non offerts pour le moment : " + hidden.map(p => esc(p.fr)).join(", ") + ". Le stock non réservé aux 11 paquets ne peut pas remplir tous les paliers du modèle pour ces bassins; ces compositions sont donc masquées.") + "</p>";
    h += "</div>";
    if (!state.pool) {
      h += '<div class="callout" id="bldPaused">' + t("Build-your-own is paused: no build meets the floors and the expected card value band on current stock.",
        "La composition est en pause : aucune composition ne respecte les planchers et la fourchette de valeur attendue avec le stock actuel.") + "</div>";
      root.innerHTML = h; return;
    }
    const [pool, st] = shown.find(([p]) => p.id === state.pool);
    h += '<div class="bld-step"><h2>' + t("2 · Choose a build", "2 · Choisis une composition") + "</h2>";
    h += '<p class="small muted">' + t("The price is calculated from the pool: price = expected card value ÷ 0.90.", "Le prix est calculé à partir du bassin : prix = valeur attendue de la carte ÷ 0,90.") + "</p>";
    h += '<div class="bld-builds" role="group" aria-label="Builds">';
    if (!state.build || !st.live.some(b => b.id === state.build)) state.build = st.live[0].id;
    for (const b of st.live) h += '<button type="button" class="btn ' + (b.id === state.build ? "gold" : "ghost") + '" data-build="' + b.id + '" aria-pressed="' + (b.id === state.build) + '">' + t(moneyShort(b.price, "en"), moneyShort(b.price, "fr")) + "</button>";
    h += "</div>";
    if (st.paused.length) h += '<div class="callout" id="bldPausedSome" style="margin-top:10px">' + t(
      st.paused.length + " build(s) paused automatically: the expected card value moved outside 88–92% of the price, or a card is no longer available. Nothing was adjusted.",
      st.paused.length + " composition(s) en pause automatique : la valeur attendue de la carte est sortie de la fourchette de 88 à 92 % du prix, ou une carte n'est plus disponible. Rien n'a été modifié.") + "</div>";
    h += "</div>";
    const b = st.live.find(x => x.id === state.build);
    h += detail(pool, b);
    root.innerHTML = h;
    root.querySelectorAll("[data-pool]").forEach(el => el.onclick = () => { state.pool = el.dataset.pool; state.build = null; render(); });
    root.querySelectorAll("[data-build]").forEach(el => el.onclick = () => { state.build = el.dataset.build; render(); });
    if (window.O && O.applyLang) O.applyLang(O.lang(), false);
  }

  function detail(pool, b) {
    const chk = OUVB2.checkBuild(byId, b);
    const P = b.price, ev = chk.ev;
    let minCard = Infinity, ge = 0;
    const odds = Object.fromEntries(OUVB2.ODDS);
    for (const [tn] of OUVB2.ODDS) {
      const cards = b.tiers[tn].cards, tot = cards.reduce((a, c) => a + c[1], 0);
      for (const [id, cp] of cards) { const v = byId[id].value; minCard = Math.min(minCard, v); if (v >= P - 1e-9) ge += odds[tn] * cp / tot; }
    }
    let h = '<div class="bld-step" id="bldDetail"><h2>' + t("3 · Your build", "3 · Ta composition") + "</h2>";
    h += '<p class="lead lineup-summary" style="font-size:1.05rem"><b>' + t(
      esc(pool.en) + " · Price " + moneyShort(P, "en") + " · Expected card value " + money(ev, "en") + " (" + pct(ev / P, "en") + ") · Minimum card " + money(minCard, "en") + " · " + pct(ge, "en", 0) + " of pulls worth " + moneyShort(P, "en") + " or more · Trade-in 90% in Ouvrium store credit",
      esc(pool.fr) + " · Prix " + moneyShort(P, "fr") + " · Valeur attendue de la carte " + money(ev, "fr") + " (" + pct(ev / P, "fr") + ") · Carte minimale " + money(minCard, "fr") + " · " + pct(ge, "fr", 0) + " des tirages valent " + moneyShort(P, "fr") + " ou plus · Échange contre du crédit en magasin Ouvrium : 90 %") + "</b></p>";
    h += '<div class="tbl-wrap"><table class="tbl lineup-tiers"><tr><th>' + t("Tier", "Palier") + "</th><th>" + t("Value range", "Valeur") + '</th><th class="num">' + t("Odds", "Probabilité") + "</th></tr>";
    const B = OUVB2.bands(P);
    for (const [tn, o] of OUVB2.ODDS) {
      const cards = b.tiers[tn].cards.map(c => byId[c[0]].value);
      const lo = Math.min(...cards), hi = Math.max(...cards), T = TIERS[tn];
      h += '<tr><td><span class="rc" style="--c:' + T[2] + '">' + t(T[0], T[1]) + "</span></td><td>" + t(lo === hi ? money(lo, "en") : money(lo, "en") + "–" + money(hi, "en"), lo === hi ? money(lo, "fr") : money(lo, "fr") + " – " + money(hi, "fr")) + '</td><td class="num">' + t(pct(o, "en", o * 100 % 1 ? 1 : 0), pct(o, "fr", o * 100 % 1 ? 1 : 0)) + "</td></tr>";
    }
    h += "</table></div>";
    h += '<div style="margin-top:18px"><details class="lineup-cards"><summary><b>' + t("Per-card odds (1 in X)", "Probabilité par carte (1 sur X)") + "</b></summary>";
    for (const [tn, o] of OUVB2.ODDS) {
      const cards = b.tiers[tn].cards, tot = cards.reduce((a, c) => a + c[1], 0), T = TIERS[tn];
      h += '<details style="margin:8px 0 8px 14px"><summary><span class="rc" style="--c:' + T[2] + '">' + t(T[0], T[1]) + "</span> · " + t(pct(o, "en", o * 100 % 1 ? 1 : 0), pct(o, "fr", o * 100 % 1 ? 1 : 0)) + " · " + cards.length + " " + t(cards.length > 1 ? "cards" : "card", cards.length > 1 ? "cartes" : "carte") + "</summary>";
      h += '<div class="tbl-wrap"><table class="tbl"><tr><th>' + t("Card", "Carte") + "</th><th>" + t("Game", "Jeu") + '</th><th class="num">' + t("Value", "Valeur") + '</th><th class="num">' + t("Odds", "Probabilité") + "</th></tr>";
      const sorted = cards.slice().sort((x, y) => byId[y[0]].value - byId[x[0]].value);
      for (const [id, cp] of sorted) {
        const c = byId[id], one = 1 / (o * cp / tot);
        const oneS = one >= 100 ? Math.round(one).toLocaleString("en-CA") : one.toFixed(1);
        const oneF = (one >= 100 ? Math.round(one).toLocaleString("fr-CA") : one.toFixed(1).replace(".", ",")).replace(/\u00a0/g, " ");
        h += "<tr><td>" + esc(c.name) + '<div class="small muted">' + esc(c.set) + (cp > 1 ? " · " + cp + " copies" : "") + "</div></td><td>" + esc(c.game) + '</td><td class="num">' + t(money(c.value, "en"), money(c.value, "fr")) + '</td><td class="num">' + t("1 in " + oneS, "1 sur " + oneF) + "</td></tr>";
      }
      h += "</table></div></details>";
    }
    h += "</details></div>";
    h += '<p class="muted" style="margin-top:14px">' + t("Most pulls are worth less than the pack price.", "La plupart des tirages valent moins que le prix du paquet.") + "</p>";
    h += '<p class="small"><a href="../fairness.html">' + t("How the draw works: Odds & fairness", "Comment fonctionne le tirage : page Équité") + " →</a></p>";
    h += '<p class="small muted">' + t("Only stock that is not reserved to one of the 11 packs is used (Carta Magica Ottawa inventory export, 23 Nov 2026). If the live expected card value moves outside 88–92% of the price, the build pauses automatically; nothing is adjusted.",
      "Seul le stock non réservé à l'un des 11 paquets est utilisé (export d'inventaire de Carta Magica Ottawa, 23 nov. 2026). Si la valeur attendue en direct sort de la fourchette de 88 à 92 % du prix, la composition se met en pause automatiquement; rien n'est modifié.") + "</p>";
    h += "</div>";
    return h;
  }
  render();
  document.addEventListener("ouv:lang", render);
})();
