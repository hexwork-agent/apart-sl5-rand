#!/usr/bin/env python3
"""s272: probe out/LOGTEST1 cell structure for validity-sample tooling design."""
import json, glob

files = sorted(glob.glob("out/LOGTEST1/gpt-oss-120b/*/*.json"))
print(f"{len(files)} cells")
for f in files[:2]:
    r = json.load(open(f))
    print("\n==", f)
    print("keys:", list(r.keys()))
    if r.get("mappings"):
        print("mapping keys:", list(r["mappings"][0].keys()))
        print(json.dumps(r["mappings"][0], indent=1)[:1200])
