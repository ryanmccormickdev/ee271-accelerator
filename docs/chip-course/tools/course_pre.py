#!/usr/bin/env python3
"""Pre-pass for scripts/course.sh: course/NN-*.md on stdin -> pandoc-ready Markdown on stdout.

1. Keep each line of a lecture's header box (Level / You arrive / You leave) on its own line.
2. Escape [ and ] inside image alt text. Alt text like "bus D[7:0]" or "count[1:0]" otherwise
   makes pandoc read part of it as a link, and the figure turns into raw text.
"""
import re, sys

HEADER = re.compile(r"^(> \*\*(Level|Serves|You arrive with|You leave with):.*[^ ])$")

def fix_image(line):
    if not line.lstrip().startswith("!["):
        return line
    end = line.rfind("](")
    start = line.index("![") + 2
    if end <= start:
        return line
    alt = line[start:end]
    alt = re.sub(r"(?<!\\)([\[\]])", r"\\\1", alt)
    return line[:start] + alt + line[end:]

out = []
for line in sys.stdin.read().splitlines():
    line = HEADER.sub(r"\1  ", line)
    out.append(fix_image(line))
sys.stdout.write("\n".join(out) + "\n")
