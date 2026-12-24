# Gate logs: preview/fixes-3, round 2 (after CTO review)

Branch `preview/fixes-3`, based on `main` at `729dbe7`. Content commit for this round: `8c48fc4`.
Gates were rerun locally on 24 Dec 2026, 18:24 to 18:28 Athens, after the CTO review changes:
- the share-image brand line was removed;
- the ban scan now excludes `gate-logs/` and `CHANGES.md`.

The round 1 logs (before the review) are kept in [round-1/](round-1/).

| Gate | Check | Result | Log |
|---|---|---|---|
| A | pool validator `tools/validate_pools.py tools/reserved_pools.csv` | PASS, exit 0. Packs failing: 0 of 11; check failures: 0; products over-reserved vs stock: 0 | [A_pools.txt](A_pools.txt) |
| A | builder validator `tools/validate_builder.py .` | PASS, exit 0. 11 published builds pass; 6 pools hidden | [A_builder.txt](A_builder.txt) |
| A | builder tests `tools/test_builder.py -v` | PASS, exit 0. 14 tests, OK | [A_tests.txt](A_tests.txt) |
| B | ban scan `tools/ban_scan.py .` (gate-logs/ and CHANGES.md excluded) | PASS. 654 hits, all accepted exceptions (see below) | [B_ban.txt](B_ban.txt) |
| C | 390x844 audit, 51 pages x EN/FR = 102 page views | PASS, exit 0. Cookie banner overlapping first screen: 0; sideways scroll: 0; tap targets under 44px: 0 | [C_mobile.txt](C_mobile.txt), [mobile_audit_fixes-3-r2.json](mobile_audit_fixes-3-r2.json) |
| C | fixes-3 content checks, rendered EN/FR at 1280px and 390px, plus share-image check | PASS, exit 0 | [C_content.txt](C_content.txt) |
| D | noindex and robots.txt | PASS. noindex on 51 of 51 HTML files; robots.txt `User-agent: *` / `Disallow: /` | [D_noindex_robots.txt](D_noindex_robots.txt) |
| E | secret scan, tree and history | PASS. Tree: 0 hits. History (58 commits, all refs): 0 hits | [E_secret.txt](E_secret.txt) |

Cookie-banner screenshots at 390px: `cookie-fixes-3-r2-{en,fr}-{index,pack-pokemon-5,build_index}.png`.
Share images: [share-image-en.png](share-image-en.png), [share-image-fr.png](share-image-fr.png), and for comparison [share-image-before-en.png](share-image-before-en.png).

## Gate B detail

With the new exclusions, `main` 729dbe7 has 652 hits and this branch has 654. The 2 extra hits are both listed false matches:
- `assets/reveal.js`: `.18+lvl*.05`, the sound constant restored in fixes-3 (".18 in code").
- `tools/BAN_SCAN.md`: "won't", in the list of known false matches.

All other hits are unchanged from main: official card and set names, the `buyback.html` filename in links, French "prix", README history, and listed false matches.

Because `gate-logs/` is now excluded, committing these logs no longer changes the scan result. The scan still reports 654 with the logs present.
