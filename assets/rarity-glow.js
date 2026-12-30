/* Rarity glow: a coloured edge and a tier label showing the card's actual tier.
   Colours are the reveal's (Creative Studio spec). It never derives a tier from value and never
   orders cards. A card with no known tier gets no glow and no label. */
(function () {
  "use strict";
  const TIERS = {
    grey: { en: "Floor", fr: "Plancher", c: "#9AA3B5" },
    blue: { en: "Near", fr: "Proche", c: "#3D8BFF" },
    purple: { en: "Hit", fr: "Carte forte", c: "#9B5CFF" },
    gold: { en: "Big hit", fr: "Gros hit", c: "#F2C14E" },
    prism: { en: "Top tier", fr: "Palier top", c: "#F5D0FF" }
  };
  const tier = (k) => (Object.prototype.hasOwnProperty.call(TIERS, k) ? TIERS[k] : null);
  const cls = (k) => (tier(k) ? " rg rg-" + k : "");
  const label = (k) => {
    const t = tier(k);
    return t ? '<span class="rg-label" style="--rg:' + t.c + '"><span data-l="en">' + t.en + '</span><span data-l="fr">' + t.fr + "</span></span>" : "";
  };
  window.OUV_GLOW = { TIERS, tier, cls, label };
})();
