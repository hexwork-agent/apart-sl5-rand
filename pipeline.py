#!/usr/bin/env python3
"""
SL5 -> RAND attack-vector mapping pipeline.
Apart Research Threat Modelling sprint, Track 2 (2026-12-04..06).

PREEXISTING code — written 2026-12-01 (s270), before the sprint window.
All experimental results are produced during the Dec 4-6 window.

Passes (per PROJECT.md §4):
  A: single call per control; control text + all 38 vector names/categories -> candidate mappings.
  B: retrieval-grounded pairwise scoring; top-K vectors by embedding cosine (qwen3-embedding-4b),
     both full texts in context, exact quoted spans required.
  C: propose -> critique -> revise; critic verifies each proposed mapping against full texts
     and flags omissions.

Usage:
  python3 pipeline.py --run-id SMOKE1 --smoke 3
  python3 pipeline.py --run-id MAIN1 --models qwen3.8-27b,gpt-oss-120b --passes A,B,C --repeats 3

Outputs: out/<run_id>/<model>/<pass><r>/<control_id>.json  (r = repeat 1..N)
         out/<run_id>/manifest.json
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.error
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
API = "https://gpustack.unibe.ch/v1"
EMBED_MODEL = "qwen3-embedding-4b"
MAX_RETRIES = 4


def load_key():
    for ln in open("/opt/data/.env"):
        ln = ln.strip()
        if ln.startswith("GPUSTACK_API_KEY="):
            return ln.split("=", 1)[1].strip()
    raise SystemExit("GPUSTACK_API_KEY not found in /opt/data/.env")


KEY = load_key()


def http_json(path, payload, timeout=300):
    req = urllib.request.Request(
        API + path, data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def chat(model, messages, max_tokens=2048, temperature=0.0, max_tokens_cap=32768):
    """One chat completion with retries; returns (content, usage_total).
    If the model spends its whole budget on reasoning (empty content),
    escalate max_tokens (x2) and retry."""
    last = None
    mt = max_tokens
    for attempt in range(MAX_RETRIES):
        try:
            j = http_json("/chat/completions",
                          {"model": model, "messages": messages,
                           "max_tokens": mt, "temperature": temperature})
            msg = j["choices"][0]["message"]
            content = msg.get("content")
            if not content or not content.strip():
                if attempt < MAX_RETRIES - 1:
                    mt = min(mt * 2, max_tokens_cap)
                    time.sleep(2)
                    continue
                return "", j.get("usage")
            if j["choices"][0].get("finish_reason") == "length" and attempt < MAX_RETRIES - 1:
                # s276 fix: truncated reply (JSON cut mid-stream) previously became an
                # unparseable cell error; escalate the budget and retry instead.
                mt = min(mt * 2, max_tokens_cap)
                time.sleep(2)
                continue
            return content, j.get("usage")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, KeyError) as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"chat failed after {MAX_RETRIES} tries: {last}")


def _find_json(t):
    """Return the first parsed JSON object/array found in t, or None."""
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        i = t.find(opener)
        if i == -1:
            continue
        depth = 0
        for j in range(i, len(t)):
            if t[j] == opener:
                depth += 1
            elif t[j] == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(t[i:j + 1])
                    except json.JSONDecodeError:
                        break
    return None


_WORD_NUM = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
             "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
             "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
             "ninety": 90}


def _repair_word_numbers(t):
    """s276 fix: repair malformed numbers whose fractional part is written
    as a word, e.g. "confidence": 0. nine (gpt-oss-120b emitted this
    deterministically at temp=0: sc-7.21 C2/C3 twice, sr-9 C2/C3 once).
    Only ever applied as a fallback after strict parsing already failed."""
    return re.sub(
        r"(\d)\. (zero|one|two|three|four|five|six|seven|eight|nine|ten|"
        r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b",
        lambda m: f"{m.group(1)}.{_WORD_NUM[m.group(2)]}", t)


def extract_json(text):
    """Pull the first JSON object/array out of a model reply."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t)
    j = _find_json(t)
    if j is None:
        # Fallback: repair word-number values, retry (see _repair_word_numbers).
        j = _find_json(_repair_word_numbers(t))
    if j is None:
        raise ValueError("no JSON found in model reply: " + t[:200])
    return j


