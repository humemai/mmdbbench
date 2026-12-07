# Free-threaded CPython (3.14t, no GIL) and the ArcadeDB bindings, 2026-10-22

Untimed, laptop only. Python 3.14.5 free-threaded (`uv python install 3.14t`) with `PYTHON_GIL=0`, against 3.14.5 with the GIL as the control. Environments: `~/build-scratch/ft-env/ft` and `~/build-scratch/ft-env/gil` (uv projects, same dependencies: jpype1 1.7.1, pytest, numpy, requests, networkx, redis, neo4j, pyarrow). No `cp314t` wheel exists for duckdb and psycopg-binary, and pandas, polars, ladybug and adbc are not installed in either environment, so the tests that need them fail or skip the same way in both.

## JPype status

- JPype1 1.7.1 (latest release, 2026-05-07) publishes `cp313t` and `cp314t` manylinux wheels (x86_64, aarch64, i686 for 3.13t; the 3.14t list was checked on PyPI). It installs and runs on 3.14t.
- It does not re-enable the GIL. On 3.14.5t: `sys._is_gil_enabled()` is False before `import jpype`, after it, and after `startJVM` (JPype declares `Py_MOD_GIL_NOT_USED`, jpype-project/jpype#1224 "free threaded build").
- Upstream is actively fixing free-threading bugs that are not in 1.7.1: #1502 (closed, a detached thread is re-attached when a functional proxy dies on it; fixed by PR #1503, merged 2026-10-13, no release yet), #1506 (open, data races in `jp_gc.cpp` trigger state), #1169 (closed 2026-10-11, the process never exits after a non-main thread used Java; see failure 4). A JPype master build was not tried.

## What runs

| Suite | 3.14t, PYTHON_GIL=0 | 3.14, GIL | Difference |
|---|---|---|---|
| JPype backend, whole bindings suite (branch ft-free-threading, 1213 tests) | 1189 pass, 9 fail, 2 error, 13 skip | 1190 pass, 8 fail, 2 error, 13 skip | one test: `test_registering_again_and_again_does_not_grow_the_python_heap` (failure 5). The other failures are the same in both: pandas missing (6), `test_jar_closure` (the installed wheel's JRE is not the trimmed one), one SIGINT test under taskset, two collection errors (duckdb and ladybug missing) |
| Native backend, parity suite (branch native-ft, img2 library fa1845e9ad) | 590 pass, 28 fail, 2 error, 258 NOTYET | 593 pass, 25 fail, 2 error, 258 NOTYET | none in the 1029 tests that existed before. The 3 extra failures are my new `test_free_threading.py` in its first, buggy version (wrong schema), run before I fixed the test |

The absolute native numbers are not parity-native-8's 912/0/19: this is 3.14 with a smaller dependency set and another library build. The failures are the same on both interpreters (`test_insert_columns` bad-input cases, pandas, `test_server_wire_protocols` and the SIGINT tests that need the JVM jars), so they are not free-threading effects. Tables: `parity-*.tsv`, per-test comparison: `python3 cmp_xml.py parity-X-ft-xml parity-X-gil-xml`.

Stress test `tests/test_free_threading.py` (shared database, one database per thread, reopen under contention, first-call JVM start or library load in a fresh process, one-time proxy classes): every thread runs the same deterministic workload (transactional inserts through `run_in_transaction`, numpy float32 vector inserts, per-thread counts and reads, exact vector searches against an indexed type, and on JPype a Python function and an `after_create` handler); the per-thread results and the final state are compared with a sequential run. Repeats (`stress-summary.txt`, logs `stress-*.log`):

| Backend | 3.14t | 3.14 GIL |
|---|---|---|
| native, 16 threads, 3 scenarios x 40 repeats | 0 failed | 0 failed |
| native, first-call library load, 16 threads x 15 | 0 failed | 0 failed |
| native, `-X dev` + faulthandler, 32 threads x 20 | 0 failed | not run |
| JPype, 16 threads, 3 scenarios x 40 repeats (functions and events on) | 0 failed | 0 failed |
| JPype, first-call JVM start, 16 threads x 15 | 1 of 15 crashed (failure 3) | 0 failed |
| JPype, `-X dev` + faulthandler, 32 threads x 20 | 0 failed | not run |

## Failures

1. **`start_jvm()` race (fixed, also with the GIL).** Threads whose first call is `create_database()`/`open_database()` all reach `jpype.startJVM`: 3 of 3 runs of 16 threads failed with `Failed to start JVM: JVM is already started` on 3.14 with the GIL, and on 3.14t all but one thread got `Unable to start JVM`. Repro: `first_start.py 16 <dir>` (the FIRST_START script of the test). Cause: `isJVMStarted()` then `startJVM()` with no lock. Fix: `_START_LOCK` around `start_jvm` (a decorator, signature kept); the losers take the "JVM already started" branch. After the fix 12 of 12 clean on each interpreter (`first-start-loop.fixed.log`).
2. **Proxy class defined more than once (fixed).** `callbacks._function_proxy_class()` and `_event_proxy_class()` checked and then defined the `@JImplements` class: 16 threads that registered their first function together defined 10 to 16 classes (each leaks, which is why the cache exists). Repro: scenario `proxy_classes_defined_once` on the unfixed tree, 5 of 5 repeats failed. Fix: define under `_PROXY_LOCK` with a second check; with it 5 of 5 pass.
3. **JPype crash on concurrent first Java calls (open, upstream, 3.14t only).** SIGSEGV in `_jpype.so` `JPHintsConversion::matches(JPClass*, JPMatch&)+0x1a` (null dereference, si_addr 0x20) on a worker thread that makes its first conversion of arguments while others do the same. Seen twice in 30 first-start runs on 3.14t (1 of 3 at 8 threads, 1 of 15 at 16 threads), 0 of 27 with the GIL. Not fixable in our glue without knowing which lazy JPype structures race; a warm-up (open a database and run one statement on the main thread before starting workers) is the obvious precaution and is NOT verified. To report to jpype-project/jpype with the hs_err file (check #1506's thread first).
4. **The process does not exit after a non-main thread used Java (pre-existing, not free-threading specific).** `exit_probe.py`-style: one `threading.Thread` creates a database, the process hangs at exit in `jpype._core._JTerminate` (3.12 with the installed wheel, 3.14 GIL, 3.14t alike). It is jpype#1169. `jpype.java.lang.Thread.detach()` at the end of the thread exits in 1.3 s; `jpype.config.destroy_jvm = False` exits in 0.8 s (it skips DestroyJavaVM, so the engine's JVM shutdown hook does not run; `_close_active_databases` still closes embedded databases); `Thread.attachAsDaemon()` did NOT help. A SIGTERM during the hang makes JPype's signal handler crash in `PyErr_SetInterruptEx` (the hs_err files from my first runs were that, not a race). The stress script ends with `os._exit`. Decision for the parent: whether the bindings should set `destroy_jvm = False` or detach threads.
5. **Python heap grows per register/on cycle on 3.14t (open, cause not found).** `test_registering_again_and_again_does_not_grow_the_python_heap` fails only on 3.14t: growth is linear, about 520 to 610 bytes per `register_function` + `on` + `remove` cycle (1.0 MB at 2000, 2.3 MB at 4000, 4.9 MB at 8000), and about 0 with the GIL (`heap_probe.py`). The proxy instance and the two lambdas per cycle fit that size, so JPype's host-reference cleanup (reference queue after `System.gc()`) probably does not free them on a free-threaded build; this resembles #1506 and #1502. Not attributed to our glue or to JPype yet.
6. My own test bugs, fixed before the numbers above: DDL needs `CREATE PROPERTY` before the vector index, vertices need a transaction, and concurrent inserts into one type conflict at commit (`ConcurrentModificationException: Slot rebase not possible`), so the workload uses `run_in_transaction` as the API intends.

## Native glue: no change needed

Checked in `_native/lib.py`, `codec.py`, `database.py`: the float32 side buffer (`encode_params`'s `state` list and `bytes`) and the float32 reply tail (`call_bin`) are built per call and freed per call, so they are not shared; `lib._load` holds a lock and publishes `_lib` last (after argtypes), the isolate thread handle is `threading.local`, transaction state lives in the engine per attached thread, and `NativeResultSet` is per result with no module registry. `ctypes.CDLL` calls already ran without the GIL, so the library was concurrent before. Not on native yet, so not exercised: Python functions, record events, async executor callbacks, SIGINT interrupt handling (NOTYET in the parity suite).

## Branches

- `ft-free-threading` off origin/main in `~/build-scratch/wt-ft-bindings`, pushed to origin humemai/arcadedb-embedded-python at 457f1948fd (jvm.py, callbacks.py, tests/test_free_threading.py, known-issues.md, testing.md row). No PR.
- `native-ft` off native-perf in `~/build-scratch/wt-native-ft`, pushed to fork tae898/arcadedb at fd8afc24ab (adds only the test). No PR.

## Unverified

JPype master (with #1503) and 3.13t; the warm-up precaution; whether failures 3 and 5 are JPype or glue; Java-to-Python callbacks under the async executor and SIGINT in a stress loop (the existing tests for them pass on 3.14t apart from the heap test); a run of the JPype suite after the callbacks lock (only `test_python_callbacks.py` and the new test were rerun, 43 passed); more than 15 first-start repeats; no TSAN build.

## Reproduce

`chain-native.sh`, `chain-jpype.sh` (parity.py from `../native-spike-20261021`), `stress-chain.sh`, `first-start-loop.sh`, `heap_probe.py`, `cmp_xml.py`. Heavy jobs went through `bench/tools/quiet_build.sh`.
