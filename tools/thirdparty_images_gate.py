#!/usr/bin/env python3
"""Pre-launch gate: blocks launch while any shipped image is loaded from an absolute or protocol-relative URL.

Usage: python3 tools/thirdparty_images_gate.py [root] [--json OUT]
Only same-origin relative paths (and inline data: images) pass. Normal navigation links are ignored.
Exit 1 if any external image reference is found.
"""
import argparse, bisect, html, json, os, posixpath, re, sys
from collections import Counter, defaultdict
from pathlib import Path

SKIP_DIRS = {".git", "gate-logs", "graphify-out", "__pycache__", "node_modules"}
EXT = {".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg"}
MEDIA_EXT = r"(?:png|jpe?g|jfif|webp|gif|svg|avif|apng|bmp|ico|tiff?|webm|mp4|mov|m4v|ogv)"
IMAGE_KEYS = {
    "img", "imgs", "image", "images", "src", "srcset", "imagesrcset", "poster", "thumb", "thumbnail",
    "thumbnails", "art", "artwork", "cardart", "picture", "pic", "photo", "icon", "logo", "avatar",
    "background", "backgroundimage", "bg", "cover", "motif", "sprite", "host", "hosts", "cdn", "base",
    "baseurl", "imagebase", "imagehost", "cdnurl", "webp", "png", "front", "imageurl", "imgurl",
    "imagesrc", "imgsrc", "datasrc", "arturl", "cardimage", "cardimg",
}

ABS = re.compile(r"""^(?:https?:[\\/]{2}|//|\\\\)([^/?#\s"'<>]+)""", re.I)
TAG = re.compile(r"""<([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^'">])*)>""", re.S)
ATTR = re.compile(r"""([^\s"'=<>/]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>]+))""", re.S)
CSS_URL = re.compile(r"""url\(\s*(?:\\?["']|&quot;|&#39;)?\s*([^)]*?)\s*\)""", re.I)
IMAGE_SET = re.compile(r"""(?:-webkit-)?image-set\((.*?)\)""", re.I | re.S)
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)

def normalize(s):
    # Preserve line numbers while decoding common escaped forms.
    s = s.replace("\\/", "/").replace('\\"', "'").replace("\\'", "'")
    s = re.sub(r"\\u002f", "/", s, flags=re.I)
    s = re.sub(r"\\u003a", ":", s, flags=re.I)
    s = re.sub(r"\\x2f", "/", s, flags=re.I)
    return s

def external(value):
    if value is None:
        return None
    v = html.unescape(value).strip().strip("\"'").strip()
    v = re.sub(r"[\t\r\n]", "", v)
    m = ABS.match(v)
    if not m:
        return None
    return m.group(1).rsplit("@", 1)[-1].lower().rstrip(".") or None

def image_key(key):
    k = re.sub(r"[-_$.]", "", key or "").lower()
    if k in IMAGE_KEYS:
        return True
    return any(k.endswith(x) for x in ("image", "images", "img", "imageurl", "imgurl", "thumbnail", "poster", "srcset"))

def srcset_urls(value):
    v = html.unescape(value or "").strip()
    out, i = [], 0
    while i < len(v):
        while i < len(v) and (v[i].isspace() or v[i] == ","):
            i += 1
        if i >= len(v):
            break
        j = i
        while j < len(v) and not v[j].isspace():
            j += 1
        token = v[i:j]
        i = j
        if token.endswith(","):
            out.append(token.rstrip(","))
            continue
        out.append(token)
        k = v.find(",", i)
        i = len(v) if k < 0 else k + 1
    return out

class Scan:
    def __init__(self, rel, text):
        self.rel = rel
        self.text = normalize(text)
        self.lines = [m.start() for m in re.finditer("\n", self.text)]
        self.hits = {}

    def line(self, pos):
        return bisect.bisect_left(self.lines, pos) + 1

    def add(self, pos, value):
        host = external(value)
        if host:
            self.hits.setdefault(pos, host)

    def url(self, start, value, end):
        host = external(value)
        if not host:
            return
        # Find the beginning of the URL, allowing for leading whitespace or entities.
        m = re.search(r"""(?:https?(?::|&#\d+;|&colon;)[\\/]{2}|//|\\\\)""", self.text[start:end], re.I)
        if not m:
            m = re.search(r"[^\s]", self.text[start:end])
        self.hits.setdefault(start + (m.start() if m else 0), host)

    def srcset(self, start, value, end):
        cursor = start
        for u in srcset_urls(value):
            if external(u):
                pos = self.text.find(u, cursor, end)
                if pos < 0:
                    self.url(cursor, u, end)
                else:
                    self.add(pos, u)
                    cursor = pos + len(u)

