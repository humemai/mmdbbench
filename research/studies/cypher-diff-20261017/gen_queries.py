#!/usr/bin/env python3
"""Seeded query generator. usage: gen_queries.py DATADIR OUT.jsonl [COUNT] [SEED]   -> {"id","tmpl","q","ordered"}
Every returned column is aliased c0,c1,... so engines are compared by column name."""
import json, random, sys
DATA, OUT = sys.argv[1], sys.argv[2]
COUNT = int(sys.argv[3]) if len(sys.argv) > 3 else 5200
rnd = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 17)
pids = [json.loads(l)["id"] for l in open(f"{DATA}/ldbc_person.jsonl")]
names = sorted({json.loads(l)["firstName"] for l in open(f"{DATA}/ldbc_person.jsonl")})
OPS = ["<", "<=", ">", ">=", "=", "<>"]
SS = ["", "a", "abc", "Abc", "ABC", "b", "ab", "z", " pad ", "ünï", "日", "é", "x", "1", "ß"]
C = rnd.choice
def ik(): return C([-3, -1, 0, 1, 2, 3, 4, 5, 7, 10])
def fk(): return C(["0.5", "1.0", "1.5", "2.0", "2.5", "3.0", "-1.5", "7.0", "0.0"])
def ss(): return "'" + C(SS) + "'"
def lst(f, n=None): return "[" + ", ".join(str(f()) for _ in range(n or rnd.randrange(1, 5))) + "]"

def atom(x="n", pat=False):
    k = rnd.randrange(30)
    a = [
     f"{x}.i {C(OPS)} {ik()}", f"{x}.f {C(OPS)} {fk()}", f"{x}.i {C(OPS)} {x}.f", f"{x}.s {C(OPS)} {ss()}",
     f"{x}.s STARTS WITH {ss()}", f"{x}.s CONTAINS {ss()}", f"{x}.s ENDS WITH {ss()}",
     f"{x}.{C('ifsbl')}{'' if False else ''} IS NULL".replace(".l ", ".li "), f"{x}.{C(['i','f','s','b','li','ls'])} IS NOT NULL",
     f"{x}.b", f"NOT {x}.b", f"{x}.b = {C(['true','false'])}", f"{x}.b <> true",
     f"{x}.i IN {lst(ik)}", f"{x}.s IN {lst(ss)}", f"{x}.g IN {lst(lambda: str(rnd.randrange(5)))}", f"{x}.f IN {lst(fk)}", f"{x}.i IN [1, 2.0, 3]",
     f"{ik()} IN {x}.li", f"size({x}.li) {C(OPS)} {rnd.randrange(4)}", f"'{C(['a','b','','ü'])}' IN {x}.ls", f"size({x}.ls) {C(OPS)} {rnd.randrange(3)}",
     f"{x}.i % {C([2,3,4])} = {rnd.randrange(2)}", f"{x}.i + {x}.f {C(OPS)} {fk()}", f"{x}.i * 2 {C(OPS)} {ik()}", f"abs({x}.i) {C(OPS)} {ik()}",
     f"toUpper({x}.s) = {ss()}", f"toLower({x}.s) = {ss()}", f"size({x}.s) {C(OPS)} {rnd.randrange(5)}", f"{x}.g {C(OPS)} {rnd.randrange(5)}",
     f"{x}.id {C(OPS)} {rnd.randrange(300)}", f"coalesce({x}.i, 0) {C(OPS)} {ik()}", f"coalesce({x}.s, 'N') {C(OPS)} {ss()}",
     f"NOT ({x}.i {C(OPS)} {ik()})", f"{x}.i = {x}.g", f"{x}.f = {x}.i", f"{x}.i / 2 {C(OPS)} {ik()}",
     f"substring({x}.s, 1, 2) = {ss()}", f"trim({x}.s) = {ss()}", f"{x}.i IN range(0, {rnd.randrange(1,6)})",
    ]
    if pat: a += [f"EXISTS {{ MATCH ({x})-[:R]->(:N) }}", f"NOT EXISTS {{ MATCH ({x})-[:R]-(:N) }}", f"EXISTS {{ MATCH ({x})-[:R2]->(:N) }}"]
    return C(a)

def pred(x="n", depth=None, pat=False):
    d = rnd.choice([0, 0, 1, 1, 2, 3]) if depth is None else depth
    if d == 0: return atom(x, pat)
    op = C(["AND", "OR", "AND"]); p = f"{pred(x, d-1, pat)} {op} {atom(x, pat)}"
    if rnd.random() < 0.25: p = f"NOT ({p})"
    elif rnd.random() < 0.3: p = f"({p})"
    return p

def where(x="n", pat=False, p=0.75): return f" WHERE {pred(x, None, pat)}" if rnd.random() < p else ""
def lim(): return f" SKIP {rnd.randrange(0,6)} LIMIT {rnd.randrange(1,15)}" if rnd.random() < 0.6 else ""

COLS = ["n.i", "n.f", "n.s", "n.b", "n.li", "n.ls", "n.g"]
EXPRS = ["n.i + 1", "n.i / 2", "n.i % 3", "n.f * 2", "n.f / 2", "toInteger(n.f)", "toFloat(n.i)", "abs(n.i)", "n.i = n.f", "n.i < n.f", "n.i + n.f",
  "coalesce(n.i, -1)", "coalesce(n.s, '?')", "toUpper(n.s)", "toLower(n.s)", "substring(n.s, 1)", "substring(n.s, 0, 2)", "trim(n.s)", "size(n.s)", "n.s + 'x'",
  "size(n.li)", "head(n.li)", "last(n.li)", "size(n.ls)", "head(n.ls)", "last(n.ls)", "range(0, coalesce(n.g, 0))", "range(0, 6, 2)", "n.i IN [1, 2, 3]", "n.s IN ['a', '']",
  "n.i IS NULL", "n.s IS NOT NULL", "NOT n.b", "n.b AND n.i > 1", "n.b OR n.i > 1", "n.i > 1 AND n.f > 1", "n.i > 1 OR n.f > 1", "n.i = n.i", "n.s = n.s", "n.li = n.li",
  "CASE WHEN n.i > 2 THEN 'big' WHEN n.i IS NULL THEN 'nul' ELSE 'small' END", "CASE n.g WHEN 0 THEN 'z' WHEN 1 THEN 'o' ELSE 'm' END",
  "CASE WHEN n.b THEN 1 ELSE 0 END", "CASE n.s WHEN 'a' THEN 1 WHEN 'abc' THEN 2 END", "CASE WHEN n.f > 1 THEN n.f ELSE n.i END", "toString(n.i)", "toString(n.f)", "toString(n.b)",
  "n.i * n.i", "n.i - n.g", "-n.i", "n.f - n.i", "round(n.f)", "floor(n.f)", "ceil(n.f)", "sign(n.i)", "n.i ^ 2", "toInteger(n.s)", "reverse(n.s)", "left(n.s, 2)", "right(n.s, 2)",
  "replace(n.s, 'a', 'X')", "split(n.s, 'b')", "n.li + [9]", "[x IN n.li WHERE x > 1]", "[x IN n.li | x * 2]", "size([x IN n.ls WHERE x <> ''])", "n.li[0]", "n.li[-1]", "n.ls[0]", "n.li[1..3]", "reverse(n.li)", "tail(n.li)"]
AGG = ["count(*)", "count(n.i)", "count(DISTINCT n.i)", "count(DISTINCT n.s)", "count(n.s)", "sum(n.i)", "sum(n.f)", "avg(n.i)", "avg(n.f)", "min(n.i)", "max(n.i)", "min(n.f)", "max(n.f)",
  "min(n.s)", "max(n.s)", "sum(DISTINCT n.i)", "count(n.b)", "collect(n.i)", "collect(DISTINCT n.s)", "size(collect(n.i))", "collect(n.s)", "sum(n.i + n.f)", "avg(n.i * 1.0)", "count(n.li)", "max(n.b)", "min(n.b)"]
KEYS = ["n.g", "n.b", "n.s", "n.i IS NULL", "n.g % 2", "size(n.li)", "n.i", "n.f", "toUpper(n.s)"]

def cols(items): return ", ".join(f"{e} AS c{i}" for i, e in enumerate(items))
Q = []   # (tmpl, text, ordered, sortcells)
def add(t, q, ordered=False): Q.append((t, q, ordered))

