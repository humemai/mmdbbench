"""Recovery probe of case 5: what can a user do after a GraphBatch load was killed (kill -9, edge phase) before close()? Rule: README.md.

  recover.py all --out DIR            kill one default-mode writer in the edge phase, then run the recovery steps below on copies / the original
  recover.py step MODE DB             one step in a fresh process (= a restart): measure | check | fix | fixdel | rerun-vertices | rerun-edges
Steps on the killed database (each in a fresh process):
  s0 measure                          reopen only
  s1 CHECK DATABASE                   report only, then measure (must not change anything)
  s2 CHECK DATABASE FIX               then measure
  s3 CHECK DATABASE (fresh process)   did the FIX persist
  branch del:   CHECK DATABASE FIX DELETE ORPHANS, measure, then re-run the whole edge phase (same keys, same endpoints), close, measure
  branch rerun: re-run create_vertices with the same keys (expect a unique-key failure), then re-run the whole edge phase WITHOUT removing anything, close, measure
"""
import json, os, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
P = (60000, 10000, 1000, 30000, 5000)   # NV VB VC EB EC: same defaults as graphbatch.py drive
WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))
CATS = (("ORPHAN RECORD", "ORPHAN RECORD"), ("was not connected from", "not connected from"), ("is not referenced back by", "not referenced back"), ("missing from that vertex's", "missing from OUT/IN list"))


def measure(db):
    out = {}
    out["vertices"] = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
    out["edge_records"] = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    out["distinct_eids"] = db.query("sql", "SELECT count(distinct(eid)) AS c FROM E").to_list()[0]["c"]
    rows = db.query("sql", "SELECT id, outE('E').size() AS od, inE('E').size() AS idg FROM V").to_list()
    out["reach_outE"] = sum(r["od"] for r in rows); out["reach_inE"] = sum(r["idg"] for r in rows)
    out["vertices_with_out"] = sum(1 for r in rows if r["od"]); out["vertices_with_in"] = sum(1 for r in rows if r["idg"])
    try:
        out["reach_out_expand"] = db.query("sql", "SELECT count(*) AS c FROM (SELECT expand(out('E')) FROM V)").to_list()[0]["c"]
    except Exception as e:
        out["reach_out_expand"] = "ERR " + str(e)[:120]
    try:
        out["reach_match"] = db.query("sql", "MATCH {type: V, as: a}-E->{as: b} RETURN count(*) AS c").to_list()[0]["c"]
    except Exception as e:
        out["reach_match"] = "ERR " + str(e)[:120]
    return out


def check(db, suffix):
    row = db.command("sql", "CHECK DATABASE" + suffix).to_list()[0]
    scal = {k: v for k, v in row.items() if isinstance(v, (int, float, bool)) and v not in (0, False)}
    warns = [str(w) for w in (row.get("warnings") or [])]
    cats = {}
    for w in warns:
        c = next((n for p, n in CATS if p in w), "other")
        cats[c] = cats.get(c, 0) + 1
    other = [w[:200] for w in warns if not any(p in w for p, _ in CATS)][:3]
    keys = sorted(k for k in row.keys() if k not in scal and k != "warnings")
    return {"command": "CHECK DATABASE" + suffix, "nonzero": scal, "warnings_returned": len(warns), "warning_categories": cats, "sample": [w[:230] for w in warns[:1]], "other_samples": other, "zero_or_nonscalar_keys": keys}


