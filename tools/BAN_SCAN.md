# Ban scan (`tools/ban_scan.py`)

Gate B of the preview publish checks. It scans the site for the banned wording listed in `BANS` in `tools/ban_scan.py`, in EN and FR.

```
python3 tools/ban_scan.py .        # totals per term
python3 tools/ban_scan.py . -v     # totals plus each hit with its file and surrounding text
```

The scan always exits 0. Gate B passes when every hit is an accepted exception. The accepted exceptions are:
- official card and set names;
- the trade-in page filename in links (the trade-in page);
- the French word for "price";
- README history;
- the listed false matches: "won't", ".18" in code, "purchases".

## Exclusions (from preview/fixes-3, CTO decision, 24 Dec 2026)

- `gate-logs/`: gate logs quote banned terms and totals, so scanning them counts hits that are not site copy.
- `CHANGES.md`: the change history, not site copy.

README.md and the files in `tools/` are still scanned. This document avoids listing the banned terms itself, so it adds no hits.

## Preview sprint, 25 Dec 2026

- Two terms were added to the scan: the old name for the buyer's card area (EN and FR), and the English phrase for the last face-down card in the reveal.
- Legal, 25 Dec 2026: the French name of the Hit tier is cleared, and the French for "top card" is allowed retail wording, so neither is scanned.
- Accepted exceptions for the old area name:
  - terms.html: "storage in our ..." / "entreposage dans notre ...", physical safekeeping (Legal).
  - "Dragon ...", an official Pokémon set name in the card data.
- The buyer's area is "My collection" / "Ma collection" in the nav and UI. The old page address redirects to collection.html.
