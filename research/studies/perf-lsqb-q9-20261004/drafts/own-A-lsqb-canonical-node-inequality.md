# DRAFT (own repo, not opened). Issue: LSQB q5, q6, q8, and q9 run our rewrite of LSQB's inequality, and the rewrite turns off ArcadeDB's count operators for them (q9 2,600x to 3,200x slower on the laptop)

## Body (one line per paragraph when posted)

`graph_common.LSQB_QUERIES` takes LSQB's nine Cypher texts "nearly verbatim", with two changes listed in its comment: the `count` alias, and LSQB's node inequality (`person1 <> person3`, `tag1 <> tag2`) rewritten onto the id property (`person1.id <> person3.id`, `tag1.id <> tag2.id`). The comment says the two forms are the same predicate here (true for the answer) and gives as the reason that the property form is accepted by ArcadeDB's openCypher as well as Neo4j, Memgraph, and FalkorDB. ArcadeDB accepts the node form too, on the October pin and on main, with the same counts.

The rewrite changes ArcadeDB's plan. ArcadeDB has count operators written for exactly these shapes (a chain count, and a chain count with a `NOT (a)-[:R]-(b)` anti-join); its planner recognises the inequality only between two node variables, so with `.id` on both sides it declines them and runs the row pipeline. EXPLAIN on the lane's q9 text says "Using Cost-Based Query Optimizer"; on LSQB's text it says "Using Count Push-Down: COUNT ANTI-JOIN CHAIN". Upstream's own LSQB runner (ArcadeData/ldbc_graphalytics_platforms_arcadedb, `lsqb/ArcadeDBEmbeddedLSQB.java`) writes `p1 <> p3` and `t1 <> t2`, as LSQB does.

Measured on the laptop, cores 6-7, a Java program that loads the lane's capped slice with the lane's DDL and Java calls (ratios only; laptop numbers never enter the record):

Seconds, median of the timed runs (two interleaved passes of 3 at 1,000 persons; 3 at the larger slices), the lane's own view built (`l2gav`), Temurin 25; pin = the October engine `417314c18`, main = merge `98a1fd8134`:

| slice | query | engine | lane text (`.id <>`) | LSQB text (`<>` on nodes) | lane / LSQB |
|---|---|---|---|---|---|
| 1,000 persons, 20,000 messages | q9 | pin | 33.59 | 0.0105 | 3,200x |
| | q9 | main | 16.93 | 0.0065 | 2,600x |
| | q6 | pin | 0.954 | 0.0605 | 16x |
| | q6 | main | 1.005 | 0.0325 | 31x |
| | q8 | pin | 0.777 | 0.158 | 4.9x |
| | q8 | main | 0.482 | 0.111 | 4.3x |
| | q5 | pin | 0.262 | 0.215 | 1.2x |
| | q5 | main | 0.138 | 0.160 | 0.86x |
| 2,000 persons, 30,000 messages (the skeleton slice), first touch | q9 | pin | 254.3 | 0.246 | 1,030x |
| | q9 | main | 165.9 | 0.251 | 660x |
| | q6 | pin | 6.03 | 0.370 | 16x |
| | q6 | main | 6.61 | 0.275 | 24x |
| all 9,892 persons, 30,000 messages | q9 | pin | not run (hours) | 1.63 | |
| | q9 | main | not run (hours) | 1.91 | |

Temurin 21 at 1,000 persons gives the same picture (q9 lane / LSQB text on the lane's view: pin 3,000x, main 2,100x). A loop over the engine API that answers q9 from each person's two-hop frontier takes 0.0505 s (pin) and 0.025 s (main) at 1,000 persons, so the lane text runs 665x (pin) and 677x (main) above that floor, and LSQB's text runs in a fifth to a quarter of its time.

Answers are identical in every cell (DuckDB reference: q9 1,324,639, q6 1,380,903, q5 110,290, q8 54,686 at 1,000 persons and 20,000 messages; q9 7,952,866 at the skeleton slice; q9 1,120,994,930, q6 1,174,390,566, q5 166,691, q8 82,662 on all 9,892 persons), so every answer digest stays as it is.

## What changes

1. `graph_common.LSQB_QUERIES`: q5 and q8 `tag1.id <> tag2.id` to `tag1 <> tag2`; q6 and q9 `person1.id <> person3.id` to `person1 <> person3`; the comment block above them loses the second bullet. Neo4j, Memgraph, and FalkorDB run the same shared texts (Memgraph overrides q3 only, FalkorDB q1 only), so the change reaches them too.
2. `graph_common.TIER_EXCLUDED` and DECISIONS #109: the `sf1full` exclusions rest on ArcadeDB measurements of the rewritten texts (q9: "602 s on a laptop skeleton slice"; q6: a 1,384 s first touch on the full network). With LSQB's texts, on all 9,892 persons with 30,000 messages, q9 takes 1.6 s (pin) and 1.9 s (main) and q6 takes 8.9 s and 5.9 s on the lane's view, 0.033 s and 0.038 s on a view over every type (companion issue), on the laptop's E cores. The slice caps messages at 30,000, so each person's edge list is shorter than on the full network, where the walks are longer: the full-network first touch on mini is the number that decides. SurrealDB's 2,146 s on q9 still stands, but #109 excludes a query only when it is "not measurable at this size for anybody", and upstream's runner reports q9 at LSQB SF1 at 1.2 s (ArcadeDB), 6.2 s (Kuzu), 7.8 s (DuckDB), and 59 s (Neo4j) on their machine. The exclusion is the user's to decide again.

## Fairness (for the user)

- Parity, not an edge: LSQB's own text is the benchmark's definition, and it is what LSQB runs on Neo4j and Memgraph and what upstream runs on ArcadeDB. The rewrite was ours.
- On the other engines: the Neo4j yardstick (same harness adapter, same slice, both texts) is faster with LSQB's text too: q9 0.095 s with the lane's text against 0.069 s with LSQB's at 1,000 persons, 0.548 s against 0.314 s at the skeleton slice, and q6 0.088 against 0.058 and 0.496 against 0.312 (same answers), so the rewrite costs Neo4j 1.4x to 1.7x as well. LadybugDB, DuckPGQ, ArangoDB, MongoDB, and SurrealDB run their own texts and do not move.
- The open question is not the text but the operator: ArcadeDB answers these four counts with count-specific operators that never build the rows (the anti-join one walks each person's two-hop frontier once and multiplies by interest counts). That is ArcadeDB's planner doing what its docs and its own LSQB runner expect for `RETURN count(*)`, the same kind of factorised count LadybugDB performs; the page should say so in the LSQB note so a reader does not read q9 as a row-materialising traversal benchmark.
- The memory rule "free for them, decisive for us" (take the setting that does not flatter ArcadeDB) is about protocol knobs. Here the alternative to LSQB's text is a text we wrote; keeping it would keep a deviation from the benchmark in place because it hurts us.
- Each engine must accept the node form: Neo4j does (LSQB's own text), Memgraph does (LSQB's memgraph text uses it), FalkorDB is unverified here; if it refuses, it keeps the property form in its own override with the error recorded, as DECISIONS #92 does for its q1.

## Before the re-pin

Smoke the four new texts on every Cypher engine (digests unchanged), and decide #109's exclusion again with the new ArcadeDB first touches. CAMPAIGN section 7 row: new.
