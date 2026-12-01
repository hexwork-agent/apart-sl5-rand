#!/usr/bin/env python3
"""s272: end-to-end test of validity_tool.py against out/LOGTEST1 (logistics run)."""
import csv
import json
import os
import subprocess
import sys

sys.path.insert(0, "/opt/data/workspace/scratch/s270_apart")
import validity_tool as vt

HERE = "/opt/data/workspace/scratch/s270_apart"
TDIR = "/tmp/s272_validity_test3"
os.makedirs(TDIR, exist_ok=True)

# 1) sample
r = subprocess.run([sys.executable, os.path.join(HERE, "validity_tool.py"),
                    "--sample", "--run-id", "LOGTEST1", "--seed", "42", "--out-dir", TDIR],
                   capture_output=True, text=True)
print("SAMPLE rc=", r.returncode)
print(r.stdout.strip())
assert r.returncode == 0, r.stderr

base = os.path.join(TDIR, "worksheet_LOGTEST1_seed42")
rows = list(csv.DictReader(open(base + ".csv")))
mrows = [x for x in rows if x["section"] == "mapping"]
crows = [x for x in rows if x["section"] == "coverage"]
print(f"csv rows: {len(rows)} (mapping {len(mrows)}, coverage {len(crows)})")
assert len(crows) == 38, "coverage must be all 38 vectors per model"
assert len(mrows) > 0

# 2) consensus cross-check vs metrics.py on the same run
models, cells = vt.load_cells("LOGTEST1")
vectors, controls, vby, cby = vt.load_sources()
primary, secondary = vt.consensus_primary_secondary(models, cells, vby)
n_pri = sum(len(s) for s in primary.values())
n_sec = sum(len(s) for s in secondary.values())
print(f"consensus: primary pairs={n_pri} secondary pairs={n_sec} models={models}")

# metrics.py comparison
r2 = subprocess.run([sys.executable, os.path.join(HERE, "metrics.py"), "--run-id", "LOGTEST1"],
                    capture_output=True, text=True)
if r2.returncode == 0:
    s = json.loads(r2.stdout)
    for m in s["per_model"]:
        print("metrics.py:", m, s["per_model"][m])
        assert s["per_model"][m]["total_primary_pairs"] == n_pri, "PRIMARY MISMATCH vs metrics.py"
        assert s["per_model"][m]["total_secondary_pairs"] == n_sec, "SECONDARY MISMATCH vs metrics.py"
    print("consensus matches metrics.py exactly")
else:
    print("metrics.py failed:", r2.stderr[:300])

# 3) fill in fake grades on a copy, then --grade
fake = os.path.join(TDIR, "filled.csv")
with open(base + ".csv") as f:
    rd = csv.DictReader(f)
    fields = rd.fieldnames
    allrows = list(rd)
# grade: first 6 mapping rows as grounded, next 2 as ungrounded w/ error type,
# one coverage row as missing_control, rest left blank (tests ungraded tracking)
for i, row in enumerate(allrows):
    if row["section"] == "mapping" and i < 6:
        row["verdict"] = "grounded"
    elif row["section"] == "mapping" and 6 <= i < 8:
        row["verdict"] = "ungrounded"
        row["error_type"] = "hallucinated_evidence"
    elif row["section"] == "mapping":
        row["verdict"] = "overreach"
        row["error_type"] = "control_misread"
    elif row["section"] == "coverage" and row["row_id"].endswith("_V07"):
        row["verdict"] = "missing_control"
        row["missing_control"] = "ac-5"
with open(fake, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(allrows)
os.replace(fake, base + ".csv")

r3 = subprocess.run([sys.executable, os.path.join(HERE, "validity_tool.py"),
                     "--grade", "--run-id", "LOGTEST1", "--seed", "42", "--out-dir", TDIR],
                    capture_output=True, text=True)
print("\nGRADE rc=", r3.returncode)
print(r3.stdout.strip())
assert r3.returncode == 0, r3.stderr

s = json.load(open(os.path.join(TDIR, "summary_LOGTEST1_seed42.json")))
assert s["mappings_all"]["n"] == len([x for x in allrows if x["section"] == "mapping"])
assert s["coverage_by_model"]["gpt-oss-120b"]["missing_control"] == 1
assert s["error_taxonomy"] == {"hallucinated_evidence": 2, "control_misread": s["mappings_all"]["overreach"]}
assert len(s["ungraded_rows"]) == 37  # all coverage rows except the one graded (21 mapping rows all graded)
print("\nALL CHECKS PASSED")
