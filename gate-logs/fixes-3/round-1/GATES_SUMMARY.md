# Gate logs: preview/fixes-3

Branch `preview/fixes-3`, based on `main` at `729dbe7`. Gates were run locally on 24 Dec 2026, 17:48 to 17:55 Athens, on the fixes-3 working tree (content commit `8ec530a`).

| Gate | Check | Result | Log |
|---|---|---|---|
| A | pool validator `tools/validate_pools.py tools/reserved_pools.csv` | PASS, exit 0. Packs failing: 0 of 11; check failures: 0; products over-reserved vs stock: 0 | [A_pools.txt](A_pools.txt) |
| A | builder validator `tools/validate_builder.py .` | PASS, exit 0. 11 published builds pass; 6 pools hidden | [A_builder.txt](A_builder.txt) |
| A | builder tests `tools/test_builder.py -v` | PASS, exit 0. 14 tests, OK | [A_tests.txt](A_tests.txt) |
| B | ban scan `tools/ban_scan.py .` | PASS. 674 hits in site files, all accepted exceptions (see below) | [B_ban.txt](B_ban.txt), [B_ban_with_gate_logs.txt](B_ban_with_gate_logs.txt) |
| C | 390x844 audit, 51 pages x EN/FR = 102 page views | PASS, exit 0. Cookie banner overlapping first screen: 0; sideways scroll: 0; tap targets under 44px: 0 | [C_mobile.txt](C_mobile.txt), [mobile_audit_fixes-3.json](mobile_audit_fixes-3.json) |
| C | fixes-3 content checks and earlier quick fixes, rendered EN/FR at 1280px and 390px | PASS, exit 0 | [C_content.txt](C_content.txt) |
| D | noindex and robots.txt | PASS. noindex on 51 of 51 HTML files; robots.txt `User-agent: *` / `Disallow: /` | [D_noindex_robots.txt](D_noindex_robots.txt) |
| E | secret scan, tree and history | PASS. Tree: 0 hits. History (56 commits, all refs): 0 hits | [E_secret.txt](E_secret.txt) |

Cookie-banner screenshots at 390px: `cookie-fixes-3-{en,fr}-{index,pack-pokemon-5,build_index}.png`.

## Gate B detail

Site files: total 674, compared with 672 on `main` 729dbe7. The only change is 18+: 1 -> 3.
- `assets/reveal.js`: `.18+lvl*.05`, the sound constant restored by this PR. It is the known false match ".18 in code".
- `CHANGES.md`: the fixes-3 history entry mentions `.18+lvl*.05`.

All other hits are unchanged from main: official card and set names, the `buyback.html` filename in links, French "prix", CHANGES/README history, and listed false matches.

Note: the ban scan also reads `.txt`, `.json` and `.md` files, so once the gate logs are committed, a scan of the whole repo also counts the terms quoted inside `gate-logs/`. Those hits are log text, not site copy. Site files outside `gate-logs/` stay at 674.
