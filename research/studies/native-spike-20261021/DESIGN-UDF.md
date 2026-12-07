<!-- REMOVE WHEN: the native backend ships or is dropped (Nov 1 go/no-go follow-up); fold the working parts into docs. -->
# Python callbacks from the engine (async completions, Python functions in SQL), native-cov branch, 2026-10-22

## Mechanism (implemented: NativeExtras.java, _native/extras.py)
- One upcall for everything. Python creates `ctypes.CFUNCTYPE(c_void_p, c_long, c_char_p)` around `_dispatch(id, json)` and gives its address to
  `arcadedb_n_set_upcall`. Java stores the raw address and calls it as a GraalVM `CFunctionPointer` (`@InvokeCFunctionPointer`, default
  transition TO_NATIVE).
- Message in: `{"k":"fn","args":[..]}` (SQL function call), `{"k":"record","rec":{..}}`, `{"k":"result","reply":{rows..}}`, `{"k":"error","err":{..}}`,
  `{"k":"ok"}`. `id` is a Python registry key. Values use the same tagged JSON as rows and parameters (`NativeCodec.append` out, `Json.parse` in).
- Reply out: JSON text (or NULL). Python keeps the buffer in a thread-local until that thread's next callback; Java copies it before returning.
  No ownership crosses the boundary, no free function is needed.

## GIL
- The Python thread that calls `db.query` goes through a `CDLL` call, which releases the GIL. When the engine thread (the same OS thread) reaches
  the SQL function, the ctypes thunk takes the GIL again with `PyGILState_Ensure` and releases it on return. Async writer threads are foreign
  threads: ctypes creates a thread state for them the same way.
- Why TO_NATIVE and not NO_TRANSITION: the callback holds the GIL and may call back into the library (a `db.command` inside a function). With no
  transition, that thread would still count as running Java code while it waits for a safepoint that another thread requested, and the isolate
  would deadlock on the first GC. The cost of the transition was not measured.
- Python runs with the GIL held for the duration of the callback, so writer threads that call Python serialise on it (same as JPype proxies).

## Exceptions
- Python to Java: `_dispatch` catches `BaseException` and replies `{"error":"Type: text"}`; nothing propagates through the C frame. A SQL function
  rethrows that as `CommandExecutionException`, so the statement fails with the Python text. Async handlers swallow it (the writer goes on).
- Java to Python: handler errors arrive as `{"k":"error","err":{"error","cls","chain","retry"}}` and become `ArcadeDBError` with `.native` and
  `.java_chain` like every other error.

## Known limits
- Registration is process-wide (`DefaultSQLFunctionFactory`), like any engine function; no unregister yet. Cypher functions need
  `CypherFunctionRegistry` (not done).
- A callback that blocks on a lock held by the thread that called into the engine can deadlock, as in any callback design; not guarded.
- A function that raises is not retried; a function that hangs hangs the statement.
- `transaction()` on the async executor is not done: the Python block would run on an engine writer thread inside the engine's transaction scope and call
  back into the library from a thread Java created. `_thread_handle` would then attach that thread itself and detach it when the thread-local dies,
  which is wrong for a Java-owned thread; it needs a "borrowed thread" mode first. No test calls it.
- `new_edge`, `new_edge_by_keys` (events `{"k":"edge","edge":{..},"src":bool,"dst":bool}`) and `scan_type` (event `{"k":"record"}`, reply `{"v":bool}`, false stops the
  scan; `{"k":"scan_error"}` for the error callback) are done (2026-10-22, image b2).
- An async callback that raises in Python, or a failing upcall, is printed to stderr as `[arcadedb-native] <where> failed: ...` (NativeExtras.swallowed) and the
  writer goes on; before 2026-10-22 it was dropped without a trace.

## Status (2026-10-22, native-cov fbfbca4413, image cov/b2 built with -H:-VectorAPISupport)
- tests/test_native_udf.py: 8 of 8 pass (SQL function, columns, exception text, re-entry into the database from the callback, async record callback on a
  writer thread, async new_edge, new_edge_by_keys, scan_type). The upcall pointer was never the problem in the 15 failures: they were Python-side (the query callback
  got one result set where the JPype wrapper calls it once per row, numpy bool columns reached the engine as booleans) and one Java NPE.
- parity-native-8: 912 passed, 0 failed, 19 NOTYET, 161 not applicable on the JVM-only list, 4 skipped.
