#!/usr/bin/env python3
"""
Validity-audit tooling for the SL5 -> RAND mapping runs (APART, A2H).
PREEXISTING code (written 2026-12-01, before the sprint window).

Stratified-sample design (fixed seed, default 42):
  1. Mapping-level: ALL mappings (every pass, every cell) for 5 randomly
     selected controls. Each mapping is graded against the two source texts:
       verdict    = grounded | overreach | ungrounded
       error_type = hallucinated_evidence | control_misread | vector_misread |
                    category_confusion | retrieval_artifact | other | ''
  2. Coverage-level: ALL 38 per-vector coverage sets (consensus primary +
     secondary, per model). Each set is graded:
       verdict    = correct | missing_control | spurious_control
       missing_control / spurious_control = control id(s), '' if none

Usage:
  python3 validity_tool.py --sample --run-id MAIN [--seed 42] [--out-dir validity]
      -> validity/worksheet_<run>_seed<seed>.csv   (grader fills verdict columns)
         validity/worksheet_<run>_seed<seed>.md    (human-readable reference)
  python3 validity_tool.py --grade  --run-id MAIN [--seed 42] [--out-dir validity]
      -> validity/summary_<run>_seed<seed>.json    (rates + error taxonomy)

The consensus rule mirrors metrics.py exactly (consistent = appears in >=
ceil(half of the model's cells); primary needs that many primary reports).
"""
import argparse
import csv
import json
import math
import os
import random
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

VERDICTS = {"grounded", "overreach", "ungrounded"}
ERR_TYPES = {"hallucinated_evidence", "control_misread", "vector_misread",
             "category_confusion", "retrieval_artifact", "other"}
COV_VERDICTS = {"correct", "missing_control", "spurious_control"}
HI_CONF = 0.8  # "high-confidence" mapping cutoff for rate reporting

CSV_FIELDS = ["row_id", "section", "model", "pass", "rep", "control_id",
              "vector_id", "mapping_type", "confidence", "control_span",
              "vector_span", "span_faithful", "score", "rationale",
              "control_text", "vector_text", "verdict", "error_type",
              "missing_control", "spurious_control", "note"]


def load_sources():
    vectors = json.load(open(os.path.join(HERE, "data", "vectors.json")))
    controls = json.load(open(os.path.join(HERE, "data", "controls.json")))
    vby = {v["id"]: v for v in vectors}
    cby = {c["id"]: c for c in controls}
    return vectors, controls, vby, cby


def load_cells(run_id):
    """Same cell loading as metrics.py. Returns (models, cells) where cells is
    a list of (model, pass, rep, control_id, mappings, error)."""
    run_dir = os.path.join(OUT, run_id)
    man_path = os.path.join(run_dir, "manifest.json")
    if os.path.exists(man_path):
        models = list(json.load(open(man_path)).get("models", []))
    else:
        models = []
    # s279 fix: the pipeline OVERWRITES manifest.json on every invocation of a
    # shared run dir, so the manifest only ever reflects the LAST phase. The
    # model dirs on disk are the ground truth — union them in.
    for d in sorted(os.listdir(run_dir)):
        if os.path.isdir(os.path.join(run_dir, d)) and d != "metrics" \
                and d not in models:
            models.append(d)
    cells = []
    for model in models:
        mdir = os.path.join(run_dir, model)
        if not os.path.isdir(mdir):
            continue
        for fn in sorted(os.listdir(mdir)):
            m = re.match(r"([A-C])(\d+)", fn)
            if not m:
                continue
            d = os.path.join(mdir, fn)
            for cf in sorted(os.listdir(d)):
                if not cf.endswith(".json"):
                    continue
                try:
                    rec = json.load(open(os.path.join(d, cf)))
                except json.JSONDecodeError:
                    continue
                cells.append((model, m.group(1), int(m.group(2)), cf[:-5],
                              rec.get("mappings", []), rec.get("error")))
    return models, cells