# ---------------- syn graph templates
def t_scan(): add("scan", f"MATCH (n:N){where()} RETURN n.id AS c0")
def t_count(): add("count", f"MATCH (n:N){where(p=0.9)} RETURN count(*) AS c0")
def t_proj(): add("proj", f"MATCH (n:N){where()} RETURN {cols(['n.id'] + rnd.sample(COLS, rnd.randrange(1, 4)))}")
def t_expr(): add("expr", f"MATCH (n:N){where()} RETURN {cols(['n.id'] + rnd.sample(EXPRS, rnd.randrange(1, 3)))}")
def t_agg_global(): add("agg_global", f"MATCH (n:N){where()} RETURN {cols(rnd.sample(AGG, rnd.randrange(1, 4)))}")
def t_agg_group(): add("agg_group", f"MATCH (n:N){where()} RETURN {cols([C(KEYS)] + rnd.sample(AGG, rnd.randrange(1, 4)))}")
def t_distinct(): add("distinct", f"MATCH (n:N){where()} RETURN DISTINCT {cols(rnd.sample(COLS[:5] + ['n.g', 'toUpper(n.s)', 'n.i + n.f'], rnd.randrange(1, 3)))}")
def t_order():
    k = C(["n.i", "n.f", "n.s", "n.b", "n.g", "n.i + n.f", "toUpper(n.s)"]); d = C(["", " DESC"])
    ks = f"{k}{d}, n.id" if rnd.random() < 0.8 else f"n.g{d}, {k}, n.id"
    add("order", f"MATCH (n:N){where()} RETURN {cols(['n.id', k.split(',')[0]])} ORDER BY {ks}{lim()}", True)
def t_order_alias():
    k = C(["n.i", "n.f", "n.s", "n.b"]); d = C(["", " DESC"])
    add("order_alias", f"MATCH (n:N){where()} WITH n.id AS id, {k} AS v ORDER BY v{d}, id{lim()} RETURN id AS c0, v AS c1", True)
def t_hop1():
    pat = C(["(a:N)-[r:R]->(b:N)", "(a:N)<-[r:R]-(b:N)", "(a:N)-[r:R]-(b:N)", "(a:N)-[r]->(b:N)", "(a:N)-[r:R2]-(b:N)", "(a:N)-[r:R|R2]->(b:N)"])
    pr = pat.startswith("(a:N)-[r]") or "R|R2" in pat
    rc = [] if pr or "R2" in pat else ["r.w", "r.t"]
    w = ""
    parts = []
    if rnd.random() < .7: parts.append(pred("a"))
    if rnd.random() < .5: parts.append(pred("b"))
    if rc and rnd.random() < .4: parts.append(f"r.w {C(OPS)} {rnd.randrange(-1, 8)}")
    if rc and rnd.random() < .2: parts.append(f"r.t {C(['STARTS WITH','CONTAINS','ENDS WITH'])} '{C(['x','y','é'])}'")
    if parts: w = " WHERE " + " AND ".join(parts)
    add("hop1", f"MATCH {pat}{w} RETURN {cols(['a.id', 'b.id'] + rnd.sample(rc, rnd.randrange(0, len(rc)+1)))}")
def t_hop1_agg():
    pat = C(["(a:N)-[r:R]->(b:N)", "(a:N)-[r:R]-(b:N)", "(a:N)<-[r:R]-(b:N)", "(a:N)-[r:R2]->(b:N)"])
    ag = rnd.sample(["count(*)", "count(r)", "count(DISTINCT b)", "count(DISTINCT b.id)", "sum(r.w)", "avg(r.w)", "min(r.t)", "max(r.w)", "count(r.w)", "collect(r.w)", "sum(b.i)", "avg(b.f)", "max(b.s)"], rnd.randrange(1, 3))
    ag = [x for x in ag if "r." not in x and "(r)" not in x or "R2" not in pat] or ["count(*)"]
    key = C(["a.id", "a.g", "b.g", "a.s", "b.b"])
    add("hop1_agg", f"MATCH {pat}{where('a', p=.4)} RETURN {cols([key] + ag)}")
def t_hop2():
    d = [C(["->", "-", "<-"]) for _ in range(2)]
    e = lambda dr, v: {"->": f"-[:{v}]->", "-": f"-[:{v}]-", "<-": f"<-[:{v}]-"}[dr]
    v1, v2 = C(["R", "R", "R2"]), C(["R", "R", "R2"])
    m = f"(a:N){e(d[0], v1)}(b:N){e(d[1], v2)}(c:N)"
    cond = [f"a.id <> c.id"] if rnd.random() < .5 else []
    if rnd.random() < .6: cond.append(pred("b", 0))
    if rnd.random() < .4: cond.append(pred("a", 0))
    w = " WHERE " + " AND ".join(cond) if cond else ""
    r = C([f"RETURN {cols(['a.id', 'c.id'])}", "RETURN count(*) AS c0", "RETURN count(DISTINCT c.id) AS c0", f"RETURN {cols(['a.g', 'count(*)'])}", f"RETURN {cols(['c.id', 'count(DISTINCT a.id)'])}"])
    add("hop2", f"MATCH {m}{w} {r}")
def t_hop3():
    d = [C(["->", "-", "<-"]) for _ in range(3)]
    e = lambda dr: {"->": "-[:R]->", "-": "-[:R]-", "<-": "<-[:R]-"}[dr]
    m = f"(a:N){e(d[0])}(b:N){e(d[1])}(c:N){e(d[2])}(d:N)"
    cond = ["a.id <> d.id"] if rnd.random() < .5 else []
    if rnd.random() < .5: cond.append(pred("a", 0))
    w = " WHERE " + " AND ".join(cond) if cond else ""
    r = C(["RETURN count(*) AS c0", "RETURN count(DISTINCT d.id) AS c0", f"RETURN {cols(['a.g', 'count(DISTINCT d.id)'])}", f"RETURN {cols(['a.id', 'count(*)'])}"])
    add("hop3", f"MATCH {m}{w} {r}")
def t_optional():
    pat = C(["(a)-[r:R]->(b:N)", "(a)<-[r:R]-(b:N)", "(a)-[r:R]-(b:N)", "(a)-[:R2]->(b:N)"])
    rc = C(["a.id, b.id", "a.id, b.id, r.w", "a.id, count(b)", "a.id, count(b.i)", "a.g, count(b)", "a.id, collect(b.id)", "a.id, sum(b.i)", "a.id, max(b.s)"])
    if "r." in rc and "r:" not in pat: rc = "a.id, b.id"
    ob = f" WHERE {pred('b', 0)}" if rnd.random() < .4 else ""
    cl = [x.strip() for x in rc.split(",")]
    add("optional", f"MATCH (a:N){where('a')} OPTIONAL MATCH {pat}{ob} RETURN {cols(cl)}")
def t_with():
    c = C([
      f"MATCH (a:N)-[:R]->(b:N) WITH a, count(b) AS d WHERE d {C(OPS)} {rnd.randrange(0,5)} RETURN a.id AS c0, d AS c1",
      f"MATCH (a:N)-[:R]-(b:N) WITH a, count(DISTINCT b) AS d WHERE d {C(OPS)} {rnd.randrange(0,5)} RETURN count(*) AS c0",
      f"MATCH (n:N){where()} WITH n.g AS g, sum(n.i) AS s WHERE s {C(OPS)} {rnd.randrange(0,12)} RETURN g AS c0, s AS c1",
      f"MATCH (n:N) WITH n.g AS g, avg(n.f) AS s, count(*) AS k WHERE k > {rnd.randrange(0,60)} RETURN g AS c0, s AS c1, k AS c2",
      f"MATCH (n:N) WITH n WHERE {pred()} RETURN count(*) AS c0",
      f"MATCH (n:N) WITH n.i AS x, n.s AS y WHERE x IS NOT NULL RETURN x AS c0, count(y) AS c1",
      f"MATCH (a:N) OPTIONAL MATCH (a)-[:R]->(b:N) WITH a, count(b) AS d WHERE d = 0 RETURN a.id AS c0",
      f"MATCH (n:N) WITH DISTINCT n.g AS g RETURN g AS c0",
      f"MATCH (n:N) WITH n.g AS g, max(n.i) AS m, min(n.i) AS mm RETURN g AS c0, m - mm AS c1",
      f"MATCH (n:N) WITH n.g AS g, collect(n.f) AS fs WHERE size(fs) > {rnd.randrange(0,60)} RETURN g AS c0, size(fs) AS c1",
    ]); add("with", c)
def t_unwind():
    c = C([
      f"UNWIND range(0, {rnd.randrange(1,12)}) AS x RETURN x * {rnd.randrange(1,4)} AS c0",
      f"UNWIND {lst(ik)} AS x RETURN x AS c0, x / 2 AS c1, x % 3 AS c2",
      f"MATCH (n:N){where()} UNWIND n.li AS x RETURN x AS c0, count(*) AS c1",
      f"MATCH (n:N){where()} UNWIND n.ls AS x RETURN x AS c0, count(*) AS c1",
      f"MATCH (n:N){where()} UNWIND n.li AS x RETURN n.id AS c0, sum(x) AS c1",
      f"MATCH (n:N){where()} UNWIND n.li AS x RETURN DISTINCT x AS c0",
      f"UNWIND range(0, 40) AS x MATCH (n:N {{id: x}}) RETURN {cols(['x', C(COLS)])}",
      f"UNWIND {lst(lambda: str(rnd.randrange(300)))} AS x MATCH (n:N) WHERE n.id = x RETURN n.id AS c0, n.s AS c1",
      f"UNWIND [null, 1, 2, null] AS x RETURN x AS c0, count(*) AS c1",
      f"UNWIND [[1,2],[3],[]] AS l RETURN size(l) AS c0, l AS c1",
      f"MATCH (n:N) WITH collect(n.i) AS xs UNWIND xs AS x RETURN count(x) AS c0, sum(x) AS c1",
    ]); add("unwind", c)
