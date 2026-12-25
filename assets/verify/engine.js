/* Browser port of the Ouvrium engine's draw and commit logic (ouvrium-sales, supabase/functions/_shared:
   fair.mjs, canonical.mjs, draw.mjs, odds.mjs at 8104c33). Web Crypto only; no network, no storage.
     commit = SHA-256(server seed bytes)
     block(i) = HMAC-SHA-256(key = server seed bytes, msg = client:nonce:odds_hash:snapshot_hash:i)
     integers by rejection sampling over the 32-bit words of the block stream. */
(function (root) {
  "use strict";
  const WEIGHT_TOTAL = 1000000;
  const subtle = () => root.crypto.subtle;
  const utf8 = (s) => new TextEncoder().encode(s);
  const toHex = (buf) => Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");

  function seedBytes(hex) {
    if (typeof hex !== "string" || !/^[0-9a-fA-F]+$/.test(hex) || hex.length % 2 !== 0) throw new Error("server seed must be hex");
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
    return out;
  }

  function canonicalJson(value) {
    if (value === null || typeof value !== "object") {
      if (typeof value === "number" && !Number.isFinite(value)) throw new Error("non-finite number");
      return JSON.stringify(value);
    }
    if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
    const keys = Object.keys(value).filter((k) => value[k] !== undefined).sort();
    return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalJson(value[k])).join(",") + "}";
  }
  const sha256Hex = async (bytes) => toHex(await subtle().digest("SHA-256", bytes));
  const hashCanonical = (value) => sha256Hex(utf8(canonicalJson(value)));
  const commitHash = async (serverSeedHex) => sha256Hex(seedBytes(serverSeedHex));

  class RollStream {
    constructor(serverSeedHex, clientSeed, nonce, oddsHash, snapshotHash) {
      if (typeof clientSeed !== "string" || clientSeed.length === 0 || clientSeed.length > 128) throw new Error("client seed must be a non-empty string of at most 128 chars");
      if (!Number.isInteger(nonce) || nonce < 0) throw new Error("nonce must be a non-negative integer");
      if (!/^[0-9a-f]{64}$/.test(oddsHash)) throw new Error("odds hash must be 64 lowercase hex chars");
      if (typeof snapshotHash !== "string" || !/^[0-9a-f]{64}$/.test(snapshotHash)) throw new Error("snapshot hash must be 64 lowercase hex chars");
      this.key = subtle().importKey("raw", seedBytes(serverSeedHex), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
      this.prefix = clientSeed + ":" + nonce + ":" + oddsHash + ":" + snapshotHash + ":";
      this.block = 0;
      this.words = [];
      this.wordsUsed = 0;
      this.rejected = 0;
    }
    async nextWord() {
      if (this.words.length === 0) {
        const view = new DataView(await subtle().sign("HMAC", await this.key, utf8(this.prefix + this.block++)));
        for (let o = 0; o < 32; o += 4) this.words.push(view.getUint32(o));
      }
      this.wordsUsed++;
      return this.words.shift();
    }
    async uniform(n) {
      if (!Number.isInteger(n) || n < 1 || n > 2 ** 32) throw new Error("n out of range");
      if (n === 1) return 0;
      const range = 2 ** 32;
      const limit = range - (range % n);
      for (;;) {
        const x = await this.nextWord();
        if (x < limit) return x % n;
        this.rejected++;
      }
    }
    async weighted(weights) {
      let total = 0;
      for (const w of weights) {
        if (!Number.isInteger(w) || w < 0) throw new Error("weights must be non-negative integers");
        total += w;
      }
      if (total < 1 || total > 2 ** 32) throw new Error("total weight out of range");
      const x = await this.uniform(total);
      let acc = 0;
      for (let i = 0; i < weights.length; i++) {
        acc += weights[i];
        if (x < acc) return i;
      }
      throw new Error("unreachable");
    }
  }

  function weightsFromProbabilities(probs) {
    const raw = Object.entries(probs).map(([tier, p]) => ({ tier, exact: p * WEIGHT_TOTAL }));
    const out = raw.map((r) => ({ tier: r.tier, weight: Math.floor(r.exact), rem: r.exact - Math.floor(r.exact) }));
    let left = WEIGHT_TOTAL - out.reduce((a, r) => a + r.weight, 0);
    const order = [...out].sort((a, b) => b.rem - a.rem || (a.tier < b.tier ? -1 : 1));
    for (let i = 0; left > 0; i = (i + 1) % order.length, left--) order[i].weight++;
    return out.map(({ tier, weight }) => ({ tier, weight }));
  }

  /* The odds version body and its hash, built as the engine's buildOddsVersion does. */
  async function buildOddsVersion({ packId, version, priceCents, floorCents, tiers, fixed = [], available }) {
    const avail = {};
    for (const tier of [...new Set([...tiers.map((t) => t.tier), ...fixed])].sort()) {
      avail[tier] = (available[tier] || []).map((c) => ({ id: c.id, card_id: c.card_id ?? c.id, value_cents: c.value_cents }))
        .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
      if (avail[tier].length === 0) throw new Error("tier " + tier + " has no available copies");
    }
    const body = { schema: "ouvrium.odds.v1", pack_id: packId, version, price_cents: priceCents, floor_cents: floorCents,
      weight_total: WEIGHT_TOTAL, fixed: [...fixed], tiers: tiers.map((t) => ({ tier: t.tier, weight: t.weight })), available: avail };
    return { ...body, odds_hash: await hashCanonical(body) };
  }

  async function drawFromSeeds({ serverSeed, clientSeed, nonce, oddsVersion }) {
    const { odds_hash, ...body } = oddsVersion;
    if ((await hashCanonical(body)) !== odds_hash) throw new Error("odds version hash does not match its contents");
    const snapshotHash = await hashCanonical(oddsVersion.available);
    const stream = new RollStream(serverSeed, clientSeed, nonce, odds_hash, snapshotHash);
    const used = new Set();
    const picks = [];
    const pickCopy = async (tier, kind) => {
      const all = oddsVersion.available[tier] || [];
      let list = all;
      if (used.size > 0 && all.some((c) => used.has(c.id))) list = all.filter((c) => !used.has(c.id));
      if (list.length === 0) throw new Error("no copies left in tier " + tier);
      const idx = await stream.uniform(list.length);
      const copy = list[idx];
      used.add(copy.id);
      picks.push({ kind, tier, pool_item_id: copy.id, card_id: copy.card_id, value_cents: copy.value_cents, index: idx, of: list.length });
    };
    for (const tier of oddsVersion.fixed) await pickCopy(tier, "fixed");
    const tierIdx = await stream.weighted(oddsVersion.tiers.map((t) => t.weight));
    const tier = oddsVersion.tiers[tierIdx].tier;
    await pickCopy(tier, "tier");
    for (const p of picks) if (p.value_cents < oddsVersion.floor_cents) throw new Error("floor violated by " + p.pool_item_id);
    return { odds_hash, tier, tier_index: tierIdx, cards: picks, total_value_cents: picks.reduce((a, p) => a + p.value_cents, 0),
      words_used: stream.wordsUsed, rejected_words: stream.rejected };
  }

  const api = { WEIGHT_TOTAL, canonicalJson, hashCanonical, commitHash, RollStream, weightsFromProbabilities, buildOddsVersion, drawFromSeeds };
  root.OUVFair = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
