#!/usr/bin/env python3
"""s273: build the ATT&CK ground-truth corpora (LOGISTICS ONLY, preexisting).

Sources:
  - data/ctid_nist80053r5_attack16.1.csv  (official CTID NIST 800-53 rev5 -> ATT&CK 16.1, 5410 rows)
  - data/attack_stix_enterprise_16.1.json (official MITRE ATT&CK Enterprise v16.1 STIX 2.1,
      https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/
      enterprise-attack-16.1.json — URL taken from mitre-attack/mitreattack-python download_stix.py)
  - data/controls.json                    (our 60 SL5 controls)

Outputs:
  - data/gt_controls.json    : the 20 overlapped BASE controls (our SL5 text)
  - data/gt_techniques.json  : the 456-technique pool (vectors.json-compatible schema)
  - data/gt_labels.json      : {our_base_control_id: [technique_ids]} CTID 'mitigates' GT
"""
import csv, json, re
from collections import Counter

base = "/opt/data/workspace/scratch/s270_apart/data"

controls = json.load(open(f"{base}/controls.json"))

def base_key(cid):
    c = cid.strip().upper().split(".")[0]
    m = re.match(r"([A-Z]+)-(\d+)$", c)
    return (m.group(1), int(m.group(2))) if m else (c, None)

# --- CTID CSV ---
rows = list(csv.DictReader(open(f"{base}/ctid_nist80053r5_attack16.1.csv")))
gt = {}
for r in rows:
    cid = (r.get("capability_id") or "").strip()
    if not cid:
        continue
    k = base_key(cid)
    if (r.get("mapping_type") or r.get("status") or "").lower() == "mitigates":
        t = (r.get("attack_object_id") or "").strip()
        if t:
            gt.setdefault(k, set()).add(t)

our_by_base = {}
for c in controls:
    our_by_base.setdefault(base_key(c["id"]), []).append(c)

overlap = sorted(set(gt) & set(our_by_base), key=lambda k: (k[0], k[1]))
print("overlapped base controls:", len(overlap))

# --- STIX 16.1 ---
stix = json.load(open(f"{base}/attack_stix_enterprise_16.1.json"))
objs = stix.get("objects", [])
tactic_id_to_name = {o["id"]: (o.get("name") or "").strip() for o in objs if o.get("type") == "x-mitre-tactic"}
uses_to = {}  # pattern id -> set of tactic names
for r in objs:
    if r.get("type") == "relationship" and r.get("relationship_type") == "uses":
        uses_to.setdefault(r.get("source_ref"), set()).add(r.get("target_ref"))

tech = {}
for o in objs:
    if o.get("type") != "attack-pattern":
        continue
    ext = next((e.get("external_id") for e in o.get("external_references", [])
                if e.get("source_name") == "mitre-attack"), None)
    if not ext:
        continue
    tnames = sorted(tactic_id_to_name.get(t, "") for t in uses_to.get(o["id"], set()))
    tech[ext] = {
        "name": (o.get("name") or "").strip(),
        "description": re.sub(r"\s+", " ", o.get("description") or "").strip(),
        "tactics": tnames,
    }
print("techniques parsed from STIX:", len(tech))

uni = sorted({t for k in overlap for t in gt[k]}, key=lambda t: (t.split(".")[0], t))
missing = [t for t in uni if t not in tech]
print("technique pool:", len(uni), "| missing from STIX:", len(missing), missing)

gt_techniques = []
for tid in uni:
    o = tech.get(tid)
    if o:
        gt_techniques.append({
            "id": tid,
            "category_id": "attack",
            "category": " / ".join(o["tactics"]) or "enterprise",
            "name": o["name"],
            "description": o["description"],
        })
    else:
        # technique in CTID 16.1 CSV but absent from the 16.1 STIX bundle (added later /
        # renamed): keep with parent name, flag for the report's data appendix
        parent = tech.get(tid.split(".")[0])
        pname = parent["name"] if parent else "unknown parent"
        tactics = parent["tactics"] if parent else []
        gt_techniques.append({
            "id": tid,
            "category_id": "attack",
            "category": (" / ".join(tactics) if tactics else "enterprise"),
            "name": f"{tid} (subtechnique of {pname}) — no v16.1 description",
            "description": f"No v16.1 STIX description available for {tid}; parent technique "
                           f"{pname}. Excluded from Pass B retrieval scoring; retained as a "
                           "candidate in the GT label set.",
        })

gt_controls, labels = [], {}
for k in overlap:
    bases = [c for c in our_by_base[k] if "." not in c["id"]]  # base entries only
    assert len(bases) == 1, (k, [c["id"] for c in our_by_base[k]])
    c = bases[0]
    gt_controls.append(dict(c))
    labels[c["id"]] = sorted(gt[k])

json.dump(gt_controls, open(f"{base}/gt_controls.json", "w"), indent=1)
json.dump(gt_techniques, open(f"{base}/gt_techniques.json", "w"), indent=1)
json.dump(labels, open(f"{base}/gt_labels.json", "w"), indent=1)

n_pairs = sum(len(v) for v in labels.values())
print(f"WROTE gt_controls.json ({len(gt_controls)}) gt_techniques.json ({len(gt_techniques)}) "
      f"gt_labels.json ({len(labels)} controls, {n_pairs} GT pairs)")
desc_len = [len(t["description"]) for t in gt_techniques]
print("desc len: min", min(desc_len), "median", sorted(desc_len)[len(desc_len)//2], "max", max(desc_len))
