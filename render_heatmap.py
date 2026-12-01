#!/usr/bin/env python3
"""
render_heatmap.py — 60 controls x 38 vectors primary/secondary coverage figure (PREEXISTING).
Reads a run dir (out/<run_id>), aggregates PER MODEL: a mapping is consistent for a model
if it appears in >= ceil(half) of that model's (pass x repeat) cells. Cross-model agreement
is a separate metric (agreement.json), not a coloring threshold.
Colors: both models primary=black, one model primary=dark navy, secondary only=mid blue,
none=light. Columns grouped by RAND category; rows in controls.json order.
Usage: python3 render_heatmap.py SMOKE1
"""
import json, os, math, sys, re
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

BOTH_COL = (15, 15, 35)
CTRL_COL = (40, 52, 82)
SEC_COL = (148, 178, 233)
NONE_COL = (245, 246, 250)
CAT_COLS = [(33, 102, 172), (0, 136, 203), (0, 174, 239), (61, 133, 198),
            (109, 141, 190), (175, 185, 203), (89, 83, 95), (143, 149, 158),
            (190, 196, 202)]


def cells_of(run_id):
    run_dir = os.path.join(OUT, run_id)
    models = [d for d in sorted(os.listdir(run_dir))
              if os.path.isdir(os.path.join(run_dir, d)) and d != "metrics"]
    cells = []  # (model, passrep, control_id, mappings)
    for model in models:
        for fn in sorted(os.listdir(os.path.join(run_dir, model))):
            m = re.match(r"([A-C])(\d+)", fn)
            if not m:
                continue
            d = os.path.join(run_dir, model, fn)
            for cf in sorted(os.listdir(d)):
                if not cf.endswith(".json"):
                    continue
                try:
                    rec = json.load(open(os.path.join(d, cf)))
                except json.JSONDecodeError:
                    continue
                cells.append((model, fn, cf[:-5], rec.get("mappings", [])))
    return models, cells


def main(run_id):
    controls = json.load(open(os.path.join(HERE, "data", "controls.json")))
    vectors = json.load(open(os.path.join(HERE, "data", "vectors.json")))
    cat_ids = []
    for v in vectors:
        if v["category_id"] not in cat_ids:
            cat_ids.append(v["category_id"])
    models, cells = cells_of(run_id)

    # s271 fix: consensus threshold = ceil(half of the pass x repeat combos
    # available PER CONTROL) — previously ceil(total cells across ALL controls / 2),
    # which made the threshold unreachable and rendered every cell "none".
    combos = {mod: set() for mod in models}
    for model, pr, _cid, _m in cells:
        combos[model].add(pr)
    need = {mod: math.ceil(len(cs) / 2) for mod, cs in combos.items() if cs}
    need = {mod: (need.get(mod) or 1) for mod in models}

    prim = {mod: defaultdict(int) for mod in models}
    sec = {mod: defaultdict(int) for mod in models}
    for model, _pr, cid, mappings in cells:
        seen = set()
        for m in mappings:
            vid = m.get("vector_id")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            sec[model][(cid, vid)] += 1
            if m.get("mapping_type") == "primary":
                prim[model][(cid, vid)] += 1

    def level(key):
        p1 = sum(1 for mod in models if prim[mod][key] >= need[mod])
        s1 = sum(1 for mod in models if sec[mod][key] >= need[mod])
        if p1 >= 2:
            return "both"
        if p1 == 1:
            return "prim"
        if s1 >= 1:
            return "sec"
        return "none"

    cw, ch = 22, 14
    label_w = 78
    top = 44
    W = label_w + len(vectors) * cw + 12
    H = top + len(controls) * ch + 60
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 9)
        fntb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 10)
    except OSError:
        fnt = ImageFont.load_default()
        fntb = fnt

    col_cat = [v["category_id"] for v in vectors]
    x = label_w
    for j in range(len(vectors)):
        col = CAT_COLS[cat_ids.index(col_cat[j]) % len(CAT_COLS)]
        dr.rectangle([x, top - 12, x + cw - 1, top - 2], fill=col)
        dr.text((x + cw // 2 - 2, top - 11), col_cat[j][:1], fill="white", font=fnt)
        x += cw

    fill = {"both": BOTH_COL, "prim": CTRL_COL, "sec": SEC_COL, "none": NONE_COL}
    for i, c in enumerate(controls):
        y = top + i * ch
        dr.text((4, y + 1), c["id"], fill=(30, 30, 30), font=fnt)
        x = label_w
        for j in range(len(vectors)):
            dr.rectangle([x, y, x + cw - 1, y + ch - 1],
                         fill=fill[level((c["id"], vectors[j]["id"]))])
            x += cw

    ly = H - 40
    for off, (key, lab) in enumerate([("both", "primary, both models"),
                                      ("prim", "primary, one model"),
                                      ("sec", "secondary only"),
                                      ("none", "no mapping")]):
        bx = label_w + off * 145
        dr.rectangle([bx, ly, bx + 16, ly + 10], fill=fill[key])
        dr.text((bx + 20, ly), lab, font=fnt, fill=(30, 30, 30))
    dr.text((4, 4),
            f"SL5 controls (rows) x RAND vectors (cols) — run {run_id} — per-model consensus "
            f"{{" + ", ".join(f"{m}: >={need[m]}/{len(combos[m])}" for m in models) + "}}",
            font=fntb, fill=(20, 20, 60))
    out = os.path.join(HERE, f"heatmap_{run_id}.png")
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "SMOKE1")
