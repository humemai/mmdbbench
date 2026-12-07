# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# Builds queries.json. SQL text uses {p1} placeholders (HTTP/embedded -> :p1, PG -> $1); Cypher uses $p1 directly.
import json, sys
from spec import NAMES
Q = []
def add(id, lang, q, phase="read", params=None, route=None, routes=None):
    e = dict(id=id, lang=lang, q=q, phase=phase, params=params or {})
    if route: e["route"] = route
    if routes: e["routes"] = routes
    Q.append(e)
def P(t, v): return {"t": t, "v": v}
BIG = "12345678901234567890123456789.123456789"
# ---- SQL, no parameters
for c in NAMES:
    add(f"S_col_{c}", "sql", f"SELECT id, {c} FROM Doc ORDER BY id")
    add(f"S_ord_{c}_asc", "sql", f"SELECT id FROM Doc ORDER BY {c}, id")
    add(f"S_ord_{c}_desc", "sql", f"SELECT id FROM Doc ORDER BY {c} DESC, id")
add("S_star", "sql", "SELECT * FROM Doc ORDER BY id")
add("S_arith", "sql", "SELECT id, c_int + 1 AS a1, c_long + 1 AS a2, c_int * 2 AS a3, c_long * 2 AS a4, c_double * 2 AS a5, c_float * 2 AS a6, c_dec * 2 AS a7, c_dec + 0.1 AS a8, c_int / 2 AS a9, c_int % 7 AS a10, c_short + c_short AS a11, c_byte + c_byte AS a12, c_dec / 3 AS a13, c_long - 1 AS a14 FROM Doc WHERE id NOT IN [1,2] ORDER BY id")
add("S_arith_int", "sql", "SELECT id, c_int + 1 AS a, c_int * 2 AS b, c_short + 1 AS c, c_byte - 1 AS d, c_int - 1 AS e, c_long + 0 AS f FROM Doc WHERE id IN [1,2] ORDER BY id")
add("S_arith_ovf", "sql", "SELECT id, c_long + 1 AS a FROM Doc WHERE id = 1")
add("S_str", "sql", "SELECT id, c_str.length() AS len, c_str.toUpperCase() AS up, c_str.substring(0,3) AS sub, c_str + '!' AS cat, c_str.indexOf('o') AS ix, c_str.trim() AS tr, c_str.replace('l','L') AS rp, c_str.left(2) AS lf FROM Doc ORDER BY id")
add("S_date_fmt", "sql", "SELECT id, c_date.format('yyyy-MM-dd') AS f1, c_dtm.format('yyyy-MM-dd HH:mm:ss.SSS') AS f2 FROM Doc ORDER BY id")
add("S_date_aslong", "sql", "SELECT id, c_dtm.asLong() AS l1, c_dtu.asLong() AS l2, c_dtn.asLong() AS l3, c_date.asLong() AS l4 FROM Doc ORDER BY id")
add("S_date_conv", "sql", "SELECT id, c_dtm.asDate() AS d1, c_dtm.asDateTime() AS d2, c_dtn.asDateTime() AS d3 FROM Doc ORDER BY id")
add("S_date_arith", "sql", "SELECT id, c_dtm.asLong() + 86400000 AS p1, (c_dtm.asLong() - c_dtu.asLong()) AS df, c_dtm.asDate().asLong() AS dl FROM Doc ORDER BY id")
add("S_agg_dec", "sql", "SELECT sum(c_dec) AS s, avg(c_dec) AS a, min(c_dec) AS mn, max(c_dec) AS mx, count(*) AS n, count(c_dec) AS nc FROM Doc WHERE id IN [1,2,5,7,8,9,10,11]")
add("S_agg_dec_all", "sql", "SELECT sum(c_dec) AS s, avg(c_dec) AS a, min(c_dec) AS mn, max(c_dec) AS mx FROM Doc")
add("S_agg_num", "sql", "SELECT sum(dec) AS s, avg(dec) AS a, sum(d) AS sd, avg(d) AS ad, sum(i) AS si, avg(i) AS ai, count(*) AS n FROM Num")
add("S_agg_int", "sql", "SELECT sum(c_int) AS s, avg(c_int) AS a, sum(c_long) AS sl, avg(c_long) AS al, sum(c_short) AS ss, avg(c_short) AS ash, sum(c_byte) AS sb, avg(c_byte) AS ab, sum(c_float) AS sf, avg(c_float) AS af FROM Doc WHERE id IN [1,2,11]")
add("S_agg_int2", "sql", "SELECT avg(c_int) AS a, sum(c_int) AS s, min(c_int) AS mn, max(c_int) AS mx FROM Doc WHERE id IN [3,4,5,7,8,9,10,11,12,13]")
add("S_agg_group", "sql", "SELECT c_bool, count(*) AS n FROM Doc GROUP BY c_bool ORDER BY c_bool")
add("S_agg_dbl", "sql", "SELECT sum(c_double) AS s, avg(c_double) AS a, max(c_double) AS mx, min(c_double) AS mn FROM Doc WHERE id IN [1,2,5,11,12]")
add("S_agg_dbl_special", "sql", "SELECT sum(c_double) AS s, max(c_double) AS mx, min(c_double) AS mn FROM Doc WHERE id IN [3,4]")
add("S_lit", "sql", "SELECT 9223372036854775807 AS a, 9007199254740993 AS b, 0.1 + 0.2 AS c, -0.0 AS d, 7 / 2 AS e, 7.0 / 2 AS f, 9223372036854775807 + 1 AS g, 1.0E308 * 10 AS h, 'x' AS i, true AS j, null AS k, [1,2,3] AS l, {'a':1} AS m, 1.5 AS o")
add("S_list_ops", "sql", "SELECT id, c_list.size() AS n, c_list[0] AS first, c_map.a AS ma, c_map.keys() AS k FROM Doc WHERE id IN [1,2,3,4] ORDER BY id")
add("S_graph1", "sql", "SELECT id, out('PE').id AS outs, in('PE').id AS ins, outE('PE').w AS ws FROM PV ORDER BY id")
add("S_graph2", "sql", "SELECT @rid AS rid, @type AS typ, w, tag, ts FROM PE ORDER BY tag")
add("S_emptyset", "sql", "SELECT id FROM Doc WHERE id = -1")
# ---- SQL, typed parameters (value per route type; PG skips list/map)
ECHO = {"bool": P("bool", "true"), "short": P("short", "32767"), "int": P("int", "-2147483648"), "long": P("long", "9007199254740993"),
  "float": P("float", "3.4028235E38"), "float01": P("float", "0.1"), "double01": P("double", "0.1"), "doublemax": P("double", "1.7976931348623157E308"),
  "doublenan": P("double", "NaN"), "doublenegzero": P("double", "-0.0"), "dec": P("decimal", BIG), "dec01": P("decimal", "0.1"), "dec1e3": P("decimal", "1E+3"),
  "str": P("str", "héllo 世界 😀"), "strempty": P("str", ""), "bytes": P("bytes", "0001feff"), "date": P("date", "2026-10-17"),
  "dtm": P("datetime", "2026-10-17T12:34:56.123456"), "dtn": P("datetime_n", "2026-10-17T12:34:56.123456789"),
  "dtz": P("datetimetz", "2026-10-17T12:34:56.123456+05:30"), "null": P("null", ""), "list": P("list_int", ["1", "2", "3"]), "map": P("map", {"a": 1, "b": [1, 2]})}
