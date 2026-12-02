#!/usr/bin/env python3
"""
Metrics for the SL5 -> RAND mapping pipeline runs.
PREEXISTING code (written 2026-12-01, before the sprint window).

Reads out/<run_id>/ and produces (in out/<run_id>/metrics/):
  coverage.csv       — per vector: primary/secondary control counts + control ids, OC scores
  uncovered.json     — vectors with zero primary coverage, OC-weighted severity
  agreement.json     — Jaccard agreement across (pass, repeat) cells per model + cross-model
  heatmap.csv        — control x category primary-mapping matrix
  summary.json       — headline numbers

Consensus rule: a (model, control, vector) mapping is CONSISTENT if it appears in >= ceil(half)
of the (pass x repeat) cells in which that vector was even considered eligible. Pass A and C map
from the full 38-list (all vectors eligible); Pass B only considers its top-K retrieval set.
For simplicity and transparency: coverage uses the union over passes of each model's consistent
mappings; primary counts require >= 2 consistent cells reporting primary (or 1 primary + 1
secondary counts as secondary).
"""
import argparse, json, os, math
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def load_run(run_id):
    run_dir = os.path.join(OUT, run_id)
    man_path = os.path.join(run_dir, "manifest.json")
    if os.path.exists(man_path):
        man = json.load(open(man_path))
    else:
        man = {"note": "manifest not yet written; models derived from dirs"}
    # s279 fix: pipeline overwrites manifest.json per invocation of a shared
    # run dir (each phase = separate pipeline run) — the model dirs on disk
    # are the ground truth, so union manifest models with discovered dirs.
    man_models = list(man.get("models", []))
    for d in sorted(os.listdir(run_dir)):
        if os.path.isdir(os.path.join(run_dir, d)) and d != "metrics" \
                and d not in man_models:
            man_models.append(d)
    man["models"] = man_models
    cells = []  # (model, pass, rep, control_id, mappings)
    for model in man["models"]:
        mdir = os.path.join(run_dir, model)
        if not os.path.isdir(mdir):
            continue
        for fn in sorted(os.listdir(mdir)):
            m = __import__("re").match(r"([A-C])(\d+)", fn)
            if not m:
                continue
            pass_id, rep = m.group(1), int(m.group(2))
            d = os.path.join(mdir, fn)
            for cf in sorted(os.listdir(d)):
                if not cf.endswith(".json"):
                    continue
                try:
                    rec = json.load(open(os.path.join(d, cf)))
                except json.JSONDecodeError:
                    continue
                cells.append((model, pass_id, rep, cf[:-5],
                              rec.get("mappings", []), rec.get("error")))
    return man, cells


