#!/usr/bin/env python3
"""s273: check overlap of our 60 SL5 control IDs with the official CTID
NIST 800-53 rev5 -> ATT&CK 16.1 mapping (ground truth for the weekend
external-validation run). LOGISTICS ONLY (preexisting)."""
import csv, json, re
from collections import Counter

base = "/opt/data/workspace/scratch/s270_apart"
controls = json.load(open(f"{base}/data/controls.json"))
ctrl_ids = [c["id"] for c in controls]
print("our controls:", len(ctrl_ids))

def norm(cid):
    c = cid.strip().upper()
    base = c.split(".")[0]  # drop enhancement suffix (CTID maps base controls only)
    m = re.match(r"([A-Z]+)-(\d+)$", base)
    return (m.group(1), int(m.group(2))) if m else (base, None)

our = {norm(c): c for c in ctrl_ids}

rows = list(csv.DictReader(open(f"{base}/data/ctid_nist80053r5_attack16.1.csv")))
print("csv rows:", len(rows))
ctid_ctrls = {}
for r in rows:
    cid = (r.get("capability_id") or "").strip()
    if not cid:
        continue
    ctid_ctrls.setdefault(norm(cid), {"id": cid, "name": r.get("capability_description"), "techs": set()})
    ctid_ctrls[norm(cid)]["techs"].add((r.get("attack_object_id") or "").strip())

overlap = sorted(set(our) & set(ctid_ctrls), key=lambda k: (k[0], k[1]))
print("overlap (our ctrl id appears in CTID csv):", len(overlap), "/", len(our))
for k in overlap:
    info = ctid_ctrls[k]
    print(f"  {our[k]:8s} {info['name'][:45]:45s} n_techs={len(info['techs'])}")

uni = set()
for k in overlap:
    uni |= ctid_ctrls[k]["techs"]
print("union of techniques mapped to our overlapped controls:", len(uni))
print("mapping types overall:", dict(Counter(r.get("mapping_type") for r in rows)))
print("distinct CTID controls:", len(ctid_ctrls))

missing = sorted(set(our) - set(ctid_ctrls), key=lambda k: (k[0], k[1]))
print("our controls NOT in CTID csv:", len(missing))
print("  " + ", ".join(our[k] for k in missing))
