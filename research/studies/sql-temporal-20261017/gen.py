#!/usr/bin/env python3
"""REMOVE WHEN: the sql-temporal candidates are filed or dropped.
gen.py DATA.json QUERIES.jsonl NQUERIES SEED  -> seeded data (E, ~3000 rows) and generated queries {id,tmpl,q,s,ordered}.
q = ArcadeDB SQL, s = DuckDB SQL.  Both sides run in UTC.  Table E(id, d1 DATE, d2 DATE, t0 DATETIME_SECOND, t1 DATETIME (ms), t2 DATETIME_MICROS, t3 DATETIME_NANOS, s STRING)
DuckDB: d1,d2 DATE; t0,t1,t2 TIMESTAMP (values are exactly representable); t3 TIMESTAMP_NS; s VARCHAR.

CONSTRUCT MAP (ArcadeDB -> DuckDB); anything not listed has no defined equivalent and is not generated:
  c OP 'lit' (=,<>,<,<=,>,>=)            -> c OP CAST('lit' AS <type of c>)        (literal is converted to the column type)
  c BETWEEN 'a' AND 'b' / IN ('a','b')   -> same with CAST
  c IS [NOT] NULL                        -> same
  c1 OP c2 (columns of any temporal type)-> same (DuckDB promotes DATE to TIMESTAMP midnight, TIMESTAMP to TIMESTAMP_NS)
  ORDER BY c [DESC], id LIMIT n          -> same, NULLs smallest (SET default_null_order)
  GROUP BY c / min / max / count(distinct) -> same; result values compared as canonical ISO strings (CAST AS VARCHAR on the DuckDB side)
  c.format('<java pattern>')             -> strftime(c, '<strftime>'): yyyy %Y, yy %y, MM %m, dd %d, HH %H, mm %M, ss %S, SSS %g, SSSSSS %f, SSSSSSSSS %n,
                                            DDD %j, EEE %a, EEEE %A, MMM %b, MMMM %B, hh %I, a %p   (DATE column: DuckDB casts to midnight)
  c.asLong()                             -> floor(epoch_us(c)/1000) or floor(epoch_ns/1e6) on exact integers (milliseconds; DuckDB epoch_ms truncates toward zero, so it is not used)
  (c1 - c2), both non-null              -> epoch_ns(c1) - epoch_ns(c2) as nanoseconds (the Java side Duration is converted to nanoseconds)
  s.asDate('yyyy-MM-dd')                 -> try_strptime(s,'%Y-%m-%d')::DATE         (NULL on no match)
  s.asDateTime('yyyy-MM-dd HH:mm:ss')    -> try_strptime(s,'%Y-%m-%d %H:%M:%S')
  s.asDate() / s.asDateTime() default chain -> try_cast(s AS DATE/TIMESTAMP), only for strings of the strict ISO shape (the accepted spellings differ otherwise)
  (c1 - c2) with a NULL operand          -> NULL (SQL rule; the engine source comments say date - null keeps the date on purpose, so this class is reported apart)
Not generated (no DuckDB equivalent): date +/- number (the engine returns a Duration of epoch units), sysdate(), date(), timezone conversions, date functions with ZONED types.
"""
import json, random, sys, datetime as dt
data_out, q_out, NQ, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
rnd = random.Random(seed)
DCOLS = ["d1", "d2"]; TCOLS = ["t0", "t1", "t2", "t3"]; ALL = DCOLS + TCOLS
PREC = {"d1": 0, "d2": 0, "t0": 0, "t1": 3, "t2": 6, "t3": 9}
DT = {"d1": "DATE", "d2": "DATE", "t0": "TIMESTAMP", "t1": "TIMESTAMP", "t2": "TIMESTAMP", "t3": "TIMESTAMP_NS"}
BOUND_DATES = ["0001-01-01", "0001-12-31", "0100-02-28", "0100-03-01", "1500-02-28", "1500-03-01", "1582-10-04", "1582-10-05", "1582-10-14", "1582-10-15", "1600-02-29", "1700-03-01", "1800-01-01", "1899-12-31", "1900-02-28", "1900-03-01",
  "1904-02-29", "1912-12-31", "1969-12-30", "1969-12-31", "1970-01-01", "1970-01-02", "1970-02-28", "1970-12-31", "1971-01-01", "1972-02-29", "1999-12-31", "2000-01-01", "2000-02-29", "2000-03-01", "2000-12-31", "2004-02-29", "2020-02-29", "2021-02-28", "2021-03-01",
  "2023-12-31", "2024-02-29", "2024-12-31", "2025-01-31", "2025-04-30", "2038-01-18", "2038-01-19", "2100-02-28", "2100-03-01", "2262-04-11", "2262-04-10", "1677-09-21", "1677-09-22", "2400-02-29", "3000-06-15", "5000-01-01", "9999-12-31", "9999-01-01"]
