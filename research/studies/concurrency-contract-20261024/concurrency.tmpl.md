# Concurrency

DRAFT, not opened as a PR. Every statement names the probe that backs it (`.notes/bench/repros/concurrency-contract-20261024/`, results in its `README.md`). Statements whose probe has not passed on a build are marked in the matrix there; remove or reword them before this page ships.

## Safe

- **Threads, one process.** Share one `Database` object between threads. One writer with 1, 4 and 16 reader threads over ten minutes lost no write, showed no uncommitted or partial transaction to a reader, and raised no error (p1: {{p1_ok}}).
- **Concurrent writers.** Two transactions that change the same page conflict at commit; the loser raises `ArcadeDBError` whose message names `ConcurrentModificationException` (a `NeedRetryException`). Retry it. `db.run_in_transaction(fn, retries=...)` does that, and with it every intended write landed exactly once when the update is atomic in the engine (`UPDATE T SET n = n + 1 WHERE ...`) (p2: `bindings_sql`, `helper_sql`).
- **asyncio.** Call the bindings through `asyncio.to_thread` or `loop.run_in_executor`. 100 concurrent tasks ran without a deadlock; the event loop stayed responsive (largest stall in the probe: {{lag_thread_jvm}} ms JVM, {{lag_thread_native}} ms native) (p3).
- **Processes.** Start worker processes with `spawn`, one database per process (p4). Forking BEFORE the first `create_database` or `open_database` also works on both builds (p4: `fork_before_runtime_started`).
- **Crashes.** After `kill -9` in a write burst, the next open recovers; every commit that had returned survived, no transaction was half applied, `CHECK DATABASE` was clean (p5). Summary JVM: `{{p5_jvm}}`; native: `{{p5_native}}`.

## Not safe

- **Read-modify-write in Python under the default isolation.** `n = select(...)` then `UPDATE ... SET n = n + 1` computed in Python loses updates even when conflicts are retried: lost updates in the probe, JVM {{lost_jvm}}, native {{lost_native}} (p2: `helper_rmw`, `bindings_rmw`). Use an atomic SQL update, or `BEGIN ISOLATION REPEATABLE_READ` with your own retry loop (lost updates: JVM {{lost_rr_jvm}}, native {{lost_rr_native}}; p2: `helper_rr_rmw`).
- **Calling the bindings on the event loop.** A blocking call on the loop stalls it for the whole call (largest stall in the probe: {{lag_block_jvm}} ms JVM, {{lag_block_native}} ms native; p3, `blocking_call_on_event_loop`).
- **Forking after the runtime started.** The JVM wheel: the child hangs at its first call into the database (p4, `fork_after_runtime_started`, `inherited_handle`). The native wheel answered in the probe, but that is one observation on a multi-threaded isolate: treat it as unsupported on both. `multiprocessing` with the `fork` start method has the same limit; use `spawn` (or `forkserver`).
- **Two processes on one database.** The second open fails with a lock error and changes nothing (p4, `same_database_two_processes`). Use one process per database, or the server.
- **One `AsyncExecutor` per database.** `close()` is final for that database handle: a new `async_executor()` after it raises "Async executor has been shut down" (p3 smoke). Its callbacks run on Java threads; hand results to asyncio with `loop.call_soon_threadsafe`.

## Retry helper

```python
import random, time

RETRYABLE = ("ConcurrentModificationException", "NeedRetryException", "LockTimeoutException")

def retry_tx(db, fn, attempts=60):
    for i in range(attempts):
        try:
            with db.transaction():
                return fn()
        except Exception as e:
            if not any(name in str(e) or name in str(e.__cause__) for name in RETRYABLE):
                raise
            time.sleep(random.random() * min(0.1, 0.002 * 2 ** min(i, 6)))
    raise RuntimeError("retry budget exhausted")
```

`db.run_in_transaction(fn, retries=12)` is the maintained version of this and also retries by Java type; prefer it (p2 compares both).

## Free-threaded Python (3.14t)

The JVM wheel has no `cp314t` build, so it does not install (p6, `results/jvm/p6_install_attempt_*.log`). The native wheel is `py3-none` and installs; its results on 3.14t with the GIL off are the `native-ft` column in the matrix.
