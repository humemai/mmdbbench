# Schema pattern for INT8 through SQL (OPEN-ITEMS #73 step 1)

JVM flags: measured with default object headers, without `-XX:+UseCompactObjectHeaders`; 2026-10-30, after the compact-headers rule of 2026-10-27; all arms ran with the same JVM flags, so ratios and directions hold; absolute heap after GC would be lower with -XX:+UseCompactObjectHeaders (caveat added 2026-11-02).

Written 2026-10-30 before any run. Untimed probe. Jars: upstream main 9b171025bb (`PINS`).

## Question

#73 (repros/sql-path-memory-73-20261027, main 1e30c60371) found that with the embedding inline in the entity record, `SELECT id FROM (SELECT expand(vectorNeighbors(...)))` loads each result record with its fp32 embedding, so after 2000 queries the page cache is 266.6 MiB for INT8 through SQL against 44.3 MiB through the Java API (50k x 768-d, efSearch 100).

If the embedding lives in its own type (`Emb`: `eid`, `entity` LINK, `embedding` with the LSM_VECTOR index) and the entity fields live in `Entity` (`id`, `title`, `score`, `emb` LINK), does SQL + INT8 stay near the Java-API page-cache figure, and what does fetching the entity fields cost?

Note the catch this probe tests: an `Emb` record still carries its own fp32 embedding, so reading an `Emb` record through SQL may fill the page cache exactly like reading an inline entity. The reverse link (`Entity.emb` with a UNIQUE index) lets the entity fields be fetched from the `Emb` RIDs alone, without reading any `Emb` record. Both directions are measured.

## Data

50,000 random unit vectors, 768-d (seed 7, same sequence in both schemas), 1 bucket per type, LSM_VECTOR COSINE, quantization NONE or INT8, graph built before closing. 2000 queries (seed 99), k = 10, efSearch 100, fresh JVM per step (JDK 25, docker, cores 14,15, 4 GB, -Xmx3g, as #73). Page cache = `PageManager.INSTANCE.getReadCacheRAM()`, heap after 3 x GC, VmRSS, taken after one warm-up search ("before") and after the 2000 queries ("after").

Both schemas carry the same entity fields: `id` INTEGER, `title` STRING (`entity-<id>`), `score` DOUBLE (`id * 0.5`).

## Arms (quantization NONE and INT8 for each)

Inline schema (`Doc`: id, title, score, embedding; controls, should reproduce #73):

| mode | what runs |
|---|---|
| `api-search` | `findNeighborsFromVector(q, 10, 100)`, RIDs only, no record read (the #73 Java-API figure) |
| `api-fetch` | the same, then load each result record, read id/title/score |
| `sql-rid` | `SELECT @rid AS r FROM (SELECT expand(vectorNeighbors(...)))` (does projecting only the RID load the record?) |
| `sql-id` | `SELECT id FROM (...)` (the #73 SQL arm) |
| `sql-fields` | `SELECT id, title, score FROM (...)` |

Split schema (`Entity`: id, title, score, emb; `Emb`: eid, entity, embedding):

| mode | what runs |
|---|---|
| `api-search` | as above, RIDs of `Emb` records only |
| `api-fwd` | search, load each `Emb` record, follow `entity`, read id/title/score |
| `api-rev` | search, look the `Emb` RID up in the unique index `Entity[emb]`, read id/title/score (no `Emb` record read) |
| `sql-rid` | `SELECT @rid AS r FROM (...)` |
| `sql-fwd` | `SELECT entity.id AS id, entity.title AS title, entity.score AS score FROM (...)` |
| `sql-rev` | `sql-rid`, then `SELECT id, title, score, emb FROM Entity WHERE emb IN ?` with the RIDs, rows put back in neighbour order (the query plan is printed to the log) |

## Rows correct

After the measurement, each step re-runs the first 200 queries and writes the sorted top-10 entity ids per query to `ids/<schema>-<quant>-<mode>.txt` (ids resolved through the mode's own path, or through the `Emb` record for the RID-only modes). Fetching modes also check `title == "entity-"+id` and `score == id*0.5`, and every query must return 10 rows; a violation exits nonzero. `run.sh` then requires, per quantization, identical files across all modes and both schemas. A difference exits nonzero and is reported with the overlap@10 (a difference between schemas only, with overlap near 1, would mean the two graph builds are not deterministic, not a wrong row). NONE vs INT8 overlap is printed for information only (INT8 may legitimately differ).

## What counts as "the pattern keeps the saving"

All of these, on the INT8 split arms, reading the `after` page cache of the steps that return the entity fields:

1. `sql-rev` (the pattern as a docs recipe: vector query, then entity fields from an index) has page cache <= 1.5 x the INT8 `api-search` figure of the same schema, and < 50% of the INT8 inline `sql-id` figure (the #73 266.6 MiB shape).
2. `sql-rev` is correct (rows check above) and its query plan for the entity lookup uses the index `Entity[emb]`, not a scan.
3. The inline controls reproduce #73's pattern: INT8 inline `sql-id` page cache > 2 x INT8 inline `api-search`, within 20% of NONE inline `sql-id`.

Reading the result:

- Criteria 1 to 3 hold: the saving is kept by the reverse-link pattern; `sql-fwd` is then reported as what the simple link costs (expected to reread `Emb` records and lose the saving).
- `sql-rid` (inline or split) near the `api-search` figure means projecting `@rid` does not load records; far above it means the result records are loaded whatever is selected, and the recipe needs the Java API or a different projection.
- Criterion 3 fails: the control did not reproduce #73 on this main; nothing about the split schema is concluded.
- Criterion 1 fails: the split schema does not keep the saving through SQL on this pin; the cost of that is the step-1 answer, and step (2) (bounded page cache) is where the INT8 saving would show.

Per-query times (untimed, `us_per_query`, one run per step on shared cores) are printed for information only; no latency claim is made from them. One run per arm: differences of a few percent between arms are not claimed.

## Files

`SchemaPattern73.java` (build and query steps), `run.sh JARS_DIR [N] [DIM] [NQ]` (all steps, comparison, exit code), `PINS`, `run.log` (full log), `run.out` (RESULT/compare lines), `ids/`.
