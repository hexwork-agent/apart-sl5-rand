#!/usr/bin/env python3
"""Extract full text from RAND RRA2849-1 PDF and locate the Appendix A attack-vector list."""
from pypdf import PdfReader
import re

src = "/opt/data/workspace/scratch/s270_apart/data/RAND_wb.pdf"
out = "/opt/data/workspace/scratch/s270_apart/data/rand_fulltext.txt"

reader = PdfReader(src)
print(f"pages: {len(reader.pages)}")
pages = []
for i, p in enumerate(reader.pages):
    t = p.extract_text() or ""
    pages.append(f"\n===== PAGE {i+1} =====\n{t}")

full = "".join(pages)
with open(out, "w") as f:
    f.write(full)
print(f"total chars: {len(full)}")

# Locate Appendix A / attack vector list
idx = full.find("Detailed List of Attack Vectors")
print(f"'Detailed List of Attack Vectors' at char {idx}")
# Find all occurrences
for m in re.finditer(r"Attack Vectors", full):
    print(f"  'Attack Vectors' at {m.start()}")
    if m.start() > 200000:
        break
