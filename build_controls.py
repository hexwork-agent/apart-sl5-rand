#!/usr/bin/env python3
"""Build data/controls.json: the 60 SL5 controls with NIST statement text + SL5 guidance + params."""
import json

BASE = "/opt/data/workspace/scratch/s270_apart/data/"

profile = json.load(open(BASE + "sl5-profile.json"))["profile"]
catalog = json.load(open(BASE + "NIST_SP-800-53_rev5_catalog.json"))["catalog"]

# 1) Collect SL5 control ids from imports
sl5_ids = []
for imp in profile["imports"]:
    for inc in imp.get("include-controls", []):
        sl5_ids += inc.get("with-ids", [])
print("sl5 ids from profile:", len(sl5_ids))
print(sl5_ids)

# 2) Index catalog controls by id
by_id = {}
for group in catalog.get("groups", []):
    for ctrl in group.get("controls", []):
        _index_ctrl(ctrl, by_id) if False else None
def index_ctrl(ctrl, by_id):
    by_id[ctrl["id"]] = ctrl
    for sub in ctrl.get("controls", []):
        index_ctrl(sub, by_id)
for group in catalog.get("groups", []):
    for ctrl in group.get("controls", []):
        index_ctrl(ctrl, by_id)
print("catalog indexed controls:", len(by_id))

# 3) set-parameters and alters from profile modify
set_params = {sp["param-id"]: sp.get("values", []) for sp in profile["modify"].get("set-parameters", [])}
alters = {a["control-id"]: a for a in profile["modify"].get("alters", [])}

def extract_parts(node, name_filter=None):
    """Yield (name, prose) from parts, recursively through party/statement parts."""
    out = []
    for part in node.get("parts", []):
        nm = part.get("name", "")
        if name_filter is None or nm in name_filter:
            out.append(part.get("prose", ""))
        out.extend(extract_parts(part, name_filter))
    return out

def all_prose(node):
    out = []
    if node.get("prose"):
        out.append(node["prose"].strip())
    for part in node.get("parts", []):
        out.extend(all_prose(part))
    return out

def get_statement(ctrl):
    texts = []
    for sp in ctrl.get("parts", []):
        if sp.get("name") == "statement":
            texts.extend(all_prose(sp))
    return " ".join(t for t in texts if t)

controls = []
missing = []
for cid in sl5_ids:
    fam = cid.split("-")[0]
    if cid.startswith("sr-13"):
        # SR-13 from the local 800-161 catalog (fetched separately)
        try:
            src161 = json.load(open(BASE + "sr13_catalog.json"))["catalog"]["groups"][0]["controls"][0]
            ctrl = src161
        except Exception as e:
            missing.append((cid, str(e)))
            continue
        title = ctrl.get("title", "")
        stmt = get_statement(ctrl)
    else:
        ctrl = by_id.get(cid)
        if not ctrl:
            missing.append((cid, "not in catalog"))
            continue
        title = ctrl.get("title", "")
        stmt = get_statement(ctrl)
    # parameters
    params = {}
    for p in ctrl.get("params", []):
        pid = p["id"]
        default = " / ".join(p.get("values", []))
        params[pid] = set_params.get(pid, [default] if default else [])
    # SL5 supplemental guidance from alters
    sl5g = []
    alt = alters.get(cid)
    if alt:
        for add in alt.get("adds", []):
            for part in add.get("parts", []):
                if "sl5" in (part.get("class", "") or "") or "guidance" in (part.get("class", "") or ""):
                    sl5g.append(part.get("prose", ""))
                else:
                    sl5g.append(part.get("prose", ""))
    controls.append({
        "id": cid,
        "family": fam.upper(),
        "name": title,
        "nist_statement": stmt,
        "parameters": params,
        "sl5_guidance": " ".join(g for g in sl5g if g),
        "has_alters": bool(alt),
    })

json.dump(controls, open(BASE + "controls.json", "w"), indent=1)
print(f"wrote {len(controls)} controls -> controls.json")
print("missing:", missing)
# family counts
from collections import Counter
c = Counter(x["family"] for x in controls)
print("family counts:", dict(sorted(c.items())))
# sample
s = controls[0]
print("SAMPLE:", json.dumps(s, indent=1)[:900])