def consensus_primary_secondary(models, cells, vby):
    """Mirror metrics.py: return {(model, cid): set(vids)} primary and
    secondary under the >= ceil(half) consensus rule."""
    reports = defaultdict(lambda: defaultdict(list))
    for model, pass_id, rep, cid, mappings, err in cells:
        if err:
            continue
        for m in mappings:
            vid = str(m.get("vector_id", "")).upper()
            if vid in vby:
                reports[(model, cid, vid)][f"{pass_id}{rep}"] = m.get("mapping_type", "secondary")
    n_cells = defaultdict(set)
    for model, pass_id, rep, cid, mappings, err in cells:
        n_cells[model].add((pass_id, rep))
    thr = {m: (math.ceil(len(cs) / 2) if cs else 1) for m, cs in n_cells.items()}
    primary = defaultdict(set)
    secondary = defaultdict(set)
    for (model, cid, vid), cellmap in reports.items():
        t = thr.get(model, 1)
        n_pri = sum(1 for x in cellmap.values() if x == "primary")
        if len(cellmap) >= t:
            (primary if n_pri >= t else secondary)[(model, cid)].add(vid)
    return primary, secondary


def control_text(c):
    """MUST mirror pipeline.control_text() exactly — this is the text the model
    saw, so spans quoted from the SL5 guidance are legitimate evidence
    (s279 fix: the old version omitted guidance and made guidance-derived
    spans look fabricated to the grader)."""
    parts = [f"Control {c['id']} — {c['name']} (family: {c.get('family','')})",
             "", "Requirements text:"]
    stmt = re.sub(r"\{\{\s*insert:\s*param,\s*(\w+)\s*\}\}", r"[\1]",
                  c.get("nist_statement", ""))
    parts.append(stmt)
    if c.get("sl5_guidance"):
        parts += ["", "SL5 supplemental guidance:", c["sl5_guidance"]]
    return "\n".join(parts)


def build_sample(models, cells, vby, cby, seed, rep_filter=None, min_conf=None):
    """rep_filter: only this 1-based rep per (model, pass) — reps measure
    consistency (metrics.py); the validity audit needs one representative rep.
    min_conf: keep only mappings with confidence >= min_conf (default: all)."""
    rng = random.Random(seed)
    control_ids = sorted(cby)
    sampled = sorted(rng.sample(control_ids, min(5, len(control_ids))))

    def sf_label(v):
        return "-" if v is None else ("T" if v else "F")

    map_rows = []
    for model, pass_id, rep, cid, mappings, err in cells:
        if cid not in sampled or err:
            continue
        if rep_filter is not None and rep != rep_filter:
            continue
        for i, m in enumerate(mappings):
            vid = str(m.get("vector_id", "")).upper()
            v = vby.get(vid, {})
            conf = m.get("confidence", "")
            if min_conf is not None:
                try:
                    if float(conf) < min_conf:
                        continue
                except (TypeError, ValueError):
                    continue
            sf = m.get("span_faithful") or {}
            rationale = m.get("rationale", "")
            if m.get("critic_reason"):
                rationale = (rationale + " | critic: " + str(m["critic_reason"])).strip()
            map_rows.append({
                "row_id": f"m{model[:12]}_{pass_id}{rep}_{cid}_{vid}_{i}",
                "section": "mapping", "model": model, "pass": pass_id, "rep": rep,
                "control_id": cid, "vector_id": vid,
                "mapping_type": m.get("mapping_type", ""),
                "confidence": conf,
                "control_span": m.get("control_span", ""),
                "vector_span": m.get("vector_span", ""),
                "span_faithful": (f"ctrl={sf_label(sf.get('control'))} "
                                  f"vec={sf_label(sf.get('vector'))}") if sf else "",
                "score": m.get("score", ""),
                "rationale": rationale,
                "control_text": control_text(cby[cid]),
                "vector_text": v.get("name", "") + " | " + v.get("description", ""),
                "verdict": "", "error_type": "", "missing_control": "",
                "spurious_control": "", "note": "",
            })

    primary, secondary = consensus_primary_secondary(models, cells, vby)
    cov_rows = []
    for model in models:
        for vid, v in sorted(vby.items()):
            pri = sorted(c2 for (m2, c2) in primary if m2 == model and vid in primary[(m2, c2)])
            sec = sorted(c2 for (m2, c2) in secondary if m2 == model and vid in secondary[(m2, c2)]
                         and vid not in primary[(m2, c2)])
            cov_rows.append({
                "row_id": f"c{model[:12]}_{vid}",
                "section": "coverage", "model": model, "pass": "", "rep": "",
                "control_id": "primary=" + ";".join(pri) + " | secondary=" + ";".join(sec),
                "vector_id": vid, "mapping_type": "", "confidence": "",
                "control_span": "", "vector_span": "", "score": "",
                "rationale": f"oc_sum={sum(v.get('oc_scores') or [0]*5)} rapid_change={v.get('oc_rapid_change', False)}",
                "control_text": "", "vector_text": v.get("name", "") + " | " + v.get("description", ""),
                "span_faithful": "",
                "verdict": "", "error_type": "", "missing_control": "",
                "spurious_control": "", "note": "",
            })
    return sampled, map_rows, cov_rows


