#!/usr/bin/env python3
"""Validate the published Build-your-own builds (preview/fixes-2).

Usage: python3 tools/validate_builder.py [site_dir]
Reads <site_dir>/assets/builder-data.js, tools/builder_stock.csv and tools/reserved_pools.csv.
Read-only. Exit 1 if any published build fails, if a pool marked available has no live build, or if
a pool marked unavailable publishes builds.

Checks per published build:
  * allocated stock excluded: no sealed product; copies used <= stock "Total Qty" minus the copies
    reserved to the 11 lineup packs (per product, summed across reserved_pools.csv)
  * floors / tier ranges: every card inside its tier's template range at the build price
    (Floor 0.30-0.60 x P, 0.40-0.60 at $25+; Near 0.60-1.00; Hit 1.00-1.75; Big 2-4; Top 5-8)
  * expected card value 0.88-0.92 x price; price = EV / 0.90 (to the cent)
  * cards belong to the pool's game (single-game pools)
"""
import csv, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import builder_core as bc

EPS = 1e-6

def norm(g):
    return g.lower().replace('-', '').replace(' ', '')

def main():
    site = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(HERE)
    src = open(os.path.join(site, 'assets', 'builder-data.js'), encoding='utf-8').read()
    D = json.loads(src[src.index('window.OUV_BUILDER=') + len('window.OUV_BUILDER='):src.rindex(';')])
    rows = {r['product_id']: r for r in csv.DictReader(open(os.path.join(HERE, 'builder_stock.csv'), encoding='utf-8'))}
    res = Counter()
    for r in csv.DictReader(open(os.path.join(HERE, 'reserved_pools.csv'), encoding='utf-8-sig')):
        res[r['product_id']] += int(r['copies_reserved'])
    fails = 0
    print('Build-your-own validator (stock export 23 Nov 2026 minus copies reserved to the 11 packs)')
    print(f'reserved copies in reserved_pools.csv: {sum(res.values())}')
    # consistency: builder_stock available = stock - reserved
    bad_av = [pid for pid, r in rows.items() if int(r['available_copies']) != max(0, int(r['stock_qty']) - res.get(pid, 0))]
    if bad_av:
        print(f'  FAIL builder_stock.csv available copies inconsistent with reserved_pools.csv for {len(bad_av)} products')
        fails += 1
    for pool in D['pools']:
        live = 0
        for b in pool['builds']:
            probs = []
            P = float(b['price'])
            bands = bc.bands(P)
            ev = 0.0
            for t, o in bc.ODDS:
                cards = b['tiers'][t]['cards']
                if not cards:
                    probs.append(f'{t}: empty tier'); continue
                sv = sc = 0
                for cid, cp in cards:
                    row = rows.get(str(cid))
                    if row is None:
                        probs.append(f'{t}: card {cid} not in stock export'); continue
                    if row.get('excluded'):
                        probs.append(f'{t}: card {cid} is a sealed product')
                    avail = int(row['stock_qty']) - res.get(str(cid), 0)
                    if cp > avail:
                        probs.append(f'{t}: card {cid} uses {cp} copies, only {avail} unallocated')
                    if pool['id'] != 'all' and norm(row['game']) != norm(pool['en']):
                        probs.append(f"{t}: card {cid} is {row['game']}, not {pool['en']}")
                    lo, hi, inc = bands[t]
                    v = float(row['listed_price'])
                    if v < lo - EPS or (v > hi + EPS if inc else v >= hi - EPS):
                        probs.append(f'{t}: card {cid} value {v} outside tier range')
                    sv += v * cp; sc += cp
                if sc:
                    ev += o * sv / sc
            ratio = ev / P if P else 0
            if not (bc.EV_LO - EPS <= ratio <= bc.EV_HI + EPS):
                probs.append(f'EV {ev:.4f} = {ratio:.4f} of price, outside 0.88-0.92')
            if abs(bc.round_cent(ev / bc.RATE) - P) > 0.005 + EPS:
                probs.append(f'price {P} != EV / 0.90 = {bc.round_cent(ev / bc.RATE)}')
            if probs:
                fails += 1
            else:
                live += 1
            print(f"  {'PASS' if not probs else 'FAIL'} {pool['id']:11s} {b['id']:22s} price {P:8.2f}  EV {ev:8.4f}  EV/P {ratio:.4f}" + ('' if not probs else '  ' + '; '.join(probs[:6])))
        if pool['available'] and live == 0:
            print(f"  FAIL pool {pool['id']} is marked available but has no valid build"); fails += 1
        if not pool['available'] and pool['builds']:
            print(f"  FAIL pool {pool['id']} is marked unavailable but publishes builds"); fails += 1
        if not pool['available']:
            print(f"  hidden pool {pool['id']}: no build meets the floors / EV band on unallocated stock")
    print('RESULT:', 'PASS' if fails == 0 else f'FAIL ({fails})')
    sys.exit(0 if fails == 0 else 1)

if __name__ == '__main__':
    main()
