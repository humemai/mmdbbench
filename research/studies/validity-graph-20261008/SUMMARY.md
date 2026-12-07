# Validity hunt, graph lane on newest main (laptop, 2026-10-08)

Nothing posted on GitHub. Three drafts below, none filed.

## Provenance
- Main: `af4ce03048c4a352fd5e6b7de24f8e8075883bd0` (newest main on 2026-10-08), CI jars from the fork's build-engine-jars.yml run 37719490437 (BUILD-INFO.txt names that commit; reused, no new build; a duplicate dispatch of mine was cancelled). Baseline: official 26.10.1 `d36b4ca3ae4c170abc73598e0dffa2bb58e06621`.
- JVMs: Temurin 25.0.4+7 with -XX:+UseCompactObjectHeaders and Temurin 21.0.12+8, official eclipse-temurin:25-jdk / :21-jdk images, `--cpuset-cpus 12-15 -m 4g -Xmx2g --user uid:gid`, one container at a time (`run.sh`, `run2.sh`). No mini.

## Programs (src/, src2/)
- GraphLaneDiff (reused): the lane's reads, writes and five analytics, Cypher against a Java oracle, view/no view/stale/rebuild/reopen. 60 seeds.
- LsqbDiff (reused): LSQB q1-q9 and variants, written text against the same text behind a WITH, four view situations, 40 seeds, with and without Message in the wide view.
- GraphDiff3 (new): 81 queries x 6 arms (no view; the lane's view without Message; the same with Message; narrow Person/KNOWS; partial Person+Tag+KNOWS+HAS_INTEREST; all types with edge properties) against a plain Java pattern matcher with relationship uniqueness per MATCH clause. Schema Node > Person, Tag, Message > Post, Comment, seven edge types, each stored per seed as regular edges, declared LIGHTWEIGHT (newLightEdge), undeclared (newLightEdge), GraphBatch regular, or GraphBatch light; self loops (odd seeds), parallel and reciprocal edges, NULL age/city, isolated vertices, records in the supertype, an edge type no view lists. Queries: one-hop counts of every shape per edge type (count(*), count(r), undirected, incoming, typed), SQL out()/in() counts and SQL MATCH, two hops, 11 triangle forms (lane text, no labels, directed, reverse, mixed, transitive, other types, named relationships), LSQB q1-q9-like. 200 seeds per build/JDK = 97,200 checks.

## Results

| run | checks | mismatches |
|---|---|---|
| GraphDiff3 main, JDK 25, seeds 1-200 | 97,200 | 2,880 (all 3 defects below, plus the known self-loop-twice shape) |
| GraphDiff3 main, JDK 21, seeds 1-200 | 97,200 | identical to JDK 25 |
| GraphDiff3 26.10.1, JDK 25, seeds 1-60 | 28,440 | 3,171 (the pre-#9383 families: one-hop counts over light edges, pushed-down chains, plus the 3 defects) |
| GraphLaneDiff main, JDK 25 and 21 | 60 seeds x about 2,000 checks | only top_degree with a self loop (known #9283), same on 26.10.1 |
| LsqbDiff main, 40 seeds, both Message settings | 41 queries x 4 situations | q3 only, 5 of 40 seeds, in all four situations (explained by defect 3); 26.10.1: 460 |

View arms never differ from the no-view arm on main: every mismatch appears in all six arms. The week's fixes held: one-hop count(*) over light edges in declared, undeclared and batch-written types, triangle direction and labels, parallel/reciprocal multiplicity, SQL out()/in() over light edges, and the view-coverage cases all agree with the oracle on main (26.10.1 fails them).

Known, not filed again: an undirected hop over a self loop is counted twice by count push-downs (open #9283, #8750); six query labels show it on odd seeds.

## Drafts (defects found; all reproduce on JDK 25 and 21, main and 26.10.1)

| draft | what | main-only? |
|---|---|---|
| issue-light-edge-star-join.md | count(*) over two patterns sharing a vertex answers 0 when the first edge type holds light edges (declared LIGHTWEIGHT or not); plan COUNT STAR JOIN, DegreeProductOp iterates edge records | both (26.10.1 identical, plus its chain form for undeclared types, which is #9389 and fixed) |
| issue-pair-join-uniqueness.md | COUNT PAIR JOIN ignores relationship uniqueness in one MATCH with a comma when a self loop exists (4 instead of 1) | both |
| issue-partitioned-triangle-self-loop.md | partitioned COUNT TRIANGLES (LSQB q3 shape) uses one self loop for all three hops: (2k)^3 where the answer is k(k-1)(k-2); 26.10.1 gives (2k)^2 | both (numbers differ) |

No main-only regression found in this week's merges (#9383, #9409, #9415, #9456, #9460 paths). The bisect step was therefore not needed. #9456 (CALL) and #9460 (index names) were not exercised by this lane beyond the earlier verify runs.

Files: src2/LightEdgeJoin.java, CommaPatternUniqueness.java, PartitionedTriangleSelfLoop.java (the repros; the drafts embed them unchanged, `make_issues.py` builds the drafts), LightJoinProbe.java, LoopPlanProbe.java, TriSearch.java (scratch behind sentences in the drafts), out/ (raw output, first line is the build stamp).

## Duplicate search (ArcadeData/arcadedb, issues and PRs, open and closed)
Terms: light edge, lightweight, newLightEdge, ImmutableLightEdge, relationship uniqueness, relationship isomorphism, same relationship twice, distinct relationships, comma-separated pattern, COUNT TRIANGLES, partitioned triangle, triangle push-down, self loop, self-loop twice, COUNT STAR JOIN, COUNT PAIR JOIN. Nearest: #7477, #9378, #9389 (light edges, closed), #4095, #4096, #8394 (uniqueness, closed), #9283, #8750 (self loop twice, open), #9298, #9350, #9387, #9388, #9400 (triangle operator, closed). None covers the three drafts; the drafts name them.

## Not covered
Concurrent writers, HA, served/protocol paths (not re-run; ServedDiff from the 2026-10-06 hunt is unchanged), the LDBC SF1 data itself, UPDATE MODE ASYNCHRONOUS views, Gremlin, and the lane's competing engines.
