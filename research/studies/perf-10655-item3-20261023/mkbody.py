#!/usr/bin/env python3
"""Builds logs/pr-body.md from the job outputs (numbers are parsed, never typed). Exit 1 if a gate fails: tests green on both JDKs, alloc runs present."""
import re, sys, pathlib
N = pathlib.Path(__file__).parent; L = N / "logs"
def counts(j):
    d = (L / f"tests-jdk{j}.done").read_text()
    log = (L / f"tests-jdk{j}.log").read_text()
    m = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)\s*$", log, re.M)
    t = m[-1] if m else None
    ok = "rc=0" in d and "BUILD SUCCESS" in d and t is not None and t[1] == "0" and t[2] == "0"
    return ok, t
res = {}
for j in (21, 25):
    ok, t = counts(j)
    if not ok:
        print(f"JDK {j} tests not green: {t}"); sys.exit(1)
    res[j] = t
tests = re.search(r"^TESTS='(.*)'$", (N / "test_job.sh").read_text(), re.M).group(1).replace(",", ", ")
# alloc: [base JDK 25 run 1] phase=... B_per_scanned_row=..
data = {}
for line in (L / "alloc-summary.txt").read_text().splitlines():
    m = re.match(r"\[(\w+) JDK (\d+) run (\d+)\] (.*)", line)
    for ph, bpr in re.findall(r"phase=(\w+) .*?B_per_scanned_row=([\d.]+)", m.group(4)):
        data.setdefault((m.group(2), ph), {}).setdefault(m.group(1), []).append(float(bpr))
names = {"sql_filtered_scan": "`SELECT count(*) WHERE grp = ?` (parallel SQL scan)", "iterate_type": "`iterateType` loop (one thread)"}
assert len(data) == 4 and all(len(v.get('base',[])) == 2 and len(v.get('head',[])) == 2 for v in data.values()), f'alloc data incomplete: {data}'
rows = []
for (j, ph), v in sorted(data.items(), key=lambda kv: (-int(kv[0][0]), kv[0][1])):
    b, h = v["base"], v["head"]
    bm, hm = min(b), min(h)  # bytes are near-deterministic; show both repeats, compute the change on the first
    rows.append(f"| JDK {j} | {names[ph]} | {' / '.join(f'{x:.1f}' for x in b)} | {' / '.join(f'{x:.1f}' for x in h)} | {(h[0]-b[0]):+.1f} B ({(h[0]-b[0])/b[0]*100:+.1f}%) |")
body = f"""Part of #10655 (item 3 only; item 1 is #10660, item 2, the `Result` for rows the WHERE clause rejects, is not touched here).

`BucketIterator.readSlot` built a bare `RID` per slot, and the record's constructor (`BaseRecord.upgradeRID`) then copied it into a `DatabaseRID`: two objects for one identity on every scanned row. `readSlot` now builds the `DatabaseRID` itself, bound to `recordDatabase`, the same database instance the record is built with, so `upgradeRID` finds a `DatabaseRID` and keeps it. Identity is unchanged: `DatabaseRID` inherits `equals` and `hashCode` from `RID`, and the bound database is the one `upgradeRID` bound before. `upgradeRID` itself is not touched, so every other record constructor behaves as before. The before-read events and the transaction cache lookup in `readSlot` now receive the `DatabaseRID` where they received the bare `RID` (equal to it).

## Tests

New `Issue10655ScanRidTest`: a bucket scan hands out `DatabaseRID`s bound to the record's database, one object per record (`getIdentity()` twice is the same instance), equal to and hashing as the bare `RID` in both directions, the scanned set equals the saved set, and the RIDs resolve with `asDocument()` after the scan; a SQL scan over vertices with one record modified in the open transaction (answered from the transaction cache) keeps its identity; with two databases open, each scan's records are bound to their own database.

Run in docker through `mvn -pl engine -am test`, on this branch's head, on JDK 21 (`maven:3.9-eclipse-temurin-21`) and JDK 25 (`maven:3.9-eclipse-temurin-25`): `{tests}`: {res[21][0]} tests on JDK 21 and {res[25][0]} on JDK 25, {res[21][1]}/{res[25][1]} failures, {res[21][2]}/{res[25][2]} errors, {res[21][3]}/{res[25][3]} skipped.

## Measured

Bytes, not time (no speed claim). One JVM per run (Serial GC, `-Xmx4g`; JDK 25 with `-XX:+UseCompactObjectHeaders`), a 2,000,000-document type, `ThreadMXBean.getTotalThreadAllocatedBytes` over all threads around 30 scans of each kind (60,000,000 scanned rows each), after 3 warm-up scans; two runs per side, listed as run 1 / run 2. "main" is the upstream main of this branch's base, ad9ebddead. The harness and the job scripts are generated from the same run that produced this table.

| JVM | scan | main (B per scanned row) | this branch (B per scanned row) | change (run 1) |
|---|---|---|---|---|
{chr(10).join(rows)}

🤖 Generated with [Claude Code](https://claude.com/claude-code)
"""
(L / "pr-body.md").write_text(body); print(body)
