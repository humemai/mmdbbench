"""The lane's OWN adapters (l1_tpc.ArcadeTPC, l4_tsbs.ArcadeNativeTS and ArcadeTS, from origin/main) driven through the real Python bindings (arcadedb_embedded from origin/main
over the engine jars under test), on DuckDB's dbgen TPC-H SF0.1 staged as parquet the way the lane stages it, and on a synthetic TSBS-shaped corpus; every answer against DuckDB
and, for the OLTP state, against a Python mirror. This covers the layer the Java harness cannot: JPype type conversion, numpy columns, pandas frames, insert_columns, append_samples."""
import os, sys, time, random, math, json
W = "$BUILD_SCRATCH/hunt-validity-docs-ts"
sys.path.insert(0, os.environ.get("LSD_PKG", W + "/pkg"))
sys.path.insert(0, W + "/lane/benchmarks/experiments")
os.environ.setdefault("BENCH_TPC_DATA", W + "/tpch")
os.environ.setdefault("BENCH_TPC_SF", "0.1")
os.environ.setdefault("ARCADEDB_HEAP", "1g")
os.environ.setdefault("BENCH_DOCS_OLTP_WARMUP", "0")
import numpy as np
import duckdb
import arcadedb_embedded as arcadedb

# redirect the lane's hard-coded /tmp databases to the scratch disk (tmpfs is RAM)
_orig_create = arcadedb.create_database
RUN = os.environ.get("LSD_RUN", W + "/run-lane-stack")


def _create(path, *a, **kw):
    os.system(f"rm -rf {RUN}/{os.path.basename(path)}")
    os.makedirs(RUN, exist_ok=True)
    return _orig_create(f"{RUN}/{os.path.basename(path)}", *a, **kw)


arcadedb.create_database = _create
import l1_tpc, l4_tsbs

bad = []


def veq(a, b, rel=1e-9, ab=1e-9):
    if a is None or b is None:
        return (a is None or (isinstance(a, (int, float)) and a == 0 and False)) and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        a, b = float(a), float(b)
        return (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=rel, abs_tol=ab)
    return a == b


def cmp_rows(name, got, exp, ordered, cols_got, cols_exp):
    """got: list of dicts from the bindings; exp: list of tuples from DuckDB; compare by the given column orders."""
    g = [[r.get(c) for c in cols_got] for r in got]
    e = [list(r) for r in exp]
    if len(g) != len(e):
        bad.append((name, f"row count {len(g)} vs oracle {len(e)}"))
        return False
    if not ordered:
        key = lambda r: [(0, 0, "") if v is None else ((1, v, "") if isinstance(v, int) else ((1, float(f"{v:.9g}"), "") if isinstance(v, float) else (2, 0, str(v)))) for v in r]
        g = sorted(g, key=key)
        e = sorted(e, key=key)
    for i, (x, y) in enumerate(zip(g, e)):
        for j, (a, b) in enumerate(zip(x, y)):
            if hasattr(a, "isoformat"):      # datetime from a timeBucket
                import datetime
                a = int((a - datetime.datetime(1970, 1, 1)).total_seconds() * 1000)
            if not veq(a, b):
                bad.append((name, f"row {i} col {cols_got[j]}: bindings {a!r} vs oracle {b!r}"))
                return False
    return True