for k, v in ECHO.items():
    add(f"S_echo_{k}", "sql", "SELECT {p1} AS echo", params={"p1": v})
    add(f"C_echo_{k}", "cypher", "RETURN $p1 AS echo", params={"p1": v})
EQ = [("c_bool", "bool"), ("c_byte", P("short", "127")), ("c_short", "short"), ("c_short", P("int", "32767")), ("c_int", P("int", "2147483647")),
      ("c_int", P("long", "2147483647")), ("c_int", P("decimal", "2147483647")), ("c_long", "long"), ("c_long", P("double", "9007199254740992")),
      ("c_float", "float"), ("c_float", P("double", "3.4028234663852886E38")), ("c_float", "float01"), ("c_float", "double01"),
      ("c_double", "doublemax"), ("c_double", "doublenan"), ("c_double", P("double", "0.0")), ("c_double", "doublenegzero"),
      ("c_dec", "dec"), ("c_dec", "dec01"), ("c_dec", P("decimal", "100")), ("c_dec", P("decimal", "1.5")), ("c_dec", "double01"), ("c_dec", P("decimal", "0")),
      ("c_str", "str"), ("c_str", "strempty"), ("c_bin", "bytes"), ("c_date", "date"), ("c_dtm", P("datetime", "2026-10-17T12:34:56.123000")),
      ("c_dtm", P("datetimetz", "2026-10-17T12:34:56.123+05:30")), ("c_dtu", P("datetime", "2026-10-17T12:34:56.123456")), ("c_dtn", "dtn"), ("c_null", "null"), ("c_dtn", "dtm")]
for n, (c, p) in enumerate(EQ):
    p = ECHO[p] if isinstance(p, str) else p
    add(f"S_eq{n:02d}_{c}_{p['t']}", "sql", f"SELECT id FROM Doc WHERE {c} = {{p1}} ORDER BY id", params={"p1": p})
    add(f"C_eq{n:02d}_{c}_{p['t']}", "cypher", f"MATCH (n:PV) WHERE n.{c} = $p1 RETURN n.id AS id ORDER BY id", params={"p1": p})
