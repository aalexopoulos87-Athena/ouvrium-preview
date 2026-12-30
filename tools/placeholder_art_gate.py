#!/usr/bin/env python3
"""Pre-launch gate: blocks launch while any shipped page or script references placeholder art.

Reads assets/placeholder-art.json. A directory key ending in "/" covers every file under it.
Usage: python3 tools/placeholder_art_gate.py [root]
Full launch gate: python3 tools/launch_gate.py [root]
Exit 1 if any referenced asset is placeholder_art (launch blocked), 0 if none.
Preview branches are expected to be blocked until placeholder art is replaced or cleared.
"""
import glob, json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else "."
man = json.load(open(os.path.join(root, "assets/placeholder-art.json"), encoding="utf-8"))["assets"]
shipped = []
for ext in ("*.html", "*.js", "*.css", "*.json"):
    for f in glob.glob(os.path.join(root, "**", ext), recursive=True):
        rel = os.path.relpath(f, root)
        if rel.startswith(("gate-logs/", ".git/", "graphify-out/")) or rel in ("assets/placeholder-art.json", "tools/reviewed-media.json"):
            continue
        shipped.append(rel)

def flagged(asset):
    if asset in man:
        return man[asset]["placeholder_art"], man[asset]["reason"]
    for k, v in man.items():
        if k.endswith("/") and asset.startswith(k):
            return v["placeholder_art"], v["reason"]
    return False, None

refs = {}
for rel in shipped:
    s = open(os.path.join(root, rel), encoding="utf-8", errors="ignore").read()
    for asset in list(man) + []:
        key = asset
        if key in s:
            refs.setdefault(asset, set()).add(rel)
    if "assets/cards/" in s:
        refs.setdefault("assets/cards/", set()).add(rel)

blocked = 0
for asset in sorted(refs):
    is_ph, reason = flagged(asset)
    if is_ph:
        blocked += 1
        print(f"BLOCKED {asset}: {reason}; referenced by {len(refs[asset])} file(s)")
print(f"placeholder-art gate: {blocked} placeholder asset(s) referenced; " + ("LAUNCH BLOCKED" if blocked else "clear"))
sys.exit(1 if blocked else 0)
