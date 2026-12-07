"""make_prereg.py EIG_MAIN_DIR KIT_SHA256 FROZEN_NOTE: writes the pre-registration comment of the import profile to stdout.
The table of what the last study's collector logs already show is computed here from gc/<size>.<arm>.log and profile.json."""
import json
import re
import sys
from pathlib import Path

main = Path(sys.argv[1])
kit = sys.argv[2]
note = sys.argv[3]
prof = {(p["n"], p["arm"]): p for p in json.loads((main / "profile.json").read_text())}
rows, rest = [], {}
for n in (100000, 400000):
    for arm, label in (("A", "default"), ("B", "`-Xms1g`")):
        log = (main / "gc" / f"{n}.{arm}.log").read_text()
        ms = [float(x) for x in re.findall(r"GC\(\d+\) Pause \w+ GC \([^)]*\) [\d.]+M->[\d.]+M ([\d.]+)ms", log)]
        assert len(ms) == prof[(n, arm)]["gc_lines"], (n, arm, len(ms))
        wall, gc = prof[(n, arm)]["wall_s"], sum(ms) / 1000
        per = (wall - gc) / (6 * n) * 1e6
        rest[(n, arm)] = (per, gc / (6 * n) * 1e6)
        rows.append(f"| {n:,} | {label} | {wall:.1f} | {gc:.1f} | {100 * gc / wall:.1f}% | {per:.1f} |")
r_a = rest[(400000, "A")][0] / rest[(100000, "A")][0]
r_b = rest[(400000, "B")][0] / rest[(100000, "B")][0]

print("""Rules for the profile of the import, the next step I named above, written down before its run. No action is needed.

**Question:** per record, `IMPORT DATABASE` of vertices with edges takes longer at 400,000 vertices than at 100,000 (1.760 times by default and 1.530 with `-Xms1g` in the study above). Where does the extra time go?

**What the collector logs of that study already show** (one untimed import per row, with `-XX:+PrintGC`; a record is a vertex or an edge):

| vertices | start setting | import s | collector pauses s | share of the import | time outside the pauses, µs per record |
| --- | --- | ---: | ---: | ---: | ---: |
""" + "\n".join(rows) + f"""

The time outside the collector pauses grows {r_a:.2f} times per record by default and {r_b:.2f} times with `-Xms1g`, so the collector is not the main part of the growth with the larger start heap.

**Method:** the native library carries no symbols and my laptop's kernel does not allow `perf`, so I cannot sample the stacks of the native import. I profile the JVM wheel of the same release (same engine) with a Java Flight Recorder recording, and run the native import beside it for the collector and CPU time.

<details>
<summary>Rules, host, and checksum</summary>

| point | rule |
| --- | --- |
| cells | native default and native `-Xms1g` (both with `-XX:+PrintGC`); `arcadedb-jvm==26.11.1.post4` on Temurin 25.0.5 with `-Xmx3g`, without and with a JFR `profile` recording (10 ms Java samples, 20 ms native samples) |
| data | the graph shape of the study above (same generator, seed 20261111), 100,000 and 400,000 vertices, 5 edges per vertex, one export file per size, made by the native wheel with default settings and imported by every cell |
| runs | 2 rounds, a fresh process per cell |
| time per record | import wall time divided by 600,000 or 2,400,000 records; the increase is the larger size minus the smaller, in the same round |
| does the JVM profile speak for the growth | only if every JVM ratio (larger over smaller, per record, with and without the recording, both rounds) is at least 1.15; otherwise I say that the JVM wheel does not show it and report the profile for what it is |
| profile | samples of the thread that makes the call, each weighted by its period; each sample goes to one bucket, chosen by the frame nearest the top of the stack that matches: inflate and text decode, JSON parse, record conversion, old id to new id map, index, write-ahead log, page cache and flush, transaction and commit, bucket placement, graph edge lists; and only for a stack with none of these: record serializer, record create and validate, schema lookups, importer loop, other engine code, other. Collector time comes from the collectors' own counters, not from samples |
| what counts as explaining it | a bucket (or the collectors) holds at least half of the increase per record in both rounds; if none does, I report the split and name no cause |
| also reported, as information | vertex phase against edge phase, the engine methods and top frames whose time per record grows most, user and system CPU time, bytes written |
| validity | every imported database of the first round must equal the generator (counts and every property of every record); a wheel or engine that is not the pinned one, or a failed import, is reported and not hidden |
| what it is not | no speed verdict and no advice comes from it; shares from one host and one data shape |
| host | my laptop (Core Ultra X9 388H, 30 GiB, `powersave`, turbo on), the two E cores of one benchmark lane, my editor, browser, and agent sessions held on other cores |

{note}

Kit checksum (sha256 of its `SHA256SUMS`): `{kit}`

</details>""")
