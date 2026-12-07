# ArcadeData/arcadedb-python#318: what the Python-side step before json.dumps costs, old against new

Written 2026-11-12, BEFORE any timed row exists. Nothing here has been run beyond a smoke (`BENCH_SMOKE=1`: old text equals new text in every case; no timing used).

## Why

Issue #318 says `insert_many` and `create_vertices` walked every row in Python to validate it and then walked it again in `json.dumps`, and asks for "the measured gain, or the absence of one". PR #330 (merged 2026-11-10, in main since the 26.11.1.post2 merge `5bc7b8c`, follow-up `9fd4334`) replaced the per-row walk by one `json.dumps` pass plus column censuses in C. The issue's own "Done when" is the loop gone and the measured gain, or its absence, written there. This folder is that measurement.

## Question

How much CPU time does the Python-side step cost, per row, before the text is handed to the engine, in the tag 26.11.1 (`2f28a328be`, OLD) and in origin/main `c90b3f9` (NEW), on plain scalar tables? And how far is NEW from the plain `json.dumps` of the same rows (the floor: nothing can be cheaper than writing the text)?

## What is timed

Pure Python, one core, no engine, no JVM, no I/O. Both `type_conversion.py` files are staged here and pinned by `SHA256SUMS` (`run318.sh` runs `sha256sum -c` first; a moved file fails the line). The OLD and NEW functions are loaded side by side in one process.

| step | OLD | NEW | floor |
| --- | --- | --- | --- |
| `insert_many` (both wheels), one chunk of 10,000 rows | `json_bulk_dumps_tagged(rows)` of the tag | `json_bulk_dumps_tagged(rows)` of main | `json.dumps(rows, allow_nan=False)` |
| `GraphBatch.create_vertices` (JVM wheel), a whole input of 100,000 rows (1 chunk) and 250,000 rows (3 chunks of 100,000) | the classification loop of `_create_vertices_json_bulk` of the tag (copied verbatim, `json_bulk_scalar_ok` on every value) and one `json.dumps` per chunk | `screen_vertex_rows` over the input and `json_bulk_dumps(chunk, vetted=True)` per chunk, as `_create_vertices_json_bulk` of main | `json.dumps` per chunk |

The tables: 3 columns (int, float, ASCII str), 8 columns (4 ints, 2 floats, 2 ASCII strs), 8 columns with one Hangul str column. A cell is one (step, table, size). Nine cells per arm. No declared vector properties, no lists, no dates, no bad values (the validation paths for those are covered by the PR's tests, not timed here).

Two arms: numpy present, and numpy absent (the wheel has numpy only as an extra, and the screen of a float column needs it, so without numpy a float column is judged value by value).

## Procedure (fixed now)

- Python 3.12 (`uv run --python 3.12 --no-project --isolated`; without `--isolated` uv picks up the `.venv` of an ancestor directory, which holds numpy, so the numpy-absent arm would not be one; the bench asserts the presence it expects), `jpype1` (imported, never started) and, in arm A, `numpy`, as of the run date (versions are printed in the output).
- Queue line `bind318-validation`: `MEASURE 0`, cores 12,13 (the queue wrapper does `taskset`; `cpus allowed` and `nice` are printed), `nice -n 19` inside. Nothing on 6,7 (timed lane) or 0-3.
- Each cell: the three functions run once first and OLD and NEW texts are compared (the run aborts on a difference), then 2 untimed warm-up rounds, then 21 timed repeats (`insert_many` cells), 7 (100,000 rows) or 5 (250,000 rows). A repeat runs the three functions, the order alternating each repeat (OLD, NEW, floor, then floor, NEW, OLD). `gc.collect()` before each timed call; `time.process_time()` (CPU time of this process).

## Pre-registered reading

- Statistic: the median CPU time per call over the repeats, shown as microseconds per row and rows per second, with min and max. Ratio = median(OLD) / median(NEW). Share beyond the floor = (median(NEW) - median(floor)) / median(NEW).
- A cell is called "NEW faster" only when the ranges are separated (the slowest NEW repeat is faster than the fastest OLD repeat). Otherwise it is "not separated", whatever the ratio. A ratio below 1 with separated ranges is "NEW slower" and is reported as such.
- Directional: one run, one host (the laptop, Intel Core Ultra X9 388H, cores 12,13), one core, one Python. No confidence interval is claimed, and no ratio is rounded in NEW's favour.
- If a cell is "not separated" or the two arms disagree in direction, nothing is concluded from it beyond that.

## The claim it may support

"On plain scalar tables the Python-side step before the JSON text goes to the engine costs X microseconds per row in main against Y in the 26.11.1 tag (insert_many one chunk, create_vertices 100,000 and 250,000 rows), with numpy and without it, of which Z% is the `json.dumps` that cannot go." That closes #318's "measured gain, or the absence of one" for the step it names.

It does not support: any claim about end-to-end ingest speed (the engine, the JNI or ctypes crossing, JSON parsing and the commit are not here and are usually the larger part), the native wheel's columnar path, tables with lists, dates, Decimals, vectors or bad values, or other hosts. A claim about ingest speed needs the A/B of CONTRIBUTING.md (interleaved runs against main, a control, median ratio with interval).

## Files

- `bench318.py`, `run318.sh`: the measurement and its runner. `old/type_conversion.py` (tag 26.11.1 `2f28a328be`), `new/type_conversion.py` (origin/main `c90b3f9`): pinned in `SHA256SUMS`.
- Output: `out.txt` (queue log of the whole run), `arm-numpy.txt`, `arm-nonumpy.txt`.
- Editing a pinned file means refreshing `SHA256SUMS` first.
