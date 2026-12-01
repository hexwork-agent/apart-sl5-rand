#!/usr/bin/env python3
"""Find the 9-category list in Chapter 5 and detect vector-title lines in Appendix A."""
import re

full = open("/opt/data/workspace/scratch/s270_apart/data/rand_fulltext.txt").read()

seg = full[46668:58000]
print("==== CH5 real body (46668..58000) ====")
print(seg)
