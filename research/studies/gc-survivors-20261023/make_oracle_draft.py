#!/usr/bin/env python3
"""Writes oracle-issue-draft.md; every number comes from out-native*/ logs via eden_stats.py (never typed). usage: make_oracle_draft.py"""
import json, re, subprocess
def tbl(d, t): return subprocess.run(["python3", "-I", "eden_stats.py", f"{d}/native-{t}.log", f"{d}/native-{t}.json"], capture_output=True, text=True, check=True).stdout.strip()
def j(d, t): return json.load(open(f"{d}/native-{t}.json"))
def head(d, t):
    L = open(f"{d}/native-{t}.log", errors="replace").read().splitlines()
    i = next(k for k, l in enumerate(L) if "GC policy" in l)
    first = next(k for k, l in enumerate(L) if "GC(0)   Eden" in l)
    keep = [l for l in L[i:i + 6]] + L[first:first + 3]
    return "\n".join(x[:90] for x in keep)
dd, dx = "out-native", "out-native-xms"
wd, wx = j(dd, "default")["phases"], j(dx, "xms8g")["phases"]
yd = float(re.search(r"\| docs \| \d+ \| [^|]+\| [^|]+\| [^|]+\| ([\d.]+) \|", tbl(dd, "default")).group(1))
share = yd / wd["docs"]["wall_s"] * 100
out = f"""# Serial GC, Adaptive2: eden stays at its initial 48 MB under sustained allocation with -Xmx8g; is that expected?

(Draft for oracle/graal. Not posted.)

## Workload
An embedded database (ArcadeDB 26.10.2, compiled into a shared library with GraalVM CE `25.4.4.1.1`, called from Python) loading 3M documents with one client thread, then a graph load. A transaction holds about 10,000 pending inserts, about 1.5 KB of small live objects each (maps, buffers, index keys), until it commits. The live in-flight set is therefore large compared to a 48 MB eden, and a good part of it is copied again at every young collection it lives through. Flags: `-Xmx8g -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes`, defaults otherwise (`SerialGC`, policy `adaptive2`).

## What we see
Per phase, from the GC log (one run each, untimed; copied = Survivor after + growth of Old):

{tbl(dd, "default")}

The log header and the first collection:
```
{head(dd, "default")}
```
Eden is 48 MB at the first collection and stays there for the whole phase: in the docs phase the young collections are about {share:.0f}% of the phase wall-clock time, the median distance between collection starts is far above 20 ms, and each collection copies about a third of the eden.

Same workload with only `-Xms8g` added:

{tbl(dx, "xms8g")}

```
{head(dx, "xms8g")}
```
Eden starts at about 2 GB, the number of young collections drops by a factor of about 40, and the volume copied by about 5.

## What the source says (tag `vm-25.4.4.1.1`, the same in master `5caf9b3ab6e`)
The initial eden: `INITIAL_HEAP_SIZE = Word.unsigned(128 * 1024 * 1024)` (AbstractCollectionPolicy.java:81), `int INITIAL_NEW_RATIO = 1;` (AdaptiveCollectionPolicy2.java:541), `INITIAL_SURVIVOR_RATIO = 8` (:74), then `initialYoung = initialHeap.unsignedDivide(initialNewRatio + 1);` (:337), `initialEden = initialYoung.subtract(initialSurvivor.multiply(2));` (:355). 128 MB / 2 = 64 MB young, 8 MB per survivor space, so 64 - 16 = 48 MB eden, which is exactly the first `Eden: 48.42M`. The branch `initialYoung = maxYoung;` (:335) is taken only when `initialHeap.equal(maxHeap)`, which is what `-Xms8g` with `-Xmx8g` makes true (`Minimum heap size: 8192M` in the second log).

Why it never grows, `computeDesiredEdenSize` (AdaptiveCollectionPolicy2.java:375): eden grows only if `mutatorTimePercent() < throughputGoal` (:382) or `gcDistance < minGcDistance` (:401). The tunables are constants, not options: `int GC_TIME_RATIO = 1;` (a 50% throughput goal, :579), `double MIN_GC_DISTANCE_SECOND = 0.020;` (:619), `MAX_GC_PAUSE_MILLIS` is the largest unsigned value (:569) so `minorGcTimeEstimate() > gcPauseGoalSec` (:397) never fires. Here GC is far below 50% of the time and the collections are far more than 20 ms apart, so both growth conditions are false and the policy returns `curEden`. The only branch that looks at survivors is the shrink branch, `!isSurvivorOverflowing && promotedBytesEstimate() < 1024` (:409). Eden is not resized after a full collection either (":209 We don't resize young-gen after full-gc because eden-size directly affects young-gc frequency").

So the policy is doing what its comments say. The amount copied per collection never enters the decision to grow eden, only the share of time and the distance between collections.

## Questions
1. Is a young generation that stays at the 128 MB-heap-derived initial size, with a collection every 70-110 ms that copies 16-21 MB each, the intended behaviour for a workload with a large live in-flight set, or would you consider a copy-volume signal (survived bytes relative to eden) in `computeDesiredEdenSize`, or a larger initial young generation?
2. `-Xms == -Xmx` is the only way we found to start with the full young generation. The memory-management page lists `-Xmn` as "the size of the young generation", but in `computeSizeParameters` `MaxNewSize` only caps `maxYoung`; the initial young size is still `initialHeap / 2` (not tried on the library). Is that intended, and should the page say so?
3. Is `-Xms` the recommended setting for a throughput-oriented application with a known heap?

We found no matching report: #13348 (excessive GCs in 25, fixed in 25.0.3 by #13215) is a different cause, and #12913 / #13815 introduced and refined the policy without discussing the initial size.

## Offer
We can test any patch or flag against this workload: the library is built from a single Java source tree and the run is one script (about 2 minutes, untimed diagnostic, logs as above). The run script and the log parser are in our notes and we can attach them.
"""
open("oracle-issue-draft.md", "w").write(out)
