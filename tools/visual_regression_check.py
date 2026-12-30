#!/usr/bin/env python3
"""Visual regression check: compares Dec 19 (e523314) vs PR head at 390 and 1440,
saves side-by-side composites, asserts restored art dimensions, and checks 0 overflow
across 320, 375, 390, 414, and 1440px viewports.

Usage:
  python3 tools/visual_regression_check.py [--before /workspace/drift-audit/e523314] [--after .] [--out /tmp/art-composites]
"""
import argparse, functools, http.server, os, socketserver, sys, threading
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

def start_server(directory):
    handler = functools.partial(QuietHandler, directory=os.path.abspath(directory))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port

def dismiss_gates(page):
    page.evaluate("""() => {
        try {
            localStorage.setItem('ouv_age_ok', '1');
            localStorage.setItem('ouv_age_19', '1');
            localStorage.setItem('ouv_cookie_ok', '1');
            localStorage.setItem('ouv_consent', 'essential');
        } catch(e) {}
        document.querySelectorAll('#ageGate, .age-gate, #cookieBanner, .cookie-banner, [data-age-gate], [data-cookie-banner]').forEach(el => el.remove());
        document.querySelectorAll('.rv').forEach(el => el.classList.add('in'));
    }""")
    # Click any visible 19+ / continue / accept buttons if still present
    for sel in [
        'button:has-text("I am 19")',
        'button:has-text("19 or older")',
        'button:has-text("Enter")',
        'button:has-text("Essential only")',
        'button:has-text("Accept")',
    ]:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=200):
                loc.click(timeout=500)
        except Exception:
            pass
    page.evaluate("document.querySelectorAll('.rv').forEach(el => el.classList.add('in'))")
    page.wait_for_timeout(250)

def make_composite(left_path, right_path, out_path, left_label, right_label):
    imL = Image.open(left_path).convert("RGB")
    imR = Image.open(right_path).convert("RGB")
    pad = 16
    bar = 36
    w = imL.width + imR.width + pad * 3
    h = max(imL.height, imR.height) + bar + pad * 2
    canvas = Image.new("RGB", (w, h), (12, 15, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), left_label, fill=(242, 193, 78))
    draw.text((pad * 2 + imL.width, 10), right_label, fill=(126, 226, 160))
    canvas.paste(imL, (pad, bar + pad))
    canvas.paste(imR, (pad * 2 + imL.width, bar + pad))
    canvas.save(out_path)

def shot_page(page, url, out_path, selector=None, full_page=True):
    page.goto(url, wait_until="networkidle", timeout=30000)
    dismiss_gates(page)
    page.wait_for_timeout(350)
    if selector:
        loc = page.locator(selector).first
        loc.scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        loc.screenshot(path=out_path)
    else:
        page.screenshot(path=out_path, full_page=full_page)

CONTAINMENT_JS = """(kind) => {
  const vw = window.innerWidth;
  const tol = 0.5;
  const errors = [];
  const fmt = b => [b.left, b.top, b.right, b.bottom].map(x => x.toFixed(1)).join(',');
  const inside = (a, b) => a.left >= b.left - tol && a.top >= b.top - tol &&
                           a.right <= b.right + tol && a.bottom <= b.bottom + tol;
  const innerBox = e => {
    const b = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {
      left: b.left + (parseFloat(cs.borderLeftWidth) || 0),
      top: b.top + (parseFloat(cs.borderTopWidth) || 0),
      right: b.right - (parseFloat(cs.borderRightWidth) || 0),
      bottom: b.bottom - (parseFloat(cs.borderBottomWidth) || 0)
    };
  };
  const tiles = kind === 'lineup'
    ? [...document.querySelectorAll('#lineup .drop')]
    : [...document.querySelectorAll('.pack-tile .art')];
  tiles.forEach((tile, i) => {
    const id = '#' + (i + 1);
    const item = kind === 'lineup' ? tile.querySelector('.drop-pop img.off-card') : tile.querySelector('.foil-pack');
    if (!item) { errors.push(id + ': missing artwork'); return; }
    const a = item.getBoundingClientRect();
    const t = kind === 'lineup' ? tile.getBoundingClientRect() : innerBox(tile);
    if (!a.width || !a.height) errors.push(id + ': artwork has no size');
    if (!inside(a, t)) errors.push(id + ': artwork [' + fmt(a) + '] outside container [' + fmt(t) + ']');
    // The page scrolls vertically; check horizontal viewport bounds and vertical document bounds.
    if (kind === 'lineup') {
      if (a.left < -tol || a.right > vw + tol ||
          a.top + scrollY < -tol || a.bottom + scrollY > document.documentElement.scrollHeight + tol)
        errors.push(id + ': card back [' + fmt(a) + '] outside viewport/document (width ' + vw + ')');
    } else {
      for (let el = item.parentElement; el && el !== document.documentElement; el = el.parentElement) {
        const cs = getComputedStyle(el);
        const b = innerBox(el);
        const cx = cs.overflowX !== 'visible' && (a.left < b.left - tol || a.right > b.right + tol);
        const cy = cs.overflowY !== 'visible' && (a.top < b.top - tol || a.bottom > b.bottom + tol);
        if (cx || cy || (cs.clipPath && cs.clipPath !== 'none'))
          errors.push(id + ': foil clipped by ' + String(el.className || el.tagName));
      }
    }
  });
  return {count: tiles.length, errors: errors};
}"""

