// Generates tools/verifier_vectors.json with the ENGINE itself (ouvrium-sales supabase/functions/_shared).
// Usage: ENGINE_DIR=/path/to/ouvrium-sales/supabase/functions/_shared node tools/gen_verifier_vectors.mjs
import { readFileSync, writeFileSync, readdirSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import { randomBytes, randomInt } from "node:crypto";
import path from "node:path";

const dir = process.env.ENGINE_DIR;
if (!dir) throw new Error("set ENGINE_DIR to the engine's _shared folder");
const load = (f) => import(pathToFileURL(path.resolve(dir, f)));
const { commitHash, newServerSeed, newClientSeed, RollStream } = await load("fair.mjs");
const { buildOddsVersion, weightsFromProbabilities } = await load("odds.mjs");
const { drawFromSeeds } = await load("draw.mjs");
const { hashCanonical } = await load("canonical.mjs");
const engineCommit = execFileSync("git", ["-C", dir, "rev-parse", "--short", "HEAD"]).toString().trim();

const seeds = () => ({ serverSeed: newServerSeed(), clientSeed: newClientSeed().slice(0, 2 * randomInt(1, 17)), nonce: randomInt(0, 100000) });
const vector = (ov) => {
  const s = seeds();
  const r = drawFromSeeds({ ...s, oddsVersion: ov });
  return { ...s, commit: commitHash(s.serverSeed), odds: r.odds_hash, snapshot: hashCanonical(ov.available), tier: r.tier,
    cards: r.cards.map((c) => c.pool_item_id), words: r.words_used, rejected: r.rejected_words };
};

/* 40 random odds versions, 25 draws each */
const versions = [];
for (let v = 0; v < 40; v++) {
  const names = ["grey", "blue", "purple", "gold", "prism"].slice(0, randomInt(1, 6));
  const raw = names.map(() => randomInt(1, 1000));
  const sum = raw.reduce((a, b) => a + b, 0);
  const probs = Object.fromEntries(names.map((n, i) => [n, raw[i] / sum]));
  const fixed = v % 4 === 0 ? ["C", "C"] : [];
  const available = {};
  for (const t of [...names, ...(fixed.length ? ["C"] : [])])
    available[t] = Array.from({ length: randomInt(2, 12) }, (_, i) => ({ id: t + "-" + randomBytes(4).toString("hex") + "-" + i, card_id: "card" + i, value_cents: randomInt(100, 100000) }));
  versions.push(buildOddsVersion({ packId: "vec-" + v, version: 1 + randomInt(0, 9), priceCents: 500, floorCents: 100, tiers: weightsFromProbabilities(probs), fixed, available }));
}
const draws = [];
versions.forEach((ov, v) => { for (let i = 0; i < 25; i++) draws.push({ v, ...vector(ov) }); });

/* 200 raw streams with ranges that force many rejections */
const streams = Array.from({ length: 200 }, () => {
  const s = seeds();
  const odds = randomBytes(32).toString("hex"), snapshot = randomBytes(32).toString("hex");
  const st = new RollStream(s.serverSeed, s.clientSeed, s.nonce, odds, snapshot);
  const ns = [2 ** 31 + 1, 3000000000, 1000000, randomInt(2, 100000), 2 ** 32, 1, 2 ** 31 + randomInt(1, 1000)];
  return { ...s, odds, snapshot, ns, out: ns.map((n) => st.uniform(n)), rejected: st.rejected };
});

/* the demo packs as published in this preview, drawn by the engine */
globalThis.window = {};
const run = (f) => new Function("window", readFileSync(f, "utf8"))(globalThis.window);
for (const f of readdirSync("assets/tp").sort()) run("assets/tp/" + f);
const demo = [];
for (const pack of window.OUV_THEMES.packs) {
  const fixed = Array((pack.fixed || {}).C || 0).fill("C");
  const available = {};
  const tiers = weightsFromProbabilities(pack.probs).filter((t) => t.weight > 0);
  for (const t of new Set([...tiers.map((x) => x.tier), ...fixed]))
    available[t] = pack.own[t].flatMap((c, row) => Array.from({ length: c[4] }, (_, n) => ({ id: c[5] + ":" + t + ":" + row + ":" + n, card_id: String(c[5]), value_cents: Math.round(c[3] * 100) })));
  const ov = buildOddsVersion({ packId: pack.id, version: 1, priceCents: Math.round(pack.price * 100), floorCents: 0, tiers, fixed, available });
  for (let i = 0; i < 30; i++) demo.push({ pack: pack.id, ...vector(ov) });
}
writeFileSync("tools/verifier_vectors.json", JSON.stringify({ engine: "ouvrium-sales@" + engineCommit, versions, draws, streams, demo }) + "\n");
console.log("vectors: " + draws.length + " draws over " + versions.length + " odds versions, " + streams.length + " streams, " + demo.length + " demo-pack draws");
