# Windows: engine log text written into database files (2026-10-26)

Bug: on Windows the runtime caches the OS HANDLE of stdout/stderr at startup; anything that later redirects fd 1/2 (pytest's default fd capture, os.dup2, a service, an embedding app) closes that HANDLE, a database file opened afterwards can get the same HANDLE value, and the next console log line is written into that file. Seen on the native build of ArcadeData/arcadedb-python (POSIX is not affected: writes go to fd 1/2 by number).

- First seen: two all-platform native parity runs (40217584658: windows 3.14 `test_lsm_persistence` "Invalid position 842342457" = ASCII "2589"; 40224373786: windows 3.12 `test_lsm_vector_search_approximate_persistence` 0 results after reopen).
- Before the fix (`before-40226704699.md`, temporary workflow on a branch, 50 runs per phase): native fd-capture legs 1-5 failures per 50 per test in whole-file runs; `--capture=sys` 0/400; JVM control 0. Snapshot: `Doc_0.1.65536.v0.bucket` starts with `... INFO [LSMVectorIndex] Discovered and loaded graph file ...`.
- Fix: ArcadeData/arcadedb-python#78 (Windows default: engine logs to the log file only; `ARCADEDB_LOG_CONSOLE` opt-in/out on every platform; glue prints through java.util.logging; regression test `tests/test_log_redirect.py` dup2s fd 1/2 mid-process and scans the database files).
- After the fix (`after-waiter.out`, repro run 40229186130 against the fixed wheel of dispatch 40228599233): native fd-capture legs 0/50 in every phase for both tests; no log text in any database file.
- Open: test-jvm.yml still runs Windows with `--capture=sys` (a default-capture JVM Windows run has not been tried); the temporary repro branch is deleted.
