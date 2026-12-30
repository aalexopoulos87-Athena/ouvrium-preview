/* The demo packs on top of the engine port: the demo draw, the verify link, and the list of
   pulls revealed in this browser. Seeds are only stored or linked after a reveal. */
(function () {
  "use strict";
  const F = window.OUVFair;
  const PULLS = "ouv_pulls", MAX = 30;
  const themePack = (id) => ((window.OUV_THEMES || {}).packs || []).find((p) => p.id === id) || null;

  /* A published demo pack as an engine odds version: one entry per physical copy. */
  async function demoOdds(pack) {
    const weights = F.weightsFromProbabilities(pack.probs).filter((t) => t.weight > 0);
    const fixed = Array((pack.fixed || {}).C || 0).fill("C");
    const available = {}, cards = new Map();
    for (const tier of new Set(weights.map((t) => t.tier).concat(fixed))) {
      available[tier] = [];
      (pack.own[tier] || []).forEach((c, row) => {
        for (let n = 0; n < c[4]; n++) {
          const id = c[5] + ":" + tier + ":" + row + ":" + n;
          available[tier].push({ id, card_id: String(c[5]), value_cents: Math.round(c[3] * 100) });
          cards.set(id, { name: c[0], set: c[1], game: c[2], value: c[3], qty: c[4], id: c[5], tier });
        }
      });
    }
    const oddsVersion = await F.buildOddsVersion({ packId: pack.id, version: 1, priceCents: Math.round(pack.price * 100), floorCents: 0, tiers: weights, fixed, available });
    return { oddsVersion, cards };
  }

  /* Draw for the reveal. Returns { cards, proof }. */
  async function draw(pack, seed) {
    const { oddsVersion, cards } = await demoOdds(pack);
    const result = await F.drawFromSeeds({ serverSeed: seed.server, clientSeed: seed.client, nonce: seed.nonce, oddsVersion });
    const proof = { p: pack.id, h: seed.hash, s: seed.server, c: seed.client, n: seed.nonce, o: oddsVersion.odds_hash, sn: await F.hashCanonical(oddsVersion.available) };
    return { cards: result.cards.map((x) => ({ ...cards.get(x.pool_item_id) })), proof };
  }

  const href = (proof) => ((window.OUV && window.OUV.root) || "") + "verify.html#" + new URLSearchParams(
    Object.fromEntries(["p", "h", "s", "c", "n", "o", "sn"].filter((k) => proof[k] != null).map((k) => [k, String(proof[k])]))).toString();

  const pulls = () => { const v = window.OUV.LS.get(PULLS, []); return Array.isArray(v) ? v.filter((x) => x && x.proof && typeof x.name === "string") : []; };
  /* Call only once the card has been revealed. */
  function savePull(proof, card) {
    window.OUV.LS.set(PULLS, [{ name: card.name, tier: card.tier, proof, ts: Date.now() }].concat(pulls()).slice(0, MAX));
  }

  window.OUVDemo = { themePack, demoOdds, draw, href, pulls, savePull };
})();
