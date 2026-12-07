"""Collect the RESULT lines of the probe runs and print the comparison tables. usage: summarize.py LOGDIR OUTDIR"""

import re
import sys
from pathlib import Path

logdir, outdir = Path(sys.argv[1]), Path(sys.argv[2])
runs = {"base": ["base-1.log", "base-2.log"], "head": ["head-1.log", "head-2.log", "head-3.log"]}
results: dict = {}
raw: dict = {"base": [], "head": []}
tests: dict = {"base": [], "head": []}
for side, names in runs.items():
    for name in names:
        text = (logdir / name).read_text(errors="replace")
        for line in re.findall(r"RESULT\|.*", text):
            raw[side].append(f"{name}: {line}")
            _, case, target, outcome, committed = line.split("|", 4)
            key = (side, case, target)
            if key in results:
                assert case == "simple-statement-batch-dup", key
                assert results[key][1] == committed, (key, results[key], committed)
            results[key] = (outcome, committed)
        for m in re.finditer(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+), Time elapsed.*? in (\S+)", text):
            tests[side].append(f"{name}: {m[5].split('.')[-1]} run={m[1]} failures={m[2]} errors={m[3]} skipped={m[4]}")
    (outdir / f"results-{side}.txt").write_text("\n".join(tests[side] + raw[side]) + "\n")


def cell(side: str, case: str, target: str) -> str:
    outcome, committed = results[(side, case, target)]
    three = [part.strip() for part in committed.split(" / ")]
    assert len(three) == 3, (case, committed)
    value = three[0] if len(set(three)) == 1 else "DIFFER " + committed
    if "42601" in outcome:
        how = "syntax error"
    elif "committing" in outcome:
        how = "err at commit"
    elif "executing" in outcome or "aborted" in outcome:
        how = "err at statement"
    else:
        assert outcome.startswith("ok") or outcome.startswith("first:"), (case, outcome)
        how = "ok"
    if outcome.startswith("ok; new type rows:"):
        how += ", new type rows " + outcome.split(":", 1)[1].strip()
    return f"{value} ({how})"


skip = ("concurrent-", "update-row-", "leaderWrite", "sameConnection", "lag-")
cases = []
for side, case, target in results:
    if side == "head" and not case.startswith(skip) and case not in cases:
        cases.append(case)
leader_differs = []
print("| case | leader (fix) | follower before | follower with fix |")
print("|---|---|---|---|")
for case in cases:
    if results[("base", case, "leader")][1] != results[("head", case, "leader")][1]:
        leader_differs.append(case)
    print(f"| {case} | {cell('head', case, 'leader')} | {cell('base', case, 'follower')} | {cell('head', case, 'follower')} |")
mismatch = [c for c in cases if results[("head", c, "leader")][1] != results[("head", c, "follower")][1]]
print(f"\ncases: {len(cases)}; follower with fix commits differently from leader: {mismatch or 'none'}")
print(f"leader commits differently before and after: {leader_differs or 'none'}")
print()
for side in ("base", "head"):
    for (s, case, target), (outcome, committed) in results.items():
        if s == side and case.startswith(skip):
            print(f"{side} | {case} | {target} | {outcome} | {committed}")
print()
for side in ("base", "head"):
    for line in tests[side]:
        print(side, line)
