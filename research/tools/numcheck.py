#!/usr/bin/env python3
"""numcheck.py BODY.md SOURCE_FILE_OR_GLOB...: list the numbers in BODY that appear in none of the SOURCE files (2026-10-10).

Why: numbers copied by hand into an issue comment, a doc or a page can slip (one did: "374 ms" for a source value of 372.9). Run this on the text BEFORE posting; whatever it lists
is either derived (a corpus size, a ratio computed from two sources: check it by hand) or a typo. A source number counts as found at its own spelling, as an integer, and rounded
to 0, 1 or 2 decimals. Ignored: URLs, `code spans`, issue and PR references (4 digits or more without a decimal point), years, and numbers under 3. Exit 1 if anything is listed.
Better still: generate the table from the result files with a script instead of typing it.
"""

import glob
import re
import sys


def tok(s):
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"`[^`]*`", "", s)
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])", s)


body = open(sys.argv[1], errors="ignore").read().split("🤖 Generated")[0]
have = set()
for g in sys.argv[2:]:
    for f in glob.glob(g):
        for x in tok(open(f, errors="ignore").read()):
            v = float(x)
            have |= {x, str(int(v)), str(int(round(v)))} | {
                f"{round(v, d):.{d}f}".rstrip("0").rstrip(".") for d in (1, 2)
            }
miss = sorted(
    {x for x in tok(body) if x not in have and float(x) >= 3 and not re.fullmatch(r"20\d\d|\d{4,}", x)}, key=float
)
print("not found in the sources:", miss if miss else "none")
sys.exit(1 if miss else 0)
