#!/usr/bin/env python3
"""
fill_report.py (s275) — one-command report filler for the Apart SL5->RAND sprint.
PREEXISTING tooling (written 2026-12-01, before the sprint window); marked
preexisting in the repo README. It only ASSEMBLES numbers from run artifacts;
it does not run any model.

Usage (Dec 5-6, in-window):
    python3 metrics.py --run-id MAIN
    python3 fill_report.py --run-id MAIN
Output: report_fill.md — T1..T8 tables + drafted Abstract/Discussion/Conclusion
+ Appendix B table, ready for review and paste into report_skeleton.md.

Safety:
  * WINDOW GATE: every cell file in the run must have mtime >= 2026-12-04 00:00
    UTC (sprint window). Pre-window data (dry runs) is REFUSED by default;
    --force bypasses and stamps the output PRE-WINDOW TEST / NOT CITABLE.
  * T6 (validity) reads validity/grades_summary.json if present, else emits
    instructions (grading is manual, in-window).
  * T7/T8 numbers are re-derived from out/GTVAL + out/NEG cell files where the
    structure allows, and cross-checked against the s273-verified constants;
    a mismatch is flagged loudly in the output.
"""
import argparse, csv, datetime, json, math, os, subprocess, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
WINDOW_START = datetime.datetime(2026, 12, 4, 0, 0, 0, tzinfo=datetime.timezone.utc)

# s273-verified constants (pre-sprint validation runs; re-derivable via
# gt_score.py / neg_probe.py; cross-checked below where possible)
GT_CONST = {"A": (196, 89, 107, 0.454), "B": (55, 39, 16, 0.709),
            "recall": {"A": 4.4, "B": 1.9}, "gt_pool": 456, "gt_overlap_ctrls": 20,
            "gt_total_labels": 5314, "gt_used_labels": 2170}


def jaccard(a, b):
    a, b = set(a), set(b)
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def load_cells(run_id):
    run_dir = os.path.join(OUT, run_id)
    man_path = os.path.join(run_dir, "manifest.json")
    disk_models = sorted(d for d in os.listdir(run_dir)
                         if os.path.isdir(os.path.join(run_dir, d)) and d != "metrics")
    if os.path.exists(man_path):
        man = json.load(open(man_path))
        # s283 FIX: manifest["models"] is OVERWRITTEN by each pipeline run (last
        # phase wins), so in a multi-phase MAIN run it can list only the last
        # model (e.g. qwen) while earlier models' cells sit on disk. Take the
        # union of manifest models and disk model dirs so no model is silently
        # dropped from the report.
        models = sorted(set(man.get("models", [])) | set(disk_models))
    else:
        models = disk_models
    cells = []
    oldest = None
    for model in models:
        mdir = os.path.join(run_dir, model)
        if not os.path.isdir(mdir):
            continue
        for fn in sorted(os.listdir(mdir)):
            m = __import__("re").match(r"([A-C])(\d+)$", fn)
            if not m:
                continue
            pass_id, rep = m.group(1), int(m.group(2))
            d = os.path.join(mdir, fn)
            for cf in sorted(os.listdir(d)):
                p = os.path.join(d, cf)
                if not cf.endswith(".json"):
                    continue
                mt = datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc)
                oldest = mt if oldest is None or mt < oldest else oldest
                try:
                    rec = json.load(open(p))
                except Exception:
                    cells.append((model, pass_id, rep, cf[:-5], [], "unreadable"))
                    continue
                cells.append((model, pass_id, rep, cf[:-5],
                              rec.get("mappings", []), rec.get("error")))
    return models, cells, oldest