def t_case():
    add("case", f"MATCH (n:N){where()} RETURN {cols(['n.id', C([e for e in EXPRS if e.startswith('CASE')])])}")
def t_varlen():
    lo, hi = C([(1, 1), (1, 2), (1, 3), (2, 2), (2, 3), (0, 2), (1, 3)]), None
    lo, hi = lo
    dr = C(["->", "-", "<-"]); r = f"[:R*{lo}..{hi}]"
    pat = {"->": f"-{r}->", "-": f"-{r}-", "<-": f"<-{r}-"}[dr]
    a = rnd.randrange(280)
    rt = C(["RETURN DISTINCT b.id AS c0", "RETURN count(DISTINCT b) AS c0", "RETURN count(DISTINCT b.id) AS c0", "RETURN count(*) AS c0", "RETURN b.id AS c0, count(*) AS c1", "RETURN DISTINCT b.g AS c0"])
    w = f" WHERE {pred('b', 0)}" if rnd.random() < .3 else ""
    add("varlen", f"MATCH (a:N {{id: {a}}}){pat}(b:N){w} {rt}")
def t_varlen_all():
    dr = C(["->", "-"]); r = f"[:R*1..{C([2,3])}]"; pat = f"-{r}->" if dr == "->" else f"-{r}-"
    add("varlen_all", f"MATCH (a:N){pat}(b:N) WHERE {pred('a', 0)} RETURN {C(['count(DISTINCT b.id) AS c0', 'a.id AS c0, count(DISTINCT b) AS c1'])}")
def t_ret_node():
    add("ret_node", f"MATCH (n:N){where()} RETURN n AS c0")
def t_selfloop():
    c = C(["MATCH (a:N)-[r:R]->(a) RETURN a.id AS c0, count(*) AS c1", "MATCH (a:N)-[:R]-(a) RETURN count(*) AS c0", "MATCH (a:N)-[:R]->(b:N) WHERE a = b RETURN count(*) AS c0",
           "MATCH (a:N)-[:R]->(b:N) WHERE a <> b RETURN count(*) AS c0", "MATCH (a:N) WHERE NOT (a)-[:R]-() RETURN count(*) AS c0", "MATCH (a:N) WHERE NOT (a)-[:R]->(:N) RETURN a.id AS c0",
           "MATCH (a:N)-[r:R]->(b:N) WITH a, b, count(r) AS k WHERE k > 1 RETURN a.id AS c0, b.id AS c1, k AS c2", "MATCH (a:N)-[r:R2]-(a) RETURN count(r) AS c0",
           "MATCH (a:N) WHERE (a)-[:R]->(a) RETURN a.id AS c0", "MATCH (a:N)-[:R]->(b)-[:R]->(a) RETURN count(*) AS c0",  "MATCH (a:N)-[:R]-(b)-[:R]-(a) WHERE a.id < b.id RETURN count(*) AS c0"])
    add("selfloop", c)
def t_union():
    add("union", f"MATCH (n:N) WHERE {pred()} RETURN n.id AS c0 {C(['UNION','UNION ALL'])} MATCH (m:N) WHERE {pred('m')} RETURN m.id AS c0")
def t_nullsem():
    add("nullsem", f"MATCH (n:N) RETURN {cols([f'({atom()}) IS NULL', 'count(*)'])}")
def t_mixed_cmp():
    add("mixed_cmp", f"MATCH (n:N) WHERE n.i {C(OPS)} n.f RETURN {C(['count(*) AS c0', 'n.id AS c0'])}")
def t_agg_empty():
    add("agg_empty", f"MATCH (n:N) WHERE n.id < 0 RETURN {cols(rnd.sample(AGG, rnd.randrange(1, 5)))}")
def t_agg_order():
    k = C(KEYS[:6]); a = C(AGG[:14]); d = C(["", " DESC"])
    add("agg_order", f"MATCH (n:N) RETURN {cols([k, a])} ORDER BY c0{d}", True)

# ---------------- LDBC templates
def pid(): return C(pids)
LD_RET_AGG = ["count(*)", "count(DISTINCT b.id)", "avg(b.age)", "min(b.firstName)", "max(b.age)", "sum(b.city)", "count(DISTINCT b.city)"]
def l_nb():
    p = pid(); d = C(["-[:KNOWS]-", "-[:KNOWS]->", "<-[:KNOWS]-"])
    add("l_nb", f"MATCH (a:Person {{id: {p}}}){d}(b:Person){C(['', ' WHERE b.age ' + C(OPS) + ' ' + str(rnd.randrange(20,50)), ' WHERE b.gender = ' + chr(39) + C(['male','female']) + chr(39)])} RETURN {C(['b.id AS c0', 'b.id AS c0, b.firstName AS c1', 'count(*) AS c0', cols(['count(*)', 'avg(b.age)', 'min(b.city)'])])}")
def l_hop2():
    p = pid(); d = C(["-[:KNOWS]-", "-[:KNOWS]->", "<-[:KNOWS]-"]); d2 = C(["-[:KNOWS]-", "-[:KNOWS]->", "<-[:KNOWS]-"])
    add("l_hop2", f"MATCH (a:Person {{id: {p}}}){d}(b:Person){d2}(c:Person) {C(['WHERE c.id <> a.id', '', 'WHERE c.id <> a.id AND c.age > ' + str(rnd.randrange(20,45))])} RETURN {C(['count(DISTINCT c.id) AS c0', 'count(*) AS c0', cols(['c.gender', 'count(DISTINCT c.id)']), cols(['avg(c.age)', 'count(DISTINCT c.city)'])])}")
def l_hop3():
    p = pid(); d = C(["-[:KNOWS]-", "-[:KNOWS]->"])
    add("l_hop3", f"MATCH (a:Person {{id: {p}}}){d}(b:Person){d}(c:Person){d}(e:Person) WHERE e.id <> a.id RETURN {C(['count(DISTINCT e.id) AS c0', 'count(DISTINCT e.city) AS c0', 'max(e.age) AS c0'])}")
def l_varlen():
    p = pid(); dr = C(["-", "->"]); r = f"[:KNOWS*{C(['1..1','1..2','1..3','2..3','2..2'])}]"; pat = f"-{r}-" if dr == "-" else f"-{r}->"
    add("l_varlen", f"MATCH (a:Person {{id: {p}}}){pat}(b:Person) RETURN {C(['count(DISTINCT b) AS c0', 'count(DISTINCT b.id) AS c0', 'count(*) AS c0', 'count(DISTINCT b.city) AS c0'])}")
def l_agg():
    k = C(["p.gender", "p.browser", "p.city % 10", "p.age", "size(p.firstName)", "p.age > 30"])
    ag = rnd.sample(["count(*)", "avg(p.age)", "min(p.firstName)", "max(p.lastName)", "sum(p.city)", "count(DISTINCT p.city)", "count(DISTINCT p.firstName)", "min(p.id)", "max(p.age) - min(p.age)"], rnd.randrange(1, 4))
    add("l_agg", f"MATCH (p:Person){C(['', ' WHERE p.age ' + C(OPS) + ' ' + str(rnd.randrange(15,60)), ' WHERE p.firstName STARTS WITH ' + chr(39) + C(names)[:2] + chr(39)])} RETURN {cols([k] + ag)}")
def l_str():
    nm = C(names); op = C(["STARTS WITH", "CONTAINS", "ENDS WITH"]); frag = nm[:rnd.randrange(1, 4)] if op == "STARTS WITH" else nm[-rnd.randrange(1, 4):] if op == "ENDS WITH" else nm[1:3]
    add("l_str", f"MATCH (p:Person) WHERE p.firstName {op} '{frag}'{C(['', ' AND p.gender = ' + chr(39) + 'male' + chr(39), ' OR p.lastName CONTAINS ' + chr(39) + 'ov' + chr(39)])} RETURN {C(['count(*) AS c0', 'count(DISTINCT p.firstName) AS c0', cols(['p.gender', 'count(*)'])])}")
def l_degree():
    k = rnd.randrange(5, 120); d = C(["-[:KNOWS]-", "-[:KNOWS]->", "<-[:KNOWS]-"])
    add("l_degree", f"MATCH (p:Person){d}(q:Person) WITH p, count(q) AS d WHERE d {C(['>','>=','<','='])} {k} RETURN {C(['count(*) AS c0', 'sum(d) AS c0', cols(['d', 'count(*)'])])}")
