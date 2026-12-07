# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Time-series lane (l4_tsbs.py): the native TIMESERIES arm (SHARDS 4, COMPACTION_INTERVAL 1 HOURS) and the document arm (UNIQUE (host, ts)) over varied
data, windows, compaction states, reopen, late appends and served queries, against DuckDB."""
import sys, os, random, math
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *

T0S = 1767225600
T0 = T0S * 1000          # ms
HOUR = 3600_000
HOST = "host_42"


def fnum(v):
    if v is None:
        return "\\N"
    if isinstance(v, float):
        if v != v:
            return "NaN"
        if v in (float("inf"), float("-inf")):
            return "Infinity" if v > 0 else "-Infinity"
        return repr(v)
    return str(v)


WEIRD = ["host with space", "h,comma", "h=eq", "\u00e9\u65e5\u672c\u8a9e", "a'b", 'q"uote', "back\\slash", "UPPER", "x" * 256, "host_007", " lead", "trail ", "%percent", "under_score", "a/b", "tab-less"]


def gen_points(kind, hosts, n_inst, seed, path, interval_s=10, t_start_ms=T0):
    """Writes ts(ms) host uu us ui rows. Returns the number of rows."""
    r = np.random.default_rng(seed)
    rows = []
    names = [f"host_{i}" for i in range(hosts)]
    if kind == "hot":
        # one host at 1 ms spacing (250,000 samples in one shard-hour: four sealed blocks of 65,536), the rest at the lane's 10 s
        for i in range(250_000):
            rows.append([t_start_ms + i, names[0], float(r.integers(0, 101)), float(r.integers(0, 101)), float(r.integers(0, 101))])
        for h in names[1:]:
            for i in range(n_inst):
                rows.append([t_start_ms + i * interval_s * 1000, h, float(r.integers(0, 101)), float(r.integers(0, 101)), float(r.integers(0, 101))])
    if kind == "tags":
        names = WEIRD + [f"host_{i}" for i in range(hosts)]
    if kind in ("regular", "ooo", "nulls", "edge", "dups", "skew", "tags"):
        for hi, h in enumerate(names):
            m = n_inst
            if kind == "skew":
                m = n_inst * 8 if hi == 0 else (1 if hi % 3 else max(1, n_inst // 50))
            for i in range(m):
                ts = t_start_ms + i * interval_s * 1000
                rows.append([ts, h, float(r.integers(0, 101)), float(r.integers(0, 101)), float(r.integers(0, 101))])
        if kind == "dups":
            extra = [list(x) for x in rows[:: max(1, len(rows) // 500)]]
            for x in extra:
                x[2] = float(r.integers(0, 101))
            rows += extra
    elif kind == "irregular":
        for h in names:
            t = t_start_ms
            while t < t_start_ms + n_inst * interval_s * 1000:
                t += int(r.integers(1, 40_000))     # ms jitter, not aligned to anything
                rows.append([t, h, round(float(r.random() * 100), 3), round(float(r.random() * 100), 3), float(r.integers(0, 101))])
                if r.random() < 0.02:               # a burst inside one millisecond neighbourhood
                    for _ in range(5):
                        t += 1
                        rows.append([t, h, float(r.integers(0, 101)), 1.0, 1.0])
    elif kind == "hot":
        pass
    else:
        raise ValueError(kind)
    if kind == "nulls":
        for x in rows:
            for j in (2, 3, 4):
                if r.random() < 0.10:
                    x[j] = None
    if kind == "edge":
        # boundary values in the first rows; negative and far-future timestamps; NaN and -0.0 in a field
        extra = [
            [-1, names[0], 5.0, 5.0, 5.0], [0, names[0], 6.0, 6.0, 6.0], [-HOUR, names[0], 7.0, 7.0, 7.0], [-HOUR - 1, names[0], 8.0, 8.0, 8.0],
            [32503680000000, names[0], 9.0, 9.0, 9.0], [(1 << 53) - 1, names[0], 9.5, 9.5, 9.5],
            [T0 + HOUR, names[0], -0.0, 1.0, 1.0], [T0 + HOUR + 1, names[0], 1e15, 1.0, 1.0], [T0 + 30 * HOUR + 7, names[0], -1e15, 1.0, 1.0], [T0 + 2 * HOUR, names[0], 4.9e-324, 1.0, 1.0],
            [T0 + 3 * HOUR - 1, names[-1], 100.0, 1.0, 1.0], [T0 + 3 * HOUR, names[-1], 100.5, 1.0, 1.0],
        ]
        rows += extra
    if kind == "ooo":
        # arrival order: shuffled chunks, one reversed
        chunk = 4096
        parts = [rows[i:i + chunk] for i in range(0, len(rows), chunk)]
        r2 = random.Random(seed)
        r2.shuffle(parts)
        for p in parts[::3]:
            p.reverse()
        rows = [x for p in parts for x in p]
    with open(path, "w") as f:
        for x in rows:
            f.write("\t".join(fnum(v) for v in x) + "\n")
    return len(rows)


def B(ms):
    return f"(CAST(floor(ts / {ms}.0) AS BIGINT) * {ms})"


def q(id, arc, duck, rec=True, ordered=False, tx=False, cmd=False, **kw):
    op = {"op": "sql", "id": id, "text": arc, "rec": rec, "tx": tx, "twin": duck, "ordered": ordered, "cmd": cmd}
    op.update(kw)
    return op


def native_queries(prefix, windows, host=HOST, dups=False, tx=False):
    ops = []
    P = lambda s: f"{prefix}.{s}"
    ops.append(q(P("q_last"), f"SELECT ts, uu FROM Point WHERE host = '{host}' ORDER BY ts DESC LIMIT 1",
                 f"SELECT ts, uu FROM p WHERE host = '{host}' ORDER BY ts DESC LIMIT 1" if not dups else f"SELECT ts, uu FROM p WHERE host = '{host}' ORDER BY ts DESC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("q_last_absent"), "SELECT ts, uu FROM Point WHERE host = 'host_NOPE' ORDER BY ts DESC LIMIT 1", "SELECT ts, uu FROM p WHERE host = 'host_NOPE' ORDER BY ts DESC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("q_first"), f"SELECT ts, uu FROM Point WHERE host = '{host}' ORDER BY ts ASC LIMIT 1", f"SELECT ts, uu FROM p WHERE host = '{host}' ORDER BY ts ASC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("q_last_win"), f"SELECT ts, uu FROM Point WHERE host = '{host}' AND ts BETWEEN {T0} AND {T0 + 86400 * 40 * 1000} ORDER BY ts DESC LIMIT 1",
                 f"SELECT ts, uu FROM p WHERE host = '{host}' AND ts BETWEEN {T0} AND {T0 + 86400 * 40 * 1000} ORDER BY ts DESC LIMIT 1", ordered=True, tx=tx))
    ops.append(q(P("count_all"), "SELECT count(*) AS n FROM Point", "SELECT count(*) AS n FROM p"))
    ops.append(q(P("agg_all"), "SELECT count(*) AS n, min(ts) AS t0, max(ts) AS t1, sum(uu) AS s, avg(uu) AS a, min(uu) AS lo, max(uu) AS hi FROM Point",
                 "SELECT count(*) AS n, min(ts) AS t0, max(ts) AS t1, sum(uu) AS s, avg(uu) AS a, min(uu) AS lo, max(uu) AS hi FROM p"))
    cols = "ts" if dups else "ts, uu"
    for n_ in (1, 2, 7, 1000, 1000000):
        for direction in ("ASC", "DESC"):
            ops.append(q(P(f"topn[{direction},{n_}]"), f"SELECT {cols} FROM Point WHERE host = '{host}' ORDER BY ts {direction} LIMIT {n_}",
                         f"SELECT {cols} FROM p WHERE host = '{host}' ORDER BY ts {direction} LIMIT {n_}", ordered=True, tx=tx))
    for (a, b) in windows[:4]:
        for direction in ("ASC", "DESC"):
            ops.append(q(P(f"topn_win[{direction},{a},{b}]"), f"SELECT {cols} FROM Point WHERE host = '{host}' AND ts >= {a} AND ts < {b} ORDER BY ts {direction} SKIP 3 LIMIT 5",
                         f"SELECT {cols} FROM p WHERE host = '{host}' AND ts >= {a} AND ts < {b} ORDER BY ts {direction} LIMIT 5 OFFSET 3", ordered=True, tx=tx))
    for wi, (a, b) in enumerate(windows):
        w = f"{wi}[{a},{b}]"
        ops.append(q(P(f"q_range.{w}"), f"SELECT ts.timeBucket('1m', ts) AS m, max(uu) AS v FROM Point WHERE host = '{host}' AND ts >= {a} AND ts < {b} GROUP BY m ORDER BY m",
                     f"SELECT {B(60000)} AS m, max(uu) AS v FROM p WHERE host = '{host}' AND ts >= {a} AND ts < {b} GROUP BY m ORDER BY m", ordered=True, tx=tx))
        ops.append(q(P(f"q_global.{w}"), f"SELECT ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h",
                     f"SELECT {B(HOUR)} AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h", ordered=True, tx=tx))
        ops.append(q(P(f"q_groupby.{w}"), f"SELECT host, ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h",
                     f"SELECT host, {B(HOUR)} AS h, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY host, h ORDER BY host, h", ordered=True, tx=tx))
        ops.append(q(P(f"q_high.{w}"), f"SELECT host, ts, uu FROM Point WHERE ts >= {a} AND ts < {b} AND uu > 90.0",
                     f"SELECT host, ts, uu FROM p WHERE ts >= {a} AND ts < {b} AND uu > 90.0"))
        ops.append(q(P(f"q_orderlimit.{w}"), f"SELECT ts.timeBucket('1h', ts) AS h, max(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h DESC LIMIT 5",
                     f"SELECT {B(HOUR)} AS h, max(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY h ORDER BY h DESC LIMIT 5", ordered=True, tx=tx))
        ops.append(q(P(f"agg.{w}"), f"SELECT count(*) AS n, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM Point WHERE ts >= {a} AND ts < {b}",
                     f"SELECT count(*) AS n, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM p WHERE ts >= {a} AND ts < {b}"))
        ops.append(q(P(f"between.{w}"), f"SELECT count(*) AS n, avg(uu) AS a FROM Point WHERE ts BETWEEN {a} AND {b}", f"SELECT count(*) AS n, avg(uu) AS a FROM p WHERE ts BETWEEN {a} AND {b}"))
    if tx:
        for o in ops:
            o['tx'] = True
    return ops


def hot_windows():
    a = T0
    return [(a, a + 250_000), (a + 65_535, a + 65_537), (a + 65_536, a + 131_072), (a + 131_071, a + 131_073), (a + 1, a + 249_999), (a, a + 3 * HOUR), (a + 100_000, a + 100_001), (a - 5, a + 5)]


def std_windows(t_start=T0, hours=12):
    a = t_start
    b12 = a + hours * HOUR
    return [(a, b12), (a, a + HOUR), (a + 1800_000, b12 + 1799_000), (a + 1, b12 - 1), (a - 1, a + 1), (b12, b12), (b12, a), (a - 5 * HOUR, a), (a + 100 * HOUR, a + 110 * HOUR),
            (a - 10 ** 12, a + 10 ** 12), (a + 7 * HOUR + 12345, a + 7 * HOUR + 12346)]


def pred_forms(a, b, host=None):
    """(label, arcadedb where fragment, duckdb where fragment, params) for the same half-open-or-not time window written in the shapes the planner
    has separate code for: operators, BETWEEN, bound parameters, reversed operands, redundant bounds, tag equality before and after the time terms."""
    forms = [
        ("ge_lt", f"ts >= {a} AND ts < {b}", f"ts >= {a} AND ts < {b}", None),
        ("gt_le", f"ts > {a} AND ts <= {b}", f"ts > {a} AND ts <= {b}", None),
        ("between", f"ts BETWEEN {a} AND {b}", f"ts BETWEEN {a} AND {b}", None),
        ("param", "ts >= :a AND ts < :b", f"ts >= {a} AND ts < {b}", {"a": a, "b": b}),
        ("reversed", f"{a} <= ts AND {b} > ts", f"ts >= {a} AND ts < {b}", None),
        ("redundant", f"ts >= {a} AND ts < {b} AND ts >= {a - 1} AND ts < {b + 1}", f"ts >= {a} AND ts < {b}", None),
    ]
    if host:
        forms += [
            ("tag_eq_first", f"host = '{host}' AND ts >= {a} AND ts < {b}", f"host = '{host}' AND ts >= {a} AND ts < {b}", None),
            ("tag_eq_last", f"ts >= {a} AND ts < {b} AND host = '{host}'", f"ts >= {a} AND ts < {b} AND host = '{host}'", None),
            ("tag_in", f"ts >= {a} AND ts < {b} AND host IN ['{host}', 'host_1', 'host_NOPE']", f"ts >= {a} AND ts < {b} AND host IN ('{host}', 'host_1', 'host_NOPE')", None),
            ("tag_or", f"ts >= {a} AND ts < {b} AND (host = '{host}' OR host = 'host_1')", f"ts >= {a} AND ts < {b} AND (host = '{host}' OR host = 'host_1')", None),
            ("tag_ne", f"ts >= {a} AND ts < {b} AND host <> '{host}'", f"ts >= {a} AND ts < {b} AND host <> '{host}'", None),
            ("tag_like", f"ts >= {a} AND ts < {b} AND host LIKE 'host_4%'", f"ts >= {a} AND ts < {b} AND host LIKE 'host_4%'", None),
            ("tag_param", f"ts >= {a} AND ts < {b} AND host = :h", f"ts >= {a} AND ts < {b} AND host = '{host}'", {"h": host}),
        ]
    return forms


def weird_queries(prefix, a=T0, b=T0 + 12 * HOUR):
    ops = []
    for i, h in enumerate(WEIRD):
        esc = h.replace("\\", "\\\\").replace("'", "\\'")
        dq = h.replace("'", "''")
        ops.append(q(f"{prefix}.weird{i}.count", "SELECT count(*) AS n, avg(uu) AS a, max(ts) AS t FROM Point WHERE host = :h", f"SELECT count(*) AS n, avg(uu) AS a, max(ts) AS t FROM p WHERE host = '{dq}'", params={"h": h}))
        ops.append(q(f"{prefix}.weird{i}.bucket", f"SELECT ts.timeBucket('1h', ts) AS t, count(*) AS c, sum(uu) AS s FROM Point WHERE ts >= {a} AND ts < {b} AND host = :h GROUP BY t ORDER BY t",
                     f"SELECT {B(HOUR)} AS t, count(*) AS c, sum(uu) AS s FROM p WHERE ts >= {a} AND ts < {b} AND host = '{dq}' GROUP BY t ORDER BY t", ordered=True, params={"h": h}))
        ops.append(q(f"{prefix}.weird{i}.last", "SELECT ts, uu FROM Point WHERE host = :h ORDER BY ts DESC LIMIT 1", f"SELECT ts, uu FROM p WHERE host = '{dq}' ORDER BY ts DESC LIMIT 1", ordered=True, params={"h": h}))
    ops.append(q(f"{prefix}.hosts", "SELECT host, count(*) AS n FROM Point GROUP BY host ORDER BY host", "SELECT host, count(*) AS n FROM p GROUP BY host ORDER BY host", ordered=True))
    ops.append(q(f"{prefix}.bucket_by_host", f"SELECT host, ts.timeBucket('1h', ts) AS t, avg(uu) AS v FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY host, t ORDER BY host, t",
                 f"SELECT host, {B(HOUR)} AS t, avg(uu) AS v FROM p WHERE ts >= {a} AND ts < {b} GROUP BY host, t ORDER BY host, t", ordered=True))
    return ops


def shape_queries(prefix, windows, intervals=("1m", "7m", "15m", "45m", "1h", "90m", "2h", "1d"), host=HOST, forms_for=(0,)):
    """The pushed-down aggregate (one timeBucket GROUP BY) over every bucket width, with five aggregates at once, plus the predicate shapes."""
    ops = []
    P = lambda s: f"{prefix}.{s}"
    unit = {"s": 1000, "m": 60000, "h": HOUR, "d": 86400000}
    for iv in intervals:
        ms = int(iv[:-1]) * unit[iv[-1]]
        for wi in forms_for:
            a, b = windows[wi]
            ops.append(q(P(f"iv[{iv}].w{wi}"),
                         f"SELECT ts.timeBucket('{iv}', ts) AS t, count(*) AS c, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM Point WHERE ts >= {a} AND ts < {b} GROUP BY t ORDER BY t",
                         f"SELECT {B(ms)} AS t, count(*) AS c, sum(uu) AS s, min(uu) AS lo, max(uu) AS hi, avg(us) AS u FROM p WHERE ts >= {a} AND ts < {b} GROUP BY t ORDER BY t", ordered=True))
    for wi in range(len(windows)):
        a, b = windows[wi]
        for label, aw, dw, params in pred_forms(a, b, host):
            ops.append(q(P(f"pred[{label}].w{wi}"),
                         f"SELECT ts.timeBucket('1h', ts) AS h, count(*) AS c, avg(uu) AS v, max(ui) AS m FROM Point WHERE {aw} GROUP BY h ORDER BY h",
                         f"SELECT {B(HOUR)} AS h, count(*) AS c, avg(uu) AS v, max(ui) AS m FROM p WHERE {dw} GROUP BY h ORDER BY h", ordered=True, **({"params": params} if params else {})))
    return ops


def scenario(kind, hosts, n_inst, seed, tag, primitive=True, windows=None, with_served=True, with_late=True, null_path=False):
    f = f"{W}/ts-{tag}.tsv"
    n = gen_points(kind, hosts, n_inst, seed, f)
    windows = windows or std_windows()
    H0 = "host_0" if kind == "hot" else HOST
    ops = [{"op": "fresh"}]
    ops.append({"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) " + os.environ.get("TS_DDL_TAIL", "SHARDS 4 COMPACTION_INTERVAL 1 HOURS")})
    ops.append({"op": "twin", "text": "CREATE TABLE p (ts BIGINT, host VARCHAR, uu DOUBLE, us DOUBLE, ui DOUBLE)"})
    ops.append({"op": "loadts", "type": "Point", "file": f, "cols": "LSDDD", "chunk": int(os.environ.get("TS_CHUNK", "100000")), "primitive": primitive})
    ops.append({"op": "load_twin", "twin_table": "p", "file": f, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]})
    dups = kind == "dups"
    ops += native_queries("A.mutable", windows, dups=dups, host=H0)
    ops.append({"op": "settle", "type": "Point", "maxs": 150})
    ops += native_queries("B.settled", windows, dups=dups, host=H0)
    ops += native_queries("B.settled.tx", windows[:4], dups=dups, host=H0, tx=True)
    ops += shape_queries("B.settled", windows, host=H0, forms_for=(0, 2, 3), **({"intervals": ("1s", "7s", "10s", "1m", "7m", "1h")} if kind == "hot" else {}))
    if kind == "tags":
        ops += weird_queries("B.settled")
    ops += [{"op": "reopen"}]
    ops += native_queries("C.reopen", windows, dups=dups, host=H0)
    if kind == "tags":
        ops += weird_queries("C.reopen")
    if with_late:
        # late arrivals into already-compacted hours, an exact boundary sample, and future data
        f2 = f"{W}/ts-{tag}-late.tsv"
        rr = random.Random(seed + 9)
        late = []
        for i in range(400):
            late.append([T0 + rr.randrange(0, 12) * HOUR + rr.randrange(0, HOUR), f"host_{rr.randrange(hosts)}", float(rr.randrange(0, 101)), float(rr.randrange(0, 101)), float(rr.randrange(0, 101))])
        late.append([T0 + 5 * HOUR, f"host_0", 99.0, 1.0, 1.0])
        late.append([T0 + 100 * HOUR, f"host_0", 98.0, 1.0, 1.0])
        with open(f2, "w") as fh:
            for x in late:
                fh.write("\t".join(fnum(v) for v in x) + "\n")
        ops.append({"op": "loadts", "type": "Point", "file": f2, "cols": "LSDDD", "chunk": int(os.environ.get("TS_CHUNK", "100000")), "primitive": primitive})
        ops.append({"op": "load_twin", "twin_table": "p", "file": f2, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]})
        ops += native_queries("D.late", windows, dups=True, host=H0)
        ops.append({"op": "settle", "type": "Point", "maxs": 150})
        ops += native_queries("E.late_settled", windows, dups=True, host=H0)
        ops += native_queries("E.late_settled.tx", windows[:4], dups=True, host=H0, tx=True)
        ops += shape_queries("E.late_settled", windows, host=H0, forms_for=(0, 2))
        ops.append({"op": "reopen"})
        ops += native_queries("F.late_reopen", windows, dups=True, host=H0)
    if with_served:
        ops.append({"op": "serve"})
        ops += native_queries("G.served", windows, dups=True, host=H0)
        ops += shape_queries("G.served", windows, host=H0, forms_for=(0,))
        if kind == "tags":
            ops += weird_queries("G.served")
        ops.append({"op": "unserve"})
    return ops


def scenario_lp(kind, hosts, n_inst, seed, tag, precision="s", windows=None):
    """The served arm's path: the type created and the data written over HTTP (line protocol), queried over HTTP, then reopened embedded."""
    f = f"{W}/ts-{tag}.tsv"
    gen_points(kind, hosts, n_inst, seed, f)
    windows = windows or std_windows()
    ops = [{"op": "fresh"}, {"op": "serve"}]
    ops.append({"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS"})
    ops.append({"op": "twin", "text": "CREATE TABLE p (ts BIGINT, host VARCHAR, uu DOUBLE, us DOUBLE, ui DOUBLE)"})
    ops.append({"op": "load_lp", "type": "Point", "file": f, "precision": precision, "batch": 100000})
    ops.append({"op": "load_twin", "twin_table": "p", "file": f, "names": ["ts", "host", "uu", "us", "ui"], "twin_types": ["BIGINT", "VARCHAR", "DOUBLE", "DOUBLE", "DOUBLE"]})
    ops += native_queries("A.lp_mutable", windows)
    ops.append({"op": "unserve"})
    ops.append({"op": "settle", "type": "Point", "maxs": 150})
    ops += native_queries("B.lp_settled_embedded", windows)
    ops += shape_queries("B.lp_settled_embedded", windows, forms_for=(0, 2))
    ops.append({"op": "serve"})
    ops += native_queries("C.lp_settled_served", windows)
    ops += shape_queries("C.lp_settled_served", windows, forms_for=(0,))
    ops.append({"op": "unserve"})
    return ops


