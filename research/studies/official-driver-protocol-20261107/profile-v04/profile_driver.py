"""profile_driver.py: where the per-call time of the official Python driver goes (UNTIMED, cProfile). Written 2026-11-08, NOT RUN against a server yet.

Modes (run through ../uvrun.sh ARM, so the environment is the study's arm environment; `-B` keeps the pinned study folders free of .pyc files):
  run ARM --port N --json FILE   ARM X (arcadedb-driver 0.4.0 over httpx), O (0.2.0, anchor for ArcadeData/arcadedb-drivers#108) or L (the study's lean arm: lean_http.LeanSession,
                                 a persistent http.client connection). Opens the route of the study (inputs/harness/routes.py), checks the answers (1 row, 5000 rows), then per statement:
                                 warm-up, unprofiled wall time (sanity check only), cProfile over the calls, grouped by package. Writes FILE (JSON).
  report --arm X=FILE --arm L=FILE [--arm O=FILE] [--meta FILE] --out FILE    merges the JSON files into one markdown file and prints it.
  selftest [--out FILE]          the pure parts (grouping, summary, markdown) on a tiny in-process function. Needs no server and no study module.

The statements are the ones of the timed study: sql.read1 is `ops["sql.read1"]` of the study's own route (client-v2/speed_client.py runs that same closure), sql.read5000 is the
closure speed_client.extras() builds for the same two routes (copied below). Call counts are exact; cProfile adds a cost to every call, so every seconds figure is relative.
"""
import argparse
import cProfile
import hashlib
import json
import os
import pstats
import sys
import sysconfig
import time

SELF = os.path.abspath(__file__)
HERE = os.path.dirname(SELF)
HARNESS = os.path.normpath(os.path.join(HERE, "..", "inputs", "harness"))
STDLIB = os.path.normpath(sysconfig.get_path("stdlib"))
TOP = 25
R5000 = "SELECT ckey, pkey, qty FROM Crud WHERE ckey < 5000"   # client-v2/speed_client.py R5000
ROWS5000 = 5000
ARM_ROUTE = {"X": "off_http", "O": "off_http", "L": "http_lean"}
ARM_DRIVER = {"X": "0.4.0", "O": "0.2.0", "L": None}            # the arcadedb-driver version each arm must have installed (checked: the arm, not the file)
ARM_LABEL = {"X": "arcadedb-driver 0.4.0 (httpx)", "O": "arcadedb-driver 0.2.0 (httpx)", "L": "lean arm: lean_http.LeanSession (persistent http.client)"}
LIB_NAMES = ("arcadedb-driver", "httpx", "httpcore", "h11", "anyio", "sniffio", "attrs")

G_HARNESS = "harness (routes.py, this script)"
G_LEAN = "lean_http (study L client)"
GROUP_ORDER = ["arcadedb_driver", "httpx", "httpcore", "h11", "anyio", "sniffio", "attrs", "json", "ssl", "socket", "http.client", G_LEAN, G_HARNESS, "other stdlib", "other"]
SITE = {"arcadedb_driver": "arcadedb_driver", "httpx": "httpx", "httpcore": "httpcore", "h11": "h11", "anyio": "anyio", "sniffio": "sniffio", "attr": "attrs", "attrs": "attrs"}
STD = {"json": "json", "ssl.py": "ssl", "socket.py": "socket", "http": "http.client"}
TRANSPORT = ("httpx", "httpcore", "h11", "anyio", "sniffio")


# ------------------------------------------------------------------------------------------------------------ grouping
def group_of(filename, stdlib=STDLIB, harness=HARNESS, self_path=SELF):
    """The package group of a Python function's file. C functions have no file ("~"): they are attributed to the group of their caller (summarize)."""
    f = filename.replace("\\", "/")
    if "/site-packages/" in f:
        return SITE.get(f.split("/site-packages/", 1)[1].split("/", 1)[0], "other")
    n = os.path.normpath(f)
    if n == os.path.join(harness, "lean_http.py"):
        return G_LEAN
    if n == self_path or n.startswith(harness + os.sep):
        return G_HARNESS
    if f.startswith("<frozen"):
        return "other stdlib"
    if n.startswith(stdlib + os.sep):
        return STD.get(n[len(stdlib) + 1:].split(os.sep, 1)[0], "other stdlib")
    return "other"


