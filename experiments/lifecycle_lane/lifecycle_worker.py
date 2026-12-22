#!/usr/bin/env python3
"""The worker process of the lifecycle lane: it holds one embedded engine and does what the harness sends, one JSON line in and one JSON line out.

The harness kills this process with SIGKILL (lifecycle_kill.py). Everything the harness needs to know about the engine goes through this pipe: the settings read back, the
state, the answers of the probes, the native check, the memory of this process. Nothing in this file is an internal fault point: the kill comes from outside.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import lifecycle_data as data  # noqa: E402
import lifecycle_engines as engines  # noqa: E402


def mem():
    out = {}
    try:
        for ln in open("/proc/self/status"):
            k, _, v = ln.partition(":")
            if k in ("VmRSS", "RssAnon", "RssFile"):
                out[k] = int(v.split()[0]) * 1024
    except OSError:
        pass
    return out


def timed(fn, *a):
    t = time.perf_counter()
    r = fn(*a)
    return r, (time.perf_counter() - t) * 1000.0


def state(eng):
    pairs, bad = [], []
    for r in eng.rows():
        pairs.append([r[0], r[1]])
        if data.check_row(eng.seed, r, eng.vdim):
            bad.append(r[0])
    return {"pairs": pairs, "bad": bad, "ledger": list(eng.ledger())}


def answer(eng, ids):
    """The fixed read of the clean restart: the count, the ledger and the version of every probe id. The answer after the restart must equal the one before."""
    t = time.perf_counter()
    n = sum(1 for _ in eng.rows()) if not hasattr(eng, "count") else eng.count()
    pts = [[i, (lambda r: r[1] if r else None)(eng.point_get(i))] for i in ids]
    return {"count": n, "ledger": list(eng.ledger()), "points": pts, "s": time.perf_counter() - t}


def probe(eng, msg):
    out = {}
    ms, ans = [], []
    for i in msg["ids"]:
        r, t = timed(eng.point_get, i)
        ms.append(t)
        ans.append([i, r[1] if r else None, data.check_row(eng.seed, r, eng.vdim) if r else []])
    out["point"] = {"ms": ms, "answers": ans}
    ms, ans = [], {}
    for c in msg["courts"]:
        r, t = timed(eng.count_by_court, c)
        ms.append(t)
        ans[c] = r
    out["court"] = {"ms": ms, "answers": ans}
    if not eng.has_vector:
        out["vector"] = "does not apply"
    else:
        ms, res = [], []
        for q, f in zip(msg["queries"], msg["filters"]):
            r, t = timed(eng.vector_search, q, msg["k"], f)
            ms.append(t)
            res.append(list(r))
        out["vector"] = {"ms": ms, "results": res}
    return out


def handle(eng, msg):
    cmd = msg["cmd"]
    if cmd == "open":
        t_open = time.time()  # the database's own work starts here (epoch seconds): the engine's library is loaded and its JVM started inside `open`, the interpreter and the harness imports are before
        t = time.perf_counter()
        info = eng.open(create=msg.get("create", False))
        info.update(
            {
                "t_open": t_open,
                "open_s": time.perf_counter() - t,
                "pid": os.getpid(),
                "forms": eng.FORMS,
                "has_vector": eng.has_vector,
                "vector_note": eng.vector_note,
                "double": eng.double,
            }
        )
        return {"ok": True, **info}
    if cmd == "op":
        op = msg["op"]
        payload = eng.prepare(op)
        t = time.perf_counter()
        eng.apply(op, payload)
        return {
            "ok": True,
            "no": op["n"],
            "s": time.perf_counter() - t,
            "t_done": time.time(),
        }  # `t_done`: when the engine answered (epoch seconds), to set against the end time of a killed container
    if cmd == "state":
        return {"ok": True, **state(eng)}
    if cmd == "answer":
        return {"ok": True, **answer(eng, msg["ids"])}
    if cmd == "probe":
        return {"ok": True, **probe(eng, msg)}
    if cmd == "set_ledger":
        eng.set_ledger(msg["a"], msg["b"])
        return {"ok": True}
    if cmd == "integrity":
        return {"ok": True, **eng.integrity()}
    if cmd == "mem":
        return {"ok": True, **mem()}
    if cmd == "close":
        eng.close()
        return {"ok": True, "closed": True}
    return {"ok": False, "error": f"unknown command {cmd}"}


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--path", required=True)
    ap.add_argument("--durability", default=engines.DEFAULT_CLASS, choices=engines.CLASSES)
    ap.add_argument("--seed", type=int, default=data.SEED)
    ap.add_argument("--dim", type=int, default=16)
    a = ap.parse_args(argv)
    eng = engines.engine_class(a.engine)(a.path, a.durability, a.seed, a.dim)
    out = sys.stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        try:
            rep = handle(eng, msg)
        except Exception as e:  # an engine error is a result: the harness gets its text
            rep = {"ok": False, "error": f"{type(e).__name__}: {e}"[:600]}
        out.write(json.dumps(rep) + "\n")
        out.flush()
        if msg["cmd"] == "close":
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
