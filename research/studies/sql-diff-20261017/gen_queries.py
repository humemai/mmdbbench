#!/usr/bin/env python3
"""gen_queries.py DATA.json OUT.jsonl N SEED   -> {"id","tmpl","q" (ArcadeDB SQL),"s" (DuckDB+SQLite SQL),"ordered"}"""
import json, random, sys
data = json.load(open(sys.argv[1])); N = int(sys.argv[3]); rnd = random.Random(int(sys.argv[4]))
T = data["T"]
def vals(c): return sorted({r[c] for r in T if r[c] is not None and not isinstance(r[c], bool)}, key=repr)
V = {c: vals(c) for c in "i l d s g".split()}
ICOLS = ["i", "g", "id"]
def la(s): return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"      # ArcadeDB literal
def ls(s): return "'" + s.replace("'", "''") + "'"                              # standard literal
def S(a, s=None): return (a, a if s is None else s)
def lit_s(v): return (la(v), ls(v))
def dl(p):   # ArcadeDB LIKE dialect -> standard LIKE ... ESCAPE '\'
    o = []
    for c in p:
        if c == "%": o.append("%")
        elif c == "?": o.append("_")
        elif c == "_": o.append("\\_")
        else: o.append(c)
    return "".join(o)
def AND(*p): return ("(" + " AND ".join(x[0] for x in p) + ")", "(" + " AND ".join(x[1] for x in p) + ")")
def OR(*p): return ("(" + " OR ".join(x[0] for x in p) + ")", "(" + " OR ".join(x[1] for x in p) + ")")
def NOT(p): return ("NOT (" + p[0] + ")", "NOT (" + p[1] + ")")
RAW = [False]   # True inside the dedicated null_* templates: no IS NOT NULL guards around arithmetic / length()
def G(cols, atom):
    """ArcadeDB computes NULL + 1 as 1, -NULL as 0, NULL.length() as 0: guard such atoms so the main sample does not repeat that group; null_* templates use RAW."""
    if RAW[0]: return atom
    return AND(*([S(f"{c} IS NOT NULL") for c in cols] + [atom]))
def pick_i(col):
    if rnd.random() < 0.85 and V[col if col in V else "i"]: return rnd.choice(V[col if col in V else "i"])
    return rnd.choice([0, 1, -1, 5, 100, -100, 2147483647, -2147483648, 3])
CMP = ["=", "<>", "<", "<=", ">", ">="]
def ilist(col, nulls):
    xs = [str(pick_i(col)) for _ in range(rnd.randint(1, 5))]
    if nulls: xs.insert(rnd.randint(0, len(xs)), "null")
    return ", ".join(xs)
def atom_int(col):
    k = rnd.random(); lit = pick_i(col)
    if k < 0.35: return S(f"{col} {rnd.choice(CMP)} {lit}")
    if k < 0.45: return S(f"{col} IS {'NOT ' if rnd.random() < .5 else ''}NULL")
    if k < 0.58: return S(f"{col} {'NOT ' if rnd.random() < .4 else ''}IN ({ilist(col, rnd.random() < .3)})")
    if k < 0.68:
        a, b = sorted([pick_i(col), pick_i(col)]); a, b = (b, a) if rnd.random() < 0.1 else (a, b)
        return S(f"{col} {'NOT ' if rnd.random() < .3 else ''}BETWEEN {a} AND {b}")
    if k < 0.78: return G([col], S(f"({col} {rnd.choice(['+', '-', '*'])} {rnd.randint(-3, 5)}) {rnd.choice(CMP)} {rnd.randint(-10, 10)}"))
    if k < 0.83: return G([col], S(f"{col} % {rnd.randint(2, 5)} {rnd.choice(CMP)} {rnd.randint(-2, 3)}"))
    if k < 0.88: return S(f"{col} {rnd.choice(CMP)} {rnd.choice(['i', 'g', 'id', 'l'])}")
    if k < 0.93: return S(f"{col} {rnd.choice(CMP)} {rnd.choice([0.5, 1.0, -0.5, 1.5, 2.0, 0.0])}")
    if k < 0.96: return G([col], S(f"-{col} {rnd.choice(CMP)} {rnd.randint(-5, 5)}"))
    return S(f"{col} = {col}" if rnd.random() < .5 else f"{col} <> {col}")