def l_top():
    d = C(["-[:KNOWS]-", "-[:KNOWS]->", "<-[:KNOWS]-"]); k = C(["p.id", "p.city", "p.gender"]); o = C(["DESC", "ASC"])
    add("l_top", f"MATCH (p:Person){d}(q:Person) RETURN {cols([k, 'count(*)', 'avg(q.age)'])} ORDER BY c1 {o}, c0 LIMIT {rnd.randrange(1,15)}", True)
def l_since():
    add("l_since", f"MATCH (a:Person)-[k:KNOWS]->(b:Person) WHERE k.since {C(OPS)} {rnd.randrange(2010, 2014)}{C(['', ' AND a.id < b.id', ' AND a.city = b.city'])} RETURN {C(['count(*) AS c0', cols(['k.since', 'count(*)']), cols(['a.gender', 'b.gender', 'count(*)'])])}")
def l_tri():
    p = pid(); add("l_tri", f"MATCH (a:Person {{id: {p}}})-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) WHERE b.id < c.id RETURN count(*) AS c0")
def l_opt():
    p = pid(); add("l_opt", f"MATCH (a:Person {{id: {p}}}) OPTIONAL MATCH (a)-[:KNOWS]->(b:Person) WHERE b.age {C(OPS)} {rnd.randrange(20,50)} RETURN a.id AS c0, count(b) AS c1")
def l_same():
    add("l_same", f"MATCH (a:Person)-[:KNOWS]-(b:Person) WHERE a.id < b.id AND a.{C(['city','browser','gender'])} = b.{C(['city','browser','gender'])} RETURN count(*) AS c0")
def l_order():
    k = C(["p.age", "p.firstName", "p.city", "p.lastName"]); d = C(["", " DESC"])
    add("l_order", f"MATCH (p:Person){C(['', ' WHERE p.age ' + C(OPS) + ' ' + str(rnd.randrange(15,60))])} RETURN {cols(['p.id', k])} ORDER BY {k}{d}, p.id SKIP {rnd.randrange(0,20)} LIMIT {rnd.randrange(1,25)}", True)


# ---------------- family 2: semantic edge cases (second run)
def s_samevar():
    c = C(["MATCH (a:N)-[r:R]->(a) RETURN a.id AS c0", "MATCH (a:N)-[r:R]->(a) RETURN count(*) AS c0", "MATCH (a:N)<-[r:R]-(a) RETURN count(*) AS c0", "MATCH (a:N)-[:R2]->(a) RETURN a.id AS c0",
      "MATCH (a:N)-[r:R]->(a) WHERE a.i > 1 RETURN a.id AS c0, r.w AS c1", "MATCH (a:N)-[:R]->(a)-[:R]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[:R]->(b:N), (b)-[:R]->(a) RETURN count(*) AS c0",
      "MATCH (a:N)-[:R]->(a:N) RETURN count(DISTINCT a.id) AS c0", "MATCH (a:N)-[:R*1..2]->(a) RETURN count(DISTINCT a.id) AS c0", "MATCH (a:N)-[:R*2..3]->(a) RETURN a.id AS c0, count(*) AS c1",
      "MATCH (a:N)-[:R]->(b:N)-[:R]->(b) RETURN count(*) AS c0", "MATCH (a:N)-[:R]->(b:N)<-[:R]-(b) RETURN count(*) AS c0", "MATCH (a:N)<-[:R]-(a) RETURN a.id AS c0",
      "MATCH (a:N)-[r1:R]->(b:N)-[r2:R]->(a) RETURN a.id AS c0, b.id AS c1", "MATCH (a:N)-[:R]-(a) RETURN a.id AS c0", "MATCH (a:N)-[r:R]->(a) RETURN a.id AS c0, r.w AS c1, r.t AS c2"])
    add("s_samevar", c)
def s_multi():
    c = C(["MATCH (a:N)-[:R]->(b:N), (b)-[:R2]->(c:N) RETURN count(*) AS c0", "MATCH (a:N), (b:N) WHERE a.id < b.id AND a.g = b.g AND a.i = b.i RETURN count(*) AS c0",
      "MATCH (a:N)-[:R]->(b:N) MATCH (b)-[:R]->(c:N) RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N), (a)-[r2:R]->(c:N) WHERE b.id <> c.id RETURN count(*) AS c0",
      "MATCH (a:N)-[r1:R]->(b:N)<-[r2:R]-(c:N) RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N)<-[r2:R]-(c:N) WHERE a.id < c.id RETURN count(*) AS c0",
      "MATCH (a:N)-[:R]->(b:N)<-[:R]-(c:N) WHERE a.id <> c.id RETURN count(DISTINCT a.id) AS c0", "MATCH (a:N)-[:R]->(b:N), (c:N)-[:R]->(b) WHERE a.id < c.id RETURN count(*) AS c0",
      "MATCH (a:N {id: %d}), (b:N {id: %d}) RETURN a.id AS c0, b.id AS c1" % (rnd.randrange(300), rnd.randrange(300)),
      "MATCH (a:N)-[:R]->(b:N) WITH a, b MATCH (b)-[:R]->(c:N) WHERE c.id <> a.id RETURN count(*) AS c0", "MATCH (a:N), (b:N) WHERE a.s = b.s AND a.id < b.id RETURN count(*) AS c0",
      "MATCH (a:N), (b:N) WHERE a.i < b.f AND a.g = 0 AND b.g = 1 RETURN count(*) AS c0", "MATCH (a:N) MATCH (b:N) WHERE a.id = b.id RETURN count(*) AS c0",
      "MATCH (a:N)-[r:R]->(b:N), (a)-[r2:R]->(b) WHERE r <> r2 RETURN count(*) AS c0"])
    add("s_multi", c)
def s_listpred():
    p = C(["any", "all", "none", "single"]); k = ik()
    add("s_listpred", f"MATCH (n:N){where()} RETURN n.id AS c0, {p}(x IN n.li WHERE x {C(OPS)} {k}) AS c1")
def s_listwhere():
    p = C(["any", "all", "none", "single"]); k = ik()
    add("s_listwhere", f"MATCH (n:N) WHERE {p}(x IN n.li WHERE x {C(OPS)} {k}) RETURN count(*) AS c0")
def s_reduce():
    add("s_reduce", C(["MATCH (n:N) RETURN n.id AS c0, reduce(s = 0, x IN n.li | s + x) AS c1", "MATCH (n:N) RETURN n.id AS c0, reduce(s = '', x IN n.ls | s + x) AS c1",
      "MATCH (n:N) RETURN sum(reduce(s = 0, x IN n.li | s + x)) AS c0", "MATCH (n:N) RETURN n.id AS c0, size([x IN n.li WHERE x > 1]) AS c1"]))
def s_inlist():
    add("s_inlist", f"MATCH (n:N) RETURN {cols([C(['n.i IN [1, null]', 'NOT (n.i IN [1, null])', 'n.s IN [null]', 'n.i IN []', 'NOT (n.i IN [])', 'n.s IN []', 'n.i IN [n.g, 2]', 'n.g IN n.li', 'n.s IN n.ls', 'n.f IN [n.i]', 'n.i NOT IN [1, 2]'.replace('n.i NOT IN [1, 2]','NOT n.i IN [1, 2]'), 'n.b IN [true]', 'n.b IN [null, false]', 'n.li IN [[1], []]', 'n.li = []', 'n.li <> []', 'n.ls = n.ls', 'n.li = [1]', 'n.li <> n.li']), 'count(*)'])}")
def s_xor():
    add("s_xor", f"MATCH (n:N) RETURN {cols([C(['n.b XOR (n.i > 1)', 'n.b XOR n.b', '(n.i > 1) XOR (n.f > 1)', 'n.b AND NOT n.b', 'n.b OR NOT n.b', 'NOT (n.b AND n.i > 1)', 'NOT (n.b OR n.i > 1)', '(n.i > 1) = (n.f > 1)', '(n.i > 1) <> n.b', 'n.b = true', 'n.b > false', 'n.b < true', 'n.i IS NULL OR n.i > 1', 'n.i IS NULL AND n.f IS NULL']), 'count(*)'])}")
def s_arith():
    e = C(["n.i % -3", "-7 % 3", "7 % -3", "n.i / -2", "(n.i - 5) / 2", "(n.i - 5) % 3", "n.i ^ 0.5", "2 ^ n.g", "7 / 2", "-7 / 2", "7 / 2.0", "toInteger(7 / 2.0)", "round(2.5)", "round(-2.5)", "round(n.f)",
        "n.f % 2", "n.f % 0.7", "n.i * 1.5", "n.i + 0.1", "n.f + n.f", "n.f * n.i", "abs(n.f)", "abs(n.i - 5)", "toInteger(n.f * 2)", "toInteger(-n.f)", "n.f / 3", "n.i / 3", "(n.i + 0.0) / 3", "n.i - n.f",
        "sign(n.f)", "sign(n.i - 2)", "floor(n.f)", "ceil(n.f)", "floor(-n.f)", "ceil(-n.f)", "n.g * n.g - n.g", "toFloat(n.g) / 2", "n.i + n.g", "n.i = n.i + 0.0", "n.f = n.f + 0", "n.i * n.i * n.i",
        "sqrt(n.g)", "n.i IS NULL", "toInteger('12')", "toInteger('x')", "toFloat('1.5')", "toFloat('x')", "toInteger(2.9)", "toInteger(-2.9)", "toString(1.0)", "toString(2.5)", "toString(true)", "toString(100000000000)", "toString(1e12)", "1e12", "10 / 4 * 4"])
    add("s_arith", f"MATCH (n:N){where(p=.3)} RETURN {cols(['n.id', e])}")
