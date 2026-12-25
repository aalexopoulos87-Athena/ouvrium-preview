/* verify.html: read-only. Recomputes a draw from the fields; sends and stores nothing. */
(function () {
  "use strict";
  const F = window.OUVFair, D = window.OUVDemo, O = window.OUV;
  const $ = (id) => document.getElementById(id);
  const T = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + "</span>";
  const esc = O.esc;
  const FIELDS = { p: "vPack", h: "vHash", s: "vServer", c: "vClient", n: "vNonce", o: "vOdds", sn: "vSnap" };
  const TIER = { grey: ["Floor", "Plancher"], blue: ["Near", "Proche"], purple: ["Hit", "Carte forte"], gold: ["Big hit", "Gros hit"], prism: ["Top tier", "Palier top"] };

  ((window.OUV_THEMES || {}).packs || []).forEach((p) => $("vPack").add(new Option(p.name, p.id)));

  const row = (ok, en, fr) => '<p class="' + (ok ? "vf-ok" : "vf-bad") + '" data-ok="' + ok + '">' + (ok ? "✓ " : "✗ ") + T(en, fr) + "</p>";

  async function verify() {
    const out = $("vOut");
    const val = (k) => $(FIELDS[k]).value.trim();
    try {
      if (!window.crypto || !window.crypto.subtle) throw new Error("This browser cannot run Web Crypto here (HTTPS is required).");
      const nonceText = val("n");
      if (!val("h") || !val("s") || !val("c") || !/^\d+$/.test(nonceText)) throw new Error("Enter the commit hash, server seed, client seed and nonce.");
      const computed = await F.commitHash(val("s"));
      const hashOk = computed === val("h").toLowerCase();
      let html = row(hashOk, hashOk ? "The commit hash matches the server seed." : "The commit hash does NOT match the server seed.",
        hashOk ? "L'empreinte d'engagement correspond à la graine serveur." : "L'empreinte d'engagement ne correspond PAS à la graine serveur.");
      let oddsVersion = null, cards = null;
      if ($("vJson").value.trim()) oddsVersion = JSON.parse($("vJson").value);
      else if (val("p")) { const pack = D.themePack(val("p")); if (!pack) throw new Error("Unknown pack."); ({ oddsVersion, cards } = await D.demoOdds(pack)); }
      if (!oddsVersion) {
        html += '<p class="muted">' + T("Choose the pack (or paste an odds version) to reproduce the draw.", "Choisis le paquet (ou colle une version des probabilités) pour reproduire le tirage.") + "</p>";
      } else {
        const r = await F.drawFromSeeds({ serverSeed: val("s"), clientSeed: val("c"), nonce: Number(nonceText), oddsVersion });
        const snapshot = await F.hashCanonical(oddsVersion.available);
        for (const [k, got, en, fr] of [["o", r.odds_hash, "Odds hash", "Empreinte des probabilités"], ["sn", snapshot, "Snapshot hash", "Empreinte de l'instantané"]]) {
          if (!val(k)) continue;
          const ok = got === val(k).toLowerCase();
          html += row(ok, en + (ok ? " matches." : " does NOT match: the pack or odds differ from the ones used for this draw."), fr + (ok ? " : concorde." : " : ne concorde PAS; le paquet ou les probabilités diffèrent de ceux du tirage."));
        }
        html += "<h2>" + T("Reproduced draw", "Tirage reproduit") + "</h2>";
        r.cards.forEach((c) => {
          const info = cards && cards.get(c.pool_item_id);
          const tier = TIER[c.tier] ? T(TIER[c.tier][0], TIER[c.tier][1]) : esc(c.tier);
          html += '<div class="vf-card" data-tier="' + esc(c.tier) + '" data-item="' + esc(c.pool_item_id) + '"><p><b>' + T("Tier", "Palier") + ":</b> " + tier + "<br><b>" + T("Card", "Carte") + ":</b> " +
            esc(info ? info.name : c.card_id) + (info ? ' <span class="muted">· ' + esc(info.set) + "</span>" : "") + "</p></div>";
        });
        html += '<p class="small muted">odds_hash <span class="kbd">' + r.odds_hash + '</span><br>snapshot_hash <span class="kbd">' + snapshot + "</span></p>";
      }
      out.innerHTML = html;
    } catch (e) {
      out.innerHTML = '<p class="vf-bad" data-error>' + esc(e.message) + "</p>";
    }
    O.applyLang(O.lang(), false);
  }

  function prefill() {
    const q = new URLSearchParams(location.hash.slice(1));
    let any = false;
    for (const [k, id] of Object.entries(FIELDS)) if (q.has(k)) { $(id).value = q.get(k); any = true; }
    if (any) verify();
  }
  $("vForm").addEventListener("submit", (e) => { e.preventDefault(); verify(); });
  window.addEventListener("hashchange", prefill);
  prefill();
})();