TIMES = ["00:00:00", "00:00:01", "12:00:00", "23:59:59", "23:59:58", "01:02:03", "11:59:59", "12:00:01", "00:59:59", "13:14:15"]
FRACS = {3: ["000", "001", "999", "123", "500", "010"], 6: ["000000", "000001", "999999", "123456", "500000", "000999", "001000"], 9: ["000000000", "000000001", "999999999", "123456789", "500000000", "000000999", "999999000"]}
NS_OK = lambda d: "1677-09-22" <= d <= "2262-04-10"
def rdate():
    if rnd.random() < 0.55: return rnd.choice(BOUND_DATES)
    y = rnd.choice([rnd.randint(1, 1900), rnd.randint(1901, 1969), 1970, rnd.randint(1971, 2030), rnd.randint(1971, 2030), rnd.randint(2031, 9999)])
    m = rnd.randint(1, 12); last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day if y < 9999 or m < 12 else 31
    return "%04d-%02d-%02d" % (y, m, rnd.choice([1, last, last, rnd.randint(1, last)]))
def rts(col, d=None):
    d = d or rdate()
    if col == "t3" and not NS_OK(d): d = rnd.choice([x for x in BOUND_DATES if NS_OK(x)])
    s = d + "T" + rnd.choice(TIMES)
    p = PREC[col]
    if p: s += "." + (rnd.choice(FRACS[p]) if rnd.random() < 0.6 else "".join(rnd.choice("0123456789") for _ in range(p)))
    return s
BADS = ["", "x", "not a date", "2021-02-30", "2021-13-01", "2021-00-10", "2021-1-5", "20210101", "2021/02/03", "2021-02-03 ", " 2021-02-03", "2021-02-03T10:00:00", "2021-02-03 10:00:00", "2021-02-29", "2020-02-29", "0000-01-01", "99999-01-01", "2021-04-31", "1999-12-31 23:59:60", "2021-02-03 25:00:00", "2021-02-03 10:61:00", "2021-02-03 24:00:00", "12.01.2020", "2020-W10-3"]
N = 3000
rows = []
for i in range(N):
    r = {"id": i}
    for c in ALL:
        if rnd.random() < 0.10: continue
        if c in DCOLS: r[c] = rdate()
        else:
            ts = rts(c)
            if c == "t0": ts = ts.split(".")[0]
            r[c] = ts
    if rnd.random() < 0.9:
        k = rnd.random()
        r["s"] = rnd.choice(BADS) if k < 0.35 else (r.get("d1") or "2000-01-01") if k < 0.6 else (r.get("t0") or "2000-01-01T00:00:00").replace("T", " ") if k < 0.8 else (r.get("t1") or "2000-01-01T00:00:00.000").replace("T", " ")[:19]
    rows.append(r)
json.dump({"E": rows}, open(data_out, "w"))
def litpool(c):
    vals = [r[c] for r in rnd.sample(rows, 40) if c in r]
    return vals