def s_cmp():
    e = C(["n.s < n.s", "n.s <= 'b'", "n.s > 'B'", "n.s >= 'abc'", "n.b > false", "n.f > n.i", "n.f >= n.g", "n.i <= n.g", "n.i <> n.g", "n.s = toUpper(n.s)", "toLower(n.s) = n.s", "n.s < 'é'", "n.s < '日'", "n.s > 'ß'", "n.s > ''", "n.s >= ''", "n.s = ''", "'' < 'a'", "n.f = 2", "n.f = 2.0", "n.i = 2.0", "n.i < 2.5", "n.i = n.f"])
    add("s_cmp", f"MATCH (n:N) RETURN {cols([e, 'count(*)'])}")
def s_agg2():
    ag = rnd.sample(["count(DISTINCT n.li)", "collect(n.li)", "count(DISTINCT n.ls)", "stDev(n.f)", "stDevP(n.f)", "sum(n.f)", "avg(n.i)", "avg(n.f)", "count(n.s) - count(*)", "min(n.f)", "max(n.f)", "sum(n.g)", "avg(n.g)", "max(n.b)", "min(n.b)",
        "collect(DISTINCT n.i)", "collect(n.b)", "collect(n.s)", "sum(DISTINCT n.f)", "count(DISTINCT n.f)", "count(DISTINCT n.b)", "min(n.s)", "max(n.s)", "percentileDisc(n.i, 0.5)", "percentileCont(n.f, 0.5)", "sum(n.i * n.i)", "sum(n.i) / count(n.i)", "max(n.i) - min(n.i)", "sum(size(n.li))", "avg(size(n.li))", "count(n.li[0])"], rnd.randrange(1, 4))
    add("s_agg2", f"MATCH (n:N){where(p=.3)} RETURN {cols([C(['n.g', 'n.b', 'n.i IS NULL', 'n.s', 'n.i', 'n.f', 'n.li', 'size(n.ls)', 'n.g % 2']) ] + ag)}")
def s_distinct2():
    add("s_distinct2", C(["MATCH (n:N) RETURN DISTINCT n.li AS c0", "MATCH (n:N) RETURN DISTINCT n.ls AS c0", "MATCH (n:N) RETURN n.li AS c0, count(*) AS c1", "MATCH (n:N) RETURN DISTINCT n.f AS c0", "MATCH (n:N) RETURN DISTINCT n.i AS c0, n.f AS c1",
      "UNWIND [1, 1.0, 2, 2.0, 1] AS x RETURN DISTINCT x AS c0", "UNWIND [1, 1.0, 2, 2.0, 1] AS x RETURN x AS c0, count(*) AS c1", "MATCH (n:N) RETURN DISTINCT toFloat(n.i) AS c0", "MATCH (n:N) RETURN toFloat(n.i) AS c0, count(*) AS c1",
      "MATCH (n:N) WITH DISTINCT n.i AS i, n.f AS f RETURN count(*) AS c0", "MATCH (n:N) RETURN count(DISTINCT n.i + n.f) AS c0", "MATCH (n:N) RETURN DISTINCT n.s AS c0", "MATCH (n:N) RETURN DISTINCT n.b AS c0", "MATCH (n:N) RETURN DISTINCT [n.i, n.s] AS c0",
      "MATCH (n:N) RETURN [n.g, n.b] AS c0, count(*) AS c1", "MATCH (n:N) RETURN DISTINCT n.g, n.b ORDER BY n.g, n.b".replace("n.g, n.b ORDER BY n.g, n.b", "n.g AS c0, n.b AS c1")]))
def s_optional2():
    k = rnd.randrange(300)
    add("s_optional2", C(["MATCH (a:N) OPTIONAL MATCH (a)-[:R]->(b:N) OPTIONAL MATCH (b)-[:R]->(c:N) RETURN a.id AS c0, count(c) AS c1", "OPTIONAL MATCH (n:N {id: 9999}) RETURN n.id AS c0", "OPTIONAL MATCH (n:N {id: 9999}) RETURN count(n) AS c0, count(*) AS c1",
      f"MATCH (a:N {{id: {k}}}) OPTIONAL MATCH (a)-[r:R]->(b:N) WHERE b.i > 3 RETURN a.id AS c0, b.id AS c1, r.w AS c2", f"MATCH (a:N {{id: {k}}}) OPTIONAL MATCH (a)-[r:R]->(b:N) WHERE b.i > 3 RETURN count(b) AS c0, count(*) AS c1",
      "MATCH (a:N) OPTIONAL MATCH (a)-[r:R]->(b:N) WHERE a.i > 3 RETURN count(*) AS c0, count(b) AS c1", "MATCH (a:N) OPTIONAL MATCH (a)-[r:R]->(b:N) WITH a, b WHERE b IS NULL RETURN count(*) AS c0",
      "MATCH (a:N) OPTIONAL MATCH (a)-[:R]->(b:N) RETURN count(DISTINCT a.id) AS c0, count(DISTINCT b.id) AS c1", "MATCH (a:N) OPTIONAL MATCH (a)-[:R]->(a) RETURN a.id AS c0, count(*) AS c1",
      "MATCH (a:N) OPTIONAL MATCH (a)-[r:R]->(b) RETURN a.g AS c0, count(r) AS c1, sum(r.w) AS c2", "MATCH (a:N) OPTIONAL MATCH (a)-[:R]->(b:N) WHERE b.id = a.id RETURN a.id AS c0, b.id AS c1",
      "MATCH (a:N) WHERE a.g = 1 OPTIONAL MATCH (b:N) WHERE b.g = 99 RETURN count(*) AS c0, count(b) AS c1", "MATCH (a:N) OPTIONAL MATCH (a)-[:R*2..2]->(b:N) RETURN a.id AS c0, count(DISTINCT b) AS c1"]))
def s_with2():
    k = rnd.randrange(300)
    add("s_with2", C([f"MATCH (n:N) WITH n ORDER BY n.id LIMIT {rnd.randrange(1,9)} MATCH (n)-[:R]->(m:N) RETURN n.id AS c0, m.id AS c1", "MATCH (n:N) WITH n.id AS id ORDER BY id DESC SKIP 3 LIMIT 5 RETURN id AS c0",
      "MATCH (n:N) WITH collect(n) AS ns RETURN size(ns) AS c0", "MATCH (n:N) WITH n.g AS g, collect(n.id) AS ids RETURN g AS c0, size(ids) AS c1", "MATCH (n:N) WITH n.g AS g, count(*) AS k ORDER BY k DESC, g LIMIT 3 RETURN g AS c0, k AS c1",
      "MATCH (n:N)-[:R]->(m:N) WITH n, count(m) AS d ORDER BY d DESC, n.id LIMIT 5 RETURN n.id AS c0, d AS c1", "MATCH (n:N) WITH n.i AS i WHERE i > 2 WITH i * 2 AS j RETURN j AS c0, count(*) AS c1",
      "MATCH (n:N) WITH n.g AS g, sum(n.i) AS s WITH max(s) AS m RETURN m AS c0", "MATCH (n:N) WITH n.g AS g, sum(n.i) AS s WITH avg(s) AS m RETURN m AS c0", "MATCH (n:N) WITH count(*) AS c, max(n.i) AS m RETURN c AS c0, m AS c1",
      "MATCH (n:N) WITH n WHERE n.i > 2 WITH n WHERE n.f < 3 RETURN count(*) AS c0", "MATCH (n:N) WITH n.s AS s, n.i AS i WHERE s IS NOT NULL AND i IS NOT NULL RETURN count(*) AS c0",
      "MATCH (n:N) WITH n.g AS g, n.b AS b, count(*) AS k RETURN g AS c0, b AS c1, k AS c2", "MATCH (a:N)-[r:R]->(b:N) WITH a.g AS g, sum(r.w) AS s, count(r) AS k RETURN g AS c0, s AS c1, k AS c2",
      "UNWIND range(1, 5) AS x WITH x WHERE x % 2 = 1 RETURN x AS c0", "UNWIND range(1, 6) AS x WITH x, x * x AS sq RETURN sum(sq) AS c0", f"MATCH (n:N {{id: {k}}}) WITH n RETURN n.id AS c0, n.s AS c1",
      "MATCH (n:N) WITH n.g AS g ORDER BY g RETURN collect(g)[0..3] AS c0".replace("RETURN collect(g)[0..3] AS c0", "RETURN count(*) AS c0")]))
