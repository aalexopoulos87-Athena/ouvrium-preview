#!/usr/bin/env python3
"""List every image and video added, changed or removed since main 22cca87.

Usage: python3 tools/new_asset_check.py [--base COMMIT] [--json OUT]
Exit 1 if a new or changed media file is not in tools/reviewed-media.json with the same content,
or if an existing franchise asset lost its placeholder flag, or if any HTML page lacks the
not-affiliated footer. Includes tracked and untracked (non-ignored) working-tree files.
"""
import argparse, base64, hashlib, json, os, re, subprocess, sys
from pathlib import Path

BASE = "22cca87"
MEDIA = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".svg", ".avif", ".apng",
         ".bmp", ".ico", ".tif", ".tiff", ".heic", ".heif", ".webm", ".mp4", ".mov",
         ".m4v", ".ogv", ".mkv", ".avi"}
TEXT = {".html", ".js", ".css", ".json", ".svg"}

def git(*args):
    return subprocess.check_output(["git", *args])

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def is_media(p):
    return Path(p).suffix.lower() in MEDIA

def references(data):
    s = data.decode("utf-8", errors="ignore")
    out = set()
    for m in re.finditer(r"""(?:https?:)?//[^\s"'<>()]+\.(?:png|jpe?g|webp|gif|svg|avif|webm|mp4|mov)(?:\?[^\s"'<>()]*)?""", s, re.I):
        out.add(m.group(0))
    for m in re.finditer(r"""data:(?:image|video)/[a-zA-Z0-9.+-]+(?:;[^,\s"'<>]+)?,[^\s"'<>)]+""", s, re.I):
        out.add("embedded:" + m.group(0).split(",")[0] + ":" + hashlib.sha256(m.group(0).encode()).hexdigest()[:16])
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--json")
    args = ap.parse_args()
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    os.chdir(root)
    base_commit = git("rev-parse", args.base + "^{commit}").decode().strip()

    base = {}
    for entry in git("ls-tree", "-r", "-z", base_commit).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        base[name.decode()] = meta.decode().split()[2]

    names = set(x.decode() for x in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0") if x)
    current = {}
    for n in sorted(names):
        p = root / n
        if p.is_file() and not p.is_symlink():
            current[n] = p

    reviewed_path = root / "tools/reviewed-media.json"
    reviewed = json.loads(reviewed_path.read_text(encoding="utf-8")) if reviewed_path.exists() else {"media": {}}
    allowed = reviewed.get("media", {})
    manifest = json.loads((root / "assets/placeholder-art.json").read_text(encoding="utf-8"))["assets"]

    new, changed, removed, problems = [], [], [], []
    for n in sorted(set(base) | set(current)):
        if not is_media(n):
            continue
        if n not in current:
            removed.append(n)
            continue
        data = current[n].read_bytes()
        b = blob(data)
        if n in base and base[n] == b:
            continue
        status = "NEW" if n not in base else "CHANGED"
        sha = hashlib.sha256(data).hexdigest()
        rec = allowed.get(n)
        ok = bool(rec and rec.get("sha256") == sha and rec.get("status") == status)
        item = {"path": n, "sha256": sha, "reviewed": ok,
                "category": rec.get("category") if rec else "UNREVIEWED"}
        (new if status == "NEW" else changed).append(item)
        print(f"{status} {n} [{item['category']}]" + ("" if ok else " UNREVIEWED"))
        if not ok:
            problems.append(f"{status.lower()} media needs review: {n}")

    for n in removed:
        print(f"REMOVED {n}")

    # External and embedded media are not separate files, but can still add artwork.
    base_refs, now_refs = set(), {}
    ref_files = [n for n in sorted(set(base) | set(current))
                 if Path(n).suffix.lower() in TEXT and not n.startswith(("gate-logs/", "tools/"))]
    changed_ref = []
    for n in ref_files:
        if n in current:
            data = current[n].read_bytes()
            if n in base and blob(data) == base[n]:
                continue
            now_refs[n] = references(data)
        if n in base:
            changed_ref.append(n)

    # Compare against references anywhere in the baseline, only if there are candidates.
    ext = []
    candidates = set().union(*now_refs.values()) if now_refs else set()
    if candidates:
        existing = set()
        for n in ref_files:
            if n in base:
                raw = git("cat-file", "blob", base[n])
                existing |= references(raw)
        approved_refs = set(reviewed.get("references", []))
        for n, refs in sorted(now_refs.items()):
            for ref in sorted(refs - existing):
                ok = ref in approved_refs
                ext.append({"file": n, "reference": ref, "reviewed": ok})
                print(f"NEW REFERENCE {n}: {ref}" + ("" if ok else " UNREVIEWED"))
                if not ok:
                    problems.append(f"external or embedded media needs review: {n}: {ref}")

    for n in reviewed.get("required_placeholder_flags", []):
        if n in current or n.endswith("/"):
            if not manifest.get(n, {}).get("placeholder_art"):
                problems.append(f"placeholder flag missing or cleared: {n}")

    pages = []
    for n in sorted(current):
        if not n.endswith(".html") or n.startswith("gate-logs/"):
            continue
        s = current[n].read_text(encoding="utf-8", errors="ignore")
        footers = re.findall(r"<footer\b[^>]*>.*?</footer>", s, re.S | re.I)
        joined = "\n".join(footers)
        en = "Ouvrium is not affiliated with or endorsed by the owners of the games shown. All trademarks belong to their respective owners."
        fr = "Ouvrium n'est ni affilié aux propriétaires des jeux présentés ni approuvé par eux."
        pages.append(n)
        # Redirect stubs have no full footer but still carry the same disclaimer.
        if not footers and re.search(r'<meta[^>]+http-equiv=["\']refresh', s, re.I):
            joined = " ".join(re.findall(r'<p[^>]+class="[^"]*ouv-not-affiliated[^"]*"[^>]*>.*?</p>', s, re.S))
        if en not in joined or fr not in joined:
            problems.append(f"not-affiliated footer missing: {n}")

    print(f"asset diff vs {base_commit[:7]}: {len(new)} new, {len(changed)} changed, {len(removed)} removed media; "
          f"{len(ext)} new external/embedded references; {len(pages)} HTML pages checked for the not-affiliated footer")
    for p in problems:
        print("FAIL " + p)
    print("new-asset check: " + ("FAIL" if problems else "PASS"))
    if args.json:
        Path(args.json).write_text(json.dumps({"base": base_commit, "new": new, "changed": changed,
            "removed": removed, "references": ext, "problems": problems}, indent=2) + "\n", encoding="utf-8")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
