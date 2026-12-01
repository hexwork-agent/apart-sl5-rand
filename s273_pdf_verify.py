#!/usr/bin/env python3
from pypdf import PdfReader
r = PdfReader("/opt/data/workspace/scratch/s270_apart/s273_pdf_test.pdf")
print("pages:", len(r.pages))
t = r.pages[0].extract_text() or ""
print("page1 head:", " ".join(t.split())[:200])
if len(r.pages) > 1:
    t2 = r.pages[1].extract_text() or ""
    print("page2 head:", " ".join(t2.split())[:200])
print("images page1:", len(r.pages[0].images) if hasattr(r.pages[0], "images") else "?")