def s_skiplimit():
    add("s_skiplimit", f"MATCH (n:N){where(p=.4)} RETURN n.id AS c0, n.s AS c1 ORDER BY n.id{C([' DESC',''])} SKIP {C([0,1,5,299,300,400])} LIMIT {C([0,1,2,10,1000])}", True)
def s_funcs():
    add("s_funcs", C(["MATCH (a:N)-[r:R]->(b:N) RETURN type(r) AS c0, count(*) AS c1", "MATCH (a:N)-[r]->(b:N) RETURN type(r) AS c0, count(*) AS c1", "MATCH (a:N)-[r:R]->(b:N) RETURN startNode(r).id = a.id AS c0, endNode(r).id = b.id AS c1, count(*) AS c2",
      "MATCH (a:N)<-[r:R]-(b:N) RETURN startNode(r).id = b.id AS c0, count(*) AS c1", "MATCH (a:N)-[r:R]-(b:N) RETURN startNode(r).id = a.id AS c0, count(*) AS c1", "MATCH (n:N) RETURN labels(n) AS c0, count(*) AS c1", "MATCH (n:N) RETURN size(labels(n)) AS c0",
      "MATCH (n:N) RETURN size(keys(n)) AS c0, count(*) AS c1", "MATCH (n:N) WHERE n.i IS NOT NULL RETURN count(n.i) AS c0", "MATCH (n:N) RETURN coalesce(n.i, n.f, -1) AS c0, count(*) AS c1", "MATCH (n:N) RETURN n.id AS c0, properties(n).g AS c1",
      "MATCH (a:N)-[r:R]->(b:N) RETURN properties(r).w AS c0, count(*) AS c1", "MATCH (n:N) RETURN n.nope AS c0, count(*) AS c1", "MATCH (n:N) WHERE n.nope IS NULL RETURN count(*) AS c0", "MATCH (n:N) WHERE n.nope = 1 RETURN count(*) AS c0",
      "MATCH (n:N) RETURN n.id AS c0, n['g'] AS c1", "MATCH (n:N) RETURN exists(n.i) AS c0, count(*) AS c1"]))
def s_pathfn():
    k = rnd.randrange(300); k2 = rnd.randrange(300)
    add("s_pathfn", C(["MATCH p = (a:N)-[:R]->(b:N) RETURN length(p) AS c0, count(*) AS c1", f"MATCH p = (a:N {{id: {k}}})-[:R*1..3]->(b:N) RETURN length(p) AS c0, count(*) AS c1", f"MATCH p = (a:N {{id: {k}}})-[:R*1..3]-(b:N) RETURN length(p) AS c0, count(DISTINCT b.id) AS c1",
      f"MATCH p = (a:N {{id: {k}}})-[:R*1..2]->(b:N) RETURN size(nodes(p)) AS c0, size(relationships(p)) AS c1, count(*) AS c2", f"MATCH p = shortestPath((a:N {{id: {k}}})-[:R*..6]->(b:N {{id: {k2}}})) RETURN length(p) AS c0",
      f"MATCH p = shortestPath((a:N {{id: {k}}})-[:R*..6]-(b:N {{id: {k2}}})) RETURN length(p) AS c0", f"MATCH (a:N {{id: {k}}})-[r:R*1..2]->(b:N) RETURN size(r) AS c0, count(*) AS c1", f"MATCH (a:N {{id: {k}}})-[r:R*1..2]->(b:N) WHERE all(x IN r WHERE x.w > 0) RETURN count(*) AS c0",
      "MATCH (a:N)-[:R*0..1]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[:R*0..0]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[:R*2]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[:R*..2]->(b:N) RETURN count(*) AS c0",
      "MATCH p = (a:N)-[:R]->(b:N)-[:R]->(c:N) RETURN count(DISTINCT p) AS c0", "MATCH p = (a:N)-[:R]-(b:N) RETURN count(DISTINCT p) AS c0", "MATCH p = (a:N)-[:R]->(a) RETURN length(p) AS c0, count(*) AS c1"]))
def s_str2():
    e = C(["n.s =~ 'a.*'", "n.s =~ '.*b'", "n.s =~ ''", "'x' + n.s", "n.s + n.s", "n.s CONTAINS ''", "n.s STARTS WITH ''", "n.s ENDS WITH ''", "n.s STARTS WITH n.s", "n.s CONTAINS n.s", "'' CONTAINS ''", "ltrim(n.s)", "rtrim(n.s)", "trim(n.s)", "substring(n.s, 5)", "substring(n.s, 0, 0)", "substring(n.s, 1, 100)",
       "size(n.s)", "reverse(n.s)", "left(n.s, 1)", "right(n.s, 1)", "left(n.s, 0)", "toUpper(n.s) = toUpper('ü')", "toLower('ÄÖ')", "toUpper('straße')", "size('日本語')", "size('🙂')", "substring('日本語', 1, 1)", "reverse('日本語')", "split(n.s, 'a')", "replace(n.s, '', '-')", "replace(n.s, 'a', '')",
       "n.s < n.s + 'a'", "n.s IS NULL", "n.s = ''", "size(n.s) = 0", "toString(n.s)", "n.s + toString(n.g)", "lower(n.s)", "upper(n.s)", "n.s CONTAINS 'ü'", "n.s STARTS WITH 'Ü'", "toLower(n.s) CONTAINS 'ünï'", "ltrim('  a ')", "trim(' \t a \n')", "left('abc', -1)"])
    add("s_str2", f"MATCH (n:N){where(p=.2)} RETURN {cols(['n.id', e])}")
def s_count_sub():
    add("s_count_sub", C(["MATCH (a:N) RETURN a.id AS c0, COUNT { (a)-[:R]->() } AS c1", "MATCH (a:N) WHERE COUNT { (a)-[:R]->() } > 2 RETURN count(*) AS c0", "MATCH (a:N) RETURN a.id AS c0, size([(a)-[:R]->(b) | b.id]) AS c1",
      "MATCH (a:N) WHERE EXISTS { (a)-[:R]->(b:N) WHERE b.i > 3 } RETURN count(*) AS c0", "MATCH (a:N) WHERE NOT EXISTS { (a)-[:R]->() } RETURN count(*) AS c0", "MATCH (a:N) WHERE EXISTS { (a)-[:R]->(a) } RETURN a.id AS c0", "MATCH (a:N) WHERE (a)-[:R]->() AND (a)<-[:R]-() RETURN count(*) AS c0",
      "MATCH (a:N) WHERE (a)-[:R]->(:N {g: 1}) RETURN count(*) AS c0", "MATCH (a:N) WHERE NOT (a)-[:R]->(:N {g: 1}) RETURN count(*) AS c0", "MATCH (a:N) WHERE a.i > 2 AND (a)-[:R2]-() RETURN count(*) AS c0", "MATCH (a:N) WHERE EXISTS { MATCH (a)-[r:R]->(b:N) WHERE r.w > 2 AND b.g = a.g } RETURN count(*) AS c0",
      "MATCH (a:N) WHERE EXISTS { MATCH (a)-[:R]->(b:N)-[:R]->(c:N) WHERE c.id = a.id } RETURN count(*) AS c0"]))
def s_inline_props():
    add("s_inline_props", C(["MATCH (n:N {g: 1, b: true}) RETURN count(*) AS c0", "MATCH (n:N {s: ''}) RETURN n.id AS c0", "MATCH (n:N {i: 2}) RETURN count(*) AS c0", "MATCH (n:N {f: 2}) RETURN count(*) AS c0", "MATCH (n:N {i: null}) RETURN count(*) AS c0", "MATCH (n:N {f: 2.0}) RETURN n.id AS c0",
      "MATCH (n:N {li: [1]}) RETURN count(*) AS c0", "MATCH (n:N {li: []}) RETURN count(*) AS c0", "MATCH (a:N)-[r:R {w: 3}]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[r:R {t: ''}]->(b:N) RETURN count(*) AS c0", "MATCH (a:N)-[r:R {w: 3, t: 'x'}]-(b:N) RETURN count(*) AS c0",
      "MATCH (a:N {g: 1})-[:R]->(b:N {g: 2}) RETURN count(*) AS c0", "MATCH (a:N {s: 'abc'})-[:R*1..2]->(b:N {b: true}) RETURN count(DISTINCT b.id) AS c0", "MATCH (n:N {s: 'ünïcödé'}) RETURN count(*) AS c0", "MATCH (n:N {s: '日本語'}) RETURN count(*) AS c0"]))
def s_order_nulls():
    x = C(["n.i", "n.f", "n.s", "n.b", "n.li", "n.i + n.f", "toUpper(n.s)", "size(n.li)", "coalesce(n.i, 99)"]); d = C(["", " DESC"])
    add("s_order_nulls", f"MATCH (n:N) RETURN n.id AS c0, {x} AS c1 ORDER BY {x}{d}, n.id{C(['', ' LIMIT 20', ' SKIP 5 LIMIT 20'])}", True)
