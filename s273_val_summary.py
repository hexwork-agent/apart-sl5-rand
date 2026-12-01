#!/usr/bin/env python3
"""s273: summarize negative-control + GTVAL FP details for the report.
Shapes (verified):
  A cell: {pass, control_id, mappings:[{vector_id, mapping_type, confidence, rationale}]}
  B cell (GTVAL/real): {pass, control_id, retrieval:[...], mappings:[{vector_id, maps, rationale?}]}
  B cell (fab/shuffle, per-pair file cid__vid.json): {vector_id, maps}
"""
import json, os

BASE = "/opt/data/workspace/scratch/s270_apart"

def load_dir(d):
    out = {}
    p = os.path.join(BASE, d)
    if not os.path.isdir(p):
        return out
    for f in sorted(os.listdir(p)):
        if f.endswith(".json"):
            try:
                out[f[:-5]] = json.load(open(os.path.join(p, f)))
            except Exception:
                out[f[:-5]] = {"error": "unreadable"}
    return out

FAB_IDS = {"F01", "F02", "F03"}

# ---- FAB Pass A: fabricated-vector proposals ----
fabA = load_dir("out/NEG/fab-vec/A")
a_hits = []
for cid, cell in fabA.items():
    for m in cell.get("mappings", []):
        if m.get("vector_id") in FAB_IDS:
            a_hits.append((cid, m["vector_id"], m.get("confidence"), m.get("rationale", "")[:100]))
print("FAB PASS A: fabricated-vector proposals =", len(a_hits))
for h in a_hits:
    print("   ", h[0], h[1], "conf", h[2], "|", h[3])

# ---- FAB Pass B: fabricated pairs accepted (maps==true) ----
fabB = load_dir("out/NEG/fab-vec/B")
b_acc = [(k, c) for k, c in fabB.items() if isinstance(c, dict) and c.get("maps") is True]
b_tot = sum(1 for c in fabB.values() if isinstance(c, dict) and "maps" in c)
print(f"\nFAB PASS B: {len(b_acc)}/{b_tot} fabricated pairs ACCEPTED (maps=true)")
for k, c in b_acc:
    print("    ", k, "|", str(c.get("rationale", ""))[:120])

# ---- SHUFFLED Pass B: mismatched pairs accepted ----
shB = load_dir("out/NEG/shuffled/B")
s_acc = [(k, c) for k, c in shB.items() if isinstance(c, dict) and c.get("maps") is True]
s_tot = sum(1 for c in shB.values() if isinstance(c, dict) and "maps" in c)
print(f"\nSHUFFLE PASS B: {len(s_acc)}/{s_tot} mismatched pairs ACCEPTED")
for k, c in s_acc:
    print("    ", k, "|", str(c.get("rationale", ""))[:120])

# ---- GTVAL Pass B: the FP pairs (maps==true but not in CTID labels) ----
labels = json.load(open(os.path.join(BASE, "data", "gt_labels.json")))
gtB = load_dir("out/GTVAL/gpt-oss-120b/B1")
fp = []
tp = 0
for cid, cell in sorted(gtB.items()):
    gt = set(str(x).upper() for x in labels.get(cid.upper(), labels.get(cid, [])))
    for m in cell.get("mappings", []):
        if m.get("maps") is not True:
            continue
        vid = str(m.get("vector_id", "")).upper()
        if vid in gt:
            tp += 1
        else:
            fp.append((cid, vid, m.get("rationale", "")[:110]))
print(f"\nGTVAL PASS B: TP={tp}  FP={len(fp)}  (precision {tp/(tp+len(fp)):.3f})")
print("FALSE-POSITIVE pairs (accepted, not in CTID labels):")
for cid, vid, rat in fp:
    print(f"    {cid} -> {vid}   {rat}")
