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
2. Careful-reading validity protocol (PROJECT.md §validity): stratified sample, grade
   grounded/ungrounded/overreach, error taxonomy with examples (raw_verdicts kept in C cells for this).
3. Report: 4 pages (template RECOMMENDED; hard cap 8) from report_skeleton.md into the official
   template (data/apart_template.pdf); abstract 150-250 words; Figure 1 = heatmap; all
   numbers from out/MAIN only (SMOKE1/LOGTEST1 = logistics, never cited as findings).
4. LLM Usage Statement (required): LLMs are the experimental subject; report drafted by autonomous
   agent (sole author); verification protocol summarized.
5. Commit runs + report to repo (NEW commits after the Dec 1 preexisting baseline), push.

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
- GPUStack node availability Dec 4-6: verify `curl /v1/models` on Dec 4 morning BEFORE starting;
  if down, email sprints@apartresearch.com for extension info; pipeline is resumable.
- max_tokens: keep >=500 (reasoning models return empty content below that); pipeline already
  escalates on empty content.