def s_union2():
    add("s_union2", C(["RETURN 1 AS c0 UNION RETURN 1.0 AS c0", "MATCH (n:N) WHERE n.g = 0 RETURN n.i AS c0 UNION ALL MATCH (n:N) WHERE n.g = 1 RETURN n.i AS c0", "MATCH (n:N) WHERE n.g = 0 RETURN n.i AS c0 UNION MATCH (n:N) WHERE n.g = 1 RETURN n.i AS c0",
      "MATCH (n:N) RETURN n.g AS c0 UNION MATCH (m:N) RETURN m.g AS c0", "MATCH (a:N)-[:R]->(b:N) RETURN a.id AS c0 UNION MATCH (a:N)<-[:R]-(b:N) RETURN a.id AS c0"]))
SEM = [(s_samevar, 5), (s_multi, 5), (s_listpred, 3), (s_listwhere, 3), (s_reduce, 1), (s_inlist, 3), (s_xor, 2), (s_arith, 5), (s_cmp, 3), (s_agg2, 6), (s_distinct2, 2), (s_optional2, 4), (s_with2, 4),
       (s_skiplimit, 2), (s_funcs, 3), (s_pathfn, 4), (s_str2, 6), (s_count_sub, 3), (s_inline_props, 2), (s_order_nulls, 4), (s_union2, 1)]

# ---------------- family 3: indexed-id / plan-shape probes
def x_idx():
    k, k2 = rnd.randrange(300), rnd.randrange(300); p = pid(); p2 = pid()
    kv = C([str(k), f"{k}.0", f"{k}.5", "'" + str(k) + "'", "null", "-1", "true", "999999999999"])
    pv = C([str(p), f"{p}.0", f"{p}.5", "'" + str(p) + "'", "null"])
    c = C([f"MATCH (n:N) WHERE n.id = {kv} RETURN n.id AS c0, n.s AS c1", f"MATCH (n:N {{id: {kv}}}) RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id IN [{k}, {k2}, {k}.0, null] RETURN n.id AS c0",
      f"MATCH (n:N) WHERE n.id IN [{k}, {k2}] AND n.g {C(OPS)} {rnd.randrange(5)} RETURN n.id AS c0", f"MATCH (n:N) WHERE n.id {C(OPS)} {kv} RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id > {min(k,k2)} AND n.id <= {max(k,k2)} RETURN count(*) AS c0, sum(n.g) AS c1",
      f"MATCH (n:N) WHERE n.id = {k} OR n.id = {k2} RETURN n.id AS c0", f"MATCH (n:N) WHERE n.id = {k} OR n.i = {ik()} RETURN count(*) AS c0", f"MATCH (n:N) WHERE NOT n.id = {k} RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id <> {k} AND n.id <> {k2} RETURN count(*) AS c0",
      f"MATCH (n:N) WHERE n.id = {k} AND n.i IS NULL RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id = {k} AND n.i IS NOT NULL RETURN n.i AS c0", f"MATCH (n:N) WHERE n.id = {k} XOR n.g = 1 RETURN count(*) AS c0",
      f"MATCH (n:N) WHERE n.id IN range({min(k,k2)}, {max(k,k2)}) RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id IN [] RETURN count(*) AS c0", f"MATCH (n:N) WHERE n.id < {k} RETURN n.id AS c0 ORDER BY n.id DESC LIMIT 3",
      f"MATCH (n:N) WHERE n.id >= {k} RETURN n.id AS c0 ORDER BY n.id LIMIT 4", f"MATCH (n:N) RETURN n.id AS c0 ORDER BY n.id DESC LIMIT {rnd.randrange(1,5)}", f"MATCH (n:N) RETURN max(n.id) AS c0, min(n.id) AS c1",
      f"MATCH (a:N {{id: {k}}})-[r:R]->(b:N) RETURN b.id AS c0, r.w AS c1", f"MATCH (a:N {{id: {k}}})-[r:R]-(b:N {{id: {k2}}}) RETURN count(*) AS c0", f"MATCH (a:N {{id: {k}}}), (b:N {{id: {k2}}}) RETURN a.id AS c0, b.id AS c1",
      f"MATCH (a:N {{id: {k}}})-[:R]->(b:N)-[:R]->(c:N {{id: {k2}}}) RETURN count(*) AS c0", f"MATCH (a:N)-[:R]->(b:N {{id: {k}}}) RETURN a.id AS c0", f"MATCH (a:N) WHERE a.id = {k} OPTIONAL MATCH (a)-[:R]->(b:N) RETURN count(b) AS c0",
      f"MATCH (a:N {{id: {k}}}) RETURN a.id AS c0, a.id + 1 AS c1, a.id * 2 AS c2", f"MATCH (p:Person) WHERE p.id = {pv} RETURN p.id AS c0, p.firstName AS c1", f"MATCH (p:Person) WHERE p.id IN [{p}, {p2}] RETURN p.id AS c0, p.age AS c1",
      f"MATCH (p:Person) WHERE p.id > {p} RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.id <= {p} AND p.id > {min(p,p2)} RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.id >= {p} RETURN p.id AS c0 ORDER BY p.id LIMIT 5",
      f"MATCH (p:Person) WHERE p.id < {p} RETURN p.id AS c0 ORDER BY p.id DESC SKIP 2 LIMIT 3", f"MATCH (p:Person {{id: {p}}})-[:KNOWS]-(q:Person) WHERE q.id > {p2} RETURN count(*) AS c0", f"MATCH (p:Person {{id: {p}}})-[k:KNOWS]->(q:Person) RETURN q.id AS c0, k.since AS c1",
      f"MATCH (p:Person) WHERE p.id = {p} OR p.id = {p2} RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.id <> {p} RETURN count(*) AS c0", f"MATCH (a:Person {{id: {p}}}), (b:Person {{id: {p2}}}) RETURN count(*) AS c0",
      f"MATCH (a:Person {{id: {p}}})-[:KNOWS*1..2]-(b:Person {{id: {p2}}}) RETURN count(*) AS c0", f"MATCH (a:Person)-[:KNOWS]->(b:Person) WHERE a.id = {p} AND b.id = {p2} RETURN count(*) AS c0",
      f"MATCH (p:Person) WHERE p.id IN [{p}, null] RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.id = {p}.0 RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.age = {rnd.randrange(15,70)} AND p.gender = 'male' RETURN count(*) AS c0",
      f"MATCH (p:Person) WHERE p.age {C(OPS)} {rnd.randrange(15,70)}.5 RETURN count(*) AS c0", f"MATCH (p:Person) WHERE p.city = {rnd.randrange(1,1500)} RETURN count(*) AS c0", f"MATCH (a:Person)-[k:KNOWS]->(b:Person) WHERE k.since = {rnd.randrange(2010,2013)} RETURN count(*) AS c0",
      f"MATCH (a:Person {{id: {p}}})-[:KNOWS]-(b)-[:KNOWS]-(c) WHERE c.id <> a.id RETURN count(DISTINCT c) AS c0", f"MATCH (a:Person {{id: {p}}})-[:KNOWS]-(b)-[:KNOWS]-(c) RETURN count(*) AS c0, count(DISTINCT c.id) AS c1",
      f"MATCH (a:Person {{id: {p}}})-[:KNOWS]->(a) RETURN count(*) AS c0", "MATCH (a:Person)-[r:KNOWS]->(a) RETURN count(*) AS c0", "MATCH (a:Person)-[r:KNOWS]->(a) RETURN a.id AS c0, count(*) AS c1", "MATCH (a:Person)-[r:KNOWS]-(a) RETURN count(*) AS c0"])
    add("x_idx", c)
def x_samevar_agg():
    pat = C(["(a:N)-[r:R]->(a)", "(a:N)<-[r:R]-(a)", "(a:N)-[r:R2]->(a)", "(a:N)-[r:R]-(a)", "(a)-[r:R]->(a)", "(a:N)-[r]->(a)"])
    ag = C(["count(*)", "count(r)", "sum(r.w)", "collect(r.w)", "count(DISTINCT a)", "min(a.i)", "avg(r.w)", "max(r.t)"])
    key = C(["a.id", "a.g", "a.s", "a.b", "r.w", "a.id, a.g"]); ks = [x.strip() for x in key.split(",")]
    if "r." in key and "r:" not in pat: key = "a.id"; ks = ["a.id"]
    if "r.w" in ag or "r.t" in ag:
        if pat.endswith("[r]->(a)"): ag = "count(*)"
    add("x_samevar_agg", f"MATCH {pat}{where('a', p=.3)} RETURN {cols(ks + [ag])}")
