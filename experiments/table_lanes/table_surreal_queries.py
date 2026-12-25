"""The 22 TPC-H queries in SurrealQL (the validation parameters of `qgen -d`), for the table-lane class `SurrealEngine` (humemai/mmdbbench#328).

Pure text: no import of the SDK, so a test can check every query without a server. One table per TPC-H table, the record id is the primary key (one column: the value, `partsupp` and
`lineitem`: the array of the two columns), money is `decimal` and dates are `date`: a date constant is `pd'...'` and a fraction is
`0.05dec`, because a float constant is not equal to the decimal it looks like. SurrealQL has no JOIN (https://surrealdb.com/docs/surrealql/statements/select): a related row is
reached by record id, `type::record('orders', l_orderkey).o_orderdate` (https://surrealdb.com/docs/surrealql/functions/database/type#typerecord), a correlated subquery is
`(SELECT ... FROM t WHERE k = $parent.x)`, a scalar subquery over the whole set is a `LET` in a block `RETURN { LET ...; RETURN (SELECT ...); }` (the block is one expression, so one
call of the SDK answers it), a `LIKE` is `string::starts_with`, `string::ends_with`, `string::contains` or `string::matches` with a regex
(https://surrealdb.com/docs/surrealql/functions/database/string), a conditional aggregate is `IF ... { } ELSE { }` inside `math::sum`. Every one of the 22 queries has a form in SurrealQL, so no
query of this class is `cannot express`; a wrong answer is `wrong` and a server error is `error`. Each query returns one object per row with the output columns of the MongoDB translation
(`table_mongo_queries.QUERIES[n][2]`). A query without GROUP BY (Q6, Q14, Q17, Q19) answers no row when nothing matched, which the class turns into one row of NULL as SQL does.
The parameters each translation relies on are those of the MongoDB translation of the same query (`table_mongo_queries.QUERIES[n][4]`), which the class checks against the text it is given.
"""

REV = "l_extendedprice * (1 - l_discount)"
CODES = "['13', '31', '23', '29', '30', '18', '17']"


def R(table, key):
    return f"type::record('{table}', {key})"


def nation_name(key):
    return f"{R('nation', key)}.n_name"


def year(col):
    return f"time::year({col})"


def block(*statements):
    """The statements in one `RETURN { ...; }` expression; the last one is the answer."""
    return "RETURN {\n" + "\n".join(statements) + "\n};"


