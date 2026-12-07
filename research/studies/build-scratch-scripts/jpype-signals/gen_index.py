import json
rows = {}
for l in open('$BUILD_SCRATCH/jpype-signals/all-issues.jsonl'):
    r = json.loads(l)
    rows[r['number']] = r
MERGED = {136, 680, 703, 716, 753, 809, 814, 832, 855, 886, 912, 937, 1259, 1416, 1447, 1448, 1450}
# number: (group, symptom or root cause, touches, reproduces on master, open PR that addresses it)
I = [
 (1496, 'G2', 'handler wakes the main thread (`main.interrupt()`) before recording the signal (`interruptPy`): `InterruptedException`, late `KeyboardInterrupt`, or abort', '`JPypeSignal.getSignalHandler`, `JPJavaError::toPython` (`jp_exception.cpp`)', 'yes, 4.1', '#1499 (see the caveat of 4.4)'),
 (1499, 'G2', 'the two statements swapped, plus `SignalInterruptRaceTest` (`784c50d1a58454ce2b963cf3ad66c919d341e694`, CI green 2026-10-06)', '`JPypeSignal.java`, `test_signals.py`, `CHANGELOG.rst`', 'n/a', 'itself; sets `interruptState` too early, 4.4'),
 (1497, 'G1, G3', 'JVM signal thread calls `PyErr_SetInterruptEx` without a thread state: SIGSEGV when Python\'s SIGTERM handler is the default; with the crash fixed the signal is dropped', '`interruptPy` in `jp_context.cpp`, `JPypeSignal.installHandlers`', 'yes, 4.2', 'none'),
 (255, 'G4', 'no `KeyboardInterrupt` after `startJVM` (JPype 0.6.2); answer was `-Xrs`, with Python handling the signal only when back in Python', 'JVM signal handlers', 'no (4.5)', 'superseded by #716, #814'),
 (556, 'G2', 'Ctrl+C in Spyder/IPython during Java calls segfaults: JVM shutdown on INT, then a stale interrupt flag', '`JPypeSignal`, `JPypeContext.clearInterrupt`', 'no: the stale-flag case is correct on master (4.4)', 'none needed'),
 (716, 'G2', 'adds `JPypeSignal`: INT is rerouted to `main.interrupt()` (fixes #556)', '`JPypeSignal.java`', 'n/a', 'merged'),
 (778, 'G3', 'wish: ^C in non-interactive sessions should stop the process, add an `interrupt` option', '`_core.py`', 'n/a (implemented by #809)', 'none'),
 (809, 'G3', 'adds `startJVM(interrupt=...)`, default `not interactive()`', '`_core.py`, `JPypeContext.java`', 'n/a', 'merged'),
 (813, 'G2', '`KeyboardInterrupt` not raised after `startJVM`', '`JPypeSignal`, `interruptPy`', 'no (4.5)', 'fixed by #814'),
 (814, 'G2', '`interruptPy`: trip Python\'s signal state besides interrupting the Java thread (origin of the statement order of #1496)', '`JPypeSignal.java`, `jp_context.cpp`', 'n/a', 'merged'),
 (855, 'G2', 'interlocks for the stale interrupt: `hasInterrupt()`/`clearInterrupt(false)` before a Java call, `PyErr_CheckSignals()` in `toPython`', '`jp_context.cpp`, `jp_exception.cpp`, `pyjp_method.cpp`, `pyjp_field.cpp`, `JPypeContext.java`', 'works on master (4.4); broken by the order of #1499', 'none'),
 (860, 'G2', 'wish: a test bench for Ctrl+C (closed "not planned")', '`test_signals.py`', 'n/a', '#1499 adds a race test'),
 (995, 'G4', 'interactive session stuck in a `CompletableFuture` call with `interrupt=False`; stale, no reproducer', 'blocking Java call', 'no: `CompletableFuture.get()` is interrupted 20 of 20 (4.1)', 'none'),
 (1258, 'G3', 'wish: hand SIGTERM to Python like SIGINT with `interrupt=False` (LocalStack)', '`JPypeSignal`', 'n/a', 'implemented by #1259'),
 (1259, 'G1, G3', 'installs the same proxy for TERM; its test registers Python handlers first and skips Windows', '`JPypeSignal.java`, `jp_context.cpp`, `test_signals.py`', 'origin of #1497', 'merged'),
 (136, 'GIL', '`PyGILState_Ensure/Release` in the proxy callback from Java threads', '`jp_env.cpp` (the proxy callback, 2015)', 'n/a', 'merged; the idiom of fix (b)'),
 (620, 'GIL', 'reference queue thread aborts while waiting for the GIL', 'reference queue thread', 'not attempted', 'none'),
 (1349, 'GIL', 'deadlock between the GIL and the allocator mutex when the GC runs a finalizer', '`pyjp_value.cpp`', 'not attempted (not a signal path)', 'none'),
 (1448, 'G5', 'snapshot and restore of the JVM\'s SIGSEGV/SIGBUS/SIGILL/SIGFPE handlers, normalize exceptions at throw time, dynamic libstdc++; closes #1144, #1141, #842', '`jp_context.cpp`, `jp_exception.cpp`, `pyjp_module.cpp`', 'n/a', 'merged 2026-07-28'),
 (1447, 'G5', 'exception race (GC ping between throw and normalize); superseded by #1448', '`jp_exception.cpp`', 'n/a', 'merged'),
 (1416, 'G5', 'enforce dynamic linkage to libstdc++', '`CMakeLists.txt`, `jp_exception.cpp`, `jp_pythontypes.cpp`', 'n/a', 'merged'),
 (1450, 'G5', 'exception refactor (the `toPython`/`toJava` funnel code of 4.6 and 4.7)', 'many files (the exception funnel, `jp_exception.cpp`)', 'n/a', 'merged'),
 (1415, 'G5', 'crash in `JPPyErrFrame::normalize()`', '`jp_exception.cpp`', 'not attempted', 'closed by #1447/#1448'),
 (1261, 'G5', 'SIGSEGV at the end of a pytest run (1.5.2, JDK 24 C2); the maintainer asked "didn\'t we just fix this in #1448?" and the reporter agreed', '`_JTerminate`, shutdown', 'not attempted (needs the reporter\'s suite)', 'none needed per the thread'),
 (842, 'G5', 'SIGSEGV in `_JTerminate` at exit', '`_core.py`', 'not attempted; `test_shutdown.py` passes (5)', 'closed by #1448'),
 (1141, 'G5', 'segfault in `_JTerminate`', '`_core.py`', 'not attempted', 'closed by #1448'),
 (1144, 'G5', 'rare crashes on interpreter exit', 'shutdown', 'not attempted', 'closed by #1448'),
 (934, 'G5', 'non-deterministic SIGSEGV with pytest and log4j (fault handlers)', 'fault handlers', 'not attempted', 'closed by #1448'),
 (885, 'G5', 'JIT crash because a fault handler replaced the JVM\'s', 'fault handlers', 'no', 'none'),
 (886, 'G5', 'documents #885 (Python\'s faulthandler vs the JVM)', '`doc/userguide.rst`', 'n/a', 'merged'),
 (561, 'G5', 'access violation on Windows under pytest (`faulthandler`)', 'fault handlers', 'no (Windows)', 'none'),
 (1454, 'G5', 'a thread blocked in a Python proxy that returns after the JVM is gone corrupts the stack', '`jp_proxy.cpp`', 'not attempted', '#1458'),
 (1458, 'G5', 'park the thread instead of resuming into a destroyed JVM; `mergeable: false` (changelog)', '`jp_proxy.cpp`, `test_shutdown.py`', 'its tests are not part of master', 'itself'),
 (1452, 'G5', 'Windows CI: `testGui` segfault ten seconds later', 'tests', 'no (Windows)', '#1465'),
 (1465, 'G5', 'joins a background thread in `testGui` (for #1452)', 'tests', 'n/a', 'itself'),
 (1169, 'G5', 'threads and `detach()`: the JVM never ends', 'docs, threading', 'not a crash', '#1458 documents it'),
 (680, 'G5', 'the shutdown sequence (ask the JVM to exit, run hooks)', '`jp_context.cpp`, `JPypeContext.java`, `JPypeProxy.java`, `_core.py`', 'n/a', 'merged'),
 (703, 'G5', 'shutdown: interrupt all threads, disable Java calls earlier', '`jp_context.cpp`, `jp_gc.cpp`, `JPypeContext.java`, `JPypeReferenceQueue.java`', 'n/a', 'merged'),
 (753, 'G5', 'one-line fix: do not interrupt daemon threads at shutdown', '`JPypeContext.java`', 'n/a', 'merged'),
 (832, 'G5', 'defer deleting resources until the JVM is down (freeze on exit with a proxy)', '`jp_context.cpp`, `jp_typefactory.cpp`, `JPypeContext.java`', 'n/a', 'merged'),
 (937, 'G5', 'shutdown, `free_resources`', '`_core.py`, `config.py`, `jp_context.cpp`, `JPypeContext.java`', 'n/a', 'merged'),
 (817, 'G5', 'Java daemon threads keep Python from exiting', 'shutdown', 'no', 'fixed by #832'),
 (936, 'G5', '`shutdownJVM` hangs after 0.7.5 (clean shutdown)', 'shutdown', 'no', 'none'),
 (961, 'G5', '`System.exit` does not run Python `atexit`', 'shutdown', 'no (by design)', 'none'),
 (1268, 'G6', 'Testing updates (145 files). Its `JPypeSignal.java` is a bad conflict resolution: drops the TERM handler of #1259 and calls `interruptPy()` without the argument; `javac` fails (I ran it)', '`JPypeSignal.java`, tests, build files', 'n/a', 'not a competing fix; would break the build'),
 (1275, 'G6', 'Extension - renewed (178 files, on-hold); only touch: `Class<?>` generics in the old path of `JPypeSignal.java`', '`native/java/org/jpype/JPypeSignal.java`', 'n/a', 'not a competing fix'),
 (1475, 'G6', 'Java-hosts-Python embedding (draft, 674 files): handler moved to `org.jpype.internal.Signal`; its `interruptPy` has the GIL acquire, `main.interrupt()` is commented out, leftover `println("Foo ...")`', '`internal/Signal.java`, `jp_context.cpp`', 'not built', 'overlapping rewrite of the same code'),
]
out = ['| # | title (as on GitHub) | state | group | symptom or root cause | touches | reproduces on master (section) | open PR that addresses it |', '|---|---|---|---|---|---|---|---|']
for n, g, sym, touch, rep, pr in I:
    r = rows[n]
    st = r['state']
    if r['pr']:
        st = 'merged' if n in MERGED else st
        kind = 'PR '
    else:
        kind = ''
    title = r['title'].replace('|', '/')
    if len(title) > 80:
        title = title[:77] + '...'
    out.append('| %s#%d | %s | %s | %s | %s | %s | %s | %s |' % (kind, n, title, st, g, sym, touch, rep, pr))
print('\n'.join(out))
