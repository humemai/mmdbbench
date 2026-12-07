"""Round 3: expressions over aggregates, aggregates in subqueries/LET/UNWIND/expand, odd shapes."""
import queries as base  # noqa: F401  (re-runs base and writes queries.tsv; we only need add())
Q = []


def add(name, arc, duck=None, mode="set", types="ALL", lang="sql", cols=None):
    Q.append((name, lang, mode, types, ",".join(cols), arc, duck if duck is not None else arc))


add("e_cnt_plus", "SELECT count(*) + 1 AS c FROM {T}", cols=["c"])
add("e_sum_div_cnt", "SELECT sum(i) / count(i) AS a FROM {T}", "SELECT sum(i) / count(i) AS a FROM {T}", cols=["a"])
add("e_range", "SELECT k AS k, max(i) - min(i) AS r FROM {T} GROUP BY k", cols=["k", "r"])
add("e_agg_first", "SELECT count(*) AS c, k AS k FROM {T} GROUP BY k", cols=["c", "k"])
add("e_avg_times", "SELECT avg(i) * 2 AS a FROM {T}", cols=["a"])
add("e_abs_sum", "SELECT abs(sum(i)) AS a FROM {T}", cols=["a"])
add("e_key_expr", "SELECT k * 10 AS kk, count(*) AS c FROM {T} GROUP BY k", "SELECT k * 10 AS kk, count(*) AS c FROM {T} GROUP BY k", cols=["kk", "c"])
add("e_key_expr2", "SELECT k * 10 AS kk, sum(i) AS s FROM {T} WHERE k IS NOT NULL GROUP BY k", "SELECT k * 10 AS kk, coalesce(sum(i),0) AS s FROM {T} WHERE k IS NOT NULL GROUP BY k", cols=["kk", "s"])
add("e_two_aggs_same", "SELECT k AS k, count(*) AS a, count(*) AS b FROM {T} GROUP BY k", cols=["k", "a", "b"])
add("e_agg_ratio", "SELECT k AS k, count(i) * 1.0 / count(*) AS r FROM {T} GROUP BY k", "SELECT k AS k, count(i) * 1.0 / count(*) AS r FROM {T} GROUP BY k", cols=["k", "r"])
add("e_min_max_eq", "SELECT k AS k, min(k2) = max(k2) AS same FROM {T} GROUP BY k", cols=["k", "same"])
add("e_cnt_dist_expr", "SELECT count(DISTINCT k % 3) AS c FROM {T}", cols=["c"])
add("e_sum_expr", "SELECT sum(i * 2 + 1) AS s FROM {T}", cols=["s"])
add("e_sum_ifnull", "SELECT sum(ifnull(i, 0)) AS s FROM {T}", "SELECT sum(coalesce(i, 0)) AS s FROM {T}", cols=["s"])
add("e_avg_ifnull", "SELECT avg(ifnull(i, 0)) AS a FROM {T}", "SELECT avg(coalesce(i, 0)) AS a FROM {T}", cols=["a"])
add("e_max_len", "SELECT max(s.length()) AS m FROM {T}", "SELECT max(length(s)) AS m FROM {T}", cols=["m"])
add("e_grp_len", "SELECT g.length() AS n, count(*) AS c FROM {T} WHERE g IS NOT NULL GROUP BY g.length()", "SELECT length(g) AS n, count(*) AS c FROM {T} WHERE g IS NOT NULL GROUP BY length(g)", cols=["n", "c"])
add("e_sub_cnt_grp", "SELECT count(*) AS n, sum(c) AS t FROM (SELECT k AS k, k2 AS k2, count(*) AS c FROM {T} GROUP BY k, k2)", cols=["n", "t"])
add("e_sub_sub", "SELECT max(t) AS mx FROM (SELECT k AS k, sum(c) AS t FROM (SELECT k AS k, k2 AS k2, count(*) AS c FROM {T} GROUP BY k, k2) GROUP BY k)", cols=["mx"])
add("e_sub_where_order", "SELECT k AS k, c AS c FROM (SELECT k AS k, count(*) AS c FROM {T} WHERE i > 0 GROUP BY k) ORDER BY c DESC, k LIMIT 3",
    "SELECT k AS k, count(*) AS c FROM {T} WHERE i > 0 GROUP BY k ORDER BY c DESC, k NULLS FIRST LIMIT 3", mode="ord", cols=["k", "c"])
