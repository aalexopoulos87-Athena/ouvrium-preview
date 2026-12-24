#!/usr/bin/env python3
"""Generate the Build-your-own data for the preview from tools/builder_stock.csv.

Usage: python3 tools/build_builder.py [site_dir]
Writes <site_dir>/assets/builder-data.js and tools/builder_builds.json.

Pools offered: All games, and each game. A pool lists its valid builds (one per price group; within a
group the build whose expected card value is closest to 90% of price). A pool with no valid build is
published as unavailable and hidden in the builder. Stock = Nov 23, 2026 Ottawa export minus the
copies reserved to the 11 lineup packs (available_copies), sealed products excluded.
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import builder_core as bc

HERE = os.path.dirname(os.path.abspath(__file__))
POOLS = [('all', 'All games', 'Tous les jeux', None),
         ('pokemon', 'Pokémon', 'Pokémon', 'Pokémon'),
         ('yugioh', 'Yu-Gi-Oh!', 'Yu-Gi-Oh!', 'Yu-Gi-Oh!'),
         ('onepiece', 'One Piece', 'One Piece', 'One Piece'),
         ('gundam', 'Gundam', 'Gundam', 'Gundam'),
         ('unionarena', 'Union Arena', 'Union Arena', 'Union Arena'),
         ('riftbound', 'Riftbound', 'Riftbound', 'Riftbound'),
         ('magic', 'Magic', 'Magic', 'Magic')]

def load_stock(path=None):
    rows = list(csv.DictReader(open(path or os.path.join(HERE, 'builder_stock.csv'), encoding='utf-8')))
    out = []
    for r in rows:
        av = int(r['available_copies'])
        if av <= 0 or r.get('excluded'):
            continue
        out.append({'id': r['product_id'], 'name': r['product_name'], 'set': r['set'], 'game': r['game'],
                    'value': float(r['listed_price']), 'copies': av})
    return out

def pick_representatives(builds):
    groups = []
    for b in builds:
        if groups and b['price'] - groups[-1][-1]['price'] < 3:
            groups[-1].append(b)
        else:
            groups.append([b])
    reps = []
    for g in groups:
        reps.append(min(g, key=lambda b: (round(abs(b['ratio'] - 0.9), 6),
                                          -min(sum(c['copies'] for c in b['tiers'][t]['cards']) for t, _ in bc.ODDS),
                                          b['price'])))
    return reps

def main():
    site = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'site')
    stock = load_stock()
    pools = []
    manifest = {'stock_export': 'Carta Magica Ottawa inventory export, 23 Nov 2026', 'pools': []}
    for pid, en, fr, game in POOLS:
        st = stock if game is None else [s for s in stock if s['game'] == game]
        ok, rej = bc.pool_builds(st)
        reps = pick_representatives(ok)
        builds = []
        for b in reps:
            builds.append({'id': f"{pid}-{b['price']:.2f}".replace('.', '_'), 'price': b['price'], 'ev': round(b['ev'], 4),
                           'tiers': {t: {'cards': [[c['id'], c['copies']] for c in b['tiers'][t]['cards']]} for t, _ in bc.ODDS}})
        pools.append({'id': pid, 'en': en, 'fr': fr, 'available': bool(builds), 'builds': builds})
        manifest['pools'].append({'id': pid, 'stock_products': len(st), 'stock_copies': sum(s['copies'] for s in st),
                                  'valid_builds_found': len(ok), 'published': [b['price'] for b in reps],
                                  'available': bool(builds)})
    used = set()
    for p in pools:
        for b in p['builds']:
            for t in b['tiers'].values():
                for cid, _ in t['cards']:
                    used.add(cid)
    cards = {s['id']: [s['name'], s['set'], s['game'], s['value'], s['copies']] for s in stock if s['id'] in used}
    data = {'asof': '2026-11-23', 'odds': dict(bc.ODDS), 'pools': pools, 'cards': cards,
            'stock': {s['id']: s['copies'] for s in stock}}
    os.makedirs(os.path.join(site, 'assets'), exist_ok=True)
    with open(os.path.join(site, 'assets', 'builder-data.js'), 'w', encoding='utf-8') as f:
        f.write('/* Build-your-own data: unallocated stock from the 23 Nov 2026 Ottawa export (reserved copies of the 11 packs subtracted). */\n')
        f.write('window.OUV_BUILDER=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    json.dump(manifest, open(os.path.join(HERE, 'builder_manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for m in manifest['pools']:
        print(m)

if __name__ == '__main__':
    main()
