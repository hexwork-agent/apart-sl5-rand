#!/usr/bin/env python3
"""s273: score the GTVAL run against CTID ground truth.

Precision: of pipeline-accepted (control, technique) pairs, share present in
          the CTID "mitigates" labels (per control).
Recall:   of CTID GT pairs for the 20 overlapped controls, share surfaced.

Reports per pass (A proposals, B survivors) + aggregate, and per-control
spread. Run after pipeline.py --run-id GTVAL completes.
"""
import json, os, sys
from collections import defaultdict

BASE = "/opt/data/workspace/scratch/s270_apart"
RUN = os.path.join(BASE, "out", "GTVAL", "gpt-oss-120b")
gt = json.load(open(os.path.join(BASE, "data", "gt_labels.json")))


def load_pass(pid):
    """{control_id: set(technique_ids)} for one pass."""
    out = {}
    d = os.path.join(RUN, pid)
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json"):
            continue
        rec = json.load(open(os.path.join(d, f)))
        if rec.get("mappings") is None:
            print(f"  !! {pid}/{f}: error cell: {rec.get('error', '?')[:80]}", file=sys.stderr)
            continue
        out[rec["control_id"]] = {m["vector_id"].upper() for m in rec["mappings"]}
    return out


def score(proposed, label, name):
    tp = fp = fn = 0
    per_ctrl = []
    for cid, lab in label.items():
        labu = {t.upper() for t in lab}
        got = proposed.get(cid, set())
        tp += len(got & labu)
        fp += len(got - labu)
        fn += len(labu - got)
        per_ctrl.append((cid, len(labu), len(got), len(got & labu)))
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    print(f"{name}: accepted={tp + fp}  TP={tp} FP={fp} FN={fn}  "
          f"precision={prec:.3f}  recall={rec:.3f}")
    print("  per-control (ctrl, n_gt, n_accepted, n_tp):")
    for cid, ngt, nacc, ntp in sorted(per_ctrl, key=lambda x: -x[3] / (x[1] or 1)):
        print(f"    {cid:<10} gt={ngt:<4} acc={nacc:<4} tp={ntp:<4} "
              f"p={ntp / nacc if nacc else float('nan'):.2f} r={ntp / ngt if ngt else float('nan'):.2f}")
    return prec, rec


def main():
    a = load_pass("A1")
    b = load_pass("B1")
    print(f"pass A cells: {len(a)}   pass B cells: {len(b)}\n")
    score(a, gt, "PASS A (proposals)")
    print()
    score(b, gt, "PASS B (retrieval+judgment survivors)")


if __name__ == "__main__":
    main()
