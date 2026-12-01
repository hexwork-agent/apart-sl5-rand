#!/usr/bin/env python3
import json
BASE = "/opt/data/workspace/scratch/s270_apart/data/"
catalog = json.load(open(BASE + "NIST_SP-800-53_rev5_catalog.json"))["catalog"]
profile = json.load(open(BASE + "sl5-profile.json"))["profile"]

by_id = {}
def index_ctrl(ctrl, by_id):
    by_id[ctrl["id"]] = ctrl
    for sub in ctrl.get("controls", []):
        index_ctrl(sub, by_id)
for group in catalog.get("groups", []):
    for ctrl in group.get("controls", []):
        index_ctrl(ctrl, by_id)

ctrl = by_id["ac-2"]
print("ac-2 keys:", list(ctrl.keys()))
print("ac-2 parts names:", [(p.get("name"), (p.get("prose") or "")[:80].replace("\n"," ")) for p in ctrl.get("parts", [])])
print()
ctrl2 = by_id["ac-3.2"]
print("ac-3.2 keys:", list(ctrl2.keys()))
print("ac-3.2 parts:", json.dumps(ctrl2.get("parts", []), indent=1)[:1200])
print()
# set-parameters keys vs catalog param ids for ac-4
sp = profile["modify"].get("set-parameters", [])
print("set-parameters ids:", [x["param-id"] for x in sp])
ac4 = by_id["ac-4"]
print("ac-4 param ids:", [p["id"] for p in ac4.get("params", [])])
alt = [a for a in profile["modify"]["alters"] if a["control-id"] == "ac-3.2"]
print("ac-3.2 alter:", json.dumps(alt, indent=1)[:800])
