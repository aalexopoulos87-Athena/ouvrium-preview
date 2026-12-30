#!/usr/bin/env python3
"""Combined pre-launch gate: runs the placeholder-art gate and the third-party images gate.

Usage: python3 tools/launch_gate.py [root]
Both checks always run. Exit 1 if either blocks launch.
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    failed = []
    for name in ("placeholder_art_gate.py", "thirdparty_images_gate.py"):
        print(f"== {name}", flush=True)
        p = subprocess.run([sys.executable, os.path.join(HERE, name), root])
        if p.returncode != 0:
            failed.append(name)
    print("launch gate: " + ("LAUNCH BLOCKED by " + ", ".join(failed) if failed else "PASS"))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