def as_dict_list(j, key):
    """s276 fix: extract a list-of-dicts field from a parsed model reply,
    tolerating a bare top-level array (model ignored the wrapper object)
    and non-dict entries. Previously j.get(key) raised AttributeError when
    the reply was a top-level list (seen deterministically on C cells)."""
    if isinstance(j, list):
        raw = j
    elif isinstance(j, dict):
        raw = j.get(key, [])
    else:
        raw = []
    if not isinstance(raw, list):
        raw = []
    return [x for x in raw if isinstance(x, dict)]


def embed(texts):
    """Embed a list of texts (batched); returns (n, dim) numpy array."""
    rows = []
    B = 8
    for i in range(0, len(texts), B):
        batch = texts[i:i + B]
        j = http_json("/embeddings", {"model": EMBED_MODEL, "input": batch}, timeout=180)
        rows.extend(d["embedding"] for d in sorted(j["data"], key=lambda x: x["index"]))
    return np.array(rows, dtype=np.float32)


def cosine_topk(a, mat, k):
    norms = np.linalg.norm(mat, axis=1)
    sims = (mat @ a) / (np.linalg.norm(a) * norms)
    idx = np.argsort(-sims)[:k]
    return [(int(i), float(sims[i])) for i in idx]


SYSTEM = ("You are a senior AI-security analyst mapping security controls to specific attack vectors. "
          "Be precise and skeptical: a control addresses a vector only if its requirements would "
          "prevent, detect, or materially raise the cost of THAT vector. Respond in strict JSON only, "
          "no prose outside the JSON.")


def control_text(c):
    parts = [f"Control {c['id']} — {c['name']} (family: {c['family']})", ""]
    parts.append("Requirements text:")
    # render OSCAL parameter markers as [X] — raw '{{ insert: param, X }}' noise
    # breaks verbatim span quoting and faithfulness matching (s271 smoke finding)
    stmt = re.sub(r"\{\{\s*insert:\s*param,\s*(\w+)\s*\}\}", r"[\1]", c["nist_statement"])
    parts.append(stmt)
    if c.get("sl5_guidance"):
        parts.append("")
        parts.append("SL5 supplemental guidance:")
        parts.append(c["sl5_guidance"])
    return "\n".join(parts)


def vector_list_brief(vectors):
    lines = []
    for v in vectors:
        lines.append(f"{v['id']} [{v['category_id']}] {v['name']}")
    return "\n".join(lines)


def vector_full(v):
    return f"Vector {v['id']} [{v['category_id']}] — {v['name']}\n\n{v['description']}"


def run_pass_a(model, ctrl, vectors, temperature, vector_intro=None):
    intro = vector_intro or ("The following is a list of 38 distinct AI-model-attack vectors "
                             "from RAND report RRA2849-1 (id [category] name):")
    user = (control_text(ctrl) + "\n\n" + intro + "\n\n" + vector_list_brief(vectors) + "\n\n"
            "Task: identify every vector this control addresses. Classify each as 'primary' (a "
            "core requirement of the control directly mitigates/detects the vector) or 'secondary' "
            "(the control contributes only indirectly/partially). Use the vector list as given; "
            "do not invent vectors. HARD LIMIT: report at most 5 primary and at most 5 secondary "
            "mappings — if more seem plausible, keep only the strongest 5 per list.\n\n"
            'Respond with JSON: {"mappings":[{"vector_id":"V01","mapping_type":"primary",'
            '"confidence":0.0,"rationale":"one sentence tying a specific requirement to the vector"}]}')
    content, usage = chat(model, [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": user}],
                          max_tokens=3000, temperature=temperature)
    j = extract_json(content)
    out = []
    for m in as_dict_list(j, "mappings"):
        vid = str(m.get("vector_id", "")).upper()
        if vid not in {v["id"] for v in vectors}:
            continue
        out.append({"vector_id": vid,
                    "mapping_type": m.get("mapping_type", "secondary"),
                    "confidence": float(m.get("confidence", 0.0)),
                    "rationale": m.get("rationale", "")})
    return {"pass": "A", "model": model, "control_id": ctrl["id"],
            "mappings": out, "usage": usage, "raw_chars": len(content)}


def norm_ws(s):
    # PDF-extraction artifacts: line-break hyphenation ("compro- mised") and smart quotes
    s = re.sub(r"(\w)- (\w)", r"\1\2", (s or "").strip())
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).lower()


