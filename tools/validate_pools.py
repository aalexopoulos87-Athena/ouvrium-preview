#!/usr/bin/env python3
"""Validate the reserved pools CSV against the approved 11-pack lineup (Spec for CTO, 24 Dec 2026).

Usage: python3 tools/validate_pools.py [reserved_pools.csv] [stock_export.csv]
Stock export: the Ottawa store inventory export (23 Nov 2026), column "Total Qty".
Read-only: never modifies the CSV. Exit code 1 if any pack fails.

Checks per pack:
  * floor: every card >= 30% of price (40% at $25 and up)
  * tier ranges: listed value inside the tier band from the spec table
  * caps: hit <= 1.75x, big hit <= 4x, top <= 8x, with the approved exceptions
  * tier odds 50/20/24/4.5/1.5 applied; EV 88-92% of price; share of pulls at or above price about 30%
  * reserved copies per tier match the spec table; run size not above reserved copies
  * per product: sum of reserved copies across all packs <= copies in stock (CTO decision 24 Dec 2026)
Within a tier each reserved copy is equally likely, so tier means are copy-weighted.
"""
import csv, sys, os
from collections import defaultdict

# The stock export path comes from the STOCK_EXPORT_PATH environment variable (or the second argument).
STOCK_DEFAULT = os.environ.get('STOCK_EXPORT_PATH', '')
DEFAULT = '/workspace/shared/artifacts/legal-director/2026-12/ouvrium-pack-pricing/2026-12-24_Ouvrium_Pack_Pricing_vs_Stock_v2_reserved_pools.csv'
ODDS = {'Floor': 0.50, 'Near': 0.20, 'Hit': 0.24, 'Big': 0.045, 'Top': 0.015}
EV_LO, EV_HI = 88.0, 92.0
GE_TARGET, GE_TOL = 30.0, 1.0   # "about 30%": within 1 point

# pack: price, run, floor fraction, caps (hit, big, top) as multiples of price,
# spec bands per tier (lo, hi, hi_inclusive, copies)
SPEC = {
 'Pokémon $5':      (5,   750, 0.30, (1.75, 5, 8),  {'Floor': (1.50, 3, False, 407), 'Near': (3, 5, False, 176), 'Hit': (5, 8.75, True, 208), 'Big': (10, 25, True, 47), 'Top': (25, 40, True, 20)}),
 'Yu-Gi-Oh! $5':    (5,   550, 0.30, (1.75, 5, 8),  {'Floor': (1.50, 3, False, 303), 'Near': (3, 5, False, 132), 'Hit': (5, 8.75, True, 156), 'Big': (10, 25, True, 37), 'Top': (25, 40, True, 15)}),
 'Gundam $5':       (5,   200, 0.30, (1.75, 4, 8),  {'Floor': (1.50, 3, False, 117), 'Near': (3, 5, False, 54), 'Hit': (5, 8.75, True, 63), 'Big': (10, 20, True, 16), 'Top': (25, 40, True, 8)}),
 'Pokémon $10':     (10,  500, 0.30, (1.75, 4, 8),  {'Floor': (3, 6, False, 277), 'Near': (6, 10, False, 121), 'Hit': (10, 17.50, True, 143), 'Big': (20, 40, True, 34), 'Top': (50, 80, True, 14)}),
 'Yu-Gi-Oh! $10':   (10,  500, 0.30, (1.75, 4, 8),  {'Floor': (3, 6, False, 277), 'Near': (6, 10, False, 121), 'Hit': (10, 17.50, True, 143), 'Big': (20, 40, True, 34), 'Top': (50, 80, True, 14)}),
 'One Piece $10':   (10,  110, 0.30, (1.9, 4, 8),   {'Floor': (3, 6, False, 68), 'Near': (6, 10, False, 32), 'Hit': (10, 19, True, 37), 'Big': (20, 40, True, 11), 'Top': (50, 80, True, 5)}),
 'Pokémon $25':     (25,  250, 0.40, (1.75, 4, 8),  {'Floor': (10, 15, False, 144), 'Near': (15, 25, False, 65), 'Hit': (25, 43.75, True, 76), 'Big': (50, 100, True, 19), 'Top': (125, 200, True, 9)}),
 'Yu-Gi-Oh! $25':   (25,  280, 0.40, (1.75, 4, 10), {'Floor': (10, 15, False, 160), 'Near': (15, 25, False, 72), 'Hit': (25, 43.75, True, 84), 'Big': (50, 100, True, 21), 'Top': (125, 250, True, 9)}),
 'One Piece $25':   (25,  100, 0.40, (1.75, 4, 8),  {'Floor': (10, 15, False, 62), 'Near': (15, 25, False, 30), 'Hit': (25, 43.75, True, 34), 'Big': (50, 100, True, 10), 'Top': (125, 200, True, 5)}),
 'All games $50':   (50,  200, 0.40, (1.75, 4, 8),  {'Floor': (20, 30, False, 117), 'Near': (30, 50, False, 54), 'Hit': (50, 87.50, True, 63), 'Big': (100, 200, True, 16), 'Top': (250, 400, True, 8)}),
 'All games $100':  (100, 200, 0.40, (1.75, 4, 10), {'Floor': (40, 60, False, 117), 'Near': (60, 100, False, 54), 'Hit': (100, 175, True, 63), 'Big': (200, 400, True, 16), 'Top': (500, 1000, True, 8)}),
}
EPS = 1e-9

