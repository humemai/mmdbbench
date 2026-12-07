<!-- REMOVE WHEN: the verdict is folded into the native result-path decision (columnar/binary query results built or dropped) and PR #<N> (bulk reply copy) is merged or closed. No number here goes into public docs. -->
# How much of the native wheel's warm query time is the JSON text? (2026-10-25)

Question: native query results cross as JSON text: image `NativeCodec.appendBatch` builds the text, `ArcadeNative.out(String)` does `getBytes(UTF_8)` and copies it into `UnmanagedMemory.malloc` one byte per Java loop turn (`p.write(i, b[i])`), Python does `ctypes.string_at` + `.decode()` + `json.loads(object_hook)`. What share of a warm query is that, and is the byte-loop copy part of it? UNTIMED and indicative: one process per arm, wall-clock stage splits, no profiler, one image build.

## Rule
The brief's rule and its threshold, with the query set named here. NOTE ON ORDER: the unmodified-wheel baseline run (`out/before_r1/r2.json`) was already finished when this section was written, so the numbers were seen; the 25% threshold and the metric come from the brief and the precedent (`../native-json-transport-20261025`), they are not tuned to the baseline. Everything after the instrumented build (digest, Python floor, copy cost) was run after this section was committed.

- Query set (`probe.py`, warm, same process and database): `pt_sql_rec` (`SELECT FROM D WHERE id = :id`, 1 record row with a 32-float vector), `pt_sql_scalar` (3 scalar columns), `pt_cypher` (indexed id, 1 row), `hop2_cypher` (`(a:P {id})-[:E]->()-[:E]->(c)`, 100 rows), `agg_sql` (`GROUP BY grp`, 10 rows over 100k documents), `wide10k_proj` / `wide100k_proj` (`SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000 / 100000`: INTEGER, DOUBLE, 2 STRING, ARRAY_OF_FLOATS dim 32), `wide10k_star` (`SELECT FROM D LIMIT 10000`, record rows). 100k documents (`D`, UNIQUE index on `id`) and 5,000 vertices with 10 out-edges each (`P`, `E`). Result consumed with `.to_list()`.
- Metric A, per query: (in-image text build + `getBytes` + copy into malloc'd memory + Python `string_at` + utf-8 decode + `json.loads`) / warm wall. This is the brief's "JSON encode + copy + Python decode".
- Metric B, per query: A minus what any transport still pays in Python, namely building the same Python objects from column buffers (`tolist()`, string slicing; measured in isolation, `E_floor`), i.e. B = encode + getBytes + copy + utf-8 decode + (`json.loads` - `E_floor`) over wall. The precedent likewise left out "row building".
- Verdict per query class: BUILD a binary/columnar result path for the class if A >= 25% AND B >= 25%. A >= 25% but B < 25%: borderline, no build (the share is object construction, not text). Neither: no build.
- The copy fix (bulk copy in `out()`) is judged separately and by measurement only: it ships if the before/after in-image reply clock does not get worse and replies stay byte-identical (sha256 of text + float tail over the first runs of every query, old loop vs bulk, equal).

## Method
- Engine: the colstr wheel `26.10.2.dev1+colstr` (`~/build-scratch/native-columnar-ab/x/B`; its exec/next/out code is identical to native-preview, checked by `git diff` of `ArcadeNative.java`) for the BEFORE arms. AFTER arms: one native-image rebuild of native-preview + the PR commit, plus an instrumentation overlay (`instrumented.patch`, NOT in the PR: `out_timers_ns` in `arcadedb_n_diag` for `getBytes`, malloc+copy and `appendBatch`, and the runtime switch `ARCADEDB_NATIVE_OUT_LOOP=1` that runs the old byte loop in the same image). The same image therefore gives old loop and bulk copy with identical other code.
- `probe.py` passes per query: A plain wall (`db.query().to_list()`); B the same with clocks around the wheel's own `call_bin` / `call` (foreign call, `string_at`, float-tail slice, decode, `arcadedb_free`) and `codec.loads`, plus `arcadedb_n_diag` deltas; C engine only (`arcadedb_n_cmd` with a 10M first batch: `Prefetched` pulls every row and encodes none) - a crossing, argument decode, parameter parse, plan, execute, row pull; D digest of text + float tail; E Python decode in isolation on the captured replies (`codec.loads`, plain `json.loads`, columnar rebuild floor); F crossing floor (`arcadedb_n_rs_close(0)`).
- `arcadedb_n_diag`'s `exec_timers_ns` (args decode, JSON parse of the parameters, engine call, reply encoding) covers only `arcadedb_n_exec` / `arcadedb_n_cmd` and stops where the C string is returned: it has no Python-side decode, and `arcadedb_n_next` (every batch after the first 256 rows) is not timed at all. The stage clocks above are therefore taken in Python.
- Client batching: first reply `_FIRST_BATCH = 256` rows, then `arcadedb_n_next` with `_NEXT_BATCH = 2048` rows (4M chars cap per batch in the image).
- Cores 8-15 through `quiet_build.sh` (`HEAVY_CPUS=8-15`), the probe pinned to one core (`taskset -c 10`), `-Xmx4g` image heap. No timed claim: no `ab.py`, no night lock.

## Results
### STATUS (2026-10-25 16:30): baseline only; the instrumented-image arms are queued
The one image rebuild did not run yet: the laptop's 20 GB heavy-job budget was held by other jobs for over 40 minutes (the first start also failed at the Maven compile step, `UnmanagedMemory.malloc(long)`, fixed in the PR's second commit). `chain2.sh` runs on its own: compile gate -> image (`XMX=8g`, `NEED_GB=10 JOB_MEM_GB=11`, below the 13/14 default to fit the budget; same sources, only the builder heap differs) -> `run_after.sh` (2 rounds, old byte loop vs bulk copy, digests) -> `make_table.py` -> `out/tables.md`. Markers `CHAIN2_DONE` / `CHAIN2_FAILED`; image exit code in `~/build-scratch/native-lib/nresult/exit.code`. When it is done: paste `out/tables.md` below, apply the rule (A and B >= 25% per class), fill the PR table, commit.