def lit_for(c):
    """literal text for column c (java and duck both get the same text)"""
    if rnd.random() < 0.4:
        v = [r[c] for r in rnd.sample(rows, 30) if c in r]
        if v: s = rnd.choice(v)
        else: s = rdate() if c in DCOLS else rts(c)
    else: s = rdate() if c in DCOLS else rts(c)
    if c in DCOLS: return s[:10]
    k = rnd.random()
    if k < 0.15: return s[:10]                                   # date only
    if k < 0.30: return s.replace("T", " ")                      # space separator
    if k < 0.40: return s.split(".")[0].replace("T", " ")        # seconds only
    if k < 0.50 and "." in s:                                    # other precision
        p = rnd.choice([3, 6, 9]); fr = (s.split(".")[1] + "000000000")[:p]; return s.split(".")[0].replace("T", " ") + "." + fr
    return s
JF = [("yyyy-MM-dd", "%Y-%m-%d"), ("yyyy/MM/dd", "%Y/%m/%d"), ("dd.MM.yyyy", "%d.%m.%Y"), ("yyyyMMdd", "%Y%m%d"), ("yyyy-MM-dd HH:mm:ss", "%Y-%m-%d %H:%M:%S"), ("yyyy-MM-dd HH:mm:ss.SSS", "%Y-%m-%d %H:%M:%S.%g"),
      ("yyyy-MM-dd HH:mm:ss.SSSSSS", "%Y-%m-%d %H:%M:%S.%f"), ("yyyy-MM-dd HH:mm:ss.SSSSSSSSS", "%Y-%m-%d %H:%M:%S.%n"), ("HH:mm:ss", "%H:%M:%S"), ("yyyy-DDD", "%Y-%j"), ("EEE, dd MMM yyyy", "%a, %d %b %Y"),
      ("EEEE MMMM", "%A %B"), ("hh:mm a", "%I:%M %p"), ("yy-MM", "%y-%m"), ("yyyy", "%Y"), ("MM", "%m"), ("dd", "%d"), ("HH", "%H"), ("mm", "%M"), ("ss", "%S"), ("SSS", "%g"), ("SSSSSS", "%f"), ("SSSSSSSSS", "%n"), ("DDD", "%j"), ("EEE", "%a")]
Q = []
def add(tmpl, q, s, ordered=False): Q.append({"id": "q%05d" % len(Q), "tmpl": tmpl, "q": q, "s": s, "ordered": ordered})
OPS = ["=", "<>", "<", "<=", ">", ">="]
def lit(c, v): return "CAST('%s' AS %s)" % (v, DT[c])
GEN = []
def g_cmp():
    c = rnd.choice(ALL); v = lit_for(c); op = rnd.choice(OPS)
    add("cmp-" + c, f"SELECT id FROM E WHERE {c} {op} '{v}' ORDER BY id", f"SELECT id FROM E WHERE {c} {op} {lit(c, v)} ORDER BY id", True)
def g_between():
    c = rnd.choice(ALL); a, b = lit_for(c), lit_for(c)
    if rnd.random() < 0.7 and a > b: a, b = b, a
    add("between-" + c, f"SELECT id FROM E WHERE {c} BETWEEN '{a}' AND '{b}' ORDER BY id", f"SELECT id FROM E WHERE {c} BETWEEN {lit(c, a)} AND {lit(c, b)} ORDER BY id", True)
def g_in():
    c = rnd.choice(ALL); vs = [lit_for(c) for _ in range(rnd.randint(1, 4))]
    add("in-" + c, f"SELECT id FROM E WHERE {c} IN [{', '.join(repr(v) for v in vs)}] ORDER BY id", f"SELECT id FROM E WHERE {c} IN ({', '.join(lit(c, v) for v in vs)}) ORDER BY id", True)
def g_null():
    c = rnd.choice(ALL); n = rnd.choice(["IS NULL", "IS NOT NULL"])
    add("null-" + c, f"SELECT id FROM E WHERE {c} {n} ORDER BY id", f"SELECT id FROM E WHERE {c} {n} ORDER BY id", True)
def guard(a, b):
    """DuckDB casts to TIMESTAMP_NS when t3 is involved and errors outside 1677..2262: restrict both sides to the in-range rows"""
    if "t3" not in (a, b): return ""
    return "".join(f" AND {x} BETWEEN '1678-01-01' AND '2261-12-31'" for x in (a, b))
