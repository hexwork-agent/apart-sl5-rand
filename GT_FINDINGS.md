# GT validation findings (external ground truth)

Run: 2026-12-01, `gpt-oss-120b`, temp=0.0, single repeat, exact pipeline
prompts (Pass A single-call top-10; Pass B retrieval-augmented pairwise).
Corpora: `data/gt_controls.json` (20 SL5 controls that overlap CTID),
`data/gt_techniques.json` (456 ATT&CK v16.1 techniques in the CTID overlap),
labels: `data/gt_labels.json` (CTID NIST 800-53 Rev 5 -> ATT&CK 16.1 official
mappings, 5,314 mappings total; only the 20-control / 456-technique overlap
used, to stay feasible on zero-cost compute).

Artifacts: `out/GTVAL/gpt-oss-120b/{A1,B1}/` (20 cells each), scored by
`gt_score.py`, FP detail by `s273_val_summary.py`.

## Headline numbers

| Pass | Pairs judged | TP | FP | Precision |
|---|---|---|---|---|
| A (proposals, top-10 per control) | 196 | 89 | 107 | **0.454** |
| B (retrieval+judgment survivors) | 55 | 39 | 16 | **0.709** |

- Pass B lifts precision by **+25.5 points** while cutting candidate volume
  72% (196 -> 55). That is the core "does retrieval+judgment help" answer.
- Recall against the full CTID label set is low by construction (top-10
  proposals per control vs 1..375 labels per control, ~2,170 total). The
  pipeline is deliberately precision-first: the deliverable is a mapping an
  expert can check pair by pair, not an exhaustive candidate dump. Report
  recall as "coverage of the GT set under a top-10 budget" (4.4% A / 1.9% B),
  never as the headline metric.

## Where Pass B is wrong (the 16 FPs, by control)

ia-3 (2): T1556.004, T1550 — hardware-root-of-trust authentication argued
to mitigate credential access / forced authentication.
sa-11 (2): T1211, T1195 — flaw remediation/testing argued against
exploitation of public-facing applications.
sa-4 (1): T1195.003. sc-29 (2): T1048.001, T1195.003. sc-32 (2): T1599,
T1078.002. cm-7 (1): T1059.008. sc-7 (1): T1059.008. sc-8 (1): T1565.002.
si-3 (1): T1553. si-4 (1): T1546. si-7 (2): T1195.002, T1027.014.

Error character: "plausible but unlabeled" over-interpretation — the
rationales are content-faithful to the control text, the model just extends
mitigation beyond what CTID recorded. Several FPs (e.g. si-3 -> T1553
malware payload, si-7 -> T1027.014 data obfuscation via integrity
verification) are defensible mappings CTID simply did not label. Honest
one-liner for the report: CTID is a single-source label set; the FP set
includes pairs an expert could accept.

## Controls with zero TP in both passes

ia-3, sa-4, sa-17, sc-29, sc-32 (B also: sc-8, sc-12, sc-13).
These are the small-GT controls (1..20 labels). Candidate explanation:
their SL5 text is narrow (physical/procurement/supply-chain specific) and
the 456-technique pool offers few genuinely-matching techniques; Pass B
then rejects everything, including the correct ones (sc-8: Pass A found 4 TP
but Pass B accepted 0 — over-filtering, a distinct error mode from Pass A's
hallucination).

## Sc-8 over-filtering detail

Pass A: 10 proposals, 4 TP (p=0.40). Pass B: 1 accepted, 0 TP (p=0.00).
The correct pair(s) were proposed but the judgment step killed them.
Evidence that Pass B is not free: it buys precision at the cost of dropping
some true positives, and the net win is largest where Pass A precision is
high (ac-2, ac-4, ac-3, si-3..7: B precision 0.75-1.00).
