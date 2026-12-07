"""REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
gen.py SEED NROWS NAN OUTDIR  ->  OUTDIR/data.tsv (rows + #reopen/#compact events), OUTDIR/queries.jsonl

ArcadeDB TIMESERIES type M (3 shards), M1 (1 shard), and a DOCUMENT type D (index on ts, and on host+ts) get the SAME rows;
DuckDB gets them as table M(tsms BIGINT epoch ms, host, region, v, w, n). Rows are shuffled into 10 batches (out of order, duplicates,
boundary instants, gaps), with a close+reopen after batch 3 and COMPACT TIMESERIES TYPE after batch 6.
Values are dyadic (v: multiples of 0.25, w: multiples of 0.5, n: integers) so every sum is exact and order-independent.
NaN mode: v/w get NaN rows too; ArcadeDB's documented policy is NaN = ABSENT (TimeSeriesNaN), so DuckDB and D get NULL there.

FUNCTION -> DuckDB MAPPING (anything not listed has no defined DuckDB equivalent and is skipped):
  ts.timeBucket('W', ts)         ->  floor(tsms / W_ms) * W_ms           (epoch-aligned grid, floor also for negative ms)
  ts.first(v, ts), ts.last(v, ts)->  value(s) of non-NULL v at min/max tsms; ties at that instant leave the value undefined, so the
                                     oracle is the SET of values at that instant (ArcadeDB's answer must be a member)
  ts.delta(v, ts)                ->  last - first as above over non-NULL v: 0.0 for one sample, NULL for none (source: SQLFunctionDelta)
  ts.rate(v, ts)                 ->  (last - first) / ((maxts - mints) / 1000.0), NULL for <2 samples or maxts = mints (SQLFunctionRate, no reset flag)
  ts.percentile(v, p)            ->  quantile_cont(v, p)                 (source says: exact sort + linear interpolation between ranks)
  count/sum/avg/min/max, GROUP BY, ORDER BY ts [DESC] LIMIT, IN, IS NULL, BETWEEN, OR  -> the same SQL
  SKIPPED: ts.interpolate / ts.lag / ts.lead / ts.movingAvg / ts.rank / ts.rowNumber / ts.correlate (list or window results with
  undefined order among equal timestamps), promql, RETENTION and DOWNSAMPLING (depend on the wall clock, no DuckDB equivalent).
"""
import json, random, sys, os
seed, nrows, nan, outd = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3] == "nan", sys.argv[4]
rng = random.Random(seed); os.makedirs(outd, exist_ok=True)
T0 = 1767225600000  # 2026-01-01T00:00:00Z
SPAN = 3 * 86400000
HOSTS = ["h0", "h1", "h2", "h3", "h4", "h5"]; REGS = ["r0", "r1", "r2"] + ([None] if len(sys.argv) > 5 and sys.argv[5] == "nulltag" else [])   # arg 5 "nulltag": region may be NULL (TS stores it as an empty string)
GRID = [1000, 60000, 300000, 3600000, 86400000]
def rts():
    x = rng.random()
    if x < .40: t = T0 + rng.randrange(SPAN)
    elif x < .65: t = T0 + rng.randrange(SPAN // rng.choice(GRID)) * rng.choice(GRID) + rng.choice([-1, 0, 0, 0, 1])
    elif x < .80: t = T0 + rng.randrange(SPAN) // 1000 * 1000 + rng.randrange(0, 1000, 37)   # bursts within a second
    elif x < .90: t = T0 + rng.randrange(SPAN // 1000) * 1000 + rng.choice([1, 999])
    elif x < .94: t = rng.choice([0, 1, 999, -1, -1000, -86399999, -3600000, 4102444800000, 4102444800001])
    else: t = T0 + rng.randrange(SPAN)
    return t
def val(kind):
    if kind == "v":
        if rng.random() < .10: return None
        if nan and rng.random() < .06: return "NaN"
        return rng.randrange(-4096, 4097) * 0.25
    if kind == "w":
        if nan and rng.random() < .04: return "NaN"
        return rng.randrange(-2**21, 2**21) * 0.5
    if rng.random() < .08: return None
    return rng.choice([rng.randrange(-10**6, 10**6), rng.randrange(-2**40, 2**40)])
rows = []
for i in range(nrows):
    if rows and rng.random() < .06:
        h, r, t = rows[rng.randrange(len(rows))][:3]
    else:
        h = rng.choice(HOSTS); r = rng.choice(REGS); t = rts()
        if h == "h4" and T0 + 86400000 <= t < T0 + 2 * 86400000: t += 86400000   # gap day for h4
    rows.append((h, r, t, val("v"), val("w"), val("n")))
rng.shuffle(rows)
nb = 10; cuts = sorted(rng.sample(range(1, nrows), nb - 1)); batches = [rows[a:b] for a, b in zip([0] + cuts, cuts + [nrows])]
def f(x): return "" if x is None else str(x)
with open(f"{outd}/data.tsv", "w") as o:
    for bi, b in enumerate(batches):
        for h, r, t, v, w, n in b: o.write(f"{bi}\t{t}\t{h}\t{f(r)}\t{f(v)}\t{f(w)}\t{f(n)}\n")
        if bi == 3: o.write("#reopen\n")
        if bi == 6: o.write("#compact\n")
tss = sorted(set(r[2] for r in rows));
def bound():
    x = rng.random()
    if x < .5: return rng.choice(tss) + rng.choice([-1, 0, 0, 1])
    if x < .8: g = rng.choice(GRID); return T0 + rng.randrange(SPAN // g + 1) * g + rng.choice([-1, 0, 0, 1])
    return T0 + rng.randrange(-3600000, SPAN + 3600000)
def where(maxrange=True):
    """returns (arc_sql, params, duck_sql, empty?) ; params are [kind, value] pairs, kind d = java.util.Date from epoch ms"""
    atoms = []; params = []
    x = rng.random()
    a = b = None
    if x < .85:
        a, b = sorted([bound(), bound()])
        if not maxrange and b - a > 6 * 3600000: b = a + rng.randrange(1, 6 * 3600000)
        form = rng.random()
        if form < .12: atoms.append((f"ts BETWEEN ? AND ?", [["d", a], ["d", b]], f"tsms BETWEEN {a} AND {b}"))
        elif form < .3: atoms.append((f"ts >= ?", [["d", a]], f"tsms >= {a}"))
        elif form < .4: atoms.append((f"ts < ?", [["d", b]], f"tsms < {b}"))
        else:
            lo, hi = rng.choice([(">=", "<"), (">", "<="), (">=", "<="), (">", "<")])
            atoms.append((f"ts {lo} ? AND ts {hi} ?", [["d", a], ["d", b]], f"tsms {lo} {a} AND tsms {hi} {b}"))
    y = rng.random()
    if y < .30:
        h = rng.choice(HOSTS + ["zz"]); atoms.append((f"host = '{h}'", [], f"host = '{h}'"))
    elif y < .42:
        hs = rng.sample(HOSTS, rng.randrange(2, 4)); l = ", ".join(f"'{h}'" for h in hs); atoms.append((f"host IN [{l}]", [], f"host IN ({l})"))
    elif y < .50:
        h = rng.choice(HOSTS); atoms.append((f"host <> '{h}'", [], f"host <> '{h}'"))
    z = rng.random()
    if z < .15:
        r = rng.choice(["r0", "r1", "r2"]); atoms.append((f"region = '{r}'", [], f"region = '{r}'"))
    elif z < .22: atoms.append(("region IS NULL", [], "region IS NULL"))
    elif z < .28: atoms.append(("region <> 'r0'", [], "region <> 'r0'"))
    u = rng.random()
    if u < .08: c = rng.randrange(-100, 100) * 0.25; atoms.append((f"v > {c}", [], f"v > {c}"))
    elif u < .13: c = rng.randrange(-100, 100) * 0.25; atoms.append((f"v <= {c}", [], f"v <= {c}"))
    elif u < .16: atoms.append(("v IS NULL", [], "v IS NULL"))
    elif u < .19: atoms.append(("v IS NOT NULL", [], "v IS NOT NULL"))
    elif u < .22: atoms.append(("n >= 0", [], "n >= 0"))
    if not atoms: return "", [], ""
    op = " OR " if (len(atoms) >= 2 and rng.random() < .12) else " AND "
    ps = [p for at in atoms for p in at[1]]
    wa = op.join(f"({at[0]})" if op == " OR " or " OR " in at[0] else at[0] for at in atoms)
    wd = op.join(f"({at[2]})" for at in atoms)
    return " WHERE " + wa, ps, " WHERE " + wd
AGG = [("count(*)", "count(*)"), ("count(v)", "count(v)"), ("sum(v)", "sum(v)"), ("avg(v)", "avg(v)"), ("min(v)", "min(v)"), ("max(v)", "max(v)"),
       ("sum(w)", "sum(w)"), ("sum(n)", "sum(n)"), ("min(n)", "min(n)"), ("max(n)", "max(n)"), ("avg(n)", "avg(n)"), ("min(ts)", "min(tsms)"), ("max(ts)", "max(tsms)"),
       ("count(n)", "count(n)"), ("count(w)", "count(w)"), ("avg(w)", "avg(w)"), ("min(w)", "min(w)"), ("max(w)", "max(w)")]
WID = [("1s", 1000), ("5s", 5000), ("30s", 30000), ("1m", 60000), ("5m", 300000), ("15m", 900000), ("1h", 3600000), ("6h", 21600000), ("1d", 86400000), ("1w", 604800000)]
qs = []
def add(kind, tpl, params, dsql, **kw):
    """tpl: ArcadeDB SQL with {T}; items = list of select-item pairs (arc, duck); dsql: full DuckDB SQL"""
    q = dict(id=f"q{len(qs):05d}", kind=kind, sql=tpl, p=params, ncol=kw.pop("ncol", tpl.split(" FROM ")[0].count(" AS c")), duck=dsql); q.update(kw); qs.append(q)
def sel(items): return ", ".join(f"{a} AS c{i}" for i, (a, d) in enumerate(items))
def dsel(items): return ", ".join(d for a, d in items)
def bk(wid): return (f"ts.timeBucket('{wid[0]}', ts)", f"CAST(floor(tsms::DOUBLE / {wid[1]}) AS BIGINT) * {wid[1]}")
for _ in range(220):  # range counts
    wa, ps, wd = where(); it = [("count(*)", "count(*)")]
    add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa}", ps, f"SELECT {dsel(it)} FROM M{wd}")
for _ in range(330):  # aggregates, some grouped
    wa, ps, wd = where(); it = rng.sample(AGG, rng.randrange(2, 7)); g = rng.random()
    if g < .55: add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa}", ps, f"SELECT {dsel(it)} FROM M{wd}")
    else:
        k = rng.choice([("host", "host"), ("region", "region"), ("host, region", "host, region")]); ki = [(x.strip(), x.strip()) for x in k[0].split(",")]
        it2 = ki + it
        add("multiset", f"SELECT {sel(it2)} FROM {{T}}{wa} GROUP BY {k[0]}", ps, f"SELECT {dsel(it2)} FROM M{wd} GROUP BY {k[1]}")
for _ in range(420):  # time buckets
    wa, ps, wd = where(maxrange=rng.random() < .5); wid = rng.choice(WID)
    if wid[1] <= 60000 and not wa: wa, ps, wd = " WHERE ts >= ? AND ts < ?", [["d", T0], ["d", T0 + 3600000]], f" WHERE tsms >= {T0} AND tsms < {T0 + 3600000}"
    it = [bk(wid)] + rng.sample(AGG[:11] + AGG[13:], rng.randrange(1, 5)); gh = rng.random() < .3
    if gh: it = [bk(wid), ("host", "host")] + it[1:]
    gk = "c0, c1" if gh else "c0"
    add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa} GROUP BY {gk} ORDER BY {gk}", ps, f"SELECT {dsel(it)} FROM M{wd} GROUP BY {', '.join(str(i + 1) for i in range(2 if gh else 1))} ORDER BY {', '.join(str(i + 1) for i in range(2 if gh else 1))}", ordered=True)
