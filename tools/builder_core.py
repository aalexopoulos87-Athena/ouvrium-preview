"""Build-your-own core (reference implementation, Python).

Mirrors assets/builder-core-v2.js exactly. Stock = Nov 23, 2026 Ottawa export minus the copies
reserved to the 11 lineup packs. Each tier of a build is a contiguous value window of the
unallocated cards inside that tier's template range; within a tier every copy is equally likely,
so tier means are copy-weighted. Price = expected card value / 0.90, rounded to the cent (half up).
"""
import math

ODDS = [('Floor', 0.50), ('Near', 0.20), ('Hit', 0.24), ('Big', 0.045), ('Top', 0.015)]
TARGET = {'Floor': 0.42, 'Near': 0.80, 'Hit': 1.35, 'Big': 2.8, 'Top': 6.0}
EV_LO, EV_HI = 0.88, 0.92
RATE = 0.90
EPS = 1e-9

def bands(P):
    fl = 0.40 if P >= 25 - EPS else 0.30
    # tier: (lo, hi, hi_inclusive)
    return {'Floor': (fl * P, 0.60 * P, False), 'Near': (0.60 * P, 1.00 * P, False),
            'Hit': (1.00 * P, 1.75 * P, True), 'Big': (2.0 * P, 4.0 * P, True), 'Top': (5.0 * P, 8.0 * P, True)}

def round_cent(x):
    return math.floor(x * 100 + 0.5 + 1e-7) / 100

def candidates(stock, P):
    out = {}
    for t, (lo, hi, inc) in bands(P).items():
        rows = [s for s in stock if s['copies'] > 0 and s['value'] >= lo - EPS and
                (s['value'] <= hi + EPS if inc else s['value'] < hi - EPS)]
        if not rows:
            return None, t
        rows.sort(key=lambda s: (s['value'], int(s['id'])))
        out[t] = rows
    return out, None

def best_window(rows, target):
    n = len(rows)
    pv = [0.0]; pc = [0]
    for r in rows:
        pv.append(pv[-1] + r['value'] * r['copies']); pc.append(pc[-1] + r['copies'])
    best = None
    for i in range(n):
        for j in range(i, n):
            m = (pv[j + 1] - pv[i]) / (pc[j + 1] - pc[i])
            d = abs(m - target)
            if best is None or d < best[0] - 1e-12:
                best = (d, i, j, m)
    return rows[best[1]:best[2] + 1], best[3]

def tiers_at(stock, P):
    cd, missing = candidates(stock, P)
    if cd is None:
        return None, missing
    sel = {}
    for t, o in ODDS:
        w, m = best_window(cd[t], TARGET[t] * P)
        sel[t] = {'cards': w, 'mean': m}
    ev = sum(o * sel[t]['mean'] for t, o in ODDS)
    return {'ev': ev, 'tiers': sel}, None

def build(stock, anchor):
    """Compute a build from a pool at an anchor price. Returns dict with status."""
    r, missing = tiers_at(stock, anchor)
    if r is None:
        return {'status': 'rejected', 'reason': 'floor_or_tier_empty', 'tier': missing, 'anchor': anchor}
    P = round_cent(r['ev'] / RATE)
    # iterate until the price is a fixed point of price = EV / 0.90 at that price (tiers are re-chosen at each price)
    r2 = None
    for _ in range(12):
        r2, missing = tiers_at(stock, P)
        if r2 is None:
            return {'status': 'rejected', 'reason': 'floor_or_tier_empty', 'tier': missing, 'anchor': anchor, 'price': P}
        Pn = round_cent(r2['ev'] / RATE)
        if abs(Pn - P) < 0.005:
            break
        P = Pn
    else:
        return {'status': 'rejected', 'reason': 'no_stable_price', 'anchor': anchor, 'price': P}
    ev = r2['ev']
    ratio = ev / P
    if not (EV_LO - EPS <= ratio <= EV_HI + EPS):
        return {'status': 'rejected', 'reason': 'ev_band', 'anchor': anchor, 'price': P, 'ev': ev, 'ratio': ratio}
    # floors: every selected card must respect the tier range at the final price (true by construction)
    b = bands(P)
    for t, _ in ODDS:
        lo, hi, inc = b[t]
        for c in r2['tiers'][t]['cards']:
            if c['value'] < lo - EPS or (c['value'] > hi + EPS if inc else c['value'] >= hi - EPS):
                return {'status': 'rejected', 'reason': 'tier_range', 'tier': t, 'anchor': anchor, 'price': P}
    return {'status': 'ok', 'anchor': anchor, 'price': P, 'ev': ev, 'ratio': ratio,
            'tiers': {t: {'mean': r2['tiers'][t]['mean'],
                          'cards': [{'id': c['id'], 'name': c['name'], 'set': c.get('set', ''), 'game': c.get('game', ''),
                                     'value': c['value'], 'copies': c['copies']} for c in r2['tiers'][t]['cards']]}
                      for t, _ in ODDS}}

def check_build(stock, bd):
    """Validate a published build against (possibly later) stock. Returns list of problems."""
    probs = []
    P = bd['price']
    by_id = {str(s['id']): s for s in stock}
    b = bands(P)
    ev = 0.0
    odds = dict(ODDS)
    for t, _ in ODDS:
        cards = bd['tiers'][t]['cards']
        if not cards:
            probs.append(f'{t}: no cards'); continue
        lo, hi, inc = b[t]
        sv = sc = 0.0
        for c in cards:
            cid, cp = (c['id'], c['copies']) if isinstance(c, dict) else (c[0], c[1])
            s = by_id.get(str(cid))
            if s is None or s['copies'] < cp:
                probs.append(f'{t}: card {cid} not available in unallocated stock'); continue
            v = s['value']
            if v < lo - EPS or (v > hi + EPS if inc else v >= hi - EPS):
                probs.append(f'{t}: card {cid} value {v} outside tier range')
            sv += v * cp; sc += cp
        if sc:
            ev += odds[t] * sv / sc
    if not probs:
        ratio = ev / P
        if not (EV_LO - EPS <= ratio <= EV_HI + EPS):
            probs.append(f'EV {ev:.4f} is {ratio:.4f} of price, outside 0.88-0.92')
    return probs

def pool_builds(stock, lo=5.0, hi=450.0, step=0.25):
    """All valid builds for a pool, scanning anchor prices. One build per final price."""
    out = {}; rejected = []
    a = lo
    while a <= hi + EPS:
        r = build(stock, round(a, 2))
        if r['status'] == 'ok':
            out.setdefault(r['price'], r)
        else:
            rejected.append(r)
        a += step
    return [out[k] for k in sorted(out)], rejected
