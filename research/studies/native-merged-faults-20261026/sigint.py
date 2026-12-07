"""Case 6: Ctrl-C (a real SIGINT from the parent) during (fn) a long query that calls a registered Python function, and (insert) insert_many. Rule: README.md.

  sigint.py drive --scenario fn|insert --reps K --out F
  sigint.py child SCENARIO DB MARKER NOSIG       (the parent starts it with SIGINT IGNORED; it installs the default handler itself)
  sigint.py prepare DB   |   sigint.py verify SCENARIO DB EXPECTED_COUNT
"""
import json, os, random, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
N_FN, N_INS, CHUNK = 20000, 600000, 1000
WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))


def schema(db):
    for s in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.val STRING", "CREATE INDEX ON T (id) UNIQUE"):
        db.command("sql", s)


def prepare(db_path):
    from common import ab, np
    db = ab.create_database(db_path); schema(db)
    db.insert_columns("T", {"id": np.arange(N_FN, dtype=np.int64), "val": ["r%d" % i for i in range(N_FN)]}, commit_every=5000)
    db.close()


def child(scenario, db_path, marker, nosig):
    signal.signal(signal.SIGINT, signal.default_int_handler)   # started with SIGINT ignored (a background job): install the handler here
    from common import ab, scalar
    signal.signal(signal.SIGINT, signal.default_int_handler)
    o = {"scenario": scenario, "handler": repr(signal.getsignal(signal.SIGINT))}
    t_mark = [None]

    def mark():
        open(marker, "w").close(); t_mark[0] = time.time()

    outcome, cause, expected = "completed", None, None
    try:
        if scenario == "fn":
            db = ab.open_database(db_path)
            calls = [0]

            def pyslow(x):
                calls[0] += 1
                if calls[0] == 200: mark()
                time.sleep(0.0001)
                return x
            db.register_function("pyslow", pyslow)
            try:
                db.query("sql", "SELECT sum(pyslow(id)) AS s FROM T").to_list()
            except KeyboardInterrupt as e:
                outcome, cause = "KeyboardInterrupt", type(e.__cause__).__name__ if e.__cause__ is not None else None
            except BaseException as e:
                outcome = f"other:{type(e).__name__}: {str(e)[:200]}"
        else:
            db = ab.create_database(db_path); schema(db)

            def rowgen():
                for i in range(N_INS):
                    if i == 3000: mark()
                    yield {"id": i, "val": "r%d" % i}
            try:
                db.insert_many("T", rowgen())   # the merged default commit_every (1000)
            except KeyboardInterrupt as e:
                outcome, cause = "KeyboardInterrupt", type(e.__cause__).__name__ if e.__cause__ is not None else None
            except BaseException as e:
                outcome = f"other:{type(e).__name__}: {str(e)[:200]}"
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # a SIGINT after the work is "late"
    o.update(outcome=outcome, cause=cause, mark_to_end=round(time.time() - t_mark[0], 3) if t_mark[0] else None)
    try:
        o["tx_active"] = bool(db.is_transaction_active())
        if scenario == "fn":
            s = db.query("sql", "SELECT sum(pyslow(id)) AS s FROM T WHERE id < 50").to_list()[0]["s"]   # the function still works after the interrupt
            with db.transaction():
                db.command("sql", "INSERT INTO T SET id = -1, val = 'f'")
            m = scalar(db, "SELECT count(*) AS c FROM T")
            o.update(followup_ok=bool(s == 1225 and m == N_FN + 1), count=m, expected=N_FN + 1)
        else:
            ids = sorted(r["id"] for r in db.query("sql", "SELECT id FROM T").to_list())
            m = len(ids)
            o.update(rows_before_followup=m, contiguous=bool(m == 0 or (ids[0] == 0 and ids[-1] == m - 1 and len(set(ids)) == m)), partial=int(m % CHUNK) if m != N_INS else 0)
            n2 = db.insert_many("T", [{"id": 10_000_000 + i, "val": "f"} for i in range(2000)])
            o.update(followup_ok=bool(n2 == 2000 and scalar(db, "SELECT count(*) AS c FROM T") == m + 2000), count=m + 2000, expected=m + 2000)
        db.close()
    except BaseException as e:
        o.update(followup_ok=False, followup_error=f"{type(e).__name__}: {str(e)[:200]}")
    print("OUTCOME " + json.dumps(o), flush=True)