for _ in range(150):  # ORDER BY ts LIMIT
    wa, ps, wd = where(); d = rng.choice(["ASC", "DESC"]); k = rng.choice([1, 1, 2, 5, 20, 100]); it = [("ts", "tsms"), ("host", "host"), ("v", "v")]
    add("orderlimit", f"SELECT {sel(it)} FROM {{T}}{wa} ORDER BY ts {d} LIMIT {k}", ps, f"SELECT {dsel(it)} FROM M{wd} ORDER BY tsms {d}", limit=k, desc=(d == "DESC"))
for h in HOSTS:  # latest / oldest point per series
    for d in ["DESC", "ASC"]:
        it = [("ts", "tsms"), ("v", "v"), ("w", "w")]
        add("orderlimit", f"SELECT {sel(it)} FROM {{T}} WHERE host = '{h}' ORDER BY ts {d} LIMIT 1", [], f"SELECT {dsel(it)} FROM M WHERE host = '{h}' ORDER BY tsms {d}", limit=1, desc=(d == "DESC"))
add("multiset", "SELECT host AS c0, max(ts) AS c1, min(ts) AS c2, count(*) AS c3 FROM {T} GROUP BY host ORDER BY c0", [], "SELECT host, max(tsms), min(tsms), count(*) FROM M GROUP BY host ORDER BY host", ordered=True)
for _ in range(110):  # raw rows in a window
    wa, ps, wd = where(maxrange=False); it = [("ts", "tsms"), ("host", "host"), ("region", "region"), ("v", "v"), ("w", "w"), ("n", "n")]
    add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa}", ps, f"SELECT {dsel(it)} FROM M{wd}")
