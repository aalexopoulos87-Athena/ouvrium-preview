/* Ouvrium pack-page demo reveal (no values), preview/odds-update, 24 Dec 2026.
   Shows the card art, card name and set only. No prices or values, no tier labels, no timers or countdowns.
   Buttons after the reveal: "Keep in my collection" (primary), "Trade-in for store credit" (secondary).
   The draw uses this pack's own reserved pool and tier odds (O.openPack), same as the published odds. */
(function () {
  "use strict";
  const O = window.OUV;
  const root = document.getElementById("demoReveal");
  if (!O || !root) return;
  const pack = O.findPack(root.dataset.pack);
  if (!pack) return;
  const T = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + '</span>';
  const esc = O.esc;
  let opened = 0;

  function sealed() {
    root.innerHTML =
      '<div class="dn-stage">' +
      '<div class="dn-pack" style="--p1:' + pack.foil[0] + ';--p2:' + pack.foil[1] + ';--p3:' + pack.foil[2] + '">' +
      (pack.motif ? '<div class="dn-motif" style="background-image:url(&quot;' + pack.motif + '&quot;)"></div>' : '') +
      '<div class="dn-wm">OUVRIUM</div><div class="dn-name">' + esc(pack.short || pack.name) + '</div></div>' +
      '<button class="btn neon" id="dnOpen" type="button">' + T("Open the demo pack", "Ouvrir le paquet démo") + '</button>' +
      '</div>';
    O.applyLang(O.lang(), false);
    document.getElementById("dnOpen").onclick = open;
  }

  function open() {
    const cards = O.openPack(pack, Math.random);
    const c = cards[cards.length - 1];
    opened++;
    root.innerHTML =
      '<div class="dn-stage">' +
      '<button class="dn-card" id="dnCard" type="button" aria-label="' + esc(O.t("Card, face down. Tap to turn over", "Carte face cachée. Touche pour retourner")) + '">' +
      '<span class="dn-back"><img src="' + esc(O.cardBack()) + '" alt=""></span>' +
      '<span class="dn-face">' + O.cardHTML(c, { noValue: true }) + '</span>' +
      '</button>' +
      '<p class="small muted dn-hint" id="dnHint">' + T("Tap the card to turn it over", "Touche la carte pour la retourner") + '</p>' +
      '<div class="dn-after" id="dnAfter" hidden></div>' +
      '</div>';
    // card face shows art, name and game only: remove the tier label printed on the card
    root.querySelectorAll('.dn-face .gm').forEach((g) => { g.textContent = g.textContent.split(' · ')[0]; });
    O.applyLang(O.lang(), false);
    const btn = document.getElementById("dnCard");
    btn.onclick = () => reveal(c);
    btn.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); reveal(c); } };
  }

  function reveal(c) {
    const btn = document.getElementById("dnCard");
    if (btn.classList.contains("open")) return;
    btn.classList.add("open");
    btn.setAttribute("aria-label", c.name || "");
    document.getElementById("dnHint").hidden = true;
    const after = document.getElementById("dnAfter");
    after.hidden = false;
    after.innerHTML =
      '<div class="dn-meta"><b>' + esc((c.name || "").split(" - ")[0]) + '</b><div class="small muted">' + esc(c.name || "") + (c.set ? " · " + esc(c.set) : "") + '</div></div>' +
      '<div class="dn-choice">' +
      '<button type="button" class="btn gold" data-dn="keep">' + T("Keep in my collection", "Garder dans ma collection") + '</button>' +
      '<button type="button" class="btn ghost" data-dn="trade">' + T("Trade-in for store credit", "Échange contre du crédit en magasin") + '</button>' +
      '</div>' +
      '<p class="small dn-msg" id="dnMsg" role="status"></p>' +
      '<div class="cta-row"><button type="button" class="btn ghost sm" id="dnAgain">' + T("Open another demo pack", "Ouvrir un autre paquet démo") + '</button></div>';
    O.applyLang(O.lang(), false);
    after.querySelectorAll("[data-dn]").forEach((b) => {
      b.onclick = () => {
        after.querySelectorAll("[data-dn]").forEach((x) => { x.classList.remove("sel"); x.setAttribute("aria-pressed", "false"); });
        b.classList.add("sel"); b.setAttribute("aria-pressed", "true");
        const m = document.getElementById("dnMsg");
        m.innerHTML = b.dataset.dn === "keep"
          ? T("Demo: this card would be kept in your collection. Nothing is added or charged.", "Démo : cette carte serait gardée dans ta collection. Rien n'est ajouté ni facturé.")
          : T("Demo: this card would be traded in for store credit. No credit is added.", "Démo : cette carte serait échangée contre du crédit en magasin. Aucun crédit n'est ajouté.");
        O.applyLang(O.lang(), false);
      };
    });
    document.getElementById("dnAgain").onclick = sealed;
  }

  sealed();
})();