def short(fn, stdlib=STDLIB):
    f = fn.replace("\\", "/")
    if "/site-packages/" in f:
        return f.split("/site-packages/", 1)[1]
    n = os.path.normpath(f)
    if n.startswith(stdlib + os.sep):
        return n[len(stdlib) + 1:]
    return os.path.basename(f)


def _edge(ev):
    """One caller edge of cProfile.Profile.snapshot_stats: (ncalls, primitive calls, own time, cumulative time). NOTE the order differs from the entry tuple, which is (cc, nc, tt, ct, callers)."""
    if isinstance(ev, tuple):
        return ev[0], ev[2], ev[3]
    return ev, 0.0, 0.0


def summarize(pr, n_req, wall_us, top=TOP, stdlib=STDLIB):
    """Per-request figures of a finished cProfile run: totals, one record per group, the top functions by own time and by cumulative time.
    Own time of a C function is added to the group of the Python function that called it (per caller edge); the cumulative time of a group is the time of calls that ENTER the group from outside it."""
    stats = pstats.Stats(pr).stats
    k = 1.0 / n_req
    groups = {g: {"py_calls": 0.0, "c_calls": 0.0, "own_py_us": 0.0, "own_c_us": 0.0, "cum_us": 0.0} for g in GROUP_ORDER}
    tot = {"py_calls": 0.0, "c_calls": 0.0, "own_us": 0.0}
    funcs = []
    for (fn, ln, name), val in stats.items():
        if "_lsprof.Profiler" in name:
            continue   # the profiler's own disable() call
        nc, tt, ct, callers = val[1], val[2], val[3], val[4]
        tot["own_us"] += tt * k * 1e6
        if fn == "~":
            tot["c_calls"] += nc * k
            g, best = "other", -1
            if callers:
                for ckey, ev in callers.items():
                    e_nc, e_tt, _e_ct = _edge(ev)
                    cg = group_of(ckey[0])
                    groups[cg]["c_calls"] += e_nc * k
                    groups[cg]["own_c_us"] += e_tt * k * 1e6
                    if e_nc > best:
                        g, best = cg, e_nc
            else:
                groups["other"]["c_calls"] += nc * k
                groups["other"]["own_c_us"] += tt * k * 1e6
            label = name
        else:
            g = group_of(fn)
            tot["py_calls"] += nc * k
            groups[g]["py_calls"] += nc * k
            groups[g]["own_py_us"] += tt * k * 1e6
            if callers:
                for ckey, ev in callers.items():
                    if group_of(ckey[0]) != g:
                        groups[g]["cum_us"] += _edge(ev)[2] * k * 1e6
            else:
                groups[g]["cum_us"] += ct * k * 1e6   # entered from the unprofiled caller
            label = "%s:%d(%s)" % (short(fn, stdlib), ln, name)
        funcs.append({"fn": label, "group": g, "c": fn == "~", "calls": nc * k, "own_us": tt * k * 1e6, "cum_us": ct * k * 1e6})
    return {"n_req": n_req, "wall_us_per_req": wall_us, "total": tot, "groups": groups,
            "top_own": sorted(funcs, key=lambda x: -x["own_us"])[:top], "top_cum": sorted(funcs, key=lambda x: -x["cum_us"])[:top]}


# ------------------------------------------------------------------------------------------------------------ measuring
def profile_calls(fn, calls, start):
    """cProfile over fn(start), fn(start + 1), ...; returns the profile and the profiled wall time per call in us (inflated by the profiler)."""
    pr = cProfile.Profile()
    pc = time.perf_counter
    t0 = pc()   # outside the profiled region: no timer call lands in the profile
    pr.enable()
    for j in range(calls):
        fn(start + j)
    pr.disable()
    t1 = pc()
    return pr, (t1 - t0) / calls * 1e6


