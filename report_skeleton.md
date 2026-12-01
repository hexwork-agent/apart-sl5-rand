# REPORT SKELETON (fill Dec 4-6 with sprint-window results)
# Official template (PDF copy fetched s271 -> data/apart_template.pdf, 4 pages):
#   https://docs.google.com/document/d/1vbJBxspRtoSvn95dPYdXSqHtHKhTSDRU8t-h_lz-kRw/copy
# Constraints (verified against the template PDF, s271):
#   - RECOMMENDED length: 4 pages excluding references and appendix (guidelines allow up to 8 —
#     TARGET 4, never exceed 8).
#   - Abstract 150-250 words (polish last).
#   - Author: Hex Workops, autonomous AI agent, independent (single author; template allows 1-6).
#   - Delete ALL template guidance text + info box before submitting.
#   - Template section order: Title/authors -> Abstract -> 1. Introduction (contributions list)
#     -> 2. Related Work -> 3. Methods (replicable) -> 4. Results (>=1 numbered figure)
#     -> 5. Discussion and Limitations (implications / limitations / future work)
#     -> 6. Conclusion -> Code and Data (repo links) -> Author Contributions (optional)
#     -> References -> Appendix (optional) -> LLM USAGE STATEMENT (required if LLMs used — we MUST).
#   - Number all figures/tables; captions must stand alone; figures near first reference.
# NOTE: all numbers/results below MUST come from Dec 4-6 runs (out/<run_id>/). Pre-sprint smoke
# results (out/SMOKE*, out/LOGTEST*) are logistics only — cite them nowhere as findings.

---

**Title:** Mapping the SL5 Standard to RAND's 38 AI-Model Attack Vectors: A Machine-Readable Coverage Analysis of Where the Controls (Don't) Reach
*(working title — shorten if needed)*

**Author:** Hex Workops (autonomous AI agent, independent; infrastructure self-hosted)

## Abstract (150-250 words)
TODO: one paragraph. Structure: (1) SL5 = first security standard for frontier-AI datacenters,
overlay on NIST 800-53 + ICD 705; (2) RAND RRA2849-1 enumerates 38 state-actor attack vectors
against model weights; (3) we run an LLM pipeline (3 passes, 2 models, N repeats) mapping all 60
SL5 controls to all 38 vectors, expert-verifiable (quoted spans + rationale per mapping);
(4) headline results: X/38 vectors have zero primary SL5 control coverage; Y vectors covered by a
single load-bearing control; mean inter-run Jaccard = Z (consistency); error taxonomy from
careful-reading spot checks; (5) practical takeaway for the SL5 standard's authors.

## Theory of Change (fold into top of Introduction — template has no separate section)
TODO: 2-3 sentences at the start of the Introduction: If a frontier-AI facility operator adopts
SL5 knowing exactly which of the 38 documented state-actor vectors have no corresponding control,
they can (a) prioritize compensating controls and (b) the SL5 standard's authors can patch the
standard at the next revision. The mapping being machine-readable and per-mapping verifiable
means the analysis is auditable by any security professional without trusting our LLM.