def x_rel_uniq():
    c = C(["MATCH (a:N)-[r1:R]->(b:N)<-[r2:R]-(c:N) WHERE a.id = c.id RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N)<-[r2:R]-(c:N) WHERE a = c RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]-(b:N)-[r2:R]-(c:N) WHERE a = c RETURN count(*) AS c0",
      "MATCH (a:N)-[r1:R]->(b:N), (a)-[r2:R]->(b) RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N) MATCH (a)-[r2:R]->(b) RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N) MATCH (a)-[r2:R]->(b) WHERE r1 = r2 RETURN count(*) AS c0",
      "MATCH (a:N)-[r1:R]->(b:N)-[r2:R]->(c:N)-[r3:R]->(d:N) WHERE a = d RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]-(b:N)-[r2:R]-(c:N) WHERE r1 = r2 RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]-(b:N)-[r2:R]-(c:N) WHERE r1 <> r2 RETURN count(*) AS c0",
      "MATCH (a:N)-[r1:R]-(b:N) WITH a, b, count(r1) AS k WHERE k > 1 RETURN count(*) AS c0", "MATCH (a:N)-[r:R]->(b:N) WHERE a <> b RETURN count(DISTINCT r) AS c0", "MATCH (a:N)-[r:R]->(b:N) RETURN count(DISTINCT r) AS c0", "MATCH (a:N)-[r:R]-(b:N) RETURN count(DISTINCT r) AS c0",
      "MATCH (a:N)-[r1:R]->(b:N) MATCH (b)-[r2:R]->(c:N) WHERE r1 <> r2 RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N)-[r2:R]->(c:N) RETURN count(*) AS c0", "MATCH (a:N)-[r1:R]->(b:N) MATCH (b)-[r2:R]->(c:N) RETURN count(*) AS c0",
      "MATCH (a:N)-[:R]->(b:N)-[:R]->(a) RETURN count(DISTINCT a.id) AS c0", "MATCH (a:N)-[:R]->(b:N), (b)-[:R]->(c:N), (c)-[:R]->(a) RETURN count(*) AS c0", "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N)-[:R]->(a) RETURN count(*) AS c0"])
    add("x_rel_uniq", c)
X = [(x_idx, 12), (x_samevar_agg, 4), (x_rel_uniq, 1)]

# ---------------- family 4: pattern shapes x grouped/aggregated returns (optimizer shortcuts)
def y_shapes():
    rel = C(["R", "R", "R2"]); k = rnd.randrange(300); k2 = rnd.randrange(300)
    shapes = [  # (pattern, node vars, rel vars)
      (f"(a:N)-[r:{rel}]->(b:N)", "ab", "r"), (f"(a:N)<-[r:{rel}]-(b:N)", "ab", "r"), (f"(a:N)-[r:{rel}]-(b:N)", "ab", "r"), (f"(a:N)-[r:{rel}]->(a)", "a", "r"), (f"(a:N)-[r:{rel}]-(a)", "a", "r"),
      (f"(a:N)-[r1:{rel}]->(b:N)<-[r2:{rel}]-(a)", "ab", "r1"), (f"(a:N)-[r1:{rel}]->(b:N)-[r2:{rel}]->(a)", "ab", "r1"), (f"(a:N)-[r1:{rel}]->(b:N)-[r2:{rel}]->(c:N)", "abc", "r1"),
      (f"(a:N)-[r1:{rel}]->(b:N)-[r2:{rel}]->(c:N)-[r3:{rel}]->(a)", "abc", "r1"), (f"(a:N)-[r1:{rel}]->(b:N), (a)-[r2:{rel}]->(b)", "ab", "r1"), (f"(a:N)-[r1:{rel}]->(b:N), (b)-[r2:{rel}]->(a)", "ab", "r1"),
      (f"(a:N)-[r:{rel}]->(b:N {{id: {k}}})", "ab", "r"), (f"(a:N {{id: {k}}})-[r:{rel}]->(b:N)", "ab", "r"), (f"(a:N)-[r:{rel}]->(b:N)-[r2:{rel}]->(b)", "ab", "r"), (f"(a:N)-[:{rel}*1..2]->(a)", "a", None),
      (f"(a:N)-[:{rel}*1..2]->(b:N)", "ab", None), (f"(a:N)-[:{rel}*2..2]-(b:N)", "ab", None), (f"(a)-[r]->(b)", "ab", "r"), (f"(a)-[r]-(a)", "a", "r"), (f"(a:N)-[r:{rel}]->(b:N), (c:N)-[r2:{rel}]->(b)", "abc", "r"),
      (f"(a:N)-[r:{rel}]->(b:N), (c:N)-[r2:{rel}]->(d:N)", "abcd", "r"), (f"(a:N)-[r1:{rel}]->(b:N) MATCH (b)-[r2:{rel}]->(a)", "ab", "r1"), (f"(a:N)-[r1:{rel}]->(b:N) MATCH (a)-[r2:{rel}]->(b)", "ab", "r1")]
    pat, nv, rv = C(shapes)
    n1 = nv[0]; n2 = nv[-1]
    keys = [f"{n1}.id", f"{n1}.g", f"{n2}.g", f"{n1}.b", f"{n1}.s", f"{n2}.id", f"{n1}.id, {n2}.id"]
    ags = ["count(*)", f"count(DISTINCT {n2})", f"count(DISTINCT {n2}.id)", f"sum({n2}.g)", f"max({n2}.id)", f"collect({n2}.g)", f"count({n2}.i)", f"avg({n2}.f)"]
    if rv: ags += [f"count({rv})", f"count(DISTINCT {rv})", f"sum({rv}.w)" if rel == "R" else "count(*)", f"collect({rv}.w)" if rel == "R" else "count(*)"]
    key = C(keys); ag = C(ags)
    w = ""
    if rnd.random() < .3: w = f" WHERE {n1}.id {C(OPS)} {rnd.randrange(300)}"
    elif rnd.random() < .15 and len(nv) > 1: w = f" WHERE {n1} <> {n2}"
    elif rnd.random() < .1 and len(nv) > 1: w = f" WHERE {n1}.id <> {n2}.id"
    tail = C(["", "", " ORDER BY c0, c1 LIMIT 7", " ORDER BY c1 DESC, c0 LIMIT 5"])
    ks = [x.strip() for x in key.split(",")]
    cs = cols(ks + [ag]); ordered = bool(tail)
    if tail and len(ks) == 2: tail = " ORDER BY c0, c1, c2 LIMIT 7"
    if tail and len(ks) == 1 and "DESC" not in tail: tail = " ORDER BY c0, c1 LIMIT 7"
    if tail and (ag.startswith("collect") ): tail = ""; ordered = False
    mt = f"MATCH {pat}" if not pat.endswith("MATCH (b)-[r2:%s]->(a)" % rel) and "MATCH" not in pat else pat
    opt = rnd.random() < .12
    q = f"{'OPTIONAL ' if False else ''}MATCH {pat}{w} RETURN {cs}{tail}" if "MATCH" not in pat else f"MATCH {pat}{w} RETURN {cs}{tail}"
    if tail: ordered = True
    Q.append(("y_shapes", q, ordered))
Y = [(y_shapes, 1)]

T = [(t_scan, 2), (t_count, 3), (t_proj, 4), (t_expr, 9), (t_agg_global, 5), (t_agg_group, 6), (t_distinct, 3), (t_order, 5), (t_order_alias, 3), (t_hop1, 6), (t_hop1_agg, 5),
     (t_hop2, 5), (t_hop3, 2), (t_optional, 5), (t_with, 4), (t_unwind, 4), (t_case, 2), (t_varlen, 5), (t_varlen_all, 2), (t_ret_node, 1), (t_selfloop, 1), (t_union, 1),
     (t_nullsem, 2), (t_mixed_cmp, 1), (t_agg_empty, 1), (t_agg_order, 2),
     (l_nb, 3), (l_hop2, 3), (l_hop3, 1), (l_varlen, 3), (l_agg, 3), (l_str, 2), (l_degree, 1), (l_top, 1), (l_since, 2), (l_tri, 1), (l_opt, 1), (l_same, 1), (l_order, 2)]
MODE = sys.argv[5] if len(sys.argv) > 5 else 'base'
PRE = {'sem': 's', 'x': 'x', 'y': 'y'}.get(MODE, 'q')
pool = [f for f, w in ({'sem': SEM, 'x': X, 'y': Y}.get(MODE, T)) for _ in range(w)]
seen = set()
tries = 0
while len(Q) < COUNT and tries < COUNT * 6:
    tries += 1; n0 = len(Q); C(pool)()
    if len(Q) > n0:
        if Q[-1][1] in seen: Q.pop()
        else: seen.add(Q[-1][1])
with open(OUT, "w", encoding="utf-8") as o:
    for i, (t, q, ordered) in enumerate(Q):
        o.write(json.dumps({"id": f"{PRE}{i:05d}", "tmpl": t, "q": q, "ordered": ordered}, ensure_ascii=False) + "\n")
print("queries", len(Q))
