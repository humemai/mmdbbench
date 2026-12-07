<!-- REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed (or ruled out) and verified; then `git worktree remove ~/build-scratch/wt-tb-*` and delete ~/build-scratch/tb-lib. -->
# Bisect of the Cypher variable-length slowdown (prepared 2026-10-23, nothing timed yet)

What: mini stage qMA04 (`../mini-qMA04-20261023/SUMMARY.md`) found, on JDK 25, Cypher `[*1..4] count(DISTINCT b)` p50 0.306 -> 0.407 ms, main 2eed9d4a93 against 26.10.2 e5040d0339: ratio 1.351 [1.330, 1.380], 11 clean pairs (SQL MATCH while/maxDepth about 3% slower, SQL traverse / BFS flat). JDK 21 not run. This folder bisects it on the laptop with `tools/ab.py --noise`: TraverseCost (`../traverse-cost/TraverseCost.java 200000 5 100`, the sweeps' program, sha256 03463ee58ac19a72), JDK 25 and 21, container 3g / -Xmx2g, cores 6-7, ABBA, round 0 dropped, >= 10 clean pairs on the headline figure.

## What is already known (reading only)
- Upstream (ArcadeData/arcadedb, searched 2026-10-23, issues and PRs since 2026-10-01, ruispereira's issues and comments included): **nobody reports this slowdown.** Related: #10557 (open, robfrank, perf follow-up: `count(DISTINCT b)` not fused on the step-based path) and #10548 / PR #10558 (merged 2026-10-22 07:41, newer than main 2eed9d4a93, so mini's B arm does not have it); ruispereira's #10149 is the correctness issue 107b1b2783 fixes. No comment on #10458 or #10149 mentions slowness except the PR's own number below.
- Older laptop sweeps already bracket it: Cypher figure 6d7e4400a3 vs 66e6cadca0 = 1.012 [0.988, 1.019] (flat, 11 pairs; `../regression-sweep-66e6cadca0-20261021/ab/traversecost-jdk25`), a77e4fef37 vs 6d7e4400a3 = 0.759 [0.740, 0.774] (faster: #10063 visited set). So the slowdown is not in 6d7e4400a3 -> 66e6cadca0, and the commits after 66e6cadca0 on main are 6c6d05d406, **107b1b2783**, ba9ec1450c, 890a7f4797, then 3bcf7fb85a .. 2eed9d4a93 (only 890a7f4797 and 107b1b2783 touch MATCH/traversal code). 35e6b44ed2 (#10139 ...) is already inside 6d7e4400a3 and 66e6cadca0, so those two sweeps do not clear it (both contain it); the p3 / p2 pairs below test it.
- 107b1b2783 (#10458, Oct 20) is the prime suspect, and its own PR says so: "3.1 ms without the probe, 5.1 ms with it (+85 ns per vertex reached)" for 40 distinct-endpoint BFS of depth 3 over 22,982 vertices, "the worst case, pure reachability"; the reviewer called +85 ns per vertex "reasonable". TraverseCost's `[*1..4]` count(DISTINCT b) reaches on the order of 10^3 vertices per query (depth 4 from degree 5: 780), so 780 x about 130 ns = 0.10 ms, the size of 0.306 -> 0.407 ms (a model, not a measurement).

## Hypothesis
Per-hop cost grew by one bucket probe per vertex reached, in the distinct-endpoint BFS that `count(DISTINCT b)` over `[*1..4]` uses (`VariableLengthDistinctEndpoints` selects it, `BreadthFirstTraverser` runs it). Lines of 107b1b2783:
- BreadthFirstTraverser, new loop: `final RID rid = entries.next(); if (rid == null || detectCycles && visited.contains(rid)) continue; if (!entries.liveEdge()) continue; final Vertex nextVertex = entries.vertex(rid);` (before: `for (final Vertex nextVertex : getNextVertices(vertex)) ... if (detectCycles && isVisited(nextVertex, visited)) continue;`). The visited test now comes first and skips loading the vertex, but every NEW vertex pays `liveEdge()`.
- GraphTraverser.Neighbours: `public boolean liveEdge() { return resolved != null || GhostEdgeReporter.isLiveEntry(database, entries.getEdgeRID()); }` and a new `Neighbours` plus `getConnectedVertexEntries(...)` iterator per expanded vertex (an allocation per expansion that `getNextVertices` did not have).
- GhostEdgeReporter.edgeRecordExists: `database.getSchema().getBucketByIdIfExists(edgeRid.getBucketId())` (a schema lookup per probe) then `local.isRecordPresent(edgeRid)` (a page access through the transaction, "a cold graph pays one edge page per vertex reached"); `if (edgeRid == null || edgeRid.getPosition() < 0) return true;` is the only early exit (lightweight edges).
- The SQL MATCH while/maxDepth rows (+3%) would be the same probe in `DepthFirstTraverser` (+19) or the 890a7f4797 `MatchGAVFusedStep`; they are small and unattributed.
If true: p1 shows about 1.3 on the Cypher figure on both JDKs (the probe is JIT-independent), p0 shows the same, p3 is the same too (it brackets 107b1b2783 as well) and p2 is flat. A possible fix to propose upstream (only after the bisect holds): cache the bucket per BFS (resolve `getBucketByIdIfExists` once per bucket id, not per vertex), or probe only when the walk emits the vertex, or skip the probe when the database has never recorded a ghost.

## Pairs (`pairs.txt`; ratio is B/A, above 1 = B slower)
| id | A | B | what | builds |
|---|---|---|---|---|
| p1 | 6c6d05d406 | 107b1b2783 | the prime suspect, parent against commit | 2 (local) |
| p0 | 66e6cadca0 | 890a7f4797 | the four commits around it | none (CI jars on disk) |
| p3 | e5040d0339 | 6d7e4400a3 | 26.10.2 against the 6d7e4400a3 build (brackets 35e6b44ed2 and the rest before it) | none (CI jars on disk) |
| p2 | 165aeb7a98 | 35e6b44ed2 | #10139/#10148/#10150/#10152, parent against commit | 2 (local) |

`chain.sh` runs p1, then (only if neither JDK says PRESENT) p0, p3, p2. PRESENT = CI lower bound > 1.10 with >= 10 clean pairs and no collision; FLAT = CI inside 0.95..1.05; anything else (UNCLEAR, collision, < 10 pairs) is rerun once into `ab/<pair>-jdk<J>-ab2` and never reported. PRESENT on one JDK stops the chain: that pair holds the slowdown, and the next bisect step goes inside it (p0 PRESENT with p1 flat: 6c6d05d406, ba9ec1450c, 890a7f4797 are the candidates; they need their own builds via `build.sh`).

## How to run (09:00 KST or later)
```
cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/traversal-bisect-20261023
nohup bash chain.sh > chain.out 2>&1 &        # the whole bisect; resumable: the same command after a pause or a crash
tail -f chain.log                              # one line per verdict
```
Or by hand, one step at a time:
```
NEED_GB=7 JOB_MEM_GB=8 bash ../../tools/quiet_build.sh bash build.sh 6c6d05d406      # job 1, about 5-10 min
NEED_GB=7 JOB_MEM_GB=8 bash ../../tools/quiet_build.sh bash build.sh 107b1b2783      # job 2 (one build per job)
bash run_ab.sh p1 25 > run-p1-jdk25.log 2>&1; bash verdict.sh p1 25                  # then 21
```
- NEED_GB per build: 7 (Maven container `-m 6g`, `-Xmx3g`, `--cpuset-cpus 8-13`, plus 1 GB for git and the docker client); JOB_MEM_GB 8; the two builds run one after the other, never beside a timed round (the quiet flag stops new timed runs while a build runs). Build output: worktrees `~/build-scratch/wt-tb-<sha>`, logs `~/build-scratch/tb-build-<sha>.log`, libraries `~/build-scratch/tb-lib/<sha>/arcadedb-lib` (hard links to jars-66e6cadca0 with only the engine jar replaced; the engine stamp must name the full sha or `build.sh` stops).
- Each timed round holds `~/build-scratch/laptop-timed.lock` (night_lib.sh `night_take` / `night_release`), `night_gate` runs before every run, `NIGHT_DEADLINE` defaults to now + 8 h. Output per pair and JDK: `ab/<pair>-jdk<J>/{old,new}.K.{txt,meta,raw}` (old = A), `ab-verdicts.log` (ab.py per figure), `jars.sha` (pinned engine and program hashes, re-checked on resume), `arms.info`.
- Not in the night queue (it runs by hand after 09:00). The folder name has no `-laptop-2026` part, so the 03:00 nightly would count a live run as queued work and skip its night: finish before 03:00 or rename.
- Untimed dry run (no timing claim; checks plumbing; p0 needs no build): `NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 NIGHT_DRY=1 CORES=14-15 NROUNDS=1 MAXR=1 NIGHT_LOCK=$HOME/build-scratch/tb-dry.lock OUT=$PWD/dry bash ../../tools/quiet_build.sh bash run_ab.sh p0 25`

## Estimates (a model, not a promise)
A run is about 22 s (sweep meta files) plus 5-8 s of container start and javac, plus the gates; a round (two runs) about 1.2-2 min, so 13 rounds about 16-26 min and each +2 top-up about 3-4 min. Per pair and JDK 20-35 min; p1 on both JDKs 40-70 min, plus about 10-20 min for the two builds: **p1 done in about 1 to 1.5 h** from the start. The whole chain if nothing is PRESENT (p1, p0, p3 timed, p2 two more builds and a timed pair): about 3.5-5 h. Anything the night queue or the nightly holds the lock for adds its time.

## Checks done (static only)
`bash -n` on every script; `tools/check_timed_runners.sh` passes (run_ab.sh sources night_lib.sh); `verdict.sh` run on the old sweep logs (flat 1.012 -> FLAT, 0.759 -> FASTER) and on mini's `sw-traversecost-jdk25.log` (1.351 [1.330, 1.380] -> PRESENT); library lookup for p0 and p3 found the CI jars, p1 and p2 report MISSING until built. No JVM, build or timed run was started.

## Addendum 2026-10-23 08:20: current main, PR #10558, probe prototype (p4, p5)
- Main is now 1e0507a522 (upstream fetched; mini measured 2eed9d4a93). #10558 (8648175756, #10548) adds only a Graph Analytical View path (BoundedBreadthFirstSearch, GAVVarLengthExpand, DistinctEndpointCountStep, ExpandPathStep and VarLengthExpand look the view up); GraphTraverser, BreadthFirstTraverser, GhostEdgeReporter are untouched since 107b1b2783 (git log 107b1b2783..1e0507a522 on those paths: only #10463's 6f09585b23, which added the `lastResolved` branch of `liveEdge`). TraverseCost builds no view, so the record walk with the per-vertex probe is still what `[*1..4] count(DISTINCT b)` runs: #10558 does not change the per-vertex probe cost, it only helps queries with a READY view.
- Prototype (branch tb-fix-10458-probe, commit 1a84be32b3): `GraphTraverser.Neighbours.liveEdge` keeps the edge `LocalBucket` in a field of the traverser, resolved once per bucket id instead of `getSchema().getBucketByIdIfExists` per vertex reached; ghosts are still reported and skipped (the page probe `isRecordPresent` and `GhostEdgeReporter.reportSkipped` are the same calls). Anything the cache cannot hold takes the old `isLiveEntry` path.
- p4 = 1e0507a522 (A) against 1a84be32b3 (B); p5 = 6c6d05d406 (A) against 1e0507a522 (B). `chain4.sh` builds, tests (`fixtests.sh`, logs-fixtests/), then runs p4 jdk25, p4 jdk21, p5 jdk25; result lines in chain4.log.