add("S_in_list", "sql", "SELECT id FROM Doc WHERE id IN {p1} ORDER BY id", params={"p1": ECHO["list"]}, routes=["http-sql", "emb-sql"])
add("C_in_list", "cypher", "MATCH (n:PV) WHERE n.id IN $p1 RETURN n.id AS id ORDER BY id", params={"p1": ECHO["list"]})
add("C_map_param", "cypher", "RETURN $p1.a AS a, $p1.b AS b", params={"p1": ECHO["map"]})
add("S_two_params", "sql", "SELECT id, c_int + {p1} AS a, c_dec + {p2} AS b FROM Doc WHERE id IN [1,2] ORDER BY id", params={"p1": P("int", "1"), "p2": P("decimal", "0.5")})
add("C_two_params", "cypher", "MATCH (n:PV) WHERE n.id IN [1,2] RETURN n.id AS id, n.c_int + $p1 AS a, n.c_dec + $p2 AS b ORDER BY id", params={"p1": P("int", "1"), "p2": P("decimal", "0.5")})
# ---- Cypher, no parameters
for c in NAMES:
    add(f"C_col_{c}", "cypher", f"MATCH (n:PV) RETURN n.id AS id, n.{c} AS v ORDER BY id")
    add(f"C_ord_{c}_asc", "cypher", f"MATCH (n:PV) RETURN n.id AS id ORDER BY n.{c}, n.id")
    add(f"C_ord_{c}_desc", "cypher", f"MATCH (n:PV) RETURN n.id AS id ORDER BY n.{c} DESC, n.id")
add("C_props", "cypher", "MATCH (n:PV) RETURN properties(n) AS p ORDER BY n.id")
add("C_node", "cypher", "MATCH (n:PV) RETURN n ORDER BY n.id")
add("C_arith", "cypher", "MATCH (n:PV) WHERE NOT n.id IN [1,2] RETURN n.id AS id, n.c_int + 1 AS a1, n.c_long + 1 AS a2, n.c_int * 2 AS a3, n.c_long * 2 AS a4, n.c_double * 2 AS a5, n.c_float * 2 AS a6, n.c_dec * 2 AS a7, n.c_dec + 0.1 AS a8, n.c_int / 2 AS a9, n.c_int % 7 AS a10, n.c_short + n.c_short AS a11, n.c_byte + n.c_byte AS a12 ORDER BY id")
add("C_str", "cypher", "MATCH (n:PV) RETURN n.id AS id, size(n.c_str) AS len, toUpper(n.c_str) AS up, substring(n.c_str, 0, 3) AS sub, n.c_str + '!' AS cat, toString(n.c_int) AS ts, toFloat(n.c_int) AS tf, toInteger(n.c_double) AS ti ORDER BY id")
add("C_date_fn1", "cypher", "MATCH (n:PV) RETURN n.id AS id, date(n.c_date) AS d ORDER BY id")
add("C_date_fn2", "cypher", "MATCH (n:PV) RETURN n.id AS id, datetime(n.c_dtm) AS d ORDER BY id")
add("C_date_year", "cypher", "MATCH (n:PV) RETURN n.id AS id, n.c_dtm.year AS y, n.c_dtn.nanosecond AS ns ORDER BY id")
add("C_date_dur", "cypher", "MATCH (n:PV) RETURN n.id AS id, n.c_dtm + duration({days: 1}) AS d ORDER BY id")
add("C_agg_dec", "cypher", "MATCH (n:PV) WHERE n.id IN [1,2,5,7,8,9,10,11] RETURN sum(n.c_dec) AS s, avg(n.c_dec) AS a, min(n.c_dec) AS mn, max(n.c_dec) AS mx, count(*) AS n, count(n.c_dec) AS nc")
add("C_agg_num", "cypher", "MATCH (n:Num) RETURN sum(n.dec) AS s, avg(n.dec) AS a, sum(n.d) AS sd, avg(n.d) AS ad, sum(n.i) AS si, avg(n.i) AS ai, count(*) AS n")
add("C_agg_int", "cypher", "MATCH (n:PV) WHERE n.id IN [1,2,11] RETURN sum(n.c_int) AS s, avg(n.c_int) AS a, sum(n.c_long) AS sl, avg(n.c_long) AS al, sum(n.c_short) AS ss, avg(n.c_short) AS ash, sum(n.c_byte) AS sb, avg(n.c_byte) AS ab, sum(n.c_float) AS sf, avg(n.c_float) AS af")
add("C_agg_dbl_special", "cypher", "MATCH (n:PV) WHERE n.id IN [3,4] RETURN sum(n.c_double) AS s, max(n.c_double) AS mx, min(n.c_double) AS mn")
add("C_lit", "cypher", "RETURN 9223372036854775807 AS a, 9007199254740993 AS b, 0.1 + 0.2 AS c, -0.0 AS d, 7 / 2 AS e, 7.0 / 2 AS f, 'x' AS i, true AS j, null AS k, [1,2,3] AS l, {a: 1} AS m, 2 ^ 62 AS p, 1.0e308 * 10 AS h, toFloat('NaN') AS nan")
add("C_graph1", "cypher", "MATCH (a:PV)-[r:PE]->(b:PV) RETURN a.id AS a, b.id AS b, r.w AS w, r.tag AS tag, r.ts AS ts, type(r) AS t, labels(a) AS la ORDER BY a, b")
add("C_graph2", "cypher", "MATCH (a:PV)-[r:PE]->(b:PV) RETURN r ORDER BY a.id, b.id")
add("C_graph3", "cypher", "MATCH p = (a:PV {id: 1})-[:PE*1..2]->(b) RETURN length(p) AS len, b.id AS b ORDER BY len, b")
add("C_graph4", "cypher", "MATCH (n:PV) OPTIONAL MATCH (n)-[r]->() RETURN n.id AS id, count(r) AS od ORDER BY id")
add("C_graph5", "cypher", "MATCH (n:PV) RETURN count(n) AS c, collect(n.id) AS ids")
add("C_unwind", "cypher", "UNWIND [1, 2, 3] AS x RETURN x, x * 2 AS y")
add("C_emptyset", "cypher", "MATCH (n:PV) WHERE n.id = -1 RETURN n.id AS id")
# ---- writes: typed parameters per route, then read back
WCOLS = [c for c in NAMES if c not in ("c_emb", "c_link")]
WV = dict(id=None, c_bool=P("bool", "true"), c_byte=P("short", "100"), c_short=P("short", "-300"), c_int=P("int", "-123456"), c_long=P("long", "9007199254740993"),
  c_float=P("float", "0.1"), c_double=P("double", "0.1"), c_dec=P("decimal", "12345678901234567890.123456789"), c_str=P("str", "wr 世界 😀"),
  c_bin=P("bytes", "00fffe"), c_date=P("date", "2026-10-17"), c_dtm=P("datetime", "2026-10-17T12:34:56.123456"), c_dtu=P("datetime", "2026-10-17T12:34:56.123456"),
  c_dtn=P("datetime_n", "2026-10-17T12:34:56.123456789"), c_list=P("list_int", ["1", "2", "3"]), c_map=P("map", {"a": 1}), c_null=P("null", ""))