def grp(wd, filt):  # DuckDB CTE: per host, k samples (non-NULL v), min/max ts, value sets at those instants
    w2 = (wd.replace(" WHERE ", " WHERE (", 1) + ") AND " if wd else " WHERE ") + "v IS NOT NULL"
    return (f"WITH f AS (SELECT host, tsms, v FROM M{w2}), g AS (SELECT host, min(tsms) a, max(tsms) z, count(*) k FROM f GROUP BY host), "
            f"s AS (SELECT g.host, g.k, g.a, g.z, list(DISTINCT f.v) FILTER (WHERE f.tsms = g.a) fv, list(DISTINCT f.v) FILTER (WHERE f.tsms = g.z) lv FROM g JOIN f ON f.host = g.host GROUP BY g.host, g.k, g.a, g.z), "
            f"d AS (SELECT DISTINCT host FROM M{wd}) SELECT d.host, s.k, s.a, s.z, s.fv, s.lv FROM d LEFT JOIN s ON s.host = d.host ORDER BY d.host")
for _ in range(150):  # first/last/delta/rate per host (candidate sets)
    wa, ps, wd = where(); fn = rng.choice(["first", "last", "delta", "rate", "delta,rate", "first,last"])
    it = [("host", "host")] + [(f"ts.{x}(v, ts)", "-") for x in fn.split(",")]
    add("derive", f"SELECT {sel(it)} FROM {{T}}{wa} GROUP BY host ORDER BY c0", ps, grp(wd, None), fns=fn.split(","))