def span_faithful(quote, source):
    """True if quote is grounded in source.
    A quote may contain ellipses ('...' / '…'); in that case every segment between
    ellipses must appear in source, in order (subsequence of spans)."""
    q, src = norm_ws(quote), norm_ws(source)
    if not q:
        return None  # no quote provided
    segments = [s.strip(" ,;:.") for s in re.split(r"\.\.\.|…", q) if s.strip(" ,;:.")]
    if not segments:
        return None
    pos = 0
    for seg in segments:
        if len(seg) < 4:  # ignore fragments too short to verify
            continue
        i = src.find(seg, pos)
        if i == -1:
            return False
        pos = i + len(seg)
    return True


def pass_b_pair_prompt(ctrl, v):
    return (control_text(ctrl) + "\n\n" + vector_full(v) + "\n\n"
            "Task: decide whether this control addresses this specific attack vector. "
            "A positive answer requires that a specific requirement of the control would "
            "prevent, detect, or materially raise the cost of this vector as described. "
            "If yes, classify 'primary' or 'secondary' as defined before, and quote ONE "
            "CONTIGUOUS verbatim passage of at most 15 words from the control text and one "
            "from the vector text that ground the claim (no ellipses, no joins, no rewording; "
            "parameter placeholders like [X] may be quoted as shown). If no contiguous "
            "passage of 15 words or fewer grounds the mapping, set that span to NO_QUOTE.\n\n"
            'Respond with JSON: {"maps":true,"mapping_type":"primary",'
            '"confidence":0.0,"control_span":"...","vector_span":"...",'
            '"rationale":"2-3 sentences"}')


