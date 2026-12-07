REMOVE WHEN: candidates filed or dropped

# Wrong-answer probe 2026-10-18d: code PRs #10256, #10257, #10253, #10250 changed beyond their issues (head cdaade99c1, cores 4-7)

Run: `./run.sh PROGRAM SHA [TAG]` (docker eclipse-temurin:25-jdk, cores 4-7, -m 5g, -Xmx3g), output out/PROGRAM-SHA[-TAG].txt. `./chain.sh` ran the reruns (log out/chain.log).

| PR | program | cases | BAD on cdaade99c1 |
|---|---|---|---|
| #10256 | P10256_CodePoints_Gav.java | 2485 | 0 in 4 runs of 5 (r1 had 1 BAD, see below) |
| #10257 | P10257_CypherIndexRangeJoin.java | 736 | 0 |
| #10253 | P10253_ViewsStringStored.java | 319 | 0 |
| #10250 | P10250_InsertFromSelect.java | 162 | 0 |

Harness fixes made on the way (not engine bugs): ArcadeDB LIKE uses `?` for one character, `_` is a literal; ORDER BY on strings is code-point order; lone surrogates cannot be stored (ValidationException), so they are not in the string set; 2-hop Cypher counts exclude self-loop edges (relationship uniqueness).

Flaky line (P10256, SYNCHRONOUS seed 23, run r1 only): `edge count view vs records` expected 163 (SELECT count(*) FROM E) got 164 (MATCH (a:V)-[:E]->(b:V) RETURN count(*)), while per-vertex out/in degree from the view matched the records. Not reproduced in 2 later runs; see out/*-r*.txt and -b*.txt for the rerun counts.

Not covered: lone-surrogate strings, JSONL/GraphML/GraphSON parts of #10253, Gremlin parts of #10250.

## Update after reruns (chain.sh, chain2.sh)

GAV part of P10256 (2 modes x seeds 21-23, 2 writer threads x 200 commits, shared edge pool, deletes of edges either thread created): head cdaade99c1 still shows a wrong view in about 5 of 11 runs (1 to 2 of the 6 mode/seed combos per failing run); a2c54ef20f shows 6 of 6 combos wrong in every run (4 of 4 plus e1). So the PR cuts the failure rate a lot but not to zero here. In the failing head runs the view stays wrong after 3 s and a freshly built view and the no-view answer agree with each other, e.g. out/P10256_CodePoints_Gav-cdaade99c1-d2.txt and -d5.txt (INFO lines: records, view now, view after 3s, no view, fresh view).
Side observation, not verified: in one run `SELECT count(*) FROM E` was 169 while the no-view openCypher edge count and the degree-derived 2-hop count were 170/729, so the record-side oracle for the plain edge count may itself be off by one after concurrent deletes; the 2-hop and degree lines are the safer oracle.
Code-point part: 0 BAD on head over 2400+ cases; a2c54ef20f differs (about 300 BAD per run, the old UTF-16 answers), as expected.
P10253 on e5040d0339: 124 BAD (the old behaviour: stale incremental views, STRING accepted over stored numbers). Head: CREATE MATERIALIZED VIEW with a projection subquery `SELECT id, (SELECT count(*) FROM Owner) AS oc FROM Base WHERE n < 3 ... REFRESH INCREMENTAL` raises ClassCastException (ResultInternal to Map) on both e5040d0339 and head (old, INFO only).
