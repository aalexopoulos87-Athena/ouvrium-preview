#!/usr/bin/env python3
"""Scan site files for banned gambling/legal/brand terms (including 'ticket' with card-name exception)."""
import html, os, re, sys
from collections import defaultdict

root = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '.'

BANS = [
 ('win/won/winner', r'\b(win|wins|won|winner|winners|winning)\b'),
 ('gagner/gagné', r'\bgagn(er|é|es|ez|ant|ant\.?|ants|eur|eurs)\b'),
 ('prize / prix (prize)', r'\bprizes?\b|\bgros lots?\b|\blots? à gagner\b'),
 ('gamble / gambling / jeu de hasard', r'\bgambl\w*\b|jeux? de hasard|pari(s|er)?\b'),
 ('lottery / loterie', r'\blotter(y|ies)\b|\bloterie\b'),
 ('sweepstakes / tirage au sort', r'\bsweepstakes?\b|tirage au sort'),
 ('chance of / chance to', r'chance (to|of) win|chances? de gagner'),
 ('lucky / luck / chanceux', r'\bluck(y|ier|iest)?\b|\bchanceu(x|se)\b'),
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
 ('hit card', r'\bhit cards?\b'),
 ('18+', r'\b18\+|\b18 ans\b|\b18 or older\b'),
 ('carta magica', r'carta[\s_-]*magica'),
 ('ticket', r'\btickets?\b'),
]

# Official trading card names in catalog data that legitimately contain the word "Ticket"
CARD_NAME_EXCEPTIONS = {
    'ticket': [
        (os.path.normpath('assets/shop-data.js'), re.compile(r'Madolche Ticket\b', re.I)),
    ],
}

def is_exempt(ban_name, rel_path, text, start, end):
    rules = CARD_NAME_EXCEPTIONS.get(ban_name)
    if not rules:
        return False
    norm = os.path.normpath(rel_path)
    window = text[max(0, start - 60):min(len(text), end + 60)]
    for path_match, rx in rules:
        if norm == path_match and rx.search(window):
            return True
    return False

def scan_repo(scan_root):
    exts = ('.html', '.js', '.json', '.svg', '.txt', '.css', '.md', '.xml')
    hits = defaultdict(list)
    for dp, dn, fs in os.walk(scan_root):
        parts = os.path.relpath(dp, scan_root).split(os.sep)
        if '.git' in parts or 'gate-logs' in parts or 'graphify-out' in parts:
            continue
        for f in fs:
            if not f.endswith(exts):
                continue
            if f in ('CHANGES.md', 'BAN_SCAN.md'):
                continue
            p = os.path.join(dp, f)
            try:
                s = open(p, encoding='utf-8').read()
            except UnicodeDecodeError:
                continue
            s2 = html.unescape(s)
            rel = os.path.relpath(p, scan_root)
            for name, rx in BANS:
                for m in re.finditer(rx, s2, re.I):
                    if is_exempt(name, rel, s2, m.start(), m.end()):
                        continue
                    a, b = max(0, m.start()-60), min(len(s2), m.end()+40)
                    ctx = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '|', s2[a:b]))
                    hits[name].append((rel, m.group(0), ctx))
    return hits

if __name__ == '__main__':
    hits = scan_repo(root)
    for name, _ in BANS:
        L = hits.get(name, [])
        print(f'== {name}: {len(L)}')
        if '-v' in sys.argv:
            for rel, g, ctx in L:
                print(f'   {rel}: {ctx}')
    total = sum(len(v) for v in hits.values())
    print('total', total)
    if '--fail-on-hit' in sys.argv and total:
        sys.exit(1)
