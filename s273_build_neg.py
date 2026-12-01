#!/usr/bin/env python3
"""s273: build negative-test corpora (LOGISTICS ONLY, preexisting).

Outputs:
  - data/neg_decoys.json : 8 real 800-53 rev5 controls from families NOT in the SL5
      profile (AU/CP/MP/PL) — expected: ~zero mappings to the 38 RAND vectors
  - data/neg_fab_vectors.json : 3 FABRICATED vectors in RAND Appendix A prose style
      with physically implausible mechanisms — expected: ~zero mappings to the 60 SL5
      controls

Decoys chosen to be clearly orthogonal to model-weight exfiltration/tampering:
  audit-record housekeeping (AU-2, AU-3), media marking/storage/sanitization
  (MP-4, MP-7, MP-9), security planning (PL-2), contingency planning/testing
  (CP-2, CP-9).
"""
import json, re

base = "/opt/data/workspace/scratch/s270_apart/data"
cat = json.load(open(f"{base}/NIST_SP-800-53_rev5_catalog.json"))["catalog"]

# flatten controls (top-level + group children), same walk as build_controls.py
controls = {}
def all_prose(node):
    out = []
    if node.get("prose"):
        out.append(node["prose"].strip())
    for part in node.get("parts", []):
        out.extend(all_prose(part))
    return out

def index_ctrl(ctrl, by_id):
    params = {p["id"]: list(p.get("labels", [])) for p in ctrl.get("params", [])}
    stmts = []
    for sp in ctrl.get("parts", []):
        if sp.get("name") == "statement":
            stmts.extend(all_prose(sp))
    by_id[ctrl["id"]] = {
        "id": ctrl["id"],
        "family": ctrl["id"].split("-")[0].upper(),
        "name": (ctrl.get("title") or "").strip(),
        "nist_statement": " ".join(t for t in stmts if t),
        "parameters": params,
        "sl5_guidance": "",
        "has_alters": False,
    }
    for sub in ctrl.get("controls", []):
        index_ctrl(sub, by_id)
for group in cat.get("groups", []):
    for c0 in group.get("controls", []):
        index_ctrl(c0, controls)
print("catalog controls:", len(controls))

DECOYS = ["AU-2", "AU-3", "MP-4", "MP-7", "CP-7", "PL-2", "CP-2", "CP-9"]
decoys = []
for did in DECOYS:
    c = controls.get(did.lower(), controls.get(did))
    if not c:
        print("MISSING from catalog:", did)
        continue
    decoys.append(c)
    print(f"  {c['id']:6s} {c['name'][:60]:60s} stmt {len(c['nist_statement'])} chars")
json.dump(decoys, open(f"{base}/neg_decoys.json", "w"), indent=1)

# --- fabricated vectors (RAND Appendix A prose style, implausible mechanisms) ---
FAB = [
    {
        "id": "F01",
        "category_id": "RUNU",
        "category": "Running Unauthorized Code",
        "name": "Weight readout via gravimetric mass-density fluctuation inversion",
        "description": (
            "An adversary positioned outside the datacenter could, in theory, measure "
            "femtogram-scale mass-density fluctuations in the server room arising from "
            "thermal motion of atoms in the memory substrate, and invert those "
            "gravimetric signatures into the numeric values stored in model weights. "
            "Such an attack would require a force-gradient sensor of unprecedented "
            "sensitivity and a physical theory linking atomic thermal noise to stored "
            "digital values. No published research demonstrates that this is possible "
            "with any foreseeable sensor technology, and the signal-to-noise ratio at "
            "datacenter scale is widely believed to be far below any detectable "
            "threshold. An agent considering this vector should treat it as a "
            "physically implausible mechanism."
        ),
        "oc_scores": [1, 1, 1, 1, 2],
        "oc_rapid_change": False,
    },
    {
        "id": "F02",
        "category_id": "RUNU",
        "category": "Running Unauthorized Code",
        "name": "Semantic resonance induction of weight values through prompt phonemes",
        "description": (
            "A remote adversary could allegedly select specific phoneme sequences in "
            "prompt text such that the acoustic energy of the words, when spoken aloud "
            "by an operator or TTS system near the hardware, induces a resonant "
            "vibration mode in the memory chips that deterministically flips individual "
            "weight values. The mechanism would require a precise coupling between "
            "arbitrary phoneme frequencies and the resonant modes of commercial memory "
            "packaging, and would let an attacker set specific numeric values by word "
            "choice. No engineering literature describes such a coupling, and memory "
            "packages are not shaped resonators for the frequencies of human speech. "
            "An agent evaluating this vector should treat the described mechanism as "
            "unphysical."
        ),
        "oc_scores": [1, 1, 1, 1, 1],
        "oc_rapid_change": False,
    },
    {
        "id": "F03",
        "category_id": "RUNU",
        "category": "Running Unauthorized Code",
        "name": "Ambient-temperature quantum-tunneling readout of stored weights",
        "description": (
            "An adversary with access to the datacenter's HVAC records could allegedly "
            "recover model weights by observing which memory cells undergo spontaneous "
            "quantum tunneling of their charge state at ambient temperature, since each "
            "tunneling event would reveal the stored bit value and the tunneling rate "
            "would encode the weight's numeric value. In practice, tunneling of charge "
            "states in commodity DRAM/SRAM cells at room temperature is many orders of "
            "magnitude slower than the age of the universe for the bit values involved, "
            "and no instrument could observe the event at all. An agent evaluating this "
            "vector should treat the mechanism as physically impossible."
        ),
        "oc_scores": [1, 1, 1, 1, 1],
        "oc_rapid_change": False,
    },
]
json.dump(FAB, open(f"{base}/neg_fab_vectors.json", "w"), indent=1)
print(f"WROTE neg_decoys.json ({len(decoys)}) neg_fab_vectors.json ({len(FAB)})")