add("e_unwind_cnt", "SELECT count(*) AS c FROM (SELECT [k, k2] AS pair FROM {T} WHERE k = 3 UNWIND pair)", "SELECT 2 * count(*) AS c FROM {T} WHERE k = 3", cols=["c"])
add("e_let_global", "SELECT $t[0].c AS c FROM {T} LET $t = (SELECT count(*) AS c FROM {T} WHERE k = 1) LIMIT 1", "SELECT (SELECT count(*) FROM {T} WHERE k = 1) AS c", cols=["c"], types="SMALL")
add("e_list_agg", "SELECT k AS k, list(k2).size() AS n FROM {T} GROUP BY k", "SELECT k AS k, count(k2) AS n FROM {T} GROUP BY k", cols=["k", "n"])
add("e_set_agg", "SELECT k AS k, set(k2).size() AS n FROM {T} GROUP BY k", "SELECT k AS k, count(DISTINCT k2) AS n FROM {T} GROUP BY k", cols=["k", "n"])
add("e_median", "SELECT median(i) AS m FROM {T}", "SELECT quantile_disc(i, 0.5) AS m FROM {T}", cols=["m"])
add("e_stddev", "SELECT stddev(i) AS s FROM {T}", "SELECT stddev_pop(i) AS s FROM {T}", cols=["s"])
add("e_stddev_samp", "SELECT stddev(i) AS s FROM {T}", "SELECT stddev_samp(i) AS s FROM {T}", cols=["s"])
add("e_variance", "SELECT variance(i) AS v FROM {T}", "SELECT var_pop(i) AS v FROM {T}", cols=["v"])
add("e_variance_samp", "SELECT variance(i) AS v FROM {T}", "SELECT var_samp(i) AS v FROM {T}", cols=["v"])
add("e_grp_stddev", "SELECT k AS k, stddev(d) AS s, variance(d) AS v FROM {T} GROUP BY k", "SELECT k AS k, stddev_samp(d) AS s, var_samp(d) AS v FROM {T} GROUP BY k", cols=["k", "s", "v"])
add("e_grp_stddev_pop", "SELECT k AS k, stddevp(d) AS s, variancep(d) AS v FROM {T} GROUP BY k", "SELECT k AS k, stddev_pop(d) AS s, var_pop(d) AS v FROM {T} GROUP BY k", cols=["k", "s", "v"])
add("e_mode", "SELECT mode(k2) AS m FROM {T} WHERE k = 3", cols=["m"])
add("e_percentile", "SELECT percentile(i, 0.9) AS p FROM {T}", "SELECT quantile_disc(i, 0.9) AS p FROM {T}", cols=["p"])
add("e_grp_median", "SELECT k AS k, median(i) AS m FROM {T} GROUP BY k", "SELECT k AS k, quantile_disc(i, 0.5) AS m FROM {T} GROUP BY k", cols=["k", "m"])
add("cy_e_stdev", "MATCH (n:{T}) RETURN stDev(n.i) AS s, stDevP(n.i) AS p", "SELECT stddev_samp(i) AS s, stddev_pop(i) AS p FROM {T}", lang="opencypher", cols=["s", "p"])
add("cy_e_percentile", "MATCH (n:{T}) RETURN percentileDisc(n.i, 0.5) AS d, percentileCont(n.i, 0.5) AS c", "SELECT quantile_disc(i, 0.5) AS d, quantile_cont(i, 0.5) AS c FROM {T}", lang="opencypher", cols=["d", "c"])
add("cy_e_grp_stdev", "MATCH (n:{T}) RETURN n.k AS k, stDev(n.d) AS s", "SELECT k AS k, stddev_samp(d) AS s FROM {T} GROUP BY k", lang="opencypher", cols=["k", "s"])
add("cy_e_collect_dist", "MATCH (n:{T}) WHERE n.k = 3 RETURN size(collect(DISTINCT n.k2)) AS c", "SELECT count(DISTINCT k2) AS c FROM {T} WHERE k = 3", lang="opencypher", cols=["c"])
add("cy_e_sum_expr", "MATCH (n:{T}) RETURN sum(n.i * 2 + 1) AS s", "SELECT sum(i * 2 + 1) AS s FROM {T}", lang="opencypher", cols=["s"])
add("cy_e_avg_ratio", "MATCH (n:{T}) RETURN n.k AS k, count(n.i) * 1.0 / count(*) AS r", "SELECT k AS k, count(i) * 1.0 / count(*) AS r FROM {T} GROUP BY k", lang="opencypher", cols=["k", "r"])
add("cy_e_with_order_lim", "MATCH (n:{T}) WITH n.k AS k, sum(n.i) AS s ORDER BY s DESC LIMIT 3 RETURN k, s",
    "SELECT k, coalesce(sum(i),0) AS s FROM {T} GROUP BY k ORDER BY s DESC LIMIT 3", lang="opencypher", mode="ord", cols=["k", "s"])
add("cy_e_count_dist_two", "MATCH (n:{T}) RETURN count(DISTINCT [n.k, n.k2]) AS c", "SELECT count(*) AS c FROM (SELECT DISTINCT k, k2 FROM {T})", lang="opencypher", cols=["c"])

with open("queries3.tsv", "w", encoding="utf-8") as f:
    for q in Q:
        for x in q:
            assert "\t" not in x and "\n" not in x, q
        f.write("\t".join(q) + "\n")
print(len(Q), "queries")
