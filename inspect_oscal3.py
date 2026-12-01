#!/usr/bin/env python3
import json
BASE = "/opt/data/workspace/scratch/s270_apart/data/"
catalog = json.load(open(BASE + "NIST_SP-800-53_rev5_catalog.json"))["catalog"]
by_id = {}
def index_ctrl(ctrl, by_id):
    by_id[ctrl["id"]] = ctrl
    for sub in ctrl.get("controls", []):
        index_ctrl(sub, by_id)
for group in catalog.get("groups", []):
    for ctrl in group.get("controls", []):
        index_ctrl(ctrl, by_id)

def show(node, depth=0, path=""):
    for part in node.get("parts", []):
        nm = part.get("name", "")
        prose = (part.get("prose") or "").replace("\n", " ")[:60]
        print("  " * depth + f"[{nm}] '{prose}' nsub={len(part.get('parts', []))}")
        if depth < 3:
            show(part, depth + 1)

ctrl = by_id["ac-2"]
print("AC-2 parts tree:")
show(ctrl)