LL = [0, 1, -1, 2**53, 2**53 + 1, 2**53 - 1, -2**53, -2**53 - 1, 2**62, 2**63 - 1, -2**63 + 1, 2**31, 50, -50, 1000000007]
def atom_l():
    k = rnd.random(); lit = rnd.choice(LL)
    if k < 0.45: return S(f"l {rnd.choice(CMP)} {lit}")
    if k < 0.55: return S(f"l IS {'NOT ' if rnd.random() < .5 else ''}NULL")
    if k < 0.7: return S(f"l {'NOT ' if rnd.random() < .4 else ''}IN ({', '.join(str(rnd.choice(LL)) for _ in range(rnd.randint(1, 4)))}{', null' if rnd.random() < .25 else ''})")
    if k < 0.85:
        a, b = sorted([rnd.choice(LL), rnd.choice(LL)]); return S(f"l BETWEEN {a} AND {b}")
    if k < 0.93: return S(f"l {rnd.choice(CMP)} {rnd.choice([0.5, 1.5, 9007199254740992.0, 1e18])}")
    return S(f"l {rnd.choice(CMP)} i")
def dlit(): return rnd.choice([0.0, 0.5, -0.5, 1.5, 1.0, 2.0, 0.1, 0.2, 0.3, -2.25, 1e10, 3.14159, 100.0, 0.75]) if rnd.random() < .6 else round(rnd.uniform(-100, 100), 1)
def atom_d():
    k = rnd.random()
    if k < 0.4: return S(f"d {rnd.choice(CMP)} {dlit()}")
    if k < 0.5: return S(f"d IS {'NOT ' if rnd.random() < .5 else ''}NULL")
    if k < 0.6: return S(f"d {'NOT ' if rnd.random() < .4 else ''}IN ({', '.join(str(dlit()) for _ in range(rnd.randint(1, 4)))}{', null' if rnd.random() < .25 else ''})")
    if k < 0.7:
        a, b = sorted([dlit(), dlit()]); return S(f"d BETWEEN {a} AND {b}")
    if k < 0.8: return G(["d", "i"], S(f"d + i {rnd.choice(CMP)} {dlit()}"))
    if k < 0.87: return G(["d"], S(f"d * {rnd.choice([2, 3, -1, 0.5])} {rnd.choice(CMP)} {dlit()}"))
    if k < 0.93: return G(["d", "i"], S(f"d / (i * i + 1) {rnd.choice(CMP)} {rnd.choice([0, 0.25, 1, -1, 5])}"))
    return S(f"d {rnd.choice(CMP)} {rnd.choice(['i', 'g', 'l'])}")
def spat():
    v = rnd.choice(V["s"]) if rnd.random() < 0.8 else rnd.choice(["a", "ab", "", "A"])
    if "\\" in v: v = "ab"
    k = rnd.random()
    if k < 0.2: return v + "%"
    if k < 0.35: return "%" + v
    if k < 0.5: return "%" + v[:rnd.randint(0, 2)] + "%"
    if k < 0.6: return v
    if k < 0.7 and v: i = rnd.randrange(len(v)); return v[:i] + "?" + v[i + 1:]
    if k < 0.78: return v[:1] + "_" + v[2:] if v else "_"
    if k < 0.85: return "%" + "?" + "%"
    if k < 0.9: return "?" * rnd.randint(0, 3)
    if k < 0.95: return "%" + rnd.choice(["_", "?", "%"]) + "%"
    return v[:1] + "%" + v[-1:]
