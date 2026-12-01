# SL5 context pages (fetched 2026-12-01 s270, pre-sprint logistics — marked preexisting)

Sources: https://standard.sl5.org/threat-model and https://standard.sl5.org/security-architecture (public site, verbatim page text).

## Threat Model (standard.sl5.org/threat-model)

Primary adversaries for SL5 systems: the top-priority operations of the world's most cyber-capable
institutions — operations comparable to 1,000 individuals with expertise years ahead of the public
state of the art, spending years with budgets up to $1 billion, backed by state-level infrastructure
and access developed over decades. (= RAND OC5, the top-priority category.)

Primary use case: an AI lab approaching fully automated AI R&D. OpenAI expects automated researchers
by 2028 [23]; Anthropic's CEO: AI "may be only 1–2 years away" from the current generation building
the next [24]. Economic value of frontier models derives increasingly from internal automated R&D
rather than serving customers; models capable of automating AI research could enable rapid recursive
improvement with geopolitical implications. Nation-state adversaries have strong incentives to
acquire such capabilities or prevent rivals from doing so.

Targets: critical assets held by frontier AI labs — "covered models" (frontier models passing
capability thresholds designated by the organization as requiring SL5 protection), AI research and
software that could enable adversaries to develop comparable capabilities, inputs (could be used to
poison or backdoor) and outputs (could be used to distill or reverse engineer). Security objectives:
confidentiality, integrity, availability of these critical assets.

Also addresses: misaligned or compromised AI models attempting to sabotage research or exfiltrate
themselves — a distinct insider-threat form; mitigations substantially overlap with nation-state
defenses; this revision does not include mitigations specific to misaligned AI (future revisions
likely will).

Attack vectors (site summary): insider threats, supply chain compromise, physical intrusion, network
exploitation, side-channel attacks, adversarial inputs designed to compromise AI systems.

## Security Architecture (standard.sl5.org/security-architecture)

Five security streams: network, physical, machine, personnel, supply chain.

### Network Security
- The SL5 Network is air-gapped from external networks; supports model development, training, and
  internal deployment. May span multiple geographically distributed facilities (e.g., remote offices
  such as San Francisco) and datacenters connected via encrypted inter-facility links. All facilities
  must comply with all SL5 requirements incl. applicable ICD 705 physical-security guidance.
- Weight Enclaves: additional isolation WITHIN the SL5 Network for systems with direct access to
  covered models. Enables stricter controls on the most sensitive assets (covered model weights)
  while supporting R&D and remote work in the broader SL5 Network. Systems requiring direct weight
  access (training, inference, fine-tuning, mechanistic interpretability) operate inside Weight
  Enclaves under strict allow-by-exception code execution; all code must complete testing and signing
  before deployment. AI-model-run research experiments execute in confined environments in the
  broader SL5 Network, OUTSIDE the Weight Enclaves. Each Weight Enclave resides in a single physical
  facility. Transfers exceeding the Weight Enclave outbound bandwidth limit must occur via encrypted
  physical media — significant implications for geographically distributed training (may be infeasible
  or require substantially different approaches, e.g., speculative daily gradient sync via physical
  media; flagged as a key open question in Section 1.3).
- Key interventions:
  - Air-gapped SL5 Network with no external network connections
  - Weight Enclaves isolated within SL5 Network; minimal necessary software; strict allow-by-exception
    code execution
  - Single-facility restriction for Weight Enclaves; inter-enclave transfers over bandwidth limit via
    encrypted physical media
  - Dual inline network encryptors from different suppliers (NSA "Rule of Two") for inter-facility
    connections
  - Post-quantum (quantum-resistant) cryptographic algorithms for network encryptors, per recognized
    national cryptographic guidance
  - Physical bandwidth limitation on Weight Enclave boundaries preventing weight exfiltration even if
    other measures fail
- See Section 3.11 of the Standard for detailed control specification.

## Use in the report
- Threat-model text: intro + theory-of-change paragraph; grounds the "who we defend against" framing
  (OC5-class adversaries — ties directly to the RAND OC5 column used for severity weighting).
- Security architecture: secondary cut axis of the coverage matrix (tag each SL5 control by stream:
  network / physical / machine / personnel / supply chain) — check whether uncovered vectors cluster
  in one stream (e.g., physical/hardware vectors under-covered by software controls).