def docs_part():
    print("== documents: l1_tpc.ArcadeTPC through the bindings, DuckDB SF0.1 parquet, lane loader (insert_columns, parallel, async writers)")
    li = l1_tpc.load_lineitems()
    part = l1_tpc.load_part()
    t = time.time()
    b = l1_tpc.ArcadeTPC()
    b.connect()
    b.build(li, part)
    print(f"   built in {time.time() - t:.0f}s: buckets {b.lineitem_buckets}, writers {b.async_writers}, columnar {getattr(b, 'columnar_insert', None)}, index kinds {b.index_readback()}")
    con = duckdb.connect()
    path = W + "/tpch/sf0.1_lineitem.parquet"
    con.execute(f"CREATE TABLE lineitem AS SELECT l_orderkey, l_partkey, CAST(l_quantity AS DOUBLE) AS l_quantity, CAST(l_extendedprice AS DOUBLE) AS l_extendedprice, "
                f"CAST(l_discount AS DOUBLE) AS l_discount, l_returnflag, l_linestatus, CAST(l_shipdate AS VARCHAR) AS l_shipdate, l_shipmode, CAST(l_tax AS DOUBLE) AS l_tax FROM read_parquet('{path}')")
    con.execute(f"CREATE TABLE part AS SELECT p_partkey, CAST(p_retailprice AS DOUBLE) AS p_retailprice, 100 AS stock FROM read_parquet('{W}/tpch/sf0.1_part.parquet')")
    n = con.execute("SELECT count(*) FROM lineitem").fetchone()[0]
    stored = b.db.query("sql", "SELECT count(*) AS n, sum(l_quantity) AS q, sum(l_extendedprice) AS p, sum(l_discount) AS d, sum(l_tax) AS t FROM LineItem").to_list()[0]
    exp = con.execute("SELECT count(*), sum(l_quantity), sum(l_extendedprice), sum(l_discount), sum(l_tax) FROM lineitem").fetchone()
    print("   stored vs parquet:", stored, exp)
    cmp_rows("load.sums", [stored], [exp], True, ["n", "q", "p", "d", "t"], None)
    # the lane's five analytical statements and its two digests' texts
    duck_texts = {
        "q1": l1_tpc.Q1_ARCADE.replace("LineItem", "lineitem"), "q6": l1_tpc.Q6_ARCADE.replace("LineItem", "lineitem"),
        "top_parts": l1_tpc.ARCADE_OLAP["top_parts"].replace("LineItem", "lineitem"), "ship_mode": l1_tpc.ARCADE_OLAP["ship_mode"].replace("LineItem", "lineitem"),
        "by_month": "SELECT substr(l_shipdate, 1, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, count(*) AS n FROM lineitem GROUP BY m ORDER BY m"}
    for which in l1_tpc.OLAP_QUERIES:
        got = b.olap(which)
        cur = con.execute(duck_texts[which])
        cols = [d[0] for d in cur.description]
        ok = cmp_rows("olap." + which, got, cur.fetchall(), which in ("q1", "top_parts", "ship_mode", "by_month"), cols, cols)
        print(f"   {which}: {len(got)} rows, {'agrees with DuckDB' if ok else 'DIFFERS'}")
    # OLTP as the lane runs it, the same seeded key stream, then the state against a Python mirror
    rng = random.Random(l1_tpc.SEED)
    keys = part["p_partkey"].tolist()
    stock = {int(k): 100 for k in keys}
    orders = {}
    W0 = 0
    N = 1000
    for i in range(N):
        k = int(keys[rng.randrange(len(keys))])
        b.new_order(W0 + i, k)
        orders[W0 + i] = [k, 1, 0]
        stock[k] -= 1
    paid_n = 0
    for _ in range(N):
        o = rng.randrange(W0, W0 + N)
        b.payment(o)
        orders[o][2] = 1
        paid_n += 1
    got_orders = {int(r["okey"]): [int(r["pkey"]), int(r["qty"]), int(r["paid"])] for r in b.oltp_scan()}
    if got_orders != orders:
        bad.append(("oltp.orders", f"{len(got_orders)} orders vs mirror {len(orders)}; first diff " + str(next(((k, got_orders.get(k), orders.get(k)) for k in orders if got_orders.get(k) != orders.get(k)), None))))
    got_stock = {int(r["p_partkey"]): int(r["stock"]) for r in b.stock_scan()}
    exp_stock = {k: v for k, v in stock.items() if v != 100}
    if got_stock != exp_stock:
        bad.append(("oltp.stock", f"{len(got_stock)} touched parts vs mirror {len(exp_stock)}"))
    if int(b.payments_n()) != paid_n:
        bad.append(("oltp.payments", f"{b.payments_n()} vs {paid_n}"))
    crud = {}
    for i in range(N):
        pk = int(keys[rng.randrange(len(keys))])
        b.crud_insert(i, pk)
        crud[i] = [pk, 1]
    for i in range(N):
        r = b.crud_read(i)
        if not (len(r) == 1 and int(r[0]["pkey"]) == crud[i][0] and int(r[0]["qty"]) == 1):
            bad.append(("crud.read", f"{i}: {r}"))
            break
    for i in range(N):
        b.crud_update(i)
        crud[i][1] = 2
    got_crud = {int(r["ckey"]): [int(r["pkey"]), int(r["qty"])] for r in b.crud_scan()}
    if got_crud != crud:
        bad.append(("crud.after_update", f"{len(got_crud)} rows vs mirror {len(crud)}"))
    for i in range(0, N, 2):
        b.crud_delete(i)
        del crud[i]
    got_crud = {int(r["ckey"]): [int(r["pkey"]), int(r["qty"])] for r in b.crud_scan()}
    if got_crud != crud:
        bad.append(("crud.after_delete", f"{len(got_crud)} rows vs mirror {len(crud)}"))
    print(f"   OLTP: {N} new-orders, {N} payments, {N} crud inserts/reads/updates, {N // 2} deletes: state {'matches the mirror' if not [x for x in bad if x[0].startswith(('oltp', 'crud'))] else 'DIFFERS'}")
    b.close()