for _ in range(110):  # first/last per bucket
    wa, ps, wd = where(maxrange=False); wid = rng.choice(WID[3:9]); fn = rng.choice(["first", "last", "delta", "rate"])
    w2 = (wd.replace(" WHERE ", " WHERE (", 1) + ") AND " if wd else " WHERE ") + "v IS NOT NULL"
    dq = (f"WITH f AS (SELECT {bk(wid)[1]} AS b, tsms, v FROM M{w2}), g AS (SELECT b, min(tsms) a, max(tsms) z, count(*) k FROM f GROUP BY b), "
          f"s AS (SELECT g.b, g.k, g.a, g.z, list(DISTINCT f.v) FILTER (WHERE f.tsms = g.a) fv, list(DISTINCT f.v) FILTER (WHERE f.tsms = g.z) lv FROM g JOIN f ON f.b = g.b GROUP BY g.b, g.k, g.a, g.z), "
          f"d AS (SELECT DISTINCT {bk(wid)[1]} AS b FROM M{wd}) SELECT d.b, s.k, s.a, s.z, s.fv, s.lv FROM d LEFT JOIN s ON s.b = d.b ORDER BY d.b")
    add("derive", f"SELECT {bk(wid)[0]} AS c0, ts.{fn}(v, ts) AS c1 FROM {{T}}{wa} GROUP BY c0 ORDER BY c0", ps, dq, fns=[fn])
for _ in range(70):  # percentile
    wa, ps, wd = where(); p = rng.choice([0.0, 0.1, 0.5, 0.9, 0.99, 1.0]); g = rng.random() < .5
    if g: add("multiset", f"SELECT host AS c0, ts.percentile(v, {p}) AS c1 FROM {{T}}{wa} GROUP BY host", ps, f"SELECT host, quantile_cont(v, {p}) FROM M{wd} GROUP BY host", tag="pct")
    else: add("multiset", f"SELECT ts.percentile(v, {p}) AS c0 FROM {{T}}{wa}", ps, f"SELECT quantile_cont(v, {p}) FROM M{wd}", tag="pct")
