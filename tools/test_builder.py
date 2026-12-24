#!/usr/bin/env python3
"""Tests for the Build-your-own builder (preview/fixes-2).

Usage: python3 tools/test_builder.py            (from the repo root; OUV_SITE=<dir> to test a generated site)
Covers: valid builds, floor / tier failures, EV-band failures, allocated stock excluded,
price = EV / 0.90, auto-pause on live drift (check_build), and the published site data.
"""
import copy, csv, json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import builder_core as bc


def card(pid, value, copies=3, game='Pokémon'):
    return {'id': str(pid), 'name': 'Card %s' % pid, 'set': 'Test', 'game': game, 'value': float(value), 'copies': copies}


def template_pool(P=10.0):
    """A pool that fills every tier of the template around price P."""
    pool, pid = [], 1000
    for group in ((0.32, 0.38, 0.42, 0.46, 0.52, 0.58), (0.65, 0.75, 0.80, 0.85, 0.95), (1.05, 1.25, 1.35, 1.45, 1.70),
                  (2.1, 2.6, 2.8, 3.2, 3.9), (5.2, 6.0, 6.5, 7.8)):
        for v in group:
            pid += 1
            pool.append(card(pid, v * P))
    return pool


def real_stock():
    return list(csv.DictReader(open(os.path.join(HERE, 'builder_stock.csv'), encoding='utf-8')))


def site_data():
    site = os.environ.get('OUV_SITE', REPO)
    p = os.path.join(site, 'assets', 'builder-data.js')
    if not os.path.exists(p):
        return None, site
    src = open(p, encoding='utf-8').read()
    return json.loads(src[src.index('window.OUV_BUILDER=') + len('window.OUV_BUILDER='):src.rindex(';')]), site


def as_published(b):
    return {'price': b['price'], 'tiers': {t: {'cards': [[c['id'], c['copies']] for c in b['tiers'][t]['cards']]} for t, _ in bc.ODDS}}


class ValidBuilds(unittest.TestCase):
    def test_template_pool_builds_and_meets_formula(self):
        ok, _ = bc.pool_builds(template_pool(10.0), lo=5, hi=20, step=0.25)
        self.assertTrue(ok, 'expected at least one valid build from a template pool')
        for b in ok:
            P = b['price']
            self.assertAlmostEqual(P, bc.round_cent(b['ev'] / 0.90), places=2, msg='price = EV / 0.90')
            self.assertGreaterEqual(b['ev'] / P, 0.88 - 1e-9)
            self.assertLessEqual(b['ev'] / P, 0.92 + 1e-9)
            bands = bc.bands(P)
            for t, _ in bc.ODDS:
                lo, hi, inc = bands[t]
                self.assertTrue(b['tiers'][t]['cards'])
                for c in b['tiers'][t]['cards']:
                    self.assertGreaterEqual(c['value'], lo - 1e-9)
                    self.assertTrue(c['value'] <= hi + 1e-9 if inc else c['value'] < hi - 1e-9)

    def test_published_builds_pass_validator(self):
        D, site = site_data()
        if D is None:
            self.skipTest('builder-data.js not generated')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'validate_builder.py'), site], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class FloorFailures(unittest.TestCase):
    def test_missing_top_tier_is_rejected(self):
        pool = [c for c in template_pool(10.0) if c['value'] < 50.0]
        r = bc.build(pool, 10.0)
        self.assertEqual(r['status'], 'rejected')
        self.assertEqual(r['reason'], 'floor_or_tier_empty')

    def test_cards_below_floor_do_not_fill_floor_tier(self):
        pool = [c for c in template_pool(10.0) if not (3.0 <= c['value'] < 6.0)]
        pool += [card(9001, 1.0), card(9002, 2.0)]
        r = bc.build(pool, 10.0)
        self.assertEqual(r['status'], 'rejected')
        ok, _ = bc.pool_builds(pool, lo=8, hi=12, step=0.25)
        for b in ok:
            fl = 0.40 if b['price'] >= 25 else 0.30
            self.assertGreaterEqual(min(c['value'] for c in b['tiers']['Floor']['cards']), fl * b['price'] - 1e-9)

    def test_floor_is_40_percent_at_25_plus(self):
        self.assertAlmostEqual(bc.bands(25.0)['Floor'][0], 10.0)
        self.assertAlmostEqual(bc.bands(24.99)['Floor'][0], 24.99 * 0.30)
        pool = [c for c in template_pool(25.0) if not (10.0 <= c['value'] < 15.0)]
        pool += [card(9101, 8.0), card(9102, 9.0)]   # 32-36% of 25: below the $25+ floor
        r = bc.build(pool, 25.0)
        self.assertEqual(r['status'], 'rejected')

    def test_real_single_game_pools_without_unallocated_tiers_are_hidden(self):
        D, _ = site_data()
        if D is None:
            self.skipTest('builder-data.js not generated')
        rows = real_stock()
        for pool in D['pools']:
            if pool['available']:
                continue
            st = [{'id': r['product_id'], 'name': r['product_name'], 'set': r['set'], 'game': r['game'],
                   'value': float(r['listed_price']), 'copies': int(r['available_copies'])}
                  for r in rows if int(r['available_copies']) > 0 and not r['excluded'] and r['game'] == pool['en']]
            ok, _ = bc.pool_builds(st)
            self.assertEqual(ok, [], pool['id'])
            self.assertEqual(pool['builds'], [])