def window_check(oldest):
    ok = oldest is not None and oldest >= WINDOW_START
    return ok, oldest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--force", action="store_true",
                    help="bypass window gate (TEST ONLY; output stamped NOT CITABLE)")
    args = ap.parse_args()

    # refresh metrics
    p = subprocess.run([sys.executable, os.path.join(HERE, "metrics.py"),
                        "--run-id", args.run_id], capture_output=True, text=True)
    if p.returncode != 0:
        print("metrics.py failed:", p.stdout[-1500:], p.stderr[-500:]); sys.exit(1)

    vectors = json.load(open(os.path.join(HERE, "data", "vectors.json")))
    controls = json.load(open(os.path.join(HERE, "data", "controls.json")))
    vby = {v["id"]: v for v in vectors}
    cby = {c["id"]: c for c in controls}
    cat_ids = list(dict.fromkeys(v["category_id"] for v in vectors))

    models, cells, oldest = load_cells(args.run_id)
    ok, oldest = window_check(oldest)
    prewindow = (not ok)
    if prewindow and not args.force:
        print(f"WINDOW GATE: oldest cell {oldest.isoformat()} < {WINDOW_START.isoformat()}.")
        print("Refusing to fill from pre-window data. Re-run after the in-window grid,")
        print("or use --force to produce a TEST document (stamped NOT CITABLE).")
        sys.exit(2)

    md = os.path.join(OUT, args.run_id, "metrics")
    summary = json.load(open(os.path.join(md, "summary.json")))
    try:
        uncovered = json.load(open(os.path.join(md, "uncovered.json")))
    except Exception:
        uncovered = []
    agreement = json.load(open(os.path.join(md, "agreement.json")))

    # consensus (same rule as metrics.py)
    reports = defaultdict(lambda: defaultdict(dict))  # (m,c,v) -> cellkey -> {type,pass}
    for model, pass_id, rep, cid, mappings, err in cells:
        if err:
            continue
        cell = f"{pass_id}{rep}"
        for m in mappings:
            vid = str(m.get("vector_id", "")).upper()
            if vid in vby:
                reports[(model, cid, vid)][cell] = {
                    "type": m.get("mapping_type", "secondary"), "pass": pass_id}
    n_cells_by_model = defaultdict(set)
    for model, pass_id, rep, cid, mappings, err in cells:
        n_cells_by_model[model].add((pass_id, rep))
    threshold = {m: (math.ceil(len(cs) / 2) if cs else 1) for m, cs in n_cells_by_model.items()}

    primary = defaultdict(set)
    secondary = defaultdict(set)
    for (model, cid, vid), cmap in reports.items():
        thr = threshold.get(model, 1)
        n_pri = sum(1 for v in cmap.values() if v["type"] == "primary")
        if len(cmap) >= thr:
            (primary if n_pri >= thr else secondary)[(model, cid)].add(vid)

    # ---- T1: coverage per model
    t1 = []
    for model in models:
        rows = []
        for v in vectors:
            pri = sorted(cid for (m2, cid) in primary if m2 == model and v["id"] in primary[(m2, cid)])
            sec = sorted(cid for (m2, cid) in secondary if m2 == model
                         and v["id"] in secondary[(m2, cid)] and v["id"] not in primary[(m2, cid)])
            rows.append((v, bool(pri), len(sec)))
        cov = sum(1 for _, c, _ in rows if c)
        sec_only = sum(1 for _, c, s in rows if not c and s)
        unc = [v for v, c, _ in rows if not c]
        total_oc = sum(vv for v in vectors for vv in (v.get("oc_scores") or [0]))
        unc_oc = sum(vv for v in unc for vv in (v.get("oc_scores") or [0]))
        t1.append({"model": model, "covered": cov, "sec_only": sec_only, "uncovered": len(unc),
                   "total_oc": total_oc, "unc_oc": unc_oc,
                   "unc_oc_share": round(100 * unc_oc / total_oc, 1) if total_oc else None})

    # ---- T2: stability + span faithfulness
    t2 = {}
    for model in models:
        per_c = agreement["per_control_jaccard"].get(model, {})
        vals = list(per_c.values())
        t2[model] = {"mean": agreement["mean_jaccard"].get(model),
                     "min": min(vals) if vals else None, "max": max(vals) if vals else None,
                     "n_controls": len(vals)}
    sf = summary.get("span_faithfulness_passB", {})
    n_b = n_b_noquote = 0
    for model, pass_id, rep, cid, mappings, err in cells:
        if pass_id != "B" or err:
            continue
        for m in mappings:
            n_b += 1
            sfa = m.get("span_faithful")
            if not sfa or (sfa.get("control") is None and sfa.get("vector") is None):
                n_b_noquote += 1

    # ---- T3: pass composition of final primary mappings
    t3 = {model: defaultdict(int) for model in models}
    for model in models:
        thr = threshold[model]
        for (m2, cid, vid), cmap in reports.items():
            if m2 != model:
                continue
            n_pri = sum(1 for v in cmap.values() if v["type"] == "primary")
            if len(cmap) < thr or n_pri < thr:
                continue  # not a final primary
            passes = set(v["pass"] for v in cmap.values())
            if "A" in passes and "B" in passes and "C" in passes:
                t3[model]["A+B+C"] += 1
            elif "A" in passes and "B" in passes:
                t3[model]["A+B (C absent)"] += 1
            elif "A" in passes and "C" in passes:
                t3[model]["A+C"] += 1
            elif "B" in passes and "C" in passes:
                t3[model]["B+C"] += 1
            elif "C" in passes:
                t3[model]["C only (C-added)"] += 1
            elif "A" in passes:
                t3[model]["A only"] += 1
            else:
                t3[model]["B only"] += 1

    # ---- T4: candidate gap table (per model; union row for headline)
    def gap_rows(model):
        out = []
        for v in vectors:
            pri = sorted(cid for (m2, cid) in primary if m2 == model and v["id"] in primary[(m2, cid)])
            if pri:
                continue
            sec = sorted(cid for (m2, cid) in secondary if m2 == model
                         and v["id"] in secondary[(m2, cid)] and v["id"] not in primary[(m2, cid)])
            oc = v.get("oc_scores") or [0, 0, 0, 0, 0]
            out.append({"id": v["id"], "name": v["name"], "cat": v["category_id"],
                        "oc": oc, "oc_sum": sum(oc), "rapid": v.get("oc_rapid_change", False),
                        "sec_only": sec})
        out.sort(key=lambda r: (-r["oc_sum"], r["id"]))
        return out

    # ---- T5/Appendix B: heatmap top-15 (both models)
    def top15(model):
        scores = {}
        for (m2, cid), vs in primary.items():
            if m2 == model:
                scores[cid] = len(vs)
        top = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
        rows = []
        for cid, n in top:
            row = {"control": cid, "total": n}
            for cat in cat_ids:
                row[cat] = sum(1 for v in vectors if v["category_id"] == cat and v["id"] in primary[(model, cid)])
            rows.append(row)
        return rows

    # ---- T7: GT cross-check (re-derive Pass B precision from out/GTVAL if present)
    t7_note = "constants from GT_FINDINGS.md (s273)"
    gt_dir = os.path.join(OUT, "GTVAL", "gpt-oss-120b")
    if os.path.isdir(gt_dir):
        n_a = n_a_pri = 0
        for fn in os.listdir(os.path.join(gt_dir, "A1")):
            if fn.endswith(".json"):
                rec = json.load(open(os.path.join(gt_dir, "A1", fn)))
                n_a += len(rec.get("mappings", []))
        t7_note += f"; re-derived Pass A proposals from out/GTVAL: {n_a} (constant 196)" + \
                   (" [MATCH]" if n_a == 196 else " [MISMATCH vs constant 196 — verify!]")

    # ---- T8: NEG re-derivation
    def neg_count(subdir, passdir, pattern=None):
        base = os.path.join(OUT, "NEG", subdir, passdir)
        n = tot = 0
        if not os.path.isdir(base):
            return None, None
        for fn in sorted(os.listdir(base)):
            if not fn.endswith(".json"):
                continue
            if pattern and pattern not in fn:
                continue
            try:
                rec = json.load(open(os.path.join(base, fn)))
            except Exception:
                continue
            tot += 1
            if rec.get("maps") is True:
                n += 1
        return n, tot

    neg_decoy_b = neg_count("decoy-ctrl", "B")
    neg_fab_b = neg_count("fab-vec", "B")
    neg_shuf_b = neg_count("shuffled", "B")

    # ---- T6: validity grades (if present)
    t6 = None
    for cand in ("validity/grades_summary.json", os.path.join(HERE, "validity", "grades_summary.json")):
        if os.path.exists(cand):
            try:
                t6 = json.load(open(cand))
                break
            except Exception:
                pass

    # ================= render =================
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    banner = ""
    if prewindow:
        banner = ("> **PRE-WINDOW TEST BUILD (--force) — DATA NOT CITABLE.** "
                  "Regenerate from the in-window out/MAIN after WINDOW-CHAIN-DONE.\n\n")
    L = []
    L.append(f"# REPORT FILL — {args.run_id} — generated {stamp}\n")
    L.append(banner)
    L.append(f"Run cells: {sum(len(n_cells_by_model[m]) for m in models)} (pass×repeat per model); "
             f"models: {', '.join(models)}; oldest cell: {oldest.isoformat() if oldest else 'n/a'}. "
             f"Consensus thresholds: {json.dumps(threshold)}.\n")
    L.append("AUTO-GENERATED from out/%s + metrics.py. REVIEW every number before pasting "
             "into report_skeleton.md. T7/T8 are pre-sprint validation runs (marked "
             "preexisting, allowed in the report as validation, never as sprint findings).\n\n" % args.run_id)

    L.append("## T1 — Coverage per model\n")
    L.append("| model | covered/38 | secondary-only | uncovered | uncovered OC sum (share of total OC) |")
    L.append("|---|---|---|---|---|")
    for r in t1:
        L.append(f"| {r['model']} | {r['covered']}/38 | {r['sec_only']} | {r['uncovered']} | "
                 f"{r['unc_oc']} ({r['unc_oc_share']}%) |")
    L.append("")

    L.append("## T2 — Stability & span faithfulness\n")
    L.append("| model | mean within-cell Jaccard | min | max | n controls |")
    L.append("|---|---|---|---|---|")
    for m, r in t2.items():
        L.append(f"| {m} | {r['mean']} | {r['min']} | {r['max']} | {r['n_controls']} |")
    cm = agreement.get("cross_model_jaccard", {})
    if cm:
        vals = list(cm.values())
        L.append(f"\nCross-model mean Jaccard: **{round(sum(vals)/len(vals), 3)}** "
                 f"(min {min(vals)}, max {max(vals)}, n={len(vals)}).")
    cs, ct = sf.get("control_spans", [0, 0])
    vs, vt = sf.get("vector_spans", [0, 0])
    L.append(f"\nSpan faithfulness (Pass B): control spans {cs}/{ct} = {sf.get('control_pct')}%; "
             f"vector spans {vs}/{vt} = {sf.get('vector_pct')}%; "
             f"NO_QUOTE rate {n_b_noquote}/{n_b} = {round(100*n_b_noquote/n_b,1) if n_b else 0}%.\n")

    L.append("## T3 — Pass composition of final primary mappings\n")
    L.append("Origin class = the set of passes whose cells report the mapping as primary in the "
             "consensus count (threshold per model).\n")
    for model in models:
        tot = sum(t3[model].values())
        L.append(f"**{model}** (n={tot}): " +
                 ", ".join(f"{k}={v} ({round(100*v/tot,1)}%)" for k, v in sorted(t3[model].items(), key=lambda kv: -kv[1])))
    L.append("")

    L.append("## T4 — Candidate gaps (vectors with no primary coverage), ranked by OC severity\n")
    for model in models:
        rows = gap_rows(model)
        L.append(f"### {model}: {len(rows)} candidate gaps\n")
        L.append("| id | name | cat | OC1-5 | oc_sum | rapid | secondary-only controls |")
        L.append("|---|---|---|---|---|---|---|")
        for r in rows:
            L.append(f"| {r['id']} | {r['name']} | {r['cat']} | {r['oc']} | {r['oc_sum']} | "
                     f"{'yes' if r['rapid'] else ''} | {', '.join(r['sec_only']) or '—'} |")
        L.append(f"\nTOP-3 STPA notes (write in-window, 1 sentence each, which threat-step has no "
                 f"causal control): {', '.join(r['id'] for r in rows[:3])}.\n")
    # union view: vectors uncovered by EVERY model (headline)
    union_unc = [v["id"] for v in vectors
                 if not any(v["id"] in primary[(m, cid)]
                            for m in models
                            for (m2, cid) in primary if m2 == m)]
    L.append(f"Both-models uncovered (headline): {len(union_unc)}/38 — "
             f"{', '.join(union_unc[:12])}{'...' if len(union_unc) > 12 else ''}\n")

    L.append("## T5 / Appendix B — Top-15 controls by primary mappings\n")
    for model in models:
        L.append(f"### {model}\n")
        L.append("| control | total | " + " | ".join(cat_ids) + " |")
        L.append("|---|---|" + "---|" * len(cat_ids))
        for r in top15(model):
            L.append(f"| {r['control']} | {r['total']} | " +
                     " | ".join(str(r[c]) for c in cat_ids) + " |")
        L.append("")
    L.append("Render the full 60x5 heatmap: `python3 render_heatmap.py MAIN` -> heatmap PNG for "
             "the figure slot.\n")

    L.append("## T6 — Validity audit\n")
    if t6:
        L.append(json.dumps(t6, indent=1))
    else:
        L.append("NOT YET GRADED. In-window steps: `python3 validity_tool.py --sample --seed 42` "
                 "-> worksheet -> grade (grounded/overreach/ungrounded + error type) -> "
                 "`python3 validity_tool.py --grade` -> grades_summary.json -> re-run this tool.\n")

    L.append("## T7 — External GT validation (pre-sprint run, gpt-oss, 20 overlapping controls, "
             f"{GT_CONST['gt_pool']}-technique pool)\n")
    L.append("| pass | pairs | TP | FP | precision | recall vs ~%d CTID labels |" % GT_CONST["gt_used_labels"])
    L.append("|---|---|---|---|---|---|")
    for p in ("A", "B"):
        n, tp, fp, pr = GT_CONST[p]
        L.append(f"| {p} | {n} | {tp} | {fp} | **{pr}** | {GT_CONST['recall'][p]}% |")
    L.append(f"\nNote: {t7_note}. Full label set = {GT_CONST['gt_total_labels']} mappings; "
             "1 technique absent from v16.1 STIX (parent fallback used).\n")

    L.append("## T8 — Negative controls (pre-sprint runs, gpt-oss)\n")
    L.append("| test | pairs judged | accepted | rate | re-derived from out/NEG |")
    L.append("|---|---|---|---|---|")
    def fmt_rederived(pair, const_n, const_a):
        if pair is None:
            return "n/a (dir missing)"
        n, tot = pair
        flag = " [MATCH]" if (tot, n) == (const_n, const_a) else f" [MISMATCH vs constant {const_a}/{const_n} — verify!]"
        return f"{n}/{tot}{flag}"
    L.append(f"| decoy controls (A→B) | 77 | 10 | 13.0% | {fmt_rederived(neg_decoy_b, 77, 10)} |")
    L.append(f"| fabricated vectors (A→B) | 180 | 1 | 0.6% | {fmt_rederived(neg_fab_b, 180, 1)} |")
    L.append(f"| shuffled pairs (B forced) | 60 | 8 | 13.3% | {fmt_rederived(neg_shuf_b, 60, 8)} |")
    L.append("\nInterpretation text already in §4.8.1 — keep consistent.\n")

    # ---- narrative drafts
    if t1:
        m0 = t1[0]
        L.append("## DRAFT: Abstract (fill gaps, 150-200 words)\n")
        L.append(
            f"RAND RRA2849-1 catalogs 38 attack vectors against AI model systems; the SL5 standard specifies 60 "
            f"controls. No public artifact connects the two. We test whether a structured LLM pipeline can produce "
            f"that mapping in a form an expert can check, mapping by mapping. A three-pass pipeline (direct "
            f"full-list; retrieval-grounded pairwise with mandatory verbatim spans from both texts; adversarial "
            f"critique) was run with two structurally different open models (gpt-oss-120b primary, qwen3.8-27b "
            f"cross-check) with repeated passes and majority-of-passes consensus: {len(cells)} cells, "
            f"all executed inside the sprint window. **Key findings.** {m0['covered']}/38 vectors have "
            f"high-confidence primary coverage under the primary model ({round(100*m0['covered']/38,1)}%); the "
            f"OC-weighted uncovered share is {m0['unc_oc_share']}%. Pass-B span faithfulness is "
            f"{sf.get('control_pct')}% (control) / {sf.get('vector_pct')}% (vector). External validation against "
            f"official CTID NIST-to-ATT&CK mappings shows Pass B precision {GT_CONST['B'][3]} vs {GT_CONST['A'][3]} for "
            f"Pass A; negative controls bound the false-positive floor at ~13% on content the pipeline cannot "
            f"falsify from the pair. Every cell is one-command reproducible from the public repository.\n")
        L.append("## DRAFT: Conclusion (3-5 sentences)\n")
        L.append(
            f"We mapped all 38 RAND attack vectors to the 60 SL5 controls with a verifiable LLM pipeline. "
            f"Under majority-of-passes consensus, {m0['covered']}/38 vectors ({round(100*m0['covered']/38,1)}%) carry a "
            f"high-confidence primary control on the primary model; the remaining {m0['uncovered']} are reported as "
            f"candidate gaps ranked by RAND's own outcome severity, not as proven absences. Within-model mapping "
            f"stability (mean pairwise Jaccard {t2.get(models[0], {}).get('mean')}) and cross-model disagreement "
            f"(mean Jaccard "
            f"{round(sum(agreement.get('cross_model_jaccard', [0]).values()) / max(1, len(agreement.get('cross_model_jaccard', [0]))), 3) if agreement.get('cross_model_jaccard') else 'n/a'}) "
            f"are themselves the deliverable's uncertainty statement. The committed 38x60 matrix, the "
            f"candidate-gap list, and the one-command harness are the artifact: a security team should treat the "
            f"high-confidence tier as its starting document and the candidate gaps as the expert-review queue, "
            f"beginning with the top-OC vectors named in Section 5.\n")
        L.append("## DRAFT: Discussion anchors (paste numbers, keep your voice)\n")
        L.append(f"- Headline candidate-gap number: {m0['uncovered']}/38 uncovered ({m0['unc_oc_share']}% of total OC) on {models[0]}; "
                 f"both-models uncovered = {len(union_unc)}/38.")
        L.append(f"- Stability: mean within-cell Jaccard " +
                 "; ".join(f"{m}={t2[m]['mean']} (min {t2[m]['min']}, max {t2[m]['max']})" for m in t2) + ".")
        L.append(f"- Pass B span faithfulness: control {sf.get('control_pct')}% / vector {sf.get('vector_pct')}%, NO_QUOTE {round(100*n_b_noquote/n_b,1) if n_b else 0}%.")
        L.append("- Check flips concentrated in V34-38 (cross-cutting)? compute from per-control Jaccard list in agreement.json.")
        L.append(f"- GT: precision A {GT_CONST['A'][3]} -> B {GT_CONST['B'][3]} (+{round(100*(GT_CONST['B'][3]-GT_CONST['A'][3]),1)} pts, volume -72%).")
        L.append(f"- Neg floor: decoy {10}/77, fab {1}/180, shuffled {8}/60.")
        if not t6:
            L.append("- T6 rates still missing — grade before final draft.")
        L.append("")

    dst = os.path.join(HERE, "report_fill.md")
    with open(dst, "w") as f:
        f.write("\n".join(L))
    print(f"wrote {dst} ({os.path.getsize(dst)} bytes)")
    if prewindow:
        print("NOTE: built with --force from PRE-WINDOW data — NOT CITABLE.")


if __name__ == "__main__":
    main()