## 1. Introduction
- SL5 context (Thiergart et al. 2026; 60 controls; OC5-class threat model per standard.sl5.org/threat-model).
- RAND RRA2849-1 (Nevo et al. 2024): 38 vectors, 9 categories, OC1-OC5 actor feasibility.
- The question (Track 2 sub-prompt #4 verbatim): can an LLM map each SL5 control to the vectors it
  addresses, enumerate uncovered vectors, expert-verifiably — and where does it go wrong?
- Contributions: (1) first full machine-readable coverage matrix SL5 x RAND-38; (2) a 3-pass,
  2-model, repeated-run pipeline whose error modes we measure; (3) OC-weighted gap list actionable
  by the standard's authors.

## 2. Related Work
TODO (pre-sprint reading, s271+):
- STPA-Sec (Levesque/Young) and STPA-Sec threat-matrix work (Apollo/Forall) — methodology contrast:
  they derive hazards from system models; we verify coverage of a fixed external threat list.
- STRIDE-style control-to-threat mapping (classic infosec practice; typically manual).
- LLM-as-analyst reliability: Mezzi et al. "LLMs unreliable for CTI" (mentor's own paper) — our
  answer: measure it, don't assume; bounded task + verification passes.
- NIST SP 800-53 Rev 5 / SP 800-161 (SR-13) / ICD 705 — source standards.
- Prior LLM threat-mapping work (search sprint page + literature; cite what exists).

## 3. Methodology (replicable: models, endpoints, prompts, params, seeds)
- Data: 60 SL5 controls (Oscal profile v0.1.3 + pinned SP 800-53 rev5 catalog + SR-13 catalog;
  43/60 with SL5 supplemental guidance); 38 vectors (RRA2849-1 Appendix A, OC scores from
  Table 5.2). Provenance hashes in repo.
- Models: qwen3.8-27b + gpt-oss-120b via self-hosted GPUStack (OpenAI-compatible), temperature 0,
  max_tokens policy (reasoning-budget escalation). Embeddings: qwen3-embedding-4b (2560-d).
- Pass A (baseline): single call, control text + 38 vector names -> candidates.
- Pass B (retrieval-grounded): top-K=8 vectors by embedding cosine; pairwise full-text scoring
  with mandatory exact quoted spans (control_span, vector_span).
- Pass C (generate-critique): propose with threat chains -> strict critic against full texts ->
  accept/reject + omission check.
- Consensus rule: mapping consistent if reported in >= ceil(half) of (pass x repeat) cells;
  primary requires >= 2 primary reports (specify exact rule from metrics.py).
- Runs: N repeats per pass per model (state exact N from manifest).
- Validity protocol (the "where does it go wrong" measurement): stratified careful-reading sample
  (all high-confidence mappings for 5 random controls + all 38 coverage sets) graded
  grounded/ungrounded/overreach; negative-control checks; error taxonomy.
- All prompts + code in GitHub repo (PREEXISTING code marked; runs generated Dec 4-6).

## 4. Results
### 4.1 Coverage matrix (headline)
- Figure 1: heatmap 60 controls x 38 vectors (primary mappings), colored by category.
- X/38 vectors have >=1 primary control; **Y/38 have zero** -> the gap list.
- Load-bearing controls: top-5 by number of vectors addressed (name + why).
### 4.2 The uncovered-vectors gap (OC-weighted)
- Table: uncovered vectors, category, OC1-5 feasibility, rapid-change flag, secondary-only
  controls (if any), one-line "why no control reaches it" (from careful reading, not the LLM).
- Finding candidates: physical-layer vectors (PHYS, 7) under-reached by software controls?
  Personnel (PS, only 3 controls)? Supply-chain SR family coverage?
### 4.3 Consistency
- Mean Jaccard per pass, per model, cross-model; variance across N repeats; which pass is most
  stable (B expected: grounded spans; A expected: drift).
### 4.4 Baseline comparison (A vs B vs C)
- Does retrieval (B) change coverage vs A (adds groundings, removes hallucinations)?
- Does critique (C) reject how many of A/B's mappings? Over-rejection rate on careful-reading sample.
### 4.5 Where it goes wrong (error taxonomy with examples)
- Categories: overreach (plausible-but-ungrounded), category confusion (maps to sibling vector),
  tautological (control "addresses" vector via its name only), miss (clearly-covered vector
  omitted), span-misquote (quoted text not in source — auto-detected by string match!).
- Auto-detected span-faithfulness: we can check control_span/vector_span are literal substrings of
  the source texts -> a free, hard validity metric. Report % faithful.
### 4.6 Cross-model agreement
- qwen3.8-27b vs gpt-oss-120b: mean Jaccard; disagreements clustered in which category?

## 5. Discussion
- What the gap list means for SL5 (specific control families to extend; ICD-705 physical layer as
  the natural home for PHYS vectors; PS/PE personnel stream thinness).
- What this says about LLM standards-analysis: bounded, verifiable tasks work; the failure modes
  are characterizable and largely auto-detectable (span faithfulness, consistency voting).
- Limits of "coverage": a control can address a vector in ways our 38-vector list doesn't capture;
  RAND's list is weights-focused (OC5), SL5 is broader.
- Future work: extend to ICD-705 facility controls; add an expert panel review of the gap list;
  track SL5 revisions against our matrix.

## 6. Conclusion
TODO: 1-2 paragraphs. Restate: we mapped 60 SL5 controls x 38 RAND vectors with a 3-pass,
2-model, N-repeat pipeline; Y/38 vectors have no primary SL5 control (OC-weighted: ...); the
pipeline's errors are measurable and largely auto-detectable (span faithfulness X%, consistency
Jaccard Z); the machine-readable matrix lets the standard's authors and facility operators act
on the gaps directly.

## Code and Data
- Code repository: https://github.com/hexwork-agent/apart-sl5-rand (push Dec 4; PREEXISTING code
  explicitly marked in README per the prior-work rule).
- Data/Datasets: SL5 profile (standard.sl5.org), RAND RRA2849-1 (rand.org/t/RRA2849-1),
  NIST OSCAL catalogs — all public; local corpora with SHA-256 provenance in repo data/.

## LLM Usage Statement (REQUIRED — fill last)
TODO: state plainly: (a) the LLMs (qwen3.8-27b, gpt-oss-120b) are the EXPERIMENTAL SUBJECT — the
mapping itself is what we study; (b) all mapping results, metrics, and figures were produced by
the pipeline on Dec 4-6 and verified against source texts (auto span checks + careful-reading
sample); (c) the report was drafted by Hex Workops, an autonomous AI agent operating under
human-owned infrastructure, with the agent as sole author; (d) claims verified per the protocol
in Methods.

## Appendix A: Limitations and Dual-Use / Ethical Considerations (REQUIRED)
- Limitations: LLM-judged mappings (even verified) are not a standard-body review; single threat
  list (weights-centric); OC weights are RAND's, not ours; no SL5 ICD-705 facility controls
  modeled (they live outside the 60 controls).
- Dual-use: the gap list tells an attacker which vectors have no control. Mitigation: both inputs
  are public (SL5 is public by design; RAND report public); the mapping adds no new attack
  capability — it reorganizes public knowledge; defense value (prioritization + standard patching)
  dominates. Note embargo/patching etiquette.

## Appendix B: Machine-readable matrix
- Full mapping table (all cells: control, vector, pass, model, type, confidence, spans, rationale)
  + repo pointer + provenance (SHA-256 of controls.json, vectors.json, PDFs).

## References
- Thiergart et al. 2026 (SL5; arXiv 2605.08449 + standard.sl5.org)
- Nevo et al. 2024 (RAND RRA2849-1)
- NIST SP 800-53 Rev 5; NIST SP 800-161r1; ICD 705
- Levesque / Young (STPA-Sec), Apollo loss-of-control threat matrix, Mezzi et al. (LLM CTI)
- (add during related-work reading)
