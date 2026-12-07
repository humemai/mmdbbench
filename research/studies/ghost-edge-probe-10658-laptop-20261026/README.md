<!-- REMOVE WHEN: the table of this study is posted on ArcadeData/arcadedb#10658 (or that issue is fixed or closed) and the verdict is folded into DECISIONS; then `git worktree remove ~/build-scratch/wt-gp-9b7cd9a5eb ~/build-scratch/wt-gp-9b7cd9a5eb-off` and delete ~/build-scratch/gp-lib. PREPARED 2026-10-26, NOT STARTED until the queue line `ghost-edge-probe-10658-laptop-20261026 OUT=ab` is in laptop-night-queue-20261022/queue.txt (the parent adds it). -->
# What does #10458's ghost-edge probe cost real graph workloads? (ArcadeData/arcadedb#10658, prepared 2026-10-26, nothing timed yet)

## Question and what it decides
Question: #10458 (`107b1b2783`, 2026-10-20) made the Cypher variable-length walks check the edge record of every newly reached vertex (`GraphTraverser.Neighbours.liveEdge` -> `GhostEdgeReporter.isLiveEntry` -> `getBucketByIdIfExists` + `LocalBucket.isRecordPresent`), so a dangling adjacency entry is skipped (#10149). Our issue #10658 (open, 0 comments) measured one query shape: `[*1..4] count(DISTINCT b)` on 200,000 vertices with 5 uniform random edges each, B/A 1.334 [1.303, 1.348] on JDK 25 (parent `6c6d05d406` against the commit). That is a worst case: pure reachability, uniform graph, one shape. How much of the queries an agent-memory application actually runs does the probe slow down, and by how much?

WHAT IT DECIDES: the table we post on #10658 for the maintainers: per query shape, is the probe a regression worth a fix before 26.11.1 (shapes that cost more than 10%), a small cost (3% to 10%), or noise (not measurable). Nothing else changes here: this study measures only. It does NOT propose, branch, push or open a PR upstream (the probe-off build is a local throwaway, `probe-off.patch` documents it).

Read first (nothing duplicated): `../traversal-bisect-20261023/` (bisect to 107b1b2783, README + `issue-10658.md`), `../traverse-cost/TraverseCost.java` (the one-shape program), the issue text, `git show 107b1b2783` and `git log 107b1b2783~1..upstream/main` on the probe's files (`GhostEdgeReporter.java`, `GraphTraverser.java`, `BreadthFirstTraverser.java`, `DepthFirstTraverser.java`: only `6f09585b23` (#10463, the `lastResolved` branch) touched them since). Call sites of the probe on main `9b7cd9a5eb`: `BreadthFirstTraverser` (3 sites, lines 195, 217, 290), `DepthFirstTraverser` (1), `GraphTraverser` (1, line 176), `AbstractPathProcedure` (1, the `path.*` procedures), all through `isLiveEntry`. SQL `TRAVERSE`, SQL `MATCH ... while/maxDepth` and `shortestPath()` load the edge themselves and only call `GhostEdgeReporter.reportSkipped` on a `RecordNotFoundException`; they are controls here (the nightly sweep saw SQL MATCH while/maxDepth about 3% slower and TRAVERSE flat, unexplained). #10558's Graph Analytical View path does not apply (no view is created).