SURREALQL = {
    1: f"""SELECT l_returnflag, l_linestatus, math::sum(l_quantity) AS sum_qty, math::sum(l_extendedprice) AS sum_base_price, math::sum({REV}) AS sum_disc_price,
  math::sum({REV} * (1 + l_tax)) AS sum_charge, math::mean(l_quantity) AS avg_qty, math::mean(l_extendedprice) AS avg_price, math::mean(l_discount) AS avg_disc, count() AS count_order
  FROM lineitem WHERE l_shipdate <= pd'1998-09-02' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus""",
    2: block(
        f"LET $es = (SELECT VALUE s_suppkey FROM supplier WHERE {R('region', R('nation', 's_nationkey') + '.n_regionkey')}.r_name = 'EUROPE');",
        "LET $pk = (SELECT VALUE p_partkey FROM part WHERE p_size = 15 AND string::ends_with(p_type, 'BRASS'));",
        "LET $c = (SELECT ps_partkey AS pk, ps_suppkey AS sk, ps_supplycost AS cost FROM partsupp WHERE ps_partkey IN $pk AND ps_suppkey IN $es);",
        "LET $m = (SELECT pk, math::min(cost) AS mc FROM $c GROUP BY pk);",
        f"""RETURN (SELECT {R("supplier", "sk")}.s_acctbal AS s_acctbal, {R("supplier", "sk")}.s_name AS s_name, {nation_name(R("supplier", "sk") + ".s_nationkey")} AS n_name, pk AS p_partkey,
  {R("part", "pk")}.p_mfgr AS p_mfgr, {R("supplier", "sk")}.s_address AS s_address, {R("supplier", "sk")}.s_phone AS s_phone, {R("supplier", "sk")}.s_comment AS s_comment
  FROM $c WHERE cost = array::first((SELECT VALUE mc FROM $m WHERE pk = $parent.pk)) ORDER BY s_acctbal DESC, n_name, s_name, p_partkey LIMIT 100);""",
    ),
    3: block(
        f"""LET $j = (SELECT l_orderkey, {REV} AS rev, {R("orders", "l_orderkey")}.o_orderdate AS o_orderdate, {R("orders", "l_orderkey")}.o_shippriority AS o_shippriority,
  {R("customer", R("orders", "l_orderkey") + ".o_custkey")}.c_mktsegment AS seg FROM lineitem WHERE l_shipdate > pd'1995-03-15');""",
        """RETURN (SELECT l_orderkey, math::sum(rev) AS revenue, o_orderdate, o_shippriority FROM (SELECT * FROM $j WHERE o_orderdate < pd'1995-03-15' AND seg = 'BUILDING')
  GROUP BY l_orderkey, o_orderdate, o_shippriority ORDER BY revenue DESC, o_orderdate LIMIT 10);""",
    ),
    4: f"""SELECT o_orderpriority, count() AS order_count FROM (SELECT {R("orders", "l_orderkey")}.o_orderpriority AS o_orderpriority, {R("orders", "l_orderkey")}.o_orderdate AS od
  FROM (SELECT l_orderkey FROM lineitem WHERE l_commitdate < l_receiptdate GROUP BY l_orderkey)) WHERE od >= pd'1993-07-01' AND od < pd'1993-10-01'
  GROUP BY o_orderpriority ORDER BY o_orderpriority""",
    5: block(
        f"""LET $j = (SELECT {REV} AS rev, {R("supplier", "l_suppkey")}.s_nationkey AS sn, {R("customer", R("orders", "l_orderkey") + ".o_custkey")}.c_nationkey AS cn,
  {R("orders", "l_orderkey")}.o_orderdate AS od FROM lineitem);""",
        f"""RETURN (SELECT n_name, math::sum(rev) AS revenue FROM (SELECT rev, {nation_name("sn")} AS n_name FROM $j WHERE sn = cn AND od >= pd'1994-01-01' AND od < pd'1995-01-01'
  AND {R("region", R("nation", "sn") + ".n_regionkey")}.r_name = 'ASIA') GROUP BY n_name ORDER BY revenue DESC);""",
    ),
    6: """SELECT IF n > 0 { s } ELSE { NULL } AS revenue FROM (SELECT math::sum(l_extendedprice * l_discount) AS s, count() AS n FROM lineitem
  WHERE l_shipdate >= pd'1994-01-01' AND l_shipdate < pd'1995-01-01' AND l_discount >= 0.05dec AND l_discount <= 0.07dec AND l_quantity < 24 GROUP ALL)""",
    7: f"""SELECT supp_nation, cust_nation, l_year, math::sum(rev) AS revenue FROM (
  SELECT {nation_name(R("supplier", "l_suppkey") + ".s_nationkey")} AS supp_nation,
    {nation_name(R("customer", R("orders", "l_orderkey") + ".o_custkey") + ".c_nationkey")} AS cust_nation, {year("l_shipdate")} AS l_year, {REV} AS rev
  FROM lineitem WHERE l_shipdate >= pd'1995-01-01' AND l_shipdate <= pd'1996-12-31')
  WHERE (supp_nation = 'FRANCE' AND cust_nation = 'GERMANY') OR (supp_nation = 'GERMANY' AND cust_nation = 'FRANCE')
  GROUP BY supp_nation, cust_nation, l_year ORDER BY supp_nation, cust_nation, l_year""",
    8: block(
        "LET $pk = (SELECT VALUE p_partkey FROM part WHERE p_type = 'ECONOMY ANODIZED STEEL');",
        f"""LET $j = (SELECT {REV} AS vol, {R("orders", "l_orderkey")}.o_orderdate AS od, {nation_name(R("supplier", "l_suppkey") + ".s_nationkey")} AS sn,
  {R("region", R("nation", R("customer", R("orders", "l_orderkey") + ".o_custkey") + ".c_nationkey") + ".n_regionkey")}.r_name AS rn FROM lineitem WHERE l_partkey IN $pk);""",
        f"""RETURN (SELECT o_year, b / t AS mkt_share FROM (SELECT {year("od")} AS o_year, math::sum(IF sn = 'BRAZIL' {{ vol }} ELSE {{ 0 }}) AS b, math::sum(vol) AS t
  FROM $j WHERE od >= pd'1995-01-01' AND od <= pd'1996-12-31' AND rn = 'AMERICA' GROUP BY o_year) ORDER BY o_year);""",
    ),
    9: block(
        "LET $pk = (SELECT VALUE p_partkey FROM part WHERE string::contains(p_name, 'green'));",
        f"""LET $j = (SELECT {nation_name(R("supplier", "l_suppkey") + ".s_nationkey")} AS nation, {year(R("orders", "l_orderkey") + ".o_orderdate")} AS o_year,
  {REV} - {R("partsupp", "[l_partkey, l_suppkey]")}.ps_supplycost * l_quantity AS amount FROM lineitem WHERE l_partkey IN $pk);""",
        "RETURN (SELECT nation, o_year, math::sum(amount) AS sum_profit FROM $j GROUP BY nation, o_year ORDER BY nation, o_year DESC);",
    ),
    10: block(
        f"""LET $j = (SELECT {REV} AS rev, {R("orders", "l_orderkey")}.o_custkey AS c_custkey FROM lineitem WHERE l_returnflag = 'R'
  AND {R("orders", "l_orderkey")}.o_orderdate >= pd'1993-10-01' AND {R("orders", "l_orderkey")}.o_orderdate < pd'1994-01-01');""",
        """LET $k = (SELECT c_custkey, math::sum(rev) AS revenue FROM $j GROUP BY c_custkey ORDER BY revenue DESC LIMIT 20);""",
        f"""RETURN (SELECT c_custkey, {R("customer", "c_custkey")}.c_name AS c_name, revenue, {R("customer", "c_custkey")}.c_acctbal AS c_acctbal,
  {nation_name(R("customer", "c_custkey") + ".c_nationkey")} AS n_name, {R("customer", "c_custkey")}.c_address AS c_address, {R("customer", "c_custkey")}.c_phone AS c_phone,
  {R("customer", "c_custkey")}.c_comment AS c_comment FROM $k ORDER BY revenue DESC);""",
    ),
    11: block(
        "LET $gs = (SELECT VALUE s_suppkey FROM supplier WHERE " + f"{nation_name('s_nationkey')} = 'GERMANY');",
        "LET $v = (SELECT ps_partkey, math::sum(ps_supplycost * ps_availqty) AS value FROM partsupp WHERE ps_suppkey IN $gs GROUP BY ps_partkey);",
        "LET $t = math::sum($v.value);",
        "RETURN (SELECT ps_partkey, value FROM $v WHERE value > $t * 0.0001dec ORDER BY value DESC);",
    ),
    12: f"""SELECT l_shipmode, math::sum(IF p IN ['1-URGENT', '2-HIGH'] {{ 1 }} ELSE {{ 0 }}) AS high_line_count, math::sum(IF p IN ['1-URGENT', '2-HIGH'] {{ 0 }} ELSE {{ 1 }}) AS low_line_count FROM (
  SELECT l_shipmode, {R("orders", "l_orderkey")}.o_orderpriority AS p FROM lineitem WHERE l_shipmode IN ['MAIL', 'SHIP'] AND l_commitdate < l_receiptdate AND l_shipdate < l_commitdate
  AND l_receiptdate >= pd'1994-01-01' AND l_receiptdate < pd'1995-01-01') GROUP BY l_shipmode ORDER BY l_shipmode""",
    13: block(
        "LET $g = (SELECT o_custkey, count() AS c_count FROM orders WHERE !string::matches(o_comment, /special.*requests/) GROUP BY o_custkey);",
        "LET $z = (SELECT count() AS n FROM customer GROUP ALL)[0].n - array::len($g);",
        """RETURN (SELECT * FROM array::concat((SELECT c_count, count() AS custdist FROM $g GROUP BY c_count), IF $z > 0 { [{ c_count: 0, custdist: $z }] } ELSE { [] }) ORDER BY custdist DESC, c_count DESC);""",
    ),
    14: f"""SELECT IF n > 0 {{ 100.0dec * pr / t }} ELSE {{ NULL }} AS promo_revenue FROM (SELECT math::sum(IF string::starts_with({R("part", "l_partkey")}.p_type, 'PROMO') {{ {REV} }} ELSE {{ 0 }}) AS pr,
  math::sum({REV}) AS t, count() AS n FROM lineitem WHERE l_shipdate >= pd'1995-09-01' AND l_shipdate < pd'1995-10-01' GROUP ALL)""",
    15: block(
        f"LET $r = (SELECT l_suppkey, math::sum({REV}) AS total_revenue FROM lineitem WHERE l_shipdate >= pd'1996-01-01' AND l_shipdate < pd'1996-04-01' GROUP BY l_suppkey);",
        "LET $m = math::max($r.total_revenue);",
        f"""RETURN (SELECT l_suppkey AS s_suppkey, {R("supplier", "l_suppkey")}.s_name AS s_name, {R("supplier", "l_suppkey")}.s_address AS s_address, {R("supplier", "l_suppkey")}.s_phone AS s_phone,
  total_revenue FROM $r WHERE total_revenue = $m ORDER BY s_suppkey);""",
    ),
    16: block(
        "LET $bad = (SELECT VALUE s_suppkey FROM supplier WHERE string::matches(s_comment, /Customer.*Complaints/));",
        f"""LET $j = (SELECT ps_suppkey, {R("part", "ps_partkey")}.p_brand AS p_brand, {R("part", "ps_partkey")}.p_type AS p_type, {R("part", "ps_partkey")}.p_size AS p_size FROM partsupp);""",
        """RETURN (SELECT p_brand, p_type, p_size, count() AS supplier_cnt FROM (SELECT p_brand, p_type, p_size, ps_suppkey FROM $j WHERE p_brand != 'Brand#45' AND !string::starts_with(p_type, 'MEDIUM POLISHED')
  AND p_size IN [49, 14, 23, 45, 19, 3, 36, 9] AND ps_suppkey NOT IN $bad GROUP BY p_brand, p_type, p_size, ps_suppkey) GROUP BY p_brand, p_type, p_size ORDER BY supplier_cnt DESC, p_brand, p_type, p_size);""",
    ),
    17: block(
        "LET $p = (SELECT VALUE p_partkey FROM part WHERE p_brand = 'Brand#23' AND p_container = 'MED BOX');",
        "LET $a = (SELECT l_partkey, math::mean(l_quantity) AS aq FROM lineitem WHERE l_partkey IN $p GROUP BY l_partkey);",
        """LET $r = (SELECT VALUE l_extendedprice FROM lineitem WHERE l_partkey IN $p AND l_quantity < 0.2dec * array::first((SELECT VALUE aq FROM $a WHERE l_partkey = $parent.l_partkey)));""",
        "RETURN [{ avg_yearly: IF array::len($r) > 0 { math::sum($r) / 7.0dec } ELSE { NULL } }];",
    ),
    18: f"""SELECT {R("customer", R("orders", "l_orderkey") + ".o_custkey")}.c_name AS c_name, {R("orders", "l_orderkey")}.o_custkey AS c_custkey, l_orderkey AS o_orderkey,
  {R("orders", "l_orderkey")}.o_orderdate AS o_orderdate, {R("orders", "l_orderkey")}.o_totalprice AS o_totalprice, sum_qty
  FROM (SELECT l_orderkey, math::sum(l_quantity) AS sum_qty FROM lineitem GROUP BY l_orderkey) WHERE sum_qty > 300 ORDER BY o_totalprice DESC, o_orderdate LIMIT 100""",
    19: f"""SELECT IF n > 0 {{ s }} ELSE {{ NULL }} AS revenue FROM (SELECT math::sum(rev) AS s, count() AS n FROM (SELECT {REV} AS rev, l_quantity AS q, {R("part", "l_partkey")}.p_brand AS b,
  {R("part", "l_partkey")}.p_container AS c, {R("part", "l_partkey")}.p_size AS sz FROM lineitem WHERE l_shipmode IN ['AIR', 'AIR REG'] AND l_shipinstruct = 'DELIVER IN PERSON')
  WHERE (b = 'Brand#12' AND c IN ['SM CASE', 'SM BOX', 'SM PACK', 'SM PKG'] AND q >= 1 AND q <= 11 AND sz >= 1 AND sz <= 5)
  OR (b = 'Brand#23' AND c IN ['MED BAG', 'MED BOX', 'MED PKG', 'MED PACK'] AND q >= 10 AND q <= 20 AND sz >= 1 AND sz <= 10)
  OR (b = 'Brand#34' AND c IN ['LG CASE', 'LG BOX', 'LG PACK', 'LG PKG'] AND q >= 20 AND q <= 30 AND sz >= 1 AND sz <= 15) GROUP ALL)""",
    20: block(
        "LET $pk = (SELECT VALUE p_partkey FROM part WHERE string::starts_with(p_name, 'forest'));",
        """LET $sk = (SELECT VALUE ps_suppkey FROM (SELECT ps_suppkey, ps_availqty, (SELECT VALUE l_quantity FROM lineitem WHERE l_partkey = $parent.ps_partkey AND l_suppkey = $parent.ps_suppkey
  AND l_shipdate >= pd'1994-01-01' AND l_shipdate < pd'1995-01-01') AS qs FROM partsupp WHERE ps_partkey IN $pk) WHERE array::len(qs) > 0 AND ps_availqty > 0.5dec * math::sum(qs));""",
        f"RETURN (SELECT s_name, s_address FROM supplier WHERE s_suppkey IN $sk AND {nation_name('s_nationkey')} = 'CANADA' ORDER BY s_name);",
    ),
    21: block(
        f"LET $s = (SELECT s_suppkey, s_name FROM supplier WHERE {nation_name('s_nationkey')} = 'SAUDI ARABIA');",
        # the two correlated checks of the SQL text, once per order: EXISTS another supplier on the order is more than one distinct supplier, NOT EXISTS another late supplier is one distinct late supplier
        "LET $a = object::from_entries((SELECT VALUE [<string> l_orderkey, n] FROM (SELECT l_orderkey, count() AS n FROM (SELECT l_orderkey, l_suppkey FROM lineitem GROUP BY l_orderkey, l_suppkey) GROUP BY l_orderkey)));",
        "LET $b = object::from_entries((SELECT VALUE [<string> l_orderkey, n] FROM (SELECT l_orderkey, count() AS n FROM (SELECT l_orderkey, l_suppkey FROM lineitem WHERE l_receiptdate > l_commitdate GROUP BY l_orderkey, l_suppkey) GROUP BY l_orderkey)));",
        """LET $l1 = array::flatten((SELECT VALUE (SELECT l_orderkey AS ok, $parent.s_name AS s_name FROM lineitem WHERE l_suppkey = $parent.s_suppkey AND l_receiptdate > l_commitdate) FROM $s));""",
        f"""RETURN (SELECT s_name, count() AS numwait FROM $l1 WHERE {R("orders", "ok")}.o_orderstatus = 'F' AND $a[<string> ok] > 1 AND $b[<string> ok] = 1
  GROUP BY s_name ORDER BY numwait DESC, s_name LIMIT 100);""",
    ),
    22: block(
        f"LET $c = (SELECT c_custkey, c_acctbal, string::slice(c_phone, 0, 2) AS cntrycode FROM customer WHERE string::slice(c_phone, 0, 2) IN {CODES});",
        "LET $avg = math::mean((SELECT VALUE c_acctbal FROM $c WHERE c_acctbal > 0.00dec));",
        """RETURN (SELECT cntrycode, count() AS numcust, math::sum(c_acctbal) AS totacctbal FROM $c WHERE c_acctbal > $avg
  AND array::len((SELECT o_orderkey FROM orders WHERE o_custkey = $parent.c_custkey LIMIT 1)) = 0 GROUP BY cntrycode ORDER BY cntrycode);""",
    ),
}