def check_containment(page, kind, vw, failures):
    page.evaluate("""() => {
      if (!document.getElementById('containment-no-transition')) {
        const st = document.createElement('style');
        st.id = 'containment-no-transition';
        st.textContent = '.drop, .drop *, .pack-tile, .pack-tile *{transition:none!important}';
        document.head.appendChild(st);
      }
      document.querySelectorAll('.rv').forEach(e => e.classList.add('in'));
    }""")
    page.mouse.move(0, 0)
    page.wait_for_timeout(100)
    results = [("rest", page.evaluate(CONTAINMENT_JS, kind))]
    selector = "#lineup .drop" if kind == "lineup" else ".pack-tile"
    loc = page.locator(selector).first
    if loc.count():
        loc.scroll_into_view_if_needed()
        loc.hover()
        page.wait_for_timeout(100)
        results.append(("hover", page.evaluate(CONTAINMENT_JS, kind)))
        page.mouse.move(0, 0)
    for state, res in results:
        print(f"ASSERT {vw} {kind} containment ({state}): {res['count']} tiles, {len(res['errors'])} error(s)")
        if res["count"] != 11:
            failures.append(f"{kind} containment @ {vw}px ({state}): expected 11 tiles, got {res['count']}")
        for e in res["errors"]:
            failures.append(f"{kind} containment @ {vw}px ({state}): {e}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default="/workspace/drift-audit/e523314")
    ap.add_argument("--after", default=".")
    ap.add_argument("--out", default="/workspace/ouvrium-build/art-restore-composites")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    srv_before, port_before = start_server(args.before)
    srv_after, port_after = start_server(args.after)
    failures = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            targets = [
                ("home", "index.html", None, True),
                ("brands", "index.html", "#brands", False),
                ("packs", "packs.html", None, True),
                ("pack-pokemon-25", "pack-pokemon-25.html", None, True),
            ]
            for vw, vh in [(390, 844), (1440, 900)]:
                ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)
                page = ctx.new_page()
                for name, path, sel, fp in targets:
                    pL = os.path.join(args.out, f"_before_{name}_{vw}.png")
                    pR = os.path.join(args.out, f"_after_{name}_{vw}.png")
                    out = os.path.join(args.out, f"composite-{name}-{vw}.png")
                    shot_page(page, f"http://127.0.0.1:{port_before}/{path}", pL, sel, fp)
                    shot_page(page, f"http://127.0.0.1:{port_after}/{path}", pR, sel, fp)
                    make_composite(pL, pR, out, f"Dec 19 (e523314) - {name} @ {vw}px", f"PR Head (art-restore) - {name} @ {vw}px")
                    os.remove(pL)
                    os.remove(pR)
                    print(f"SAVED {out}")
                ctx.close()

            # === Assertions on PR head ===
            # 1. Desktop (1440) assertions on index.html
            ctx1440 = browser.new_context(viewport={"width": 1440, "height": 900})
            pg = ctx1440.new_page()
            pg.goto(f"http://127.0.0.1:{port_after}/index.html", wait_until="networkidle")
            dismiss_gates(pg)
            m1440 = pg.evaluate("""() => {
                const sp = document.querySelector('#spotlight .sp.sp-static');
                const sph = sp ? parseFloat(getComputedStyle(sp.querySelector('.sp-h')).fontSize) : 0;
                const spImg = sp ? sp.querySelector('.sp-char') : null;
                const spRect = sp ? sp.getBoundingClientRect() : null;
                const bcs = [...document.querySelectorAll('#brands .bc')];
                const bcLoaded = bcs.filter(b => { const i = b.querySelector('.bc-char'); return i && i.complete && i.naturalWidth > 0; }).length;
                const drops = document.querySelectorAll('#lineup .drop').length;
                const foils = document.querySelectorAll('#lineup .drop-pop img.off-card[src*="cardback-ouvrium.svg"]').length;
                const wks = document.querySelectorAll('.h3-week .wk').length;
                return {
                    spVisible: !!(sp && spRect && spRect.height > 200),
                    spFontSize: sph,
                    spImgW: spImg ? spImg.naturalWidth : 0,
                    bcCount: bcs.length,
                    bcLoaded,
                    drops,
                    foils,
                    wks,
                };
            }""")
            print("ASSERT 1440 home:", m1440)
            if not m1440["spVisible"] or m1440["spFontSize"] < 48 or m1440["spImgW"] <= 0:
                failures.append(f"Item 1 spotlight failed: {m1440}")
            if m1440["bcCount"] != 6 or m1440["bcLoaded"] != 6:
                failures.append(f"Item 2 brand cards failed: {m1440}")
            if m1440["drops"] != 11 or m1440["foils"] != 11:
                failures.append(f"Item 3 lineup drops failed: {m1440}")
            if m1440["wks"] != 7:
                failures.append(f"Item 7 week strip failed: {m1440}")

            # 2. Desktop (1440) packs.html assertions
            pg.goto(f"http://127.0.0.1:{port_after}/packs.html", wait_until="networkidle")
            dismiss_gates(pg)
            mpks = pg.evaluate("""() => {
                const arts = [...document.querySelectorAll('.pack-tile .art')];
                return { count: arts.length, minH: Math.min(...arts.map(a => a.getBoundingClientRect().height)) };
            }""")
            print("ASSERT 1440 packs:", mpks)
            if mpks["count"] != 11 or mpks["minH"] < 180:
                failures.append(f"Item 6 packs.html art areas failed: {mpks}")

            # 3. Desktop (1440) Item B reveal card size assertion on pack-pokemon-25.html
            pg.goto(f"http://127.0.0.1:{port_after}/pack-pokemon-25.html", wait_until="networkidle")
            dismiss_gates(pg)
            pg.evaluate("""() => {
                const btn = document.querySelector('#tearBtn, #openBtn, button[data-open], .stage button');
                if (btn) btn.click();
            }""")
            pg.wait_for_timeout(1200)
            mrev = pg.evaluate("""() => {
                const st = document.querySelector('.stage');
                const hit = document.querySelector('.stage .flip.hit, .stage .flip');
                return {
                    stageH: st ? Math.round(st.getBoundingClientRect().height) : 0,
                    hitW: hit ? Math.round(hit.getBoundingClientRect().width) : 0,
                    hitH: hit ? Math.round(hit.getBoundingClientRect().height) : 0,
                    fxLive: st ? st.classList.contains('fx-live') : false,
                };
            }""")
            print("ASSERT 1440 reveal (Item B):", mrev)
            if mrev["stageH"] < 760:
                failures.append(f"Item B desktop stage height too small: {mrev}")
            if mrev["hitW"] > 0 and not (220 <= mrev["hitW"] <= 260 and 310 <= mrev["hitH"] <= 355):
                failures.append(f"Item B desktop reveal card size out of target ~236x331: {mrev}")
            ctx1440.close()

            # 4. Mobile (390) Item A hero art width assertion
            ctx390 = browser.new_context(viewport={"width": 390, "height": 844})
            pg390 = ctx390.new_page()
            pg390.goto(f"http://127.0.0.1:{port_after}/index.html", wait_until="networkidle")
            dismiss_gates(pg390)
            mhero = pg390.evaluate("""() => {
                const vids = [...document.querySelectorAll('.hp .hp-art video')];
                return vids.map(v => Math.round(v.getBoundingClientRect().width));
            }""")
            print("ASSERT 390 hero art widths (Item A):", mhero)
            if not mhero or min(mhero) < 126:
                failures.append(f"Item A mobile hero art width < 126px (target ~136px): {mhero}")
            mspot390 = pg390.evaluate("""() => {
                const box = e => { const b = e.getBoundingClientRect(); return {t:b.top+scrollY, b:b.bottom+scrollY, l:b.left, r:b.right}; };
                const sp = document.querySelector('.sp.sp-static');
                const ch = sp.querySelector('.sp-char');
                const art = sp.querySelector('.sp-art');
                const next = document.querySelector('#lineup');
                const S = box(sp), C = box(ch), N = box(next);
                const clippedBy = [];
                let el = ch.parentElement;
                while (el) {
                  const cs = getComputedStyle(el);
                  if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') clippedBy.push(String(el.className || el.tagName));
                  el = el.parentElement;
                }
                return {
                  panel: S, char: C, nextTop: N.t,
                  bottomInside: C.b <= S.b + 1,
                  sidesInside: C.l >= S.l - 1 && C.r <= S.r + 1,
                  overlapsNext: C.b > N.t + 1,
                  liftedAboveFrame: C.t < S.t - 8,
                  artOverflow: getComputedStyle(art).overflow,
                  clippedBy,
                };
            }""")
            print("ASSERT 390 spotlight containment:", mspot390)
            if (not mspot390["bottomInside"] or not mspot390["sidesInside"] or mspot390["overlapsNext"]
                    or not mspot390["liftedAboveFrame"] or mspot390["artOverflow"] != "visible" or mspot390["clippedBy"]):
                failures.append(f"Mobile spotlight character clipped, not lifted, or overlapping next section: {mspot390}")
            ctx390.close()

            # 4b. Spotlight character stays inside the panel bottom and does not overlap the next section (1440)
            ctxs = browser.new_context(viewport={"width": 1440, "height": 900})
            pgs = ctxs.new_page()
            pgs.goto(f"http://127.0.0.1:{port_after}/index.html", wait_until="networkidle")
            dismiss_gates(pgs)
            mspot1440 = pgs.evaluate("""() => {
                const box = e => { const b = e.getBoundingClientRect(); return {t:b.top+scrollY, b:b.bottom+scrollY, l:b.left, r:b.right}; };
                const sp = document.querySelector('.sp.sp-static');
                const ch = sp.querySelector('.sp-char');
                const next = document.querySelector('#lineup');
                const S = box(sp), C = box(ch), N = box(next);
                const cards = [...document.querySelectorAll('#lineup .drop')].map(box);
                const hitsCard = cards.some(k => !(C.r <= k.l || C.l >= k.r || C.b <= k.t || C.t >= k.b));
                return {
                  panel: S, char: C, nextTop: N.t,
                  bottomInside: C.b <= S.b + 1,
                  sidesInside: C.l >= S.l - 1 && C.r <= S.r + 1,
                  overlapsNext: C.b > N.t + 1,
                  hitsLineupCard: hitsCard,
                  topBreakout: +(S.t - C.t).toFixed(1),
                };
            }""")
            print("ASSERT 1440 spotlight containment:", mspot1440)
            if (not mspot1440["bottomInside"] or not mspot1440["sidesInside"]
                    or mspot1440["overlapsNext"] or mspot1440["hitsLineupCard"]):
                failures.append(f"Desktop spotlight character falls below the panel or overlaps the lineup: {mspot1440}")
            ctxs.close()

            # 5. Zero horizontal overflow across 320, 375, 390, 414, 1440
            overflow_pages = ["index.html", "packs.html", "pack-pokemon-25.html", "collection.html", "backdrops.html", "verify.html"]
            for vw in [320, 375, 390, 414, 1440]:
                ctx = browser.new_context(viewport={"width": vw, "height": 844})
                p2 = ctx.new_page()
                for op in overflow_pages:
                    p2.goto(f"http://127.0.0.1:{port_after}/{op}", wait_until="networkidle")
                    dismiss_gates(p2)
                    sw = p2.evaluate("document.documentElement.scrollWidth")
                    if sw > vw:
                        failures.append(f"OVERFLOW {op} @ {vw}px: scrollWidth={sw}")
                    if op == "index.html":
                        check_containment(p2, "lineup", vw, failures)
                    elif op == "packs.html":
                        check_containment(p2, "packs", vw, failures)
                ctx.close()
            print(f"ASSERT overflow check across {len(overflow_pages)} pages x 5 viewports done.")
            browser.close()
    finally:
        srv_before.shutdown()
        srv_after.shutdown()

    if failures:
        print("VISUAL REGRESSION CHECK: FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("VISUAL REGRESSION CHECK: PASS")

if __name__ == "__main__":
    main()
