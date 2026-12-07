"""Case 1: kill -9 a writer in the middle of a bulk load, reopen, verify.

  kill.py drive  --unit U --api insert_many|arrow --shape onecall|calls --total N --chunk C --kills K --out FILE   (no engine in this process)
  kill.py writer DB ACKFILE API SHAPE TOTAL CHUNK        (child: loads, fsyncs one ack line per committed chunk before it prints)
  kill.py verify DB ACKFILE TOTAL CHUNK                  (child: reopen after the kill; prints VERIFY {json})
  kill.py control --out FILE                             (negative control: the verifier must flag injected faults)

Ack: `calls` shape = after the API call for the chunk returned; `onecall` shape = a reader thread of the writer saw the rows committed.
PATHMODE=columnar|json is read by common.py in the children.
"""
import json, os, random, shutil, signal, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------------------------------------------- writer
def writer(db_path, ackfile, api, shape, total, chunk):
    from common import (CROSS, COLP, ROWS, MANY, TYPE, ab, count, gen, load, make_schema, rows_of, table_of, np, L, PATHMODE)
    import faulthandler, signal as sg
    faulthandler.register(sg.SIGUSR1, all_threads=True)
    db = ab.create_database(db_path)
    make_schema(db)
    fd = os.open(ackfile, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    lock = threading.Lock()

    def ack(k):
        with lock:
            os.write(fd, (json.dumps({"chunk": k, "colp": CROSS.get(COLP, 0), "rows": CROSS.get(ROWS, 0), "many": CROSS.get(MANY, 0)}) + "\n").encode())
            os.fsync(fd)   # on disk before it is printed: what the parent calls acked
            L("ACK", k)

    L("READY", PATHMODE, api, shape)
    nchunks = total // chunk
    if shape == "calls":
        for k in range(nchunks):
            cols = gen(np.arange(k * chunk, (k + 1) * chunk, dtype=np.int64))
            n = load(db, api, cols, chunk)
            assert n == chunk, n
            ack(k)
    else:
        stop = threading.Event()

        def monitor():
            seen = 0
            while not stop.is_set():
                k = count(db) // chunk
                while seen < k:
                    ack(seen); seen += 1
                time.sleep(0.01)

        t = threading.Thread(target=monitor, daemon=True); t.start()
        if api in ("insert_many", "insert_many_default"):
            def rowgen():
                for k in range(nchunks):
                    yield from rows_of(gen(np.arange(k * chunk, (k + 1) * chunk, dtype=np.int64)))
            n = db.insert_many(TYPE, rowgen()) if api == "insert_many_default" else db.insert_many(TYPE, rowgen(), commit_every=chunk)
        else:
            n = load(db, api, gen(np.arange(total, dtype=np.int64)), chunk)
        time.sleep(0.2); stop.set(); t.join()
        L("LOAD_RETURNED", n)
    db.close()
    L("FINISHED")


# ---------------------------------------------------------------------------------------------------------------- verify
def verify(db_path, ackfile, total, chunk):
    from common import (TYPE, ab, check_database, check_rows, count, gen, np, read_range, scalar, L)
    out = {}
    try:
        t0 = time.time()
        db = ab.open_database(db_path)
        out["reopen_s"] = round(time.time() - t0, 2)
        try:
            ok_type = scalar(db, "SELECT count(*) AS c FROM schema:types WHERE name = 'T'") == 1
        except Exception:
            ok_type = False
        if not ok_type:   # killed before the schema was committed: nothing to verify, nothing was acked
            out.update(no_schema=True, ok=True, count=0, acked_chunks=0)
            db.close(); L("VERIFY " + json.dumps(out)); return
        flags, raw = check_database(db)
        out.update(check_flags=flags, check_raw=raw)
        acks = [json.loads(l) for l in open(ackfile) if l.strip()]
        acked = sorted({a["chunk"] for a in acks})
        # a full scan with no index in the plan: the ids that are really stored
        scan = np.array(sorted(r["id"] for r in db.query("sql", "SELECT id FROM T").to_list()), dtype=np.int64)
        m = len(scan)
        idx_count = scalar(db, "SELECT count(*) AS c FROM T WHERE id >= 0 AND id < ?", total + 1)
        rows = read_range(db, 0, total + 1)
        ids, torn = check_rows(rows)
        dup = int(m - len(np.unique(scan)))
        lost = [k for k in acked if int(np.count_nonzero((scan >= k * chunk) & (scan < (k + 1) * chunk))) != chunk]
        points = [random.randrange(m) for _ in range(min(m, 50))] if m else []
        point_bad = sum(1 for i in points if scalar(db, "SELECT count(*) AS c FROM T WHERE id = ?", int(scan[i])) != 1)
        last = acks[-1] if acks else {"colp": 0, "rows": 0, "many": 0}
        out.update(count=m, acked_chunks=len(acked), acked_lost=len(lost), partial_rows=int(m % chunk) if m != total else 0,
                   contiguous=bool(m == 0 or (scan[0] == 0 and scan[-1] == m - 1 and dup == 0)), duplicates=dup, torn_docs=torn,
                   index_count=int(idx_count), index_matches_scan=bool(idx_count == m and len(rows) == m), point_lookup_bad=point_bad,
                   crossings={k: last[k] for k in ("colp", "rows", "many")}, complete=bool(m == total))
        with db.transaction():
            db.command("sql", "INSERT INTO T SET id = ?, grp = 0, val = 0.0, cat = 'x', txt = 'x', flag = false, vec = [0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]", 2_000_000_000)
        out["writable_after_recovery"] = True
        db.close()
        out["ok"] = bool(not flags and out["acked_lost"] == 0 and out["partial_rows"] == 0 and out["contiguous"] and torn == 0 and dup == 0
                         and out["index_matches_scan"] and point_bad == 0)
    except BaseException as e:
        out.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
    L("VERIFY " + json.dumps(out, default=str))


# ---------------------------------------------------------------------------------------------------------------- control
def control(out):
    """The verifier must SEE injected faults (a probe that cannot fail proves nothing): clean load -> ok; each mutation -> not ok with the right counter."""
    from common import ab, make_schema, gen, load, np
    work = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))
    muts = {"clean": None, "deleted-row": "DELETE FROM T WHERE id = 1234", "half-a-chunk": "DELETE FROM T WHERE id >= 8000 AND id < 8500",
            "torn-txt": "UPDATE T SET txt = 'zzz' WHERE id = 77", "torn-vec": "UPDATE T SET vec = [0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0] WHERE id = 5",
            "missing-column": "UPDATE T REMOVE val WHERE id = 9"}
    want = {"clean": {}, "deleted-row": {"acked_lost": 1}, "half-a-chunk": {"partial_rows": 1}, "torn-txt": {"torn_docs": 1}, "torn-vec": {"torn_docs": 1}, "missing-column": {"torn_docs": 1}}
    res = {}
    for name, sql in muts.items():
        d = f"{work}/control-{os.getpid()}-{name}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        db = ab.create_database(d + "/db"); make_schema(db)
        with open(d + "/acks", "w") as af:
            for k in range(10):
                load(db, "insert_many", gen(np.arange(k * 1000, (k + 1) * 1000, dtype=np.int64)), 1000)
                af.write(json.dumps({"chunk": k, "colp": 0, "rows": 0, "many": 0}) + "\n")
        if sql:
            with db.transaction():
                db.command("sql", sql)
        db.close()
        v = subprocess.run([sys.executable, "-u", f"{HERE}/kill.py", "verify", d + "/db", d + "/acks", "10000", "1000"], capture_output=True, text=True, timeout=300)
        r = json.loads([l for l in v.stdout.splitlines() if l.startswith("VERIFY ")][-1][7:])
        seen = all(r.get(k, 0) >= n for k, n in want[name].items()) and (r.get("ok") is (name == "clean"))
        res[name] = {"detected" if name != "clean" else "accepted": bool(seen), "counters": {k: r.get(k) for k in ("ok", "acked_lost", "partial_rows", "torn_docs", "contiguous", "count")}}
        shutil.rmtree(d, ignore_errors=True)
    ok = all(all(v.get("detected", v.get("accepted")) for v in [x]) for x in res.values())
    doc = {"case": "control", "unit": "control", "path": os.environ.get("PATHMODE", "columnar"), "status": "PASS" if ok else "FAIL", "void": [], "mutations": res}
    tmp = out + ".new"; json.dump(doc, open(tmp, "w"), indent=1); os.replace(tmp, out)
    print("UNIT " + json.dumps({"unit": "control", "status": doc["status"], "mutations": res}), flush=True)