## Arms (ratios are compared arm / A; < 1 means the compared arm is faster)
| arm | what | built from |
|---|---|---|
| A (reference) | upstream main `9b7cd9a5eb` (2026-10-25), probe present | clean worktree `~/build-scratch/wt-gp-9b7cd9a5eb`, `build.sh A` |
| B | the same commit with the probe skipped: `GhostEdgeReporter.isLiveEntry` returns true at every call site (`probe-off.patch`, 3 lines). The rest of #10458 stays in B (the `Neighbours` iterator, visited-test first, `lastResolved`), so B/A isolates the probe itself (bucket lookup + page read), not the whole commit | `~/build-scratch/wt-gp-9b7cd9a5eb-off`, `build.sh B` |
| Z | A again (the same library directory): the A/A control of every figure | - |
Ratio per figure = B/A (probe-off over probe-on). < 1 means the probe costs time. COST = A/B = 1/ratio, reported as the interval [1/hi, 1/lo] of the ratio's 95% CI. Arm order per workload and round: `ABZ` rotated by round/2 positions and reversed on odd rounds (ABBA-style; each pair of arms in both orders in every block of 6 rounds). Both libraries are `jars-d9faba8ca3/arcadedb-lib` (the CI build of the last commit that touched `engine/src/main`, same engine source as `9b7cd9a5eb`) with only the engine jar replaced by the one built here; main's pom has four patch-level dependency bumps after that commit (lz4-java 1.12.1, micrometer 1.17.2 and tracing 1.7.2, jboss-threads 3.11.1) that are NOT in the libraries: the same older jars run in all three arms.

## Pinned inputs (checked by `run_ab.sh` at every start: `SHA256SUMS`, `DEPS_SHA`, `ab/pins.txt`)
- Engine source: upstream main `9b7cd9a5ebc52b8f0dfdf11b21cf2c22d7382050` (2026-10-25 09:29 -0700, `chore: CITATION.cff ...`; its engine/src/main is that of `d9faba8ca3`). Worktrees `~/build-scratch/wt-gp-9b7cd9a5eb` (A) and `...-off` (B, patch applied by build.sh).
- `probe-off.patch` sha256 1d91ee3a9fe350284ad131525dd8a8d913ea7608641ea2e7db0cbbed90a94775 (`GhostEdgeReporter.isLiveEntry` returns true; the two jars differ in exactly `GhostEdgeReporter.class` and `arcadedb.properties`, checked by unzip + diff -r).
- Engine jar A 3860697abbb492c3cbe8259767b0506b66ca022d28de566b3e6683a1da63b9ca; engine jar B 538a4b89d2b83e965b475ab6672589c0254d42b2d43d3b2967def281a15237e6; `DEPS_SHA` 506c434e794f09964110b00711f60881637f48fea1448a4e8064a1a7812e7cf6 (sha256 of the sha256sum list of the non-engine jars of `jars-d9faba8ca3/arcadedb-lib`, hard-linked into both libraries).
- `GhostProbe.java` sha256 36fb7b85c6d76fc40f3ff39336b614c40abbdb8d8066b8eb2f1f4c80b0e61355; `run1.sh` (local copy) ac0e6bd4fa3e18fb89b2a5994a96f27623469d4d0658cbf3a626e495ca153e84; datasets are generated (seeds: structure `Random(3)`, degrees `Random(11)`, starts `Random(7)`); image `eclipse-temurin:25-jdk` sha256:97014c4b396021f9d (the run header of every run also records it).
- Every file of this folder that runs is in `SHA256SUMS`.

## Workload (`GhostProbe.java`, docker `eclipse-temurin:25-jdk`, G1 default, `-Xmx2g` in a 3g container, cores 6,7 timed / 14,15 dry, as the sweeps' `run1.sh`; `-XX:+UseCompactObjectHeaders` is run1.sh's default on 25)
One fresh JVM per run. Fixed-seed database built through the engine API, closed and reopened (a fresh page cache), then the 15 query shapes in a fixed order, each: WARM-UP discarded (at least one pass of the 100 start vertices and at least 3 s), then whole passes over the 100 starts until at least 200 queries AND at least 6 s of query time; the figure is the mean ms per query of that timed phase (`RESULT <graph>.<shape> <ms> ms n=<queries>`). Starts are `Random(7)` vertex ids, one 100-id list per run, the same in every run.

Graphs (two workloads, "wl"): `am` agent-memory-like: 100,000 vertices `V(id LONG unique-indexed, kind k0..k4)`, out-degree Pareto (alpha 1.5, scale found by bisection so that the mean after the cap of 3000 is 5.0, seed 11), preferential targets (index = n u^2: hubs with in-degree in the thousands), 60% edges of type E, 40% of type R; about 500,000 edges. `dn` dense: 30,000 vertices, exactly 40 random outgoing edges each (about 1.2 million), same types. Structure seed 3.

