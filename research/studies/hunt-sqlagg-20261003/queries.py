"""Emit queries.tsv: name lang mode types cols arcadeQuery duckQuery.

mode: set (compare as multisets), ord (compare in order).
types: ALL (every data type), EMPTY (the empty type), or a comma list.
In the DuckDB query {T} is the table: t for data types, e for EMPTY.
ArcadeDB SQL sorts NULL first ascending; Cypher sorts NULL last ascending.
"""
Q = []


def add(name, arc, duck=None, mode="set", types="ALL", lang="sql", cols=None):
    if duck is None:
        duck = arc
    assert cols is not None, name
    Q.append((name, lang, mode, types, ",".join(cols), arc, duck))


NUMS = ["i", "l", "d", "dec", "m"]

# 1. global aggregates
add("cnt_star", "SELECT count(*) AS c FROM {T}", cols=["c"])
for f in ["k", "g", "i", "l", "d", "dec", "m", "s", "b"]:
    add(f"cnt_{f}", f"SELECT count({f}) AS c FROM {{T}}", cols=["c"])
    add(f"cntd_{f}", f"SELECT count(DISTINCT {f}) AS c FROM {{T}}", cols=["c"])
for f in NUMS + ["big", "k"]:
    add(f"agg_{f}", f"SELECT count({f}) AS c, sum({f}) AS s, avg({f}) AS a, min({f}) AS mn, max({f}) AS mx FROM {{T}}",
        cols=["c", "s", "a", "mn", "mx"])
    add(f"min_{f}", f"SELECT min({f}) AS mn FROM {{T}}", cols=["mn"])
    add(f"max_{f}", f"SELECT max({f}) AS mx FROM {{T}}", cols=["mx"])
    add(f"sum_{f}", f"SELECT sum({f}) AS s FROM {{T}}", cols=["s"])
    add(f"avg_{f}", f"SELECT avg({f}) AS a FROM {{T}}", cols=["a"])
for f in ["s", "g", "b"]:
    add(f"minmax_{f}", f"SELECT min({f}) AS mn, max({f}) AS mx FROM {{T}}", cols=["mn", "mx"])
    add(f"min_{f}", f"SELECT min({f}) AS mn FROM {{T}}", cols=["mn"])
    add(f"max_{f}", f"SELECT max({f}) AS mx FROM {{T}}", cols=["mx"])

# empty input: no rows at all, and a WHERE that removes all rows
for src, types, where in [("e", "EMPTY", ""), ("w", "ALL", " WHERE id < 0"), ("wk", "ALL", " WHERE k = 1000")]:
    add(f"empty_{src}_cnt", f"SELECT count(*) AS c FROM {{T}}{where}", cols=["c"], types=types)
    for f in ["i", "d", "dec", "s"]:
        add(f"empty_{src}_agg_{f}", f"SELECT count({f}) AS c, min({f}) AS mn, max({f}) AS mx FROM {{T}}{where}",
            cols=["c", "mn", "mx"], types=types)
        add(f"empty_{src}_min_{f}", f"SELECT min({f}) AS mn FROM {{T}}{where}", cols=["mn"], types=types)
    for f in ["i", "d", "dec"]:
        add(f"empty_{src}_avg_{f}", f"SELECT avg({f}) AS a FROM {{T}}{where}", cols=["a"], types=types)
        add(f"empty_{src}_sum_{f}", f"SELECT sum({f}) AS s FROM {{T}}{where}",
            f"SELECT coalesce(sum({f}), 0) AS s FROM {{T}}{where}", cols=["s"], types=types)
    add(f"empty_{src}_grp", f"SELECT k AS k, count(*) AS c FROM {{T}}{where} GROUP BY k", cols=["k", "c"], types=types)
    add(f"empty_{src}_distinct", f"SELECT DISTINCT k AS k FROM {{T}}{where}", cols=["k"], types=types)
    add(f"empty_{src}_cntd", f"SELECT count(DISTINCT g) AS c FROM {{T}}{where}", cols=["c"], types=types)

# null-only input
add("nullonly_i", "SELECT count(i) AS c, avg(i) AS a, min(i) AS mn, max(i) AS mx FROM {T} WHERE k = 17",
    cols=["c", "a", "mn", "mx"])
add("nullonly_sum_i", "SELECT sum(i) AS s FROM {T} WHERE k = 17", "SELECT coalesce(sum(i),0) AS s FROM {T} WHERE k = 17", cols=["s"])
add("nullonly_d", "SELECT count(d) AS c, avg(d) AS a, min(d) AS mn, max(d) AS mx FROM {T} WHERE k = 18",
    cols=["c", "a", "mn", "mx"])
add("nullonly_cnt_k", "SELECT count(k) AS c, count(*) AS n FROM {T} WHERE k IS NULL", cols=["c", "n"])

# 2. GROUP BY
for key in ["k", "g", "m", "dec", "b", "k2"]:
    add(f"grp_{key}_cnt", f"SELECT {key} AS key, count(*) AS c FROM {{T}} GROUP BY {key}", cols=["key", "c"])
for f in ["i", "d", "dec", "l", "m"]:
    add(f"grp_k_agg_{f}",
        f"SELECT k AS k, count({f}) AS c, sum({f}) AS s, avg({f}) AS a, min({f}) AS mn, max({f}) AS mx FROM {{T}} GROUP BY k",
        f"SELECT k AS k, count({f}) AS c, coalesce(sum({f}),0) AS s, avg({f}) AS a, min({f}) AS mn, max({f}) AS mx FROM {{T}} GROUP BY k",
        cols=["k", "c", "s", "a", "mn", "mx"])