def atom_s():
    k = rnd.random(); v = rnd.choice(V["s"]) if rnd.random() < 0.85 else rnd.choice(["", "a", "zzz", "Ab"])
    L = lit_s(v)
    if k < 0.28: return (f"s {rnd.choice(CMP)} {L[0]}", f"s {rnd.choice(CMP)} {L[1]}") if False else (lambda op: (f"s {op} {L[0]}", f"s {op} {L[1]}"))(rnd.choice(CMP))
    if k < 0.36: return S(f"s IS {'NOT ' if rnd.random() < .5 else ''}NULL")
    if k < 0.46:
        xs = [lit_s(rnd.choice(V["s"])) for _ in range(rnd.randint(1, 4))]
        if rnd.random() < .25: xs.insert(0, S("null"))
        n = "NOT " if rnd.random() < .4 else ""
        return (f"s {n}IN ({', '.join(x[0] for x in xs)})", f"s {n}IN ({', '.join(x[1] for x in xs)})")
    if k < 0.52:
        a, b = sorted([lit_s(rnd.choice(V["s"])), lit_s(rnd.choice(V["s"]))], key=lambda t: t[1]); n = "NOT " if rnd.random() < .3 else ""
        return (f"s {n}BETWEEN {a[0]} AND {b[0]}", f"s {n}BETWEEN {a[1]} AND {b[1]}")
    if k < 0.86:
        p = spat(); n = "NOT " if (RAW[0] and rnd.random() < .5) else ""
        return (f"s {n}LIKE {la(p)}", f"s {n}LIKE {ls(dl(p))} ESCAPE '\\'")
    if k < 0.9: return (f"s.toUpperCase() = {la(v.upper())}", f"upper(s) = {ls(v.upper())}")
    if k < 0.93: return G(["s"], (lambda op, n: (f"s.length() {op} {n}", f"length(s) {op} {n}"))(rnd.choice(CMP), rnd.randint(0, 4)))
    if k < 0.95: return (lambda a, b: (f"s.substring({a}, {b}) = {la(v[a:b])}", f"substr(s, {a + 1}, {b - a}) = {ls(v[a:b])}"))(0, min(len(v), rnd.randint(0, 3)))
    if k < 0.97: return (f"s.trim() = {la(v.strip())}", f"trim(s) = {ls(v.strip())}")
    return (f"s.toLowerCase() = {la(v.lower())}", f"lower(s) = {ls(v.lower())}")
def atom_b():
    k = rnd.random()
    if k < 0.5: return S(f"b = {rnd.choice(['true', 'false'])}")
    if k < 0.65: return S(f"b <> {rnd.choice(['true', 'false'])}")
    if k < 0.8: return S(f"b IS {'NOT ' if rnd.random() < .5 else ''}NULL")
    return NOT(S(f"b = {rnd.choice(['true', 'false'])}"))
def atom():
    r = rnd.random()
    if r < 0.30: return atom_int(rnd.choice(["i", "i", "g", "id"]))
    if r < 0.42: return atom_l()
    if r < 0.54: return atom_d()
    if r < 0.82: return atom_s()
    return atom_b()
def pred(depth=0):
    r = rnd.random()
    if depth >= 2 or r < 0.42: return atom()
    if r < 0.66: return AND(pred(depth + 1), pred(depth + 1)) if rnd.random() < .8 else AND(pred(depth + 1), pred(depth + 1), pred(depth + 1))
    if r < 0.86: return OR(pred(depth + 1), pred(depth + 1))
    for _ in range(20):
        p = pred(depth + 1)
        if RAW[0] or "LIKE" not in p[0]: return NOT(p)
    return NOT(S("i = 1"))
def where(simple=0.35):
    if rnd.random() < 0.08: return ("", "")
    p = atom() if rnd.random() < simple else pred()
    return (" WHERE " + p[0], " WHERE " + p[1])
ANYCOL = ["i", "l", "d", "s", "b", "g", "id"]
def cnt_expr():
    c = rnd.choice(ANYCOL); k = rnd.random()
    if k < 0.3: return S("count(*)")
    if k < 0.55: return S(f"count({c})")
    if k < 0.7: return S(f"count(DISTINCT {c})")
    if k < 0.8: return S(f"sum({rnd.choice(['i', 'g', 'd'])})")
    if k < 0.88: return S(f"avg({rnd.choice(['i', 'g', 'd'])})")
    if k < 0.94: return S(f"min({rnd.choice(ANYCOL)})")
    return S(f"max({rnd.choice(ANYCOL)})")
def numexpr():
    e, cols = numexpr0()
    return (e if RAW[0] else e, cols)