def run_lp(kind, hosts, n_inst, seed, builds=("main", "off"), jdks=("25",), precision="s"):
    import duckdb
    tag = f"tslp-{kind}-h{hosts}-n{n_inst}-s{seed}-{precision}"
    ops = scenario_lp(kind, hosts, n_inst, seed, tag, precision)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} java {eng[0]['java'] if eng else None}")
            for r in recs:
                if r.get("op") in ("settle", "load_lp"):
                    print("   ", r)
            duck = duckdb.connect()
            check(ops, recs, duck, f"{tag}-{b}-{j}")


def run_one(kind, hosts, n_inst, seed, builds=("main", "off"), jdks=("25",), primitive=True, apc=None, with_late=True, windows=None):
    import duckdb
    if kind == "hot" and windows is None:
        windows = hot_windows()
    tag = f"ts-{kind}-h{hosts}-n{n_inst}-s{seed}" + ("" if primitive else "-obj") + ("-late" if with_late else "")
    ops = scenario(kind, hosts, n_inst, seed, tag, primitive=primitive, with_late=with_late, windows=windows)
    res = {}
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag, apc=apc)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} java {eng[0]['java'] if eng else None}")
            for r in recs:
                if r.get("op") in ("settle",):
                    print("   settle", r)
            duck = duckdb.connect()
            res[(b, j)] = check(ops, recs, duck, f"{tag}-{b}-{j}")
    return res


if __name__ == "__main__":
    if sys.argv[1] == "lp":
        run_lp(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6].split(","), sys.argv[7].split(","), sys.argv[8] if len(sys.argv) > 8 else "s")
        sys.exit(0)
    kind = sys.argv[1]; hosts = int(sys.argv[2]); n_inst = int(sys.argv[3]); seed = int(sys.argv[4])
    builds = sys.argv[5].split(",") if len(sys.argv) > 5 else ["main", "off"]
    jdks = sys.argv[6].split(",") if len(sys.argv) > 6 else ["25"]
    primitive = (sys.argv[7] != "obj") if len(sys.argv) > 7 else True
    run_one(kind, hosts, n_inst, seed, builds, jdks, primitive)
