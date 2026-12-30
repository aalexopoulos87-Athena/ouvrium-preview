
#!/usr/bin/env python3
"""Check that pack media is byte-identical to main 22cca87 and still flagged as placeholder art.

Usage: python3 tools/original_pack_art_check.py
Exit 0 only if every pack media file has the same sha256 as on main, there are no extra or missing
pack media files, every pack media file has placeholder_art: true in assets/placeholder-art.json,
and shipped files reference the same pack art as main.
"""
import difflib, hashlib, json, os, re, subprocess, sys
from pathlib import Path

BASE = "22cca87"

def git(*args):
    return subprocess.check_output(["git", *args])

def is_pack_media(p):
    return p.startswith(("assets/video/", "assets/packs/"))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def references(name, data):
    s = data.decode("utf-8", errors="ignore")
    out = []
    if name.endswith(".html"):
        for m in re.finditer(r"<picture>.*?</picture>|<video\b[^>]*>.*?</video>|<img\b[^>]*>", s, re.S):
            tag = m.group(0)
            if re.search(r"assets/(?:video|packs)/|data-pack-loop-", tag):
                out.append(tag)
    else:
        for m in re.finditer(r"assets/(?:video|packs)/[A-Za-z0-9_.-]+(?:\?[A-Za-z0-9_.-]+)?", s):
            out.append(m.group(0))
        if name.endswith(".css"):
            for line in s.splitlines():
                if re.match(r"\.(?:wl|yg|yg25|p50|p100|p5|gd)[-a-z]*\s*\{", line) or "pack-face" in line:
                    out.append(line)
    # Also catch references outside the usual media elements.
    if name.endswith(".html"):
        all_refs = re.findall(r"assets/(?:video|packs)/[A-Za-z0-9_.-]+(?:\?[A-Za-z0-9_.-]+)?|data-pack-loop-[a-z]+", s)
        out.append("all: " + json.dumps(all_refs))
    return out

def main():
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    os.chdir(root)
    base_commit = git("rev-parse", BASE + "^{commit}").decode().strip()
    base = {}
    for entry in git("ls-tree", "-r", "-z", base_commit).split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            base[name.decode()] = meta.decode().split()[2]
    current = {n.decode() for n in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")
               if n and Path(n.decode()).is_file()}
    manifest = json.loads(Path("assets/placeholder-art.json").read_text(encoding="utf-8"))["assets"]
    problems = []

    base_media = {p for p in base if is_pack_media(p)}
    now_media = {p for p in current if is_pack_media(p)}
    identical = flagged = 0
    for p in sorted(base_media | now_media):
        if p not in base_media:
            print(f"FAIL {p}: extra pack media not on {BASE}")
            problems.append(p)
            continue
        if p not in now_media:
            print(f"FAIL {p}: missing; present on {BASE}")
            problems.append(p)
            continue
        want = sha(git("cat-file", "blob", base[p]))
        got = sha(Path(p).read_bytes())
        same = want == got
        ph = manifest.get(p, {}).get("placeholder_art") is True
        identical += same
        flagged += ph
        print(f"{'PASS' if same and ph else 'FAIL'} {p} sha256={got} identical={str(same).lower()} placeholder_art={str(ph).lower()}")
        if not same:
            print(f"  {BASE} sha256={want}")
        if not (same and ph):
            problems.append(p)

    stale = sorted(p for p in manifest if is_pack_media(p) and p not in base_media)
    for p in stale:
        print(f"FAIL {p}: manifest entry for pack media not on {BASE}")
        problems.append(p)

    ref_diff = []
    checked = 0
    for n in sorted(set(base) | set(current)):
        if Path(n).suffix.lower() not in {".html", ".js", ".css", ".json"}:
            continue
        if n.startswith(("gate-logs/", "tools/")) or n == "assets/placeholder-art.json":
            continue
        old = references(n, git("cat-file", "blob", base[n])) if n in base else []
        new = references(n, Path(n).read_bytes()) if n in current else []
        empty = ["all: []"]
        if n.endswith(".html"):
            if old == empty: old = []
            if new == empty: new = []
        checked += 1
        if old != new:
            ref_diff.append(n)
            for line in difflib.unified_diff(old, new, fromfile=f"{BASE}:{n}", tofile=n, lineterm="", n=0):
                print(line)
    if current:
        for n in sorted(current):
            if n.startswith(("assets/video/", "assets/packs/")):
                continue
            if Path(n).suffix.lower() in {".html", ".js", ".css"} and not n.startswith("gate-logs/"):
                s = Path(n).read_text(encoding="utf-8", errors="ignore")
                for ref in set(re.findall(r"assets/(?:video|packs)/[A-Za-z0-9_.-]+", s)):
                    if not Path(ref).is_file():
                        print(f"FAIL {n}: references missing pack media {ref}")
                        problems.append(n)

    print(f"pack media vs {BASE}: {identical}/{len(base_media)} byte-identical; "
          f"{len(now_media - base_media)} extra; {len(base_media - now_media)} missing")
    print(f"placeholder flags: {flagged}/{len(base_media)} pack media files have placeholder_art=true")
    print(f"pack references: {checked} shipped files checked; diff "
          + ("empty" if not ref_diff else f"in {len(ref_diff)} file(s): " + ", ".join(ref_diff)))
    failed = bool(problems or ref_diff)
    print("original pack art check: " + ("FAIL" if failed else "PASS"))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