def run_pass_b(model, ctrl, vectors, vec_emb, k, temperature):
    c_emb = embed([control_text(ctrl)])[0]
    topk = cosine_topk(c_emb, vec_emb, k)
    cands = [vectors[i] for i, _ in topk]
    ctrl_src = norm_ws(control_text(ctrl))
    results = []
    for v in cands:
        user = pass_b_pair_prompt(ctrl, v)
        content, usage = chat(model, [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": user}],
                              max_tokens=4096, temperature=temperature)
        try:
            j = extract_json(content)
        except ValueError:
            results.append({"vector_id": v["id"], "maps": None, "error": "unparseable"})
            continue
        if not isinstance(j, dict):
            results.append({"vector_id": v["id"], "maps": None, "error": "malformed"})
            continue
        if j.get("maps"):
            rec = {"vector_id": v["id"], "maps": True,
                   "mapping_type": j.get("mapping_type", "secondary"),
                   "confidence": float(j.get("confidence", 0.0)),
                   "control_span": j.get("control_span", ""),
                   "vector_span": j.get("vector_span", ""),
                   "rationale": j.get("rationale", ""),
                   "span_faithful": {"control": span_faithful(j.get("control_span"), ctrl_src),
                                    "vector": span_faithful(j.get("vector_span"),
                                                            norm_ws(v["name"] + " " + v["description"]))}}
            results.append(rec)
        else:
            results.append({"vector_id": v["id"], "maps": False})
    return {"pass": "B", "model": model, "control_id": ctrl["id"],
            "retrieval": [{"vector_id": vectors[i]["id"], "cosine": round(s, 4)} for i, s in topk],
            "mappings": [r for r in results if r.get("maps")],
            "rejected": [r["vector_id"] for r in results if not r.get("maps")],
            "errors": [r for r in results if r.get("error")],
            "usage_total": None}


def run_pass_c(model, ctrl, vectors, temperature, vector_intro=None):
    # Step 1: propose with threat chains
    intro = vector_intro or ("The following is a list of 38 distinct AI-model-attack vectors "
                             "from RAND report RRA2849-1 (id [category] name):")
    user = (control_text(ctrl) + "\n\n" + intro + "\n\n" + vector_list_brief(vectors) + "\n\n"
            "Task: for each vector this control plausibly addresses, describe in 2-3 sentences the "
            "concrete threat chain the control breaks (which step of the attack it prevents or "
            "detects). Be skeptical — if the control does not plausibly break the chain for a "
            "vector, omit it.\n\n"
            'Respond with JSON: {"proposals":[{"vector_id":"V01","mapping_type":"primary",'
            '"confidence":0.0,"threat_chain":"..."}]}')
    content, _ = chat(model, [{"role": "system", "content": SYSTEM},
                              {"role": "user", "content": user}],
                      max_tokens=8192, temperature=temperature)
    j = extract_json(content)
    proposals = [p for p in as_dict_list(j, "proposals")
                 if str(p.get("vector_id", "")).upper() in {v["id"] for v in vectors}]

    # Step 2: critique against full texts
    by_id = {v["id"]: v for v in vectors}
    verdicts, omissions, content2 = [], [], ""
    if proposals:
        detail = "\n\n---\n\n".join(
            vector_full(by_id[str(p["vector_id"]).upper()]) for p in proposals)
        plist = json.dumps(proposals, indent=1)
        user2 = (control_text(ctrl) + "\n\n"
                 "Proposed mappings (from a first pass):\n" + plist + "\n\n"
                 "Full texts of the proposed vectors:\n\n" + detail + "\n\n"
                 "Task: act as a careful critic. For each proposal, verify against the actual "
                 "texts: does the control contain a requirement that plausibly breaks the stated "
                 "threat chain for this vector? Verdicts: 'accept' if the chain is consistent with "
                 "the texts (if the mapping is only indirect/partial, still accept but lower the "
                 "confidence and note it should be secondary); 'reject' ONLY if the chain "
                 "contradicts the texts, relies on a requirement the control does not contain, or "
                 "cites content not present in the texts. Do not reject merely because a mapping "
                 "seems weak — weakness is a confidence adjustment, not a rejection. Then check "
                 "whether any of the OTHER 37 vectors (list below) are clearly covered by this "
                 "control but were omitted.\n\n" + vector_list_brief(vectors) + "\n\n"
                 'Respond with JSON: {"verdicts":[{"vector_id":"V01","verdict":"accept",'
                 '"confidence":0.0,"reason":"..."}],'
                 '"omissions":[{"vector_id":"V02","mapping_type":"secondary","reason":"..."}]}')
        content2, _ = chat(model, [{"role": "system", "content": SYSTEM},
                                   {"role": "user", "content": user2}],
                           max_tokens=6144, temperature=temperature)
        j2 = extract_json(content2)
        verdicts = as_dict_list(j2, "verdicts")
        omissions = [o for o in as_dict_list(j2, "omissions")
                     if str(o.get("vector_id", "")).upper() in by_id]

    final = []
    for p in proposals:
        vid = str(p["vector_id"]).upper()
        v = next((x for x in verdicts if str(x.get("vector_id", "")).upper() == vid), None)
        if v and str(v.get("verdict", "")).lower() == "accept":
            final.append({"vector_id": vid, "mapping_type": p.get("mapping_type", "secondary"),
                          "confidence": float(v.get("confidence", p.get("confidence", 0.0))),
                          "rationale": p.get("threat_chain", ""),
                          "critic_reason": v.get("reason", "")})
    for o in omissions:
        final.append({"vector_id": str(o["vector_id"]).upper(),
                      "mapping_type": o.get("mapping_type", "secondary"),
                      "confidence": float(o.get("confidence", 0.4)),
                      "rationale": "critic-flagged omission: " + str(o.get("reason", "")),
                      "source": "critic_omission"})
    return {"pass": "C", "model": model, "control_id": ctrl["id"],
            "proposed": len(proposals),
            "mappings": final, "rejected_by_critic":
            [str(x.get("vector_id", "")).upper() for x in verdicts
             if str(x.get("verdict", "")).lower() != "accept"],
            # raw model outputs kept for the error-taxonomy analysis (s271)
            "raw_chars": [len(content), len(content2) if proposals else 0],
            "raw_verdicts": verdicts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--models", default="qwen3.8-27b,gpt-oss-120b")
    ap.add_argument("--passes", default="A,B,C")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--smoke", type=int, default=0, help="only first N controls (smoke test)")
    ap.add_argument("--controls", default="", help="comma-separated control ids (e.g. subset run)")
    ap.add_argument("--k", type=int, default=8, help="Pass B retrieval top-K")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--controls-file", default="", help="alternative controls corpus (default data/controls.json)")
    ap.add_argument("--vectors-file", default="", help="alternative vectors corpus (default data/vectors.json)")
    ap.add_argument("--vector-intro", default="",
                    help="intro line for the vector list in Pass A/C (default: RAND 38-vector text)")
    args = ap.parse_args()

    cfile = args.controls_file or os.path.join(DATA, "controls.json")
    vfile = args.vectors_file or os.path.join(DATA, "vectors.json")
    controls = json.load(open(cfile))
    vectors = json.load(open(vfile))
    if args.controls:
        want = {c.strip() for c in args.controls.split(",") if c.strip()}
        controls = [c for c in controls if c["id"] in want]
        missing = want - {c["id"] for c in controls}
        if missing:
            print(f"WARNING: unknown control ids ignored: {sorted(missing)}", file=sys.stderr)
    if args.smoke:
        controls = controls[:args.smoke]

    run_dir = os.path.join(OUT, args.run_id)
    os.makedirs(run_dir, exist_ok=True)
    now = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime())
    manifest_path = os.path.join(run_dir, "manifest.json")
    prev = {}
    if os.path.exists(manifest_path):
        try:
            prev = json.load(open(manifest_path))
        except (json.JSONDecodeError, OSError):
            prev = {}
    # s279 fix: multiple phases share one run dir (P1 gpt-oss ABCx3, P2 qwen
    # AC, P3 qwen Bx10). Previously each invocation OVERWROTE manifest.json,
    # so it only reflected the last phase and downstream consumers
    # (metrics/validity/consensus) silently dropped the other model. Merge.
    models_union = list(args.models.split(","))
    for m in prev.get("models", []):
        if m not in models_union:
            models_union.append(m)
    passes_union = list(args.passes.split(","))
    for p in prev.get("passes", []):
        if p not in passes_union:
            passes_union.append(p)
    phases = list(prev.get("phases", []))
    phases.append({"started": now, "models": args.models.split(","),
                   "passes": args.passes.split(","), "repeats": args.repeats})
    manifest = {
        "run_id": args.run_id,
        "started": prev.get("started", now), "last_phase_started": now,
        "models": models_union, "passes": passes_union,
        "repeats": args.repeats, "smoke": args.smoke or None,
        "k": args.k, "temperature": args.temperature,
        "corpus": {"controls_file": cfile, "vectors_file": vfile},
        "endpoint": API, "embed_model": EMBED_MODEL,
        "note": ("SMOKE TEST — logistics validation only, results DISCARDED (preexisting)"
                 if args.smoke else "sprint-window experimental run"),
        "phases": phases,
        "status": "running",
    }

    vec_emb = None
    if "B" in args.passes.upper():
        vec_emb = embed([f"{v['name']}\n\n{v['description']}" for v in vectors])
        np.save(os.path.join(run_dir, "vector_embeddings.npy"), vec_emb)
        print(f"embedded {len(vectors)} vectors", flush=True)

    t0 = time.time()
    done = 0
    models = args.models.split(",")
    passes = [p.upper() for p in args.passes.split(",")]
    total = len(models) * args.repeats * len(passes) * len(controls)
    for model in models:
        for rep in range(1, args.repeats + 1):
            for pass_id in passes:
                d = os.path.join(run_dir, model, f"{pass_id}{rep}")
                os.makedirs(d, exist_ok=True)
                for ctrl in controls:
                    f = os.path.join(d, ctrl["id"] + ".json")
                    if os.path.exists(f):
                        # completed cells are skipped; ERROR cells are retried (s271 fix:
                        # previously a failed cell was permanently skipped on re-run)
                        try:
                            with open(f) as fh:
                                _prev = json.load(fh)
                            if "error" not in _prev and _prev.get("mappings") is not None:
                                done += 1
                                continue
                        except Exception:
                            pass
                    t1 = time.time()
                    try:
                        if pass_id == "A":
                            rec = run_pass_a(model, ctrl, vectors, args.temperature,
                                             args.vector_intro or None)
                        elif pass_id == "B":
                            rec = run_pass_b(model, ctrl, vectors, vec_emb, args.k, args.temperature)
                        else:
                            rec = run_pass_c(model, ctrl, vectors, args.temperature,
                                             args.vector_intro or None)
                    except Exception as e:
                        rec = {"pass": pass_id, "model": model, "control_id": ctrl["id"],
                               "error": repr(e)[:300]}
                    with open(f, "w") as fh:
                        json.dump(rec, fh, indent=1)
                    done += 1
                    print(f"[{done}/{total}] {model} {pass_id}{rep} {ctrl['id']}: "
                          f"{len(rec.get('mappings', []))} mappings in {time.time()-t1:.0f}s",
                          flush=True)
    manifest["finished"] = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime())
    manifest["elapsed_s"] = round(time.time() - t0, 1)
    manifest["status"] = "complete"
    with open(os.path.join(run_dir, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    print(f"DONE in {manifest['elapsed_s']}s -> {run_dir}")


if __name__ == "__main__":
    main()