def wall_stats(fn, calls, start):
    """Per-call wall latency WITHOUT the profiler (a sanity check that the profile ran the call the study timed, not a result)."""
    pc = time.perf_counter
    lat = [0.0] * calls
    c0 = time.process_time()
    for j in range(calls):
        a = pc()
        fn(start + j)
        lat[j] = pc() - a
    c1 = time.process_time()
    ls = sorted(lat)
    return {"n": calls, "p50_us": ls[calls // 2] * 1e6, "p95_us": ls[int(calls * 0.95)] * 1e6, "mean_us": sum(lat) / calls * 1e6, "cpu_us": (c1 - c0) / calls * 1e6}


def measure_stmt(fn, calls, warm, top=TOP):
    for j in range(warm):
        fn(j)
    wall = wall_stats(fn, calls, warm)
    pr, prof_wall = profile_calls(fn, calls, warm + calls)
    return {"warm": warm, "wall": wall, "profile": summarize(pr, calls, prof_wall, top)}


def _norm(r):
    if hasattr(r, "to_dict"):
        r = r.to_dict()
    if isinstance(r, dict):
        return {c: (round(v, 6) if isinstance(v, float) else v) for c, v in r.items() if not c.startswith("@") and c != "_id"}
    return repr(r)


def check_answer(name, fn, n, expect_rows):
    """Untimed: n calls must each return exactly expect_rows rows; returns (digest of the sorted normalised rows, rows)."""
    out = []
    rows = None
    for i in range(n):
        rows = fn(i)
        if len(rows) != expect_rows:
            raise SystemExit("%s: call %d returned %d rows, expected %d (is the study data loaded on this server?)" % (name, i, len(rows), expect_rows))
        out.append(sorted(json.dumps(_norm(r), sort_keys=True, default=str) for r in rows))
    return hashlib.sha256(json.dumps(out).encode()).hexdigest()[:16], len(rows)


def versions():
    import importlib.metadata as md
    v = {}
    for n in LIB_NAMES:
        try:
            v[n] = md.version(n)
        except md.PackageNotFoundError:
            v[n] = "absent"
    v["python"] = sys.version.split()[0]
    return v


def run_arm(a):
    sys.dont_write_bytecode = True
    ver = versions()
    want = ARM_DRIVER[a.arm]
    if want is not None and ver["arcadedb-driver"] != want:
        raise SystemExit("arm %s needs arcadedb-driver %s, this environment has %s: stop" % (a.arm, want, ver["arcadedb-driver"]))
    if want is None and ver["arcadedb-driver"] != "absent":
        raise SystemExit("arm %s must run without an arcadedb-driver wheel, this environment has %s: stop" % (a.arm, ver["arcadedb-driver"]))
    sys.path.insert(0, HARNESS)
    import routes as R   # the study's own client routes (inputs/harness/routes.py); python -I dropped the script directory from sys.path
    R.HTTP_PORT = a.port   # routes.py reads HTTP_PORT as a module global when the route is built: this job's server is on its own host port
    kind = ARM_ROUTE[a.arm]
    route = R.make_route(kind)
    ops = route.ops()
    read1 = ops["sql.read1"]
    if kind == "http_lean":   # as client-v2/speed_client.py extras(): the same POST of the same JSON body, answer decoded by json
        post, q = route._post, route.q
        read5000 = lambda i: post(q, {"language": "sql", "command": R5000})  # noqa: E731
    else:
        db = route.db
        read5000 = lambda i: db.query(language="sql", command=R5000).result  # noqa: E731
    res = {"arm": a.arm, "label": ARM_LABEL[a.arm], "route": route.name, "port": a.port, "versions": ver, "stmt": {}}
    for name, fn, rows, calls, warm, sql in (("read1", read1, 1, a.calls, a.warm, "sql.read1: bound one-row read (ops['sql.read1'] of the study route)"),
                                            ("read5000", read5000, ROWS5000, a.big_calls, a.big_warm, "sql.read5000: " + R5000)):
        digest, n_rows = check_answer(name, fn, 20 if rows == 1 else 3, rows)
        print("%s %s: answers ok, %d rows, digest %s; warm-up %d, wall and profile %d calls each" % (a.arm, name, n_rows, digest, warm, calls), flush=True)
        st = measure_stmt(fn, calls, warm)
        st.update({"sql": sql, "rows": n_rows, "digest": digest})
        res["stmt"][name] = st
        print("%s %s: unprofiled p50 %.1f us, cpu %.1f us per call; profiled %.1f py calls and %.1f C calls per request" %
              (a.arm, name, st["wall"]["p50_us"], st["wall"]["cpu_us"], st["profile"]["total"]["py_calls"], st["profile"]["total"]["c_calls"]), flush=True)
    try:
        route.close()
    except Exception:  # noqa: BLE001 - the numbers are taken
        pass
    with open(a.json, "w") as f:
        json.dump(res, f, indent=1)
    print("wrote " + a.json)


# ------------------------------------------------------------------------------------------------------------ markdown
def _n(x, nd=1):
    return "%.*f" % (nd, x)


def _s(x, nd=1):
    return "%+.*f" % (nd, x)


def _table(header, rows, align):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(":---" if c == "l" else "---:" for c in align) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def _prof(res, arm, stmt):
    return res[arm]["stmt"][stmt]["profile"]


def _own(g):
    return g["own_py_us"] + g["own_c_us"]


def arms_table(res, stmt, arms):
    """One row per group: python calls, C calls, own us, share of own time, cumulative us per request, for each arm; the difference of the first two arms when there are two."""
    two = len(arms) == 2
    header, align = ["group"], "l"
    for a in arms:
        header += ["%s py calls" % a, "%s C calls" % a, "%s own us" % a, "%s own %%" % a, "%s cum us" % a]
        align += "rrrrr"
    if two:
        header += ["%s-%s py calls" % tuple(arms), "%s-%s own us" % tuple(arms)]
        align += "rr"
    rows = []
    for g in GROUP_ORDER:
        gs = [_prof(res, a, stmt)["groups"][g] for a in arms]
        if all(x["py_calls"] == 0 and x["c_calls"] == 0 for x in gs):
            continue
        row = [g]
        for a, x in zip(arms, gs):
            row += [_n(x["py_calls"]), _n(x["c_calls"]), _n(_own(x)), _n(100 * _own(x) / _prof(res, a, stmt)["total"]["own_us"]), _n(x["cum_us"])]
        if two:
            row += [_s(gs[0]["py_calls"] - gs[1]["py_calls"]), _s(_own(gs[0]) - _own(gs[1]))]
        rows.append(row)
    row = ["**total**"]
    for a in arms:
        t = _prof(res, a, stmt)["total"]
        row += [_n(t["py_calls"]), _n(t["c_calls"]), _n(t["own_us"]), "100.0", "-"]
    if two:
        t0, t1 = (_prof(res, a, stmt)["total"] for a in arms)
        row += [_s(t0["py_calls"] - t1["py_calls"]), _s(t0["own_us"] - t1["own_us"])]
    rows.append(row)
    return _table(header, rows, align)


def row_table(res, arms):
    """Marginal cost per extra row: (5,000-row request minus one-row request) / 4,999, per group."""
    header, align = ["group"], "l"
    for a in arms:
        header += ["%s py calls/row" % a, "%s C calls/row" % a, "%s own ns/row" % a]
        align += "rrr"
    rows = []
    div = res[arms[0]]["stmt"]["read5000"]["rows"] - res[arms[0]]["stmt"]["read1"]["rows"]
    for g in GROUP_ORDER:
        gb = [_prof(res, a, "read5000")["groups"][g] for a in arms]
        gl = [_prof(res, a, "read1")["groups"][g] for a in arms]
        if all(x["py_calls"] == 0 and x["c_calls"] == 0 for x in gb):
            continue
        row = [g]
        for x, y in zip(gb, gl):
            row += [_n((x["py_calls"] - y["py_calls"]) / div, 4), _n((x["c_calls"] - y["c_calls"]) / div, 4), _n((_own(x) - _own(y)) / div * 1000, 1)]
        rows.append(row)
    row = ["**total**"]
    for a in arms:
        tb, tl = _prof(res, a, "read5000")["total"], _prof(res, a, "read1")["total"]
        row += [_n((tb["py_calls"] - tl["py_calls"]) / div, 4), _n((tb["c_calls"] - tl["c_calls"]) / div, 4), _n((tb["own_us"] - tl["own_us"]) / div * 1000, 1)]
    rows.append(row)
    return _table(header, rows, align)


def top_table(res, arm, stmt, key):
    rows = []
    for i, f in enumerate(_prof(res, arm, stmt)[key], 1):
        rows.append([i, _n(f["calls"], 2), _n(f["own_us"]), _n(f["cum_us"]), f["group"], "`" + f["fn"].replace("|", "/").replace("`", "'") + "`"])
    return _table(["#", "calls/req", "own us", "cum us", "group", "function"], rows, "rrrrll")


def wall_table(res, arms):
    rows = []
    ref = "L" if "L" in arms else arms[0]
    for stmt in ("read1", "read5000"):
        for a in arms:
            w, r = res[a]["stmt"][stmt]["wall"], res[ref]["stmt"][stmt]["wall"]
            rows.append([stmt, a, w["n"], _n(w["p50_us"]), _n(w["p95_us"]), _n(w["mean_us"]), _n(w["cpu_us"]), _n(w["p50_us"] / r["p50_us"], 2), _n(w["cpu_us"] / r["cpu_us"], 2)])
    return _table(["statement", "arm", "calls", "p50 us", "p95 us", "mean us", "client cpu us/call", "p50 / %s" % ref, "cpu / %s" % ref], rows, "llrrrrrrr")


def _share(res, arm, stmt, groups):
    p = _prof(res, arm, stmt)
    return 100 * sum(_own(p["groups"][g]) for g in groups) / p["total"]["own_us"]


def render_markdown(res, meta_text=""):
    arms = list(res)
    if "X" not in res or "L" not in res:
        raise SystemExit("report needs arms X and L")
    xl = ["X", "L"]
    px, pl = _prof(res, "X", "read1"), _prof(res, "L", "read1")
    top3 = sorted(((_own(g), n) for n, g in px["groups"].items()), reverse=True)[:3]
    out = ["# Driver profile: where the per-call time of the official Python driver goes (UNTIMED)", "",
           "Read this first. This is a cProfile run, not a timing. **Call counts are exact. cProfile adds a cost to every function call, so every seconds figure (us = microseconds per request under the profiler) is relative:** "
           "compare groups and arms with each other, never with the timed latencies of the study. The unprofiled wall times in section 1 are only a check that the profile ran the same call the study timed.", "",
           "Arms: **X** = " + res["X"]["label"] + "; **L** = " + res["L"]["label"] + (("; " + "; ".join("**%s** = %s" % (a, res[a]["label"]) for a in arms if a not in xl)) if len(arms) > 2 else "") + ". "
           "The statement is the bound one-row SQL read `sql.read1` (`SELECT ckey, pkey, qty FROM Crud WHERE ckey = :c`), the same closure the study times; the second statement is the 5,000-row read `sql.read5000`. "
           "Groups: a Python function belongs to the package of its file; a C function (builtin or method) is added to the group of the Python function that called it (C calls and C time are shown separately from Python calls). "
           "`own us` is time spent in the group's own code plus the C calls it makes (these partition the profiled time); `cum us` is the time of calls that enter the group from outside it.", ""]
    if meta_text.strip():
        out += ["## Run", "", "```", meta_text.rstrip(), "```", ""]
    out += ["Versions (X environment): " + ", ".join("%s %s" % (k, v) for k, v in res["X"]["versions"].items()) + ".", ""]
    d1 = {a: res[a]["stmt"]["read1"]["digest"] for a in arms}
    d5 = {a: res[a]["stmt"]["read5000"]["digest"] for a in arms}
    if len(set(d1.values())) == 1 and len(set(d5.values())) == 1:
        out += ["Answers: every arm returned the same rows (digest %s for one row, %s for 5,000 rows)." % (d1["X"], d5["X"]), ""]
    else:
        out += ["**ANSWERS DIFFER between arms (one row: %s; 5,000 rows: %s): the profiles are not of the same call.**" % (d1, d5), ""]
    out += ["## 1. Sanity check: unprofiled wall time per call (NOT a result)", "",
            "Same calls, no profiler, in the same process right before the profile. Only a check against the timed ratios of the study digest (research/official-driver-protocol-digest-20261108.md): "
            "a large departure would mean the profile did not run what the study measured. This job is untimed: no timed lock, no cool-down gate, one fresh process per arm, one run each.", ""]
    out += wall_table(res, arms) + [""]
    out += ["## 2. One-row read (`sql.read1`): calls and profiled time per request, by package", "",
            "Python calls per request: X %s, L %s (X/L %s); C calls per request: X %s, L %s. Own time of X by group: %s. "
            "Transport stack of X (httpx, httpcore, h11, anyio, sniffio): %s%% of X's own time; arcadedb_driver + attrs + json: %s%%. Profiled wall per request: X %s us, L %s us (inflated by the profiler)." %
            (_n(px["total"]["py_calls"]), _n(pl["total"]["py_calls"]), _n(px["total"]["py_calls"] / pl["total"]["py_calls"], 2), _n(px["total"]["c_calls"]), _n(pl["total"]["c_calls"]),
             ", ".join("%s %s%%" % (n, _n(100 * v / px["total"]["own_us"])) for v, n in top3), _n(_share(res, "X", "read1", TRANSPORT)),
             _n(_share(res, "X", "read1", ("arcadedb_driver", "attrs", "json"))), _n(px["wall_us_per_req"]), _n(pl["wall_us_per_req"])), ""]
    out += arms_table(res, "read1", xl) + [""]
    for a in arms:
        if a not in xl:
            out += ["### Anchor: arm %s against L (the profile of ArcadeData/arcadedb-drivers#108 counted 2,068 Python calls per request for 0.2.0 and 510 for http.client)" % a, ""]
            out += arms_table(res, "read1", [a, "L"]) + [""]
    for key, title in (("top_own", "own time"), ("top_cum", "cumulative time")):
        for a in xl:
            out += ["### Top %d functions by %s, arm %s, one-row read" % (TOP, title, a), ""] + top_table(res, a, "read1", key) + [""]
    out += ["## 3. 5,000-row read (`sql.read5000`): the cost per row", "",
            "Per request first, then the marginal cost of one extra row ((5,000-row request minus one-row request) / 4,999), which removes the fixed per-request cost shown in section 2. Calls: X %s py calls per request (%s per row if divided by 5,000), L %s (%s per row)." %
            (_n(_prof(res, "X", "read5000")["total"]["py_calls"]), _n(_prof(res, "X", "read5000")["total"]["py_calls"] / ROWS5000, 3),
             _n(_prof(res, "L", "read5000")["total"]["py_calls"]), _n(_prof(res, "L", "read5000")["total"]["py_calls"] / ROWS5000, 3)), ""]
    out += arms_table(res, "read5000", xl) + ["", "Marginal cost per extra row:", ""] + row_table(res, xl) + [""]
    out += ["## 4. How to use this", "",
            "Fixed cost per call is section 2 (the groups where X has more calls and more own time than L); cost that grows with the answer is section 3. A group that matters and that the driver owns "
            "(arcadedb_driver, attrs, json, the harness closure) can be changed inside the driver; httpx, httpcore, h11, anyio and sniffio are the transport and change only with another transport helper. "
            "The top-25 lists name the functions. Nothing here is a timing: the timed figures stay those of the study.", ""]
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------------------ self test
def _tiny_a(i):
    return json.loads(json.dumps({"a": i, "b": [1, 2, 3]}))


def _tiny_b(i):
    return {"a": i, "b": [1, 2, 3]}


def selftest(out):
    sl = "/u/lib/python3.14"
    for path, want in (("/v/lib/python3.14/site-packages/httpx/_client.py", "httpx"), ("/v/site-packages/httpcore/_sync/connection.py", "httpcore"),
                       ("/v/site-packages/h11/_connection.py", "h11"), ("/v/site-packages/anyio/_core/x.py", "anyio"), ("/v/site-packages/sniffio/_impl.py", "sniffio"),
                       ("/v/site-packages/attr/_make.py", "attrs"), ("/v/site-packages/attrs/__init__.py", "attrs"), ("/v/site-packages/arcadedb_driver/facade/db.py", "arcadedb_driver"),
                       ("/v/site-packages/idna/core.py", "other"), (sl + "/json/decoder.py", "json"), (sl + "/ssl.py", "ssl"), (sl + "/socket.py", "socket"),
                       (sl + "/http/client.py", "http.client"), (sl + "/base64.py", "other stdlib"), ("<frozen codecs>", "other stdlib"), ("/x/y.py", "other"), ("~", "other"),
                       (os.path.join(HARNESS, "lean_http.py"), G_LEAN), (os.path.join(HARNESS, "routes.py"), G_HARNESS), (SELF, G_HARNESS)):
        got = group_of(path, stdlib=sl)
        assert got == want, (path, got, want)
    res = {}
    for arm, fn in (("X", _tiny_a), ("L", _tiny_b)):
        stmt = {}
        for name, calls, rows in (("read1", 200, 1), ("read5000", 20, ROWS5000)):
            st = measure_stmt(fn, calls, 20)
            st.update({"sql": "tiny", "rows": rows, "digest": "d0"})
            stmt[name] = st
        res[arm] = {"arm": arm, "label": "tiny " + arm, "route": "tiny", "port": 0, "versions": versions(), "stmt": stmt}
    p = res["X"]["stmt"]["read1"]["profile"]
    own = {f["fn"].split("(")[-1].rstrip(")"): f for f in p["top_own"]}
    assert abs(own["_tiny_a"]["calls"] - 1.0) < 1e-9, own["_tiny_a"]
    assert abs(p["groups"][G_HARNESS]["py_calls"] - 1.0) < 1e-9, p["groups"][G_HARNESS]
    assert p["groups"]["json"]["py_calls"] >= 5, p["groups"]["json"]
    assert p["groups"]["json"]["c_calls"] >= 1, p["groups"]["json"]
    for a in res:
        for name in ("read1", "read5000"):
            q = res[a]["stmt"][name]["profile"]
            assert abs(sum(_own(g) for g in q["groups"].values()) - q["total"]["own_us"]) < 1e-6 * max(1.0, q["total"]["own_us"]), (a, name)
            assert abs(sum(g["py_calls"] for g in q["groups"].values()) - q["total"]["py_calls"]) < 1e-9
            assert abs(sum(g["c_calls"] for g in q["groups"].values()) - q["total"]["c_calls"]) < 1e-9
    assert res["L"]["stmt"]["read1"]["profile"]["groups"]["json"]["py_calls"] == 0.0
    md = render_markdown(res, "selftest meta line")
    for need in ("# Driver profile", "## 1. Sanity check", "## 2. One-row read", "## 3. 5,000-row read", "## 4. How to use this", "| group | X py calls", "| **total** |", "Top 25 functions by own time, arm X"):
        assert need in md, need
    assert chr(0x2014) not in md and "ANSWERS DIFFER" not in md
    if out:
        with open(out, "w") as f:
            f.write(md + "\n")
    print(md)
    print("SELFTEST OK")


# ------------------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("arm", choices=sorted(ARM_ROUTE))
    r.add_argument("--port", type=int, required=True)
    r.add_argument("--json", required=True)
    r.add_argument("--calls", type=int, default=3000)
    r.add_argument("--warm", type=int, default=500)
    r.add_argument("--big-calls", type=int, default=200)
    r.add_argument("--big-warm", type=int, default=200)
    p = sub.add_parser("report")
    p.add_argument("--arm", action="append", required=True, metavar="ARM=FILE")
    p.add_argument("--meta")
    p.add_argument("--out", required=True)
    s = sub.add_parser("selftest")
    s.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "run":
        run_arm(a)
    elif a.cmd == "selftest":
        selftest(a.out)
    else:
        res = {}
        for kv in a.arm:
            k, _, path = kv.partition("=")
            with open(path) as f:
                res[k] = json.load(f)
        meta = ""
        if a.meta:
            with open(a.meta) as f:
                meta = f.read()
        md = render_markdown(res, meta)
        with open(a.out, "w") as f:
            f.write(md + "\n")
        print(md)


if __name__ == "__main__":
    main()
