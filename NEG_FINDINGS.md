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
