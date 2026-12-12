#!/usr/bin/env python3
"""Count the open markers of every PREREG file, and refuse a registration that grows new ones (humemai/mmdbbench#343).

Each lane registers its cells, client counts, classes, caps and expected answers in a PREREG file before the first real pass, so that no choice is
made after seeing results (#239). A value the design leaves open is written `PLACEHOLDER`, and a statement nobody checked is written `UNVERIFIED`.
The freeze of #343 needs both counts at 0 in every file.

    uv run --no-project python tools/prereg_markers.py              # the table; exit 1 when a count differs from tools/prereg_markers.json
    uv run --no-project python tools/prereg_markers.py --freeze     # exit 1 unless every count is 0 (the check before a freeze commit)
    uv run --no-project python tools/prereg_markers.py --write      # write the counts as the new baseline (a PR that decides a placeholder runs this)
    uv run --no-project python tools/prereg_markers.py --markdown   # the table as markdown (the job summary)

THE COUNT is the number of occurrences of each word in the file, the number #343 printed on 2026-12-06 (the sentence that explains the word counts
once). THE BASELINE (prereg_markers.json) is what the files hold today. A count above it means a new open choice entered a registration: decide it
or write it in the baseline on purpose, in a reviewed diff. A count below it means a placeholder was decided: the baseline must say so, so the number
only falls. A PREREG file with no baseline entry, and an entry with no file, are refused as well.
"""

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
BASELINE = HERE / "prereg_markers.json"
MARKERS = ("PLACEHOLDER", "UNVERIFIED")


def prereg_files(root: Path = EXPERIMENTS) -> list:
    """Every PREREG-*.md under `root`, as paths relative to the repository's experiments directory, sorted. A template (PREREG.md.in) is not one."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("PREREG*.md"))


def count(root: Path = EXPERIMENTS) -> dict:
    out = {}
    for name in prereg_files(root):
        text = (root / name).read_text(encoding="utf-8")
        out[name] = {m: len(re.findall(r"\b%s\b" % m, text)) for m in MARKERS}
    return out


def problems(counts: dict, baseline: dict, freeze: bool = False) -> list:
    out = []
    if freeze:
        out += [f"{name}: {n} {m} left, the freeze needs 0" for name, c in counts.items() for m, n in c.items() if n]
        return out
    for name, c in counts.items():
        if name not in baseline:
            out.append(
                f"{name}: a PREREG file with no entry in prereg_markers.json (run with --write and review the diff)"
            )
            continue
        for m in MARKERS:
            now, was = c[m], baseline[name].get(m, 0)
            if now > was:
                out.append(
                    f"{name}: {now} {m}, the baseline holds {was}: a new open choice entered a registration; decide it, or write it into the baseline on purpose"
                )
            elif now < was:
                out.append(
                    f"{name}: {now} {m}, the baseline still holds {was}: run with --write so the number only falls"
                )
    out += [
        f"{name}: in prereg_markers.json but the file is gone (run with --write)"
        for name in baseline
        if name not in counts
    ]
    return out


def markdown(counts: dict) -> str:
    rows = ["| PREREG file | `PLACEHOLDER` | `UNVERIFIED` |", "|---|---:|---:|"]
    rows += [f"| `{name}` | {c['PLACEHOLDER']} | {c['UNVERIFIED']} |" for name, c in counts.items()]
    total = {m: sum(c[m] for c in counts.values()) for m in MARKERS}
    rows.append(f"| **all {len(counts)} files** | **{total['PLACEHOLDER']}** | **{total['UNVERIFIED']}** |")
    return "\n".join(rows) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--freeze", action="store_true", help="exit 1 unless every count is 0")
    ap.add_argument("--write", action="store_true", help="write the counts as the baseline")
    ap.add_argument("--markdown", action="store_true", help="print the table as markdown")
    ap.add_argument(
        "--root", type=Path, default=EXPERIMENTS, help="the experiments directory (default: the one this file sits in)"
    )
    ap.add_argument("--baseline", type=Path, default=BASELINE)
    args = ap.parse_args(argv)
    counts = count(args.root)
    if not counts:
        print(f"no PREREG file under {args.root}: the check found nothing, which is a failure")
        return 1
    if args.write:
        args.baseline.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {args.baseline} ({len(counts)} files)")
        return 0
    print(markdown(counts))
    found = problems(counts, json.loads(args.baseline.read_text(encoding="utf-8")), args.freeze)
    for line in found:
        print("FAIL " + line)
    if not found:
        print("ok: " + ("every count is 0" if args.freeze else "no count differs from the baseline"))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