def g_colcmp():
    a, b = rnd.sample(ALL, 2); op = rnd.choice(OPS); g = guard(a, b)
    add("colcmp", f"SELECT id FROM E WHERE {a} {op} {b}{g} ORDER BY id", f"SELECT id FROM E WHERE {a} {op} {b}{g} ORDER BY id", True)
def g_and():
    c1, c2 = rnd.sample(ALL, 2); v1, v2 = lit_for(c1), lit_for(c2); o1, o2 = rnd.choice(OPS), rnd.choice(OPS)
    add("and", f"SELECT id FROM E WHERE {c1} {o1} '{v1}' AND {c2} {o2} '{v2}' ORDER BY id", f"SELECT id FROM E WHERE {c1} {o1} {lit(c1, v1)} AND {c2} {o2} {lit(c2, v2)} ORDER BY id", True)
def g_order():
    c = rnd.choice(ALL); d = rnd.choice(["", " DESC"]); off = rnd.choice([0, 0, 5])
    add("order-" + c, f"SELECT id FROM E ORDER BY {c}{d}, id LIMIT 60 SKIP {off}", f"SELECT id FROM E ORDER BY {c}{d}, id LIMIT 60 OFFSET {off}", True)
def g_order_where():
    c = rnd.choice(ALL); o = rnd.choice(ALL); v = lit_for(c); op = rnd.choice(["<", ">=", ">"])
    add("orderwhere", f"SELECT id FROM E WHERE {c} {op} '{v}' ORDER BY {o}, id LIMIT 40", f"SELECT id FROM E WHERE {c} {op} {lit(c, v)} ORDER BY {o}, id LIMIT 40", True)
def g_group():
    c = rnd.choice(ALL)
    add("group-" + c, f"SELECT {c} AS k, count(*) AS n FROM E GROUP BY {c}", f"SELECT CAST({c} AS VARCHAR) AS k, count(*) AS n FROM E GROUP BY {c}")
def g_groupfmt():
    c = rnd.choice(ALL); j, d = rnd.choice([("yyyy", "%Y"), ("yyyy-MM", "%Y-%m"), ("MM", "%m"), ("dd", "%d"), ("yyyy-DDD", "%Y-%j"), ("HH", "%H"), ("EEE", "%a")])
    add("groupfmt-" + c, f"SELECT {c}.format('{j}') AS k, count(*) AS n FROM E GROUP BY {c}.format('{j}')", f"SELECT strftime({c}, '{d}') AS k, count(*) AS n FROM E GROUP BY strftime({c}, '{d}')")
def g_agg():
    c = rnd.choice(ALL); o = rnd.choice(ALL); v = lit_for(o); op = rnd.choice(["<", ">=", "="])
    add("agg-" + c, f"SELECT min({c}) AS a, max({c}) AS b, count({c}) AS n, count(distinct {c}) AS dn FROM E WHERE {o} {op} '{v}'",
        f"SELECT CAST(min({c}) AS VARCHAR) AS a, CAST(max({c}) AS VARCHAR) AS b, count({c}) AS n, count(distinct {c}) AS dn FROM E WHERE {o} {op} {lit(o, v)}")
def slice_(): lo = rnd.randrange(0, N, 150); return lo, lo + 150
def g_fmt():
    c = rnd.choice(ALL); j, d = rnd.choice(JF); lo, hi = slice_()
    add("fmt-" + c, f"SELECT id, {c}.format('{j}') AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", f"SELECT id, strftime({c}, '{d}') AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", True)
def fl(c):
    # floor(epoch millis): DuckDB epoch_ms truncates toward zero for negative sub-millisecond values, so floor it by hand on exact integers
    x = f"epoch_ns(CAST({c} AS TIMESTAMP_NS))" if c == "t3" else f"epoch_us(CAST({c} AS TIMESTAMP))"
    m = 1000000 if c == "t3" else 1000
    return f"(({x} - (({x} % {m}) + {m}) % {m}) // {m})"
def g_aslong():
    c = rnd.choice(ALL); lo, hi = slice_()
    add("aslong-" + c, f"SELECT id, {c}.asLong() AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", f"SELECT id, {fl(c)} AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", True)
