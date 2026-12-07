#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""gen_cases.py gen OUT.jsonl N SEED | manual IN.json OUT.jsonl
Case = {"id","tmpl","kind"(upd|del|ins|ups),"arc" (ArcadeDB SQL), "std" (SQLite+DuckDB SQL), optional "lite"/"duck" overrides, "lim" (LIMIT-like: compare counts and changed-row count only), "rows":{T,U,V,W}}
Tables (columns): T(id,a,b,c,s,d)  U(id,k,v)  V(id,k UNIQUE,v,df DEFAULT 7)  W(id,nn NOT NULL,x).  Row arrays follow that column order, null = NULL.
DIALECT MAP (arc -> std): s.toUpperCase()->upper(s); s.append('x')->s || 'x'; s.substring(0,1)->substr(s,1,1); s.length()->length(s);
  UPDATE/DELETE ... LIMIT n -> WHERE id IN (SELECT id FROM T WHERE pred ORDER BY id LIMIT n) (order is undefined in ArcadeDB: counts + number of changed rows only);
  UPDATE ... SET .. UPSERT WHERE k = K -> INSERT ... ON CONFLICT (k) DO UPDATE; INSERT INTO T FROM SELECT / INSERT INTO T SELECT -> INSERT INTO T (cols) SELECT.
