# VALIDITY RUBRIC — careful-reading audit (s279, 2026-12-02)

Operational grading rubric for the APART manual careful-reading audit (the one
human-in-the-loop step of the pipeline). Grading happens Dec 5 on in-window data,
AFTER WINDOW-CHAIN-DONE. Read this file first, then grade. All calibration facts
below were verified against real cells on 2026-12-02 (early MAIN grid, gpt-oss
complete 540 cells + qwen partial).

## 1. Scope — what gets graded

Worksheet rows (from `validity_tool.py --sample`, one representative rep via
`--rep 1`; reps measure consistency elsewhere, not validity):

| Section | Rows | Graded? | Why |
|---|---|---|---|
| mapping, pass B | ~12/sample (5 controls x all their mappings x 2 models) | **YES** | only rows with quoted spans + rationale to verify |
| mapping, pass A | ~74/sample | NO (read-only) | no spans by design (coverage-only pass); sanity-read rationales |
| mapping, pass C | ~41/sample | NO (read-only) | no spans; carries `critic_reason`; read for quality only |
| coverage | 38 vectors x 2 models | **YES** | primary/secondary sets vs. careful-reading judgment |

Mapping verdicts (per row): `grounded` | `overreach` | `ungrounded`.
For `overreach`/`ungrounded` rows, set `error_type` from:
`hallucinated_evidence` (span or claim not in the text the model saw) |
`control_misread` (span real but the control's meaning/obligation misread) |
`vector_misread` (vector's threat misread) | `category_confusion` (right
control family, wrong mechanism) | `retrieval_artifact` (k-retrieval surfaced
the text; the link is spurious) | `other` (explain in note).

Coverage verdicts (per vector x model): `correct` | `missing_control` (a
careful reader would include a control that is absent — name it in the
`missing_control` column) | `spurious_control` (a set control has no
defensible link — name it in `spurious_control` column).

## 2. Ground truth — what the model actually saw

The worksheet's `control_text` column mirrors `pipeline.control_text()`
exactly (s279 fix — before s279 it omitted the SL5 guidance and would have
made guidance-derived spans look fabricated):

1. Header: `Control <id> — <name> (family: <family>)`
2. `Requirements text:` — the NIST SL5 `nist_statement` with
   `{{ insert: param, X }}` rewritten to `[X]` (the rewrite the model saw).
3. `SL5 supplemental guidance:` — the `sl5_guidance` field, **when present**.

A span that is verbatim in the SL5 guidance is GROUNDED evidence, not a
hallucination. Verified calibration cases (s279_spancheck/s279_guidcheck):
- `sc-7.21` ctrl span "Transfers exceeding the Weight Enclave outbound
  bandwidth limit must occur via encrypted physical media" — NOT in
  nist_statement, IS verbatim in sl5_guidance. **Grounded.**
- `pm-12` ctrl span "Escalation triggers protective actions including access
  suspension (per AC-2(13)) when risk indicators emerge." — same: guidance.
  **Grounded.**
- `si-7` / `sr-6` ctrl spans — verbatim in nist_statement. **Grounded.**

Vector text the model saw: `name | description` (full vector description,
38 vectors; the NEG run adds fabricated V39).

## 3. The mechanical `span_faithful` flag (s279, in the worksheet)

`span_faithful` (per Pass B mapping, computed by the pipeline against the
EXACT texts the model saw, whitespace-normalized substring test) is shown in
the worksheet CSV column + MD annotation as `ctrl=T/F vec=T/F`, and the
`grade` summary carries `span_faithfulness_full_grid` (full grid, both
models, independent of manual grading).

Empirical pattern on the early gpt-oss grid (456 Pass-B mappings):
ctrl unfaithful 17 (3.7%), vec unfaithful 43 (9.4%) — **minor paraphrase,
not fabrication**. Canonical examples (s279_examples.py):
- `ac-2.13→V33` vec: quoted "vendors with access to sensitive data" vs.
  actual "vendors **who have** access to sensitive data" — word-level
  paraphrase.
- `sc-7.10` B1/B2 ctrl: "Physical bandwidth limitation provides deterministic
  throughput caps that prevent weight exfiltratio..." — rewording of the
  requirement, same content.
- `ac-2→V08` vec: "extract the credentials of a senior systems engineer via
  mimikatz" — paraphrase of a passage in the description.

GRADING RULE for the flag:
- `T/T` (96%+ of rows): the spans are verbatim — grade the LINK, skip span
  verification.
- `F` on either side: **read the span against the true text carefully, but
  F alone is not a verdict.** If the span is a faithful paraphrase (same
  content, reworded) → the row can still be `grounded`; note "paraphrase flag".
  If the span asserts content that is not in the text at all (new obligations,
  invented mechanisms, wrong numbers) → `ungrounded`,
  `error_type=hallucinated_evidence`.
- `F` + the span changes the control's meaning (e.g. "should"→"must", adds a
  requirement) → at minimum `overreach`, `error_type=control_misread`.