### Baseline: the unmodified native wheel (colstr, old byte loop), 2 runs, microseconds per warm query (pass B; pass A plain wall within 1-4%)
In-image reply is derived (foreign-call time minus the engine-only pass C), so it also holds the extra `arcadedb_n_next` crossings. The split of encode / getBytes / copy needs the instrumented image. Crossing floor (`arcadedb_n_rs_close(0)`): 1.0 us.

| query | rows | reply KB | wall us (pass B) | engine (pass C) | in-image reply: encode + getBytes + copy + extra crossings (ffi - C) | Python JSON (string_at + tail + decode + loads) | of which loads | other | A = (reply + Python JSON) / wall |
|---|---|---|---|---|---|---|---|---|---|
| pt_sql_rec | 1 | 0.3 | 35.9 | 9.8 (27%) | 7.5 (21%) | 9.0 (25%) | 5.8 | 9.5 (27%) | 46% |
| pt_sql_scalar | 1 | 0.1 | 29.4 | 12.2 (41%) | 3.3 (11%) | 5.3 (18%) | 3.9 | 8.6 (29%) | 29% |
| pt_cypher | 1 | 0.1 | 26.8 | 9.9 (37%) | 3.1 (12%) | 5.3 (20%) | 4.0 | 8.5 (32%) | 31% |
| hop2_cypher | 100 | 6.1 | 367.2 | 324.1 (88%) | 0.0 (0%) | 54.2 (15%) | 51.5 | -11.1 (-3%) | 15% |
| agg_sql | 10 | 0.7 | 50,887.0 | 50,801.4 (100%) | 0.0 (0%) | 51.8 (0%) | 36.1 | 33.8 (0%) | 0% |
| wide10k_proj | 10000 | 6,887.8 | 158,614.2 | 54,950.1 (35%) | 21,534.2 (14%) | 78,533.7 (50%) | 77,015.5 | 3,596.2 (2%) | 63% |
| wide10k_star | 10000 | 7,071.8 | 160,808.4 | 10,731.4 (7%) | 66,261.4 (41%) | 79,865.4 (50%) | 78,327.4 | 3,950.2 (2%) | 91% |
| wide100k_proj | 100000 | 70,019.9 | 1,676,369.1 | 511,535.6 (31%) | 240,638.1 (14%) | 886,790.1 (53%) | 872,066.1 | 37,405.3 (2%) | 67% |