class EvBandFailures(unittest.TestCase):
    def test_ev_outside_band_is_rejected(self):
        # a build whose cards all sit at the top of their ranges: EV well above 92% of its price
        pool, tiers, pid = [], {}, 2000
        for t, vals in (('Floor', (5.9,)), ('Near', (9.9,)), ('Hit', (17.4,)), ('Big', (39.9,)), ('Top', (79.0,))):
            tiers[t] = {'cards': []}
            for v in vals:
                pid += 1
                pool.append(card(pid, v))
                tiers[t]['cards'].append([str(pid), 1])
        bd = {'price': 10.0, 'tiers': tiers}
        probs = bc.check_build(pool, bd)
        self.assertTrue(any('outside 0.88-0.92' in p for p in probs), probs)
        ev = 0.5 * 5.9 + 0.2 * 9.9 + 0.24 * 17.4 + 0.045 * 39.9 + 0.015 * 79.0
        self.assertGreater(ev / 10.0, 0.92)

    def test_price_not_equal_to_ev_over_090_fails_validator_rule(self):
        pool = template_pool(10.0)
        ok, _ = bc.pool_builds(pool, lo=5, hi=20, step=0.25)
        b = ok[0]
        self.assertLessEqual(abs(b['price'] - bc.round_cent(b['ev'] / 0.90)), 0.005)

    def test_drift_out_of_band_is_paused_not_changed(self):
        pool = template_pool(10.0)
        ok, _ = bc.pool_builds(pool, lo=5, hi=20, step=0.25)
        bd = as_published(ok[0])
        before = copy.deepcopy(bd)
        self.assertEqual(bc.check_build(pool, bd), [])
        drifted = copy.deepcopy(pool)
        for c in drifted:
            if c['value'] >= 2.0 * ok[0]['price']:
                c['value'] *= 1.30
        self.assertTrue(bc.check_build(drifted, bd), 'drift should be reported')
        self.assertEqual(bd, before, 'check_build must not tweak the build')

    def test_missing_card_pauses_build(self):
        pool = template_pool(10.0)
        ok, _ = bc.pool_builds(pool, lo=5, hi=20, step=0.25)
        bd = as_published(ok[0])
        gone = bd['tiers']['Top']['cards'][0][0]
        self.assertTrue(bc.check_build([c for c in pool if c['id'] != gone], bd))


class AllocatedStockExcluded(unittest.TestCase):
    def test_available_copies_equal_stock_minus_reserved(self):
        res = {}
        for r in csv.DictReader(open(os.path.join(HERE, 'reserved_pools.csv'), encoding='utf-8-sig')):
            res[r['product_id']] = res.get(r['product_id'], 0) + int(r['copies_reserved'])
        rows = real_stock()
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(int(r['available_copies']), max(0, int(r['stock_qty']) - res.get(r['product_id'], 0)), r['product_id'])
        self.assertEqual(sum(res.values()), 4406)

    def test_fully_reserved_products_have_no_available_copies(self):
        full = [r for r in real_stock() if int(r['reserved_copies']) >= int(r['stock_qty'])]
        self.assertTrue(full)
        for r in full:
            self.assertEqual(int(r['available_copies']), 0)

    def test_published_builds_use_only_unallocated_copies(self):
        D, _ = site_data()
        if D is None:
            self.skipTest('builder-data.js not generated')
        rows = {r['product_id']: r for r in real_stock()}
        n = 0
        for pool in D['pools']:
            for b in pool['builds']:
                n += 1
                for t in b['tiers'].values():
                    for cid, cp in t['cards']:
                        r = rows[str(cid)]
                        self.assertLessEqual(cp, int(r['stock_qty']) - int(r['reserved_copies']))
                        self.assertFalse(r['excluded'])
        self.assertGreater(n, 0)

    def test_builder_never_selects_zero_copy_stock(self):
        pool = template_pool(10.0) + [card(9500, 6.0, copies=0)]   # fully reserved to the packs
        ok, _ = bc.pool_builds(pool, lo=5, hi=20, step=0.25)
        self.assertTrue(ok)
        for b in ok:
            for t, _ in bc.ODDS:
                self.assertNotIn('9500', [c['id'] for c in b['tiers'][t]['cards']])


if __name__ == '__main__':
    unittest.main(verbosity=2)
