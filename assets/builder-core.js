/* Build-your-own core (fixes-2). Same rules as tools/builder_core.py.
   Tier template (share of price P): Floor 50% 0.30-0.60 (0.40-0.60 at $25+), Near 20% 0.60-1.00,
   Hit 24% 1.00-1.75, Big hit 4.5% 2-4, Top 1.5% 5-8. Expected card value must be 0.88-0.92 x P.
   Price = expected card value / 0.90. Within a tier every copy is equally likely. */
(function (g) {
  const ODDS = [["Floor", 0.50], ["Near", 0.20], ["Hit", 0.24], ["Big", 0.045], ["Top", 0.015]];
  const TARGET = {Floor: 0.42, Near: 0.80, Hit: 1.35, Big: 2.8, Top: 6.0};
  const EV_LO = 0.88, EV_HI = 0.92, RATE = 0.90, EPS = 1e-9;
  function bands(P) {
    const fl = P >= 25 - EPS ? 0.40 : 0.30;
    return {Floor: [fl * P, 0.60 * P, false], Near: [0.60 * P, 1.00 * P, false], Hit: [1.00 * P, 1.75 * P, true],
            Big: [2.0 * P, 4.0 * P, true], Top: [5.0 * P, 8.0 * P, true]};
  }
  function roundCent(x) { return Math.floor(x * 100 + 0.5 + 1e-7) / 100; }
  function inBand(v, b) { return v >= b[0] - EPS && (b[2] ? v <= b[1] + EPS : v < b[1] - EPS); }
  function candidates(stock, P) {
    const B = bands(P), out = {};
    for (const t of Object.keys(B)) {
      const rows = stock.filter(s => s.copies > 0 && inBand(s.value, B[t]));
      if (!rows.length) return null;
      rows.sort((a, b) => a.value - b.value || Number(a.id) - Number(b.id));
      out[t] = rows;
    }
    return out;
  }
  function bestWindow(rows, target) {
    const n = rows.length, pv = [0], pc = [0];
    for (const r of rows) { pv.push(pv[pv.length - 1] + r.value * r.copies); pc.push(pc[pc.length - 1] + r.copies); }
    let best = null;
    for (let i = 0; i < n; i++) for (let j = i; j < n; j++) {
      const m = (pv[j + 1] - pv[i]) / (pc[j + 1] - pc[i]), d = Math.abs(m - target);
      if (best === null || d < best[0] - 1e-12) best = [d, i, j, m];
    }
    return [rows.slice(best[1], best[2] + 1), best[3]];
  }
  function tiersAt(stock, P) {
    const cd = candidates(stock, P);
    if (!cd) return null;
    const sel = {}; let ev = 0;
    for (const [t, o] of ODDS) { const [w, m] = bestWindow(cd[t], TARGET[t] * P); sel[t] = {cards: w, mean: m}; ev += o * m; }
    return {ev, tiers: sel};
  }
  function build(stock, anchor) {
    let r = tiersAt(stock, anchor);
    if (!r) return {status: "rejected", reason: "floor_or_tier_empty", anchor};
    const P = roundCent(r.ev / RATE);
    r = tiersAt(stock, P);
    if (!r) return {status: "rejected", reason: "floor_or_tier_empty", anchor, price: P};
    const ratio = r.ev / P;
    if (!(ratio >= EV_LO - EPS && ratio <= EV_HI + EPS)) return {status: "rejected", reason: "ev_band", anchor, price: P, ev: r.ev, ratio};
    return {status: "ok", anchor, price: P, ev: r.ev, ratio, tiers: r.tiers};
  }
  /* Validate a published build ({price, tiers:{t:{cards:[[id,copies]]}}}) against current unallocated stock
     ({id: {value, copies}}). Returns a list of problems; empty means the build is live. */
  function checkBuild(stockById, bd) {
    const probs = [], P = bd.price, B = bands(P); let ev = 0;
    for (const [t, o] of ODDS) {
      const cards = (bd.tiers[t] && bd.tiers[t].cards) || [];
      if (!cards.length) { probs.push(t + ": no cards"); continue; }
      let sv = 0, sc = 0;
      for (const [id, copies] of cards) {
        const s = stockById[String(id)];
        if (!s || s.copies < copies) { probs.push(t + ": card " + id + " not available"); continue; }
        if (!inBand(s.value, B[t])) probs.push(t + ": card " + id + " outside tier range");
        sv += s.value * copies; sc += copies;
      }
      if (sc) ev += o * sv / sc;
    }
    if (!probs.length) { const ratio = ev / P; if (!(ratio >= EV_LO - EPS && ratio <= EV_HI + EPS)) probs.push("EV outside band"); }
    return {problems: probs, ev};
  }
  const api = {ODDS, TARGET, bands, build, checkBuild, roundCent};
  if (typeof module !== "undefined" && module.exports) module.exports = api; else g.OUVB2 = api;
})(typeof window !== "undefined" ? window : globalThis);
