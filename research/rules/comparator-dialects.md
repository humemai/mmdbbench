# Comparator dialects: what works, what does not, and where it is written down

MOVES WHEN: the benchmark code moves to humemai/dbbench (about December 2026); this file moves with the benchmark docs (it is the evidence that the comparators got fair queries). Until then it stays here.

One section per engine. The point of this file is that the next dialect
problem starts from what we already learned rather than from scratch, so
every entry names the construct, the engine version it was tested on, what it
did, and the documentation page that describes it.

Rule of the file (DECISIONS #92): a query we failed to write is evidence
about our fluency, not about the engine. An entry that says "cannot be
expressed" has to name the constructs tried and what each one did wrong.

---

## SurrealDB / SurrealQL

Tested 2026-09-14 on the two versions the campaign pins, both through the
`surrealdb==2.0.0` Python SDK:

* **embedded**: surrealdb-core **2.3.10**, the core compiled into SDK 2.0.0,
  on its SurrealKV disk store (`surrealkv:///tmp/...`).
* **served**: server **v3.2.4+20260803.93ab219** on RocksDB
  (`surrealdb/surrealdb@sha256:6a500236...`).

Corpus for every measurement below: the L2 lane's shared synthetic social
graph (`graph_common.gen_persons` / `gen_edges`), `person` records keyed by
`RecordID("person", i)` and `knows` as a `TYPE RELATION` edge table loaded
with the SDK's bulk `insert_relation`. Answers were checked against a plain
Python enumeration over the same generator, not against another engine.

### Constructs that work

| Construct | Version | Note |
|---|---|---|
| `array::intersect(a, b)` | 2.3.10, 3.2.4 | Set intersection that **keeps `a`'s duplicates**: `array::intersect([1,2,2,3],[2,2,3,4])` is `[2,2,3]`. So it is a filter of `a` by membership in `b`, not a set operation on both sides. |
| `array::filter(arr, \|$c\| <expr>)` | 2.3.10, 3.2.4 | The closure **captures the fields of the row being projected**. `array::filter(->knows->person, \|$c\| $c > id)` returns 0 items for the highest-id person, which is the proof that `id` inside the closure is the outer record's. This is the only correlated filter that was made to work. |
| Record ids compare directly | 2.3.10, 3.2.4 | `person:3 < person:10` is `true` and `person:30 < person:4` is `false`, so a numeric record id sorts numerically and no `.id` projection is needed. |
| `->knows.out` / `<-knows.in` | 2.3.10, 3.2.4 | Reads the destination record id **off the edge record**, without fetching the destination. Same set as `->knows->person` / `<-knows<-person`, very different cost (below). Only valid as a **single** hop; see the traps. |
| Two-level subquery for GROUP BY on a computed value | 2.3.10, 3.2.4 | `SELECT ... FROM (SELECT count(->knows) AS deg FROM person) GROUP BY deg`. The one-level form does not group (this is the 2026-10 `degree_dist` finding, DECISIONS #82b). |
| Subquery in `FROM` to order an aggregate | 2.3.10 | `SELECT * FROM (SELECT ... GROUP BY c) ORDER BY n DESC` -- on 2.3.10 an `ORDER BY n` written after `GROUP BY c` sorts by the group key instead (BUGS F31). 3.2.4 accepts both. |
| `GROUP ALL` | 2.3.10, 3.2.4 | Table-wide aggregation, needed whenever the projection is only an aggregate. |
| `EXPLAIN FULL` | 2.3.10, 3.2.4 | 2.3.10 prints `Iterate Table` / `Iterate Index`; 3.2.4 prints a tree with `TableScan`, a `predicate`, a `pre_decode_filter` verdict and per-operator `elapsed_ns`. Useful, and the fastest way to confirm a predicate is not indexable. |
| Recursive idioms `{3+path}(->knows->person)` | 2.3.10, 3.2.4 | Returns **every walked path as an array**, so an intermediate vertex IS nameable in SurrealQL. Introduced 2.1 (`{n..m}`) and 2.2 (`+path`, `+collect`, `+shortest`). Correct, and far too expensive to use for a whole-graph analytic (1.7 s for the 3-paths out of ONE person at 300 persons). |
| Multi-statement query text | 2.3.10, 3.2.4 | `BEGIN; ...; COMMIT;` works through `db.query()`. |

### Constructs that do NOT work, and what they do instead of failing

These are the dangerous ones: none of them raises, all of them return a
plausible wrong answer.

| Construct | What it actually does |
|---|---|
| `$parent` inside an idiom filter: `->knows->person[WHERE id > $parent.id]` | **Silently unfiltered.** For the highest-id person it returns all 7 neighbours where the answer is 0. `$parent` is documented for subqueries only, and there it works; in an idiom filter it resolves to nothing and the comparison passes. This is what made the first ordered triangle count return 3,656 against a true 2,452. |
| `$parent` inside a closure: `array::filter(arr, \|$c\| $c > $parent.id)` | Same: unfiltered. Use the bare field name, which the closure captures. |
| `$this` inside an idiom filter: `->knows->person[WHERE id > $this.id]` | Returns an **empty** array. `$this` is not the outer record there. |
| Chained `.out`: `->knows.out->knows.out` | **Wrong answer, no error.** At 600 persons it returned 4 where the two-hop distinct count is 286. The `.out` shortcut is valid for one hop from a record or a record link and does not chain. Use `->knows->person->knows->person` for multi-hop. |
| Arithmetic or a cast wrapped around an aggregate: `SELECT <int>(math::sum(n)/3) ... GROUP ALL` | `Incorrect arguments for function math::sum(). Argument 1 was the wrong type. Expected a array but found 1`. An aggregate has to be the whole projected expression; wrap the query instead. |
| `int / int` in a projection | Integer division. `SELECT c, s/n AS a ...` over integer sums returned `52` where the mean is `52.2169`, which would have made a digest disagree on a number that looked right. |
| `LET $a = [...]; SELECT ... FROM $a;` through the SDK | Returned `None` through `db.query()`. Not investigated further; the queries below need no parameters. |
| `SELECT ... FROM <array of record ids>` | Documented (`SELECT * FROM [person:1, ...]`) and works with a literal array; it was the parameter form above that came back empty. |

### Cost: the same set, two spellings, and the preference inverts

`->knows->person` fetches every neighbour's whole record. `->knows.out`
reads the id off the edge and fetches nothing. Same answer, and on the
triangle count below:

| Spelling | core 2.3.10, 1,000 persons / 19,697 edges | 3.2.4, 2,000 persons / 40,833 edges |
|---|---|---|
| `out->knows.out` + `in<-knows.in` | **16.4 s** | 7.3 s |
| `out->knows->person` + `in<-knows<-person` | 85.9 s | **1.7 s** |
| mixed (either one arrow, one field) | 52.5 s / 57.0 s | 4.6 s / 4.8 s |

So 2.3.10 pays 5.2x for the record fetch the arrow form forces, and 3.2.4
plans the arrow form 4.2x better than the field form. There is no spelling
that wins on both. `l2_graph.py` gives each arm its own: the embedded class
carries the `.out`/`.in` text, `SurrealGraphServer` overrides that one entry
with the arrow text. Both texts are in the file so the choice can be checked.

A separate measurement of the same effect, isolated: summing
`array::len(out->knows.out)` over the edge table is 1.4 s where
`array::len(out->knows->person)` is 8.3 s (200 persons, 2.3.10), for
identical output.

### Indexes

The graph adapter defines **no** index, and does not need one:
* every OLTP access is `FROM ONLY person:<id>`, which the documented
  planner resolves as a record-id lookup rather than a scan;
* arrow traversal is a `GraphEdgeScan` off the record itself, with no
  secondary index in the plan (SurrealDB's own reference guide);
* the OLAP queries scan `knows` whole by construction, and `EXPLAIN FULL`
  on 3.2.4 reports `TableScan` with
  `pre_decode_filter: no (unsupported predicate)` for
  `WHERE in.city = out.city`, which is a correlated comparison between two
  dereferenced links and is not indexable in any engine here.

### Whole-graph analytics: the edge-table scan is already the cheap shape

Two vertex-centric rewrites of the OLAP queries were tried on 2.3.10 at
2,000 persons, both returning the identical top-ten:

| Query | current (scan `knows`, dereference `in`/`out`) | vertex-centric (scan `person`, traverse) |
|---|---|---|
| `same_city_edges` | **2.15 s** | 13.55 s |
| `friend_age_by_city` | **1.84 s** | 14.03 s |

Dereferencing a link on a row of an edge scan is much cheaper than
traversing from a person, which is the opposite of the intuition that
started the rewrite. `array::len(->knows)` and `count(->knows)` are
indistinguishable (`top_degree` 1.86 s vs 1.90 s, `degree_dist` 1.82 s vs
1.89 s). Conclusion: there is nothing materially cheaper to write for the
four aggregate queries, and the SF10 timeout is not a query-shape defect.

### Why the SF10 analytics cell timed out, from the published numbers alone

The page carries "SurrealDB (embedded) at SF10 (73k people): the analytics
cell exceeded its 2 hour budget ... there is no row." Nothing in it is
quadratic. SF1 to SF10 is 10.52x the records (190,515 to 2,004,161, from
each row's own `ingest vertices+edges/s` times `ingest total s`), and every
engine's three OLAP p50s grow by about that much:

| engine | avg friend age | same city | most friends |
|---|---|---|---|
| SurrealDB served | x11.33 | x11.48 | x9.08 |
| Neo4j | x11.58 | x14.61 | x10.47 |
| ArcadeDB embedded | x10.87 | x10.90 | x9.66 |

SurrealDB's served arm sits inside the band its comparators define, so the
traversal plan does not degrade with size. Projecting the embedded arm's own
SF1 p50s at the corpus ratio gives 27.1 s + 23.6 s + 14.1 s = **64.8 s per
iteration**, and the September protocol ran **100 timed iterations of each of
the three**: 1.80 h of queries, plus 145 s of projected ingest, plus an
untimed warmup pass per query, plus container start and corpus streaming.
That is a cell landing a little over a 2 h budget, which is what happened.

The cause is therefore the iteration count against an engine that is 3.2 to
3.7x slower per pass than its own served twin (2,578 vs 691 ms, 2,245 vs 690
ms; `most friends` is 12.9x), not the query. The October instrument already
bounds it: `OLAP_BUDGET_S` (300 s per query, cold pass inside the budget,
DECISIONS #82b) turns the four aggregate queries into about 20 minutes total
and records `<query>_censored` with the iteration count actually taken.

### The triangle count, which this adapter declared unexpressible until 2026-09-14

Old reason on the row: "SurrealQL arrow traversal returns a path's endpoint
set and names no intermediate vertex, so the per-path id ordering that counts
each triangle once cannot be written." True about the construct tried, false
about the language: the intermediate vertex does not have to be named if the
path pattern is turned into a set intersection over the edge table.

```surql
SELECT math::sum(n) AS n FROM (
  SELECT array::len(array::filter(
      array::intersect(out->knows.out, in<-knows.in), |$c| $c > in)) AS n
  FROM knows WHERE in < out) GROUP ALL
```

One row of `knows` is the `a -> b` leg: `in` is a, `out` is b, `WHERE in <
out` is `a.id < b.id`, and the third vertex is any record b points at that
points back at a, which is `N+(b) INTERSECT N-(a)`; `|$c| $c > in` is
`a.id < c.id`. Each row therefore contributes the triangles whose
smallest-id vertex is its own `in`, and the sum counts every triangle once,
which is exactly what the Cypher
`MATCH (a)->(b)->(c)->(a) WHERE a.id < b.id AND a.id < c.id` does.

Checked against a Python enumeration over the same generator at 200 / 300 /
600 / 1,000 / 2,000 / 10,000 persons: 1,836 / 2,452 / 2,999 / 2,469 / 2,776 /
2,875, exact on both engine versions and on every spelling of the two hops.
2,776 at 2,000 persons is the L2 micro corpus, whose published digest
`df1608993cab5d29` is the one Neo4j, LadybugDB, ArangoDB and both ArcadeDB
arms already agree on.

Verified through `runner.py` on the laptop (micro, one rep, tier sweep,
`BENCH_GRAPH_OLAP_BUDGET_S=45`, rows in
`results/runs_surreal_dialect.jsonl`): both SurrealDB arms record
`res_triangles_digest = df1608993cab5d29`, sample `(2776)`, which is the
digest ArcadeDB embedded, ArcadeDB server, Neo4j, LadybugDB and ArangoDB
record for the same corpus. `equivalence_check.py` over those rows plus the
skeleton sweep's: 0 failures, 32 groups agreeing, and the E4 declared-absence
section is now empty for this lane. The other four OLAP digests are
unchanged by the edit. SF1 could not be checked on the laptop: there is no
LDBC corpus under `$HOME/bench-data`.

Cost on core 2.3.10 (laptop, one cold pass, `.out`/`.in` spelling):

| persons | edges | cold pass | ms per edge |
|---|---|---|---|
| 2,000 | 40,833 | 38.1 s | 0.93 |
| 10,000 | 206,713 | 227.0 s | 1.10 |

About `|E|^1.1`: mildly superlinear because the generator's mean degree grows
with n and the work per edge is `deg(u) + deg(v)`. Extrapolating to SF10's
roughly 1.9M edges gives a cold pass in the tens of minutes on the embedded
arm, which is an extrapolation across a corpus change as well as a size one
and has not been measured. The 3.2.4 server runs the same corpus at 2,000
persons in 1.7 s, i.e. about 22x faster than the embedded core.

Caveats this formulation carries, neither of which is live for our corpora
(the synthetic generator emits no self-loop and no duplicate edge, and the
LDBC projection loads each undirected KNOWS pair once):
* a self-loop would let `c` be `a` or `b`;
* a duplicate `b -> c` edge multiplies correctly (intersect keeps the left
  side's duplicates) but a duplicate `c -> a` edge does not.
* on a graph with no edge satisfying `in < out`, `GROUP ALL` over an empty
  set may return no row where Cypher returns one row holding 0.

Rejected on the way, with what each one did:

| Attempt | Result |
|---|---|
| `->knows->person->knows->person->knows->person` filtered at the end | The three-hop endpoint set, with no b and no c to compare against a. This is the construct the old "unexpressible" note described, and the note was right about it. |
| `{3+path}(->knows->person)` recursive idiom | Correct, and it DOES name every intermediate vertex, so the old reason's premise is false. 1.7 s for one person's 3-paths at 300 persons, i.e. hours for a whole-graph count. Kept here because it is the honest refutation of the old note. |
| `[WHERE id > $parent.in]` on the intersection | 3,656 against a true 2,452: the filter is a no-op (see the traps table). |
| `array::intersect(->knows->person->knows->person, <-knows<-person)` summed and divided by 3 | 848 against 2,452. The two-hop traversal's multiplicity does not survive the intersection. |
| Same, without the `in < out` prefilter, summed and divided by 3 | Exactly correct (each directed 3-cycle is counted once per edge, so the sum is 3x the answer), and 2x slower than the ordered form because it visits every edge instead of half. Not used; the ordered form is the faithful translation and needs no division. |
| `<int>(math::sum(n)/3)` in the same projection | Type error on the aggregate (see the traps table). |

### Documentation used

* Idioms, graph arrows, destructuring, recursive paths: <https://surrealdb.com/docs/surrealql/datamodel/idioms>
* Built-in parameters, `$parent`, `$this`: <https://surrealdb.com/docs/surrealql/parameters>
* Array functions and their closure forms: <https://surrealdb.com/docs/surrealql/functions/database/array>
* SELECT, `FROM` targets, `SELECT VALUE`, `GROUP ALL`, subqueries in projections: <https://surrealdb.com/docs/surrealql/statements/select>
* Record ids and their ordering: <https://surrealdb.com/docs/surrealql/datamodel/ids>
* Record links vs graph relations, and the `GraphEdgeScan` statement: <https://surrealdb.com/docs/learn/data-models/graph/record-links-vs-graph-relations>
* Graph traversal: <https://surrealdb.com/docs/learn/data-models/graph/graph-traversal>
* Recursive traversals: <https://surrealdb.com/docs/learn/data-models/graph/recursive-traversals>
* Performance best practices, the planner, record-id access, EXPLAIN: <https://surrealdb.com/docs/surrealdb/reference-guide/performance-best-practices>

### Open leads, not acted on (both still true on `repin-prep`, 2026-09-29)

* `hop2` and `hop3f` in the OLTP read set still use
  `->knows->person->knows->person` under `array::distinct`. The `.out`
  shortcut does not chain (traps table), so the 6x is not available there
  as written. On 2.3.10 `array::distinct` is itself quadratic (below), so
  the multi-hop cost wants an `EXPLAIN FULL` at the next re-pin, not a
  guess.
* `person_scan` (untimed readback) is `WHERE pid >= $f` over `person`, a full
  table scan. It is untimed, so it costs only wall clock, but a
  `DEFINE INDEX ON person FIELDS pid` would remove it.

## SurrealDB, time series on a plain table (2026-09-15; 2.3.10 embedded, 3.2.4 served)

Works on both. `time::floor(datetime, duration)` and `time::group(datetime, 'hour')` produce epoch-aligned buckets identical to the other engines' truncation (digests match on all six queries). A datetime literal `d'…'` compares with a datetime field; a bare string does not. A composite `DEFINE INDEX … FIELDS host, ts` serves an equality prefix plus a range on the second field and a `host = x ORDER BY ts DESC LIMIT 1` (EXPLAIN shows an index iterate with prefix and ranges on 2.3.10 and a backward index scan on 3.2.4). A timezone-aware Python datetime inserted through the SDK is stored and read back as a datetime.

Trap. On 2.3.10, `GROUP BY h ORDER BY h DESC LIMIT 5` returns the first five buckets ascending, with no error (the same shape as BUGS F31). The arm wraps it in `SELECT * FROM (…) ORDER BY h DESC LIMIT 5`, which both versions answer correctly at the same speed.

Cost. An all-host range scan is about 35 microseconds per row on 2.3.10 (62 s at 2.59 million rows) and about 1.2 on 3.2.4 (3.1 s). The (host, ts) index cannot serve it on either, as on SQLite. A bare count is 2.3 microseconds per row on 2.3.10, so the range filter plus bucketing is the cost, not the scan. This is why the lane gained a per-query budget (DECISIONS #100).

Docs: surrealdb.com/docs/surrealql/functions/database/time, …/datamodel/datetimes, …/statements/define/indexes.

## ArangoDB, time series on a plain collection (2026-09-15; 3.12.11)

Works. `DATE_TRUNC(ms, 'minute'|'hour')` returns an ISO string the digest reads as an instant; `DATE_ROUND(ts, 1, 'hour')` gives the same bucket. A persistent index on `["host","ts"]` serves equality plus range and the sorted last point (explain shows the index node). `MAX` over doubles comes back as an integer when integral, the same VelocyPack behaviour as the SUM note above; the digest's numeric coercion absorbs it. `COLLECT` with two keys, one function-derived, groups correctly.

Docs: docs.arango.ai/arangodb/3.12/aql/functions/date/ (the site refuses fetchers; the same page is `site/content/arangodb/3.12/aql/functions/date.md` in the arangodb/docs-hugo repository), …/index-and-search/indexing/working-with-indexes/persistent-indexes/.

## SurrealDB, served disk (2026-09-15; 3.2.4, RocksDB store)

The server's empty footprint is about 74 MB of which nearly all is RocksDB's preallocated write-ahead log (1.1 times the 64 MB memtable). Writes land inside it until the memtable flushes, so container growth reads zero for any corpus under roughly 60 MB and only segment files count after that. Read a 0.0 disk cell on a small tier as a floor, never as a size (BUGS F51).

## SurrealDB, lifecycle on the embedded store (2026-09-16; core 2.3.10 via SDK 2.0.0, SurrealKV)

Open cost is proportional to what is stored, close is free: a clean open and close is 2.8 ms empty, 29 ms at ten thousand documents, 325 ms with ten indexes defined, 614 ms for ten thousand vertices with forty thousand relations, and close itself is about 0.01 ms, so the cost sits in open, where the commit log is re-read. Persistence across close and reopen holds, the HNSW index included. Removing a ten-thousand-vector HNSW index takes about 650 ms.

Spellings that reproduce ArcadeDB's answers: `SELECT count() AS n FROM T GROUP ALL` returns one row that digests equal to a `count(*)`; `SELECT VALUE ->E->P FROM P LIMIT k` then `array::flatten` reproduces an expand-then-limit count. `DEFINE INDEX ... MTREE` is still accepted by the 2.3.10 core though absent from the current documentation, which lists HNSW, DISKANN, and brute force. `DEFINE TABLE ... TYPE` accepts only NORMAL, RELATION, and ANY: no time-series type, no analytical view, and no sparse index type, each a parse error captured on the rows. Define every table and index before the first timed write; implicit table creation otherwise lands inside it.

Docs: surrealdb.com/docs/surrealql/statements/define/indexes, …/operators (the knn operator), …/statements/define/table.

## Memgraph, graph (2026-09-17; 3.13.1, in-memory transactional)

Every L2 query runs verbatim through the neo4j driver; the only differences from Neo4j are `CREATE INDEX ON :Person(id)` and a synchronous index build, so no await step. Durability read from `SHOW CONFIG`: the default keeps a WAL flushed every 100,000 transactions (strace: one fsync over three thousand commits), strict flushes every transaction (one per commit). Two image defaults are host-sized and overridden under the cpuset: `bolt-num-workers` and the snapshot thread count both come up at the host core count, set to the cpuset width and read back onto the row. `memory-limit=0` ignores the cgroup and reports the whole host, so the runner sets it to 90 percent of the cap; the graph costs about 1.1 KiB per object, so SF10's 73k persons and 1.9M edges need about 2.3 GiB, inside the tier's cap. Docs: memgraph.com/docs/database-management/configuration.

## FalkorDB, graph (2026-09-17; 4.20.6 on Redis 8.6.3)

Every L2 query runs verbatim via GRAPH.QUERY; the only difference from Neo4j is the unnamed `CREATE INDEX`. Persistence read from `CONFIG GET`: the default is RDB snapshots only, no fsync per commit (strace: zero over three thousand writes), strict runs append-only with fsync always (one fdatasync per write). Three image defaults are hostile to a benchmark and are all overridden and recorded: a one-second query timeout that aborts a slow analytics query, a 10,000-row result cap that is the same silent-truncation trap as ArcadeDB's HTTP path, and a host-sized thread count; the bundled browser process is turned off. Docs: docs.falkordb.com/configuration.html, /operations/durability.html.

## DuckDB / DuckPGQ, graph (2026-09-18; duckdb 1.5.4 + duckpgq f386a6c)

Added on the October branch after DuckDB was re-pinned to 1.5.4 (#103d, #103e), and on the September page by stage qEB on 2026-09-19, where it has rows on the interactive graph table at SF1 and SF10: the SQL/PGQ extension has no community build for 1.5.5, so every DuckDB arm is meant to sit at 1.5.4 where it does. On September that move is half done (BUGS F61): this arm is at 1.5.4 and the other DuckDB arms are still at 1.5.5. It expresses all twelve graph queries, none declared. A property graph is defined over the persons and knows tables (`CREATE PROPERTY GRAPH pg VERTEX TABLES (Person) EDGE TABLES (knows SOURCE KEY (src) REFERENCES Person(id) DESTINATION KEY (dst) REFERENCES Person(id))`) and read with `FROM GRAPH_TABLE (pg MATCH ... COLUMNS (...))`, aggregation and GROUP BY in the outer SQL, multi-hop chains and the three-cycle triangle closing on the first vertex. The property graph is a live view: a plain-SQL insert or delete on the underlying table is visible to the next MATCH with no redefinition, so the transactional writes are plain SQL by design. The constraint that bites: every edge pattern must bind a variable, `-[:knows]->` raises a ConstraintException, so anonymous edges are not allowed. Digests match every other graph engine on all twelve. Docs: duckdb.org/docs/stable/core_extensions/duckpgq.

## LSQB's nine on every graph engine (2026-09-18, capped SF1 slice; full scale is the bench host's)

All nine agree on all nine engines; no cell declared, every disagreement was ours. Per engine, what it took:

- **SurrealDB 2.3.10 embedded and 3.2.4 served.** `<->knows<->person` is not the undirected neighbourhood: it yields both endpoints of every incident edge, so 2,000 persons produced 28,048 hits and 1,574 of them contained themselves; the undirected set is `->knows->person` union `<-knows<-person`. Multi-hop traversal keeps path multiplicity, so the LSQB counts are sums over the pinning vertex of products of leg counts, or set operations on the neighbour arrays. Version split: 2.3.10 keeps multiplicity when traversing off a parenthesised array, 3.2.4 keeps one hit per element, and `array::map` behaves the same on both, so q9 uses it. 3.2.4 rejects a `count()` or `math::max()` nested under `math::sum()` with `InternalError: Invalid query: Nested aggregate functions are not supported`; q6 and q7 use `array::len` and `array::max` there. Every LSQB cell censors on the embedded arm even on the slice (q1 280 s cold), so at full scale the table will show its budget line on all nine.
- **Memgraph 3.13.1.** The planner follows the written clause order; LSQB's q3 order ran past the hour on the slice, the same clauses with the KNOWS triangle first answered in 50 s. Put the selective pattern first.
- **FalkorDB 4.20.6.** Anonymous nodes in a long chain lose path multiplicity: the eight-label q1 returned 2,393 anonymous against 300,871 named, and hop by hop the anonymous count equals `count(DISTINCT [id(country), id(forum)])` exactly, so intermediates are folded into a boolean product. Naming every node, or every edge, restores the count. Characterised from the engine's answers, not from docs; a candidate upstream defect, not filed.
- **DuckPGQ f386a6c.** Beyond binding every edge variable, a re-used vertex variable must repeat its label (`(p1:Person)` every time, never bare `(p1)`), else `ConstraintException: All patterns must bind to a label`.
- **MongoDB 8.2.12.** q1 had the tag joined to the post where the Cypher joins it to the comment, and q2 lacked the Post filter so replies to comments counted; both translation errors, both express fully with the undirected knows collection and per-edge collections.
- **LadybugDB 0.19.1** and **ArangoDB 3.12.11**: nothing dialect-level (Ladybug's was a rel-table name). Ladybug and DuckPGQ answer all nine uncensored on the slice, q9 in under half a second; everyone else censors q9 at the budget.

## What the October audit taught (2026-09-26 to 2026-09-28)

Found by re-pin item 2 (every engine binds its values, DECISIONS #116) and the post-landing triages. F132, F133, and F134 are fixed on main and re-measured by the qOM stage (DECISIONS #117); F130 and F147 are fixed on `repin-prep` and reach the rows at the re-pin; the engine-side items are the engines' own.

- **SurrealDB, one request is not one transaction** (core 2.3.10, SDK 2.0.0; BUGS F130). Statements joined by `;` each run in their own transaction unless the request says `BEGIN ... COMMIT`, and `CREATE ...; THROW 'boom'` left the record behind with no exception from the SDK. Wrap every multi-statement write.
- **SurrealDB, address records by id, not by a field** (BUGS F132). `WHERE pid INSIDE $ids` on an unindexed field is a table scan (2,659 ms p50 bound, 3,638 pasted, at 50k products); `FROM $ids` over `RecordID` objects answers the same in 15.7 ms. If an arm already reaches a row by record id elsewhere, every step must.
- **SurrealDB 3.2.4 server, an HNSW defined before a bulk load builds in the background** (BUGS F134; filed as surrealdb#7543, and #7542 for `CONCURRENTLY` returning the whole table or nothing). `INFO FOR INDEX` says `ready, pending 0` while one core builds for minutes, and KNN in that window is seconds and returns 8-9 of 10 rows. The blocking `DEFINE INDEX` after the load is honest. Fixed on their 3.4 nightly; 3.3.0 (2026-09-28) adds only the honest `compacting` flag, and its answers in that window are still 3.2.4's (re-measured 2026-09-29, issues-trail); the harness waits for the build (DECISIONS #117).
- **Apache AGE 1.8.0 (PostgreSQL 18.6) runs every graph-lane Cypher text as written** (probed 2026-10-02, `repros/age-dialect/probe.py`): the four OLTP reads, the write, update, and delete, the five hand-written analytics queries, and LSQB's nine, each wrapped as `SELECT * FROM cypher('g', $$ ... $$) AS (<one agtype column per RETURN item>)`. AGE gives a vertex one label, so LSQB's `(:Message)` supertype is modelled by PostgreSQL table inheritance: create the `Message` label, then `ALTER TABLE g."Post" INHERIT g."Message"` (and `Comment`); `MATCH (m:Message)` then finds both and `label(m)` still reports each own label (`repros/age-dialect/inherit.py`). Without it, q4, q5, q7, and q8 count 0. From the cross-model lane (BUGS F35): build edges by vertex id (`WHERE id(a) = r.s`), not by a property map inside `UNWIND`, which scans per row; and filter with `WHERE a.pid = x`, not `{pid: x}`, which skips the expression index.
- **LadybugDB, fit it to the cell yourself** (BUGS F160; LadybugDB/ladybug#1070). `ladybug.Database(path)` with no arguments sizes its threads from the host (`hardware_concurrency()`, 20 on mini's 12-CPU cells) and its buffer pool from host RAM (0.8 of 61 GB against a 24 GB cap); pass both. Fixed upstream for the pool (#1075, from the cgroup limit), not for threads.
- **LadybugDB, a variable-length aggregate materialises every walk** (LadybugDB/ladybug#475). `RECURSIVE_EXTEND` then `AGGREGATE` holds all paths before counting (4.4 GiB and 52 s at 50k persons per type; OOM-killed at full size); PR #1080's grouped operator counts during the recursion (0.6 s, 0.15 GiB), not in a stable release yet.
- **LadybugDB 0.21.0, `COPY` of a DOUBLE column was quadratic** (LadybugDB/ladybug#1071, fixed by #1074): the chunk split re-ran a full compression analysis per batch; load DOUBLE-heavy tables with 0.21.1 or later.
- **SurrealDB 2.3.10, `array::distinct` is quadratic** (`Array::uniq` removes each duplicate with `Vec::remove`; fixed in 3.x; DECISIONS #120). Over a second per start on the three-hop read once its filter kept half; the reason the graph lane's reads gained a per-read budget.
- **Apache AGE 1.8.0, loading and indexing the graph arm** (`pgage_graph` on `repin-prep`, 2026-10-02). A label is an ordinary table (`id graphid, properties agtype`; an edge label adds `start_id, end_id`), and AGE 1.8 creates the vertex primary key and the edge `start_id`/`end_id` btrees itself. So the bulk path is PostgreSQL `COPY ... FROM STDIN` into the label tables, writing the graphid the label's sequence would assign (`(label id << 48) | n` in insertion order) and `setval`-ing the sequence after, so a timed `CREATE` continues from there: 20,000 persons in 0.12 s and 418,599 edges in 2.9 s on the laptop, against the cross-model lane's `UNWIND ... CREATE` at 3.7 minutes per 150,000 edges. AGE's own `load_labels_from_file` reads a server-side CSV, which a served arm does not share with its client. Graph names need at least three characters (`create_graph('g')` fails "graph name is invalid"). The one added index is a btree on `agtype_access_operator(properties, '"id"'::agtype)`, which `WHERE p.id = $id` uses with the value bound: point 7.76 to 0.13 ms, hop1 8.08 to 0.49, hop2 13.8 to 4.4, hop3f 126 to 59 at 10,000 persons (`repros/age-dialect/index_probe.py`). Server defaults read back on the row: `work_mem` 4MB, `jit` on, `max_parallel_workers_per_gather` 2, and PostgreSQL does plan the triangle query in parallel.
- **Apache AGE, a btree scan starting at a `>=` bound skips the equal key** (filed as apache/age#2587, open). Every release from 1.6.0/PG16 to master/PG18, Cypher or SQL, expression index or plain agtype column: through the index `>= 995` gives 996 to 1000, and `>= 5 AND <= 5` gives 0 rows while `= 5` gives 1; a DESC index or backward scan is right (`repros/age-index-range/`). It cost the graph arm its two CRUD read-back digests at micro (`q.id >= $f`, $f the first written id), declared in `equivalence_check.KNOWN_DISAGREEMENTS`.
- **Apache AGE 1.8.0, a bound list never reaches the index** (filed as apache/age#2582, open). `WHERE n.pid IN $param` is a Seq Scan through `agtype_in_operator` (25.2 ms) where the same list pasted is an Index Scan with `= ANY` (0.23 ms); `transform_AEXPR_IN` expands only a literal list. AGE's pid list stays pasted and the page discloses it.
- **DuckPGQ, no parameters inside `GRAPH_TABLE`** ([cwida/duckpgq-extension#75](https://github.com/cwida/duckpgq-extension/issues/75), someone else's issue). Values inside the MATCH are pasted; the outer SQL binds.
- **Neo4j, `avg()` keeps a running mean** (BUGS F147). It lands one ulp off an exact binary tie where engines that sum and divide land on it, so a six-digit digest split it from eight engines. Not a dialect error: the digest now rounds to twelve digits before six.
- **Qdrant, `QdrantClient(location=":memory:")` is not Qdrant** (BUGS F133). It is the client package's pure-Python local mode, a Python loop over every point, which DECISIONS had already rejected as a comparator; the composed stack used it by accident. Use the pinned server with a payload index on the filtered field.
