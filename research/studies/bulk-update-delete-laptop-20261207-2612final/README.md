<!-- REMOVE WHEN: ArcadeData/arcadedb-python#360 is closed and the figures are in the bindings docs (one recommended shape per case). -->
# bulk-update-delete-laptop-20261207-2612final (arcadedb-python #360): changing or removing many existing records, four shapes, both wheels

Pre-registration, written before any timed run. Rules change only by a new kit. Successor of `bulk-update-delete-ab-laptop-20261026` (never run: held on stale pins and the old night-queue plumbing; its arms, decision rule and checks are kept, the plumbing is the Tower's).

Question. What is the cheapest way, through the shipped Python API, to change or remove many existing records: ONE SQL statement, a SQL key loop, a record-API loop, or an UPSERT loop? How does the cost per row grow with N? Where does the share of rows touched change the answer? Each wheel (native `arcadedb`, JVM `arcadedb-jvm`) is scored alone; native and JVM are never compared here.

## Arms (inside one wheel; reference arm A)
| arm | update (`upd`) | delete (`del`) |
|---|---|---|
| A | `UPDATE T SET v = v + 1 WHERE g < 50`, one transaction, 50% of the rows | `DELETE FROM T WHERE g < 50`, one transaction |
| B | `UPDATE T SET v = v + 1 WHERE id = ?` per id, ascending, transactions of 10,000 | `DELETE FROM T WHERE id = ?` per id, transactions of 10,000 |
| C | `lookup_by_key` + `modify()` + `set` + `save()` per id, transactions of 10,000 | `lookup_by_key` + `delete()` per id, transactions of 10,000 |
| D | `UPDATE T SET v = v + 1 UPSERT WHERE id = ?` per id, transactions of 10,000 | none |
| E | the B loop in ONE transaction | the B loop in ONE transaction |
| Z | A again (A/A control) | A again |
| F, G, H | A at 1%, 10%, 100% of the rows (share sweep) | same |

Table `T`: `N` documents, `id` INTEGER UNIQUE index, `g` INTEGER NOTUNIQUE index (100 groups scattered over the ids), `v` the updated property (not indexed), five more payload properties (`bulk_gen.py`). Template databases are built once per wheel and N, untimed; each run copies one (not timed).

## Units (config.env)
N=100,000 carries every arm (share sweep, one transaction, A/A control, upsert); N=10,000 and N=1,000,000 carry A, B, C (growth with N, ten times each way). Both workloads, both wheels. Same explicit heap maximum for both wheels (`HEAP_MB`, 2048): the laptop compare lane holds 4 GB, and the engine's default of 50% of RAM would not fit it. Single client thread, no callbacks.

## Checks (a run without `CHECK ok` is not scored)
`bulk_ab.py`: backend is the wheel's; pre-state count and about 70 stored records equal the generator; the id index serves `id = 7`; every touched row done; after REOPENING the database: count, per-group count and sum(v), the sampled records through the UNIQUE index, and counts through the NOTUNIQUE index. Figures: `wall_s` (pattern plus close, gating), `us_per_row`, `peak_rss_mib`, `db_bytes`.

## Decision rule (implemented in score.py)
Per unit, per round ratio X/A (B vs C, D, E also against B), median with 95% bootstrap interval, round 0 dropped. Verdict: `no difference` when the interval holds 1.00 or lies inside 0.97 to 1.03, else the arm with the lower time is named. The gate is `wall_s`, or `us_per_row` when the two arms touched different row counts. Recommendation per (wheel, workload): the loop with the lowest median among those clearly faster than the statement, else the single statement. E/B decides chunking advice (time, and peak RSS ratio). Share sweep: F/A, G/A, H/A of `us_per_row`, no verdict word. Growth: median `us_per_row` of A, B, C at each N.
Validity: at least 10 clean pairs and relative interval width (hi - lo) / median <= 0.10 for every gating comparison, and an A/A control (Z/A) whose interval holds 1.00; else the unit is WEAK and is rerun as another OUT, never reported.

## Pins (config.env, SHA256SUMS)
Wheels `26.12.1`, linux x86_64: `uv run --no-project --python 3.12 python -I fill_pins.py 26.12.1` reads PyPI's JSON, writes the file names, sha256 and URLs into config.env and rewrites SHA256SUMS. Until then the six values read PENDING and `fetch_wheels.sh` refuses. Python 3.12, numpy 2.5.4, JPype1 as the JVM wheel resolves it. The study of 2026-12-04 on the 26.12.1.dev2 wheels (kit bulk-update-delete-laptop-20261207-2612final) is the pre-release baseline: 8 of 12 units read, 4 WEAK.

## Run
Queue (Tower, never by hand): `queue_add study=bulk-update-delete-laptop-20261207-2612final out=smoke host=laptop lane=compare2 memory_gb=<declared>`; after `smoke/PASS`, the same with `out=main`. `STUDY_DRY=1 HUMEM_HOST_CPUS=a,b OUT=smoke bash run_ab.sh` is a rehearsal elsewhere. `OUT/analysis.txt` is the scorer's text. Numbers into the issue are generated from `OUT/rows.jsonl` by script.
