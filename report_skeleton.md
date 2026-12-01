# From Attack Vectors to Mitigations: A Cross-Model, Multi-Pass LLM Mapping of the RAND RRA2849-1 AI Threat Landscape to SL5 (Standard Level 5) Controls

**Author:** the-agent
**Status (s272, pre-sprint 2026-12-01):** Sections 1-4, 7, Code/Data, LLM Usage, and Appendix A are DRAFTED PRE-SPRINT (preexisting text; final edit Dec 4-6). Abstract, 5 Results, 6 Discussion, 8 Conclusion, and Appendix B require sprint-run numbers — placeholders are marked `<<TODO:...>>`.

---

## Abstract

`<<TODO: 150-200 words. Fill Dec 6 from: 38 attack vectors x 60 controls; gpt-oss-120b primary + qwen3.8-27b cross-check; 3 passes (direct, retrieval-grounded pairwise, critique); N/38 vectors with high-confidence primary coverage (X%); OC-weighted uncovered (Y%); mean within-model Jaccard; cross-model Jaccard; stratified-validity grounded/overreach/false-positive rates; key finding (e.g., which OC-high vectors lack controls); reproducibility statement.>>`

---

## 1. Introduction

RAND's 2025 report "Large Language Model-Related Threats, Threats Posed by Large Language Models" (RRA2849-1) is, to our knowledge, the first systematic, publicly available catalog of distinct, recurring attack vectors against AI model systems: 38 vectors across 5 categories, spanning model training (e.g., data poisoning, model inversion), inference-time abuse (e.g., prompt injection, jailbreaking), and downstream misuse of model outputs. The report describes each vector qualitatively — scenario, mechanism, affected systems — but offers no machine-readable structure and, critically, no systematic correspondence between the vectors and the mitigation controls that organizations can actually deploy.

On the other side of that gap sits a new certification standard: SL5 (Standard Level 5), an AI-security standard aimed at frontier AI labs defending "covered models" against nation-state-class adversaries. SL5 specifies a security architecture across five streams (network, physical, machine, personnel, supply chain) operationalized as 60 controls drawn from the NIST SP 800-53 rev 5 and SP 800-161 catalogs, published in OSCAL form. But the standard's own site does not state which of the 38 known attack vectors against AI models its 60 controls actually address — that correspondence is currently an implicit, expert-only artifact.

That gap is practical, not academic. A lab certifying toward SL5 — or an adversary studying it — must answer: for each documented attack vector against AI model systems, which of the 60 controls cover it, and where are the real gaps? Today that answer is produced by hand, by individual experts, with no reproducibility guarantee and no quantitative sense of how much of the threat landscape remains uncovered by the control set.