def step(mode, path):
    from common import ab, np, L
    from graphbatch import endpoints
    NV, VB, VC, EB, EC = P
    out = {"step": mode}
    db = ab.open_database(path)
    if mode == "measure":
        out["after"] = measure(db)
    elif mode in ("check", "fix", "fixdel"):
        out["before"] = measure(db)
        out["check"] = check(db, {"check": "", "fix": " FIX", "fixdel": " FIX DELETE ORPHANS"}[mode])
        out["after"] = measure(db)
    elif mode == "rerun-vertices":
        out["before"] = measure(db)
        gb = db.graph_batch()
        try:
            gb.create_vertices("V", [{"id": i, "nm": "v%d" % i, "val": i / 8.0} for i in range(0, VC)])
            gb.flush()
            out["result"] = "no exception"
        except Exception as e:
            out["result"] = "%s: %s" % (type(e).__name__, str(e)[:240])
        try:
            gb.close()
        except Exception as e:
            out["close"] = "%s: %s" % (type(e).__name__, str(e)[:240])
        out["after"] = measure(db)
    elif mode == "rerun-edges":
        out["before"] = measure(db)
        rids = [None] * NV
        for r in db.query("sql", "SELECT @rid AS r, id FROM V").to_list():
            rids[r["id"]] = str(r["r"])
        nblocks = out["before"]["vertices"] // VB; out["blocks_rerun"] = nblocks   # only the blocks whose vertices exist
        t0 = time.time(); gb = db.graph_batch()
        for b in range(nblocks):
            nvis = (b + 1) * VB
            for e0 in range(b * EB, (b + 1) * EB, EC):
                ids = np.arange(e0, e0 + EC, dtype=np.int64)
                s, d = endpoints(ids, nvis)
                gb.new_edges([rids[x] for x in s.tolist()], "E", [rids[x] for x in d.tolist()], [{"eid": int(i), "w": int(i) / 4.0} for i in ids.tolist()])
                gb.flush()
        gb.close(); out["rerun_s"] = round(time.time() - t0, 1)
        out["after"] = measure(db)
    db.close()
    L("STEP " + json.dumps(out, default=str))


def run(mode, path):
    p = subprocess.run(["taskset", "-c", "0-3", sys.executable, "-u", __file__, "step", mode, path], capture_output=True, text=True, timeout=1800, cwd=HERE)
    lines = [l for l in p.stdout.splitlines() if l.startswith("STEP ")]
    if not lines:
        return {"step": mode, "error": "no STEP line rc=%s: %s %s" % (p.returncode, p.stdout[-400:], p.stderr[-600:])}
    return json.loads(lines[-1][5:])


def allsteps(outdir):
    os.makedirs(outdir, exist_ok=True)
    d = f"{WORK}/recover-{os.getpid()}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    db, ack = d + "/db", d + "/acks"
    open(ack, "w").close()
    with open(d + "/writer.log", "w") as lf:
        pr = subprocess.Popen(["taskset", "-c", "0-3", sys.executable, "-u", f"{HERE}/graphbatch.py", "writer", db, ack, "default", *map(str, P)], stdout=lf, stderr=subprocess.STDOUT, cwd=HERE)
        ne = 0
        while pr.poll() is None:
            ne = sum(1 for l in open(ack) if '"e"' in l)
            if ne >= 14:
                os.kill(pr.pid, signal.SIGKILL); break   # kill -9 of the child this probe spawned, in the edge phase (block 2 of 6)
            time.sleep(0.002)
        pr.wait()
    acks = [json.loads(l) for l in open(ack) if l.strip()]
    res = {"writer_rc": pr.returncode, "acked_v_chunks": sum(1 for a in acks if a["k"] == "v"), "acked_e_chunks": sum(1 for a in acks if a["k"] == "e"), "closed": any(a["k"] == "closed" for a in acks), "plan": dict(zip(("NV", "VB", "VC", "EB", "EC"), P))}
    if pr.returncode != -signal.SIGKILL or res["closed"]:
        res["error"] = "writer was not killed mid-load"; json.dump(res, open(outdir + "/recover.json", "w"), indent=1); print(json.dumps(res)); return
    for br in ("del", "rerun"):
        shutil.copytree(db, f"{d}/db-{br}")
    res["s0_measure"] = run("measure", db)
    res["s1_check_report_only"] = run("check", db)
    res["s2_check_fix"] = run("fix", db)
    res["s3_check_after_fix"] = run("check", db)
    res["del_fix_delete_orphans"] = run("fixdel", f"{d}/db-del")
    res["del_then_rerun_edges"] = run("rerun-edges", f"{d}/db-del")
    res["del_check_after"] = run("check", f"{d}/db-del")
    res["rerun_vertices_same_keys"] = run("rerun-vertices", f"{d}/db-rerun")
    res["rerun_edges_same_keys_no_cleanup"] = run("rerun-edges", f"{d}/db-rerun")
    res["rerun_check_after"] = run("check", f"{d}/db-rerun")
    json.dump(res, open(outdir + "/recover.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str)); print("WORKDIR", d)


if __name__ == "__main__":
    if sys.argv[1] == "all":
        allsteps(sys.argv[sys.argv.index("--out") + 1])
    else:
        step(sys.argv[2], sys.argv[3])
