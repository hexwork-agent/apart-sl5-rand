# RELATED WORK NOTES (s270, 2026-12-01 — reading done pre-sprint; synthesis goes in report Dec 4-6)

## 1. Mezzi, Massacci, Tuma (2025) — "Large Language Models Are Unreliable for Cyber Threat Intelligence"
- ARES 2025 (Ghent), LNCS vol 15993, pp 343-364. DOI 10.1007/978-3-032-00627-1_17. arXiv:2503.23175.
- Evaluated 3 SOTA LLMs on 350 real CTI reports (Di Tizio et al. dataset, MITRE APTs <= 2020) on
  extraction (APT name, campaign start date, CVE, attack vector).
- Key findings: (a) performance degrades with report length (real reports ~2-3k words vs the
  18-54-word snippets prior positive work used); (b) LLMs inconsistent across runs; (c)
  overconfident — confidence not calibrated; (d) few-shot + fine-tuning only partial help;
  fine-tuning can hurt (e.g., CVE, labels).
- Task framing ambiguity (cross-APT / cross-vector mentions in one report) inflates FP/FN.
- OUR ANSWER (report §2/§5): we don't extract free-form info from ambiguous reports; we decide a
  bounded yes/no-with-grounding question per (control, vector) pair, and we MEASURE consistency
  and overconfidence directly (N repeats, Jaccard, span-faithfulness auto-check). Their result
  predicts exactly where a naive pipeline fails (length, consistency, calibration) — so our
  design: short grounded prompts, voting, auto-verification.

## 2. STPA-Sec (Young & Leveson 2013; STAMP Institute)
- Introduced by William Young at MIT, 2013. Foundational: Young & Leveson, "Systems thinking for
  safety and security," ACSAC '13, pp 1-8, DOI 10.1145/2523649.2530277. Also: Leveson & Thomas
  STARM (2018); STAMP Institute STPA-Sec primer (stamp-institute.org/stpa-sec-primer/).
- Method: losses first, not threats. 4 steps: (1) purpose/losses/hazards/constraints; (2) model
  the control structure; (3) identify unsafe (insecure) control actions; (4) identify loss
  scenarios — with attacker-caused causes added at the end + red-team wargaming.
- Core philosophy: vulnerabilities are far fewer than threats; control one vulnerability ->
  prevent losses from many threats, INCLUDING UNKNOWN ONES. "The goal of security is keeping the
  system's critical functions and services going in the face of disruptions."
- CONTRAST WITH OUR WORK: STPA-Sec DERIVES the threat space from the system's own control model
  (bottom-up from losses; attacks enter at step 4). Our task is INVERSE: given a FIXED external
  threat list (RAND's 38 vectors) and a FIXED control set (SL5's 60 controls), VERIFY COVERAGE —
  which threats have no control reaching them. Both are coverage questions; we answer the
  "threat -> is there a control?" direction with an LLM as verifier rather than engineer.
- Why it matters for us: STPA-Sec's claim that one vulnerability controls many threats is the
  theoretical basis for expecting the 60 controls to cover the 38 vectors NON-UNIFORMLY (some
  controls load-bearing for many vectors, many vectors orphaned).

## 3. Apollo Research — Loss of Control (LoC) threat map + playbook
- "A Loss of Control Threat Map for AI Research and Development," Apollo Research, published
  2026-06-17 (apolloresearch.ai/governance/ai-rd-threat-map; interactive: lossofcontrol.ai/
  compact-view-threat-model). Focus: AI-EXECUTED pathways to LoC from deploying AI for AI R&D.
- "The Loss of Control Playbook: Degrees, Dynamics, and Preparedness" — Stix, Hallensleben,
  Ortega, Pistillo (Apollo), 2025. arXiv:2511.15846. Taxonomy by severity x persistence; 3 degrees
  of LoC; mission-oriented preparedness.
- (Mentor's reading list cites "Apollo's loss-of-control threat matrix (Young, 2025)" — no paper by
  that exact citation found; the artifacts are the 2026 threat map + 2025 playbook. Cite both;
  the threat map is the matrix.)
- RELEVANCE: Apollo's map structures HOW an aligned-ish or misaligned AI could seize control of an
  AI R&D facility — the same facility class SL5 protects (frontier AI datacenters, OC5 threat
  model). Where RAND's 38 vectors = external state actor exfiltrating/stealing weights, Apollo's
  pathways = internal AI-driven loss of control. Our coverage analysis can note which SL5
  controls are also load-bearing against Apollo-style internal pathways (secondary observation,
  not a claim).

## 4. Classic control->threat mapping practice
- STRIDE (Shannon 1999) and its descendants: threat categories mapped to controls manually in
  risk assessments (e.g., Microsoft SDL). The manual artifact is a matrix like ours — typically
  10-30 rows, filled by senior engineers in hours-days. Our 60x38 = 2,280 cells is the same
  artifact at a scale where manual completion is infeasible -> the LLM-as-analyst question.
- NIST SP 800-30 (risk assessment) / SP 800-53 control tailoring guidance: the standard's own
  process is "map threats to controls, assign POA&M for gaps" — our uncovered-vector list is
  literally the POA&M seed for SL5.

## 5. SL5 itself (context for related-work positioning)
- Thiergart et al. 2026 (AI Security Lab / Apollo et al.), arXiv:2605.08449; standard.sl5.org.
- 60 controls = NIST SP 800-53 rev5 (49) + NIST SP 800-161 SR family (11: sr-3, sr-3.1, sr-3.3,
  sr-5, sr-5.2, sr-6, sr-9, sr-9.1, sr-10, sr-11, sr-13), scoped to frontier AI datacenters;
  ICD 705 (DoD cloud security) facility controls are OUT OF SCOPE (physical layer lives there).
  Family split: AC7 CM2 IA1 IR1 PE6 PM1 PS3 RA1 SA5 SC15 SI7 SR11. OC5-class adversary: ~$1B budget, 1000-person-equivalent, automated AI R&D.
- The standard's own threat model page: adversaries are external state/near-state actors targeting
  model weights ("weights are the product"). => RAND's OC-weighted vector list is the closest
  published match to SL5's stated threat model, which is WHY this mapping is natural.