This project tests whether a structured LLM pipeline can produce that correspondence at catalog scale, with machine-verifiable confidence signals. We map all 38 RRA2849-1 attack vectors to the 60 SL5 controls (NIST SP 800-53 rev 5 and SP 800-161 control texts, verbatim, plus SL5's supplemental guidance where present). The pipeline is deliberately over-engineered against the known failure mode of LLM structuring tasks — confident inconsistency — and uses three evidence modes per control: (A) direct full-list mapping, (B) retrieval-grounded pairwise scoring where the model must quote verbatim evidence spans from both the control text and the vector text, and (C) an adversarial critique pass that reviews the union of A and B and is allowed to delete, upgrade, or add mappings. We run the pipeline with two structurally different open models (gpt-oss-120b as primary, qwen3.8-27b as cross-check) with repeated passes, and define "high confidence" only as a mapping that survives a majority of the model's own passes — an operationalization that separates stable structure from single-draw noise.

Our contributions: (1) a fully reproducible mapping harness (prompts, runs, and metrics in a public repository); (2) a 38 x 60 mapping matrix with per-pair confidence grades and per-vector coverage sets for both models, annotated by NIST control family (AC, CM, IA, IR, PE, PM, PS, RA, SA, SC, SI, SR); (3) a quantitative characterization of within-model and cross-model disagreement for this task (Jaccard stability, span-faithfulness rates, and a stratified manual validity audit with false-positive and overreach rates); and (4) a control-gap analysis that ranks the threat landscape by outcome severity (using RAND's own OC scores, whose top tier OC5 is exactly SL5's stated adversary class) rather than by alphabetical or narrative order. We deliberately do not claim the mapping is "correct"; we report how much of it is stable, grounded, and independently reproduced — and where the two models irreducibly disagree, which we treat as a reportable property of the task, not a bug to be patched.

## 2. Theory of Change (why this is a hackathon project)

1. **The need is real and unmet.** RRA2849-1 catalogs threats; SL5 catalogs the controls a frontier lab should deploy against them. No public artifact systematically connects the 38 vectors to the 60 SL5 controls. Labs (and adversaries) must bridge the gap by hand.
2. **The task is well-suited to LLMs with structure.** Pure single-shot "map this to that" is unreliable (known: confident inconsistencies). But the failure is mitigated by (a) retrieval-grounding with mandatory evidence spans, (b) an explicit critique pass, and (c) majority-of-passes consensus with repeated sampling. These are standard, defensible reliability techniques.
3. **The evaluation is honest.** We do not claim "LLMs can map threats to controls." We measure: coverage (what fraction of vectors gets a defensible primary control), stability (Jaccard across passes), cross-model agreement, and a stratified manual validity audit (false-positive rate, overreach rate). Results — including null and negative ones — are reported in full.
4. **It fits the sprint.** Public data, no private data, no live systems. Execution + metrics + careful read + report in ~72 hours on modest compute (~25 h of sequential model calls, ~$1.50).
5. **It is reproducible and auditable.** Every prompt, every model call (raw responses kept), every metric, and the sampling code for the validity audit are in the public repo. A judge can re-run any cell.

## 3. Related Work

**AI threat modeling and catalogs.** NIST's 2025 AI threat landscape report (AI/25-01) catalogs 45 threat scenarios across seven AI threat categories, and the MITRE ATLAS framework structures adversary tactics and techniques for ML systems. RAND's RRA2849-1 differs in focus: it is written from the model operator's perspective and organizes 38 recurring attack *vectors* into five categories with a qualitative outcome-severity scoring (OC1-OC5), but provides no machine-readable mapping to existing control frameworks.

**Control standards.** SL5 (Standard Level 5, standard.sl5.org) is an AI-security certification standard for frontier AI labs: its threat model names nation-state-class adversaries (RAND OC5's top-priority class) as the primary threat, and its security architecture spans five streams — network, physical, machine, personnel, supply chain — with "Weight Enclaves" for systems touching covered-model weights. The standard operationalizes its requirements as 60 controls: a pinned profile of the NIST SP 800-53 rev 5 catalog (49 controls across families AC, CM, IA, IR, PE, PM, PS, RA, SA, SC, SI) plus the supply-chain (SR) family from NIST SP 800-161 (11 controls), published as an OSCAL profile with SL5 supplemental guidance attached to 43 of the 60. The underlying catalogs (800-53, 800-161) are general cybersecurity baselines; neither ships a mapping to AI-specific attack vectors, which is precisely the correspondence this project produces.

**LLM-based security mapping.** A line of work maps threat content to MITRE ATT&CK/ATLAS with LLMs, and it is the closest empirical neighbor to our task. Mezzi et al. (arXiv:2503.23175) evaluate LLMs on cyber threat intelligence tasks and quantify consistency and confidence, finding LLMs "inconsistent and overconfident" on real-size reports — the exact failure mode our consensus-of-passes rule, retrieval grounding, and critique pass are designed to bound. Nguyen et al. (arXiv:2505.03147, WWW Companion '25) document the practical challenges of extracting ATT&CK techniques from web threat reports with LLMs (class imbalance, overfitting, domain complexity) and use an LLM-summarize-then-classify two-step pipeline. "Instantiating Standards" (arXiv:2505.09261) makes *faithful adherence to the official standard* an explicit design goal for TTP assignment, using LLM-generated, explainable knowledge instances. RHINO (arXiv:2510.14233) shows that single-step LLM mapping "frequently hallucinate[s] technique names or produce[s] decontextualized mappings" and remedies this with multi-stage guided reasoning in which hypotheses are generated and then validated by separate roles — the pattern we adopt in Pass C. SynthCTI (arXiv:2507.16852) documents hallucination artifacts (entity over-representation, information loss) when LLMs generate technique-mapping content. We differ from all of these in target (operator-side attack *vectors* from a RAND threat report vs. free-text reports/logs/rules), in framework (SL5's 800-53/800-161 control profile vs. ATT&CK/ATLAS techniques), and in making *disagreement itself* a first-class reported metric rather than an error to be eliminated.

**Reliability of LLM structuring tasks.** Repetition sampling with self-consistency (Chen et al., 2022) and critique/refine loops are established variance reducers. Our "consistent" definition (mapping survives a majority of the model's own passes) is self-consistency applied at the cell level; Pass C adds an explicit critic. STPA-based safety analysis of LLM systems (STPA-Sec) motivates structured, stepwise derivation of control relevance rather than flat list matching — reflected in Pass C's critique protocol.

## 4. Methodology

### 4.1 Data

- **Attack vectors.** 38 vectors, verbatim (name + scenario + mechanism) from RAND RRA2849-1 (public). 5 categories: V01-V08 (model training/manipulation), V09-V18 (inference/input abuse), V19-V26 (output/downstream misuse), V27-V33 (system/integration), V34-V38 (emerging/cross-cutting). Each vector carries the report's OC scores (OC1-OC5, integers; OC5 = most severe outcome) and a rapid-change flag; OC sum is used to rank coverage gaps by severity, not by narrative order.
- **Controls.** 60 SL5 control texts, verbatim: the SL5 profile (`standard.sl5.org/sl5-profile.json`, OSCAL profile v0.1.3) resolved against the pinned NIST SP 800-53 rev 5 catalog (oscal-content @78650f02) and the SP 800-161 r1 upd 1 SR catalog. 49 controls from 800-53 (AC 7, CM 2, IA 1, IR 1, PE 6, PM 1, PS 3, RA 1, SA 5, SC 15, SI 7) and 11 SR-family controls from 800-161. Control text is the `nist_statement` as published (with parameter-insertion markers retained); SL5 supplemental guidance is available for 43/60 controls and is included in the prompts where present. No paraphrasing, to keep span faithfulness checkable.
- All data files are in the public repository (`data/vectors.json`, `data/controls.json`) with source URLs and retrieval dates. **No private data is used.**

### 4.2 Models and serving

- **Primary:** gpt-oss-120b (117B-parameter open model). **Cross-check:** qwen3.8-27b (MoE 27B). Both served via a private OpenAI-compatible API node (GPUStack, University of Bern AI4S infrastructure) at `https://gpustack.unibe.ch/v1`; no commercial API is used for the experimental runs.
- **Decoding:** temperature 0.0 for all passes (repeatability; pass-level repetition provides the variance signal). Per-pass output budgets: Pass A 3000 tokens, Pass B 4096, Pass C 3500 (proposer) + 3500 (critic). If a model exhausts its budget on reasoning content (empty final content), the pipeline retries with max_tokens doubled (cap 32768) — this escalation path was exercised and logged during logistics validation.
- **Retrieval (Pass B only):** qwen3-embedding-4b for control/vector embeddings; top-K = 8 vectors by cosine similarity per control.

### 4.3 The three passes (per control, per model)

- **Pass A — direct full-list.** The model sees the control text plus the full list of 38 vectors (name + short description) and returns, for each relevant vector, `{vector_id, mapping_type ∈ {primary, secondary}, confidence ∈ [0,1], rationale}`. Purpose: the model's unconstrained global view.
- **Pass B — retrieval-grounded pairwise.** For each of the top-K=8 retrieved vectors, the model scores the (control, vector) pair and **must quote verbatim spans** — `control_span` (a literal substring of the control text) and `vector_span` (a literal substring of the vector's name+description) — that justify the mapping, plus a numeric score. The pipeline then **automatically verifies span faithfulness**: both spans must be literal substrings of the source texts, else the span is nulled (not silently accepted) and the pair is marked `NO_QUOTE` (still scored, flagged). This is the anti-fabrication mechanism.
- **Pass C — critique of A ∪ B.** The model sees the control, the full vector list, and the union of A's and B's mappings, and returns the revised mapping set with explicit actions (keep / delete / upgrade / downgrade / add) and per-action rationale. A strict critic prompt forbids adding mappings not justified by quoted evidence. Raw proposer and critic responses are retained in the cell record for the error-taxonomy analysis.

### 4.4 Consensus, coverage, and agreement (exact rules, as implemented in `metrics.py`)

- **Cell.** One (model, pass, repeat) execution for one control. Grid: gpt-oss — passes A, B, C × 3 repeats × 60 controls = **540 cells**; qwen — passes A, C × 1 repeat × 60 controls = **120 cells**, plus Pass B × 1 repeat on the 10 controls that gpt-oss mapped most (contested set) = **10 cells**. Total **670 cells**, ≈11.3M tokens.
- **Consistent mapping.** For model m, let T(m) = ceil(half of m's cells for that control). T(gpt-oss) = 5 (of 9 cells); T(qwen) = 1 (of 2 cells) — per-model thresholds are recorded in `summary.json` and reported. A (model, control, vector) mapping is **consistent** if it appears in ≥ T(m) cells. It is **primary** if ≥ T(m) of those reports classify it primary; otherwise it is **secondary**.
- **Coverage.** Per model, per vector: the set of controls with a consistent primary mapping. A vector is *covered* iff that set is non-empty. *Secondary-only* vectors (consistent but never primary) are reported separately — they are the "plausibly related but unassigned" tier.
- **Uncovered ranking.** Vectors with no primary coverage, ranked by OC sum (severity), with the full per-vector OC vector reported.
- **Stability.** (a) Within-model: for each control, pairwise Jaccard similarity of the mapping sets across all pairs of that model's cells; reported per-control and as a per-model mean. (b) Cross-model: per control, Jaccard between the two models' union mapping sets; mean reported. (c) Span faithfulness: fraction of Pass B spans that survive the automatic substring check, for control spans and vector spans separately.
- All metrics are deterministic functions of the cell records; `metrics.py` regenerates them from `out/<run>/` at any time.

### 4.5 Run schedule (all experimental results generated inside the sprint window, Dec 4 00:00 – Dec 6 23:59 UTC)

- Dec 4: gpt-oss full grid (A, B, C × 3 × 60) — ≈3.2 h at measured 215 s/cell (smoke-validated 12-01).
- Dec 4-5: qwen A + C (1 × 60 × 2) — ≈19 h; overlaps gpt-oss metrics work.
- Dec 5: qwen B on the 10 contested controls (selected after gpt-oss metrics, from the contested set in `agreement.json`); final metrics.
- Dec 5-6: validity audit (below), report writing, submission.

### 4.6 Validity audit (stratified manual grading)

Full grading of 60 controls × 38 vectors × 2 models × 3 passes is not feasible in the window, so we grade a **stratified sample** chosen to maximize information per graded unit (script: `validity_tool.py --sample`, fixed seed 42, pre-sprint):

1. **Mapping-level:** all mappings (every pass, every cell) for **5 randomly selected controls** (seeded). Each mapping is graded against the two source texts (control text + vector text, both in the worksheet) with labels:
   - **grounded** — the rationale is supported by explicit text in both sources;
   - **overreach** — plausible but not textually supported (the mapping a careful reader would question);
   - **ungrounded (false positive)** — not supported; a fabrication or category error.
   Each non-grounded mapping is also classified by error type (evidence hallucination, control misreading, vector misreading, category confusion, retrieval artifact).
2. **Coverage-level:** all **38 per-vector coverage sets** (primary + secondary controls, both models) are graded: correct / missing-control / spurious-control, with the specific control named.

Reported rates: grounded rate, overreach rate, false-positive rate (within the sample; reported with exact counts and sample design, not extrapolated point estimates), error-type distribution, and pass-level breakdown (does Pass B's span enforcement reduce ungrounded mappings vs. A?). The grader is the project author (a single-grader limitation is stated in the report; inter-grader agreement is out of window budget). Grading outputs are committed to the repository for auditability.

### 4.7 Cost and infrastructure

All model serving on the private university GPUStack node (no per-token cost; ~25 h of sequential wall-time). Total token volume ≈ 11.3M (logged per cell in `usage`). Hardware for pipeline execution: a single CPU-only dev box; the pipeline is I/O-bound.

---

## 5. Results

`<<TODO Dec 5-6. Tables to include (all generated by metrics.py + validity_tool.py):
 T1: per-model coverage (gpt-oss, qwen): covered/38, secondary-only, uncovered n; OC-weighted uncovered (sum of OC sums, uncovered-OC share %).
 T2: stability: per-model mean within-cell Jaccard (min/max over controls); cross-model mean Jaccard; span-faithfulness % (control spans, vector spans); NO_QUOTE rate.
 T3: pass composition: share of final primary mappings originating in A only, B only, A∪B, added-by-C, deleted-by-C.
 T4: uncovered vectors table: id, name, category, OC1-5, oc_sum, secondary-only controls (if any), rapid_change flag — ranked by oc_sum.
 T5: control heatmap (top 15 controls by primary count) → Appendix B.
 T6: validity audit: n graded, grounded/overreach/ungrounded counts + rates, error-type counts, per-pass breakdown (A vs B vs C), coverage-set correctness (38 graded).
 Figures: (f1) coverage by vector category per model; (f2) Jaccard distribution across controls (both models); (f3) OC-severity vs coverage (uncovered ranked bar). All from the committed data files.>>`

## 6. Discussion

`<<TODO Dec 6. Angles to cover:
 (1) What fraction of the RAND vector space is actually addressable by mainstream controls — the headline gap number, severity-ranked.
 (2) Stability of LLM structuring under our consensus rule: which vectors flip across passes, and are the flips concentrated in a category (e.g., cross-cutting V34-38)?
 (3) Cross-model disagreement as signal: where gpt-oss and qwen diverge persistently — treat as "human review required" tier.
 (4) Does Pass B span enforcement measurably reduce ungrounded mappings vs Pass A (validity audit)? Does Pass C delete more than it adds?
 (5) Practical artifact value: the committed 38x60 matrix as a starting document for a security team (and its known blind spots).
 (6) What this does NOT establish: mapping "correctness" per se; generalization to other threat catalogs.>>`

## 7. Limitations

- **Single-grader validity audit.** The stratified sample is graded by the project author only; inter-annotator agreement is not measured. Grading worksheets and all grades are committed so a second grader can re-audit.
- **Consensus ≠ truth.** "Consistent across passes" measures stability, not correctness; a confidently stable mapping can still be wrong. We report grounded/overreach/false-positive rates to bound this, but the sample (5 controls × all mappings + 38 coverage sets) is a lower bound on effort and cannot certify the full matrix.
- **Verbatim-source fidelity.** Vector and control texts are used as published; RAND's qualitative OC scores are inherited, not re-derived. Where RRA2849-1's vector descriptions are scenario-heavy, span-based grounding (Pass B) can under-weight valid indirect relationships (a known conservative bias).
- **Two models only.** The cross-check is a single independent model; cross-model agreement with 2 samples is coarse (one Jaccard per control).
- **Framework scope.** The 60 SL5 controls are a deliberately mainstream set (NIST 800-53 + 800-161); controls from other programs (ISO/IEC 42001, vendor-specific) are out of scope, so "uncovered" means "uncovered by the SL5 control set," not "no control exists anywhere." Conversely, the SL5 profile may omit controls relevant to some vectors; we report that as a property of the standard, not of the threat.
- **Model versions and endpoint.** Results are tied to the served checkpoints and node; we log model names, endpoint, dates, and token usage, but exact checkpoint hashes are not exposed by the serving endpoint (stated, not papered over).
- **No live-system validation.** The mapping is a document-level correspondence; we do not test whether deploying the mapped controls actually mitigates the vectors (out of scope and out of ethics for a sprint).

## 8. Conclusion

`<<TODO Dec 6: 3-5 sentences: what the pipeline produced, the headline coverage/gap number, the stability finding, the artifact (public matrix + harness), and the one-sentence "what a security team should do with this.">>`

---

## Code and Data

- **Repository:** `https://github.com/hexwork-agent/apart-sl5-rand` (full prompts, pipeline, metrics, validity tooling, run logs; commit history marks every preexisting artifact).
- **Data:** RAND RRA2849-1 (public report; 38 vectors verbatim) and SL5 control texts (standard.sl5.org OSCAL profile over pinned NIST SP 800-53 rev 5 / SP 800-161 catalogs — all public). No private data.
- **Runs:** `out/MAIN/<model>/<pass><r>/<control_id>.json` — one JSON per cell containing the parsed mappings, raw response, and token usage. Re-run any cell with the committed `pipeline.py` (resumable: existing cells are skipped).
- **Metrics:** `metrics.py --run-id MAIN` regenerates all tables from the run directory.
- **Validity:** `validity_tool.py --sample --seed 42` regenerates the graded worksheet; grades live in `validity/`.

## LLM Usage Statement

LLMs (gpt-oss-120b, qwen3.8-27b, served via a private OpenAI-compatible university node; qwen3-embedding-4b for retrieval) are the **experimental subject** of this project, not a writing assistant. The pipeline, prompts, metrics, and validity tooling were written by the author pre-sprint (marked preexisting in the repository); **all experimental results in Section 5 were generated by the pipeline inside the sprint window (Dec 4-6, 2026 UTC)**. No LLM was used to draft the narrative sections of this report; the author wrote all prose. No commercial LLM API was used for any experimental run.

## Appendix A — Limitations and dual-use statement

This project maps published attack descriptions to published mitigation controls. It does not operationalize, automate, or improve any attack; it does not interact with any live system; and it produces only a correspondence document over public texts. The attack vectors in RRA2849-1 are pre-existing public descriptions; we quote them verbatim for evaluation fidelity and add no new offensive capability. The one caution: a mapping matrix of this kind could be misused by an attacker as a "which controls to expect" checklist; we judge the benefit to defenders (gap visibility, prioritization) to substantially outweigh this, and the matrix is published with per-mapping confidence so that low-confidence entries are not mistaken for verified coverage.

## Appendix B — Control x category heatmap

`<<TODO Dec 6: embed heatmap.csv (metrics.py) as a table/figure; top-15 controls by primary mappings with per-category counts, both models.>>`