def numexpr0():
    k = rnd.random()
    c = [("i + 1",), ("i * 2 - g",), ("-i",), ("i % 3",), ("d * 2",), ("d + i",), ("d / (i * i + 1)",), ("i / 2",), ("i / 2.0",), ("(i + 1) * (g - 1)",), ("i * i",), ("abs(i)",), ("abs(d)",), ("coalesce(i, 0)",),
         ("coalesce(d, -1.5)",), ("coalesce(s, 'N')",), ("coalesce(i, g, 99)",), ("d - d",), ("i + l",), ("l - 1",), ("l + 1",), ("i + 2147483647",), ("g * 1000000",), ("i + 0.5",), ("d % 2",), ("i * 1.5",)]
    if k < 0.75:
        x = rnd.choice(c)[0]; cols = [ch for ch in "idlgs" if (ch in x.replace("abs", "").replace("coalesce", "")) and ch not in "s"] if "coalesce" not in x else []
        cols = [ch for ch in ["i", "d", "l", "g"] if ch in x.replace("abs", "").replace("coalesce", "")] if not x.startswith("coalesce") else []
        return S(x), cols
    if k < 0.9:
        p = pred(1); return (f"CASE WHEN {p[0]} THEN 1 WHEN i IS NULL THEN 2 ELSE 3 END", f"CASE WHEN {p[1]} THEN 1 WHEN i IS NULL THEN 2 ELSE 3 END"), []
    f = rnd.choice([("s.toUpperCase()", "upper(s)"), ("s.length()", "length(s)"), ("s.trim()", "trim(s)"), ("s.toLowerCase()", "lower(s)"), ("s.substring(0, 2)", "substr(s, 1, 2)"), ("s.left(2)", "substr(s, 1, 2)"),
                    ("s.indexOf('b')", "(instr(s, 'b') - 1)"), ("s.replace('a', 'x')", "replace(s, 'a', 'x')")])
    return f, ["s"]
def W(w, x): return (w[0], w[1])
TMPL = []
def tm(weight):
    def d(f): TMPL.append((weight, f)); return f
    return d
@tm(14)
def sel_ids():
    w = where(); return "sel_ids", f"SELECT id AS c0 FROM T{w[0]}", f"SELECT id AS c0 FROM T{w[1]}", False
@tm(16)
def cnt():
    w = where(0.55); return "cnt", f"SELECT count(*) AS c0 FROM T{w[0]}", f"SELECT count(*) AS c0 FROM T{w[1]}", False
@tm(4)
def cnt_plain():
    c = rnd.choice(ANYCOL + ["*"]); x = f"SELECT count({c}) AS c0 FROM T"; return "cnt_plain", x, x, False
@tm(10)
def cnt_group():
    g = rnd.choice(["g", "g", "b", "i", "s", "l", "d"]); w = where(0.5); a, b = cnt_expr(), cnt_expr()
    return "agg_group", f"SELECT {g} AS c0, count(*) AS c1, {a[0]} AS c2 FROM T{w[0]} GROUP BY {g}", f"SELECT {g} AS c0, count(*) AS c1, {a[1]} AS c2 FROM T{w[1]} GROUP BY {g}", False
@tm(8)
def cnt_group_only():
    g = rnd.choice(["g", "b", "i", "s", "l"]); w = where(0.6); return "count_group", f"SELECT {g} AS c0, count(*) AS c1 FROM T{w[0]} GROUP BY {g}", f"SELECT {g} AS c0, count(*) AS c1 FROM T{w[1]} GROUP BY {g}", False
@tm(10)
def agg_multi():
    w = where(); es = [cnt_expr() for _ in range(rnd.randint(1, 4))]
    return "agg_multi", "SELECT " + ", ".join(f"{e[0]} AS c{k}" for k, e in enumerate(es)) + f" FROM T{w[0]}", "SELECT " + ", ".join(f"{e[1]} AS c{k}" for k, e in enumerate(es)) + f" FROM T{w[1]}", False
@tm(5)
def having_sub():
    w = where(0.5); g = rnd.choice(["g", "b", "i", "s"]); k = rnd.randint(0, 40); op = rnd.choice(CMP)
    f = lambda w: f"SELECT {g} AS c0, c AS c1 FROM (SELECT {g}, count(*) AS c FROM T{w} GROUP BY {g}) WHERE c {op} {k}"
    return "having_sub", f(w[0]), f(w[1]), False
@tm(5)
def having_sub2():
    w = where(0.5); g = rnd.choice(["g", "b", "s"]); col = rnd.choice(["i", "d", "g"]); op = rnd.choice(CMP); k = rnd.choice([0, 1, 2, -1, 0.5])
    f = lambda w: f"SELECT {g} AS c0, m AS c1 FROM (SELECT {g}, {rnd.choice(['max', 'min', 'sum', 'avg']) if False else 'max'}({col}) AS m FROM T{w} GROUP BY {g}) WHERE m {op} {k}"
    return "having_sub2", f(w[0]), f(w[1]), False