def jaccard(a, b):
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    args = ap.parse_args()

    vectors = json.load(open(os.path.join(HERE, "data", "vectors.json")))
    controls = json.load(open(os.path.join(HERE, "data", "controls.json")))
    vby = {v["id"]: v for v in vectors}
    cby = {c["id"]: c for c in controls}
    man, cells = load_run(args.run_id)
    md = os.path.join(OUT, args.run_id, "metrics")
    os.makedirs(md, exist_ok=True)

    # per (model, control, vector): which cells reported it, and how (primary/secondary)
    reports = defaultdict(lambda: defaultdict(list))  # (m,c,v) -> cellkey -> type
    for model, pass_id, rep, cid, mappings, err in cells:
        if err:
            continue
        cell = f"{pass_id}{rep}"
        for m in mappings:
            vid = str(m.get("vector_id", "")).upper()
            if vid in vby:
                reports[(model, cid, vid)][cell] = m.get("mapping_type", "secondary")

    n_cells_by_model = defaultdict(set)  # model -> set of (pass, rep)
    for model, pass_id, rep, cid, mappings, err in cells:
        n_cells_by_model[model].add((pass_id, rep))
    threshold = {m: (math.ceil(len(cs) / 2) if cs else 1)
                 for m, cs in n_cells_by_model.items()}

    # consensus matrix (per model): a mapping is consistent if >= ceil(half) of the
    # model's own (pass x repeat) cells report it; primary needs that many PRIMARY reports
    primary = defaultdict(set)   # (model, cid) -> vids
    secondary = defaultdict(set)
    for (model, cid, vid), cellmap in reports.items():
        thr = threshold.get(model, 1)
        n_pri = sum(1 for t in cellmap.values() if t == "primary")
        if len(cellmap) >= thr:
            if n_pri >= thr:
                primary[(model, cid)].add(vid)
            else:
                secondary[(model, cid)].add(vid)

    # coverage
    rows = []
    uncovered = []
    for model in man["models"]:
        for v in vectors:
            pri = sorted([cid for (m2, cid) in primary if m2 == model and v["id"] in primary[(m2, cid)]])
            sec = sorted([cid for (m2, cid) in secondary if m2 == model
                          and v["id"] in secondary[(m2, cid)]
                          and v["id"] not in primary[(m2, cid)]])
            oc = v.get("oc_scores") or [0, 0, 0, 0, 0]
            feasible = sum(oc)
            covered = bool(pri)
            row = {"model": model, "vector_id": v["id"], "name": v["name"],
                   "category": v["category_id"], "oc": oc, "oc_sum": feasible,
                   "rapid_change": v.get("oc_rapid_change", False),
                   "n_primary": len(pri), "n_secondary": len(sec),
                   "primary": pri, "secondary": sec, "covered_primary": covered}
            rows.append(row)
            if not covered:
                uncovered.append({"model": model, "vector_id": v["id"], "name": v["name"],
                                  "category": v["category_id"], "oc": oc, "oc_sum": feasible,
                                  "rapid_change": v.get("oc_rapid_change", False),
                                  "secondary_only": sec})
    uncovered.sort(key=lambda r: (-r["oc_sum"], r["vector_id"]))
    with open(os.path.join(md, "coverage.csv"), "w") as f:
        import csv
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            r2 = dict(r); r2["primary"] = ";".join(r["primary"]); r2["secondary"] = ";".join(r["secondary"])
            w.writerow(r2)
    with open(os.path.join(md, "uncovered.json"), "w") as f:
        json.dump(uncovered, f, indent=1)

    # agreement: per model, per control, Jaccard across cells
    agree = {"per_control_jaccard": {}, "mean_jaccard": {}, "cross_model_jaccard": {}}
    for model in man["models"]:
        vals = []
        per_c = {}
        for cid in [c["id"] for c in controls]:
            cellsets = defaultdict(set)
            for (m2, c2, vid), cellmap in reports.items():
                if m2 == model and c2 == cid:
                    for cell in cellmap:
                        cellsets[cell].add(vid)
            if len(cellsets) >= 2:
                ks = list(cellsets)
                js = [jaccard(cellsets[a], cellsets[b]) for i, a in enumerate(ks) for b in ks[i + 1:]]
                if js:
                    per_c[cid] = round(sum(js) / len(js), 3)
                    vals.append(sum(js) / len(js))
        agree["per_control_jaccard"][model] = per_c
        agree["mean_jaccard"][model] = round(sum(vals) / len(vals), 3) if vals else None
    # cross-model: per control, jaccard(union of model1 cells, union of model2 cells)
    models = man["models"]
    if len(models) >= 2:
        for cid in [c["id"] for c in controls]:
            sets = []
            for model in models:
                s = set()
                for (m2, c2, vid), cellmap in reports.items():
                    if m2 == model and c2 == cid:
                        s.add(vid)
                sets.append(s)
            agree["cross_model_jaccard"][cid] = round(jaccard(sets[0], sets[1]), 3)
    with open(os.path.join(md, "agreement.json"), "w") as f:
        json.dump(agree, f, indent=1)

    # heatmap control x category (primary, first model)
    import csv
    cat_ids = list(dict.fromkeys(v["category_id"] for v in vectors))
    with open(os.path.join(md, "heatmap.csv"), "w") as f:
        w = csv.writer(f)
        w.writerow(["control_id"] + cat_ids)
        for c in controls:
            row = [c["id"]]
            for model in [models[0]]:
                pass
            row = [c["id"]]
            for cat in cat_ids:
                n = 0
                for v in vectors:
                    if v["category_id"] == cat and v["id"] in primary.get((models[0], c["id"]), set()):
                        n += 1
                row.append(n)
            w.writerow(row)

    # summary
    summary = {"run_id": args.run_id, "smoke": man.get("smoke"),
               "models": man["models"],
               "n_cells": {m: len(cs) for m, cs in n_cells_by_model.items()},
               "consensus_threshold": {m: threshold[m] for m in threshold},
               "per_model": {}, "elapsed_s": man.get("elapsed_s")}
    for model in man["models"]:
        mrows = [r for r in rows if r["model"] == model]
        cov = [r for r in mrows if r["covered_primary"]]
        summary["per_model"][model] = {
            "vectors_covered_primary": len(cov),
            "vectors_uncovered": len(mrows) - len(cov),
            "total_primary_pairs": sum(r["n_primary"] for r in mrows),
            "total_secondary_pairs": sum(r["n_secondary"] for r in mrows),
            "mean_jaccard": agree["mean_jaccard"].get(model),
        }
    cm = [v for k, v in agree["cross_model_jaccard"].items()]
    if cm:
        summary["cross_model_mean_jaccard"] = round(sum(cm) / len(cm), 3)
    # span faithfulness (pass B auto-check)
    n_c_total = n_c_ok = n_v_total = n_v_ok = 0
    for model, pass_id, rep, cid, mappings, err in cells:
        if pass_id != "B":
            continue
        for m in mappings:
            sf = m.get("span_faithful")
            if not sf:
                continue
            if sf.get("control") is not None:
                n_c_total += 1
                n_c_ok += int(sf["control"])
            if sf.get("vector") is not None:
                n_v_total += 1
                n_v_ok += int(sf["vector"])
    summary["span_faithfulness_passB"] = {
        "control_spans": [n_c_ok, n_c_total],
        "vector_spans": [n_v_ok, n_v_total],
        "control_pct": round(100 * n_c_ok / n_c_total, 1) if n_c_total else None,
        "vector_pct": round(100 * n_v_ok / n_v_total, 1) if n_v_total else None,
    }
    with open(os.path.join(md, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