add("grp_k_big", "SELECT k AS k, sum(big) AS s FROM {T} GROUP BY k", "SELECT k AS k, coalesce(sum(big),0) AS s FROM {T} GROUP BY k", cols=["k", "s"])
add("grp_k_minmax_s", "SELECT k AS k, min(s) AS mn, max(s) AS mx FROM {T} GROUP BY k", cols=["k", "mn", "mx"])
add("grp_k_cntd_g", "SELECT k AS k, count(DISTINCT g) AS c FROM {T} GROUP BY k", cols=["k", "c"])
add("grp_k_cntd_m", "SELECT k AS k, count(DISTINCT m) AS c FROM {T} GROUP BY k", cols=["k", "c"])
add("grp_k_cntd_dec", "SELECT k AS k, count(DISTINCT dec) AS c FROM {T} GROUP BY k", cols=["k", "c"])
add("grp_k_cntd_d", "SELECT k AS k, count(DISTINCT d) AS c FROM {T} GROUP BY k", cols=["k", "c"])
add("grp_g_sum_i", "SELECT g AS g, count(*) AS c, sum(i) AS s, max(d) AS mx FROM {T} GROUP BY g",
    "SELECT g AS g, count(*) AS c, coalesce(sum(i),0) AS s, max(d) AS mx FROM {T} GROUP BY g", cols=["g", "c", "s", "mx"])
add("grp_k_k2", "SELECT k AS k, k2 AS k2, count(*) AS c, sum(i) AS s FROM {T} GROUP BY k, k2",
    "SELECT k AS k, k2 AS k2, count(*) AS c, coalesce(sum(i),0) AS s FROM {T} GROUP BY k, k2", cols=["k", "k2", "c", "s"])
