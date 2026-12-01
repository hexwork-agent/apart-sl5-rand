#!/usr/bin/env python3
import json
BASE = "/opt/data/workspace/scratch/s270_apart/data/"
controls = json.load(open(BASE + "controls.json"))
vectors = json.load(open(BASE + "vectors.json"))

print(f"controls: {len(controls)} | vectors: {len(vectors)}")
empty_stmt = [c["id"] for c in controls if len(c["nist_statement"]) < 50]
print("controls with short/empty statement:", empty_stmt)
g = [c for c in controls if c["sl5_guidance"]]
print(f"controls with sl5_guidance: {len(g)}")

# spot check 1: control with guidance
c = next(c for c in controls if c["id"] == "sc-15")
print("\n--- SC-15 ---")
print("name:", c["name"])
print("stmt:", c["nist_statement"][:300])
print("sl5:", c["sl5_guidance"][:300])
print("params:", c["parameters"])

# spot check 2: SR-13
c = next(c for c in controls if c["id"] == "sr-13")
print("\n--- SR-13 ---")
print("name:", c["name"])
print("stmt:", c["nist_statement"][:300])
print("sl5:", c["sl5_guidance"][:300])

# spot check 3: vector
v = next(v for v in vectors if v["id"] == "V18")
print("\n--- V18 ---")
print("name:", v["name"], "| OC:", v["oc_scores"], "| rapid:", v["oc_rapid_change"])
print("desc:", v["description"][:400])

v = next(v for v in vectors if v["id"] == "V38")
print("\n--- V38 ---")
print("desc:", v["description"][:300])

# check for leftover footnote junk in a couple descs
import re
for vid in ("V05", "V16", "V22"):
    v = next(x for x in vectors if x["id"] == vid)
    junk = re.findall(r"\b\d{2,3}\s+[A-Z][a-z]+ [A-Z]", v["description"])
    print(f"\n{vid} footnote-junk candidates: {junk[:5]}")
