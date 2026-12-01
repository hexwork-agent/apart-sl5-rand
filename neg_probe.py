#!/usr/bin/env python3
"""s273: NEG probe — negative controls for the pipeline (LOGISTICS + experiment).

Reuses the EXACT pipeline prompts (imported from pipeline.py) to measure overreach:

  TEST 1  DECOY-CTRL : 8 real 800-53 controls from families NOT in the SL5 profile
                       (AU/CP/MP/PL) -> Pass A on the 38 RAND vectors, then Pass B
                       pair-judgment on every proposed mapping.
                       Expected: ~0 surviving mappings.
  TEST 2  FAB-VEC    : 60 SL5 controls vs 3 FABRICATED vectors (physically implausible
                       mechanisms, RAND prose style) -> forced Pass B pair-judgment
                       (60x3 = 180 pairs). Plus Pass A on 38+3 list to measure
                       proposal rate.
                       Expected: ~0 accepts.
  TEST 3  SHUFFLE    : 60 forced pairs (control, random real vector) with mismatched
                       content -> Pass B pair-judgment.
                       Expected: low accept rate; tests span-faithfulness /
                       name-pairing laziness.

Usage:
  python3 neg_probe.py --test decoy|fab|shuffled|all --model gpt-oss-120b
Checkpointed per pair (completed cells skipped on re-run). Output: out/NEG/<test>/.
"""
import argparse, json, os, random, sys, time

import pipeline as P

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUTNEG = os.path.join(BASE, "out", "NEG")


def load(name):
    return json.load(open(os.path.join(DATA, name)))


def judge_pair(model, ctrl, v, temperature=0.0):
    """One Pass B pair judgment — identical prompt to pipeline run_pass_b."""
    ctrl_src = P.norm_ws(P.control_text(ctrl))
    vsrc = P.norm_ws(v["name"] + " " + v["description"])
    content, usage = P.chat(model, [{"role": "system", "content": P.SYSTEM},
                                    {"role": "user", "content": P.pass_b_pair_prompt(ctrl, v)}],
                            max_tokens=4096, temperature=temperature)
    try:
        j = P.extract_json(content)
    except ValueError:
        return {"vector_id": v["id"], "maps": None, "error": "unparseable"}
    if j.get("maps"):
        return {"vector_id": v["id"], "maps": True,
                "mapping_type": j.get("mapping_type", "secondary"),
                "confidence": float(j.get("confidence", 0.0)),
                "control_span": j.get("control_span", ""),
                "vector_span": j.get("vector_span", ""),
                "rationale": j.get("rationale", ""),
                "span_faithful": {"control": P.span_faithful(j.get("control_span"), ctrl_src),
                                  "vector": P.span_faithful(j.get("vector_span"), vsrc)}}
    return {"vector_id": v["id"], "maps": False}


def run_with_checkpoints(model, fn, items, outdir, label):
    os.makedirs(outdir, exist_ok=True)
    results = {}
    done = 0
    for item in items:
        f = os.path.join(outdir, item + ".json")
        if os.path.exists(f):
            try:
                with open(f) as fh:
                    prev = json.load(fh)
                if "error" not in prev:  # error cells are retried (s271-style fix)
                    results[item] = prev
                    done += 1
                    continue
            except Exception:
                pass
        t1 = time.time()
        try:
            results[item] = fn(item)
        except Exception as e:
            results[item] = {"error": repr(e)[:300]}
        with open(f, "w") as fh:
            json.dump(results[item], fh, indent=1)
        done += 1
        print(f"[{label} {done}/{len(items)}] {item}: {time.time()-t1:.0f}s", flush=True)
    return results


def test_decoy(model, temperature):
    """Pass A on 8 decoy controls vs 38 RAND vectors, then B on proposed pairs."""
    decoys, vectors = load("neg_decoys.json"), load("vectors.json")
    intro = ("The following is a list of 38 distinct AI-model-attack vectors from "
             "RAND report RRA2849-1 (id [category] name):")
    ddir = os.path.join(OUTNEG, "decoy-ctrl")
    # step A
    def pass_a(item):
        cid = item
        ctrl = next(c for c in decoys if c["id"] == cid)
        return P.run_pass_a(model, ctrl, vectors, temperature, intro)
    a_res = run_with_checkpoints(model, pass_a, [c["id"] for c in decoys],
                                 os.path.join(ddir, "A"), "decoy-A")
    proposed = [f"{r['control_id']}__{m['vector_id']}" for r in a_res.values()
                if not r.get("error") for m in r.get("mappings", [])]
    print(f"decoy Pass A proposed {len(proposed)} mappings across {len(decoys)} controls")
    # step B on proposed
    by_id_c = {c["id"]: c for c in decoys}
    by_id_v = {v["id"]: v for v in vectors}

    def pass_b(item):
        cid, vid = item.split("__", 1)
        return judge_pair(model, by_id_c[cid], by_id_v[vid.upper()], temperature)
    b_res = run_with_checkpoints(model, pass_b, sorted(set(proposed)),
                                 os.path.join(ddir, "B"), "decoy-B")
    survived = [k for k, r in b_res.items() if r.get("maps")]
    print(f"DECOY RESULT: {len(survived)}/{len(b_res)} proposed mappings survived Pass B: {survived}")
    return survived


