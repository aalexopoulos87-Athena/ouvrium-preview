#!/usr/bin/env python3
"""Rarity glow: every collection, backdrop-preview and feed card shows its ACTUAL tier.
Usage: python3 tools/test_rarity_glow.py [--shots DIR]   (needs playwright and Chrome)"""
import functools, http.server, json, os, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
LABELS = {"grey": ("Floor", "Plancher"), "blue": ("Near", "Proche"), "purple": ("Hit", "Carte forte"),
          "gold": ("Big hit", "Gros hit"), "prism": ("Top tier", "Palier top")}
COLOURS = {"grey": "rgb(154, 163, 181)", "blue": "rgb(61, 139, 255)", "purple": "rgb(155, 92, 255)", "gold": "rgb(242, 193, 78)"}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % srv.server_address[1]

# Values deliberately run against the tiers: a Floor card is worth the most, a Top tier card the least.
CARDS = [{"name": "Card " + k, "set": "Test set", "game": "Pokémon", "value": v, "id": i, "tier": k, "pack": "Pokémon Pack $5",
          "ts": 1700000000000 - i, "status": "kept"}
         for i, (k, v) in enumerate([("blue", 3), ("grey", 900), ("prism", 1), ("purple", 2), ("gold", 4), ("mystery", 5)])]
fails = []
def check(ok, what):
    if not ok: fails.append(what)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if os.path.exists("/usr/bin/google-chrome") else p.chromium.launch()
    for name, vp in (("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 844})):
        ctx = b.new_context(viewport=vp)
        ctx.add_init_script("""localStorage.setItem('ouv_collection', %s); localStorage.setItem('ouv_age', '{"ok":true}'); localStorage.setItem('ouv_cookies', '{}')""" % json.dumps(json.dumps(CARDS)))
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "collection.html")
        page.wait_for_selector(".coll-card")
        got = page.eval_on_selector_all(".coll-card", """els => els.map(e => ({
            name: e.querySelector('.coll-name').textContent, cls: e.className,
            label: e.querySelector('.coll-tier') ? e.querySelector('.coll-tier [data-l=en]').textContent : null,
            fr: e.querySelector('.coll-tier') ? e.querySelector('.coll-tier [data-l=fr]').textContent : null,
            edge: getComputedStyle(e).borderTopColor }))""")
        check([g["name"] for g in got] == [c["name"] for c in CARDS], name + ": default order is newest, not by value: %s" % [g["name"] for g in got])
        for g in got:
            k = g["name"].split()[1]
            if k in LABELS:
                check((g["label"], g["fr"]) == LABELS[k], "%s: label for %s is %s" % (name, k, g["label"]))
                check("rg-" + k in g["cls"], name + ": edge class for " + k)
                if k in COLOURS: check(g["edge"] == COLOURS[k], "%s: colour for %s is %s" % (name, k, g["edge"]))
            else:
                check(g["label"] is None and " rg" not in g["cls"], name + ": unknown tier must get no label and no edge")
        for i, c in enumerate(CARDS[:5]):
            page.click('.coll-card[data-i="%d"]' % i)
            check(page.locator(".coll-detail-art.rg-" + c["tier"]).count() == 1, name + ": detail edge for " + c["tier"])
        page.click('.coll-card[data-i="2"]')
        if SHOTS:
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=os.path.join(SHOTS, "glow-collection-%s.png" % name), full_page=True)
        page.goto(BASE + "backdrops.html")
        page.wait_for_selector(".bd-coll-card")
        cards = page.eval_on_selector_all(".bd-coll-card", "els => els.map(e => [e.className, (e.querySelector('.rg-label [data-l=en]')||{}).textContent || null])")
        for cls, label in cards:
            ks = [k for k in LABELS if "rg-" + k in cls]
            check((len(ks) == 1 and label == LABELS[ks[0]][0]) or (not ks and label is None), name + ": backdrop preview card %s %s" % (cls, label))
        if SHOTS: page.locator("#bdPreview").screenshot(path=os.path.join(SHOTS, "glow-backdrop-preview-%s.png" % name))
        page.goto(BASE + "index.html")
        page.wait_for_selector("#feed .fi", state="attached")
        feed = page.eval_on_selector_all("#feed .fi", "els => els.map(e => [e.className, (e.querySelector('.rg-label [data-l=en]')||{}).textContent])")
        check(len(feed) > 0 and all(any("rg-" + k in cls and label == LABELS[k][0] for k in LABELS) for cls, label in feed), name + ": feed cards carry their tier")
        if SHOTS:
            page.add_style_tag(content=".feed-track{animation:none!important}")
            page.locator("#feed").screenshot(path=os.path.join(SHOTS, "glow-feed-%s.png" % name))
        check(not errors, name + ": page errors " + "; ".join(errors))
        ctx.close()
        if SHOTS:  # the built-in example data, with card art, as a first-time visitor sees it
            ctx = b.new_context(viewport=vp)
            ctx.add_init_script("""localStorage.setItem('ouv_age', '{"ok":true}'); localStorage.setItem('ouv_cookies', '{}')""")
            page = ctx.new_page()
            page.goto(BASE + "collection.html")
            page.wait_for_selector(".coll-card")
            page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
            page.wait_for_timeout(5000)
            page.locator("#collGrid").screenshot(path=os.path.join(SHOTS, "glow-example-%s.png" % name))
            ctx.close()
    b.close()
src = open(os.path.join(ROOT, "assets/rarity-glow.js"), encoding="utf-8").read() + open(os.path.join(ROOT, "assets/rarity-glow.css"), encoding="utf-8").read()
import re
check(not re.search(r"\b(win|wins|winner|winning|jackpot)\b|gagn", src, re.I), "no 'win' wording")
srv.shutdown()
for f in fails: print("FAIL", f)
print("rarity glow test:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(1 if fails else 0)