SKIPPED (no equivalent): UPDATE ... FROM / joins in UPDATE, correlated subqueries, RETURN clauses, MERGE, graph/edge writes, UPDATE ... CONTENT/MERGE/REMOVE forms."""
import json, random, sys
rnd = random.Random(0)
OPS = ['=', '<>', '<', '<=', '>', '>=']
def K(): return rnd.choice([-2, -1, 0, 1, 2, 3, 4, 5])
def col(): return rnd.choice(['a', 'b', 'c'])
def other(c): return rnd.choice([x for x in 'abc' if x != c])
def lst(nulls):
    xs = [str(K()) for _ in range(rnd.randint(1, 4))]
    if nulls: xs.insert(rnd.randint(0, len(xs)), 'null')
    return ', '.join(xs)
SV = ["'a'", "'A'", "''", "'ab'", "'x'", "' a'"]
def atom():
    k = rnd.random(); c = col()
    if k < .20: return f"{c} {rnd.choice(OPS)} {K()}"
    if k < .28: return f"{c} IS {'NOT ' if rnd.random() < .5 else ''}null"
    if k < .36: return f"{c} {rnd.choice(['=', '<>', '<', '>'])} {other(c)}"
    if k < .47: return f"{c} IN ({lst(rnd.random() < .3)})"
    if k < .53: return f"{c} NOT IN ({lst(False)})"
    if k < .58: return f"{c} NOT IN ({lst(True)})"
    if k < .63:
        a, b = sorted([K(), K()]); return f"{c} {'NOT ' if rnd.random() < .3 else ''}BETWEEN {a} AND {b}"
    if k < .73: return f"s {rnd.choice(['=', '<>', '<', '>'])} {rnd.choice(SV)}"
    if k < .78: return f"s LIKE {rnd.choice([chr(39)+'a%'+chr(39), chr(39)+'%b'+chr(39), chr(39)+'%a%'+chr(39)])}"
    if k < .83: return f"s IN ({', '.join(rnd.sample(SV, rnd.randint(1, 3)))}{', null' if rnd.random() < .2 else ''})"
    if k < .88: return f"d {rnd.choice(OPS)} {rnd.choice([0.0, 0.5, -0.5, 1.5, 2.0])}"
    if k < .94: return f"s IS {'NOT ' if rnd.random() < .5 else ''}null"
    return f"id {rnd.choice(OPS)} {rnd.randint(1, 8)}"
def pred():
    r = rnd.random()
    if r < .45: return atom()
    if r < .60: return f"NOT ({atom()})"
    if r < .80: return f"({atom()} AND {atom()})"
    if r < .93: return f"({atom()} OR {atom()})"
    return f"NOT ({atom()} OR {atom()})"
def subpred():
    c = col(); r = rnd.randrange(12)
    if r == 0: return f"{c} IN (SELECT k FROM U)"
    if r == 1: return f"{c} IN (SELECT {other(c)} FROM T WHERE {atom()})"
    if r == 2: return f"{c} IN (SELECT max({other(c)}) FROM T)"
    if r == 3: return f"{c} NOT IN (SELECT k FROM U WHERE k IS NOT NULL)"
    if r == 4: return f"id IN (SELECT id FROM T WHERE {atom()})"
    if r == 5: return f"{c} > (SELECT min(k) FROM U)"
    if r == 6: return f"{c} = (SELECT max({c}) FROM T)"
    if r == 7: return f"{c} IN (SELECT v FROM U WHERE k IS NOT NULL)"
    if r == 8: return f"{c} NOT IN (SELECT {other(c)} FROM T WHERE {other(c)} IS NOT NULL AND {atom()})"
    if r == 9: return f"{c} IN (SELECT min({c}) FROM T)"
    if r == 10: return f"{c} >= (SELECT avg({other(c)}) FROM T)"
    return f"{c} IN (SELECT {other(c)} FROM T)"
def where_opt(sub=False):
    r = rnd.random()
    if sub: return f" WHERE {subpred()}"
    return "" if r < .25 else f" WHERE {pred()}"
def term(guard):
    r = rnd.random()
    if r < .6:
        c = col(); return f"coalesce({c}, {K()})" if guard else c
    return str(K())
def iexpr(guard):
    op = rnd.choice(['+', '-', '*', '%', '*', '+'])
    t1 = term(guard); t2 = str(rnd.choice([2, 3, 4, 5])) if op == '%' else term(guard)
    e = f"({t1} {op} {t2})"
    if rnd.random() < .3: e = f"({e} {rnd.choice(['+', '-', '*'])} {term(guard)})"
    if rnd.random() < .1: e = f"abs({e})"
    return e
def val():
    r = rnd.random()
    return col() if r < .4 else (str(K()) if r < .8 else 'null')
def same(tmpl, kind, s, **kw): return dict(tmpl=tmpl, kind=kind, arc=s, std=s, **kw)
def t_upd_arith_g(): return same('upd_arith_g', 'upd', f"UPDATE T SET {col()} = {iexpr(True)}{where_opt()}")
def t_upd_arith_r(): return same('upd_arith_r', 'upd', f"UPDATE T SET {col()} = {iexpr(False)}{where_opt()}")
def t_upd_dbl():
    e = rnd.choice(["d * 2", "d * d", "coalesce(d, 0.5) * 2", "d - 0.5", "d + 1.5", "d * -1", "abs(d)", "d * 0.5"])
    return same('upd_dbl', 'upd', f"UPDATE T SET d = {e}{where_opt()}")
def t_upd_case():
    tgt = col(); f = rnd.randrange(4)
    if f == 0: e = f"CASE WHEN {atom()} THEN {val()} ELSE {val()} END"
    elif f == 1: e = f"CASE WHEN {atom()} THEN {val()} WHEN {atom()} THEN null ELSE {val()} END"
    elif f == 2: c = col(); e = f"CASE {c} WHEN {K()} THEN {val()} WHEN {K()} THEN null ELSE {c} END"
    else: e = f"CASE WHEN {atom()} THEN {val()} END"
    return same('upd_case', 'upd', f"UPDATE T SET {tgt} = {e}{where_opt()}")
STRF = [("s.toUpperCase()", "upper(s)"), ("s.toLowerCase()", "lower(s)"), ("s.trim()", "trim(s)"), ("s.append('x')", "s || 'x'"), ("s.prefix('x')", "'x' || s"),
        ("s.replace('a','b')", "replace(s,'a','b')"), ("s.substring(0, 1)", "substr(s,1,1)"), ("s.substring(1)", "substr(s,2)"),
        ("CASE WHEN s IS NULL THEN 'n' ELSE s.toUpperCase() END", "CASE WHEN s IS NULL THEN 'n' ELSE upper(s) END"), ("coalesce(s, 'z')", "coalesce(s, 'z')"), ("null", "null"), ("'q'", "'q'")]
def t_upd_str():
    a, s = rnd.choice(STRF); w = where_opt()
    return dict(tmpl='upd_str', kind='upd', arc=f"UPDATE T SET s = {a}{w}", std=f"UPDATE T SET s = {s}{w}")
def t_upd_strint():
    a, s = rnd.choice([("s.length()", "length(s)"), ("s.indexOf('a')", "instr(s,'a') - 1")]); w = where_opt(); tgt = col()
    return dict(tmpl='upd_strint', kind='upd', arc=f"UPDATE T SET {tgt} = {a}{w}", std=f"UPDATE T SET {tgt} = {s}{w}")
def t_upd_swap():
    f = rnd.randrange(7)
    sets = ["a = b, b = a", "a = b, b = c, c = a", "b = a, a = b", "a = coalesce(a, 0) + 1, b = a", "a = b, b = a, c = coalesce(a, 0) + coalesce(b, 0)", "a = c, c = a, b = b", "a = coalesce(b, 9), b = coalesce(a, 8)"][f]
    return same('upd_swap', 'upd', f"UPDATE T SET {sets}{where_opt()}")
def t_upd_multi():
    t1 = col(); t2 = other(t1)
    return same('upd_multi', 'upd', f"UPDATE T SET {t1} = {val()}, {t2} = {iexpr(True) if rnd.random() < .5 else val()}{where_opt()}")
def t_upd_sub():
    tgt = col(); e = rnd.choice([f"{tgt} * 2", "0", "null", other(tgt), "7", f"coalesce({tgt}, 0) + 1"])
    return same('upd_sub', 'upd', f"UPDATE T SET {tgt} = {e}{where_opt(True)}")
def t_upd_scalar():
    tgt = col(); e = rnd.choice(["(SELECT max(b) FROM T)", "(SELECT count(*) FROM T)", "(SELECT min(k) FROM U)", "(SELECT max(a) FROM T)", "(SELECT count(a) FROM T)"])
    return same('upd_scalar', 'upd', f"UPDATE T SET {tgt} = {e}{where_opt()}")
def t_upd_limit():
    tgt = col(); n = rnd.randint(1, 4); w = pred(); e = rnd.choice([str(K()), 'null', f"coalesce({tgt}, 0) * 3"])
    return dict(tmpl='upd_limit', kind='upd', lim=True, arc=f"UPDATE T SET {tgt} = {e} WHERE {w} LIMIT {n}", std=f"UPDATE T SET {tgt} = {e} WHERE id IN (SELECT id FROM T WHERE {w} ORDER BY id LIMIT {n})")
def t_del_pred(): return same('del_pred', 'del', f"DELETE FROM T WHERE {pred()}")
def t_del_sub():
    return same('del_sub', 'del', f"DELETE FROM T WHERE {subpred()}")
def t_del_limit():
    n = rnd.randint(1, 4); w = pred()
    return dict(tmpl='del_limit', kind='del', lim=True, arc=f"DELETE FROM T WHERE {w} LIMIT {n}", std=f"DELETE FROM T WHERE id IN (SELECT id FROM T WHERE {w} ORDER BY id LIMIT {n})")
def t_del_misc():
    r = rnd.randrange(6)
    s = ["DELETE FROM T", f"DELETE FROM U WHERE k {rnd.choice(OPS)} {K()}", f"DELETE FROM U WHERE k IN ({lst(rnd.random() < .4)})", f"DELETE FROM V WHERE v {rnd.choice(OPS)} {K()}",
         f"DELETE FROM W WHERE x IS NULL OR x > {K()}", f"DELETE FROM V WHERE k IN (SELECT a FROM T)"][r]
    return same('del_misc', 'del', s)
def t_halloween():
    c = col(); k = rnd.randint(-1, 3); f = rnd.randrange(8)
    if f == 0: q = f"UPDATE T SET {c} = {c} + 1 WHERE {c} >= {k}"
    elif f == 1: q = f"UPDATE T SET {c} = {c} - 1 WHERE {c} <= {k}"
    elif f == 2: q = f"UPDATE T SET {c} = {c} * 2 WHERE {c} > {k} AND {c} < 9"
    elif f == 3: q = f"UPDATE T SET {c} = {c} + 10 WHERE {c} IN ({lst(False)})"
    elif f == 4: q = f"UPDATE T SET s = s || 'x' WHERE s >= 'a'"
    elif f == 5: q = f"UPDATE T SET {c} = {c} + 1 WHERE {c} BETWEEN {k} AND {k + 3}"
    elif f == 6: q = f"UPDATE T SET id = id + 100 WHERE id <= {rnd.randint(2, 6)}"
    else: q = f"UPDATE T SET {c} = {c} + 1 WHERE {c} > {k} OR {c} IS null AND id < 4"
    a = q.replace("s || 'x'", "s.append('x')")
    return dict(tmpl='halloween', kind='upd', arc=a, std=q)
def t_upd_misc():
    r = rnd.randrange(7)
    s = [f"UPDATE U SET v = {K()} WHERE k {rnd.choice(OPS)} {K()}", f"UPDATE U SET k = null WHERE v IS NULL OR v > {K()}", f"UPDATE V SET v = df WHERE v IS NULL", f"UPDATE V SET df = null WHERE v {rnd.choice(OPS)} {K()}",
         f"UPDATE W SET x = nn, nn = coalesce(x, 0)", f"UPDATE V SET v = coalesce(v, 0) * 2, df = v WHERE k > {K()}", f"UPDATE U SET v = {K()} WHERE k IN (SELECT a FROM T)"][r]
    return same('upd_misc', 'upd', s)
def cols_row(cols, i):
    d = {'id': str(i), 'a': val_lit(), 'b': val_lit(), 'c': val_lit(), 's': rnd.choice(SV + ['null']), 'd': rnd.choice(['0.5', '-1.5', '2.0', 'null'])}
    return [d[c] for c in cols]
def val_lit(): return 'null' if rnd.random() < .3 else str(K())
def t_ins_multi():
    cols = ['id'] + rnd.sample(['a', 'b', 'c', 's', 'd'], rnd.randint(1, 4)); n = rnd.randint(2, 4)
    vals = ', '.join('(' + ', '.join(cols_row(cols, 100 + j)) + ')' for j in range(n))
    return same('ins_multi', 'ins', f"INSERT INTO T ({', '.join(cols)}) VALUES {vals}")
def t_ins_set():
    cols = ['id'] + rnd.sample(['a', 'b', 'c', 's', 'd'], rnd.randint(1, 3)); v = cols_row(cols, 100)
    return dict(tmpl='ins_set', kind='ins', arc=f"INSERT INTO T SET {', '.join(f'{c} = {x}' for c, x in zip(cols, v))}", std=f"INSERT INTO T ({', '.join(cols)}) VALUES ({', '.join(v)})")
def t_ins_selfsel():
    f = rnd.randrange(4); w = where_opt(rnd.random() < .2); extra = ""
    if rnd.random() < .3: extra = f" ORDER BY id LIMIT {rnd.randint(1, 4)}"
    sel = f"id + 100 AS id, a, b, c, s, d FROM T{w}{extra}"; sel_std = f"id + 100, a, b, c, s, d FROM T{w}{extra}"
    if f == 3:
        sel = f"100 AS id, max(a) AS a, min(b) AS b, count(*) AS c FROM T{w}"; sel_std = f"100, max(a), min(b), count(*) FROM T{w}"
        std = f"INSERT INTO T (id, a, b, c) SELECT {sel_std}"
        arc = f"INSERT INTO T FROM SELECT {sel}"
    else:
        std = f"INSERT INTO T (id, a, b, c, s, d) SELECT {sel_std}"
        arc = [f"INSERT INTO T FROM SELECT {sel}", f"INSERT INTO T SELECT {sel}"][f % 2]
    return dict(tmpl='ins_selfsel', kind='ins', arc=arc, std=std)
def t_ins_cross():
    r = rnd.randrange(3); w = where_opt()
    if r == 0: return dict(tmpl='ins_cross', kind='ins', arc=f"INSERT INTO U FROM SELECT id + 50 AS id, a AS k, b AS v FROM T{w}", std=f"INSERT INTO U (id, k, v) SELECT id + 50, a, b FROM T{w}")
    if r == 1: return dict(tmpl='ins_cross', kind='ins', arc=f"INSERT INTO T FROM SELECT id + 70 AS id, k AS a, v AS b FROM U", std=f"INSERT INTO T (id, a, b) SELECT id + 70, k, v FROM U")
    return dict(tmpl='ins_cross', kind='ins', arc=f"INSERT INTO W FROM SELECT id + 80 AS id, coalesce(a, 0) AS nn, b AS x FROM T{w}", std=f"INSERT INTO W (id, nn, x) SELECT id + 80, coalesce(a, 0), b FROM T{w}")
def t_ins_default():
    k0 = rnd.randint(20, 29); r = rnd.randrange(7)
    if r == 0: a = s = f"INSERT INTO V (id, k, v) VALUES (30, {k0}, {K()})"
    elif r == 1: a = s = f"INSERT INTO V (id, k, v, df) VALUES (30, {k0}, {K()}, null)"
    elif r == 2: a = f"INSERT INTO V SET id = 30, k = {k0}, df = null"; s = f"INSERT INTO V (id, k, df) VALUES (30, {k0}, null)"
    elif r == 3: a = s = f"INSERT INTO V (id, k) VALUES (30, {k0}), (31, {k0 + 1})"
    elif r == 4: a = s = f"INSERT INTO V (id, k, v, df) VALUES (30, {k0}, 1, 3), (31, {k0 + 1}, null, null), (32, {k0 + 2}, 2, 0)"
    elif r == 5: a = f"INSERT INTO V FROM SELECT id + 200 AS id, id + 300 AS k FROM T"; s = "INSERT INTO V (id, k) SELECT id + 200, id + 300 FROM T"
    else: a = f"INSERT INTO V SET id = 30, k = {k0}, v = null"; s = f"INSERT INTO V (id, k, v) VALUES (30, {k0}, null)"
    return dict(tmpl='ins_default', kind='ins', arc=a, std=s)
def t_ups():
    k = rnd.randint(1, 9); x = K(); n = rnd.randint(1, 3); y = rnd.randint(0, 9); f = rnd.randrange(6)
    if f == 0: a = f"UPDATE V SET v = {x} UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, v) VALUES ({k}, {x}) ON CONFLICT (k) DO UPDATE SET v = {x}"
    elif f == 1: a = f"UPDATE V SET v = coalesce(v, {x}) + {n} UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, v) VALUES ({k}, {x + n}) ON CONFLICT (k) DO UPDATE SET v = coalesce(V.v, {x}) + {n}"
    elif f == 2: a = f"UPDATE V SET v = {x}, df = {y} UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, v, df) VALUES ({k}, {x}, {y}) ON CONFLICT (k) DO UPDATE SET v = {x}, df = {y}"
    elif f == 3: a = f"UPDATE V SET v = null UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, v) VALUES ({k}, null) ON CONFLICT (k) DO UPDATE SET v = null"
    elif f == 4: a = f"UPDATE V SET df = null UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, df) VALUES ({k}, null) ON CONFLICT (k) DO UPDATE SET df = null"
    else: a = f"UPDATE V SET id = {y + 50} UPSERT WHERE k = {k}"; s = f"INSERT INTO V (k, id) VALUES ({k}, {y + 50}) ON CONFLICT (k) DO UPDATE SET id = {y + 50}"
    return dict(tmpl='ups', kind='ups', arc=a, std=s)
def t_uniq():
    k = rnd.randint(1, 9); r = rnd.randrange(11); k2 = rnd.randint(20, 29)
    if r == 0: a = s = f"INSERT INTO V (id, k, v) VALUES (30, {k}, 1)"
    elif r == 1: a = s = f"INSERT INTO V (id, k, v) VALUES (30, {k2}, 1), (31, {k2 + 1}, 2), (32, {k}, 3)"
    elif r == 2: a = s = f"INSERT INTO V (id, k, v) VALUES (30, {k2}, 1), (31, {k2}, 2)"
    elif r == 3: a = s = f"UPDATE V SET k = {k} WHERE id <= {rnd.randint(1, 4)}"
    elif r == 4: a = s = f"UPDATE V SET k = k + {rnd.choice([1, 2, 100])}"
    elif r == 5: a = s = f"UPDATE V SET k = k"
    elif r == 6: a = s = "UPDATE V SET k = CASE WHEN k = 1 THEN 2 WHEN k = 2 THEN 1 ELSE k END"
    elif r == 7:
        a = "INSERT INTO V FROM SELECT id + 200 AS id, a AS k, b AS v FROM T WHERE a IS NOT NULL"; s = "INSERT INTO V (id, k, v) SELECT id + 200, a, b FROM T WHERE a IS NOT NULL"
    elif r == 8: a = s = f"INSERT INTO V (id, k, v) VALUES (40, null, 1), (41, null, 2)"
    elif r == 9: a = s = f"UPDATE V SET k = null WHERE id <= {rnd.randint(1, 4)}"
    else: a = s = f"UPDATE V SET k = {k2}, v = id WHERE id <= {rnd.randint(1, 4)}"
    return dict(tmpl='uniq', kind='upd' if a.startswith('UPDATE') else 'ins', arc=a, std=s)
def t_notnull():
    r = rnd.randrange(8)
    if r == 0: a = s = "INSERT INTO W (id, x) VALUES (60, 1)"
    elif r == 1: a = s = "INSERT INTO W (id, nn, x) VALUES (60, 1, 1), (61, null, 2)"
    elif r == 2: a = s = "UPDATE W SET nn = x"
    elif r == 3: a = s = "UPDATE W SET nn = x WHERE x IS NOT NULL"
    elif r == 4: a = s = f"UPDATE W SET nn = CASE WHEN x > {K()} THEN null ELSE nn END"
    elif r == 5: a = s = f"UPDATE W SET nn = nn * 2 WHERE x {rnd.choice(OPS)} {K()}"
    elif r == 6: a = "INSERT INTO W FROM SELECT id + 80 AS id, a AS nn, b AS x FROM T"; s = "INSERT INTO W (id, nn, x) SELECT id + 80, a, b FROM T"
    else: a = s = f"UPDATE W SET nn = null WHERE id = {rnd.randint(1, 4)}"
    return dict(tmpl='notnull', kind='upd' if a.startswith('UPDATE') else 'ins', arc=a, std=s)
TMPLS = [(t_upd_arith_g, 8), (t_upd_arith_r, 4), (t_upd_dbl, 3), (t_upd_case, 8), (t_upd_str, 6), (t_upd_strint, 2), (t_upd_swap, 6), (t_upd_multi, 4), (t_upd_sub, 7), (t_upd_scalar, 3),
         (t_upd_limit, 4), (t_del_pred, 9), (t_del_sub, 7), (t_del_limit, 3), (t_del_misc, 3), (t_upd_misc, 4), (t_halloween, 5), (t_ins_multi, 5), (t_ins_set, 3), (t_ins_selfsel, 7), (t_ins_cross, 3),
         (t_ins_default, 5), (t_ups, 6), (t_uniq, 7), (t_notnull, 4)]
STRS = ['', 'a', 'A', 'ab', 'Ab', 'b', ' a', 'x', 'abc']
def mk_rows():
    n = rnd.randint(5, 9); T = []
    for i in range(1, n + 1):
        nl = lambda v: None if rnd.random() < .2 else v
        T.append([i, nl(K()), nl(K()), nl(K()), nl(rnd.choice(STRS)), nl(rnd.choice([0.0, 0.5, -0.5, 1.5, 2.0, -2.25, 4.0]))])
    U = [[i, None if rnd.random() < .15 else rnd.randint(0, 6), None if rnd.random() < .2 else K()] for i in range(1, rnd.randint(3, 6) + 1)]
    nv = rnd.randint(3, 6); ks = rnd.sample(range(1, 10), nv)
    V = [[i + 1, ks[i], None if rnd.random() < .2 else K(), rnd.randint(1, 9)] for i in range(nv)]
    W = [[i, rnd.randint(1, 5), None if rnd.random() < .3 else K()] for i in range(1, rnd.randint(3, 5) + 1)]
    return {"T": T, "U": U, "V": V, "W": W}
def main():
    global rnd
    if sys.argv[1] == 'gen':
        N = int(sys.argv[3]); rnd = random.Random(int(sys.argv[4]))
        fs = [f for f, w in TMPLS for _ in range(w)]; out = open(sys.argv[2], 'w')
        for i in range(N):
            c = rnd.choice(fs)(); c["id"] = f"w{i:05d}"; c["rows"] = mk_rows(); c.setdefault("lim", False)
            out.write(json.dumps(c) + "\n")
    else:   # manual IN.json (list of {id, arc, std, kind, rows, [lim, lite, duck]}) -> jsonl
        with open(sys.argv[3], 'w') as o:
            for c in json.load(open(sys.argv[2])):
                c.setdefault("tmpl", "manual"); c.setdefault("kind", "upd"); c.setdefault("lim", False); c.setdefault("std", c["arc"])
                for t in "TUVW": c["rows"].setdefault(t, [])
                o.write(json.dumps(c) + "\n")
main()
