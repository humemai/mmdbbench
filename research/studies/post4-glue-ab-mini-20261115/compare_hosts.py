#!/usr/bin/env python3
"""compare_hosts.py PR [MINI_SCORE_MD]: the laptop's and the mini's ab-score.md of one post4 candidate side by side, per figure: role, B/A and verdict on each host, and whether they agree.

Reads repros/post4-glue-ab-laptop-20261114/cand-<PR>/ab-score.md (the laptop) and, by default, repros/post4-glue-ab-mini-20261115/cand-<PR>/ab-score.md (copied back from the mini).
Prints a table and a one-line count: same verdict word, same direction (both below 1 or both above 1, ignoring SAME/UNRESOLVED/WEAK/INVALID), different. It never averages the two hosts.
Run: uv run --no-project python -I compare_hosts.py 390
"""
import re
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
PR = sys.argv[1]
LAPTOP = BENCH / "post4-glue-ab-laptop-20261114" / f"cand-{PR}" / "ab-score.md"
MINI = Path(sys.argv[2]) if len(sys.argv) > 2 else BENCH / "post4-glue-ab-mini-20261115" / f"cand-{PR}" / "ab-score.md"


def figures(path):
    out, aa_notes = {}, []
    for line in path.read_text().splitlines():
        if not line.startswith("| ") or line.startswith("| figure") or line.startswith("|---"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) == 11 and re.match(r"^[nj]_", c[0]):
            out[c[0]] = {"role": c[1], "pr": c[2], "ratio": c[6], "aa": c[8], "verdict": c[9], "note": c[10]}
    return out


def ratio(x):
    m = re.match(r"([\d.]+)", x.get("ratio", ""))
    return float(m.group(1)) if m else None


L, M = figures(LAPTOP), figures(MINI)
rows, counts = [], {"same verdict": 0, "same direction": 0, "different": 0, "one host only": 0}
for fig in sorted(set(L) | set(M)):
    a, b = L.get(fig), M.get(fig)
    if not (a and b):
        counts["one host only"] += 1
        rows.append(f"| {fig} | {(a or b)['role']} | {a['ratio'] if a else '-'} {a['verdict'] if a else '-'} | {b['ratio'] if b else '-'} {b['verdict'] if b else '-'} | one host only |")
        continue
    if a["verdict"] == b["verdict"]:
        kind = "same verdict"
    else:
        ra, rb = ratio(a), ratio(b)
        side = lambda r: None if r is None else (r < 1) - (r > 1)  # noqa: E731
        weak = {"SAME", "UNRESOLVED", "WEAK", "INVALID"}
        kind = "same direction" if a["verdict"] not in weak and b["verdict"] not in weak and side(ra) == side(rb) else "different"
    counts[kind] += 1
    rows.append(f"| {fig} | {a['role']} | {a['ratio']} {a['verdict']} | {b['ratio']} {b['verdict']} | {kind} |")
print(f"# PR #{PR}: laptop (E cores 6,7, turbo on) against mini (P threads 4,6, turbo off), B/A of the median per-round ratios [95% CI]")
print("| figure | role | laptop | mini | agreement |")
print("|---|---|---|---|---|")
print("\n".join(rows))
print()
print(", ".join(f"{k} {v}" for k, v in counts.items()))
