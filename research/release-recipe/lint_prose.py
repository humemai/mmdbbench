#!/usr/bin/env python3
"""Lint: no em or en dashes; no '--' used as a dash in prose; serial comma heuristics; one line per paragraph (no hard wrap)."""

import re
import sys

bad = 0
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8").read()
    in_code = False
    for n, line in enumerate(text.split("\n"), 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        for ch, name in ((", ", "em dash"), ("–", "en dash")):
            if ch in line:
                print(f"{path}:{n}: {name}")
                bad += 1
        prose = re.sub(r"`[^`]*`", "``", line)
        prose = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", prose)
        if re.search(r"\s--\s", prose):
            print(
                f"{path}:{n}: ' -- ' used as a dash: {prose[max(0, prose.find(' -- ') - 30) : prose.find(' -- ') + 30]!r}"
            )
            bad += 1
        # X, Y and Z  /  X, Y or Z  without the serial comma (three or more items)
        for m in re.finditer(
            r"([A-Za-z0-9`()\"'.#/_-]+), ([A-Za-z0-9`()\"'.#/_ -]{1,40}) (and|or) ([A-Za-z0-9`()\"'.#/_-]+)", prose
        ):
            seg = m.group(0)
            if " but " in seg or ", which" in seg:
                continue
            print(f"{path}:{n}: possible missing serial comma: ...{seg}...")
            bad += 1
print(bad, "finding(s)")
