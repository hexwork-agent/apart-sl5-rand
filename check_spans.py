#!/usr/bin/env python3
"""Verify improved span_faithful on the two SMOKE1 cases."""
import json, re, sys
sys.path.insert(0, "/opt/data/workspace/scratch/s270_apart")
from pipeline import span_faithful, norm_ws

vectors = json.load(open("/opt/data/workspace/scratch/s270_apart/data/vectors.json"))
v8 = next(v for v in vectors if v["id"] == "V08")
v33 = next(v for v in vectors if v["id"] == "V33")

q1 = "using mimikatz to extract user passwords out of RAM and access additional machines using the same credentials"
q2 = "Require approvals ... for requests to create accounts; Monitor the use of accounts; Notify ... when users are terminated or transferred"

print("V08 desc head:", norm_ws(v8["description"])[:400])
print()
print("V08 quote faithful?", span_faithful(q1, v8["description"]))
print()
print("V33 desc head:", norm_ws(v33["description"])[:400])
print()
print("V33 quote faithful?", span_faithful(q2, v33["description"]))

# manual check: is 'mimikatz' even in V08?
print()
print("mimikatz in V08?", "mimikatz" in norm_ws(v8["description"]))
print("RAM in V08?", "ram" in norm_ws(v8["description"]))
