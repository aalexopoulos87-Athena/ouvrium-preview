#!/usr/bin/env python3
"""Validate the reserved pools CSV against the pack lineup in tools/packs.json.

Usage: python3 tools/validate_pools.py [--config tools/packs.json] [reserved_pools.csv] [stock_export.csv]
Stock export: the Ottawa store inventory export (23 Nov 2026), column "Total Qty".
Read-only: never modifies the CSV. Exit code 1 if any pack fails.

With no pool argument, each pack is read from its configured pool_file. Relative pool paths are
relative to the repository root. If every configured pack shares one pool file, an explicit pool
CSV replaces all pool input. If packs use several pool files, an explicit CSV replaces the pool
files whose packs it contains, and the separate pool files of the remaining packs are still read.

Checks per pack (every configured pack):
  * floor: every card >= 30% of price (40% at $25 and up)
  * tier ranges: listed value inside the tier band from the config
  * caps: per-tier maximum as a multiple of price, including approved exceptions
  * configured tier odds applied; EV 88-92% of price; share of pulls at or above price about 30%
  * reserved copies per tier match the config; run size not above reserved copies
  * per product: sum of reserved copies across all live packs <= copies in stock (stock "Total Qty")
  * a pack marked "live": false is still checked on its own, but does not reserve copies from live packs
Within a tier each reserved copy is equally likely, so tier means are copy-weighted.
"""
import csv, sys, os, json, math
from collections import defaultdict

# The stock export path comes from the STOCK_EXPORT_PATH environment variable (or the second argument).
STOCK_DEFAULT = os.environ.get('STOCK_EXPORT_PATH', '')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFIG_DEFAULT = os.path.join(HERE, 'packs.json')
EV_LO, EV_HI = 88.0, 92.0
GE_TARGET, GE_TOL = 30.0, 1.0   # "about 30%": within 1 point
EPS = 1e-9


class ConfigError(ValueError):
    pass


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ConfigError(f'duplicate key in pack config: {k}')
        out[k] = v
    return out


def load_config(path=None):
    path = path or CONFIG_DEFAULT
    try:
        with open(path, encoding='utf-8-sig') as f:
            data = json.load(f, object_pairs_hook=unique_object)
    except (OSError, ValueError) as e:
        raise ConfigError(f'cannot read pack config {path}: {e}') from e
    if not isinstance(data, dict) or not isinstance(data.get('packs'), list) or not data['packs']:
        raise ConfigError('pack config must contain a non-empty "packs" list')
    packs = {}
    for i, p in enumerate(data['packs']):
        if not isinstance(p, dict):
            raise ConfigError(f'pack entry {i + 1} is not an object')
        pid = p.get('id')
        if not isinstance(pid, str) or not pid.strip():
            raise ConfigError(f'pack entry {i + 1} has no id')
        if pid in packs:
            raise ConfigError(f'duplicate pack id: {pid}')

        def bad(msg):
            raise ConfigError(f'{pid}: {msg}')

        price = p.get('price')
        if not number(price) or price <= 0:
            bad('price must be a positive number')
        run = p.get('run')
        if type(run) is not int or run <= 0:
            bad('run must be a positive integer')
        live = p.get('live', True)
        if not isinstance(live, bool):
            bad('live must be true or false')
        pool = p.get('pool_file')
        if not isinstance(pool, str) or not pool.strip():
            bad('pool_file must be a non-empty path')
        required_floor = 0.40 if price >= 25 else 0.30
        floor = p.get('floor', required_floor)
        if not number(floor) or floor < 0:
            bad('floor must be a non-negative number')
        # The config may raise the floor but cannot lower the required minimum.
        floor = max(floor, required_floor)
        tiers, odds, caps = p.get('tiers'), p.get('odds'), p.get('caps')
        if not isinstance(tiers, dict) or not tiers:
            bad('tiers must be a non-empty object')
        if not isinstance(odds, dict) or set(odds) != set(tiers):
            bad('odds must define exactly the configured tiers')
        if any(not number(o) or o < 0 or o > 1 for o in odds.values()):
            bad('tier odds must be numbers between 0 and 1')
        if abs(sum(odds.values()) - 1.0) > 1e-6:
            bad('tier odds must sum to 1')
        if not isinstance(caps, dict):
            bad('caps must be an object')
        for t in ('Hit', 'Big', 'Top'):
            if t in tiers and t not in caps:
                bad(f'missing cap for {t}')
        for t, c in caps.items():
            if t not in tiers or not number(c) or c <= 0:
                bad(f'invalid cap for {t}')
        bands = {}
        for t in odds:
            b = tiers[t]
            if not isinstance(b, dict):
                bad(f'{t}: tier must be an object')
            lo, hi, inc, copies = b.get('min'), b.get('max'), b.get('max_inclusive'), b.get('copies')
            if not number(lo) or not number(hi) or lo < 0 or hi < lo:
                bad(f'{t}: invalid tier band')
            if not isinstance(inc, bool):
                bad(f'{t}: max_inclusive must be true or false')
            if type(copies) is not int or copies <= 0:
                bad(f'{t}: copies must be a positive integer')
            bands[t] = (lo, hi, inc, copies)
        packs[pid] = dict(price=price, run=run, floor=floor, caps=dict(caps), bands=bands,
                          odds=dict(odds), live=live,
                          pool_file=pool if os.path.isabs(pool) else os.path.join(ROOT, pool))
    return packs