def write(route, wid, lang, phase="write", omit=(), over=None):
    cols = ["id"] + [c for c in WCOLS if c not in omit]; params = {}
    for i, c in enumerate(cols, 1):
        v = dict(WV[c]) if WV[c] else P("int", str(wid))
        if over and c in over: v = over[c]
        params[f"p{i}"] = v
    if lang == "sql":
        q = "INSERT INTO Wr SET " + ", ".join(f"{c} = {{p{i}}}" for i, c in enumerate(cols, 1))
    else:
        q = "CREATE (n:Wr {" + ", ".join(f"{c}: $p{i}" for i, c in enumerate(cols, 1)) + "}) RETURN n.id AS id"
    add(f"W_{route}_{wid}", lang, q, phase=phase, params=params, route=route)
NOLM = ("c_list", "c_map")
NOMAP = ("c_map",)
write("http-sql", 1001, "sql"); write("pg-ext", 1002, "sql", omit=NOLM); write("pg-ext-bin", 1003, "sql", omit=NOLM); write("pg-ext-unk", 1005, "sql", omit=NOLM)
write("http-cy", 2001, "cypher", omit=NOMAP); write("bolt", 2002, "cypher", omit=NOMAP); write("bolt", 2003, "cypher", omit=NOMAP, over={"c_dec": P("str", "12345678901234567890.123456789")})
write("emb-sql", 1004, "sql", phase="writeemb"); write("emb-cy", 2004, "cypher", phase="writeemb", omit=NOMAP)
RB = ", ".join(WCOLS)
for ph in ("readback1", "readback2"):
    add(f"RB_sql_{ph}", "sql", f"SELECT id, {RB} FROM Wr ORDER BY id", phase=ph)
    add(f"RB_cy_{ph}", "cypher", "MATCH (n:Wr) RETURN n.id AS id, " + ", ".join(f"n.{c} AS {c}" for c in WCOLS) + " ORDER BY id", phase=ph)
json.dump(Q, open(sys.argv[1] if len(sys.argv) > 1 else "queries.json", "w"), indent=0, ensure_ascii=True)
print(len(Q), "queries")