# ---------------------------------------------------------------------------------------------------------------- driver
def drive(a):
    work = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))
    path = os.environ.get("PATHMODE", "columnar")
    runs = []
    if a.kill_max <= 0:   # calibration: one writer runs to the end; the kill window is 90 % of its first-ack-to-exit time
        d = f"{work}/{a.unit}-{os.getpid()}-cal"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        with open(d + "/writer.log", "w") as lf:
            p = subprocess.Popen([sys.executable, "-u", f"{HERE}/kill.py", "writer", d + "/db", d + "/acks", a.api, a.shape, str(a.total), str(a.chunk)], stdout=lf, stderr=subprocess.STDOUT)
            while not (os.path.exists(d + "/acks") and os.path.getsize(d + "/acks") > 0) and p.poll() is None:
                time.sleep(0.002)
            t1 = time.time(); p.wait()
        a.kill_max = max(0.02, 0.9 * (time.time() - t1)); shutil.rmtree(d, ignore_errors=True)
        print(f"{a.unit}: calibrated kill window {a.kill_max:.2f} s (load {a.total} rows)", flush=True)
    for it in range(a.kills):
        d = f"{work}/{a.unit}-{os.getpid()}-{it}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        db, ack, log = d + "/db", d + "/acks", d + "/writer.log"
        open(ack, "w").close()
        with open(log, "w") as lf:
            p = subprocess.Popen([sys.executable, "-u", f"{HERE}/kill.py", "writer", db, ack, a.api, a.shape, str(a.total), str(a.chunk)], stdout=lf, stderr=subprocess.STDOUT)
            t0 = time.time()
            while os.path.getsize(ack) == 0 and p.poll() is None and time.time() - t0 < 180:
                time.sleep(0.005)
            first = os.path.getsize(ack) > 0
            until = time.time() + random.uniform(0.0, a.kill_max)
            while p.poll() is None and time.time() < until:   # a writer that finishes first is not killed (mid_load is then false)
                time.sleep(0.002)
            if p.poll() is None:
                os.kill(p.pid, signal.SIGKILL)   # kill -9 of the child this probe spawned
            p.wait()
        killed = p.returncode == -signal.SIGKILL
        v = subprocess.run([sys.executable, "-u", f"{HERE}/kill.py", "verify", db, ack, str(a.total), str(a.chunk)], capture_output=True, text=True, timeout=900)
        lines = [l for l in v.stdout.splitlines() if l.startswith("VERIFY ")]
        r = json.loads(lines[-1][7:]) if lines else {"ok": False, "error": f"no VERIFY line rc={v.returncode}: {v.stderr[-300:]}"}
        r.update(it=it, writer_rc=p.returncode, killed=killed, first_ack_seen=first)
        r["mid_load"] = bool(killed and first and not r.get("complete") and r.get("count", 0) > 0)
        runs.append(r)
        print(f"{a.unit} kill {it}: " + json.dumps({k: r.get(k) for k in ("ok", "count", "acked_chunks", "acked_lost", "partial_rows", "torn_docs", "duplicates", "mid_load", "writer_rc", "error")}), flush=True)
        if r.get("ok"):
            shutil.rmtree(d, ignore_errors=True)   # keep the directory of a failed run
    n = len(runs)
    mid = sum(1 for r in runs if r["mid_load"])
    last = [r.get("crossings") or {} for r in runs if r.get("acked_chunks")]
    colp, rows = sum(c.get("colp", 0) for c in last), sum(c.get("rows", 0) for c in last)
    void = []
    if path == "columnar" and colp == 0: void.append("columnar path sent no arcadedb_n_insert_colp")
    if path == "json" and colp != 0: void.append("json path sent arcadedb_n_insert_colp")
    if mid < 0.9 * n: void.append(f"only {mid}/{n} runs killed mid-load")
    s = {k: sum(int(r.get(k, 0) or 0) for r in runs) for k in ("acked_lost", "partial_rows", "torn_docs", "duplicates", "point_lookup_bad")}
    s.update(runs=n, runs_ok=sum(1 for r in runs if r.get("ok")), mid_load=mid, acked_chunks_total=sum(r.get("acked_chunks", 0) for r in runs),
             check_flags=sorted({f for r in runs for f in r.get("check_flags", [])}), reopen_failed=sum(1 for r in runs if "error" in r),
             not_contiguous=sum(1 for r in runs if r.get("contiguous") is False), index_mismatch=sum(1 for r in runs if r.get("index_matches_scan") is False),
             colp_crossings=colp, json_crossings=rows)
    status = "VOID" if void else ("PASS" if s["runs_ok"] == n else "FAIL")
    res = {"case": "kill", "unit": a.unit, "path": path, "api": a.api, "shape": a.shape, "total": a.total, "chunk": a.chunk, "kill_window_s": round(a.kill_max, 3), "status": status, "void": void, "summary": s,
           "failures": [r for r in runs if not r.get("ok")][:3]}
    tmp = a.out + ".new"; json.dump(res, open(tmp, "w"), indent=1, default=str); os.replace(tmp, a.out)
    print("UNIT " + json.dumps({"unit": a.unit, "status": status, "void": void, **s}), flush=True)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    cmd = sys.argv[1]
    if cmd == "writer":
        writer(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6]), int(sys.argv[7]))
    elif cmd == "verify":
        verify(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    elif cmd == "control":
        control(sys.argv[sys.argv.index("--out") + 1])
    else:
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument("cmd")
        for k in ("unit", "api", "shape", "out"): ap.add_argument("--" + k, required=True)
        for k in ("total", "chunk", "kills"): ap.add_argument("--" + k, type=int, required=True)
        ap.add_argument("--kill-max", type=float, default=0.0)   # 0 = calibrate
        drive(ap.parse_args())