def scan_css(sc, start=0, end=None):
    s = sc.text
    end = len(s) if end is None else end
    for m in CSS_URL.finditer(s, start, end):
        sc.url(m.start(1), m.group(1), m.end(1))
    for m in IMAGE_SET.finditer(s, start, end):
        for q in re.finditer(r"""["']([^"']+)["']""", m.group(1)):
            sc.url(m.start(1) + q.start(1), q.group(1), m.start(1) + q.end(1))

def scan_markup(sc, start=0, end=None):
    s = sc.text
    end = len(s) if end is None else end
    for tag in TAG.finditer(s, start, end):
        name = tag.group(1).lower()
        attrs = {}
        base = tag.start(2)
        for a in ATTR.finditer(tag.group(2)):
            g = next(i for i in (2, 3, 4) if a.group(i) is not None)
            attrs.setdefault(a.group(1).lower(), (a.group(g), base + a.start(g), base + a.end(g)))
        for key, (val, a, b) in attrs.items():
            if key == "style":
                scan_css(sc, a, b)
                continue
            is_srcset = key in ("srcset", "imagesrcset", "data-srcset", "data-lazy-srcset")
            is_image = key in ("poster", "data-poster", "background")
            if name in ("img", "source", "image", "feimage"):
                is_image |= key in ("src", "href", "xlink:href", "data-src", "data-lazy-src", "data-original",
                                    "data-webm", "data-mp4")
            if name == "video":
                is_image |= key in ("src", "data-src", "data-webm", "data-mp4")
            if name == "input" and attrs.get("type", ("",))[0].lower() == "image":
                is_image |= key == "src"
            if name == "link":
                rel = attrs.get("rel", ("",))[0].lower().split()
                is_image |= bool(set(rel) & {"icon", "apple-touch-icon", "mask-icon", "image_src"})
                is_image |= "preload" in rel and attrs.get("as", ("",))[0].lower() in ("image", "video")
            if name == "meta":
                prop = (attrs.get("property") or attrs.get("name") or ("",))[0].lower()
                is_image |= key == "content" and prop in (
                    "og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src",
                    "og:video", "og:video:url")
            if is_srcset:
                sc.srcset(a, val, b)
            elif is_image:
                sc.url(a, val, b)

STR = re.compile(r"""(["'])((?:\\.|(?!\1)[^\\\n])*)\1""")
TEMPLATE = re.compile(r"`((?:\\.|[^`\\])*)`", re.S)

def scan_literal(sc, start, end, raw):
    s = sc.text
    val = raw.strip()
    if not external(val):
        return
    before = s[max(0, start - 2000):start - 1]
    after = s[end + 1:end + 80]
    path = re.split(r"[?#]", val, maxsplit=1)[0]

    key = ""
    tail = before[-200:]
    km = re.search(r"""(?:["']?([\w$-]+)["']?\s*[:=]\s*)$""", tail)
    if km:
        key = km.group(1)
    sm = re.search(r"""setAttribute\(\s*['"]([\w-]+)['"]\s*,\s*$""", tail)
    if sm:
        key = sm.group(1)

    am = re.search(r"""["']?([\w$-]+)["']?\s*[:=]\s*\[[^\[\]]*$""", before, re.S)
    array_key = am.group(1) if am else ""

    media = bool(re.search(r"\." + MEDIA_EXT + r"$", path, re.I))
    concatenated = bool(re.match(r"\s*\+", after))
    templated = "${" in val
    navigation = key.lower() in ("href", "link", "website", "canonical")
    if navigation:
        return
    directory_prefix = val.endswith("/")
    if media or directory_prefix or image_key(key) or image_key(array_key) or concatenated or templated:
        pos = start + (len(raw) - len(raw.lstrip()))
        if key.lower() in ("srcset", "imagesrcset", "data-srcset"):
            sc.srcset(start, val, end)
        else:
            sc.add(pos, val)

def scan_code(sc, start=0, end=None):
    s = sc.text
    end = len(s) if end is None else end
    if s[start:end].find("<") >= 0:
        scan_markup(sc, start, end)
    scan_css(sc, start, end)

    for m in STR.finditer(s, start, end):
        scan_literal(sc, m.start(2), m.end(2), m.group(2))
    for m in TEMPLATE.finditer(s, start, end):
        scan_literal(sc, m.start(1), m.end(1), m.group(1))

    # Any other media URL embedded in JS or data (for example in a larger HTML string).
    emb = re.compile(r"""(?:https?://|//)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d+)?/[^\s"'<>()`]*?\.""" +
                     MEDIA_EXT + r"""(?:\?[^\s"'<>()`]*)?(?=$|[\s"'<>(),;\\`])""", re.I)
    for m in emb.finditer(s, start, end):
        p = m.start()
        if p > 0 and (s[p-1].isalnum() or s[p-1] in ":/._-"):
            continue
        before = s[max(start, p-80):p]
        # Skip plain navigation links generated in JS.
        last_tag = before.rfind("<")
        if last_tag >= 0 and re.match(r"<a\b", before[last_tag:], re.I) and ">" not in before[last_tag:]:
            continue
        if re.search(r"""\bhref\s*[:=]\s*['"]?$""", before, re.I):
            continue
        sc.add(p, m.group(0))

