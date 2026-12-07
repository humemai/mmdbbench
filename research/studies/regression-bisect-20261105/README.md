<!-- REMOVE WHEN: the two regressions of regression-sweep-07c0cc742b-laptop-20261105 are bisected and filed (or ruled out) and verified; delete this folder, ~/build-scratch/jars-633f9c395a and jars-98aa02ccd4 then. -->
# Bisect of two upstream regressions, 888b83c926 (A, 2026-10-26) to 07c0cc742b (B, 2026-11-04)

Prepared 2026-11-05 (read-only: nothing timed, no java, docker or probe ran; nothing posted). The regression watch (`../regression-sweep-07c0cc742b-laptop-20261105/SUMMARY.md`, JDK 25, cores 6-7, 10 to 11 clean pairs) found two figures slower on B:

| figure | B/A [95% CI] | pairs |
|---|---|---|
| watch-lookup, Cypher lookup warm median latency (us) (also warm passes 1.127, first pass 1.158) | 1.127 [1.110, 1.147] | 11 |
| watch-vector, vector search top-10 p50 (ms) (also total of 300: 1.245) | 1.246 [1.109, 1.377] | 10 |

Same run, other figures flat or better: SQL lookup warm latency 0.980 [0.974, 0.991] (control), vector index build 0.960. This study finds the first commit that moved each figure. Precedent for the shape: `../regression-sweep-888b83c926-laptop-20261027-full/bisect-gavlsqbshape/plan.md` (filed as ArcadeData/arcadedb#11007).

## Harness audit (step 1: no harness cause found)
- Arms differ in the engine jars only: engine jar sha256 `c72ba56b...` (A) and `4fc0a6f9...` (B) match `jars.sha` of the sweep; each run header names `buildNumber = <full commit>` and the same docker image `eclipse-temurin:25-jdk (83f4a7fc27df)`, flags `-Xmx2g -XX:+UseCompactObjectHeaders`, `mem: 3g cpuset 6-7 nice 0`, args, and the same probe source hash (`LookupProbe.java` bf209a05a8187e44, `WatchProbe.java` a765ed56c2db0adc) in every run of both arms (checked in round 5 of both sets).
- Classpath is `/alib/*` of the arm's own library (85 jars each, HA raft shaded jar left out; `run1.sh` also refuses an `ha-raft` jar). Only `arcadedb-engine` contains `com/arcadedb/engine`, `query/sql/executor` or `index/vector` classes in both libraries (the other shaded jars bundle none), so nothing shadows the engine. Probes import only `database` and `query.sql.executor` classes.
- Non-engine differences between the two libraries (all 85 jars compared by hash): the 16 `arcadedb-*` jars (version string 26.11.1-SNAPSHOT vs 26.12.1-SNAPSHOT), `gson` 2.14.0 vs 2.15.0 (#11089, state 88) and `error_prone_annotations` 2.48.0 vs 2.50.0. Neither gson nor error_prone is on the measured path; a step at state 88 in this bisect would show it (s072 is before it, s095 after).
- Interleaving and cores: ABBA (even rounds A,B; odd rounds B,A) in `night.log`, 23 rounds per set, cores 6-7, one timed lock per round, `--noise` sampler; no `COLLISION` line in any `ab-verdicts.log`; the only drops were TEMP (watch-lookup 1 of 12 rounds; watch-vector 4) and NOISY foreign CPU (watch-vector only, 10 arm-rounds: 10 clean pairs of 22). Lookup pairs: 11 of 11 B slower; vector: 9 of 10.
- Noise or A/A control: the sweep had the `--noise` log and an in-run control (SQL lookup of the same probe: B 2 to 4 percent faster, sign test 9 of 11), but no A/A. This study adds one (`aa`). Spread from the raw pairs (all 22 vector pairs, 12 lookup pairs): sd of ln(B/A) is 0.139 for vector p50 (A arm CV 0.15) and 0.030 for Cypher warm latency (CV 0.027). That spread decides the round plan below.
- Caveats that stay open: (1) JDK 25 only (memory verify-on-both-JDKs: a JDK 21 confirmation of the culprit pair is needed before filing; it is a new study by DECISIONS #240.8 because figures.tsv names JDK 25). (2) The vector probe times the search in the same JVM right after the build (20000 vectors, 300 queries, a 13 s run): a change of build allocation, graph shape or JIT state can move the search figure, so the vector culprit may be a build-side commit even if the title says search. (3) The vector p50 interval of the sweep is wide (lower end 1.109).

## Search space: states, not commits
248 first-parent commits sit in 888b83c926..07c0cc742b; only **150 states** change engine code (`engine/src/main`) or a pom (`states.tsv`; every first-parent commit between two state commits builds the same engine; server, studio, bolt, docs and test-only commits do not count). Three state commits are merges ("Merge branch main", states 107, 136, 137): if the culprit is one of them, a last step bisects `git log <merge>^1..<merge>^2`. A state is named by its number (`s023`), commit and full SHA are in `states.tsv`. A is state 0, B is state 150 (07c0cc742b, idx 248, engine-identical to state 150).

## Plan: eight parts, then a second round inside the bracket
Round 1 splits the 150 states into 8 parts at 7 points (even spacing would be 19, 38, 56, 75, 94, 113, 131; moved by at most 4 to a state with a jar set on disk, or to a commit that touches Cypher or vector code). Points, in `points.tsv` (`aa` and `e150` are controls):

| id | state | commit | date | title | why | jars |
|---|---|---|---|---|---|---|
| s023 | 23 | c3af6d9028 | 10-27 | sparse index refuses non-whole dimension ids, PQ codes bound to their graph (#10789 ...) | target 19 (+4); touches Cypher (2 files) and vector (6 files) | existing |
| s041 | 41 | 9d9aa076ab | 10-28 | one row extractor for every vector function (#10879 ...) | target 38 (+3); vector function result path | existing |
| s056 | 56 | 9b171025bb | 10-29 | vector WHERE pre-filter takes the pre-filter plan (#10921) | target 56; vector query planning | existing |
| s072 | 72 | 2940064d75 | 10-30 | perf(#11003) vector search scores nodes in place in a flat cache | target 75 (-3); the vector search path itself | existing |
| s095 | 95 | d955107174 | 11-01 | unbound SQL parameters refused, full-text filters decided before ... (#11098 ...) | target 94 (+1); parameter binding of Cypher/SQL (4 Cypher files) | existing |
| s117 | 117 | 633f9c395a | 11-02 | projected property values survive a later write of the same key (#11004, #11005) | target 113 (+4); Cypher projection, a per-row cost candidate | CI run 41952045729, filed |
| s132 | 132 | 98aa02ccd4 | 11-03 | #11173 a MATCH filter reads the graph before a later write of the key it filters on | target 131 (+1); Cypher MATCH lookup | CI run 41952070572, filed |

Parts (states): 23, 18, 15, 16, 23, 22, 15, 18. All seven libraries are on disk (stamps checked: every engine jar names its commit; the two CI builds were dispatched 2026-11-05 with `build-engine-jars.yml ... exclude-ha-raft-shaded=true` and filed by `../fetch-jars.sh`). Engine jar hashes (first 16 hex; `OUT/jars.sha` pins each run):

| library | engine jar sha256 (16 hex) |
|---|---|
| jars-888b83c926 | c72ba56b688c1865 |
| jars-c3af6d9028 | 452c1aa35cc79754 |
| jars-9d9aa076ab | ef6b31f5e9f82b11 |
| jars-9b171025bb | 3fe2c7848d6a0219 |
| jars-2940064d75 | 80f9d5dae19c0e19 |
| jars-d955107174 | 26d8be82d6fa71bf |
| jars-633f9c395a | f17a159f65a6b606 |
| jars-98aa02ccd4 | ad873100787feaed |
| jars-07c0cc742b | 4fc0a6f9e3c396c7 |

Other Cypher or vector suspects in the range, for the last step and for reading the bracket (from titles and changed files, `states.tsv`; `../regression-sweep-07c0cc742b-laptop-20261105/TRIGGER.txt` lists only the first 40 of the 130 hot commits): s006 5a01cb8e3d (#10775 anchor is the cheapest indexed predicate), s012 086c36e968 (SEARCH clause), s021 ca5551d33a (label scan row reuse), s063 2ccdf0c7c1 (#10968 BINARY search), s101 9399cbc5e3 (#11119 vector delta scan), s104 caf46eb7fc (#11129), s119 289ef95608 (wire-protocol security), s120 dca7a0e6bf (#11187 MATCH planning), s129 23635edb41 (#11211 Cypher type errors, 19 files), s136 4e8e297686 (merge, 37 files), s141 2ea8591203 (#11230 MATCH lookup key).

**Round 2.** Per figure: the bracket is (the last point before the first slow point that is not slow, the first slow point), with A (state 0) and B (state 150) as the ends. Inside it, `bash split.sh LO HI 7` prints 7 evenly spaced states (a bracket of 15 to 23 states gives parts of 2 to 3), their jar status and the exact `gh workflow run build-engine-jars.yml ...` command per missing jar (CI builds take 15 to 45 min, none is timed; dispatch them when round 1 is half done, for both figures' brackets, at most 8 at a time). Round 3: the 2 to 3 states of the last part (1 to 2 points). The last step is the culprit state against its predecessor (A = predecessor, B = culprit; `points.tsv` row with both SHAs, new id, a new `PINS.<id>`), 24 pairs. If the culprit is a merge state, bisect its second-parent commits the same way. Rows for round 2 are appended to `points.tsv` by the person who reads round 1 (new ids `s0NN` as the state number; the folder never rewrites an existing row).

## Question, arms, A/A (DECISIONS #240 1)
Question: which first-parent state first makes (a) Cypher indexed point lookup warm median latency and (b) vector top-10 search p50 of the probes slower than at 888b83c926. Arm A: always 888b83c926 (engine jar sha256 pinned in `OUT/jars.sha`, checked against the pin of the first round; every figure file carries the arm's `buildNumber`). Arm B: the point's commit. Arm Z = A again: queue line `aa` (B = A's own jars): its two gating CIs must lie inside the A/A band below, else INVALID.

## Figures by role (#240 2)
- Gating: `Cypher lookup warm median latency` (watch-lookup), `vector search top-<N> p<N>` (watch-vector, the top-10 p50). They are judged separately: two bisects over the same runs.
- Control: `SQL lookup warm median latency` (same probe as the lookup figure; the sweep saw 0.980): its median stays in [0.95, 1.05] or the point's lookup verdict is flagged `control MOVED` and read with care.
- Info, never decide: Cypher first pass, warm passes median, vector total of 300, vector index build, and every other RESULT line.
Probes, programs, arguments, JDK 25, `-Xmx2g`, container 3 GiB, cores 6-7 nice 0, memory gate, ABBA, `tools/ab.py --noise` are those of the sweep (`figures.tsv`, `SHA256SUMS`, run_ab.sh header).

## Verdict rule per point and figure (#240 3)
- **slow**: clean pairs >= 10, no collision, 95% CI lower end > 1.05 (B of the sweep qualifies on both: 1.110 and 1.109).
- **fast**: same validity and CI upper end < 1.05 (A qualifies by definition).
- **unclear**: >= 10 clean pairs, anything else (rerun once, below).
- WEAK (< 10 clean pairs at the round cap, a COLLISION, no data) and INVALID (A/A outside its band, an arm-identity failure, a pin change) are rerun and never reported.
- Bracket: the first slow point in state order bounds the culprit above; the nearest earlier point that is not slow bounds it below (unclear counts as not slow, and is shown as such). A fast point after a slow point, or two figures bracketing into different places, is reported as two culprits or noise and stops the narrowing: a new study, not an edit.
- Spread out effect: three unclear points in a row, or ratios rising gradually over the points with no step, mean many small commits: stop bisecting and test the top suspects as commit-against-parent pairs (as in the gavlsqbshape plan).
- A/A band (validity, `aa`): lookup gating CI inside [0.97, 1.03], vector gating CI inside [0.88, 1.12], each with >= 10 clean pairs; the control stays in [0.95, 1.05].

## Rounds per point and why (#240 5)
Numbers: the sweep's A/B pairs give sd(ln ratio) 0.030 (Cypher warm latency) and 0.139 (vector p50). CI half-width is about 1.96 sd / sqrt(n): lookup 0.017 at 12 pairs (can call 1.127 slow and a flat point fast: needs under 0.05); vector 0.079 at 12 pairs, 0.069 at 16, 0.050 at 30. So 10 pairs call a vector effect of 1.2 or more slow but can never call a flat vector point fast (that needs about 31 pairs and a true ratio of at most 1.00): for the vector figure the rule below declares "unclear" honestly and the second round plus the lookup figure carry the bisect.
- watch-lookup: rounds 0..12 (12 pairs after the dropped round 0), then +2 up to round 24 until every keyed figure has 12 clean pairs. The sweep needed 12 rounds for 11 clean pairs. About 7 min per point (13 rounds at about 30 s), up to 14 min.
- watch-vector: rounds 0..24, then +2 up to round 44 until 16 clean pairs. The sweep kept 10 clean pairs of 22 rounds (TEMP and foreign-CPU drops), so 24 rounds expect 12 to 16 clean pairs. About 11 to 31 min per point (25 rounds at 25 to 74 s), up to about 55 min at the cap.
- Total of the 9 lines (aa, e150, 7 points): about 4 h typical, up to 10 h at every cap; lines are independent timed lines that share the timed lock round by round with other studies.
- Rerun for unclear/WEAK (#240 6, declared before the first run): at most ONE confirmatory rerun per point and figure, identical arms, pins and rule, same OUT with suffix `-r2`, `SETS=<that set> NROUNDS=44 MAXR=64 WANT_OVERRIDE=30` for vector (30 pairs: half-width 0.05) and `NROUNDS=24 MAXR=34` for lookup; it is final and both runs are reported. A point that stays unclear after its rerun is treated as not slow and the next round's points inside the bracket settle it. No extra rounds because a result looks close; a rule change after any timed run is a new study (#240 8).
- Reporting (#240 9): `python3 score.py table .` prints every point; numbers in any issue come from `OUT/verdict.tsv` by script (numcheck before posting), intervals not single percentages, commits named, WEAK and INVALID runs stay on disk.

## Queue lines (not appended: the owner adds them after review) and release
`queue_lines.txt` has the 9 lines (`regression-bisect-20261105 OUT=<id>`), in this order: aa, e150, s072, s041, s056, s095, s023, s117, s132 (the middle of the range first, so the first bracket forms early). Each line has `PINS.<id>` (tools/pin_check.py, both jar dirs must exist, checked 2026-11-05: renew `checked` after 7 days, a missing jar writes a skip marker by itself). CORES.md "Releasing a timed study": this study has NOT been dry-run. Dry run (untimed, no claim): the MEASURE-QUEUE line `regression-bisect-dry` at the end of `queue_lines.txt` (cores 14,15, `NIGHT_DRY=1`, scratch lock, rounds 0..1 at s072, wrapped in quiet_build by `tools/measure_queue.sh`). It uses `run1-nowait.sh` as `RW_RUN1`: a copy of `../regression-sweep-66e6cadca0-20261021/run1.sh` (the runner the sweep and this study use) without its two quiet-flag lines (`Q=$HOME/build-scratch/.laptop-quiet` and the `while [ -e "$Q" ]` wait; `diff` shows nothing else changed), because the dry run itself holds the flag. The line ends with `release.sh dry-s072`, which removes the nine skip markers only if every check passes (see the comment in `queue_lines.txt`).

The nine skip markers `../laptop-night-queue-20261022/skip/regression-bisect-20261105@<id>` exist from 2026-11-05 and hold the timed lines until `release.sh` passes. Checks after any run: `cat */jars.sha | grep ' A ' | sort -u` is one line (`c72ba56b...`, the sweep's A); `grep -h 'buildNumber' */*/old.*.txt | sort | uniq -c`-style spot check that every B run header names its point's commit; `ab.txt`/`ab-verdicts.log` has no `COLLISION:`.

## After the culprit
1. Confirm the culprit state against its predecessor, 24 pairs, JDK 25 and JDK 21 (new study with a JDK 21 figures row, #240 8).
2. Java repro against the engine API (maintainers read Java), then the upstream issue with the measured intervals and the two commit SHAs (memory: file weaknesses upstream, name the commit you measured); a PR with fix and test if the cause is clear.
3. Check `ab.py` figure names from the unmasked summary and run `numcheck.py` before posting any number.

State (2026-11-05 11:57 KST): aa (A/A) INVALID by its band (a lookup figure CI [0.967, 1.008] just below 0.97). Likely cause: two local npm/Antora docs builds (nice 19, no quiet_build, no core pinning) ran on the laptop between about 11:20 and 11:50 while aa ran on cores 6-7. Declared rerun aa-r2 queued after s132; the later points ran after the builds stopped.

State (2026-11-05 12:25 KST): heads-up filed as ArcadeData/arcadedb#11323; post the culprit range there when the bisect finishes, then the JDK 21 check.

## Stopped (2026-11-05 13:53 KST)

Upstream finished the bisect on ArcadeData/arcadedb#11323 (lvca, 2026-11-05T04:49:56Z, allocation probe over the same 150 states, JDK 21) and asked us to stop: lookup culprits 633f9c395a (state 117), 98aa02ccd4 (132) and 2ea8591203 (141), all in `CypherEagernessAnalyzer.observeClause`, fixed by #11324; vector = #10704 (state 4), the default beam of an index of 10,000 vectors or more raised to 100 (recall up), by design. Our points agree: lookup flat at s041, s056, s072 and slow at e150 (bracket 72..150); vector slow from s041 (bracket 0..41), our WatchProbe calls `vector.neighbors` with three arguments (no efSearch) on a 20,000-vector index. s023, s117, s132 and aa-r2 were not run (skip markers say STOPPED); s095 was running at the stop and finishes. Reply posted (`REPLY-11323.md`, generated by `make_reply_11323.py` from the verdict files, numcheck clean). Next: verify #11324 on its merge with the lookup probe, merge against first parent, JDK 21 and 25. The aa A/A was INVALID and its declared rerun did not run, so these ratios carry the e150 replication and the SQL control as their validity evidence, not an A/A.
