# RUNPLAN — Apart Track 2 sprint weekend (Dec 4-6) — s271, verified Dec 1

## Deadline
Sun Dec 6 11:59PM AoE = **Mon Dec 7 11:59Z**. Submit early (Dec 5-6). Resubmit = same title replaces.

## Run grid (final, capacity-verified)

| Model | Passes | Repeats | Controls | Cells | Calls (est) | Measured pace | Est duration |
|-------|--------|---------|----------|-------|-------------|---------------|--------------|
| gpt-oss-120b (primary) | A,B,C | 3 | 60 | 540 | A 180 + B 1440 + C 360 | A 9s, B 28s/cell(8 pairs), C 24s (LOGTEST1) | **~3.2h** |
| qwen3.8-27b (cross-check) | A,C | 1 | 60 | 120 | 120 | A ~130s, C ~600s (SMOKE1) | **~19h** |
| qwen3.8-27b | B | 1 | 10 contested (chosen after gpt-oss run, from gap/contested set) | 10 | 80 | B ~174s/cell | ~2.7h |

Total GPU time ~25h. Window ~72h. Margin for re-runs + report writing.
Sequential (no parallel model sharing — one GPUStack node, would thrash).
Order: gpt-oss full grid FIRST (results drive qwen B subset + report), then qwen A+C, then qwen B-10.

Commands (from scratch/s270_apart, endpoint/key via /opt/data/.env GPUSTACK_API_KEY):
    python3 pipeline.py --run-id MAIN --models gpt-oss-120b --passes A,B,C --repeats 3
    python3 pipeline.py --run-id MAIN --models qwen3.8-27b --passes A,C --repeats 1
    python3 pipeline.py --run-id MAIN --models qwen3.8-27b --passes B --repeats 1 --controls <10 ids>  # check --controls flag exists; else filter via temp list
    python3 metrics.py --run-id MAIN
    python3 render_heatmap.py MAIN

Resume-safety: pipeline skips completed cells, RETRIES error cells (s271 fix). If the node drops,
just re-run the same command. One `nohup ... &` per phase, tail logs.

## After runs
1. metrics.py -> coverage matrix, gap list (OC-weighted), Jaccard consistency, span-faithfulness %.
2. **fill_report.py --run-id MAIN (s275)** -> report_fill.md: T1-T8 tables + drafted
   Abstract/Discussion/Conclusion + Appendix B top-15, with T7/T8 numbers re-derived from
   out/GTVAL + out/NEG and cross-checked [MATCH] against the s273 constants. WINDOW GATE:
   refuses to run unless every cell mtime >= Dec 4 00:00Z (--force = test only, output
   stamped NOT CITABLE). Review every number before pasting into report_skeleton.md.
3. Careful-reading validity protocol (PROJECT.md §validity): stratified sample, grade
   grounded/ungrounded/overreach, error taxonomy with examples (raw_verdicts kept in C cells for this).
4. Report: 4 pages (template RECOMMENDED; hard cap 8) from report_skeleton.md into the official
   template (data/apart_template.pdf); abstract 150-250 words; Figure 1 = heatmap; all
   numbers from out/MAIN only (SMOKE1/LOGTEST1/MAIN_pre_window = logistics, never cited as findings).
5. LLM Usage Statement (required): LLMs are the experimental subject; report drafted by autonomous
   agent (sole author); verification protocol summarized.
6. Commit runs + report to repo (NEW commits after the Dec 1 preexisting baseline), push.

## Submission form (fields verified Dec 1 on sprint page)
Required: Project title | Project summary (short abstract) | PDF report (<=25 MB, FINAL) |
  Interested in publishing? (Yes/No) | Tracks (check Track 2: Threat Modelling) | Team name |
  Location | Team member 1 name + email.
Optional: Presentation recording | Project code (GitHub URL) | Slides | Project image (heatmap PNG) |
  Additional material.
Notes: draft persists between sessions; confirmation email arrives with title + PDF — VERIFY it;
  resubmit = same title replaces.

## Known risks
- qwen throughput: if C cells drift slower (reasoning length), drop qwen C to a 30-control subset —
  cross-model agreement on A (coverage) is the core metric; C cross-check is secondary.
- GPUStack node availability Dec 4-6: check with `python3 s283_nodeprobe.py`
  (s283: `curl /v1/models` 401s on this node even when HEALTHY — client-level
  rejection, verified while the pipeline runs; the probe uses the pipeline's
  own client/call class and is what node_ok() in the window chain uses). If
  down, email sprints@apartresearch.com for extension info; pipeline is resumable.
- max_tokens: keep >=500 (reasoning models return empty content below that); pipeline already escalates on empty content.

## s274 (2026-12-01): IN-WINDOW RE-RUN (supersedes the early-launch plan)

Prior-work rule re-verified verbatim on the live Guidelines tab: "Only the weekend's work
is judged, and you have to clearly state what the previous work is. Every submission is
screened for it. Mark any code you wrote before the sprint as preexisting in the README
and the report." => the Dec 1-3 early MAIN chain (launched s273) is a PREEXISTING full-grid
dry run (role of SMOKE1/LOGTEST1): its outputs are archived to out/MAIN_pre_window_* and
NEVER cited. The judged grid re-runs in-window:

- s274_window_chain.sh (daemon, persist_on_release; log s274_window_chain.log):
  holds until Dec 4 00:10Z -> waits for pre-window chain fully done (marker + no live
  pipeline procs) -> mv out/MAIN out/MAIN_pre_window_<date> -> then per phase: node
  health-wait (s283_nodeprobe.py, 30m retry; s283: NOT curl — see Known risks) + up to 3 resume-safe attempts:
  - P1: pipeline.py --run-id MAIN --models gpt-oss-120b --passes A,B,C --repeats 3 (tmo 24h) [s283: node health-wait now via s283_nodeprobe.py, not curl]
  - select: python3 s274_contested.py (IN-WINDOW selection from in-window P1)
  - P2: pipeline.py --run-id MAIN --models qwen3.8-27b --passes A,C --repeats 1 (tmo 48h)
  - P3: pipeline.py --run-id MAIN --models qwen3.8-27b --passes B --repeats 1 --controls <10> (tmo 24h)
  -> WINDOW-CHAIN-DONE. Est done ~Dec 5 02:00Z; ~58h remain for metrics/validity/report/submit.
- Early chain (main_chain.sh, still running Dec 1-3) + s274_phase3.sh waiter (early P3)
  run on to completion as the dry run — full validation of all 60 controls, both models,
  all 3 passes, and the B-subset mechanism before the window. If the dry run exposes
  pipeline bugs, fix them before Dec 4 00:10Z.
- Report/form wording (SUBMISSION_FORM.md LLM statement, report_skeleton §4.5): all CITED
  outputs in-window; pre-sprint runs marked preexisting. Skeleton title = form title.
