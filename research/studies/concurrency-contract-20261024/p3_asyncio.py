"""Probe 3: an asyncio app, 100 concurrent tasks, calling the bindings via to_thread / run_in_executor, and via the bindings' AsyncExecutor."""
import asyncio, os, time
from concurrent.futures import ThreadPoolExecutor
from common import *

TASKS = 100; ITER = int(os.environ.get("ITER", "20")); PROBE = "p3_asyncio"; watchdog(1500, PROBE)
d = workdir(PROBE); db = create(d + "/db")
db.command("sql", "CREATE DOCUMENT TYPE Counter"); db.command("sql", "CREATE PROPERTY Counter.id INTEGER"); db.command("sql", "CREATE INDEX ON Counter (id) UNIQUE")
db.command("sql", "CREATE DOCUMENT TYPE Ledger"); db.command("sql", "CREATE PROPERTY Ledger.op LONG"); db.command("sql", "CREATE INDEX ON Ledger (op) UNIQUE")
db.command("sql", "CREATE DOCUMENT TYPE A2"); db.command("sql", "CREATE PROPERTY A2.id LONG"); db.command("sql", "CREATE INDEX ON A2 (id) UNIQUE")
with db.transaction():
    for k in range(10): db.command("sql", "INSERT INTO Counter SET id = ?, n = 0", k)

def work(prefix, t, i):
    k = (t + i) % 10
    def fn():
        db.command("sql", "UPDATE Counter SET n = n + 1 WHERE id = ?", k)   # atomic in the engine; see p2 for why not read-modify-write
        db.command("sql", "INSERT INTO Ledger SET op = ?", prefix * 10**7 + t * 1000 + i)
    db.run_in_transaction(fn, retries=60)
    return scalar(db, "SELECT count(*) AS c FROM Ledger")

async def heartbeat(stop, lags):
    while not stop.is_set():
        t = time.perf_counter(); await asyncio.sleep(0.01); lags.append(time.perf_counter() - t - 0.01)

def pct(a, p): a = sorted(a); return round(a[min(len(a) - 1, int(len(a) * p))] * 1000, 1) if a else None

async def phase(name, prefix, call):
    lags = []; stop = asyncio.Event(); hb = asyncio.create_task(heartbeat(stop, lags)); t0 = time.perf_counter(); err = None
    async def task(t):
        for i in range(ITER): await call(work, prefix, t, i)
    try:
        await asyncio.wait_for(asyncio.gather(*[task(t) for t in range(TASKS)]), 600)
    except BaseException as e:
        err = exc_summary(e)
    el = time.perf_counter() - t0; stop.set(); await hb
    got = scalar(db, "SELECT count(*) AS c FROM Ledger WHERE op >= ? AND op < ?", prefix * 10**7, (prefix + 1) * 10**7)
    return dict(phase=name, ok=(err is None and got == TASKS * ITER), tasks=TASKS, ops=TASKS * ITER, landed=got, seconds=round(el, 2),
                loop_lag_ms_p50=pct(lags, .5), loop_lag_ms_p99=pct(lags, .99), loop_lag_ms_max=pct(lags, 1.0), error=err)

async def phase_async_exec(level):
    loop = asyncio.get_running_loop(); lags = []; stop = asyncio.Event(); hb = asyncio.create_task(heartbeat(stop, lags)); err = None; t0 = time.perf_counter(); unsupported = False
    adb = create(d + f"/async{level}")   # one async executor per database; close() is final for that handle
    adb.command("sql", "CREATE DOCUMENT TYPE A2"); adb.command("sql", "CREATE PROPERTY A2.id LONG"); adb.command("sql", "CREATE INDEX ON A2 (id) UNIQUE")
    try:
        ex = adb.async_executor(); ex.set_parallel_level(level)
        async def task(t):
            for i in range(ITER):
                fut = loop.create_future()
                def okcb(r=None, f=fut): loop.call_soon_threadsafe(lambda: f.done() or f.set_result(1))
                def ercb(e=None, f=fut): loop.call_soon_threadsafe(lambda: f.done() or f.set_exception(RuntimeError(str(e))))
                ex.command("sql", f"INSERT INTO A2 SET id = {level * 10**7 + t * 1000 + i}", callback=okcb, error_callback=ercb)
                await asyncio.wait_for(fut, 60)
        await asyncio.wait_for(asyncio.gather(*[task(t) for t in range(TASKS)]), 600)
        ex.wait_completion(); ex.close()
    except BaseException as e:
        err = exc_summary(e); unsupported = "native" in err.lower() and "needs" in err.lower() or "NotOnNative" in err
    el = time.perf_counter() - t0; stop.set(); await hb
    got = scalar(adb, "SELECT count(*) AS c FROM A2"); adb.close()
    return dict(phase=f"AsyncExecutor_parallel{level}_awaited_via_call_soon_threadsafe", ok=(err is None and got == TASKS * ITER), unsupported=unsupported, ops=TASKS * ITER,
                landed=got, seconds=round(el, 2), loop_lag_ms_p99=pct(lags, .99), loop_lag_ms_max=pct(lags, 1.0), error=err)

async def main():
    pool = ThreadPoolExecutor(32); loop = asyncio.get_running_loop(); rows = []
    async def c_thread(f, *a): return await asyncio.to_thread(f, *a)
    async def c_exec(f, *a): return await loop.run_in_executor(pool, f, *a)
    async def c_block(f, *a): return f(*a)   # the anti-pattern: the call runs ON the loop
    rows.append(await phase("to_thread", 1, c_thread))
    rows.append(await phase("run_in_executor_pool32", 2, c_exec))
    rows.append(await phase("blocking_call_on_event_loop (anti-pattern, lag expected)", 3, c_block))
    rows.append(await phase_async_exec(1))
    rows.append(await phase_async_exec(4))
    return rows
rows = asyncio.run(main())
n_counter = sum(scalar(db, "SELECT n FROM Counter WHERE id = ?", k) for k in range(10)); led = scalar(db, "SELECT count(*) AS c FROM Ledger")
db.close()
core = [r for r in rows if not r["phase"].startswith("AsyncExecutor")]
emit(PROBE, all(r["ok"] for r in core) and n_counter == led == 3 * TASKS * ITER, counter_sum=n_counter, ledger_rows=led, phases=rows)
