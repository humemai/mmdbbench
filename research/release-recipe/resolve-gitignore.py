#!/usr/bin/env python3
"""Resolve the .gitignore merge conflict of the 26.10.1 sync: both sides append at the end of the file.
Keeps upstream's added lines FIRST and the fork's results allowlist after them, so the allowlist stays at the end of the file
(a comment in the file says it does). Run from the repository root while the merge is stopped."""

import re
import sys

p = ".gitignore"
s = open(p, encoding="utf-8").read()
m = re.search(r"<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", s, re.S)
if not m or len(re.findall(r"<<<<<<< ", s)) != 1:
    sys.exit("expected exactly one conflict block in .gitignore")
ours, theirs = m.group(1), m.group(2)
print("upstream block kept first:", repr(theirs))
open(p, "w", encoding="utf-8").write(s[: m.start()] + theirs + ours + s[m.end() :])
