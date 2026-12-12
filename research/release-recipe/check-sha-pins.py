#!/usr/bin/env python3
"""Local stand-in for zgosalvez/github-actions-ensure-sha-pinned-actions: every `uses:` must be a local path or pinned to a 40-hex SHA."""

import re
import sys

bad = 0
n = 0
for path in sys.argv[1:]:
    for i, line in enumerate(open(path), 1):
        m = re.match(r"\s*(?:-\s*)?uses:\s*([^\s#]+)", line)
        if not m:
            continue
        ref = m.group(1).strip("\"'")
        n += 1
        if ref.startswith("./") or ref.startswith("docker://"):
            continue
        if not re.fullmatch(r"[\w.\-]+/[\w.\-/]+@[0-9a-f]{40}", ref):
            print(f"NOT PINNED {path}:{i}: {ref}")
            bad += 1
print(f"{n} uses: lines checked, {bad} not pinned")
sys.exit(1 if bad else 0)
