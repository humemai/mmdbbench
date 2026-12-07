"""Restart after a kill (Runtime.halt: no close, no shutdown hooks): committed data must all be there, an open transaction must be gone, and every answer must
still match DuckDB. Documents (the lane's LineItem and the OLTP types) and the native time-series type (mutable tail and sealed blocks)."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
import docs_scn, docs_oltp, ts_scn
from docs_scn import q


def crash_docs(n, seed, flavor="tpch", async_load=True):
    tag = f"crash-docs-{flavor}-{n}-s{seed}"
    full = docs_scn.scenario(n, seed, flavor, tag, with_served=False)
    # keep the load, the index, the mutations and one query set, then kill
    cut = next(i for i, o in enumerate(full) if o.get("id") == "C.afterdml.q1[1998-09-02]")
    part1 = [o for o in full[:cut] if not (o["op"] == "sql" and o["id"].startswith(("A.noidx.tx", "B.idxship.tx")))]
    p1 = part1 + [{"op": "halt"}]
    part2 = [{"op": "open"}] + docs_scn.queries("R.recovered", full=True) + docs_scn.point_lookups("R.recovered", [1, 2, 3, n // 8 + 1, 424242])
    return tag, p1, part2


def crash_oltp(nparts, kmode, ncrud, norders, seed):
    tag = f"crash-oltp-{kmode}-{nparts}-s{seed}"
    full = docs_oltp.scenario(nparts, kmode, ncrud, norders, seed, tag, served=False)
    cut = next(i for i, o in enumerate(full) if o.get("id", "").startswith("6.dup") and o["op"] == "sql")
    p1 = full[:cut]
    # a transaction left open at the kill: its effects must vanish
    p1 += [{"op": "begin", "twin": "BEGIN"},
           docs_oltp.sq("X.open_ins", "INSERT INTO Crud SET ckey=:c, pkey=1, qty=9, price=1.0", "INSERT INTO crud VALUES (888000888, 1, 9, 1.0)", params={"c": 888000888}),
           docs_oltp.sq("X.open_upd", "UPDATE Crud SET qty = 55", "UPDATE crud SET qty = 55"),
           {"op": "halt"}]
    part2 = [{"op": "open"}, {"op": "twin", "text": "ROLLBACK"}] + docs_oltp.state_checks("R.recovered")
    part2.append(docs_oltp.sq("R.open_row", "SELECT count(*) AS n FROM Crud WHERE ckey=:c", "SELECT count(*) AS n FROM crud WHERE ckey=888000888", rec=True, params={"c": 888000888}))
    return tag, p1, part2


def crash_ts(kind, hosts, n_inst, seed, settle_first):
    tag = f"crash-ts-{kind}-h{hosts}-n{n_inst}-s{seed}-{'sealed' if settle_first else 'mutable'}"
    f = f"{W}/ts-{tag}.tsv"
    ts_scn.gen_points(kind, hosts, n_inst, seed, f)
    wins = ts_scn.std_windows()
    p1 = [{"op": "fresh"},
          {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS"},
          {"op": "twin", "text": "CREATE TABLE p (ts BIGINT, host VARCHAR, uu DOUBLE, us DOUBLE, ui DOUBLE)"},
          {"op": "loadts", "type": "Point", "file": f, "cols": "LSDDD", "chunk": 100000, "primitive": True},
          {"op": "load_twin", "twin_table": "p", "file": f, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]}]
    if settle_first:
        p1.append({"op": "settle", "type": "Point", "maxs": 150})
        # then more samples (late and future), so the kill finds sealed blocks AND a fresh mutable tail
        f2 = f"{W}/ts-{tag}-more.tsv"
        rr = random.Random(seed + 3)
        with open(f2, "w") as fh:
            for i in range(3000):
                fh.write("\t".join(ts_scn.fnum(v) for v in [ts_scn.T0 + rr.randrange(0, 14) * ts_scn.HOUR + rr.randrange(0, ts_scn.HOUR), f"host_{rr.randrange(hosts)}", float(rr.randrange(0, 101)), float(rr.randrange(0, 101)), float(rr.randrange(0, 101))]) + "\n")
        p1.append({"op": "loadts", "type": "Point", "file": f2, "cols": "LSDDD", "chunk": 100000, "primitive": True})
        p1.append({"op": "load_twin", "twin_table": "p", "file": f2, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]})
    p1.append({"op": "halt"})
    part2 = [{"op": "open"}] + ts_scn.native_queries("R.recovered", wins, dups=True) + ts_scn.shape_queries("R.recovered", wins, forms_for=(0, 2))
    part2.append({"op": "settle", "type": "Point", "maxs": 150})
    part2 += ts_scn.native_queries("S.recovered_settled", wins, dups=True)
    return tag, p1, part2


def run(which, builds, jdks, *args):
    import duckdb
    tag, p1, part2 = {"docs": crash_docs, "oltp": crash_oltp, "ts": crash_ts}[which](*args)
    ops = p1 + part2
    for b in builds:
        for j in jdks:
            recs, el = run_java_parts(b, j, [p1, part2], tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engines {[(e['version'], e['build'][:10]) for e in eng]} halted={any(r.get('op') == 'halt' for r in recs)}")
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    which = sys.argv[1]
    builds = sys.argv[2].split(","); jdks = sys.argv[3].split(",")
    a = sys.argv[4:]
    if which == "docs":
        run("docs", builds, jdks, int(a[0]), int(a[1]), a[2])
    elif which == "oltp":
        run("oltp", builds, jdks, int(a[0]), a[1], int(a[2]), int(a[3]), int(a[4]))
    else:
        run("ts", builds, jdks, a[0], int(a[1]), int(a[2]), int(a[3]), a[4] == "sealed")