def files_under(root):
    root = Path(root)
    for dp, dn, fs in os.walk(root):
        rel_dp = Path(dp).relative_to(root)
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        if rel_dp == Path("."):
            dn[:] = [d for d in dn if d != "tools"]
        for f in sorted(fs):
            p = Path(dp) / f
            if p.suffix.lower() in EXT:
                yield p.relative_to(root).as_posix()

def scan_file(root, rel):
    text = (Path(root) / rel).read_text(encoding="utf-8", errors="ignore")
    sc = Scan(rel, text)
    suffix = Path(rel).suffix.lower()
    if suffix in (".html", ".htm", ".svg"):
        scan_markup(sc)
        scan_css(sc)
        for m in SCRIPT.finditer(sc.text):
            scan_code(sc, m.start(2), m.end(2))
    elif suffix == ".css":
        scan_css(sc)
    else:
        scan_code(sc)
    c = Counter((sc.line(p), h) for p, h in sc.hits.items())
    return [{"file": rel, "line": line, "host": host, "count": n}
            for (line, host), n in sorted(c.items())]

def map_pages(root, files, findings):
    """Map each HTML page to hosts referenced directly or through scripts and stylesheets it loads."""
    root = Path(root)
    file_set = set(files)
    direct = defaultdict(set)
    for f in findings:
        direct[f["file"]].add(f["host"])

    deps = {}
    ref = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']|(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)["']([^"']+)["']""", re.I)
    for f in files:
        t = (root / f).read_text(encoding="utf-8", errors="ignore")
        d = set()
        for m in ref.finditer(t):
            u = (m.group(1) or m.group(2) or "").split("?")[0].split("#")[0]
            if not u or external(u) or u.startswith("data:"):
                continue
            cand = posixpath.normpath(u.lstrip("/") if u.startswith("/") else posixpath.join(posixpath.dirname(f), u))
            if cand in file_set and Path(cand).suffix.lower() in (".js", ".mjs", ".css", ".json"):
                d.add(cand)
        if f.endswith((".js", ".mjs")) and len(t) < 200000:
            for m in re.finditer(r"""["']((?:\.\./|\./)?(?:assets/)?[\w./-]+\.js)(?:\?[^"']*)?["']""", t):
                u = m.group(1)
                for cand in (posixpath.normpath(u), posixpath.normpath(posixpath.join(posixpath.dirname(f), u))):
                    if cand in file_set:
                        d.add(cand)
        deps[f] = d

    pages = {}
    for p in files:
        if not p.endswith((".html", ".htm")):
            continue
        seen, stack, hosts = set(), [p], set()
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            hosts |= direct.get(x, set())
            stack.extend(deps.get(x, ()))
        if hosts:
            pages[p] = sorted(hosts)
    return pages

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.root):
        print(f"third-party images gate: root not found: {args.root}", file=sys.stderr)
        return 2
    files = list(files_under(args.root))
    findings = []
    for f in files:
        findings.extend(scan_file(args.root, f))
    pages = map_pages(args.root, files, findings)

    for f in findings:
        print(f"FAIL {f['file']}:{f['line']} host={f['host']} count={f['count']}")

    hosts = defaultdict(int)
    for f in findings:
        hosts[f["host"]] += f["count"]
    by_host = defaultdict(list)
    for p, hs in pages.items():
        for h in hs:
            by_host[h].append(p)

    if hosts:
        print("\nHosts (pages include pages that load a script, stylesheet or data file containing the host):")
        for h in sorted(hosts):
            ps = sorted(by_host[h])
            print(f"HOST {h}: {hosts[h]} reference(s); {len(ps)} page(s)" + (": " + ", ".join(ps) if ps else ""))
        print("\nPages:")
        for p in sorted(pages):
            print(f"PAGE {p}: " + ", ".join(pages[p]))

    total = sum(hosts.values())
    print(f"\nthird-party images gate: {total} external image reference(s) on {len(hosts)} host(s), "
          f"{len(pages)} page(s); " + ("LAUNCH BLOCKED" if total else "PASS"))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"findings": findings, "hosts": dict(hosts), "pages": pages},
                                                  indent=2) + "\n", encoding="utf-8")
    return 1 if total else 0

if __name__ == "__main__":
    sys.exit(main())
