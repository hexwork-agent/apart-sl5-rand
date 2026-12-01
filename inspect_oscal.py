#!/usr/bin/env python3
"""Inspect sl5-profile.json structure and dump the 60 controls to data/controls.json."""
import json

p = json.load(open("/opt/data/workspace/scratch/s270_apart/data/sl5-profile.json"))
prof = p["profile"]
print("top keys:", list(prof.keys()))
# oscal profile: imports + controls/modify
imports = prof.get("imports", [])
print("n imports:", len(imports))
for i in imports:
    ic = i.get("include-controls")
    print(" import keys:", list(i.keys()), "| href:", i.get("href"))
    if isinstance(ic, list):
        for j in ic[:3]:
            print("   include item:", json.dumps(j)[:300])
mods = prof.get("modify", {})
print("modify keys:", list(mods.keys()) if isinstance(mods, dict) else type(mods))
if isinstance(mods, dict):
    for k, v in mods.items():
        print(f"  {k}: {len(v) if isinstance(v, list) else type(v)}")
        if isinstance(v, list) and v:
            print("   first item keys:", list(v[0].keys())[:15])
            print("   first item sample:", json.dumps(v[0])[:800])
