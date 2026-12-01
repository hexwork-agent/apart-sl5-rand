#!/usr/bin/env python3
"""Latency/quality test: 3 configs for the real Pass A prompt (ac-2)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pipeline import chat, extract_json, control_text, vector_list_brief

vectors = json.load(open("data/vectors.json"))
ctrl = json.load(open("data/controls.json"))[0]
user = (control_text(ctrl) + "\n\n"
        "The following is a list of 38 distinct AI-model-attack vectors from RAND report RRA2849-1 "
        "(id [category] name):\n\n" + vector_list_brief(vectors) + "\n\n"
        "Task: identify every vector this control addresses. Classify each as 'primary' (a "
        "core requirement of the control directly mitigates/detects the vector) or 'secondary' "
        "(the control contributes only indirectly/partially).\n\n"
        'Respond with JSON: {"mappings":[{"vector_id":"V01","mapping_type":"primary",'
        '"confidence":0.0,"rationale":"one sentence"}]}')

SYSTEM = ("You are a senior AI-security analyst mapping security controls to specific attack vectors. "
          "Respond in strict JSON only.")

configs = [
    ("qwen mt16k",        "qwen3.8-27b",  user,                     16384),
    ("gptoss mt16k",      "gpt-oss-120b", user,                     16384),
    ("qwen mt16k /no_think", "qwen3.8-27b", user + "\n\n/no_think", 16384),
]
for label, model, usr, mt in configs:
    t0 = time.time()
    try:
        content, usage = chat(model, [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": usr}], max_tokens=mt, temperature=0.0)
        dt = time.time() - t0
        ok = False
        n = 0
        try:
            j = extract_json(content)
            ok = True
            n = len(j.get("mappings", []))
        except ValueError as e:
            pass
        print(f"{label}: {dt:.0f}s content={len(content)}ch json={ok} mappings={n} usage={usage}")
    except Exception as e:
        print(f"{label}: FAILED {time.time()-t0:.0f}s {repr(e)[:200]}")