def g_diff():
    a, b = rnd.sample(ALL, 2); lo, hi = slice_()
    ns = (lambda c: f"CAST(epoch_ns(CAST({c} AS TIMESTAMP_NS)) AS HUGEINT)") if "t3" in (a, b) else (lambda c: f"(CAST(epoch_us(CAST({c} AS TIMESTAMP)) AS HUGEINT) * 1000)"); g = guard(a, b) + f" AND {a} IS NOT NULL AND {b} IS NOT NULL"
    add("diff", f"SELECT id, ({a} - {b}) AS v FROM E WHERE id >= {lo} AND id < {hi}{g} ORDER BY id", f"SELECT id, {ns(a)} - {ns(b)} AS v FROM E WHERE id >= {lo} AND id < {hi}{g} ORDER BY id", True)
def g_diffnull():
    a, b = rnd.sample(ALL, 2); lo, hi = slice_()
    add("diffnull", f"SELECT id, ({a} - {b}) AS v FROM E WHERE id >= {lo} AND id < {hi} AND ({a} IS NULL OR {b} IS NULL) ORDER BY id", f"SELECT id, CAST(NULL AS HUGEINT) AS v FROM E WHERE id >= {lo} AND id < {hi} AND ({a} IS NULL OR {b} IS NULL) ORDER BY id", True)   # SQL: x - NULL is NULL
def g_parse():
    lo, hi = slice_(); k = rnd.randrange(5)
    if k == 0: a, d = "s.asDate('yyyy-MM-dd')", "CAST(try_strptime(s, '%Y-%m-%d') AS DATE)"
    elif k == 1: a, d = "s.asDateTime('yyyy-MM-dd HH:mm:ss')", "try_strptime(s, '%Y-%m-%d %H:%M:%S')"
    elif k == 2: a, d = "s.asDate('yyyy-MM-dd').format('yyyy-DDD')", "strftime(try_strptime(s, '%Y-%m-%d'), '%Y-%j')"
    elif k == 3: a, d = "s.asDate('yyyy-MM-dd').asLong()", "epoch_ms(try_strptime(s, '%Y-%m-%d'))"
    else: a, d = "s.asDateTime(\"yyyy-MM-dd'T'HH:mm:ss\")", "try_strptime(s, '%Y-%m-%dT%H:%M:%S')"
    add("parse%d" % k, f"SELECT id, {a} AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", f"SELECT id, {d if k == 3 else 'CAST(' + d + ' AS VARCHAR)'} AS v FROM E WHERE id >= {lo} AND id < {hi} ORDER BY id", True)
def g_parsefilter():
    c = rnd.choice(DCOLS); op = rnd.choice(["=", "<", ">="])
    add("parsefilter", f"SELECT id FROM E WHERE s.asDate('yyyy-MM-dd') {op} {c} ORDER BY id", f"SELECT id FROM E WHERE CAST(try_strptime(s, '%Y-%m-%d') AS DATE) {op} {c} ORDER BY id", True)
def g_parsedefault():
    lo, hi = slice_(); strict = "s MATCHES '[0-9]{4}-[0-9]{2}-[0-9]{2}'"
    add("parsedefault", f"SELECT id, s.asDate() AS v FROM E WHERE id >= {lo} AND id < {hi} AND {strict} ORDER BY id", f"SELECT id, CAST(try_cast(s AS DATE) AS VARCHAR) AS v FROM E WHERE id >= {lo} AND id < {hi} AND regexp_full_match(s, '[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}') ORDER BY id", True)
W = [(g_cmp, 22), (g_between, 8), (g_in, 5), (g_null, 2), (g_colcmp, 8), (g_and, 6), (g_order, 7), (g_order_where, 5), (g_group, 3), (g_groupfmt, 4), (g_agg, 6), (g_fmt, 13), (g_aslong, 4), (g_diff, 5), (g_diffnull, 1), (g_parse, 4), (g_parsefilter, 1), (g_parsedefault, 1)]
fs = [f for f, w in W for _ in range(w)]
while len(Q) < NQ: rnd.choice(fs)()
open(q_out, "w", encoding="utf-8").write("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in Q))
