"""Summarise JvLostRows outputs (datastax/jvector#863 check): one row per file and label (CHECKPOINT = before cleanup(), CLEANUP = right after).

usage: uv run --no-project python parse863.py <dir with src-*.txt> [...]
"""
import re
import sys
from pathlib import Path

LINE = re.compile(r"^(CHECKPOINT|CLEANUP) (\d+) .*? lost=(\d+) .*? recallMean=([0-9.]+) ")
LEVEL = re.compile(r"L(\d+)\{reachedLive=(\d+)/(\d+) ")


def parse(path):
    text = path.read_text()
    head = {}
    for key in ("jvector", "java", "seed", "cleanup", "provider"):
        m = re.search(rf"(?:^|\s){key}=(\S+)", text, re.M)
        head[key] = m.group(1) if m else "?"
    summary = re.search(r"^SUMMARY .*$", text, re.M)
    rows = {}
    for line in text.splitlines():
        m = LINE.match(line)
        if not m:
            continue
        label, n, lost, recall = m.group(1), int(m.group(2)), int(m.group(3)), float(m.group(4))
        l0 = upper = 0
        for lv, reached, total in LEVEL.findall(line):
            gap = int(total) - int(reached)
            if int(lv) == 0:
                l0 = gap
            else:
                upper += gap
        rows.setdefault(label, []).append((n, lost, recall, l0, upper))
    return head, rows, summary.group(0) if summary else None


def main():
    files = sorted(p for d in sys.argv[1:] for p in Path(d).rglob("src-*.txt"))
    if not files:
        sys.exit("no src-*.txt files found")
    print("\t".join(["jdk", "jvector", "seed", "cleanupArg", "label", "checkpoints", "lostWorst", "worstAt", "recallLowest", "lowestAt",
                     "l0UnreachMost", "upperUnreachMost", "allUnreachMost", "lostSum", "summaryCheck", "file"]))
    for f in files:
        head, rows, summary = parse(f)
        if summary is None:
            print(f"# {f.name}: no SUMMARY line (run incomplete)", file=sys.stderr)
        for label in ("CHECKPOINT", "CLEANUP"):
            r = rows.get(label)
            if not r:
                continue
            worst = max(r, key=lambda x: x[1])
            low = min(r, key=lambda x: x[2])
            check = "-"
            if summary:
                key = "lostMost" if label == "CHECKPOINT" else "lostMostAfterCleanup"
                m = re.search(rf" {key}=(\d+)", summary)
                check = "ok" if m and int(m.group(1)) == worst[1] else f"MISMATCH({m.group(1) if m else 'none'})"
            print("\t".join(str(x) for x in [head["java"], head["jvector"][:8], head["seed"], head["cleanup"], label, len(r), worst[1], worst[0],
                                             f"{low[2]:.4f}", low[0], max(x[3] for x in r), max(x[4] for x in r),
                                             max(x[3] + x[4] for x in r), sum(x[1] for x in r), check,
                                             f.name]))


if __name__ == "__main__":
    main()
