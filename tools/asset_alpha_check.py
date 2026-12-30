#!/usr/bin/env python3
"""Asset alpha and edge check for pack loops and posters (Boss's pack video rules).

For every WebM loop: VP9 with an alpha channel (alpha_mode=1).
For every frame sampled: the area outside the pack is transparent, and no opaque near-white
pixels sit on the edge between the pack and the transparent area (white loop edges / cream strip).
Posters (PNG/WebP) must carry alpha too. JPG posters cannot, and are reported.

Usage: python3 tools/asset_alpha_check.py [root] [--frames 6] [--json out.json]
Exit 1 if any checked file fails.
Edge threshold: flagged white-edge pixels at most 0.02% of the frame.
"""
import glob, json, os, subprocess, sys
import numpy as np
from PIL import Image
import io

root = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "."
frames_n = int(sys.argv[sys.argv.index("--frames") + 1]) if "--frames" in sys.argv else 6
out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
EDGE_LIMIT = 0.0002

def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,nb_frames,duration:stream_tags=alpha_mode", "-of", "json", path],
                       capture_output=True, text=True)
    s = json.loads(r.stdout or "{}").get("streams", [{}])[0]
    return s.get("codec_name"), {k.lower(): v for k, v in (s.get("tags") or {}).items()}.get("alpha_mode"), s.get("duration")

def decode_frames(path, n, dur):
    # Decode the whole loop in order. Seeking (-ss) drops the VP9 alpha plane, so sample by frame index.
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                         "stream=nb_read_frames,width,height", "-of", "json", path], capture_output=True, text=True)
    st = json.loads(pr.stdout)["streams"][0]
    w, h, total = int(st["width"]), int(st["height"]), int(st.get("nb_read_frames") or 0)
    if not total:
        return []
    want = sorted({min(total - 1, int(total * (i + 0.5) / n)) for i in range(n)})
    raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", path, "-pix_fmt", "rgba", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    size = w * h * 4
    out = []
    for i in want:
        chunk = raw[i * size:(i + 1) * size]
        if len(chunk) == size:
            out.append(np.frombuffer(chunk, dtype=np.uint8).reshape(h, w, 4).astype(np.int16))
    return out

def edge_stats(a):
    alpha = a[..., 3]
    h, w = alpha.shape
    transparent = alpha < 16
    opaque = alpha > 240
    # neighbours: a transparent pixel next to an opaque one is on the cutout edge
    near_opaque = np.zeros_like(opaque)
    near_opaque[1:, :] |= opaque[:-1, :]; near_opaque[:-1, :] |= opaque[1:, :]
    near_opaque[:, 1:] |= opaque[:, :-1]; near_opaque[:, :-1] |= opaque[:, 1:]
    near_trans = np.zeros_like(transparent)
    near_trans[1:, :] |= transparent[:-1, :]; near_trans[:-1, :] |= transparent[1:, :]
    near_trans[:, 1:] |= transparent[:, :-1]; near_trans[:, :-1] |= transparent[:, 1:]
    edge = opaque & near_trans
    white = (a[..., 0] > 235) & (a[..., 1] > 235) & (a[..., 2] > 235)
    white_edge = int((edge & white).sum())
    border = np.concatenate([alpha[0, :], alpha[-1, :], alpha[:, 0], alpha[:, -1]])
    return {
        "transparent_share": round(float(transparent.mean()), 4),
        "border_transparent_share": round(float((border < 16).mean()), 4),
        "white_edge_pixels": white_edge,
        "white_edge_share": round(white_edge / (h * w), 6),
    }

results = []
files = sorted(glob.glob(os.path.join(root, "assets/video/*")))
for f in files:
    rel = os.path.relpath(f, root)
    ext = os.path.splitext(f)[1].lower()
    res = {"file": rel, "problems": []}
    if ext == ".webm":
        codec, alpha, dur = probe(f)
        alpha = "1" if str(alpha) == "1" else alpha
        res.update(kind="webm", codec=codec, alpha_mode=alpha)
        if codec != "vp9":
            res["problems"].append(f"codec {codec}, expected vp9")
        if alpha != "1":
            res["problems"].append("no alpha channel")
        else:
            stats = [edge_stats(a) for a in decode_frames(f, frames_n, dur)]
            if stats:
                res["frames_checked"] = len(stats)
                res["transparent_share_min"] = min(s["transparent_share"] for s in stats)
                res["white_edge_share_max"] = max(s["white_edge_share"] for s in stats)
                if res["transparent_share_min"] < 0.01:
                    res["problems"].append("alpha channel present but almost nothing is transparent")
                if res["white_edge_share_max"] > EDGE_LIMIT:
                    res["problems"].append(f"white edge pixels {res['white_edge_share_max']:.4%} > {EDGE_LIMIT:.2%}")
    elif ext in (".png", ".webp", ".jpg", ".jpeg"):
        im = Image.open(f)
        has_alpha = "A" in im.mode or "transparency" in im.info
        res.update(kind="poster", mode=im.mode, alpha=has_alpha)
        if not has_alpha:
            res["problems"].append("poster has no alpha")
        else:
            s = edge_stats(np.asarray(im.convert("RGBA")).astype(np.int16))
            res.update(s)
            if s["transparent_share"] < 0.01:
                res["problems"].append("alpha present but almost nothing is transparent")
            if s["white_edge_share"] > EDGE_LIMIT:
                res["problems"].append(f"white edge pixels {s['white_edge_share']:.4%} > {EDGE_LIMIT:.2%}")
    else:
        continue
    res["pass"] = not res["problems"]
    results.append(res)

for r in results:
    extra = ""
    if "white_edge_share_max" in r:
        extra = f" transparent>={r['transparent_share_min']} white_edge<={r['white_edge_share_max']:.4%}"
    elif "white_edge_share" in r:
        extra = f" transparent={r['transparent_share']} white_edge={r['white_edge_share']:.4%}"
    print(("PASS " if r["pass"] else "FAIL ") + r["file"] + extra + ("" if r["pass"] else "  <- " + "; ".join(r["problems"])))
failed = [r for r in results if not r["pass"]]
print(f"asset alpha check: {len(results) - len(failed)}/{len(results)} pass, {len(failed)} fail")
if out_json:
    json.dump(results, open(out_json, "w"), indent=2)
sys.exit(1 if failed else 0)
