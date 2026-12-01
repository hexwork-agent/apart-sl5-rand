#!/usr/bin/env python3
"""s273: dump decoy survivors with rationale + span faithfulness."""
import json, os

B = "/opt/data/workspace/scratch/s270_apart/out/NEG/decoy-ctrl/B"
A = "/opt/data/workspace/scratch/s270_apart/out/NEG/decoy-ctrl/A"

vectors = {v["id"]: v for v in json.load(open("/opt/data/workspace/scratch/s270_apart/data/vectors.json"))}
decoys = {c["id"]: c for c in json.load(open("/opt/data/workspace/scratch/s270_apart/data/neg_decoys.json"))}

# per-control proposal counts from A
for f in sorted(os.listdir(A)):
    r = json.load(open(os.path.join(A, f)))
    if r.get("error"):
        continue
    n = len(r.get("mappings", []))
    print(f"A {r['control_id']}: {n} proposed  " + ", ".join(sorted(m['vector_id'] for m in r['mappings'])))

print("\n--- SURVIVORS ---")
tot = 0
for f in sorted(os.listdir(B)):
    r = json.load(open(os.path.join(B, f)))
    tot += 1
    if not r.get("maps"):
        continue
    cid, vid = f[:-5].split("__", 1)
    sf = r.get("span_faithful", {})
    print(f"\n{cid} x {vid}  [{r.get('mapping_type')}, conf {r.get('confidence')}]  "
          f"spanF ctrl={sf.get('control')} vec={sf.get('vector')}")
    print(f"  vector: {vectors[vid]['name']}")
    print(f"  ctrl_span: {r.get('control_span', '')[:120]}")
    print(f"  vec_span:  {r.get('vector_span', '')[:120]}")
    print(f"  rationale: {r.get('rationale', '')[:300]}")
print(f"\ntotal B pairs judged: {tot}")