@tm(12)
def order_limit():
    w = where(); c = rnd.choice(["i", "l", "d", "s", "g", "b", "id"]); d1 = rnd.choice(["", " DESC"]); d2 = rnd.choice(["", " DESC"])
    sk = rnd.choice([None, None, 0, 1, 3, 10, 500]); lm = rnd.choice([1, 2, 5, 10, 50, 100, 0])
    oa = f"ORDER BY {c}{d1}, id{d2}" if c != "id" else f"ORDER BY id{d1}"
    return "order_limit", f"SELECT id AS c0 FROM T{w[0]} {oa}{'' if sk is None else f' SKIP {sk}'} LIMIT {lm}", f"SELECT id AS c0 FROM T{w[1]} {oa} LIMIT {lm}{'' if sk is None else f' OFFSET {sk}'}", True
@tm(6)
def order_skip_only():
    w = where(); c = rnd.choice(["i", "d", "s", "id"]); sk = rnd.choice([1, 5, 100, 2990, 5000]); oa = f"ORDER BY {c}, id" if c != "id" else "ORDER BY id"
    return "order_skip", f"SELECT id AS c0 FROM T{w[0]} {oa} SKIP {sk}", f"SELECT id AS c0 FROM T{w[1]} {oa} LIMIT 100000 OFFSET {sk}", True
@tm(8)
def order_all():
    w = where(0.5); c = rnd.choice(["i", "l", "d", "s", "g", "b"]); d1 = rnd.choice(["", " DESC"])
    return "order_all", f"SELECT id AS c0, {c} AS c1 FROM T{w[0]} ORDER BY {c}{d1}, id", f"SELECT id AS c0, {c} AS c1 FROM T{w[1]} ORDER BY {c}{d1}, id", True
@tm(4)
def order_group():
    g = rnd.choice(["g", "b", "s", "i"]); w = where(0.5); d1 = rnd.choice(["", " DESC"]); lm = rnd.choice(["", " LIMIT 3", " LIMIT 1"])
    return "order_group", f"SELECT {g} AS c0, count(*) AS c1 FROM T{w[0]} GROUP BY {g} ORDER BY {g}{d1}{lm}", f"SELECT {g} AS c0, count(*) AS c1 FROM T{w[1]} GROUP BY {g} ORDER BY {g}{d1}{lm}", True
@tm(8)
def distinct():
    w = where(); cs = rnd.sample(["i", "l", "d", "s", "b", "g"], rnd.choice([1, 1, 2]))
    sel = ", ".join(f"{c} AS c{k}" for k, c in enumerate(cs)); return "distinct", f"SELECT DISTINCT {sel} FROM T{w[0]}", f"SELECT DISTINCT {sel} FROM T{w[1]}", False
@tm(5)
def distinct_count_sub():
    w = where(); c = rnd.choice(["i", "s", "g", "d"]); f = lambda w: f"SELECT count(*) AS c0 FROM (SELECT DISTINCT {c} FROM T{w})"
    return "distinct_cnt", f(w[0]), f(w[1]), False
@tm(8)
def minmax():
    w = where(0.6); c = rnd.choice(ANYCOL)
    if rnd.random() < 0.4: g = rnd.choice(["g", "b"]); return "minmax_g", f"SELECT {g} AS c0, min({c}) AS c1, max({c}) AS c2 FROM T{w[0]} GROUP BY {g}", f"SELECT {g} AS c0, min({c}) AS c1, max({c}) AS c2 FROM T{w[1]} GROUP BY {g}", False
    return "minmax", f"SELECT min({c}) AS c0, max({c}) AS c1 FROM T{w[0]}", f"SELECT min({c}) AS c0, max({c}) AS c1 FROM T{w[1]}", False
@tm(10)
def sel_expr():
    w = where(); e, cols = numexpr(); g = "".join(f" AND {c} IS NOT NULL" for c in cols) if not RAW[0] else ""
    w = (w[0] + g if w[0] else (" WHERE " + g[5:] if g else ""), w[1] + g if w[1] else (" WHERE " + g[5:] if g else ""))
    return "sel_expr", f"SELECT id AS c0, {e[0]} AS c1 FROM T{w[0]}", f"SELECT id AS c0, {e[1]} AS c1 FROM T{w[1]}", False
