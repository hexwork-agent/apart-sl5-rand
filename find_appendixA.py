#!/usr/bin/env python3
"""Locate Appendix A (Detailed List of Attack Vectors) in the RAND full text and dump it."""
import re

full = open("/opt/data/workspace/scratch/s270_apart/data/rand_fulltext.txt").read()

# Appendix A spans from the first running header (~111996) to Appendix B start (227475).
# Find exact Appendix B boundary.
bhits = [m.start() for m in re.finditer(r"Detailed Benchmark Systems", full) if m.start() > 200000]
print("Appendix B heading hits (late):", bhits)
end = bhits[0] if bhits else 227475
# Appendix A start: back up from first running header to the title page
first_hdr = 111996
s2 = max(0, first_hdr - 2000)
span = full[s2:end]
open("/opt/data/workspace/scratch/s270_apart/data/rand_appendixA_full.txt", "w").write(span)
print(f"saved rand_appendixA_full.txt: {s2}..{end} ({len(span)} chars)")
print("---- first 1200 chars ----")
print(span[:1200])