def verify(scenario, db_path, expected):
    from common import ab, scalar, L
    from graphbatch import check_graph
    out = {}
    try:
        db = ab.open_database(db_path)
        flags, _ = check_graph(db)
        rows = db.query("sql", "SELECT id, val FROM T").to_list()
        torn = sum(1 for r in rows if r["id"] is not None and r["id"] >= 0 and r["val"] != ("f" if r["id"] >= 10_000_000 else "r%d" % r["id"]))
        main = sorted(r["id"] for r in rows if 0 <= r["id"] < 10_000_000)
        contiguous = bool(not main or (main[0] == 0 and main[-1] == len(main) - 1 and len(set(main)) == len(main)))
        if scenario == "fn": contiguous = bool(len(main) == N_FN)
        with db.transaction():
            db.command("sql", "INSERT INTO T SET id = 2000000000, val = 'w'")
        db.close()
        out.update(check_flags=flags, count=len(rows), torn=torn, contiguous=contiguous, writable_after_recovery=True)
        out["ok"] = bool(not flags and len(rows) == expected and not torn and contiguous)
    except BaseException as e:
        out.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
    L("VERIFY " + json.dumps(out, default=str))


def spawn(args, ignore_sigint, logbase):
    return subprocess.Popen([sys.executable, "-u", __file__, *args], stdout=open(logbase + ".out", "w"), stderr=open(logbase + ".err", "w"),
                            preexec_fn=(lambda: signal.signal(signal.SIGINT, signal.SIG_IGN)) if ignore_sigint else None)


def outcome_of(logbase):
    for l in open(logbase + ".out"):
        if l.startswith("OUTCOME "): return json.loads(l[8:])
    return None