@tm(5)
def agg_expr():
    w = where(0.5); e, cols = numexpr(); a = rnd.choice(["sum", "min", "max", "count"]); g = "".join(f" AND {c} IS NOT NULL" for c in cols)
    w = (w[0] + g if w[0] else (" WHERE " + g[5:] if g else ""), w[1] + g if w[1] else (" WHERE " + g[5:] if g else ""))
    return "agg_expr", f"SELECT {a}({e[0]}) AS c0 FROM T{w[0]}", f"SELECT {a}({e[1]}) AS c0 FROM T{w[1]}", False
@tm(5)
def case_count():
    p = pred(); w = where(0.5); f = lambda i, w: f"SELECT sum(CASE WHEN {p[i]} THEN 1 ELSE 0 END) AS c0, count(*) AS c1 FROM T{w}"
    return "case_sum", f(0, w[0]), f(1, w[1]), False
@tm(5)
def limit_count():
    w = where(); k = rnd.choice([0, 1, 3, 10, 100, 5000]); f = lambda w: f"SELECT count(*) AS c0 FROM (SELECT id FROM T{w} LIMIT {k})"
    return "limit_cnt", f(w[0]), f(w[1]), False
@tm(8)
def sub_in():
    col = rnd.choice(["i", "g", "id", "i"]); n = rnd.choice(["", "NOT "]); sc = rnd.choice(["k", "k", "id"]); wu = rnd.choice(["", " WHERE k IS NOT NULL", f" WHERE k {rnd.choice(CMP)} {rnd.randint(0, 25)}", f" WHERE v {rnd.choice(CMP)} {rnd.choice([0, 1.5, -1])}"])
    w = where(0.6, );
    wh = lambda w, x: (f" WHERE {col} {n}IN (SELECT {sc} FROM U{wu})" + ((" AND " + w[len(" WHERE "):]) if w else ""))
    return "sub_in", f"SELECT id AS c0 FROM T{wh(w[0], 0)}", f"SELECT id AS c0 FROM T{wh(w[1], 0)}", False
@tm(4)
def sub_in_cnt():
    col = rnd.choice(["i", "g"]); n = rnd.choice(["", "NOT "]); f = lambda: f"SELECT count(*) AS c0 FROM T WHERE {col} {n}IN (SELECT {rnd.choice(['i', 'g'])} FROM T WHERE {rnd.choice(['id < 20', 'id > 2990', 'i > 5', 'g = 3', 'i IS NOT NULL AND id < 50'])})"
    x = f(); return "sub_in_self", x, x, False
@tm(6)
def from_sub():
    w = where(); w2 = where(0.8) if rnd.random() < 0.7 else ("", "")
    cols = "id, i, l, d, s, g, b"; f = lambda w, w2: f"SELECT count(*) AS c0 FROM (SELECT {cols} FROM T{w}){w2}"
    return "from_sub", f(w[0], w2[0]), f(w[1], w2[1]), False
@tm(5)
def from_sub_group():
    w = where(); g = rnd.choice(["g", "b", "s"]); f = lambda w: f"SELECT {g} AS c0, count(*) AS c1 FROM (SELECT {g} FROM T{w}) GROUP BY {g}"
    return "from_sub_group", f(w[0]), f(w[1]), False
@tm(6)
def str_fn():
    w = where(0.6); g = " AND s IS NOT NULL"; w = (w[0] + g if w[0] else " WHERE s IS NOT NULL", w[1] + g if w[1] else " WHERE s IS NOT NULL"); f = rnd.choice([("s.toUpperCase()", "upper(s)"), ("s.length()", "length(s)"), ("s.trim()", "trim(s)"), ("s.toLowerCase()", "lower(s)"), ("s.substring(1, 3)", "substr(s, 2, 2)"), ("s.left(1)", "substr(s, 1, 1)"), ("s.indexOf('a')", "(instr(s, 'a') - 1)")])
    return "str_fn", f"SELECT id AS c0, {f[0]} AS c1 FROM T{w[0]}", f"SELECT id AS c0, {f[1]} AS c1 FROM T{w[1]}", False
@tm(5)
def cnt_between_pair():
    col = rnd.choice(["i", "g", "id", "d"]); a = pick_i(col) if col != "d" else dlit(); b = pick_i(col) if col != "d" else dlit()
    x = f"SELECT count(*) AS c0, min({col}) AS c1, max({col}) AS c2 FROM T WHERE {col} >= {a} AND {col} <= {b}"; return "range_agg", x, x, False
