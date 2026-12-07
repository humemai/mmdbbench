"""Case 4: reader threads during a bulk load see only committed chunks.

  readers.py --api insert_many|arrow --shape calls|onecall --total N --chunk C --readers R --reps K --out FILE

One writer thread and R reader threads share one Database. A reader scan returns the ids that are stored; they must be the contiguous 0..m-1 with m a
multiple of C (whole chunks only), m never decreases for a reader, and sampled documents must be whole. `calls` shape also has ground truth: `allowed`
is set before the call of chunk k starts, `required` after it returned, so required <= m <= allowed must hold.
"""
import argparse, json, os, random, shutil, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ab, np, gen, load, make_schema, count, check_rows, read_range, PATHMODE, COLP, L, CROSS, TYPE, rows_of)

WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-columnar-faults-20261025/work"))


def one_rep(a, rep):
    d = f"{WORK}/readers-{PATHMODE}-{a.api}-{a.shape}-{os.getpid()}-{rep}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    db = ab.create_database(d + "/db"); make_schema(db)
    C, N = a.chunk, a.total
    st = {"allowed": 0, "required": 0}
    stop = threading.Event()
    agg = {"scans": 0, "partial_chunk": 0, "noncontiguous": 0, "regressed": 0, "uncommitted_visible": 0, "committed_invisible": 0, "torn_docs": 0, "vanished": 0,
           "errors": [], "distinct_m": set(), "samples": []}
    lock = threading.Lock()

    def reader(seed):
        rnd = random.Random(seed); last = 0; it = 0
        while not stop.is_set():
            try:
                lo = st["required"]
                ids = np.array([r["id"] for r in db.query("sql", "SELECT id FROM T").to_list()], dtype=np.int64)
                hi = st["allowed"]
                m = len(ids)
                bad = {}
                if m % C: bad["partial_chunk"] = 1
                if m and not (ids.min() == 0 and ids.max() == m - 1 and len(np.unique(ids)) == m): bad["noncontiguous"] = 1
                if m < last: bad["regressed"] = 1
                if a.shape == "calls":
                    if m > hi: bad["uncommitted_visible"] = 1
                    if m < lo: bad["committed_invisible"] = 1
                last = max(last, m)
                torn = vanished = 0
                if m and it % 3 == 0:
                    pick = [int(x) for x in rnd.sample(list(ids.tolist()), min(m, 30))]
                    got = [r for i in pick for r in db.query("sql", "SELECT FROM T WHERE id = ?", i).to_list()]
                    vanished = len(pick) - len(got)
                    _, torn = check_rows(got) if got else (None, 0)
                it += 1
                with lock:
                    agg["scans"] += 1; agg["distinct_m"].add(m); agg["torn_docs"] += torn; agg["vanished"] += vanished
                    for k, v in bad.items():
                        agg[k] += v
                        if len(agg["samples"]) < 5: agg["samples"].append({k: v, "m": m, "lo": lo, "hi": hi})
            except Exception as e:
                with lock:
                    if len(agg["errors"]) < 3: agg["errors"].append(f"{type(e).__name__}: {str(e)[:200]}")

    ths = [threading.Thread(target=reader, args=(rep * 100 + i,), daemon=True) for i in range(a.readers)]
    for t in ths: t.start()
    time.sleep(0.2)
    err = None
    try:
        if a.shape == "calls":
            for k in range(N // C):
                st["allowed"] = (k + 1) * C
                load(db, a.api, gen(np.arange(k * C, (k + 1) * C, dtype=np.int64)), C)
                st["required"] = (k + 1) * C
        elif a.api == "insert_many":
            def rowgen():
                for k in range(N // C):
                    yield from rows_of(gen(np.arange(k * C, (k + 1) * C, dtype=np.int64)))
            db.insert_many(TYPE, rowgen(), commit_every=C)
        else:
            load(db, a.api, gen(np.arange(N, dtype=np.int64)), C)
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:200]}"
    time.sleep(0.3); stop.set()
    for t in ths: t.join()
    final = count(db)
    _, torn_final = check_rows(read_range(db, 0, N + 1))
    db.close(); shutil.rmtree(d, ignore_errors=True)
    agg["distinct_m"] = len(agg["distinct_m"])
    agg.update(writer_error=err, final_count=final, final_torn=torn_final)
    return agg


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("api", "shape", "out"): ap.add_argument("--" + k, required=True)
    for k in ("total", "chunk", "readers", "reps"): ap.add_argument("--" + k, type=int, required=True)
    a = ap.parse_args()
    reps = [one_rep(a, i) for i in range(a.reps)]
    keys = ("scans", "partial_chunk", "noncontiguous", "regressed", "uncommitted_visible", "committed_invisible", "torn_docs", "vanished")
    s = {k: sum(r[k] for r in reps) for k in keys}
    s.update(errors=[e for r in reps for e in r["errors"]][:3], writer_errors=[r["writer_error"] for r in reps if r["writer_error"]],
             final_count_ok=all(r["final_count"] == a.total for r in reps), final_torn=sum(r["final_torn"] for r in reps),
             distinct_m_min=min(r["distinct_m"] for r in reps), samples=[x for r in reps for x in r["samples"]][:5])
    colp = CROSS.get(COLP, 0)
    void = []
    if PATHMODE == "columnar" and colp == 0: void.append("no columnar crossing")
    if PATHMODE == "json" and colp != 0: void.append("json path sent a columnar crossing")
    if s["distinct_m_min"] < 3: void.append(f"readers saw only {s['distinct_m_min']} distinct visible sizes in a rep (no intermediate state observed)")
    bad = sum(s[k] for k in keys if k not in ("scans", "partial_chunk")) + len(s["errors"]) + len(s["writer_errors"]) + s["final_torn"] + (0 if s["final_count_ok"] else 1)
    status = "VOID" if void else ("PASS" if bad == 0 else "FAIL")
    unit = f"readers-{PATHMODE}-{a.api}-{a.shape}"
    res = {"case": "readers", "unit": unit, "path": PATHMODE, "api": a.api, "shape": a.shape, "status": status, "void": void, "summary": s, "crossings": dict(CROSS)}
    tmp = a.out + ".new"; json.dump(res, open(tmp, "w"), indent=1, default=str); os.replace(tmp, a.out)
    L("UNIT " + json.dumps({"unit": unit, "status": status, "void": void, **s}, default=str))