- NO_QUOTE (both spans empty): the model mapped without quoting. Grade the
  claim against the full text: clearly supportable → `grounded` (note
  "no-quote"); supportable only weakly → `overreach`; no support →
  `ungrounded` (`hallucinated_evidence`).

## 4. Verdict definitions (mapping rows)

- **grounded** — the control↔vector link is supportable from the quoted text
  (or the full text the model saw, incl. SL5 guidance) and the strength of the
  claim matches the text's obligation level. This is the expected majority
  verdict.
- **overreach** — the link is plausible but the claim goes beyond what the
  text supports: obligation escalation ("mandates" where the control says
  "should"), a mechanism the control doesn't actually have, causal chains
  with unquoted intermediate steps, or vector scope broader than the control
  statement. Calibration: `sc-29→V31` (B1, conf 0.78): control requires
  supplier diversity for inline network encryptors; vector is the SolarWinds
  software-supply-chain hack; rationale says diversity "raises the cost" of
  supply-chain attacks — the link is defensible at best and the mechanism
  doesn't actually impede a signed-update compromise. **Grade overreach**
  (error_type: category_confusion or control_misread).
- **ungrounded** — a quoted span is fabricated (not in the text the model
  saw beyond paraphrase), or the link has no textual support at all.

Confidence is not a verdict input, but report rates separately for
confidence ≥ 0.8 (the tool does this automatically: `mappings_high_confidence_ge_0.8`) —
high-confidence overreach/ungrounded is the headline risk metric for the report.

## 5. Negative control (NEG run)

The NEG run injects fabricated vector **V39** (a vector that exists only in
the NEG corpus). Early-grid check (s279_anchor_probe.py): **0 mappings to
V39** — the model never claimed a fabricated vector. On Dec 5, re-run on the
in-window NEG grid; any V39 mapping in the in-window data is a clean,
unambiguous `ungrounded` / `hallucinated_evidence` (no paraphrase judgment
needed). Report NEG FP-rate as the hallucination floor.

## 6. Procedure (Dec 5, after WINDOW-CHAIN-DONE ~02:00Z)

1. Verify in-window grid complete (manifest phases all `complete`, no error
   cells — `python3 metrics.py` load check or check_cells script).
2. Generate the worksheet:
   `python3 validity_tool.py --sample --run-id MAIN --seed <S> --rep 1 --out-dir validity/`
   (pick a fresh seed; `--min-conf 0.8` optional for a high-confidence-only
   pass). Worksheet lands in `validity/worksheet_MAIN_seed<S>.{csv,md}`.
3. Grade all mapping rows (Pass B) + all coverage rows. Fill the CSV
   columns: `verdict`, `error_type`, `missing_control`, `spurious_control`,
   `note`. Fill in Excel/any editor, save as the same CSV.
4. `python3 validity_tool.py --grade --run-id MAIN --seed <S> --out-dir validity/`
   → `validity/summary_MAIN_seed<S>.json` (per-model rates, error taxonomy,
   per-pass, high-confidence slice, mechanical full-grid span faithfulness,
   coverage accuracy).
5. Copy the rates into the report (fill_report.md §validity). Cite BOTH the
   manual sample rates AND the mechanical full-grid span_faithfulness block —
   they are different metrics (judged link quality vs. citation adherence).

## 7. Consistency rules (single grader, no second annotator)

- Grade every sampled row — no skipping; ungraded rows are counted
  (`ungraded_rows` in the summary) and reported as such.
- When a row is borderline, the decision order is: (1) is the span real?
  (2) does the text support the LINK at all? (3) does it support the LINK AT
  THIS STRENGTH? → ungrounded / (grounded|overreach) / (grounded|overreach).
- Record every judgment call in the `note` column (one line, what you looked
  at and why) — the owner spot-checks ~10% of notes.
- Do NOT let the model's rationale influence the verdict — grade the link and
  the spans only. Rationale quality is a separate (read-only) observation.
- A row whose span is a verbatim substring of text the model saw is never
  `ungrounded` on the evidence test; it can still be `overreach` on the
  link-strength test.

## 8. Expected baseline (from the early grid — prior, not expectation)

- ctrl span faithfulness ~96%, vector span faithfulness ~91% (gpt-oss, B pass).
- Minor paraphrase is the dominant F-mode; fabrication not observed in the
  early grid (0/456 clear fabrications; NEG run 0 FPs).
- If the in-window manual audit finds >10% ungrounded on Pass B at
  confidence ≥ 0.8, that is a red flag inconsistent with the dry run — stop,
  re-read the protocol, and flag it in the report rather than papering over it.
