<!-- REMOVE WHEN: PRs humemai/arcadedb-embedded-python#528 and #532 and ArcadeData/arcadedb-python#50 are merged or closed, and the insert-many-temporal-ab-laptop study (arm B now = #528's files) has its verdict. -->
# insert_many with date-times, Decimals, bytes, numpy scalars, pandas NA (backlog N-04 + J-04 + J-05), 2026-10-25

Turns the prototype of `../insert-many-temporal-ab-laptop-20261025` into draft PRs. Nothing here is a timed claim.

| PR | What | Base |
|---|---|---|
| humemai/arcadedb-embedded-python#528 | JVM wheel: tagged values in `insert_many` (sync and parallel), `DocumentBatcher.untag`, per-run fallback | main |
| ArcadeData/arcadedb-python#50 | the same change ported (package `arcadedb`), from tae898:mixed-chunk-bulk | main |
| humemai/arcadedb-embedded-python#532 | native wheel, Python only (`Json.java` already decodes the tags), `_insert_chunk` per-run fallback | stacked on #514 (`native-columnar-strings`): same function, and #514's test asserted the old fallback |

## Design choices
- **Per row, not per chunk.** Whole chunk first (`json_bulk_dumps_tagged`); if it raises, every row is classified (`bulk_row_ok`), runs of carriable rows go in bulk, runs of other rows one by one, in order (sync). In `parallel=True` the writers keep no order, so the other rows are written synchronously after the drain. Per column was not done: the Java side has no mixed representation.
- **Tagged values only directly in a row.** A datetime inside a list or dict still sends its row per row (the tag is decoded for top-level values only); `_json_bulk_check` now raises `TypeError` for an unknown nested type so the tag hook never sees a nested value. `json_bulk_dumps` (GraphBatch) is unchanged.
- **Stored values equal the per-row path** (JVM) and the `INSERT ... CONTENT` statement (native); where that path raises (pd.NA, pd.NaT, np.datetime64) the bulk path stores null / a naive datetime. pandas.Timestamp: microseconds on the JVM (as `convert_python_to_java`), nanoseconds on native (as the statement keeps them).
- **Still per row:** NaN and Infinity, integers beyond 64 bits, non-finite Decimal, numpy longdouble and timedelta64, a datetime or Decimal inside a list or dict, non-str keys, lone surrogates, `datetime.time` (the per-row path raises for it). NaN is the likely next one (pandas `to_dict("records")` gives NaN for a missing float): a `"f"` tag on both sides, native needs a `Json.java` change and an image rebuild.
- **Not done (J-05, dataframe half):** `insert_dataframe` / `insert_arrow` / `insert_columns` with a null in a numeric column (`dataframe.py _column_values` returns `to_pylist()`, then one JPype conversion per element). The fix is a value buffer + validity mask boxed Java-side (`DocumentBatcher.boxLongs/boxDoubles` with a mask): a Java change of its own. Native: a date-time column loses the columnar entry (`columnar.pack` refuses it); an epoch-microsecond int64 column would keep it.

## Untimed 1M-row figures (one run each, `quiet_build`, cores 8-15, row building inside the timed call; scripts `bench_1m.py`, `run_1m_jvm.sh`, `run_1m_native.sh`; output `out/jvm1m.txt`, `out/native1m.txt`)
| wheel | before | after | same rows without `ts` |
|---|---|---|---|
| JVM (main wheel 78e97b1cff, -Xmx4g) | 31.23 s, 1,000,000 `new_document` | 7.41 s, 0 | 4.06 s |
| native (#514 library; before = #514 head) | 15.17 s, 100 `exec_many` | 11.18 s, 100 `insert_rows` | 6.13 s (`insert_colp`) |

## Tests
`mk_tree.sh` / `mk_tree_ap.sh` build a testable tree (CI wheel jars + the worktree's python + its bridge classes in a copy of the bridge jar); `run_jvm_tests.sh`, `run_native_tests.sh` run the suites (native uses `native-lib/colstr`, built from a commit whose Java equals #514's head). JVM `test_insert_many_mixed_values.py` 20 tests (15 failed before), native `test_native_mixed_chunk.py` 17 tests (14 failed before); neighbouring suites pass (see the PR bodies).

## Study arm B (insert-many-temporal-ab-laptop-20261025)
`patches/jvm/*`, `patches/java/DocumentBatcher.java` there are now copies of #528's files; `chain_dry.sh` re-pins the tree hashes (`pin.sh`), refreshes `SHA256SUMS` and runs `dry.sh` (NIGHT_DRY=1, cores 14,15) through `quiet_build`; markers `CHAIN_DRY_DONE` / `CHAIN_DRY_FAILED` here, logs `out/pin.log`, `out/chain_dry.log`. The native arm B stays the prototype on the published dev1 wheel: #532 is stacked on #514, which dev1 lacks. `make_patches.py` of that folder would overwrite the JVM patches: do not run it.
