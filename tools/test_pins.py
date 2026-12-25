#!/usr/bin/env python3
"""Pinned and recently opened packs (localStorage).
Usage: python3 tools/test_pins.py [--shots DIR]   (needs playwright and Chrome)"""
import functools, http.server, json, os, re, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % srv.server_address[1]
fails = []
def check(ok, what):
    if not ok: fails.append(what)
pinned = lambda p: p.eval_on_selector_all("#pinnedRow .pin-wrap", "e => e.map(x => x.dataset.pack)")
recent = lambda p: p.eval_on_selector_all("#recentRow .recent-chip", "e => e.map(x => x.dataset.pack)")
order = lambda p: p.eval_on_selector_all("#lineup > .grid .pin-wrap", "e => e.map(x => x.dataset.pack)")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if os.path.exists("/usr/bin/google-chrome") else p.chromium.launch()
    for name, vp in (("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 844})):
        ctx = b.new_context(viewport=vp, reduced_motion="reduce")
        ctx.add_init_script("""localStorage.setItem('ouv_age', '{"ok":true}'); localStorage.setItem('ouv_cookies', '{}')""")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "packs.html")
        page.wait_for_selector(".pin-btn")
        start = order(page)
        check(len(start) == 11 and not page.locator("#pinnedRow").is_visible() and not page.locator("#recentRow").is_visible(), name + ": clean start")
        for pid in ("yugioh-10", "pokemon-5"):
            page.click('.pin-wrap[data-pack="%s"] .pin-btn' % pid)
        check(pinned(page) == ["yugioh-10", "pokemon-5"], name + ": pinned %s" % pinned(page))
        page.reload(); page.wait_for_selector("#pinnedRow .pin-wrap")
        check(pinned(page) == ["yugioh-10", "pokemon-5"], name + ": pins survive a reload")
        check(sorted(order(page) + pinned(page)) == sorted(start), name + ": no tile lost or doubled")
        page.click('.pin-wrap[data-pack="yugioh-10"] .pin-btn')
        check(pinned(page) == ["pokemon-5"] and order(page) == [x for x in start if x != "pokemon-5"], name + ": unpin puts it back in place")
        # open two demo packs: visiting a page alone records nothing
        page.goto(BASE + "pack-gundam-5.html")
        page.goto(BASE + "packs.html"); page.wait_for_selector(".pin-btn")
        check(recent(page) == [], name + ": a visit is not an opening")
        for pid in ("gundam-5", "onepiece-25", "gundam-5"):
            page.goto(BASE + "pack-%s.html" % pid)
            page.wait_for_selector("#tearBtn")
            page.wait_for_timeout(300)
            page.click("#skip")
            page.wait_for_function("JSON.parse(localStorage.getItem('ouv_recent_packs')||'[]')[0] === '%s'" % pid)
        page.goto(BASE + "packs.html"); page.wait_for_selector("#recentRow .recent-chip")
        check(recent(page) == ["gundam-5", "onepiece-25"], name + ": most recent first, no doubles: %s" % recent(page))
        text = page.locator("#pinArea").text_content()
        check(not re.search(r"hot streak|streak|due for|lucky|série chanceuse|\bwin|gagn", text, re.I), name + ": no streak or 'due' wording")
        check(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), name + ": no horizontal scroll")
        if SHOTS:
            page.evaluate("document.querySelector('#lineup').scrollIntoView(); window.scrollBy(0, -90)")
            page.wait_for_timeout(800)
            page.screenshot(path=os.path.join(SHOTS, "pins-%s.png" % name))
        page.goto(BASE + "packs.html?lang=fr"); page.wait_for_selector("#recentRow .recent-chip")
        check("Ouverts récemment" in page.locator("#recentRow > h3").inner_text() and "Épinglés" in page.locator("#pinnedRow > h3").inner_text(), name + ": French")
        if SHOTS:
            page.evaluate("document.querySelector('#lineup').scrollIntoView(); window.scrollBy(0, -90)")
            page.screenshot(path=os.path.join(SHOTS, "pins-fr-%s.png" % name))
        page.click(".recent-clear")
        check(recent(page) == [] and not page.locator("#recentRow").is_visible(), name + ": clear")
        page.evaluate("localStorage.setItem('ouv_pinned_packs', JSON.stringify(['<img src=x>', 5, 'nope']))")
        page.reload(); page.wait_for_selector(".pin-btn")
        check(pinned(page) == [] and order(page) == start, name + ": junk in storage is ignored")
        check(not errors, name + ": page errors " + "; ".join(errors))
        ctx.close()
    b.close()
src = open(os.path.join(ROOT, "assets/pins.js"), encoding="utf-8").read()
check(not re.search(r"hot streak|due for|fetch\(|XMLHttpRequest", src, re.I), "no streak labels, no network calls")
srv.shutdown()
for f in fails: print("FAIL", f)
print("pinned and recent test:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(1 if fails else 0)
