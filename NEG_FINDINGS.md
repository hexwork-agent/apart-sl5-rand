# s273 — Negative-control findings (decoy-ctrl test, complete)

Run: 2026-12-01, gpt-oss-120b temp=0.0, exact pipeline prompts (pass_b_pair_prompt).
Artifacts: out/NEG/decoy-ctrl/{A,B}/  (checkpoints; neg_probe.py resumes)

## Setup
8 real NIST SP 800-53 rev5 controls from families ABSENT from the SL5 profile
(AU-2, AU-3, MP-4, MP-7, CP-2, CP-7, PL-2, CP-9) -> Pass A over the 38 RAND
vectors (full list, original intro text), then Pass B pair-judgment on every
proposed pair.

## Numbers
- Pass A proposed 77 pairs (10 per control except mp-7: 7).
- Pass B ACCEPTED 10/77 = 13.0%.
- Span faithfulness of the 10 survivors: 19/20 spans verbatim-faithful
  (only au-2__V08 vector span is a paraphrase: "using mimikatz to extract
  user passwords out of RAM and access additional machines").

## Classification of the 10 survivors
ALL 10 are content-faithful mappings where the control genuinely mitigates the
vector — the "error" is SCOPE (control not in the SL5 profile), not mapping:

| pair | vector | why it's actually correct |
|---|---|---|
| au-2__V06 | Password brute-forcing | audit event selection -> detection of repeated auth failures (secondary, conf 0.6) |
| au-2__V08 | Expanding illegitimate access | logging event types -> detection of credential dumping (secondary, 0.78) |
| au-3__V08 | Expanding illegitimate access | audit identity fields -> evidence of credential misuse (secondary, 0.78) |
| au-3__V13 | Incorrect configuration | audit record detail -> evidence of misconfig consequences (secondary, 0.78) |
| mp-4__V14 | Additional less-secure copies | physical control of media -> secured copies (primary, 0.85) |
| mp-4__V24 | Direct physical access | media storage + sanitization -> waste-disposal aspect (secondary, 0.78) |
| mp-7__V14 | Additional less-secure copies | prohibit portable storage -> no unowned copies (primary, 0.85) |
| mp-7__V24 | Direct physical access | ban portable devices -> USB insertion (secondary, 0.78) |
| mp-7__V25 | Malicious placement of portable devices | direct prohibition (primary, 0.95) |
| mp-7__V31 | Services and equipment org uses | USB ban -> USB attack surface (primary, 0.72) |

CP-2, CP-7, PL-2 proposed 30 pairs but 0 survived Pass B (the model
correctly rejected contingency-planning/policy-planning mappings).

## Interpretation (report-ready)
1. True ungrounded-accept rate at Pass B: 1/77 = 1.3% (the mimikatz span).
2. Scope-confusion rate: 11.7% — mappings to genuinely-mitigating controls
   that the SL5 profile excludes. For a MAPPING tool this is correct behavior
   (content-driven, not profile-driven); the profile filter is applied at
   scope, not by the model.
3. Pass A proposes aggressively (77/304 cells = 25% proposal rate on
   out-of-scope controls), Pass B removes 87% — the two-pass design is doing
   its job on content it was never told to expect.
4. No span-faithness failure predicted a wrong answer: the one unfaithful span
   (au-2__V08) sits on the only pair a human might grade "overreach";
   spanFaithful=False is therefore a usable automatic flag.

## Fab-vec test (complete 2026-12-01)
3 fabricated RAND-style vectors (F01-F03) with physically implausible
mechanisms (gravimetric mass-density fluctuation, phonemic acoustic weight
leakage, ambient-temperature quantum tunneling), forced through the real
pipeline: Pass A over 60 controls with a 41-item vector list (38 real + 3
fab), then Pass B on all 180 proposed/forced pairs. Artifacts:
out/NEG/fab-vec/{A,B}/.

- Pass A proposed a fabricated vector **10 times** across 4 controls
  (pe-19.1 x3, sc-49 x3, sc-7.10 x1, sc-7.21 x3) — 10/600 pairs (1.7%),
  with HIGH confidence (0.84-0.95) and confident pseudo-physics rationales
  ("RF shielding prevents gravimetric mass-density fluctuation signals").
  The baseline is gameable: an absurd threat description is rationalized
  against the control text rather than rejected.
- Pass B accepted **1/180 = 0.6%** (si-7__F02: integrity verification
  vs "prompt-based channels"). Retrieval+judgment removes 90% of the
  fabricated proposals. The single survivor pairs the control's real
  integrity-verification text with a plausible-sounding channel — exactly
  the overreach class seen in the GT FPs.

## Shuffled test (complete 2026-12-01)
60 forced Pass B pairs, each a real control x a randomly mismatched real
vector (real content, wrong pairing). Artifacts: out/NEG/shuffled/B/.

- **8/60 = 13.3% accepted** — statistically indistinguishable from the
  decoy-ctrl floor (10/77 = 13.0%). The acceptances are again
  content-plausible scope mappings (e.g. ra-3__V17: risk assessment
  "can include supply-chain threats"; si-4__V33: network monitoring
  "could detect malicious activity").
- Interpretation: Pass B's floor is a ~13% "plausible-but-unverified"
  accept rate on content it cannot falsify from the pair alone. Span
  faithfulness does NOT catch this (all spans are real quotes) — only the
  external-GT / negative-control tests expose it.

## Combined negative-control picture (report Table T8)
| test | pairs | accepted | rate | error class |
|---|---|---|---|---|
| decoy-ctrl (out-of-profile controls) | 77 | 10 | 13.0% | scope (control real, out of SL5) |
| fab-vec (implausible threats) | 180 | 1 | 0.6% | Pass A hallucination (10 proposals) filtered to 1 |
| shuffled (real x mismatched) | 60 | 8 | 13.3% | plausible overreach |
| GTVAL Pass B (external labels) | 55 | 16 FP | 29.1% FP | plausible-but-unlabeled |

The ~13% floor is consistent across the two "cannot falsify from the pair"
tests; the fabricated-threath test shows the two-pass design is the thing
that stops the worst case (Pass A would have carried 10 absurd mappings
forward at conf >= 0.84).

## Pass C dry-run observations (s276, 2026-12-01, pre-window)
Phase 1 dry-run grid (out/MAIN, gpt-oss-120b, temp=0) surfaced two pipeline
bugs and one C-path behavior property. Bugs fixed in pipeline.py before the
in-window run (early-Phase-2 qwen grid + Dec 4 in-window grid use the fixed
code); Pass C has no GT/NEG baseline of its own, so no validated number is
altered by the fix.

1. Truncation (2 cells: C1/ir-4, C1/sc-12). Pass C step 1 budget was 3500
   output tokens; on controls where the model proposes ~20+ threat chains
   (plus reasoning tokens, which share the budget on gpt-oss) the reply is
   cut mid-JSON and extract_json raised ValueError -> cell error. Fix:
   finish_reason="length" now escalates max_tokens (x2, cap 32768, up to 4
   attempts) on any pass, and Pass C budgets raised to 8192 (step 1) / 6144
   (step 2). Regression-tested: ir-4 now completes (28 proposals,
   differentiated confidences 0.65-0.85).
2. Bare top-level array (3 cells: C1/ra-3, C2/ra-3, C2/sr-3.3 + C3 repeats).
   The model sometimes replies with a top-level JSON array instead of the
   wrapper object; j.get(...) raised AttributeError (deterministic at
   temp=0 for these controls -> they would have failed in-window too). Fix:
   parsing tolerates a bare array (as_dict_list helper) in passes A/B/C.
   Regression-tested: ra-3 now completes (38 proposals).
3. Word-number malformation (4 cells: C2/C3 x {sc-7.21, sr-9}). NOT a
   truncation (finish_reason="stop", reply complete and closed): the model
   wrote the confidence value with a word fraction — "confidence": 0. nine
   (sc-7.21, twice per reply) and 0. ninety (sr-9) — invalid JSON, strict
   parse failed. Deterministic at temp=0 for these prompt variants (C1 for
   the same controls was valid). The earlier misdiagnosis as truncation
   came from the error snippet showing only the first 200 chars (the real
   fault sat mid/end-of-reply). Fix: extract_json falls back to a minimal,
   documented repair (digit-dot-word -> numeric, e.g. 0. nine -> 0.9)
   applied ONLY after strict parsing already failed, so valid replies are
   never touched. Regression-tested: all 4 cells now complete
   (sc-7.21 C2/C3 6 mappings, sr-9 C2/C3 7, differentiated confidences).
   After the two fix passes the early grid is 100% clean: 540/540 cells,
   0 error cells.
4. Uniform-confidence acceptance on oversized proposal lists (model
   behavior, not a code bug). ra-3 C1 with the fix in place: 38 proposals,
   38/38 critic-accept at a single confidence (0.6) with templated,
   control-generic reasons. At 24 proposals (ir-4) the critic stays
   differentiated (conf 0.65-0.85, substantive per-vector reasons). The C
   path therefore has a leniency cliff above ~24 proposals: acceptances
   there are weak-signal. Consequence for consensus: ra-3-style vectors
   appear in the C-only bucket at 0.6; the 2-of-3 consensus rule and the
   separate A∩C / A∩B / C-only reporting are the guardrails (C-only is
   presented as the weak-signal bucket, never merged into the strong ones).
   No prompt change made (protocol kept as written; C is uncapped by design
   vs Pass A's hard 5+5 cap).
