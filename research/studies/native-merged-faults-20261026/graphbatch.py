"""Case 5: kill -9 mid GraphBatch load (vertices + edges, graph_batch() default commit_every=1000), reopen, verify. Rule: README.md.

  graphbatch.py drive --unit U --mode default|wal --kills K --out F [--nv 60000 --vb 10000 --vc 1000 --eb 30000 --ec 5000]
  graphbatch.py writer DB ACK MODE NV VB VC EB EC
  graphbatch.py verify DB ACK MODE NV VB VC EB EC          (prints VERIFY {json})
  graphbatch.py control --out F                            (negative control of the verifier)
Load: per block of VB vertices (create_vertices, VC rows per call, ack "v"), EB edges among the vertices that exist (new_edges + flush per EC edges, ack "e"); then close() (ack "closed").
"""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
STRICT = ("corruptedRecords", "undecodableRecords", "constraintViolatingRecords", "corruptedIndexes", "corruptedTimeSeries", "invalidLinks", "totalErrors",
          "danglingPlaceholderPointers", "crossLinkedChunks", "orphanedChunks", "duplicateLightEdges", "distinctMissingReferences", "topMissingReferences")
# amendment 1 (smoke): the deferred-adjacency state of an unfinished batch (edge records no vertex lists yet) shows up as these counters AND as warnings "edge #x is an ORPHAN RECORD"
# amendment 1b: the same state is worded four ways: ORPHAN RECORD, "was not connected from the incoming/outgoing vertex", "is not referenced back by", "missing from that vertex's OUT/IN list"
ADJ_WARN = ("ORPHAN RECORD", "was not connected from", "is not referenced back by", "missing from that vertex's")
ADJ = ("edgesMissingOutReference", "edgesMissingInReference", "unreachableEdgeRecords", "missingReferenceBack", "totalWarnings")


def endpoints(eids, nvis):
    import numpy as np
    s = (eids * 2654435761 + 12345) % nvis
    d = (eids * 40503 + 77) % nvis
    return s, np.where(d == s, (d + 1) % nvis, d)


