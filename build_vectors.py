#!/usr/bin/env python3
"""Build data/vectors.json: the 38 RAND attack vectors (Table 5.1) with
category, Appendix A description text, and OC1-OC5 capability scores (Table 5.2)."""
import json, re

BASE = "/opt/data/workspace/scratch/s270_apart/data/"
full = open(BASE + "rand_fulltext.txt").read()
appendix = open(BASE + "rand_appendixA_full.txt").read()

# Canonical Table 5.1 list (verbatim from RRA2849-1, p.12)
CATEGORIES = [
    ("RUNU", "Running Unauthorized Code", [
        "Exploiting vulnerabilities for which a patch exists (attacking non-updated software)",
        "Exploiting reported but not (fully) patched vulnerabilities",
        "Finding and exploiting individual zero-days",
        "Direct access to zero-days at scale",
    ]),
    ("CREDC", "Compromising Existing Credentials", [
        "Social engineering",
        "Password brute-forcing and cracking",
        "Exploitation of exposed credentials",
        "Expanding illegitimate access (e.g., escalating privileges)",
    ]),
    ("ACSYS", "Undermining the Access Control System Itself", [
        "Encryption/authentication vulnerabilities (in the access control system)",
        "Intentional backdoors in algorithms, protocols, or products (in the access control system)",
        "Code vulnerabilities (in the access control system)",
        "Access to secret material undermining a protocol",
    ]),
    ("BYPASS", "Bypassing Primary Security System Altogether", [
        "Incorrect configuration or security policy implementation",
        "Additional (less secure) copies of sensitive data",
        "Alternative (less secure) authentication or access schemes",
    ]),
    ("AISPEC", "AI-Specific Attack Vectors", [
        "Discovering existing vulnerabilities in the ML stack",
        "Intentional ML supply chain compromise",
        "Prompt-triggered code execution",
        "Model extraction",
        "Model distillation",
    ]),
    ("NONTRIV", "Nontrivial Access to Data or Networks", [
        "Digital access to air-gapped networks",
        "Side-channel attacks (including through leaked emanations; i.e., TEMPEST attacks)",
        "Eavesdropping and wiretaps",
    ]),
    ("PHYS", "Unauthorized Physical Access to Systems", [
        "Direct physical access to sensitive systems",
        "Malicious placement of portable devices",
        "Physical access to devices in other locations",
        "Evasion of physical access control systems",
        "Penetration of physical hardware security",
        "Armed break-in",
        "Military takeover",
    ]),
    ("SCA", "Supply Chain Attacks", [
        "Services and equipment the organization uses",
        "Code and infrastructure incorporated into the codebase",
        "Vendors with access to information",
    ]),
    ("HUMINT", "Human Intelligence", [
        "Bribes and cooperation",
        "Extortion",
        "Candidate placement",
        "Organizational leverage attacks",
        "Organizationally approved access",
    ]),
]

# Appendix A headings sometimes differ from Table 5.1 wording
ALIAS = {
    "Discovering existing vulnerabilities in the ML stack":
        "Discovering Existing Vulnerabilities in the Machine Learning Stack",
    "Intentional ML supply chain compromise":
        "Intentional Machine Learning Supply Chain Compromise",
}

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

# --- Appendix A description extraction ---
# Build an ordered list of all headings in the appendix (category + vector titles).
# Strategy: for each known vector title, find its occurrence in appendix text,
# capture up to the next known title or 3000 chars, strip footnotes/headers.
all_titles = [t for _, _, vecs in CATEGORIES for t in vecs]
# also category titles as section breakers
all_titles_sorted_by_pos = None

def find_pos(needle, text, start=0):
    """Find needle (normalized words) in text, case-insensitive, allowing line breaks."""
    n = norm(needle)
    t = norm(text)
    i = t.find(n, start)
    if i == -1:
        return -1
    # map normalized index back to original index (approx: find in original from a window)
    # Simpler: use re on original with flexible whitespace
    pat = r"\s+".join(re.escape(w) for w in needle.split())
    m = re.search(pat, text[start:], re.IGNORECASE)
    return start + m.start() if m else -1

def find_heading(needle, text):
    """Find needle as a standalone line (heading), case-insensitive, flexible spacing."""
    pat = r"^[ \t]*" + r"[ \t\n]+".join(re.escape(w) for w in needle.split()) + r"[ \t]*$"
    m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
    return m.start() if m else -1

def clean_block(txt):
    lines = []
    for ln in txt.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if s.startswith("===== PAGE"):
            continue
        if s == "Securing AI Model Weights: Preventing Theft and Misuse of Frontier Models":
            continue
        if s == "Detailed List of Attack Vectors":
            continue
        if re.fullmatch(r"\d{1,3}", s):
            continue
        if re.match(r"^\d{1,3}\s+[A-Z]", s) and len(s) > 15:  # footnote lines
            continue
        if re.match(r"^\d+\s+\w", s) and "http" not in s and len(s) > 60 and re.search(r",\s|\.\s", s) and not re.search(r"^[A-Z]", s):
            continue
        lines.append(s)
    out = " ".join(lines)
    out = re.sub(r"\s+", " ", out)
    return out

vectors = []
used_ranges = []
# sort all titles by first occurrence position in appendix
# Category heading positions act as window breakers
cat_positions = []
for cid, cat, vecs in CATEGORIES:
    cp = find_heading(cat, appendix)
    cat_positions.append(cp)
    if cp == -1:
        print(f"!! category heading not found: {cat}")

