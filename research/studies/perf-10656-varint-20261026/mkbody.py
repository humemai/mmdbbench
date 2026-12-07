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
data = {}
for line in (L / "alloc-summary.txt").read_text().splitlines():
    m = re.match(r"\[(\w+) JDK (\d+) run (\d+)\] (.*)", line)
    for ph, bpo in re.findall(r"phase=(\w+) .*?B_per_op=([\d.]+)", m.group(4)):
        data.setdefault((m.group(2), ph), {}).setdefault(m.group(1), []).append(float(bpo))
names = {"iterate_type": "`iterateType` loop (one thread), per scanned row", "sql_filtered_scan": "`SELECT count(*) WHERE grp = ?` (parallel SQL scan), per scanned row",
         "bucket_scan": "`LocalBucket.scan` callback walk, per scanned row", "count_walk": "`LocalBucket.count()` recount walk, per slot",
         "point_lookup": "`lookupByRID(rid, true)`, per lookup"}
order = list(names)
assert len(data) == 10 and all(len(v.get('base', [])) == 2 and len(v.get('head', [])) == 2 for v in data.values()), f'alloc data incomplete: {data}'
rows = []
for j in ("25", "21"):
    for ph in order:
        v = data[(j, ph)]; b, h = v["base"], v["head"]
        rows.append(f"| JDK {j} | {names[ph]} | {' / '.join(f'{x:.1f}' for x in b)} | {' / '.join(f'{x:.1f}' for x in h)} | {(h[0]-b[0]):+.1f} B ({(h[0]-b[0])/b[0]*100:+.1f}%) |")
body = f"""Part of #10656 (the record-header reads of a scan, a point read by RID and the count walk; the other callers of `readNumberAndSize`, the vector index page parsers and the check and repair paths of `LocalBucket`, are not touched here).

`Binary.getUnsignedNumberAndSize()` and `BasePage.readNumberAndSize(int)` return `new long[] { value, size }` on every call, including the single-byte case, and the record header of every slot a scan or a read walks goes through them. This adds the two halves as separate calls that allocate nothing: `Binary.getNumber(int)` and `Binary.getNumberSize(int)`, and `BasePage.readNumber(int)` and `BasePage.readNumberSize(int)`. The size is counted from the bytes of the number (up to the first byte with the high bit clear), so it is exact for 63-bit values, which a value packed with its size into one `long` would not be. The `long[]` forms stay and answer the same; `getUnsignedNumberAndSize` now decodes through `getUnsignedNumber()` and takes the size from the position, so there is one decode loop instead of two.

Callers moved to the new calls: `BucketIterator.readSlot` (the record header of every scanned slot), `LocalBucket.getRecordInternal` (every point read by RID), the callback `LocalBucket.scan`, and the `LocalBucket.count()` walk (which only needs the marker, not the size). Where a method that is not touched still takes a `long[]` (`loadMultiPageRecord`, for a chunk chain), the array is built on that branch only.

## Tests

New `Issue10656VarintAllocationTest`: `Binary.getNumber(int)`, `getNumberSize(int)`, `getNumberAndSize(int)` and `getUnsignedNumberAndSize()` agree for values of every encoded length from 1 to 10 bytes (the test checks the coverage) in both signs, including `Long.MIN_VALUE` and `Long.MAX_VALUE`, and the position after the array form is the size; a number that does not end within the limit fails in every form; the same agreement for `BasePage.readNumber`, `readNumberSize` and `readNumberAndSize` on a page; 200,000 `readNumberAndSize` calls allocate at least 16 bytes each while the same number of `readNumber` plus `readNumberSize` pairs allocate under 4 KB in all (`ThreadMXBean.getThreadAllocatedBytes`, same JVM, results kept in a sink so nothing is scalar-replaced); and a type with records in a page, grown past their page (placeholders), spread over several pages (a 200 KB record) and deleted gives the same set through `iterateType`, `lookupByRID`, `Bucket.scan` and `count()` as was saved.

Run in docker through `mvn -pl engine -am test`, on this branch's head, on JDK 21 (`maven:3.9-eclipse-temurin-21`) and JDK 25 (`maven:3.9-eclipse-temurin-25`): `{tests}`: {res[21][0]} tests on JDK 21 and {res[25][0]} on JDK 25, {res[21][1]}/{res[25][1]} failures, {res[21][2]}/{res[25][2]} errors, {res[21][3]}/{res[25][3]} skipped.

## Measured

Bytes, not time (no speed claim). One JVM per run (Serial GC, `-Xmx4g`; JDK 25 with `-XX:+UseCompactObjectHeaders`), a 2,000,000-document type, `ThreadMXBean.getTotalThreadAllocatedBytes` over all threads around 30 passes of each scan (60,000,000 rows each) and 10 passes over a 100,000-RID sample for the point lookups, after 3 warm-up passes; two runs per side, listed as run 1 / run 2. "main" is the upstream main of this branch's base, 9b7cd9a5eb. The harness (`Alloc10656.java`) and the job scripts are generated from the same run that produced this table.

| JVM | phase | main (B per op) | this branch (B per op) | change (run 1) |
|---|---|---|---|---|
{chr(10).join(rows)}

🤖 Generated with [Claude Code](https://claude.com/claude-code)
"""
(L / "pr-body.md").write_text(body); print(body)
