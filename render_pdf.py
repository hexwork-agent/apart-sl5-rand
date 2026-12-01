#!/usr/bin/env python3
"""s273: markdown-subset -> PDF renderer (fpdf2), Apart report style.

Handles the exact markdown subset used by report_skeleton.md and the final
report: #/##/### headings, paragraphs with **bold**/*italic*/`code`,
- bullet lists (1-2 levels), 1. numbered lists, | tables |, ``` code blocks,
![caption](path) images, --- rules, > blockquotes.

Usage: python3 render_pdf.py input.md -o out.pdf [--title "..."]
Style: A4, Times body 10.5pt, Helvetica headings, zebra tables, Courier code.
"""
import argparse, io, os, re, sys, time
from fpdf import FPDF


def read_bytes(path, tries=10, delay=2.0, timeout=20):
    """Read a file with retries + hard timeout: /opt/data is a 9p/drvfs mount
    (WSL) whose file I/O intermittently STALLS — and SIGALRM cannot interrupt
    a kernel-blocked open() there, so the read runs in a worker thread and we
    join with a timeout. Hung workers are daemon threads (leaked, bounded)."""
    import threading
    for i in range(tries):
        result = {}

        def worker(p=path):
            try:
                with open(p, "rb") as fh:
                    result["data"] = fh.read()
            except Exception as e:  # noqa: BLE001
                result["err"] = e

        th = threading.Thread(target=worker, daemon=True)
        th.start()
        th.join(timeout)
        if "data" in result:
            return result["data"]
        if "err" in result and i == tries - 1:
            raise result["err"]
        time.sleep(delay)
    raise TimeoutError(f"could not read {path} after {tries} attempts")


def write_bytes(path, data, tries=10, delay=2.0, timeout=20):
    """Mirror of read_bytes for writes (9p write stalls)."""
    import threading
    for i in range(tries):
        result = {}

        def worker(p=path, d=data):
            try:
                with open(p, "wb") as fh:
                    fh.write(d)
                result["ok"] = True
            except Exception as e:  # noqa: BLE001
                result["err"] = e

        th = threading.Thread(target=worker, daemon=True)
        th.start()
        th.join(timeout)
        if result.get("ok"):
            return
        if "err" in result and i == tries - 1:
            raise result["err"]
        time.sleep(delay)
    raise TimeoutError(f"could not write {path} after {tries} attempts")


class Report(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("DVSans", "", 8)
        self.set_text_color(120)
        self.cell(0, 8, f"Page {self.page_no()}", align="C")


INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def render_inline(pdf, text, bold=False):
    """Write a paragraph line handling **b** *i* `c` markers with wrapping."""
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            pdf.write(5, text[pos:m.start()])
        tok = m.group(0)
        if tok.startswith("**"):
            pdf.set_font("DVSerif", "B", 10.5)
            pdf.write(5, tok[2:-2])
            pdf.set_font("DVSerif", "", 10.5)
        elif tok.startswith("`"):
            pdf.set_font("DVMono", "", 9)
            pdf.set_fill_color(238, 238, 240)
            pdf.write(5, tok[1:-1])
            pdf.set_fill_color(255, 255, 255)
            pdf.set_font("DVSerif", "", 10.5)
        else:
            pdf.set_font("DVSerif", "I", 10.5)
            pdf.write(5, tok[1:-1])
            pdf.set_font("DVSerif", "", 10.5)
        pos = m.end()
    if pos < len(text):
        pdf.write(5, text[pos:])


def para(pdf, text):
    pdf.set_font("DVSerif", "", 10.5)
    pdf.set_text_color(20)
    render_inline(pdf, text)
    pdf.ln(7)


def heading(pdf, level, text):
    sizes = {1: 16, 2: 13, 3: 11.5}
    pdf.ln(4)
    pdf.set_font("DVSans", "B", sizes[level])
    pdf.set_text_color(10)
    pdf.cell(0, 9, text, new_x="LMARGIN", new_y="NEXT")
    if level == 2:
        pdf.set_draw_color(60, 60, 60)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)
    pdf.ln(1)