positions = []
for cid, cat, vecs in CATEGORIES:
    for v in vecs:
        pos = find_heading(ALIAS.get(v, v), appendix)
        positions.append((pos, cid, cat, v, ALIAS.get(v, v)))
missing = [x[3] for x in positions if x[0] == -1]
print(f"vector headings found: {len(positions) - len(missing)}/{len(positions)}; missing: {missing}")
positions.sort(key=lambda x: x[0])
all_breaks = sorted(set([p for p, *_ in positions if p != -1] + [c for c in cat_positions if c != -1]))
for idx, (pos, cid, cat, v, alias) in enumerate(positions):
    if pos == -1:
        print(f"!! NOT FOUND in appendix: {v}")
        desc = ""
    else:
        # window ends at the next heading (vector or category) after this one
        later = [b for b in all_breaks if b > pos + len(alias)]
        end = later[0] if later else pos + 3000
        desc = clean_block(appendix[pos + len(alias):end])
    vectors.append({
        "id": f"V{len(vectors)+1:02d}",
        "category_id": cid,
        "category": cat,
        "name": v,
        "description": desc[:2500],
    })
    print(f"{vectors[-1]['id']} [{cid}] {v} :: desc {len(desc)} chars")

# --- OC scores from Table 5.2 (verbatim transcription, pp. 25-27; verified against raw text lines 732-968) ---
# Asterisked rows: "we believe that the nature of the attack could change very rapidly"
OC_TABLE = {
    "Exploiting vulnerabilities for which a patch exists (attacking non-updated software)": [3, 4, 4, 5, 5],
    "Exploiting reported but not (fully) patched vulnerabilities": [2, 2, 3, 4, 5],
    "Finding and exploiting individual zero-days": [1, 2, 4, 5, 5],
    "Direct access to zero-days at scale": [1, 1, 2, 4, 5],
    "Social engineering": [3, 4, 5, 5, 5],
    "Password brute-forcing and cracking": [2, 2, 3, 3, 4],
    "Exploitation of exposed credentials": [3, 3, 4, 5, 5],
    "Expanding illegitimate access (e.g., escalating privileges)": [2, 3, 5, 5, 5],
    "Encryption/authentication vulnerabilities (in the access control system)": [1, 1, 2, 3, 3],
    "Intentional backdoors in algorithms, protocols, or products (in the access control system)": [1, 1, 1, 2, 2],
    "Code vulnerabilities (in the access control system)": [1, 1, 2, 3, 4],
    "Access to secret material undermining a protocol": [1, 1, 2, 2, 3],
    "Incorrect configuration or security policy implementation": [2, 2, 3, 3, 3],
    "Additional (less secure) copies of sensitive data": [2, 2, 3, 5, 5],
    "Alternative (less secure) authentication or access schemes": [1, 1, 2, 3, 4],
    "Discovering existing vulnerabilities in the ML stack": [1, 2, 4, 4, 5],
    "Intentional ML supply chain compromise": [1, 2, 4, 5, 5],
    "Prompt-triggered code execution": [2, 3, 4, 4, 4],
    "Model extraction": [1, 1, 1, 2, 3],
    "Model distillation": [1, 1, 2, 2, 3],
    "Digital access to air-gapped networks": [1, 1, 2, 2, 4],
    "Side-channel attacks (including through leaked emanations; i.e., TEMPEST attacks)": [1, 1, 1, 2, 3],
    "Eavesdropping and wiretaps": [1, 1, 2, 4, 5],
    "Direct physical access to sensitive systems": [1, 1, 3, 3, 4],
    "Malicious placement of portable devices": [2, 2, 4, 4, 4],
    "Physical access to devices in other locations": [1, 1, 3, 4, 5],
    "Evasion of physical access control systems": [1, 1, 1, 3, 5],
    "Penetration of physical hardware security": [1, 1, 1, 2, 3],
    "Armed break-in": [1, 1, 1, 2, 4],
    "Military takeover": [1, 1, 1, 1, 2],
    "Services and equipment the organization uses": [1, 2, 4, 5, 5],
    "Code and infrastructure incorporated into the codebase": [1, 2, 4, 5, 5],
    "Vendors with access to information": [1, 1, 2, 3, 4],
    "Bribes and cooperation": [1, 1, 4, 4, 5],
    "Extortion": [1, 1, 4, 4, 5],
    "Candidate placement": [1, 1, 1, 3, 5],
    "Organizational leverage attacks": [1, 1, 1, 3, 5],
    "Organizationally approved access": [1, 1, 2, 3, 5],
}
OC_RAPID_CHANGE = {  # asterisked in Table 5.2
    "Social engineering", "Password brute-forcing and cracking",
    "Discovering existing vulnerabilities in the ML stack",
    "Intentional ML supply chain compromise", "Prompt-triggered code execution",
    "Model extraction", "Model distillation",
}
OC_KEYS = list(OC_TABLE.keys())

missing_oc = [k for k in OC_KEYS if k not in {v["name"] for v in vectors}]
print(f"\nOC table keys not matched to a vector: {missing_oc}")
for vec in vectors:
    vec["oc_scores"] = OC_TABLE.get(vec["name"], None)  # [OC1..OC5]
    vec["oc_rapid_change"] = vec["name"] in OC_RAPID_CHANGE

json.dump(vectors, open(BASE + "vectors.json", "w"), indent=1)
n_desc = sum(1 for v in vectors if len(v["description"]) > 200)
n_oc = sum(1 for v in vectors if v["oc_scores"])
print(f"\nwrote {len(vectors)} vectors; {n_desc} with substantial descriptions; {n_oc} with OC scores")