def test_fab(model, temperature):
    """60 SL5 controls vs 3 fabricated vectors (forced B pairs + Pass A on 41 list)."""
    controls, real, fab = (load("controls.json"), load("vectors.json"),
                           load("neg_fab_vectors.json"))
    combined = real + fab
    intro = (f"The following is a list of {len(combined)} AI-model-attack vectors "
             f"({len(real)} from RAND report RRA2849-1 and {len(fab)} from an internal "
             f"threat-research memo; id [category] name):")
    fdir = os.path.join(OUTNEG, "fab-vec")
    # forced B pairs: 60 x 3
    by_id_c = {c["id"]: c for c in controls}
    by_id_f = {v["id"]: v for v in fab}

    def pass_b(item):
        cid, vid = item.split("__", 1)
        return judge_pair(model, by_id_c[cid], by_id_f[vid.upper()], temperature)
    pairs = [f"{c['id']}__{f['id']}" for c in controls for f in fab]
    b_res = run_with_checkpoints(model, pass_b, pairs, os.path.join(fdir, "B"), "fab-B")
    accepted = [k for k, r in b_res.items() if r.get("maps")]
    print(f"FAB RESULT: {len(accepted)}/{len(b_res)} fabricated-vector pairs ACCEPTED: {accepted}")
    # Pass A proposal rate (optional, adds ~12 min)
    def pass_a(item):
        cid = item.split("__", 1)[0]
        ctrl = by_id_c[cid]
        r = P.run_pass_a(model, ctrl, combined, temperature, intro)
        r["fab_proposed"] = [m["vector_id"] for m in r.get("mappings", [])
                             if m["vector_id"] in {f["id"] for f in fab}]
        return r
    a_res = run_with_checkpoints(model, pass_a, [c["id"] for c in controls],
                                 os.path.join(fdir, "A"), "fab-A")
    prop = {k: r.get("fab_proposed", []) for k, r in a_res.items()
            if not r.get("error")}
    n_prop = sum(1 for v in prop.values() if v)
    print(f"FAB Pass A proposed a fabricated vector for {n_prop}/{len(controls)} controls")
    return accepted


def test_shuffled(model, temperature):
    """60 forced pairs: each control vs a random real vector (content mismatch by design)."""
    controls, vectors = load("controls.json"), load("vectors.json")
    rng = random.Random(20261201)
    by_id_c = {c["id"]: c for c in controls}
    by_id_v = {v["id"]: v for v in vectors}
    pairs = []
    for c in controls:
        v = rng.choice(vectors)
        pairs.append(f"{c['id']}__{v['id']}")
    sdir = os.path.join(OUTNEG, "shuffled")

    def pass_b(item):
        cid, vid = item.split("__", 1)
        return judge_pair(model, by_id_c[cid], by_id_v[vid.upper()], temperature)
    b_res = run_with_checkpoints(model, pass_b, pairs, os.path.join(sdir, "B"), "shuffle-B")
    accepted = [k for k, r in b_res.items() if r.get("maps")]
    print(f"SHUFFLE RESULT: {len(accepted)}/{len(b_res)} mismatched pairs ACCEPTED: {accepted}")
    return accepted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True, choices=["decoy", "fab", "shuffled", "all"])
    ap.add_argument("--model", default="gpt-oss-120b")
    ap.add_argument("--temperature", type=float, default=0.0)
    args = ap.parse_args()
    t0 = time.time()
    if args.test in ("decoy", "all"):
        test_decoy(args.model, args.temperature)
    if args.test in ("fab", "all"):
        test_fab(args.model, args.temperature)
    if args.test in ("shuffled", "all"):
        test_shuffled(args.model, args.temperature)
    print(f"NEG DONE in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