for _ in range(60):  # distinct / count distinct
    wa, ps, wd = where(); c = rng.choice(["host", "region", "host, region"])
    add("multiset", f"SELECT DISTINCT {c} FROM {{T}}{wa}".replace(f"DISTINCT {c}", "DISTINCT " + ", ".join(f"{x.strip()} AS c{i}" for i, x in enumerate(c.split(",")))), ps, f"SELECT DISTINCT {c} FROM M{wd}", ncol=len(c.split(",")))

# ---- appended block 2 (ids after block 1 stay stable): timeBucket options, ISO / numeric literal bounds, bucket ORDER BY DESC LIMIT
import datetime
def iso(ms): return datetime.datetime.fromtimestamp(ms // 1000, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + ".%03dZ" % (ms % 1000)
def isoms(t): return int(datetime.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000)
OPTS = [("{offset: '-8h'}", -8 * 3600000), ("{offset: '5h'}", 5 * 3600000), ("{offset: '-90m'}", -90 * 60000), ("{offset: '30m'}", 30 * 60000), ("{offset: '2h'}", 7200000),
        ("{origin: '2026-01-05T00:00:00Z'}", isoms("2026-01-05T00:00:00Z")), ("{origin: '2026-01-01T00:30:00Z'}", isoms("2026-01-01T00:30:00Z")),
        ("{origin: '2025-12-31T23:59:59.500Z'}", isoms("2025-12-31T23:59:59.500Z")), ("{timezone: '+08:00'}", -8 * 3600000), ("{timezone: '-05:00'}", 5 * 3600000), ("{timezone: '+05:30'}", -330 * 60000)]
for _ in range(170):
    wa, ps, wd = where(maxrange=rng.random() < .5); w = rng.choice(WID[2:]); o, off = rng.choice(OPTS)
    if "timezone" in o and w[0] == "1w": off = isoms("2026-01-05T00:00:00Z") - {"+08:00": 8 * 3600000, "-05:00": -5 * 3600000, "+05:30": 330 * 60000}[o.split("'")[1]]
    if "timezone" in o and w[0] == "1w": pass
    it = [(f"ts.timeBucket('{w[0]}', ts, {o})", f"CAST(floor((tsms - ({off}))::DOUBLE / {w[1]}) AS BIGINT) * {w[1]} + ({off})"), ("count(*)", "count(*)"), ("sum(v)", "sum(v)"), ("max(w)", "max(w)")]
    add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa} GROUP BY c0 ORDER BY c0", ps, f"SELECT {dsel(it)} FROM M{wd} GROUP BY 1 ORDER BY 1", ordered=True, tag="bucketopt")
for _ in range(80):
    a, b = sorted([bound(), bound()]); form = rng.choice(["iso", "num", "mix"]); lo, hi = rng.choice([(">=", "<"), (">", "<="), (">=", "<="), (">", "<")])
    fa = f"'{iso(a)}'" if form != "num" else str(a); fb = f"'{iso(b)}'" if form == "iso" else str(b)
    add("multiset", f"SELECT count(*) AS c0, sum(v) AS c1, min(ts) AS c2 FROM {{T}} WHERE ts {lo} {fa} AND ts {hi} {fb}", [], f"SELECT count(*), sum(v), min(tsms) FROM M WHERE tsms {lo} {a} AND tsms {hi} {b}", tag="literal")
for _ in range(80):
    wa, ps, wd = where(); w = rng.choice(WID[3:]); d = rng.choice(["ASC", "DESC"]); k = rng.choice([1, 3, 10]); it = [bk(w), ("count(*)", "count(*)"), ("sum(v)", "sum(v)")]
    add("multiset", f"SELECT {sel(it)} FROM {{T}}{wa} GROUP BY c0 ORDER BY c0 {d} LIMIT {k}", ps, f"SELECT {dsel(it)} FROM M{wd} GROUP BY 1 ORDER BY 1 {d} LIMIT {k}", ordered=True, tag="bucketlimit")
with open(f"{outd}/queries.jsonl", "w") as o:
    for q in qs: o.write(json.dumps(q) + "\n")
print(len(qs), "queries", nrows, "rows")