def writer(db_path, ack, mode, NV, VB, VC, EB, EC):
    from common import ab, np, L
    import faulthandler, signal as sg
    faulthandler.register(sg.SIGUSR1, all_threads=True)
    db = ab.create_database(db_path)
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.nm STRING", "CREATE PROPERTY V.val DOUBLE", "CREATE INDEX ON V (id) UNIQUE",
              "CREATE EDGE TYPE E", "CREATE PROPERTY E.eid INTEGER", "CREATE PROPERTY E.w DOUBLE"):
        db.command("sql", s)
    fd = os.open(ack, os.O_WRONLY | os.O_APPEND | os.O_CREAT)

    def ackw(kind, i):
        os.write(fd, (json.dumps({"k": kind, "i": i}) + "\n").encode()); os.fsync(fd); L("ACK", kind, i)

    gb = db.graph_batch() if mode == "default" else db.graph_batch(use_wal=True)
    L("READY", mode, "chunk", gb._vertex_chunk)
    rids = [None] * NV
    for b in range(NV // VB):
        for c in range(VB // VC):
            k = b * (VB // VC) + c
            rids[k * VC:(k + 1) * VC] = gb.create_vertices("V", [{"id": i, "nm": "v%d" % i, "val": i / 8.0} for i in range(k * VC, (k + 1) * VC)])
            ackw("v", k)
        nvis = (b + 1) * VB
        for e0 in range(b * EB, (b + 1) * EB, EC):
            ids = np.arange(e0, e0 + EC, dtype=np.int64)
            s, d = endpoints(ids, nvis)
            gb.new_edges([rids[x] for x in s.tolist()], "E", [rids[x] for x in d.tolist()], [{"eid": int(i), "w": int(i) / 4.0} for i in ids.tolist()])
            gb.flush()
            ackw("e", e0 // EC)
    gb.close(); ackw("closed", 0)
    db.close(); L("FINISHED")


def check_graph(db):
    row = db.command("sql", "CHECK DATABASE").to_list()[0]
    flags = [k for k in STRICT if row.get(k)]
    warns = [str(w) for w in (row.get("warnings") or [])]
    isadj = lambda w: any(p in w for p in ADJ_WARN)
    if any(not isadj(w) for w in warns): flags.append("warnings-other")   # any warning that is not about an edge record missing from a vertex list
    adj = {k: row.get(k) for k in ADJ}; adj["adjacency_warnings"] = sum(1 for w in warns if isadj(w))
    return flags, adj


def verify(db_path, ack, mode, NV, VB, VC, EB, EC):
    from common import ab, np, scalar, L
    from collections import Counter
    out = {}
    try:
        t0 = time.time(); db = ab.open_database(db_path); out["reopen_s"] = round(time.time() - t0, 2)
        try:
            has = scalar(db, "SELECT count(*) AS c FROM schema:types WHERE name = 'E'") == 1
        except Exception:
            has = False
        if not has:   # killed before the schema was committed: nothing was acked
            out.update(no_schema=True, ok=True, count=0, acked_v=0, acked_e=0, closed=False); db.close(); L("VERIFY " + json.dumps(out)); return
        flags, adj = check_graph(db)
        acks = [json.loads(l) for l in open(ack) if l.strip()]
        av = sorted({a["i"] for a in acks if a["k"] == "v"}); ae = sorted({a["i"] for a in acks if a["k"] == "e"}); closed = any(a["k"] == "closed" for a in acks)
        V = db.query("sql", "SELECT @rid AS r, id, nm, val FROM V").to_list()
        idmap = {str(r["r"]): r["id"] for r in V}
        if os.environ.get("GB_VERIFY_HIDE_VID"):   # test hook of the negative control only: hide one vertex from the verifier (SQL DELETE ... UNSAFE cascades to its edges, so a dangling edge cannot be injected through SQL)
            idmap = {k: v for k, v in idmap.items() if v != int(os.environ["GB_VERIFY_HIDE_VID"])}
        ids = np.array(sorted(r["id"] if r["id"] is not None else -1 for r in V), dtype=np.int64); m = len(ids)
        dup_v = int(m - len(np.unique(ids)))
        torn_v = sum(1 for r in V if r["id"] is None or r["nm"] != "v%d" % r["id"] or r["val"] != r["id"] / 8.0)
        contiguous = bool(m == 0 or (ids[0] == 0 and ids[-1] == m - 1 and dup_v == 0))
        lost_v = sum(1 for k in av if int(np.count_nonzero((ids >= k * VC) & (ids < (k + 1) * VC))) != VC)
        partial_v = int(m % VC) if m != NV else 0
        idx_count = scalar(db, "SELECT count(*) AS c FROM V WHERE id >= 0 AND id < ?", NV + 1)
        E = db.query("sql", "SELECT @out AS o, @in AS i, eid, w FROM E").to_list()
        eids = np.array([r["eid"] if r["eid"] is not None else -1 for r in E], dtype=np.int64)
        dup_e = int(len(eids) - len(np.unique(eids)))
        dangling = sum(1 for r in E if str(r["o"]) not in idmap or str(r["i"]) not in idmap)
        s, d = endpoints(np.maximum(eids, 0), ((np.maximum(eids, 0) // EB) + 1) * VB)
        torn_e = sum(1 for r, sx, dx in zip(E, s.tolist(), d.tolist()) if r["eid"] is None or idmap.get(str(r["o"])) != sx or idmap.get(str(r["i"])) != dx or r["w"] != r["eid"] / 4.0)
        lost_e = sum(1 for k in ae if int(np.count_nonzero((eids >= k * EC) & (eids < (k + 1) * EC))) != EC)
        trav_err, phantom, exact = None, 0, True
        try:
            rows = db.query("sql", "SELECT id, outE('E').size() AS od, inE('E').size() AS idg FROM V").to_list()
            od = {r["id"]: r["od"] for r in rows}; ig = {r["id"]: r["idg"] for r in rows}
            if sum(od.values()) > len(E) or sum(ig.values()) > len(E): phantom = 1
            if closed:
                co = Counter(idmap.get(str(r["o"])) for r in E); ci = Counter(idmap.get(str(r["i"])) for r in E)
                exact = all(od.get(v, 0) == co.get(v, 0) and ig.get(v, 0) == ci.get(v, 0) for v in od)
            out.update(listed_out=sum(od.values()), listed_in=sum(ig.values()))
        except Exception as e:
            trav_err = f"{type(e).__name__}: {str(e)[:200]}"
        with db.transaction():
            db.command("sql", "INSERT INTO V SET id = ?, nm = 'x', val = 0.0", 2_000_000_000)
        db.close()
        adj_bad = bool(closed and any(adj.values()))
        out.update(check_flags=flags, adjacency=adj, count=m, edges=len(E), acked_v=len(av), acked_e=len(ae), closed=closed, complete=closed, lost_v=lost_v, lost_e=lost_e, partial_v=partial_v,
                   contiguous=contiguous, dup_v=dup_v, dup_e=dup_e, torn_v=torn_v, torn_e=torn_e, dangling=dangling, index_matches_scan=bool(idx_count == m), trav_error=trav_err, phantom=phantom,
                   lists_exact_when_closed=bool(exact), adjacency_bad_when_closed=adj_bad, edges_beyond_acks=len(E) - EC * len(ae), writable_after_recovery=True)
        out["ok"] = bool(not flags and not lost_v and not lost_e and not partial_v and contiguous and not torn_v and not torn_e and not dup_e and not dangling and out["index_matches_scan"]
                         and trav_err is None and not phantom and exact and not adj_bad)
    except BaseException as e:
        out.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
    L("VERIFY " + json.dumps(out, default=str))


def control(out):
    from common import ab
    work = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))
    P = (6000, 3000, 1000, 3000, 1000)
    muts = {"clean": None, "vertex-delete": "DELETE FROM V WHERE id = 17 UNSAFE", "dangling-edge": None, "lost-edge": "DELETE FROM E WHERE eid = 5", "torn-edge": "UPDATE E SET w = -1.0 WHERE eid = 9",
            "torn-vertex": "UPDATE V SET nm = 'zzz' WHERE id = 77", "half-a-chunk": "DELETE FROM V WHERE id >= 4500 AND id < 4600 UNSAFE"}
    want = {"clean": {}, "vertex-delete": {"lost_v": 1}, "dangling-edge": {"dangling": 1}, "lost-edge": {"lost_e": 1}, "torn-edge": {"torn_e": 1}, "torn-vertex": {"torn_v": 1}, "half-a-chunk": {"partial_v": 1}}
    res = {}
    for name, sql in muts.items():
        d = f"{work}/control5-{os.getpid()}-{name}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        w = subprocess.run([sys.executable, "-u", f"{HERE}/graphbatch.py", "writer", d + "/db", d + "/acks", "default", *map(str, P)], capture_output=True, text=True, timeout=300)
        if sql:
            db = ab.open_database(d + "/db")
            with db.transaction():
                db.command("sql", sql)
            db.close()
        env = dict(os.environ, GB_VERIFY_HIDE_VID="17") if name == "dangling-edge" else os.environ
        v = subprocess.run([sys.executable, "-u", f"{HERE}/graphbatch.py", "verify", d + "/db", d + "/acks", "default", *map(str, P)], capture_output=True, text=True, timeout=300, env=env)
        lines = [l for l in v.stdout.splitlines() if l.startswith("VERIFY ")]
        r = json.loads(lines[-1][7:]) if lines else {"ok": None, "error": "no VERIFY: " + v.stderr[-300:] + w.stdout[-300:]}
        seen = all((r.get(k) or 0) >= n for k, n in want[name].items()) and (bool(r.get("ok")) is (name == "clean"))
        res[name] = {"detected" if name != "clean" else "accepted": bool(seen), "counters": {k: r.get(k) for k in ("ok", "lost_v", "lost_e", "partial_v", "torn_v", "torn_e", "dangling", "contiguous", "count", "edges", "error")}}
        shutil.rmtree(d, ignore_errors=True)
    ok = all(v.get("detected", v.get("accepted")) for v in res.values())
    from harness import write_json
    write_json(out, {"case": "control5", "unit": "control5", "path": "native", "status": "PASS" if ok else "FAIL", "void": [], "mutations": res})
    print("UNIT " + json.dumps({"unit": "control5", "status": "PASS" if ok else "FAIL", "mutations": res}), flush=True)


def drive(a):
    from harness import kill_runs, total, write_json
    wargs = [a.mode, a.nv, a.vb, a.vc, a.eb, a.ec]
    runs, window = kill_runs(os.path.abspath(__file__), a.unit, wargs, a.kills)
    n = len(runs); mid = sum(1 for r in runs if r["mid_load"])
    edge_kills = sum(1 for r in runs if r["mid_load"] and r.get("acked_e", 0) > 0 and not r.get("closed"))
    void = []
    if mid < 0.9 * n: void.append(f"only {mid}/{n} runs killed mid-load")
    if edge_kills < min(3, n): void.append(f"only {edge_kills} kill(s) landed in the edge phase")
    s = {k: total(runs, k) for k in ("lost_v", "lost_e", "partial_v", "torn_v", "torn_e", "dup_e", "dup_v", "dangling", "phantom")}
    s["dup"] = s.pop("dup_e") + s.pop("dup_v")
    unclosed = [max(int(x or 0) for x in (r.get("adjacency") or {}).values() if x is not None) for r in runs if r.get("adjacency") and not r.get("closed")]
    s.update(runs=n, runs_ok=sum(1 for r in runs if r.get("ok")), mid_load=mid, edge_phase_kills=edge_kills, acked_v=total(runs, "acked_v"), acked_e=total(runs, "acked_e"),
             check_flags=sorted({f for r in runs for f in r.get("check_flags", [])}), reopen_failed=sum(1 for r in runs if "error" in r), trav_errors=sum(1 for r in runs if r.get("trav_error")),
             adjacency_max_unclosed=max(unclosed) if unclosed else 0, closed_runs=sum(1 for r in runs if r.get("closed")), edges_beyond_acks=total(runs, "edges_beyond_acks"))
    orph = [int((r.get("adjacency") or {}).get("adjacency_warnings") or 0) for r in runs if not r.get("closed")]
    eng = [f"killed mid-load, the batch leaves edge records that a vertex list does not hold (CHECK DATABASE adjacency warnings: ORPHAN RECORD, not connected, not referenced back): {sum(orph)} in {sum(1 for x in orph if x)} of {len(orph)} unfinished runs, up to {max(orph) if orph else 0} in one; by design the head pointers and incoming edges connect at close(); acked edge chunks are present as records but unreachable by traversal until then"] if any(orph) else []
    status = "VOID" if void else ("PASS" if s["runs_ok"] == n else "FAIL")
    write_json(a.out, {"case": "graphbatch", "engine_findings": eng, "unit": a.unit, "path": "native", "mode": a.mode, "status": status, "void": void, "kill_window_s": round(window, 3), "summary": s,
                       "failures": [r for r in runs if not r.get("ok")][:3]})
    print("UNIT " + json.dumps({"unit": a.unit, "status": status, "void": void, **s}), flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "writer": writer(sys.argv[2], sys.argv[3], sys.argv[4], *map(int, sys.argv[5:10]))
    elif cmd == "verify": verify(sys.argv[2], sys.argv[3], sys.argv[4], *map(int, sys.argv[5:10]))
    elif cmd == "control": control(sys.argv[sys.argv.index("--out") + 1])
    else:
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument("cmd")
        for k in ("unit", "mode", "out"): ap.add_argument("--" + k, required=True)
        ap.add_argument("--kills", type=int, required=True)
        for k, v in (("nv", 60000), ("vb", 10000), ("vc", 1000), ("eb", 30000), ("ec", 5000)): ap.add_argument("--" + k, type=int, default=v)
        drive(ap.parse_args())