Query shapes (all start at `(a:V {id: $id})`, an index lookup; "x" = the single column):
| shape | query | probe on its path? |
|---|---|---|
| `hop1` | `-[:E]->(b) RETURN b.id` (rows) | no (control: fixed hop, ExpandAll) |
| `hop2` | `-[:E]->(m)-[:E]->(b) RETURN count(DISTINCT b)` | no (control) |
| `vl2` `vl4` `vl6` | `-[*1..k]->(b:V) RETURN count(DISTINCT b)` | yes (distinct-endpoint BFS); `vl4` is the issue's shape |
| `vl4typed` | `-[:R*1..4]->(b) RETURN count(DISTINCT b)` | yes |
| `vl4where` | `-[*1..4]->(b) WHERE b.kind = 'k1' RETURN count(DISTINCT b)` | yes (a WHERE on the end node) |
| `vl3rows` | `-[*1..3]->(b) RETURN DISTINCT b.id` (rows) | yes |
| `vl3limit` | same with `LIMIT 10` | yes |
| `vl2both` | `-[*1..2]-(b) RETURN count(DISTINCT b)` (undirected) | yes |
| `pathcount3` | `-[*1..3]->(b) RETURN count(b)` (path enumeration) | yes (DepthFirstTraverser) |
| `shortest` | `MATCH p = shortestPath((a:V {id: $s})-[*..6]->(b:V {id: $t})) RETURN length(p)` (100 fixed pairs) | unknown: the run shows |
| `sqltraverse` | `SELECT count(*) FROM (TRAVERSE out() FROM ? MAXDEPTH d) WHERE $depth >= 1` (d = 4 am, 2 dn) | no (control, as in TraverseCost) |
| `sqlmatch` | `MATCH {type: V, where: (id = :id)}.out(){while: ($depth < d), where: ($depth > 0), as: b} RETURN DISTINCT b` counted | no (control; the sweep saw +3%) |
| `sqlshort` | `SELECT shortestPath(?, ?, 'OUT')` (the same 100 pairs) | no (control) |
The dense graph saturates a variable-length hop from depth 3 on (about 26,000 of 30,000 vertices reached): `vl4` and `vl6` there are the maximum-cost regime; `am` is the realistic mix of cheap and expensive starts.

CHECK conditions (a run that did nothing is void): `CHECK ok <wl>` is printed only if all 15 shapes ran without an exception and each returned rows for at least one start; `run_ab.sh` stops (exit 1) after 3 runs in a row without it, and `score.py` ignores a run without it. ANSWER: per shape the sum of the per-query digests (rows * 1000003 + sum of x) of the first timed pass; it must be the same in every run of a graph, in all three arms (the probe must not change answers: there are no dangling entries here). A difference is a FINDING (`findings.txt`, `ab-score.md`), reported, not an error. REF: on 30 starts the Cypher `count(DISTINCT b)` of `vl2`, `vl4`, `vl4typed` is compared with a BFS over the vertex API (`getVertices(OUT)`); a mismatch is also a finding.