@tm(16)
def idx_focus():
    col = rnd.choice(["i", "i", "g", "l", "d", "s", "s", "b", "id"]); at = {"i": lambda: atom_int("i"), "g": lambda: atom_int("g"), "id": lambda: atom_int("id"), "l": atom_l, "d": atom_d, "s": atom_s, "b": atom_b}[col]
    k = rnd.random()
    p = at() if k < 0.5 else AND(at(), at()) if k < 0.7 else OR(at(), at()) if k < 0.85 else NOT(at()) if col not in ("s",) else at()
    shape = rnd.choice(["ids", "cnt", "cntcol", "minmax", "distinct", "group", "ordl", "ordd", "sum"])
    f = lambda w, e: {"ids": f"SELECT id AS c0 FROM T WHERE {w}", "cnt": f"SELECT count(*) AS c0 FROM T WHERE {w}", "cntcol": f"SELECT count({col}) AS c0, count(DISTINCT {col}) AS c1 FROM T WHERE {w}",
                      "minmax": f"SELECT min({col}) AS c0, max({col}) AS c1 FROM T WHERE {w}", "distinct": f"SELECT DISTINCT {col} AS c0 FROM T WHERE {w}", "group": f"SELECT {col} AS c0, count(*) AS c1 FROM T WHERE {w} GROUP BY {col}",
                      "ordl": f"SELECT id AS c0 FROM T WHERE {w} ORDER BY {col}, id {e[0]}", "ordd": f"SELECT id AS c0 FROM T WHERE {w} ORDER BY {col} DESC, id {e[1]}",
                      "sum": f"SELECT sum(i) AS c0, avg(d) AS c1 FROM T WHERE {w}"}[shape]
    lm = rnd.choice([1, 3, 10, 50]); sk = rnd.choice([0, 2, 7]); ea = (f"SKIP {sk} LIMIT {lm}", f"SKIP {sk} LIMIT {lm}"); es = (f"LIMIT {lm} OFFSET {sk}", f"LIMIT {lm} OFFSET {sk}")
    return "idx_focus:" + shape, f(p[0], ea), f(p[1], es), shape.startswith("ord")
def raw(f):
    RAW[0] = True
    try: return f()
    finally: RAW[0] = False
@tm(2)
def not_like():
    p = spat(); n = rnd.choice(["s NOT LIKE {a}", "NOT (s LIKE {a})"]); a = n.format(a=la(p)); b = n.format(a=ls(dl(p)) + " ESCAPE '\\'")
    return "not_like", f"SELECT count(*) AS c0 FROM T WHERE {a}", f"SELECT count(*) AS c0 FROM T WHERE {b}", False
@tm(3)
def null_arith():
    def f():
        w = where(0.7); e, cols = numexpr()
        return "null_arith", f"SELECT id AS c0, {e[0]} AS c1 FROM T{w[0]}", f"SELECT id AS c0, {e[1]} AS c1 FROM T{w[1]}", False
    return raw(f)
@tm(3)
def null_arith_where():
    def f():
        a = rnd.choice([atom_int(rnd.choice(["i", "g"])), atom_d(), atom_l()])
        return "null_arith_w", f"SELECT count(*) AS c0 FROM T{' WHERE ' + a[0]}", f"SELECT count(*) AS c0 FROM T{' WHERE ' + a[1]}", False
    return raw(f)
@tm(4)
def not_in_sub():
    n = rnd.choice(["NOT ", "NOT ", ""]); col = rnd.choice(["i", "g", "id"]); wu = rnd.choice(["", " WHERE k IS NOT NULL", f" WHERE k > {rnd.randint(0, 20)}", f" WHERE k < {rnd.randint(0, 20)}"])
    x = f"SELECT count(*) AS c0 FROM T WHERE {col} {n}IN (SELECT k FROM U{wu})"; return "not_in_sub", x, x, False
def main():
    ws = [w for w, _ in TMPL]; seen = set(); out = []
    while len(out) < N:
        f = rnd.choices([f for _, f in TMPL], ws)[0]
        t, a, s, ordered = f()
        if a in seen: continue
        seen.add(a); out.append({"id": f"q{len(out):05d}", "tmpl": t, "q": a, "s": s, "ordered": ordered})
    with open(sys.argv[2], "w", encoding="utf-8") as o:
        for r in out: o.write(json.dumps(r, ensure_ascii=False) + "\n")
main()