def bullet(pdf, text, depth):
    pdf.set_x(pdf.l_margin + 6 * depth)
    pdf.set_font("DVSerif", "", 10.5)
    pdf.set_text_color(20)
    pdf.cell(5, 5, chr(8226))
    render_inline(pdf, text)
    pdf.ln(6.2)


def numbered(pdf, text, n):
    pdf.set_x(pdf.l_margin)
    pdf.set_font("DVSerif", "", 10.5)
    pdf.set_text_color(20)
    pdf.cell(7, 5, f"{n}.")
    render_inline(pdf, text)
    pdf.ln(6.2)


def code_block(pdf, lines):
    pdf.set_fill_color(244, 244, 246)
    pdf.set_text_color(30)
    pdf.set_font("DVMono", "", 8.5)
    for ln in lines:
        if pdf.get_y() > 265:
            pdf.add_page()
        pdf.set_x(pdf.l_margin + 3)
        pdf.cell(0, 4.4, ln[:160], fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


def table(pdf, rows):
    """rows: list of lists of cell strings; first row = header. Cells wrap."""
    ncols = max(len(r) for r in rows)
    avail = pdf.w - pdf.l_margin - pdf.r_margin
    weights = [max(6, min(40, len(r[0]))) for r in rows[:1]] or [10] * ncols
    while len(weights) < ncols:
        weights.append(10)
    tot = sum(weights)
    widths = [max(20, avail * w / tot) for w in weights]
    scale = avail / sum(widths)
    widths = [w * scale for w in widths]
    h = 5.0
    x0 = pdf.l_margin

    def draw_row(row, header):
        if header:
            pdf.set_font("DVSans", "B", 8)
        else:
            pdf.set_font("DVSans", "", 8)
        pdf.set_fill_color(232, 236, 240) if header else None
        pdf.set_text_color(10 if header else 25)
        # compute wrapped line counts
        cells_lines = []
        for i in range(ncols):
            cell = row[i] if i < len(row) else ""
            cells_lines.append(pdf.multi_cell(widths[i] - 2, h, cell,
                                              dry_run=True, output="LINES") or [""])
        nlines = max(len(cl) for cl in cells_lines)
        row_h = nlines * h + 2.0
        if pdf.get_y() + row_h > 278:
            pdf.add_page()
        y0 = pdf.get_y()
        if header:
            pdf.set_fill_color(232, 236, 240)
        for i in range(ncols):
            pdf.set_font("DVSans", "B" if header else "", 8)
            pdf.set_text_color(10 if header else 25)
            pdf.set_fill_color(232, 236, 240) if header else None
            pdf.set_x(x0)
            x = x0
            for j in range(i):
                x += widths[j]
            pdf.multi_cell(widths[i], h, cells_lines[i][0] if len(cells_lines[i]) == 1
                           else " ".join(cells_lines[i]),
                           border=1, fill=True, new_x="RIGHT", new_y="TOP")
        pdf.set_y(y0 + row_h)

    draw_row(rows[0], header=True)
    for row in rows[1:]:
        draw_row(row, header=False)
    pdf.ln(2)


def image(pdf, path, caption):
    try:
        data = read_bytes(path)
    except Exception:
        para(pdf, f"[MISSING IMAGE: {path}]")
        return
    w, h = 0, 0
    try:
        from PIL import Image as PILImage
        im = PILImage.open(io.BytesIO(data))
        w, h = im.size
    except Exception:
        pass
    maxw = pdf.w - pdf.l_margin - pdf.r_margin
    if w and h:
        disp_w = min(maxw, maxw * 0.92)
        disp_h = disp_w * h / w
        if disp_h > 120:
            disp_h = 120
            disp_w = disp_h * w / h
    else:
        disp_w, disp_h = maxw * 0.92, 90
    y0 = pdf.get_y()
    if y0 + disp_h + 10 > 280:
        pdf.add_page()
    pdf.image(io.BytesIO(data), x=(pdf.w - disp_w) / 2, y=pdf.get_y(), w=disp_w, h=disp_h)
    pdf.set_y(pdf.get_y() + disp_h + 1)
    pdf.set_font("DVSans", "I", 8.5)
    pdf.set_text_color(80)
    pdf.cell(0, 5, caption, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20)
    pdf.ln(2)


def md_to_pdf(md_path, out_path, title):
    """Render and write; returns (out_path, size_bytes). PDF is built in memory
    first, then written with stall-tolerant I/O."""
    pdf = _build_pdf(md_path, title)
    buf = io.BytesIO()
    pdf.output(buf)
    data = buf.getvalue()
    write_bytes(out_path, data)
    return out_path, len(data)


def _build_pdf(md_path, title):
    pdf = Report(format="A4")
    pdf.set_margins(20, 16, 20)
    FD = "/usr/share/fonts/truetype/dejavu"
    # core fonts lack Unicode (— etc.) -> DejaVu TTFs; no serif/sans oblique
    # available, so "I" maps to regular (style fallback, no crash)
    for fam, reg, bold in [("DVSerif", "DejaVuSerif", "DejaVuSerif-Bold"),
                           ("DVSans", "DejaVuSans", "DejaVuSans-Bold")]:
        pdf.add_font(fam, "", f"{FD}/{reg}.ttf")
        pdf.add_font(fam, "B", f"{FD}/{bold}.ttf")
        pdf.add_font(fam, "I", f"{FD}/{reg}.ttf")
        pdf.add_font(fam, "BI", f"{FD}/{bold}.ttf")
    pdf.add_font("DVMono", "", f"{FD}/DejaVuSansMono.ttf")
    pdf.add_font("DVMono", "B", f"{FD}/DejaVuSansMono-Bold.ttf")
    pdf.add_font("DVMono", "I", f"{FD}/DejaVuSansMono-Oblique.ttf")
    pdf.add_font("DVMono", "BI", f"{FD}/DejaVuSansMono-BoldOblique.ttf")
    pdf.add_page()
    pdf.set_font("DVSans", "B", 18)
    pdf.set_text_color(5)
    pdf.multi_cell(0, 8, title, align="C")
    pdf.ln(3)

    lines = read_bytes(md_path).decode("utf-8").splitlines()
    i, n = 0, len(lines)
    num = 0
    while i < n:
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            block = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            code_block(pdf, block)
            continue
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    i += 1
                    continue
                rows.append(cells)
                i += 1
            if rows:
                table(pdf, rows)
            continue
        m = re.match(r"^!\[(.*?)\]\((.*?)\)$", s)
        if m:
            image(pdf, m.group(2), m.group(1))
            i += 1
            continue
        if s.startswith("### "):
            heading(pdf, 3, s[4:])
        elif s.startswith("## "):
            heading(pdf, 2, s[3:])
        elif s.startswith("# "):
            heading(pdf, 1, s[2:])
        elif s == "---":
            pdf.ln(2)
        elif re.match(r"^- ", s):
            bullet(pdf, s[2:], 0 if not ln.startswith("  ") else 1)
        elif m2 := re.match(r"^(\d+)\.\s+(.*)$", s):
            numbered(pdf, m2.group(2), int(m2.group(1)))
        elif s.startswith("> "):
            pdf.set_x(pdf.l_margin + 6)
            pdf.set_font("DVSerif", "I", 10.5)
            render_inline(pdf, s[2:])
            pdf.ln(7)
        else:
            # paragraph: merge consecutive non-structural lines
            buf = [s]
            j = i + 1
            while j < n:
                s2 = lines[j].strip()
                if (not s2 or s2.startswith(("#", "|", "```", "!", ">", "- "))
                        or re.match(r"^\d+\.\s", s2) or s2 == "---"):
                    break
                buf.append(s2)
                j += 1
            para(pdf, " ".join(buf))
            i = j
            continue
        i += 1
    return pdf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", "--out", dest="out", required=True)
    ap.add_argument("--title", default="Report")
    args = ap.parse_args()
    out, size = md_to_pdf(args.input, args.out, args.title)
    print(f"wrote {out} ({size} bytes, {os.path.abspath(out)})")


if __name__ == "__main__":
    main()