def ts_part(kind):
    cls = {"native": l4_tsbs.ArcadeNativeTS, "doc": l4_tsbs.ArcadeTS}[kind]
    print(f"== time series: l4_tsbs.{cls.__name__} through the bindings, TSBS-shaped corpus, lane ingest path")
    hosts, n_inst = 100, 1080
    rnd = np.random.default_rng(7)
    lp = W + "/tsbs-synth.lp"
    if not os.path.exists(lp):
        with open(lp, "w") as f:
            for i in range(n_inst):
                ts_ns = (l4_tsbs.T0 + i * 10) * 1_000_000_000
                for h in range(hosts):
                    f.write(f"cpu,hostname=host_{h},region=us usage_user={int(rnd.integers(0, 101))}i,usage_system={int(rnd.integers(0, 101))}i,usage_idle={int(rnd.integers(0, 101))}i {ts_ns}\n")
    pts = l4_tsbs.parse_lp(lp)
    print(f"   {len(pts)} points parsed")
    a = cls()
    a.connect()
    t = time.time()
    a.ingest(pts)
    if hasattr(a, "settle"):
        a.settle()
    print(f"   ingested in {time.time() - t:.0f}s")
    con = duckdb.connect()
    con.execute("CREATE TABLE p (host VARCHAR, ts BIGINT, uu DOUBLE, us DOUBLE, ui DOUBLE)")
    con.executemany("INSERT INTO p VALUES (?,?,?,?,?)", pts)
    T0, HOST, HIGH = l4_tsbs.T0, l4_tsbs.HOST, l4_tsbs.HIGH
    scale = 1000 if kind == "native" else 1
    exp = {
        "q_last": ("SELECT ts, uu FROM p WHERE host='%s' ORDER BY ts DESC LIMIT 1" % HOST, True, ["ts", "uu"]),
        "q_range": ("SELECT (ts - ts %% 60) AS m, max(uu) AS v FROM p WHERE host='%s' AND ts >= %d AND ts < %d GROUP BY m ORDER BY m" % (HOST, T0, T0 + 3600), True, ["m", "v"]),
        "q_global": ("SELECT (ts - ts %% 3600) AS h, avg(uu) AS v FROM p WHERE ts >= %d AND ts < %d GROUP BY h ORDER BY h" % (T0, T0 + 43200), True, ["h", "v"]),
        "q_groupby": ("SELECT host, (ts - ts %% 3600) AS h, avg(uu) AS v FROM p WHERE ts >= %d AND ts < %d GROUP BY host, h ORDER BY host, h" % (T0, T0 + 43200), True, ["host", "h", "v"]),
        "q_high": ("SELECT host, ts, uu FROM p WHERE ts >= %d AND ts < %d AND uu > %s" % (T0, T0 + 43200, HIGH), False, ["host", "ts", "uu"]),
        "q_orderlimit": ("SELECT (ts - ts %% 3600) AS h, max(uu) AS v FROM p WHERE ts >= %d AND ts < %d GROUP BY h ORDER BY h DESC LIMIT %d" % (T0, T0 + 43200, l4_tsbs.ORDERLIMIT_N), True, ["h", "v"]),
    }
    for qn, (sql, ordered, cols) in exp.items():
        got = getattr(a, qn)()
        rows = con.execute(sql).fetchall()
        # the bindings return the lane's own shapes: ms (native) or seconds (doc) bucket keys, datetimes for a native bucket; scale the oracle to the arm's unit
        rows = [[(v * scale if c in ("ts", "m", "h") else v) for v, c in zip(r, cols)] for r in rows]
        # keys the arm returns: native timeBucket aliases are m/h/ts; doc arm ts is seconds
        ok = cmp_rows(f"{kind}.{qn}", got, rows, ordered, cols, cols)
        print(f"   {qn}: {len(got)} rows, {'agrees with DuckDB' if ok else 'DIFFERS'}")
    a.close()


if __name__ == "__main__":
    what = sys.argv[1:] or ["docs", "native", "doc"]
    if "docs" in what:
        docs_part()
    for k in ("native", "doc"):
        if k in what:
            ts_part(k)
    print("DIFFERENCES:" if bad else "no differences", file=sys.stdout)
    for x in bad:
        print("  ", x)
    sys.stdout.flush()
    os._exit(0)