Reading (untimed, indicative, no speed claim):
- Metric A (the brief's) is above 25% for every query except the 2-hop (15%) and the aggregation (0%, the 50 ms engine scan dominates): point lookups 46% (record row with a vector), 29% (scalar), 31% (Cypher); wide SELECT 63% (10k rows), 67% (100k rows). `wide10k_star` (91%) is an upper bound: its engine-only pass C does not read the record properties, so that cost lands in the derived in-image reply. `hop2_cypher` pass C (324 us) is above the full foreign call (296 us), so its in-image reply clips to 0; read it as "small".
- Python `json.loads` with the wheel's `object_hook` is the largest single piece of every wide query: 77 ms of 159 ms (10k rows, 7 MB) and 873 ms of 1,680 ms (100k rows, 72 MB). The in-image encode + copy is about 21 ms and 245 ms. The engine row pull is 55 ms and 510 ms.
- Why the Python side is so large: only the first reply (256 rows) takes the float32 tail ({"bin"}); `arcadedb_n_next` (all later batches, 2,048 rows each) has no `NativeCodec.SINK`, so an embedding column is JSON number text from row 257 on. The 32-float vectors alone are ~312k numbers per 10k rows.
- The byte-loop copy itself cannot be separated without the instrumented image; the whole in-image reply (encode + getBytes + copy) is 13% of the wide-10k wall and 14% of the wide-100k wall, so the copy is a part of that (a few percent of wall at most; the instrumented image gives the number).
- `arcadedb_n_diag` exec timers (`args`, `json`, `engine`, `reply`) stop at the returned C string and skip `arcadedb_n_next`; they say nothing about Python.


## Verdict (2026-10-25 16:56 KST, by the rule above; numbers from out/tables.md, CHAIN2_DONE)
- BUILD a binary/columnar result path for point lookups (pt_sql_rec A 46% / B 41%, pt_sql_scalar 32% / 28%, pt_cypher 32% / 27%) and wide SELECTs (wide10k_proj 62% / 50%, wide10k_star 91% / 79%, wide100k_proj 68% / 44%).
- NO BUILD for the 2-hop Cypher (16% / 7%) and the aggregation (0% / 0%): the engine is 88-100% of their wall.
- The byte-loop copy (malloc + loop) is 0-2% of wall in every class: PR #520's bulk copy is a cleanup, not a speed-up. The cost is JSON encode (8-36%) plus Python decode (18-53%).
- First step already measured: N-R1 (#521, float tail on every batch) halves wide reads with vectors (repros/native-next-float-tail-20261025). The columnar path (backlog N-R2) builds on it; for point lookups the ctypes/dict overhead ('other', 27-30%) is the next largest share.
- All numbers untimed (stage clocks); any merge needs a timed ab.py A/B.
### Per-query split, native wheel as shipped (old byte-loop copy), warm, microseconds per query (mean of runs)

`engine` = pass C (crossing + args + parse + plan + execute + row pull, nothing encoded); `encode` = ffi total - engine - getBytes - copy (derived; includes the extra `arcadedb_n_next` crossings); `getBytes` and `copy` (malloc + byte loop) from `out_timers_ns`; `py JSON` = string_at + float-tail slice + utf-8 decode + `json.loads` with the wheel's object_hook; `other` = arcadedb_free, ctypes call overhead, result dicts, harness.

| query | rows | reply KB | wall us | engine | encode | getBytes | copy | py JSON | other | A (share) | B (share) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pt_sql_rec | 1 | 0.3 | 56.6 | 15.3 (27%) | 11.3 (20%) | 0.75 (1%) | 0.35 (1%) | 13.7 (24%) | 15.2 (27%) | 46% | 41% |
| pt_sql_scalar | 1 | 0.1 | 47.1 | 19.4 (41%) | 5.4 (11%) | 0.10 (0%) | 0.25 (1%) | 9.3 (20%) | 12.7 (27%) | 32% | 28% |
| pt_cypher | 1 | 0.1 | 41.8 | 16.0 (38%) | 5.1 (12%) | 0.25 (1%) | 0.11 (0%) | 7.7 (18%) | 12.6 (30%) | 32% | 27% |
| hop2_cypher | 100 | 6.1 | 558.9 | 489.9 (88%) | 0.0 (0%) | 1.60 (0%) | 5.06 (1%) | 81.4 (15%) | -19.1 (-3%) | 16% | 7% |
| agg_sql | 10 | 0.7 | 65,214.0 | 65,141.6 (100%) | 0.0 (0%) | 1.09 (0%) | 1.39 (0%) | 48.5 (0%) | 21.4 (0%) | 0% | 0% |
| wide10k_proj | 10000 | 6,887.8 | 235,447.1 | 84,148.1 (36%) | 19,640.3 (8%) | 4,731.67 (2%) | 3,715.67 (2%) | 117,798.9 (50%) | 5,412.4 (2%) | 62% | 50% |
| wide10k_star | 10000 | 7,071.8 | 247,353.9 | 16,493.5 (7%) | 88,782.2 (36%) | 4,815.81 (2%) | 3,546.51 (1%) | 126,947.7 (51%) | 6,768.2 (3%) | 91% | 79% |
| wide100k_proj | 100000 | 70,019.9 | 2,530,309.0 | 750,791.4 (30%) | 281,350.7 (11%) | 55,305.44 (2%) | 32,870.44 (1%) | 1,350,208.9 (53%) | 59,782.2 (2%) | 68% | 44% |

### Python decode in isolation (pass E, captured replies) and the columnar floor, microseconds per query

| query | codec.loads (hook) | plain json.loads | columnar floor | in-flight `loads` (pass B) | hook cost | avoidable decode (loads - floor) |
|---|---|---|---|---|---|---|
| pt_sql_rec | 5.5 | 2.5 | 1.4 | 8.7 | 3.0 | 7.3 |
| pt_sql_scalar | 3.2 | 1.7 | 0.7 | 7.1 | 1.4 | 6.4 |
| pt_cypher | 3.5 | 1.8 | 0.7 | 6.0 | 1.7 | 5.3 |
| hop2_cypher | 67.1 | 55.7 | 42.0 | 78.1 | 11.4 | 36.1 |
| agg_sql | 12.6 | 10.0 | 4.3 | 34.5 | 2.6 | 30.2 |
| wide10k_proj | 98,263.3 | 94,413.4 | 23,210.3 | 115,830.6 | 3,849.9 | 92,620.3 |
| wide10k_star | 100,002.2 | 96,010.0 | 24,556.8 | 125,249.5 | 3,992.2 | 100,692.7 |
| wide100k_proj | 1,382,773.0 | 1,113,376.8 | 551,691.9 | 1,329,179.0 | 269,396.3 | 777,487.1 |

### Rule (A = brief's metric, B = floor-adjusted; BUILD per class if both >= 25%)

| query | A | B | verdict |
|---|---|---|---|
| pt_sql_rec | 46% | 41% | BUILD |
| pt_sql_scalar | 32% | 28% | BUILD |
| pt_cypher | 32% | 27% | BUILD |
| hop2_cypher | 16% | 7% | no build |
| agg_sql | 0% | 0% | no build |
| wide10k_proj | 62% | 50% | BUILD |
| wide10k_star | 91% | 79% | BUILD |
| wide100k_proj | 68% | 44% | BUILD |

### The copy loop: old byte loop vs bulk copy in the same instrumented image (per query us; mean of runs)

| query | reply KB | copy loop us | copy bulk us | saved us | loop ns/B | bulk ns/B | getBytes us | wall A loop | wall A bulk | wall A unmodified wheel | digest equal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pt_sql_rec | 0.3 | 0.35 | 0.54 | -0.19 | 1.08 | 1.69 | 0.75 | 54.6 | 73.1 | 34.8 | NO a999ffafc0d3f19f,e67b7f1bcbe9b04f |
| pt_sql_scalar | 0.1 | 0.25 | 0.21 | 0.04 | 2.31 | 1.91 | 0.10 | 43.8 | 59.2 | 27.5 | yes |
| pt_cypher | 0.1 | 0.11 | 0.18 | -0.07 | 1.01 | 1.59 | 0.25 | 38.3 | 53.1 | 25.1 | yes |
| hop2_cypher | 6.1 | 5.06 | 0.60 | 4.46 | 0.81 | 0.10 | 1.60 | 555.8 | 741.8 | 363.4 | yes |
| agg_sql | 0.7 | 1.39 | 2.61 | -1.23 | 1.92 | 3.61 | 1.09 | 65,290.8 | 79,920.4 | 50,837.0 | NO 7c39c8d35ec1bfcc,943103f6c6e36082,aa8a3fca7fec3372,d119cd034139d975 |
| wide10k_proj | 6,887.8 | 3,715.67 | 1,117.92 | 2,597.75 | 0.53 | 0.16 | 4,731.67 | 235,721.2 | 308,220.2 | 158,833.7 | NO 9f383723953762f2,b47f228fb40fe1d6 |
| wide10k_star | 7,071.8 | 3,546.51 | 1,355.38 | 2,191.13 | 0.49 | 0.19 | 4,815.81 | 247,542.6 | 368,265.9 | 161,192.7 | NO 4037d0fd7d3e7e4c,c797c09823981152 |
| wide100k_proj | 70,019.9 | 32,870.44 | 7,858.60 | 25,011.84 | 0.46 | 0.11 | 55,305.44 | 2,520,091.8 | 2,482,679.1 | 1,686,188.5 | NO b8209e504899681f,ef5b38da88aed6cb |

Runs: unmodified wheel 2, instrumented loop 2, instrumented bulk 2, digest-only unmodified 1.