add("grp_g_b", "SELECT g AS g, b AS b, count(*) AS c FROM {T} GROUP BY g, b", cols=["g", "b", "c"])
add("grp_expr_mod", "SELECT k % 3 AS r, count(*) AS c FROM {T} GROUP BY k % 3", cols=["r", "c"])
add("grp_expr_alias", "SELECT k % 3 AS r, count(*) AS c FROM {T} GROUP BY r", "SELECT k % 3 AS r, count(*) AS c FROM {T} GROUP BY 1", cols=["r", "c"])
add("grp_d_zero", "SELECT d AS d, count(*) AS c FROM {T} WHERE d >= -1 AND d <= 1 GROUP BY d", cols=["d", "c"])
add("grp_d_all", "SELECT d AS d, count(*) AS c FROM {T} GROUP BY d", cols=["d", "c"])
add("grp_i_div", "SELECT i / 100 AS q, count(*) AS c FROM {T} WHERE i >= 0 GROUP BY i / 100", "SELECT i // 100 AS q, count(*) AS c FROM {T} WHERE i >= 0 GROUP BY i // 100", cols=["q", "c"])
# HAVING is not supported (documented): the documented form is a WHERE on a GROUP BY subquery
add("hav_cnt", "SELECT k AS k, c AS c FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k) WHERE c > 2800",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k HAVING count(*) > 2800", cols=["k", "c"])
add("hav_sum", "SELECT k AS k, s AS s FROM (SELECT k AS k, sum(i) AS s FROM {T} GROUP BY k) WHERE s > 0",
    "SELECT k AS k, sum(i) AS s FROM {T} GROUP BY k HAVING sum(i) > 0", cols=["k", "s"])
add("hav_key", "SELECT k AS k, c AS c FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k) WHERE k > 15",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k HAVING k > 15", cols=["k", "c"])
add("hav_key_null", "SELECT k AS k, c AS c FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k) WHERE k IS NULL",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k HAVING k IS NULL", cols=["k", "c"])
add("hav_max_null", "SELECT k AS k, mx AS mx FROM (SELECT k AS k, max(d) AS mx FROM {T} GROUP BY k) WHERE mx IS NULL",
    "SELECT k AS k, max(d) AS mx FROM {T} GROUP BY k HAVING max(d) IS NULL", cols=["k", "mx"])
add("hav_avg", "SELECT g AS g, a AS a FROM (SELECT g AS g, avg(i) AS a FROM {T} GROUP BY g) WHERE a < 0",
    "SELECT g AS g, avg(i) AS a FROM {T} GROUP BY g HAVING avg(i) < 0", cols=["g", "a"])
add("hav_ord", "SELECT k AS k, c AS c FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k) WHERE c > 2000 ORDER BY c DESC, k LIMIT 4",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k HAVING count(*) > 2000 ORDER BY c DESC, k NULLS FIRST LIMIT 4", mode="ord", cols=["k", "c"])
# ORDER BY an aggregate, LIMIT/SKIP after GROUP BY
add("grp_ord_cnt", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC NULLS FIRST", mode="ord", cols=["k", "c"])
add("grp_ord_cnt_lim", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC LIMIT 5",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC NULLS FIRST LIMIT 5", mode="ord", cols=["k", "c"])
add("grp_ord_cnt_skip", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC SKIP 3 LIMIT 4",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC NULLS FIRST LIMIT 4 OFFSET 3", mode="ord", cols=["k", "c"])
add("grp_ord_key_desc", "SELECT k AS k, sum(i) AS s FROM {T} GROUP BY k ORDER BY k DESC",
    "SELECT k AS k, coalesce(sum(i),0) AS s FROM {T} GROUP BY k ORDER BY k DESC NULLS LAST", mode="ord", cols=["k", "s"])
add("grp_ord_key_asc_lim", "SELECT k AS k, sum(i) AS s FROM {T} GROUP BY k ORDER BY k LIMIT 3",
    "SELECT k AS k, coalesce(sum(i),0) AS s FROM {T} GROUP BY k ORDER BY k NULLS FIRST LIMIT 3", mode="ord", cols=["k", "s"])
add("grp_ord_sum_expr", "SELECT k AS k, sum(i) AS s FROM {T} GROUP BY k ORDER BY sum(i) DESC LIMIT 3",
    "SELECT k AS k, coalesce(sum(i),0) AS s FROM {T} GROUP BY k ORDER BY s DESC LIMIT 3", mode="ord", cols=["k", "s"])
add("grp_lim_only", "SELECT count(*) AS n FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k LIMIT 7)",
    "SELECT count(*) AS n FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k LIMIT 7)", cols=["n"])
add("grp_g_ord_lim", "SELECT g AS g, count(*) AS c FROM {T} GROUP BY g ORDER BY g DESC LIMIT 6",
    "SELECT g AS g, count(*) AS c FROM {T} GROUP BY g ORDER BY g DESC NULLS LAST LIMIT 6", mode="ord", cols=["g", "c"])
add("grp_where_k", "SELECT k AS k, count(*) AS c, sum(i) AS s FROM {T} WHERE k > 10 GROUP BY k",
    "SELECT k AS k, count(*) AS c, coalesce(sum(i),0) AS s FROM {T} WHERE k > 10 GROUP BY k", cols=["k", "c", "s"])
add("grp_where_g", "SELECT g AS g, count(*) AS c FROM {T} WHERE g >= 'b' GROUP BY g", cols=["g", "c"])
add("grp_where_d", "SELECT k AS k, count(*) AS c FROM {T} WHERE d > 500 GROUP BY k", cols=["k", "c"])

# 3. ORDER BY
for key in ["k", "i", "d", "dec", "m", "s", "g", "b", "l"]:
    add(f"ord_{key}_asc_lim", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} LIMIT 40",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS FIRST LIMIT 40", mode="ord", cols=["v"])
    add(f"ord_{key}_desc_lim", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC LIMIT 40",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS LAST LIMIT 40", mode="ord", cols=["v"])
    add(f"ord_{key}_asc_skip", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} SKIP 3000 LIMIT 30",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS FIRST LIMIT 30 OFFSET 3000", mode="ord", cols=["v"])
    add(f"ord_{key}_desc_skip", f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC SKIP 3000 LIMIT 30",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS LAST LIMIT 30 OFFSET 3000", mode="ord", cols=["v"])
    add(f"ord_{key}_full", f"SELECT {key} AS v FROM {{T}} ORDER BY {key}",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS FIRST", mode="ord", cols=["v"])
    add(f"ord_{key}_id_lim", f"SELECT id AS id, {key} AS v FROM {{T}} ORDER BY {key} DESC, id ASC LIMIT 25",
        f"SELECT id AS id, {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS LAST, id ASC LIMIT 25", mode="ord", cols=["id", "v"])
    add(f"ord_{key}_noproj", f"SELECT id AS id FROM {{T}} ORDER BY {key} ASC, id DESC LIMIT 25",
        f"SELECT id AS id FROM {{T}} ORDER BY {key} ASC NULLS FIRST, id DESC LIMIT 25", mode="ord", cols=["id"])
    add(f"ord_{key}_where", f"SELECT {key} AS v FROM {{T}} WHERE {key} IS NOT NULL ORDER BY {key} LIMIT 20",
        f"SELECT {key} AS v FROM {{T}} WHERE {key} IS NOT NULL ORDER BY {key} LIMIT 20", mode="ord", cols=["v"])
add("ord_multi", "SELECT k AS k, g AS g, id AS id FROM {T} ORDER BY k ASC, g DESC, id ASC LIMIT 60",
    "SELECT k AS k, g AS g, id AS id FROM {T} ORDER BY k ASC NULLS FIRST, g DESC NULLS LAST, id ASC LIMIT 60", mode="ord", cols=["k", "g", "id"])
add("ord_multi2", "SELECT g AS g, s AS s FROM {T} ORDER BY g, s DESC LIMIT 80",
    "SELECT g AS g, s AS s FROM {T} ORDER BY g ASC NULLS FIRST, s DESC NULLS LAST LIMIT 80", mode="ord", cols=["g", "s"])
add("ord_where_range", "SELECT d AS d FROM {T} WHERE d > 100 ORDER BY d LIMIT 15", mode="ord", cols=["d"])
add("ord_where_eq", "SELECT id AS id FROM {T} WHERE k = 3 ORDER BY id DESC LIMIT 15", mode="ord", cols=["id"])
add("ord_where_eq_s", "SELECT s AS s FROM {T} WHERE k = 3 ORDER BY s DESC LIMIT 15",
    "SELECT s AS s FROM {T} WHERE k = 3 ORDER BY s DESC NULLS LAST LIMIT 15", mode="ord", cols=["s"])
add("ord_where_g_s", "SELECT s AS s FROM {T} WHERE g = 'a' ORDER BY s LIMIT 15",
    "SELECT s AS s FROM {T} WHERE g = 'a' ORDER BY s NULLS FIRST LIMIT 15", mode="ord", cols=["s"])
add("ord_expr", "SELECT id AS id, i * -1 AS v FROM {T} WHERE i IS NOT NULL ORDER BY i * -1, id LIMIT 20", mode="ord", cols=["id", "v"])
add("ord_alias", "SELECT i AS x FROM {T} ORDER BY x DESC LIMIT 20",
    "SELECT i AS x FROM {T} ORDER BY x DESC NULLS LAST LIMIT 20", mode="ord", cols=["x"])

# 4. DISTINCT and subqueries
for cols_ in [["k"], ["g"], ["m"], ["dec"], ["d"], ["b"], ["k", "g"], ["g", "b"], ["k", "k2"], ["m", "b"], ["s"]]:
    proj = ", ".join(f"{c} AS {c}" for c in cols_)
    nm = "_".join(cols_)
    add(f"dist_{nm}", f"SELECT DISTINCT {proj} FROM {{T}}", cols=cols_)
    add(f"dist_{nm}_cnt", f"SELECT count(*) AS n FROM (SELECT DISTINCT {proj} FROM {{T}})", cols=["n"])
    add(f"dist_{nm}_lim", f"SELECT DISTINCT {proj} FROM {{T}} LIMIT 100000", f"SELECT DISTINCT {proj} FROM {{T}}", cols=cols_)
add("dist_plain_k", "SELECT DISTINCT k FROM {T}", "SELECT DISTINCT k FROM {T}", cols=["k"])
add("dist_plain_m", "SELECT DISTINCT m FROM {T}", "SELECT DISTINCT m FROM {T}", cols=["m"])
add("dist_plain_dec", "SELECT DISTINCT dec FROM {T}", "SELECT DISTINCT dec FROM {T}", cols=["dec"])
add("dist_fn_k", "SELECT distinct(k) AS k FROM {T}", "SELECT DISTINCT k AS k FROM {T}", cols=["k"])
add("dist_where", "SELECT DISTINCT g AS g FROM {T} WHERE k = 5", cols=["g"])
add("dist_ord", "SELECT DISTINCT g AS g FROM {T} ORDER BY g", "SELECT DISTINCT g AS g FROM {T} ORDER BY g NULLS FIRST", mode="ord", cols=["g"])
add("dist_expr", "SELECT DISTINCT k % 4 AS r FROM {T}", cols=["r"])
add("in_sub", "SELECT count(*) AS c FROM {T} WHERE k IN (SELECT k FROM {T} WHERE g = 'a' AND k < 5)", cols=["c"], types="SMALL")
add("in_sub_null", "SELECT count(*) AS c FROM {T} WHERE k2 IN (SELECT k FROM {T} WHERE k IS NULL OR k = 2)", cols=["c"], types="SMALL")
add("notin_sub", "SELECT count(*) AS c FROM {T} WHERE k NOT IN (SELECT k2 FROM {T} WHERE k2 IS NOT NULL)", cols=["c"], types="SMALL")
add("agg_of_agg_max", "SELECT max(c) AS mx, min(c) AS mn, sum(c) AS s FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k)", cols=["mx", "mn", "s"])
add("agg_of_agg_avg", "SELECT avg(s) AS a, count(*) AS n FROM (SELECT g AS g, sum(i) AS s FROM {T} GROUP BY g)",
    "SELECT avg(s) AS a, count(*) AS n FROM (SELECT g AS g, coalesce(sum(i),0) AS s FROM {T} GROUP BY g)", cols=["a", "n"])
add("sub_where_agg", "SELECT count(*) AS n FROM (SELECT k AS k, count(*) AS c FROM {T} GROUP BY k) WHERE c > 2900", cols=["n"])
add("let_agg", "SELECT $c[0].c AS c FROM {T} LET $c = (SELECT count(*) AS c FROM {T} WHERE k = 1) LIMIT 1",
    "SELECT (SELECT count(*) FROM {T} WHERE k = 1) AS c", cols=["c"], types="SMALL")

# 5. NULL and three-valued logic
W = [
    ("eq_null", "k = null", "k = NULL"),
    ("neq_null", "k <> null", "k <> NULL"),
    ("is_null", "k IS NULL", None),
    ("is_not_null", "k IS NOT NULL", None),
    ("not_gt", "NOT (k > 10)", None),
    ("not_gt_i", "NOT (i > 0)", None),
    ("neq", "k <> 5", None),
    ("neq2", "k != 5", None),
    ("neq_g", "g <> 'a'", None),
    ("not_eq_g", "NOT (g = 'a')", None),
    ("between", "k BETWEEN 3 AND 7", None),
    ("not_between", "NOT (k BETWEEN 3 AND 7)", None),
    ("between_d", "d BETWEEN -0.0 AND 0.0", None),
    ("in_list", "k IN [1, 2, 3]", "k IN (1, 2, 3)"),
    ("in_list_null", "k IN [1, 2, null]", "k IN (1, 2, NULL)"),
    ("not_in_list", "NOT (k IN [1, 2, 3])", "NOT (k IN (1, 2, 3))"),
    ("not_in_list_null", "NOT (k IN [1, 2, null])", "NOT (k IN (1, 2, NULL))"),
    ("notin_kw", "k NOT IN [1, 2, 3]", "k NOT IN (1, 2, 3)"),
    ("notin_kw_null", "k NOT IN [1, 2, null]", "k NOT IN (1, 2, NULL)"),
    ("in_paren", "k IN (1, 2, 3)", None),
    ("gt_or_null", "k > 15 OR k IS NULL", None),
    ("not_and", "NOT (k > 5 AND i > 0)", None),
    ("not_or", "NOT (k > 5 OR i > 0)", None),
    ("d_eq0", "d = 0", None),
    ("d_eq_neg0", "d = -0.0", None),
    ("d_ge0", "d >= 0", None),
    ("d_le0", "d <= 0", None),
    ("d_gt0", "d > 0", None),
    ("d_lt0", "d < 0", None),
    ("d_lt_neg0", "d < -0.0", None),
    ("dec_eq", "dec = 1.5", None),
    ("dec_eq_int", "dec = 5", None),
    ("dec_ge", "dec >= 5", None),
    ("m_eq", "m = 3", None),
    ("m_eq_d", "m = 3.0", None),
    ("m_gt", "m > 6", None),
    ("m_in", "m IN [3, 4.0]", "m IN (3, 4.0)"),
    ("b_true", "b = true", None),
    ("b_neq_true", "b <> true", None),
    ("not_b", "NOT (b = true)", None),
    ("b_is_true", "b IS TRUE", None) if False else ("b_eq_false", "b = false", None),
    ("g_eq_empty", "g = ''", None),
    ("g_lt", "g < 'b'", None),
    ("g_gt_uni", "g > 'z'", None),
    ("s_lt_uni", "s < 'ｚ'", None),
    ("s_ge_emoji", "s >= '\U0001F600'", None),
    ("s_like", "s LIKE 'a%'", None),
    ("g_in_case", "g IN ['a', 'B', null]", "g IN ('a', 'B', NULL)"),
    ("i_range_null", "i > -10 AND i < 10", None),
    ("k_eq_and_null", "k = 3 AND i IS NULL", None),
    ("k_or_k", "k = 3 OR k = 4", None),
    ("k_or_null", "k = 3 OR k = null", "k = 3 OR k = NULL"),
    ("k_neq_or", "k <> 3 OR g = 'a'", None),
    ("i_ge_null_k", "i >= k", None),
    ("l_gt", "l > 900000000000", None),
    ("ifnull", "ifnull(k, -1) = -1", "coalesce(k, -1) = -1"),
    ("coalesce", "coalesce(k, k2, -1) = 2", None),
]
for nm, arc, duck in W:
    add(f"w_{nm}", f"SELECT count(*) AS c FROM {{T}} WHERE {arc}", f"SELECT count(*) AS c FROM {{T}} WHERE {duck or arc}", cols=["c"])
    add(f"wg_{nm}", f"SELECT k2 AS k2, count(*) AS c FROM {{T}} WHERE {arc} GROUP BY k2", f"SELECT k2 AS k2, count(*) AS c FROM {{T}} WHERE {duck or arc} GROUP BY k2", cols=["k2", "c"])

# 6. Cypher counterparts (Cypher sorts NULL last ascending)
add("cy_cnt", "MATCH (n:{T}) RETURN count(*) AS c", "SELECT count(*) AS c FROM {T}", lang="opencypher", cols=["c"])
for f in ["k", "g", "i", "d", "dec", "m", "b"]:
    add(f"cy_cnt_{f}", f"MATCH (n:{{T}}) RETURN count(n.{f}) AS c", f"SELECT count({f}) AS c FROM {{T}}", lang="opencypher", cols=["c"])
    add(f"cy_cntd_{f}", f"MATCH (n:{{T}}) RETURN count(DISTINCT n.{f}) AS c", f"SELECT count(DISTINCT {f}) AS c FROM {{T}}", lang="opencypher", cols=["c"])
for f in ["i", "d", "dec", "l", "m", "big"]:
    add(f"cy_agg_{f}", f"MATCH (n:{{T}}) RETURN count(n.{f}) AS c, sum(n.{f}) AS s, avg(n.{f}) AS a, min(n.{f}) AS mn, max(n.{f}) AS mx",
        f"SELECT count({f}) AS c, coalesce(sum({f}),0) AS s, avg({f}) AS a, min({f}) AS mn, max({f}) AS mx FROM {{T}}", lang="opencypher",
        cols=["c", "s", "a", "mn", "mx"])
    add(f"cy_grp_k_{f}", f"MATCH (n:{{T}}) RETURN n.k AS k, count(n.{f}) AS c, sum(n.{f}) AS s, avg(n.{f}) AS a, min(n.{f}) AS mn, max(n.{f}) AS mx",
        f"SELECT k AS k, count({f}) AS c, coalesce(sum({f}),0) AS s, avg({f}) AS a, min({f}) AS mn, max({f}) AS mx FROM {{T}} GROUP BY k", lang="opencypher",
        cols=["k", "c", "s", "a", "mn", "mx"])
for key in ["k", "g", "m", "dec", "b", "d"]:
    add(f"cy_grp_{key}", f"MATCH (n:{{T}}) RETURN n.{key} AS key, count(*) AS c", f"SELECT {key} AS key, count(*) AS c FROM {{T}} GROUP BY {key}",
        lang="opencypher", cols=["key", "c"])
    add(f"cy_dist_{key}", f"MATCH (n:{{T}}) RETURN DISTINCT n.{key} AS key", f"SELECT DISTINCT {key} AS key FROM {{T}}", lang="opencypher", cols=["key"])
add("cy_grp_k_k2", "MATCH (n:{T}) RETURN n.k AS k, n.k2 AS k2, count(*) AS c", "SELECT k, k2, count(*) AS c FROM {T} GROUP BY k, k2", lang="opencypher", cols=["k", "k2", "c"])
add("cy_empty", "MATCH (n:{T}) WHERE n.id < 0 RETURN count(*) AS c, sum(n.i) AS s, avg(n.i) AS a, min(n.i) AS mn, max(n.i) AS mx",
    "SELECT count(*) AS c, coalesce(sum(i),0) AS s, avg(i) AS a, min(i) AS mn, max(i) AS mx FROM {T} WHERE id < 0", lang="opencypher", cols=["c", "s", "a", "mn", "mx"])
add("cy_nullonly", "MATCH (n:{T}) WHERE n.k = 17 RETURN count(n.i) AS c, sum(n.i) AS s, avg(n.i) AS a, min(n.i) AS mn, max(n.i) AS mx",
    "SELECT count(i) AS c, coalesce(sum(i),0) AS s, avg(i) AS a, min(i) AS mn, max(i) AS mx FROM {T} WHERE k = 17", lang="opencypher", cols=["c", "s", "a", "mn", "mx"])
for key in ["k", "d", "s", "g", "dec", "m"]:
    add(f"cy_ord_{key}_asc", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v LIMIT 40",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS LAST LIMIT 40", lang="opencypher", mode="ord", cols=["v"])
    add(f"cy_ord_{key}_desc", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v DESC LIMIT 40",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} DESC NULLS FIRST LIMIT 40", lang="opencypher", mode="ord", cols=["v"])
    add(f"cy_ord_{key}_skip", f"MATCH (n:{{T}}) RETURN n.{key} AS v ORDER BY v SKIP 3000 LIMIT 30",
        f"SELECT {key} AS v FROM {{T}} ORDER BY {key} ASC NULLS LAST LIMIT 30 OFFSET 3000", lang="opencypher", mode="ord", cols=["v"])
add("cy_grp_ord", "MATCH (n:{T}) RETURN n.k AS k, count(*) AS c ORDER BY c DESC, k ASC LIMIT 5",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY c DESC, k ASC NULLS LAST LIMIT 5", lang="opencypher", mode="ord", cols=["k", "c"])
CW = [
    ("neq", "n.k <> 5", "k <> 5"),
    ("not_gt", "NOT (n.k > 10)", "NOT (k > 10)"),
    ("is_null", "n.k IS NULL", "k IS NULL"),
    ("in_null", "n.k IN [1, 2, null]", "k IN (1, 2, NULL)"),
    ("not_in_null", "NOT (n.k IN [1, 2, null])", "NOT (k IN (1, 2, NULL))"),
    ("d_eq0", "n.d = 0", "d = 0"),
    ("d_eq_neg0", "n.d = -0.0", "d = -0.0"),
    ("m_eq", "n.m = 3", "m = 3"),
    ("dec_eq", "n.dec = 1.5", "dec = 1.5"),
    ("g_lt", "n.g < 'b'", "g < 'b'"),
    ("s_ge_emoji", "n.s >= '\U0001F600'", "s >= '\U0001F600'"),
    ("b_neq", "n.b <> true", "b <> true"),
]
for nm, arc, duck in CW:
    add(f"cyw_{nm}", f"MATCH (n:{{T}}) WHERE {arc} RETURN count(*) AS c", f"SELECT count(*) AS c FROM {{T}} WHERE {duck}", lang="opencypher", cols=["c"])


# min/max consistency with ORDER BY, range min/max rewrite, signed zero
for f in ["s", "g", "d", "dec", "i"]:
    add(f"top1_desc_{f}", f"SELECT {f} AS v FROM {{T}} WHERE {f} IS NOT NULL ORDER BY {f} DESC LIMIT 1", cols=["v"])
    add(f"top1_asc_{f}", f"SELECT {f} AS v FROM {{T}} WHERE {f} IS NOT NULL ORDER BY {f} ASC LIMIT 1", cols=["v"])
add("rmax_s", "SELECT max(s) AS mx FROM {T} WHERE s > 'a'", cols=["mx"])
add("rmin_s", "SELECT min(s) AS mn FROM {T} WHERE s >= 'z'", cols=["mn"])
add("rmax_g", "SELECT max(g) AS mx FROM {T} WHERE g >= 'Z'", cols=["mx"])
add("rmax_d", "SELECT max(d) AS mx FROM {T} WHERE d <= 0", cols=["mx"])
add("rmin_d", "SELECT min(d) AS mn FROM {T} WHERE d >= 0", cols=["mn"])
add("rmin_d2", "SELECT min(d) AS mn FROM {T} WHERE d > -0.5", cols=["mn"])
add("rmax_i", "SELECT max(i) AS mx FROM {T} WHERE i < 500", cols=["mx"])
add("rmin_dec", "SELECT min(dec) AS mn FROM {T} WHERE dec > 5", cols=["mn"])
add("zero_cnt_range", "SELECT count(*) AS c FROM {T} WHERE d >= -0.0 AND d <= 0.0", cols=["c"])
add("zero_minmax", "SELECT min(d) AS mn, max(d) AS mx, count(*) AS c FROM {T} WHERE d > -0.001 AND d < 0.001", cols=["mn", "mx", "c"])
add("ord_count_star", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY count(*) DESC LIMIT 3",
    "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k ORDER BY count(*) DESC LIMIT 3", mode="ord", cols=["k", "c"])
add("ord_max_expr", "SELECT g AS g, max(i) AS mx FROM {T} GROUP BY g ORDER BY max(i) ASC LIMIT 4",
    "SELECT g AS g, max(i) AS mx FROM {T} GROUP BY g ORDER BY max(i) ASC NULLS FIRST LIMIT 4", mode="ord", cols=["g", "mx"])
for f in ["s", "g"]:
    add(f"cy_minmax_{f}", f"MATCH (n:{{T}}) RETURN min(n.{f}) AS mn, max(n.{f}) AS mx", f"SELECT min({f}) AS mn, max({f}) AS mx FROM {{T}}", lang="opencypher", cols=["mn", "mx"])
    add(f"cy_max_{f}", f"MATCH (n:{{T}}) RETURN max(n.{f}) AS mx", f"SELECT max({f}) AS mx FROM {{T}}", lang="opencypher", cols=["mx"])
    add(f"cy_min_{f}", f"MATCH (n:{{T}}) RETURN min(n.{f}) AS mn", f"SELECT min({f}) AS mn FROM {{T}}", lang="opencypher", cols=["mn"])
    add(f"cy_grp_minmax_{f}", f"MATCH (n:{{T}}) RETURN n.k AS k, min(n.{f}) AS mn, max(n.{f}) AS mx", f"SELECT k, min({f}) AS mn, max({f}) AS mx FROM {{T}} GROUP BY k", lang="opencypher", cols=["k", "mn", "mx"])
for f in ["d", "i", "dec"]:
    add(f"cy_max_{f}", f"MATCH (n:{{T}}) RETURN max(n.{f}) AS mx", f"SELECT max({f}) AS mx FROM {{T}}", lang="opencypher", cols=["mx"])
    add(f"cy_min_{f}", f"MATCH (n:{{T}}) RETURN min(n.{f}) AS mn", f"SELECT min({f}) AS mn FROM {{T}}", lang="opencypher", cols=["mn"])
add("cyw_d_ge0", "MATCH (n:{T}) WHERE n.d >= 0 RETURN count(*) AS c", "SELECT count(*) AS c FROM {T} WHERE d >= 0", lang="opencypher", cols=["c"])
add("cyw_d_lt0", "MATCH (n:{T}) WHERE n.d < 0 RETURN count(*) AS c", "SELECT count(*) AS c FROM {T} WHERE d < 0", lang="opencypher", cols=["c"])
add("cyw_d_range0", "MATCH (n:{T}) WHERE n.d >= 0 AND n.d <= 0 RETURN count(*) AS c", "SELECT count(*) AS c FROM {T} WHERE d >= 0 AND d <= 0", lang="opencypher", cols=["c"])
add("cyw_d_in0", "MATCH (n:{T}) WHERE n.d IN [0.0] RETURN count(*) AS c", "SELECT count(*) AS c FROM {T} WHERE d IN (0.0)", lang="opencypher", cols=["c"])
add("w_d_in0", "SELECT count(*) AS c FROM {T} WHERE d IN [0.0]", "SELECT count(*) AS c FROM {T} WHERE d IN (0.0)", cols=["c"])
add("w_d_in_neg0", "SELECT count(*) AS c FROM {T} WHERE d IN [-0.0]", "SELECT count(*) AS c FROM {T} WHERE d IN (-0.0)", cols=["c"])
add("cy_ord_d_zero", "MATCH (n:{T}) WHERE n.d >= -0.5 AND n.d <= 0.5 RETURN n.d AS v ORDER BY v LIMIT 60",
    "SELECT d AS v FROM {T} WHERE d >= -0.5 AND d <= 0.5 ORDER BY d LIMIT 60", lang="opencypher", mode="ord", cols=["v"])


# round 2: composite keys, LIMIT after GROUP BY / DISTINCT (any subset of the right rows), more ORDER BY shapes
add("c_eq2", "SELECT count(*) AS c FROM {T} WHERE k = 3 AND k2 = 1", cols=["c"])
add("c_eq_null2", "SELECT count(*) AS c FROM {T} WHERE k = 3 AND k2 IS NULL", cols=["c"])
add("c_null_eq", "SELECT count(*) AS c FROM {T} WHERE k IS NULL AND k2 = 1", cols=["c"])
add("c_eq_range", "SELECT count(*) AS c FROM {T} WHERE k = 3 AND k2 > 1", cols=["c"])
add("c_eq_range2", "SELECT count(*) AS c FROM {T} WHERE k = 3 AND k2 >= 1 AND k2 < 4", cols=["c"])
add("c_prefix", "SELECT count(*) AS c FROM {T} WHERE k = 7", cols=["c"])
add("c_in", "SELECT count(*) AS c FROM {T} WHERE k IN [3, 7] AND k2 = 2", "SELECT count(*) AS c FROM {T} WHERE k IN (3, 7) AND k2 = 2", cols=["c"])
add("c_ord", "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k, k2 LIMIT 50",
    "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k NULLS FIRST, k2 NULLS FIRST LIMIT 50", mode="ord", cols=["k", "k2"])
add("c_ord_desc", "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k DESC, k2 DESC LIMIT 50",
    "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k DESC NULLS LAST, k2 DESC NULLS LAST LIMIT 50", mode="ord", cols=["k", "k2"])
add("c_ord_mixed", "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k ASC, k2 DESC LIMIT 50",
    "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k ASC NULLS FIRST, k2 DESC NULLS LAST LIMIT 50", mode="ord", cols=["k", "k2"])
add("c_eq_ord", "SELECT k2 AS k2, id AS id FROM {T} WHERE k = 5 ORDER BY k2 DESC, id LIMIT 30",
    "SELECT k2 AS k2, id AS id FROM {T} WHERE k = 5 ORDER BY k2 DESC NULLS LAST, id LIMIT 30", mode="ord", cols=["k2", "id"])
add("c_grp", "SELECT k AS k, k2 AS k2, count(*) AS c FROM {T} WHERE k = 5 GROUP BY k, k2", cols=["k", "k2", "c"])
add("c_gs_eq", "SELECT count(*) AS c FROM {T} WHERE g = 'a' AND s = 'b'", cols=["c"])
add("c_gs_range", "SELECT count(*) AS c FROM {T} WHERE g = 'a' AND s > 'b'", cols=["c"])
add("c_gs_range_uni", "SELECT count(*) AS c FROM {T} WHERE g = '\U0001F600' AND s >= '\uff5a'", cols=["c"])
add("c_gs_ord", "SELECT g AS g, s AS s FROM {T} ORDER BY g, s LIMIT 60",
    "SELECT g AS g, s AS s FROM {T} ORDER BY g NULLS FIRST, s NULLS FIRST LIMIT 60", mode="ord", cols=["g", "s"])
add("c_gs_eq_ord", "SELECT s AS s FROM {T} WHERE g = 'B' ORDER BY s DESC LIMIT 20",
    "SELECT s AS s FROM {T} WHERE g = 'B' ORDER BY s DESC NULLS LAST LIMIT 20", mode="ord", cols=["s"])
add("sub_grp_lim", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k LIMIT 7", "SELECT k AS k, count(*) AS c FROM {T} GROUP BY k", mode="subset:7", cols=["k", "c"])
add("sub_grp_lim_sum", "SELECT g AS g, sum(i) AS s, max(d) AS mx FROM {T} GROUP BY g LIMIT 5",
    "SELECT g AS g, coalesce(sum(i),0) AS s, max(d) AS mx FROM {T} GROUP BY g", mode="subset:5", cols=["g", "s", "mx"])
add("sub_grp_skip", "SELECT k AS k, k2 AS k2, count(*) AS c FROM {T} GROUP BY k, k2 SKIP 3 LIMIT 10",
    "SELECT k AS k, k2 AS k2, count(*) AS c FROM {T} GROUP BY k, k2", mode="subset:10", cols=["k", "k2", "c"])
add("sub_grp_where_lim", "SELECT k AS k, count(*) AS c FROM {T} WHERE i > 0 GROUP BY k LIMIT 4",
    "SELECT k AS k, count(*) AS c FROM {T} WHERE i > 0 GROUP BY k", mode="subset:4", cols=["k", "c"])
add("sub_dist_lim", "SELECT DISTINCT g AS g FROM {T} LIMIT 5", "SELECT DISTINCT g AS g FROM {T}", mode="subset:5", cols=["g"])
add("sub_dist_skip", "SELECT DISTINCT k AS k, b AS b FROM {T} SKIP 4 LIMIT 6", "SELECT DISTINCT k AS k, b AS b FROM {T}", mode="subset:6", cols=["k", "b"])
add("cnt_where_idx", "SELECT count(*) AS c FROM {T} WHERE k = 4", cols=["c"])
add("cnt_where_range_idx", "SELECT count(*) AS c FROM {T} WHERE i >= 990", cols=["c"])
add("cnt_where_s_prefix", "SELECT count(*) AS c FROM {T} WHERE s LIKE 'b%'", cols=["c"])
add("cnt_k_skip", "SELECT count(*) AS c FROM {T} SKIP 0 LIMIT 1", "SELECT count(*) AS c FROM {T}", cols=["c"])
add("max_i_where", "SELECT max(i) AS mx, min(i) AS mn FROM {T} WHERE k = 2", cols=["mx", "mn"])
add("max_s_where", "SELECT max(s) AS mx FROM {T} WHERE k = 2 AND s < 'z'", cols=["mx"])
add("sum_case", "SELECT sum(CASE WHEN i > 0 THEN 1 ELSE 0 END) AS p FROM {T}", cols=["p"])
add("cnt_case_null", "SELECT count(CASE WHEN k > 10 THEN 1 END) AS p FROM {T}", cols=["p"])
add("grp_case", "SELECT CASE WHEN k > 10 THEN 'hi' WHEN k IS NULL THEN 'none' ELSE 'lo' END AS band, count(*) AS c FROM {T} GROUP BY band",
    "SELECT CASE WHEN k > 10 THEN 'hi' WHEN k IS NULL THEN 'none' ELSE 'lo' END AS band, count(*) AS c FROM {T} GROUP BY band", cols=["band", "c"])
add("grp_ifnull", "SELECT ifnull(g, '?') AS g, count(*) AS c FROM {T} GROUP BY ifnull(g, '?')", "SELECT coalesce(g, '?') AS g, count(*) AS c FROM {T} GROUP BY coalesce(g, '?')", cols=["g", "c"])
add("ord_ifnull", "SELECT id AS id FROM {T} ORDER BY ifnull(k, 100) DESC, id LIMIT 20", "SELECT id AS id FROM {T} ORDER BY coalesce(k, 100) DESC, id LIMIT 20", mode="ord", cols=["id"])
add("cy_cnt_where", "MATCH (n:{T}) WHERE n.k = 4 RETURN count(n) AS c", "SELECT count(*) AS c FROM {T} WHERE k = 4", lang="opencypher", cols=["c"])
add("cy_c_eq2", "MATCH (n:{T}) WHERE n.k = 3 AND n.k2 = 1 RETURN count(*) AS c", "SELECT count(*) AS c FROM {T} WHERE k = 3 AND k2 = 1", lang="opencypher", cols=["c"])
add("cy_c_ord", "MATCH (n:{T}) RETURN n.k AS k, n.k2 AS k2 ORDER BY k, k2 LIMIT 50",
    "SELECT k AS k, k2 AS k2 FROM {T} ORDER BY k NULLS LAST, k2 NULLS LAST LIMIT 50", lang="opencypher", mode="ord", cols=["k", "k2"])
add("cy_range_ord", "MATCH (n:{T}) WHERE n.i > 900 RETURN n.i AS i ORDER BY i LIMIT 20", "SELECT i AS i FROM {T} WHERE i > 900 ORDER BY i LIMIT 20", lang="opencypher", mode="ord", cols=["i"])
add("cy_range_desc", "MATCH (n:{T}) WHERE n.i < -900 RETURN n.i AS i ORDER BY i DESC LIMIT 20", "SELECT i AS i FROM {T} WHERE i < -900 ORDER BY i DESC LIMIT 20", lang="opencypher", mode="ord", cols=["i"])
add("cy_with_agg", "MATCH (n:{T}) WITH n.k AS k, count(*) AS c WHERE c > 2800 RETURN k, c", "SELECT k, count(*) AS c FROM {T} GROUP BY k HAVING count(*) > 2800", lang="opencypher", cols=["k", "c"])
add("cy_collect_size", "MATCH (n:{T}) WHERE n.k = 3 RETURN size(collect(n.i)) AS c", "SELECT count(i) AS c FROM {T} WHERE k = 3", lang="opencypher", cols=["c"])
add("cy_dist_cnt", "MATCH (n:{T}) WITH DISTINCT n.k AS k RETURN count(*) AS c", "SELECT count(*) AS c FROM (SELECT DISTINCT k FROM {T})", lang="opencypher", cols=["c"])

with open("queries.tsv", "w", encoding="utf-8") as f:
    for q in Q:
        for x in q:
            assert "\t" not in x and "\n" not in x, q
        f.write("\t".join(q) + "\n")
print(len(Q), "queries")
