#!/usr/bin/env python3
"""Test /v1/embeddings on GPUStack + numpy availability."""
import json, urllib.request

gk = None
for ln in open("/opt/data/.env"):
    ln = ln.strip()
    if ln.startswith("GPUSTACK_API_KEY="):
        gk = ln.split("=", 1)[1].strip()

r = urllib.request.Request(
    "https://gpustack.unibe.ch/v1/embeddings",
    data=json.dumps({"model": "qwen3-embedding-4b",
                     "input": ["Air-gap the SL5 network", "physical intrusion via datacenter"]}).encode(),
    headers={"Authorization": f"Bearer {gk}", "Content-Type": "application/json"})
try:
    with urllib.request.urlopen(r, timeout=60) as resp:
        j = json.loads(resp.read().decode())
    d = j["data"]
    print("OK:", len(d), "vectors, dim:", len(d[0]["embedding"]), "| usage:", j.get("usage"))
    import numpy as np
    a, b = np.array(d[0]["embedding"]), np.array(d[1]["embedding"])
    cos = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
    print("numpy OK, cosine(dissimilar pair) =", round(cos, 4))
except Exception as e:
    import traceback; traceback.print_exc()
