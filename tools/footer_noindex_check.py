#!/usr/bin/env python3
"""Check that all 54 HTML pages carry the current footer (Ouvrium entity, 19+, not-affiliated line)
and the noindex meta tag, and that robots.txt disallows indexing."""
import glob, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else "."
htmls = sorted(glob.glob(os.path.join(root, "**", "*.html"), recursive=True))
htmls = [f for f in htmls if ".git" not in f.split(os.sep) and "gate-logs" not in f.split(os.sep)]

NOINDEX_RE = re.compile(r'<meta\s+name="robots"\s+content="noindex,\s*nofollow"', re.I)
REDIR_RE = re.compile(r'http-equiv="refresh"', re.I)
ENTITY_STR = "Ontario Inc. operating as Ouvrium"
NOT_AFFIL_STR = "Ouvrium is not affiliated with or endorsed by the owners of the games shown."

failures = []
full_count = 0
redir_count = 0

for f in htmls:
    rel = os.path.relpath(f, root)
    s = open(f, encoding="utf-8").read()
    is_redir = bool(REDIR_RE.search(s))
    missing = []
    if not NOINDEX_RE.search(s):
        missing.append("noindex")
    if NOT_AFFIL_STR not in s:
        missing.append("not-affiliated")
    if is_redir:
        redir_count += 1
    else:
        full_count += 1
        if ENTITY_STR not in s:
            missing.append("ouvrium-entity")
        if "19+" not in s:
            missing.append("19+")
    if missing:
        failures.append((rel, missing))

robots_path = os.path.join(root, "robots.txt")
robots_ok = os.path.isfile(robots_path) and "Disallow: /" in open(robots_path, encoding="utf-8").read()
if not robots_ok:
    failures.append(("robots.txt", ["Disallow: /"]))

print(f"footer_noindex_check: scanned {len(htmls)} HTML pages ({full_count} full pages, {redir_count} redirect stubs) + robots.txt")
print(f"  - noindex meta tag: {len(htmls) - sum(1 for _, m in failures if 'noindex' in m)}/{len(htmls)}")
print(f"  - not-affiliated line: {len(htmls) - sum(1 for _, m in failures if 'not-affiliated' in m)}/{len(htmls)}")
print(f"  - Ouvrium entity line (full pages): {full_count - sum(1 for _, m in failures if 'ouvrium-entity' in m)}/{full_count}")
print(f"  - 19+ notice (full pages): {full_count - sum(1 for _, m in failures if '19+' in m)}/{full_count}")
print(f"  - robots.txt Disallow: /: {'OK' if robots_ok else 'MISSING'}")

if failures:
    for rel, missing in failures:
        print(f"FAIL {rel}: missing {', '.join(missing)}")
    sys.exit(1)
print("footer_noindex_check: PASS (all 54 pages + robots.txt)")