## Decision rule (written before any run; `score.py` implements it, last line `ok` or `WEAK ...`)
- Figures: 2 graphs x 15 shapes = 30, all gating. Ratio B/A by `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl` (round 0 dropped, flagged pairs dropped, bootstrap 95% CI of the median of per-round ratios).
- A B/A figure is valid when it has >= 10 clean pairs, a CI width (hi - lo of B/A) <= 0.10 and no `COLLISION:`. Otherwise the study is WEAK: rerun as `OUT=ab2`, never report.
- Class by the cost interval [1/hi, 1/lo] (A/B): **probe costs > 10%** when 1/hi > 1.10; **between 3% and 10%** when 1/hi > 1.03 and not above 1.10; **not measurable** otherwise (the CI does not show more than 3%). A row whose lower ratio end exceeds 1.03 (the probe-off arm slower) is marked REVERSED and counts as not measurable (a finding: something other than the probe differs).
- A/A control per graph (its 15 Z-vs-A figures): each has >= 10 clean pairs; at most 2 of the 15 CIs exclude 1.00 and each of those lies inside [0.97, 1.03]. (With 15 95% intervals about 0.75 exclude 1.00 by chance; P(3 or more) is about 0.04.) Otherwise WEAK.
- Rounds 0..12, then +2 rounds until the stop rule holds (all valid, A/A clean), cap round 20 (a round is long: see the estimate). At the cap a study that still fails the rule is WEAK and the table is not posted.
- What the table says is only: per shape the median ratio, its CI and the cost interval, for these two synthetic graphs on laptop cores 6,7 with JDK 25, warm cache, embedded. Not claimed: any other graph, JDK 21, a cold cache, concurrent queries, the server/HTTP path, graphs that contain dangling entries (the probe finds none here; this measures its price when nothing is wrong), a fix.

