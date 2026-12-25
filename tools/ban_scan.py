#!/usr/bin/env python3
"""Ban-list scan over the whole generated site (EN + FR), including buyback, chase, Prismatic, house edge.

Usage: python3 tools/ban_scan.py <site_dir> [-v]

Excluded since preview/fixes-3 (CTO decision, 24 Dec 2026): the gate-logs/ folder and every file named
CHANGES.md. Gate logs quote ban-list terms and totals, and CHANGES.md is the change history; neither is
site copy. README.md and tools/ are still scanned. See tools/BAN_SCAN.md."""
import os, re, sys, html
from collections import defaultdict
root = sys.argv[1]
BANS = [
 ('win/wins/won/winning/winner', r'\b(win|wins|won|winning|winnings|winner|winners)\b'),
 ('gagner/gagné variants', r'\bgagn\w*'),
 ('prize(s)', r'\bprizes?\b'),
 ('prix', r'\bprix\b'),
 ('lot(s)/gros lot', r'\b(lots?|gros lot)\b'),
 ('chase', r'\bchas(e|es|ed|ing)\b'),
 ('vedette', r'\bvedettes?\b'),
 ('house edge / avantage maison', r'house[- ]edge|avantage (de la )?maison'),
 ('jackpot', r'\bjackpots?\b'),
 ('bet/betting', r'\b(bet|bets|betting|bettor)\b'),
 ('pari(s/er)', r'\bparis?\b|\bparier\b|\bpariez\b'),
 ('odds of winning', r'odds of winning|chances de gagner'),
 ('cash out', r'cash[- ]?out'),
 ('near-miss / quasi-gain', r'near[- ]miss|quasi[- ]gains?'),
 ('buyback / rachat', r'\bbuy[- ]?backs?\b|\brachats?\b'),
 ('sell-back / revente / revendre', r'\bsell[- ]?backs?\b|\bsold back\b|\bsell (it |any \w+ |a \w+ card )?back\b|\brevente\b|\brevendr?e?s?\b|\brevendue?s?\b'),
 ('Prismatic / Prismatique', r'\bprismatiques?\b|\bprismatic\b'),
 ('vault / coffre', r'\bvaults?\b|\bcoffres?\b'),
 ('hit card / carte forte / carte top', r'\bhit cards?\b|\bcartes? fortes?\b|\bcartes? top\b'),
 ('18+', r'\b18\+|\b18 ans\b|\b18 or older\b'),
]
exts = ('.html', '.js', '.json', '.svg', '.txt', '.css', '.md', '.xml')
hits = defaultdict(list)
for dp, dn, fs in os.walk(root):
    if '.git' in dp.split(os.sep):
        continue
    if 'gate-logs' in os.path.relpath(dp, root).split(os.sep):
        continue  # gate logs quote ban-list terms; not site copy
    for f in fs:
        if not f.endswith(exts):
            continue
        if f == 'CHANGES.md':
            continue  # change history; not site copy
        p = os.path.join(dp, f)
        try:
            s = open(p, encoding='utf-8').read()
        except UnicodeDecodeError:
            continue
        s2 = html.unescape(s)
        rel = os.path.relpath(p, root)
        for name, rx in BANS:
            for m in re.finditer(rx, s2, re.I):
                a, b = max(0, m.start()-60), min(len(s2), m.end()+40)
                ctx = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '|', s2[a:b]))
                hits[name].append((rel, m.group(0), ctx))
for name, _ in BANS:
    L = hits.get(name, [])
    print(f'== {name}: {len(L)}')
    if '-v' in sys.argv:
        for rel, g, ctx in L:
            print(f'   {rel}: {ctx}')
print('total', sum(len(v) for v in hits.values()))