def drive(a):
    from harness import write_json
    d = f"{WORK}/sigint-{a.scenario}-{os.getpid()}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    base = f"{d}/fn-db"
    if a.scenario == "fn":
        subprocess.run([sys.executable, "-u", __file__, "prepare", base], check=True, capture_output=True, timeout=600)
    # calibration: one uninterrupted child (nosig): the marker-to-end time of the work
    cal = d + "/cal"; p = spawn(["child", a.scenario, f"{d}/cal-db", cal + ".mark", "1"], True, cal) if a.scenario == "insert" else None
    if a.scenario == "fn":
        shutil.copytree(base, f"{d}/cal-db"); p = spawn(["child", "fn", f"{d}/cal-db", cal + ".mark", "1"], True, cal)
    p.wait(); o = outcome_of(cal)
    window = max(0.05, 0.9 * (o or {}).get("mark_to_end", 0.2))
    print(f"{a.scenario}: calibrated window {window:.2f} s (outcome {(o or {}).get('outcome')}, rc {p.returncode})", flush=True)
    shutil.rmtree(f"{d}/cal-db", ignore_errors=True)
    runs = []
    for it in range(a.reps):
        db = f"{d}/db-{it}"; mark = f"{d}/mark-{it}"; lb = f"{d}/rep-{it}"
        if a.scenario == "fn": shutil.copytree(base, db)
        p = spawn(["child", a.scenario, db, mark, "0"], True, lb)
        t0 = time.time()
        while not os.path.exists(mark) and p.poll() is None and time.time() - t0 < 300: time.sleep(0.002)
        delivered = False
        if p.poll() is None:
            time.sleep(random.uniform(0.0, window))
            try:
                os.kill(p.pid, signal.SIGINT); delivered = True
            except ProcessLookupError:
                pass
        try:
            p.wait(timeout=300)
        except subprocess.TimeoutExpired:
            p.kill(); p.wait()
        o = outcome_of(lb); err = open(lb + ".err").read(); out = open(lb + ".out").read()
        bad_text = any(w in (err + out) for w in ("Fatal", "abort", "SIGSEGV", "Segmentation", "core dumped"))
        crash = bool(p.returncode != 0 or o is None or bad_text)
        r = {"it": it, "rc": p.returncode, "delivered": delivered, "crash": crash, "outcome": (o or {}).get("outcome"), "cause": (o or {}).get("cause"), "handler": (o or {}).get("handler"),
             "followup_ok": bool((o or {}).get("followup_ok")) and not (o or {}).get("tx_active"), "partial": (o or {}).get("partial", 0), "contiguous": (o or {}).get("contiguous", True),
             "expected": (o or {}).get("expected"), "stderr_tail": err[-300:] if crash else ""}
        r["late"] = bool(r["outcome"] == "completed")
        if o and not crash and os.path.exists(db):
            v = subprocess.run([sys.executable, "-u", __file__, "verify", a.scenario, db, str(r["expected"])], capture_output=True, text=True, timeout=600)
            ls = [l for l in v.stdout.splitlines() if l.startswith("VERIFY ")]
            r["verify"] = json.loads(ls[-1][7:]) if ls else {"ok": False, "error": "no VERIFY: " + v.stderr[-300:]}
        else:
            r["verify"] = {"ok": False, "error": "no verify (crash or no outcome)"} if crash else {"ok": True}
        r["ok"] = bool(r["late"] and not crash) or bool(r["outcome"] == "KeyboardInterrupt" and not crash and r["followup_ok"] and r["contiguous"] and not r["partial"] and r["verify"].get("ok"))
        runs.append(r)
        print(f"{a.scenario} sigint {it}: " + json.dumps({k: r.get(k) for k in ("ok", "outcome", "cause", "rc", "late", "crash", "followup_ok", "partial")} | {"verify_ok": r["verify"].get("ok"), "count": r["verify"].get("count")}), flush=True)
        if r["ok"]:
            shutil.rmtree(db, ignore_errors=True)
    n = len(runs); on_time = [r for r in runs if r["outcome"] == "KeyboardInterrupt"]
    s = dict(runs=n, runs_ok=sum(1 for r in runs if r["ok"]), on_time=len(on_time), keyboard_interrupt=len(on_time), other=sum(1 for r in runs if (r["outcome"] or "").startswith("other")), late=sum(1 for r in runs if r["late"]),
             crash=sum(1 for r in runs if r["crash"]), followup_failed=sum(1 for r in on_time if not r["followup_ok"]), reopen_failed=sum(1 for r in runs if r["verify"].get("ok") is False and not r["crash"]),
             check_flags=sorted({f for r in runs for f in r["verify"].get("check_flags", [])}), partial=sum(int(r["partial"] or 0) for r in runs), torn=sum(int(r["verify"].get("torn", 0) or 0) for r in runs),
             chained=sum(1 for r in on_time if r["cause"]), handler=sorted({r["handler"] for r in runs if r["handler"]}))
    void = [f"only {len(on_time)}/{n} SIGINTs landed while the work ran"] if len(on_time) < 0.9 * n else []
    status = "VOID" if void else ("PASS" if s["runs_ok"] == n else "FAIL")
    unit = f"sigint-{a.scenario}"
    write_json(a.out, {"case": "sigint", "unit": unit, "path": "native", "status": status, "void": void, "window_s": round(window, 3), "summary": s, "failures": [r for r in runs if not r["ok"]][:3]})
    print("UNIT " + json.dumps({"unit": unit, "status": status, "void": void, **s}), flush=True)
    if status == "PASS": shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prepare": prepare(sys.argv[2])
    elif cmd == "child": child(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] == "1")
    elif cmd == "verify": verify(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--scenario", required=True); ap.add_argument("--reps", type=int, default=20); ap.add_argument("--out", required=True)
        drive(ap.parse_args())