## Protocol
`run_ab.sh` (resumable, `NIGHT_DEADLINE` from the queue runner, by hand without one now + 12 h): sources `../laptop-night-queue-20261022/night_lib.sh`; per UNIT (one workload of one round, all three arms) `night_take` ... `night_release`, `night_arm_gate` before every timed arm (cools the later arms to within 2 C of the first, DECISIONS #214), cores 6,7 (`CPUS=6,7`; dry runs 14,15), `run_one.sh` refuses cores 6-7 without `CS_FROM_RUN_AB`. An incomplete unit (SIGTERM, deadline + 30 min, memory gate skip) is deleted at the next start and redone; at `NIGHT_DEADLINE` no unit starts and the script exits 75; exit 0 = ALLDONE; exit 1 = a pin changed / 3 runs without CHECK ok / score.py crashed; exit 2 = library missing / round 0 failed its checks. Round 0 is run and dropped by ab.py. Output `OUT/ab/<wl>.<arm>.<k>.{txt,meta}`, `OUT/ab-score.md` (the three class tables, the A/A table, findings), `OUT/ab.txt` (ab.py blocks, `== <wl> <shape> <arm> vs A`), `OUT/weak.txt`, `OUT/findings.txt`, `OUT/pins.txt`, `OUT/arms.txt`, `OUT/score.out`. Libraries are built once by `build.sh` (through `tools/quiet_build.sh`, docker maven 21, never beside a timed round); the run refuses to start if a library or file differs from the pins.
By hand: `cd` here; `NIGHT_DEADLINE=$(( $(date +%s) + 12*3600 )) bash run_ab.sh > run.log 2>&1`. Rebuild (only if `~/build-scratch/gp-lib` is gone): `NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash ../../tools/quiet_build.sh bash -c 'bash build.sh A && bash build.sh B'`, then the jar hashes must equal `SHA256SUMS` or the study is void (Maven jars are not guaranteed byte-identical: if they differ, re-pin and start a new OUT).

## Dry run (untimed, no claims; 2026-10-26, started 10:22:01)
Command: `NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh` from this folder (`dry.sh`: `NIGHT_DRY=1`, throwaway lock, `CPUS=14,15`, rounds 0..1, small shapes AM_N=20000 DN_N=6000, warm-up 0.5 s, timed floor 1 s; then ONE full-shape run of arm A per workload). Everything ran inside quiet_build (laptop scheduling rule of 2026-10-26); the seconds below are plumbing facts and inputs of the estimate model, not reported timings. The first attempt hung because the sweeps' `run1.sh` waits for the quiet flag that quiet_build itself holds: `run1.sh` here is a copy whose only change is that `NIGHT_DRY=1` skips that wait (pinned in `SHA256SUMS`); the second attempt failed `sqlshort` (RIDs bound to the closed writer handle) and was fixed in `GhostProbe.java` (RIDs re-read from the reopened database); this is the third.
What ran: 12 runs (3 arms x 2 workloads x 2 rounds); CHECK ok in 12 of 12. Small-shape graphs: INFO graph am: 20000 vertices, 100000 edges, mean out-degree 5.000, max out-degree 2122, built and reopened in 4.2 s / INFO graph dn: 6000 vertices, 240000 edges, mean out-degree 40.000, max out-degree 40, built and reopened in 4.1 s
| wl | arm | round | run seconds (14,15, nice 19, no gate) | CHECK | RESULT lines |
|---|---|---|---|---|---|
| am | A | 0 | 30 | ok | 15 |
| am | A | 1 | 31 | ok | 15 |
| am | B | 0 | 30 | ok | 15 |
| am | B | 1 | 31 | ok | 15 |
| am | Z | 0 | 30 | ok | 15 |
| am | Z | 1 | 30 | ok | 15 |
| dn | A | 0 | 61 | ok | 15 |
| dn | A | 1 | 64 | ok | 15 |
| dn | B | 0 | 58 | ok | 15 |
| dn | B | 1 | 58 | ok | 15 |
| dn | Z | 0 | 63 | ok | 15 |
| dn | Z | 1 | 64 | ok | 15 |
Full-shape runs of arm A (`dry/full.<wl>.txt`): am 154 s (CHECK ok), dn 260 s (CHECK ok). INFO graph am: 100000 vertices, 499999 edges, mean out-degree 5.000, max out-degree 3000, built and reopened in 13.4 s / INFO graph dn: 30000 vertices, 1200000 edges, mean out-degree 40.000, max out-degree 40, built and reopened in 17.8 s
score.py on the dry output (one clean round pair at most, so WEAK is the expected verdict; the point is that it runs, writes `ab-score.md`, `ab.txt`, `weak.txt`, `findings.txt` and exits 3): `## Findings (answers that differ between arms, mismatches against the vertex API, failures; reported, not errors) |  | - none: every shape returned the same answer digest in every run of a graph, and the REF checks agreed. |  | **Result: WEAK, not reportable (am hop1: 0 clean pairs on probe-off vs on (need 10); am hop2: 0 clean pairs on probe-off vs on (need 10); am vl2: 0 clean pairs on probe-off vs on (need 10); am vl4: 0 clean pairs on probe-off vs on (need 10); am vl6: 0 clean pairs on probe-off vs on (need 10); am vl4 | WEAK am hop1: 0 clean pairs on probe-off vs on (need 10); am hop2: 0 clean pairs on probe-off vs on (need 10); am vl2: 0 clean pairs on probe-off vs on (need 10); am vl4: 0 clean pairs on probe-off vs on (need 10); am vl6: 0 clean pairs on probe-off vs on (need 10); am vl4typed: 0 clean pairs on pro`
Findings of the dry run (answers that differ between arms, REF mismatches, FAIL lines): none


## Estimate (a model, not a measurement)
Per-run seconds come from the two full-shape dry runs (cores 14,15, nice 19, no gate): am 154 s, dn 260 s (each includes container start, javac, the database build and 15 query shapes with the real warm-up/timed floors of 3 s / 6 s; the timed cores 6,7 are assumed about as fast, a little slower with the gates).
A round = 3 arms x (am + dn) = 3 x (154 + 260) = 1242 s, plus 6 timed runs x 30 s gate/cool-down = 180 s: 1422 s = 23.7 min. Typical = rounds 0..12 plus one +2 top-up = 15 rounds: 15 x 1422 s = 5.9 h, plus about 0.2 h for three score.py passes (60 ab.py runs each) = 6.1 h. Cap = rounds 0..20 = 21 rounds: 21 x 1422 s = 8.3 h plus 0.4 h = 8.7 h (the cap is round 20 because a round is this long; the 12-hour target is not what this design needs, and padding it would only repeat the same runs).
**Estimate: 6.1 h typical (cap 8.7 h).** A queue job or `quiet_build` job in between adds its time; the study resumes after a pause (exit 75).


## State
Prepared, not run. No timed job was started by the preparation; the dry run above is untimed (cores 14,15, `NIGHT_DRY=1`, throwaway lock) and makes no timing claim.