def read_pool(path):
    with open(path, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def same_file(a, b):
    return os.path.realpath(a) == os.path.realpath(b)


def show_path(path):
    if path.startswith(ROOT + os.sep):
        return os.path.relpath(path, ROOT)
    return path


def load_pools(path, config):
    # Group packs that share a pool file so that the file is read only once.
    groups = []
    for pid, p in config.items():
        for g in groups:
            if same_file(g[0], p['pool_file']):
                g[1].add(pid)
                break
        else:
            groups.append((p['pool_file'], {pid}))

    files = []  # (displayed path, actual path, packs expected in it or None)
    if path is None:
        files = [(show_path(g[0]), g[0], g[1]) for g in groups]
    else:
        files = [(path, path, None)]
        if len(groups) > 1:
            explicit = read_pool(path)
            present = {r['pack'] for r in explicit}
            replaced = {i for i, g in enumerate(groups)
                        if same_file(g[0], path) or bool(g[1] & present)}
            if replaced:
                files += [(show_path(g[0]), g[0], g[1]) for i, g in enumerate(groups) if i not in replaced]

    rows, misplaced = [], set()
    for i, (_, actual, members) in enumerate(files):
        file_rows = explicit if path is not None and len(groups) > 1 and i == 0 else read_pool(actual)
        rows.extend(file_rows)
        if members is not None:
            for r in file_rows:
                if r['pack'] in config and r['pack'] not in members:
                    misplaced.add(r['pack'])
    return files[0][0], rows, [f[0] for f in files[1:]], misplaced


def main(path=None, config_path=None):
    try:
        config = load_config(config_path)
        path, rows, extra_files, misplaced = load_pools(path, config)
    except (ConfigError, OSError, KeyError) as e:
        print(f'FAIL: {e}')
        return 1
    pools = defaultdict(lambda: defaultdict(list))
    unknown = set()
    for r in rows:
        if r['pack'] not in config:
            unknown.add(r['pack'])
            continue
        pools[r['pack']][r['tier']].append(r)
    print(f'CSV: {path}')
    for extra_file in extra_files:
        print(f'CSV: {extra_file}')
    print(f'rows {len(rows)}, copies {sum(int(r["copies_reserved"]) for r in rows)}, '
          f'listed ${sum(int(r["copies_reserved"]) * float(r["listed_price"]) for r in rows):,.2f}')
    if unknown:
        print('WARNING: rows for packs not in the lineup:', sorted(unknown))
    for pid in sorted(misplaced):
        print(f'FAIL: rows for {pid} found outside its configured pool file')
    negative = [r for r in rows if int(r['copies_reserved']) < 0]
    if negative:
        print(f'FAIL: {len(negative)} row(s) with negative reserved copies')
    fails_total = 0
    summary = []
    for pack, pdef in config.items():
        price, run, floor, caps, bands = (pdef[k] for k in ('price', 'run', 'floor', 'caps', 'bands'))
        ODDS = pdef['odds']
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
        cap_of = caps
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
        if list(caps) == ['Hit', 'Big', 'Top']:
            cap_label = 'caps hit/big/top ' + '/'.join(f'{caps[t]}x' for t in ('Hit', 'Big', 'Top'))
        else:
            cap_label = 'caps ' + ', '.join(f'{t} {c}x' for t, c in caps.items())
        print(f'\n[{status}] {pack}: price ${price}, run {run}, {len(allc)} SKUs, {sum(copies_by.values())} copies; '
              f'lowest ${min(vals) if vals else 0:.2f} ({(min(vals)/price*100) if vals else 0:.1f}%, floor {floor*100:.0f}%); '
              f'EV ${ev:.2f} ({evp:.1f}%); at or above price {gep:.1f}%; {cap_label}')
        print('    tier means: ' + ', '.join(f'{t} ${means[t]:.2f} ({copies_by[t]} copies)' for t in ODDS))
        for f in fails:
            print('    - ' + f)
    # Shared products vs stock (CTO decision, 24 Dec 2026): copies of one product may be split
    # across packs, as long as each physical copy is reserved to exactly one pack, i.e. per product
    # sum(copies_reserved across all packs) <= copies in stock (stock export "Total Qty").
    stock_path = sys.argv[2] if len(sys.argv) > 2 else STOCK_DEFAULT
    inactive = {pid for pid, p in config.items() if not p['live']}
    agg = defaultdict(int); packs_of = defaultdict(set); names = {}
    for r in rows:
        if r['pack'] in inactive:
            continue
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
        inactive_fail = False
        for pid in sorted(inactive):
            own = defaultdict(int)
            for r in rows:
                if r['pack'] == pid:
                    own[r['product_id']] += int(r['copies_reserved'])
            for k in sorted(own):
                if k not in stock or stock[k] is None or own[k] > stock[k]:
                    print(f'    - {pid} (not live): {k} reserved {own[k]}; stock {stock.get(k)}')
                    inactive_fail = True
        ok = not over and not missing and not unparsed and not inactive_fail
        print('Stock check: ' + ('PASS' if ok else 'FAIL'))
        stock_fail = not ok
    print('\nSummary')
    print(f'{"Pack":16} {"Price":>5} {"Run":>4} {"SKUs":>5} {"Copies":>6} {"Lowest":>8} {"Low%":>6} {"EV$":>8} {"EV%":>6} {">=price%":>8}  Result')
    for s in summary:
        print(f'{s[0]:16} {s[1]:>5} {s[2]:>4} {s[3]:>5} {s[4]:>6} {s[5]:>8.2f} {s[6]:>6.1f} {s[7]:>8.2f} {s[8]:>6.1f} {s[9]:>8.1f}  {s[10]}')
    nfail = sum(1 for s in summary if s[10] == 'FAIL')
    print(f'\nPacks failing: {nfail} of {len(summary)}; check failures: {fails_total}; products in more than one pool (allowed): {len(multi)}')
    print(f'products over-reserved vs stock: {len(over)}')
    return 1 if (nfail or stock_fail or unknown or misplaced or negative) else 0


def cli(argv):
    args = []
    config_path = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--config':
            if i + 1 >= len(argv):
                print('FAIL: --config needs a path')
                return 1
            config_path = argv[i + 1]
            i += 2
            continue
        if a.startswith('--config='):
            config_path = a.split('=', 1)[1]
        else:
            args.append(a)
        i += 1
    if len(args) > 2:
        print('FAIL: too many arguments')
        return 1
    previous = sys.argv
    try:
        sys.argv = [previous[0]] + args
        return main(args[0] if args else None, config_path)
    finally:
        sys.argv = previous


if __name__ == '__main__':
    sys.exit(cli(sys.argv[1:]))