def main(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    pools = defaultdict(lambda: defaultdict(list))
    unknown = set()
    for r in rows:
        if r['pack'] not in SPEC:
            unknown.add(r['pack'])
            continue
        pools[r['pack']][r['tier']].append(r)
    print(f'CSV: {path}')
    print(f'rows {len(rows)}, copies {sum(int(r["copies_reserved"]) for r in rows)}, '
          f'listed ${sum(int(r["copies_reserved"]) * float(r["listed_price"]) for r in rows):,.2f}')
    if unknown:
        print('WARNING: rows for packs not in the lineup:', sorted(unknown))
    fails_total = 0
    summary = []
    for pack, (price, run, floor, caps, bands) in SPEC.items():
        fails = []
        tiers = pools.get(pack, {})
        missing = [t for t in ODDS if not tiers.get(t)]
        if missing:
            fails.append(f'missing tier(s): {missing}')
        extra = [t for t in tiers if t not in ODDS]
        if extra:
            fails.append(f'unknown tier label(s): {extra}')
        allc = [(t, r) for t in ODDS for r in tiers.get(t, [])]
        vals = [float(r['listed_price']) for _, r in allc]
        # floor
        below = [(t, r) for t, r in allc if float(r['listed_price']) < floor * price - EPS]
        if below:
            fails.append(f'{len(below)} card(s) below the floor ${floor*price:.2f}: ' +
                         '; '.join(f"{r['product_name']} ${float(r['listed_price']):.2f}" for _, r in below[:5]))
        # bands and caps
        cap_of = {'Hit': caps[0], 'Big': caps[1], 'Top': caps[2]}
        for t in ODDS:
            lo, hi, inc, copies = bands[t]
            for r in tiers.get(t, []):
                v = float(r['listed_price'])
                if v < lo - EPS or (v > hi + EPS if inc else v >= hi - EPS):
                    fails.append(f"{t}: {r['product_name']} ${v:.2f} outside spec band ${lo:g} to {'$' if inc else '<$'}{hi:g}")
            if t in cap_of:
                over = [r for r in tiers.get(t, []) if float(r['listed_price']) > cap_of[t] * price + EPS]
                for r in over:
                    fails.append(f"{t}: {r['product_name']} ${float(r['listed_price']):.2f} above cap {cap_of[t]}x (${cap_of[t]*price:.2f})")
        # copies vs spec
        copies_by = {}
        for t in ODDS:
            q = sum(int(r['copies_reserved']) for r in tiers.get(t, []))
            copies_by[t] = q
            if q != bands[t][3]:
                fails.append(f'{t}: {q} copies reserved, spec says {bands[t][3]}')
        if sum(copies_by.values()) < run:
            fails.append(f'reserved copies {sum(copies_by.values())} below run size {run}')
        # EV and >= price
        ev = 0.0
        ge = 0.0
        means = {}
        for t, p in ODDS.items():
            l = tiers.get(t, [])
            q = sum(int(r['copies_reserved']) for r in l)
            m = sum(float(r['listed_price']) * int(r['copies_reserved']) for r in l) / q if q else 0.0
            means[t] = m
            ev += p * m
            if q:
                ge += p * sum(int(r['copies_reserved']) for r in l if float(r['listed_price']) >= price - EPS) / q
        evp = ev / price * 100
        gep = ge * 100
        if not (EV_LO - EPS <= evp <= EV_HI + EPS):
            fails.append(f'EV {evp:.1f}% outside 88-92%')
        if abs(gep - GE_TARGET) > GE_TOL + EPS:
            fails.append(f'pulls at or above price {gep:.1f}% not about 30%')
        status = 'PASS' if not fails else 'FAIL'
        fails_total += len(fails)
        summary.append((pack, price, run, len(allc), sum(copies_by.values()), min(vals) if vals else 0,
                        (min(vals) / price * 100) if vals else 0, ev, evp, gep, status))
        print(f'\n[{status}] {pack}: price ${price}, run {run}, {len(allc)} SKUs, {sum(copies_by.values())} copies; '
              f'lowest ${min(vals) if vals else 0:.2f} ({(min(vals)/price*100) if vals else 0:.1f}%, floor {floor*100:.0f}%); '
              f'EV ${ev:.2f} ({evp:.1f}%); at or above price {gep:.1f}%; caps hit/big/top {caps[0]}x/{caps[1]}x/{caps[2]}x')
        print('    tier means: ' + ', '.join(f'{t} ${means[t]:.2f} ({copies_by[t]} copies)' for t in ODDS))
        for f in fails:
            print('    - ' + f)
    # Shared products vs stock (CTO decision, 24 Dec 2026): copies of one product may be split
    # across packs, as long as each physical copy is reserved to exactly one pack, i.e. per product
    # sum(copies_reserved across all packs) <= copies in stock (stock export "Total Qty").
    stock_path = sys.argv[2] if len(sys.argv) > 2 else STOCK_DEFAULT
    agg = defaultdict(int); packs_of = defaultdict(set); names = {}
    for r in rows:
        agg[r['product_id']] += int(r['copies_reserved']); packs_of[r['product_id']].add(r['pack']); names[r['product_id']] = r['product_name']
    multi = {k for k, v in packs_of.items() if len(v) > 1}
    print(f'\nProducts reserved in more than one pack pool: {len(multi)} (allowed: copies may be split across packs if each physical copy is reserved to one pack)')
    stock_fail = False; over = []; missing = []; unparsed = []
    if not os.path.exists(stock_path):
        print(f'STOCK CHECK: NOT RUN. Stock export not found at {stock_path}. Set STOCK_EXPORT_PATH or pass it as the second argument.')
        stock_fail = True
    else:
        stock = {}
        with open(stock_path, encoding='utf-8-sig', errors='replace', newline='') as f:
            for r in csv.DictReader(f):
                try: stock[r['Product ID'].strip()] = int(float(r['Total Qty'] or 0))
                except ValueError: stock[r['Product ID'].strip()] = None
        for k in sorted(agg):
            if k not in stock: missing.append(k)
            elif stock[k] is None: unparsed.append(k)
            elif agg[k] > stock[k]: over.append((k, agg[k], stock[k]))
        exact = sum(1 for k in agg if stock.get(k) == agg[k])
        print(f'Stock source: {stock_path} ({len(stock)} products, column "Total Qty")')
        print(f'Products reserved: {len(agg)}; found in stock export: {len(agg) - len(missing)}; reserved == stock: {exact}; reserved < stock: {len(agg) - len(missing) - len(unparsed) - len(over) - exact}')
        print(f'Over-reserved products (sum of reserved copies > stock): {len(over)}')
        for k, a, st in over:
            print(f'    - {k} {names[k]}: reserved {a} across {", ".join(sorted(packs_of[k]))}; stock {st}')
        if missing:
            print(f'Products not found in the stock export: {len(missing)}: ' + ', '.join(missing))
        if unparsed:
            print(f'Products with unreadable stock qty: {len(unparsed)}: ' + ', '.join(unparsed))
        ok = not over and not missing and not unparsed
        print('Stock check: ' + ('PASS' if ok else 'FAIL'))
        stock_fail = not ok
    print('\nSummary')
    print(f'{"Pack":16} {"Price":>5} {"Run":>4} {"SKUs":>5} {"Copies":>6} {"Lowest":>8} {"Low%":>6} {"EV$":>8} {"EV%":>6} {">=price%":>8}  Result')
    for s in summary:
        print(f'{s[0]:16} {s[1]:>5} {s[2]:>4} {s[3]:>5} {s[4]:>6} {s[5]:>8.2f} {s[6]:>6.1f} {s[7]:>8.2f} {s[8]:>6.1f} {s[9]:>8.1f}  {s[10]}')
    nfail = sum(1 for s in summary if s[10] == 'FAIL')
    print(f'\nPacks failing: {nfail} of {len(summary)}; check failures: {fails_total}; products in more than one pool (allowed): {len(multi)}')
    print(f'products over-reserved vs stock: {len(over)}')
    return 1 if (nfail or stock_fail or unknown) else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
