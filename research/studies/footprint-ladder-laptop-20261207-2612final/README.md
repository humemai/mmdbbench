<!-- REMOVE WHEN: ArcadeData/arcadedb-python#346 has its footprint ladder on the final 26.12.1 wheels (this kit is the pre-release baseline). -->
# footprint-ladder-laptop-20261207-2612final (arcadedb-python #346, step 1 of its plan)

Pre-registration, written before any run of OUT=main. Rules change only by a new kit (SHA256SUMS).

Question. How much resident memory does an embedded engine hold at each step of a small service-like life: process start, import, an empty database, the first 10,000 rows, a count, 100,000 more rows, 200 indexed point queries, and after close? Engines: bare Python (reference), SQLite (standard library), DuckDB 2.0.1, ArcadeDB native `arcadedb` 26.12.1.dev2, ArcadeDB JVM `arcadedb-jvm` 26.12.1.dev2. Nothing about speed is judged here.

Workload (`ladder.py`, the same for every engine). Table T with `id` INTEGER primary key or UNIQUE index and `v` a 100 byte string. ArcadeDB: `CREATE VERTEX TYPE T`, `CREATE PROPERTY T.id INTEGER`, `CREATE INDEX ON T (id) UNIQUE`, rows inserted with `INSERT INTO T SET id = ?, v = ?` in transactions of 10,000 (the same shape as the first baseline of #346). SQLite: `executemany`; DuckDB: one `INSERT ... SELECT FROM range()` per batch (a row loop of `executemany` is not a usual way to load DuckDB and takes minutes). Point queries: 200 reads by id. Each (rep, engine) is one fresh process (`uv run --no-project --python 3.12`, `python -I`), at nice 19, pinned to the cores of the lane, with an empty database directory; no engine option is set (defaults, as a user gets them: the JVM wheel's default heap maximum is half of the RAM).

Figures. At each stage `/proc/self/status`: `VmRSS`, `RssAnon`, and at the end `VmHWM` (the peak). Reported: median over the valid runs with min and max, per engine and stage (`score.py`). A figure is flagged UNSTABLE when (max - min) / median > 0.10. No verdict, no ratio is a pass or a fail; the table is the result.

Runs. OUT=smoke: 1 rep at 1,000 + 2,000 rows (checks the plumbing, never a result; writes smoke/PASS). OUT=main: 5 reps, the engine order rotated by the rep number so that no engine always runs first. A run is valid when its row count and its 200 point reads are right (`ladder.py` prints them with the expected values); an invalid run is not read and the label ends with exit 3.

Lane. The Worker runs `bash ./run_ab.sh` on the laptop lane `solo` or `bulk` (4 cores each), declared memory 4 GB (measured use is a few hundred MiB). Other jobs run beside it on the other lanes by design; memory figures do not depend on speed, but the host is shared, so one machine and one run of five reps is all this says.

Limits. One laptop (Intel Core Ultra X9 388H, Linux 7.0), page cache warm (the wheel files stay cached), no page-cache drop. Wheels of 2026-11-07 (bindings `main` is far ahead): this is the baseline before the 26.12.1 release; the final wheels are a new kit. No service stack is imported (the first baseline of #346 imported `mcp`, `starlette`, `uvicorn`): the Python start row is the bare interpreter. LadybugDB, the server image at idle, and a breakdown inside ArcadeDB (steps of the plan after this one) are not part of this kit.

Run: Tower queue only. `queue_add study=footprint-ladder-laptop-20261207-2612final out=smoke kind=study host=laptop lane=bulk memory_gb=4`, then out=main after smoke/PASS. `STUDY_DRY=1 HUMEM_HOST_CPUS=12-15 OUT_ROOT=<disk dir> OUT=smoke bash run_ab.sh` is a rehearsal.

Pins: `uv run --no-project --python 3.12 python -I fill_pins.py 26.12.1` (six values and SHA256SUMS). The pre-release baseline is kit footprint-ladder-2612dev2-laptop-20261206. The arm that matters for ArcadeData/arcadedb-python#348 is the JVM Arrow vector load (see the footprint guard of #346, PR #589).
