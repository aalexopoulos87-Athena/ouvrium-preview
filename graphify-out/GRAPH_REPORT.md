# Graph Report - validator-config  (2026-12-30)

## Corpus Check
- 92 files · ~394,800 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 4, .csv 2)

## Summary
- 432 nodes · 753 edges · 47 communities (18 shown, 29 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 23 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6785047c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Ouvrium preview: change log
- json
- test_builder.py
- reveal.js
- ValidatePoolsTest
- shop.js
- gen_verifier_vectors.mjs
- initCollection
- attach
- engine.js
- app.js
- builder-core.js
- credit.js
- builder.js
- demo-novalue.js
- demo.js
- 2026-11-16: store credit wallet, pay with credit, shop singles (preview)
- Ouvrium preview
- Ban scan (`tools/ban_scan.py`)
- creditpage.js
- gates.js
- verify.js
- draw
- validate_pools.py

## God Nodes (most connected - your core abstractions)
1. `ValidatePoolsTest` - 38 edges
2. `pool_builds()` - 11 edges
3. `template_pool()` - 11 edges
4. `main()` - 10 edges
5. `main()` - 9 edges
6. `build()` - 9 edges
7. `renderCart()` - 9 edges
8. `attach()` - 9 edges
9. `write_csv()` - 8 edges
10. `onCard()` - 8 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `pool_builds()`  [EXTRACTED]
  tools/build_builder.py → tools/builder_core.py
- `main()` --calls--> `bands()`  [EXTRACTED]
  tools/validate_builder.py → tools/builder_core.py
- `main()` --calls--> `round_cent()`  [EXTRACTED]
  tools/validate_builder.py → tools/builder_core.py

## Import Cycles
- None detected.

## Communities (47 total, 29 thin omitted)

### Community 0 - "Ouvrium preview: change log"
Cohesion: 0.03
Nodes (57): 2026-11-16 (b): shop modelled on the store's storefront preview, 2026-11-16 (c): front page v3, PAX-style drop calendar, 2026-11-16 (d): brand card art, pop-out characters, day-of-week spotlight, 2026-11-16 (e): official card images in the brand cards and spotlight; version-tagged CSS/JS, 2026-11-16 (f): drop-in slot for licensed official character art; version tags bumped, 2026-11-16 (g): Pokémon pack showcase, Monday spotlight official card art, Charizard layout, version tags, 2026-11-16 (h): Monday spotlight illustration restored; robots.txt, 2026-11-17 (a): approved daily spotlights live (Mon / Tue / Wed / Sun) (+49 more)

### Community 1 - "json"
Cohesion: 0.06
Nodes (21): decode_frames(), edge_stats(), probe(), load_stock(), main(), pick_representatives(), blob(), git() (+13 more)

### Community 2 - "test_builder.py"
Cohesion: 0.11
Nodes (17): bands(), best_window(), build(), candidates(), check_build(), pool_builds(), round_cent(), tiers_at() (+9 more)

### Community 3 - "reveal.js"
Cohesion: 0.11
Nodes (33): A(), aimAt(), askGyro(), brandBurst(), brandShape(), buzz(), cueStage(), dealCards() (+25 more)

### Community 4 - "ValidatePoolsTest"
Cohesion: 0.15
Nodes (4): read_csv(), synthetic(), ValidatePoolsTest, write_csv()

### Community 5 - "shop.js"
Cohesion: 0.28
Nodes (15): add(), chips(), doneHTML(), filtered(), gameId(), handle(), hero(), list() (+7 more)

### Community 6 - "gen_verifier_vectors.mjs"
Cohesion: 0.15
Nodes (7): demo, draws, engineCommit, seeds(), streams, vector(), versions

### Community 7 - "initCollection"
Cohesion: 0.24
Nodes (11): backdropPicture(), collectionCards(), initBackdrops(), initCollection(), chip(), drawDetail(), drawFilters(), drawGrid() (+3 more)

### Community 8 - "attach"
Cohesion: 0.35
Nodes (10): attach(), hide(), layout(), line(), overlayId(), playSprite(), showPoster(), start() (+2 more)

### Community 9 - "engine.js"
Cohesion: 0.29
Nodes (4): canonicalJson(), drawFromSeeds(), RollStream, seedBytes()

### Community 10 - "app.js"
Cohesion: 0.24
Nodes (4): esc(), initFeed(), initGdPackLoops(), supportsWebmAlpha()

### Community 11 - "builder-core.js"
Cohesion: 0.44
Nodes (8): bands(), bestWindow(), build(), candidates(), checkBuild(), inBand(), roundCent(), tiersAt()

### Community 12 - "credit.js"
Cohesion: 0.36
Nodes (7): badge(), changed(), commit(), refresh(), render(), set(), split()

### Community 13 - "builder.js"
Cohesion: 0.57
Nodes (6): detail(), money(), moneyShort(), pct(), poolStatus(), render()

### Community 18 - "2026-11-16: store credit wallet, pay with credit, shop singles (preview)"
Cohesion: 0.50
Nodes (4): 2026-11-16: store credit wallet, pay with credit, shop singles (preview), Edited files (additive only), New files, Unchanged

### Community 19 - "Ouvrium preview"
Cohesion: 0.50
Nodes (3): Ouvrium preview, Standing rules, v2 (16 Nov 2026): themed packs, benchmarked odds, staged reveal

### Community 20 - "Ban scan (`tools/ban_scan.py`)"
Cohesion: 0.50
Nodes (3): Ban scan (`tools/ban_scan.py`), Exclusions (from preview/fixes-3, CTO decision, 24 Dec 2026), Preview sprint, 25 Dec 2026

### Community 46 - "validate_pools.py"
Cohesion: 0.24
Nodes (11): cli(), ConfigError, load_config(), bad(), load_pools(), main(), number(), read_pool() (+3 more)

## Knowledge Gaps
- **29 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ValidatePoolsTest` connect `ValidatePoolsTest` to `json`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._
- **Should `Ouvrium preview: change log` be split into smaller, more focused modules?**
  _Cohesion score 0.034482758620689655 - nodes in this community are weakly interconnected._
- **Why does `Ouvrium preview: change log` connect `Ouvrium preview: change log` to `2026-11-16: store credit wallet, pay with credit, shop singles (preview)`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.055905220288781934 - nodes in this community are weakly interconnected._
- **Why does `write_csv()` connect `ValidatePoolsTest` to `json`, `validate_pools.py`?**
  _High betweenness centrality (0.006) - this node is a cross-community bridge._
- **Should `test_builder.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11470985155195682 - nodes in this community are weakly interconnected._
- **Should `reveal.js` be split into smaller, more focused modules?**
  _Cohesion score 0.11095305832147938 - nodes in this community are weakly interconnected._