def write_worksheet(out_dir, run_id, seed, sampled, map_rows, cov_rows, vby, cby):
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"worksheet_{run_id}_seed{seed}")
    with open(base + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in map_rows + cov_rows:
            w.writerow(r)
    lines = [f"# Validity worksheet — run {run_id}, seed {seed}",
             f"Sampled controls (mapping-level, ALL their mappings): {', '.join(sampled)}",
             f"Mapping rows: {len(map_rows)} | Coverage rows: {len(cov_rows)} (all 38 vectors x model)",
             "Grading: fill the CSV columns (verdict, error_type, missing/spurious_control, note).",
             "Mapping verdicts: grounded | overreach | ungrounded.",
             "Coverage verdicts: correct | missing_control | spurious_control.",
             ""]
    cur = None
    for r in map_rows:
        if r["control_id"] != cur:
            cur = r["control_id"]
            lines += [f"## Control {cur}", "> " + control_text(cby[cur]).replace("\n", " "), ""]
        span = ""
        if r["control_span"] or r["vector_span"]:
            span = f" [spans: {r['control_span']!r} / {r['vector_span']!r}]"
        sf = f" [span_faithful: {r['span_faithful']}]" if r.get("span_faithful") else ""
        lines.append(f"- **{r['row_id']}** (pass {r['pass']}{r['rep']}, {r['model']}) -> "
                     f"{r['vector_id']} {r['mapping_type']} conf={r['confidence']}{span}{sf}")
        lines.append(f"  vector: {r['vector_text']}")
        lines.append(f"  rationale: {r['rationale']}")
        lines.append(f"  verdict: ____  error_type: ____  note: ____")
        lines.append("")
    lines.append("## Coverage sets (all vectors, per model)")
    for r in cov_rows:
        lines.append(f"- **{r['row_id']}** {r['vector_id']}: {r['control_id']}  ({r['rationale']})")
        lines.append(f"  vector: {r['vector_text']}")
        lines.append(f"  verdict: ____  missing: ____  spurious: ____  note: ____")
        lines.append("")
    with open(base + ".md", "w") as f:
        f.write("\n".join(lines))
    return base


def grade(out_dir, run_id, seed):
    base = os.path.join(out_dir, f"worksheet_{run_id}_seed{seed}")
    path = base + ".csv"
    if not os.path.exists(path):
        raise SystemExit(f"worksheet not found: {path} (run --sample first)")
    rows = list(csv.DictReader(open(path)))
    map_rows = [r for r in rows if r["section"] == "mapping"]
    cov_rows = [r for r in rows if r["section"] == "coverage"]
    ungraded = [r["row_id"] for r in rows if not (r.get("verdict") or "").strip()]

    def rate(n, d):
        return round(n / d, 4) if d else None

    summary = {"run_id": run_id, "seed": seed,
               "mapping_rows": len(map_rows), "coverage_rows": len(cov_rows),
               "ungraded_rows": ungraded}
    # mapping-level
    graded = [r for r in map_rows if (r.get("verdict") or "").strip() in VERDICTS]
    hi = [r for r in graded if str(r.get("confidence", "")).strip() not in ("", "None")
          and float(str(r.get("confidence")).strip()) >= HI_CONF]
    for label, pool in (("all", graded), ("high_confidence_ge_" + str(HI_CONF), hi)):
        n = len(pool)
        g = sum(1 for r in pool if r["verdict"] == "grounded")
        o = sum(1 for r in pool if r["verdict"] == "overreach")
        u = sum(1 for r in pool if r["verdict"] == "ungrounded")
        summary[f"mappings_{label}"] = {"n": n, "grounded": g, "overreach": o, "ungrounded": u,
                                        "grounded_rate": rate(g, n), "overreach_rate": rate(o, n),
                                        "false_positive_rate": rate(u, n)}
    # error taxonomy (ungrounded + overreach get error_type)
    et = defaultdict(int)
    for r in graded:
        if r["verdict"] in ("overreach", "ungrounded") and (r.get("error_type") or "").strip():
            et[r["error_type"].strip()] += 1
    summary["error_taxonomy"] = dict(sorted(et.items()))
    # per-pass breakdown (key question: does Pass B do better than A?)
    perpass = {}
    for p in ("A", "B", "C"):
        pool = [r for r in graded if r["pass"] == p]
        n = len(pool)
        u = sum(1 for r in pool if r["verdict"] == "ungrounded")
        o = sum(1 for r in pool if r["verdict"] == "overreach")
        perpass[p] = {"n": n, "ungrounded": u, "overreach": o,
                      "ungrounded_rate": rate(u, n), "overreach_rate": rate(o, n)}
    summary["per_pass"] = perpass
    # mechanical span-faithfulness over the FULL grid (precomputed by the
    # pipeline against the exact texts the model saw; independent of manual
    # grading — this is the citation/instruction-adherence metric)
    _, all_cells = load_cells(run_id)
    faith = {}
    for model, pass_id, rep, cid, mappings, err in all_cells:
        if err:
            continue
        d = faith.setdefault(f"{model}|{pass_id}",
                             {"rows": 0, "ctrl_T": 0, "ctrl_F": 0, "ctrl_na": 0,
                              "vec_T": 0, "vec_F": 0, "vec_na": 0})
        for m in mappings:
            sf = m.get("span_faithful")
            if not sf:
                continue
            d["rows"] += 1
            for side in ("ctrl", "vec"):
                val = sf.get("control" if side == "ctrl" else "vector")
                d["%s_na" % side if val is None else "%s_%s" % (side, "T" if val else "F")] += 1
    summary["span_faithfulness_full_grid"] = faith
    # coverage-level
    cgraded = [r for r in cov_rows if (r.get("verdict") or "").strip() in COV_VERDICTS]
    bymodel = {}
    for model in sorted(set(r["model"] for r in cov_rows)):
        pool = [r for r in cgraded if r["model"] == model]
        n = len(pool)
        c = sum(1 for r in pool if r["verdict"] == "correct")
        mc = sum(1 for r in pool if r["verdict"] == "missing_control")
        sp = sum(1 for r in pool if r["verdict"] == "spurious_control")
        bymodel[model] = {"n": n, "correct": c, "missing_control": mc, "spurious_control": sp,
                          "correct_rate": rate(c, n)}
    summary["coverage_by_model"] = bymodel
    out_path = os.path.join(out_dir, f"summary_{run_id}_seed{seed}.json")
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))
    print(f"\nwrote {out_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--grade", action="store_true")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-dir", default=os.path.join(HERE, "validity"))
    ap.add_argument("--rep", type=int, default=None,
                    help="--sample: only this 1-based rep per (model, pass)")
    ap.add_argument("--min-conf", type=float, default=None,
                    help="--sample: only mappings with confidence >= this")
    args = ap.parse_args()

    if args.grade:
        grade(args.out_dir, args.run_id, args.seed)
        return
    vectors, controls, vby, cby = load_sources()
    models, cells = load_cells(args.run_id)
    sampled, map_rows, cov_rows = build_sample(models, cells, vby, cby, args.seed,
                                               rep_filter=args.rep, min_conf=args.min_conf)
    base = write_worksheet(args.out_dir, args.run_id, args.seed, sampled, map_rows, cov_rows, vby, cby)
    print(f"sampled controls: {sampled}")
    print(f"mapping rows: {len(map_rows)}  coverage rows: {len(cov_rows)}")
    print(f"wrote {base}.csv and {base}.md")


if __name__ == "__main__":
    main()
