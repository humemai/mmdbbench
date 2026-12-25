"""The 22 TPC-H queries in AQL (the validation parameters of `qgen -d`), for the table-lane class `ArangoEngine` (humemai/mmdbbench#328).

Pure text: no import of python-arango, so a test can check every query without a server. One collection per TPC-H table, the schema of the lane's other classes (dates are ISO text,
decimals are doubles: ArangoDB has no date type and no exact decimal type). A join is `FOR b IN t FILTER b.key == a.key` (served by the persistent index of the lane's list), a correlated subquery is a `LET x = (FOR ...)` or a
`FILTER LENGTH((FOR ...)) ...` in the loop of the outer row, a scalar subquery over the whole set is a `LET` before the main loop, `count(DISTINCT)` is the aggregate `COUNT_DISTINCT`
(https://docs.arangodb.com/3.12/aql/high-level-operations/collect/). Every one of the 22 queries has a form in AQL, so no query of this class is `cannot express`; a wrong answer is
`wrong` and a server error is `error`. Each query returns one array per row, in the order of the select list. A query without GROUP BY (Q6, Q14, Q17, Q19) answers NULL when no row matched, as SQL does; the SUM of nothing is 0 in AQL, so the query says `n > 0 ? ... : null`. The parameters each translation relies on are those of the
MongoDB translation of the same query (`table_mongo_queries.QUERIES[n][4]`), which the class checks against the text it is given.
"""

REV = "l.l_extendedprice * (1 - l.l_discount)"
CODES = '["13", "31", "23", "29", "30", "18", "17"]'
NATION_OF_SUPPLIER = 'FOR n IN nation FILTER n.n_name == "GERMANY" FOR s IN supplier FILTER s.s_nationkey == n.n_nationkey FOR ps IN partsupp FILTER ps.ps_suppkey == s.s_suppkey'

AQL = {
    1: f"""FOR l IN lineitem FILTER l.l_shipdate <= "1998-09-02"
  COLLECT rf = l.l_returnflag, ls = l.l_linestatus
  AGGREGATE sq = SUM(l.l_quantity), sb = SUM(l.l_extendedprice), sd = SUM({REV}), sc = SUM({REV} * (1 + l.l_tax)),
            aq = AVERAGE(l.l_quantity), ap = AVERAGE(l.l_extendedprice), ad = AVERAGE(l.l_discount), n = COUNT(1)
  SORT rf, ls RETURN [rf, ls, sq, sb, sd, sc, aq, ap, ad, n]""",
    2: """FOR p IN part FILTER p.p_size == 15 AND p.p_type LIKE "%BRASS"
  LET cands = (FOR ps IN partsupp FILTER ps.ps_partkey == p.p_partkey
    FOR s IN supplier FILTER s.s_suppkey == ps.ps_suppkey
    FOR n IN nation FILTER n.n_nationkey == s.s_nationkey
    FOR r IN region FILTER r.r_regionkey == n.n_regionkey AND r.r_name == "EUROPE"
    RETURN {ps: ps, s: s, n: n})
  LET mincost = MIN(cands[*].ps.ps_supplycost)
  FOR c IN cands FILTER c.ps.ps_supplycost == mincost
  SORT c.s.s_acctbal DESC, c.n.n_name, c.s.s_name, p.p_partkey LIMIT 100
  RETURN [c.s.s_acctbal, c.s.s_name, c.n.n_name, p.p_partkey, p.p_mfgr, c.s.s_address, c.s.s_phone, c.s.s_comment]""",
    3: f"""FOR c IN customer FILTER c.c_mktsegment == "BUILDING"
  FOR o IN orders FILTER o.o_custkey == c.c_custkey AND o.o_orderdate < "1995-03-15"
  FOR l IN lineitem FILTER l.l_orderkey == o.o_orderkey AND l.l_shipdate > "1995-03-15"
  COLLECT k = l.l_orderkey, d = o.o_orderdate, p = o.o_shippriority AGGREGATE rev = SUM({REV})
  SORT rev DESC, d LIMIT 10 RETURN [k, rev, d, p]""",
    4: """FOR o IN orders FILTER o.o_orderdate >= "1993-07-01" AND o.o_orderdate < "1993-10-01"
  FILTER LENGTH(FOR l IN lineitem FILTER l.l_orderkey == o.o_orderkey AND l.l_commitdate < l.l_receiptdate LIMIT 1 RETURN 1) > 0
  COLLECT pr = o.o_orderpriority WITH COUNT INTO c SORT pr RETURN [pr, c]""",
    5: f"""FOR r IN region FILTER r.r_name == "ASIA"
  FOR n IN nation FILTER n.n_regionkey == r.r_regionkey
  FOR c IN customer FILTER c.c_nationkey == n.n_nationkey
  FOR o IN orders FILTER o.o_custkey == c.c_custkey AND o.o_orderdate >= "1994-01-01" AND o.o_orderdate < "1995-01-01"
  FOR l IN lineitem FILTER l.l_orderkey == o.o_orderkey
  FOR s IN supplier FILTER s.s_suppkey == l.l_suppkey AND s.s_nationkey == n.n_nationkey
  COLLECT nn = n.n_name AGGREGATE rev = SUM({REV}) SORT rev DESC RETURN [nn, rev]""",
    6: """FOR l IN lineitem FILTER l.l_shipdate >= "1994-01-01" AND l.l_shipdate < "1995-01-01" AND l.l_discount >= 0.05 AND l.l_discount <= 0.07 AND l.l_quantity < 24
  COLLECT AGGREGATE rev = SUM(l.l_extendedprice * l.l_discount), n = COUNT(1) RETURN [n > 0 ? rev : null]""",
    7: f"""FOR n1 IN nation FILTER n1.n_name IN ["FRANCE", "GERMANY"]
  FOR s IN supplier FILTER s.s_nationkey == n1.n_nationkey
  FOR l IN lineitem FILTER l.l_suppkey == s.s_suppkey AND l.l_shipdate >= "1995-01-01" AND l.l_shipdate <= "1996-12-31"
  FOR o IN orders FILTER o.o_orderkey == l.l_orderkey
  FOR c IN customer FILTER c.c_custkey == o.o_custkey
  FOR n2 IN nation FILTER n2.n_nationkey == c.c_nationkey AND ((n1.n_name == "FRANCE" AND n2.n_name == "GERMANY") OR (n1.n_name == "GERMANY" AND n2.n_name == "FRANCE"))
  COLLECT sn = n1.n_name, cn = n2.n_name, y = TO_NUMBER(SUBSTRING(l.l_shipdate, 0, 4)) AGGREGATE rev = SUM({REV})
  SORT sn, cn, y RETURN [sn, cn, y, rev]""",
    8: f"""FOR p IN part FILTER p.p_type == "ECONOMY ANODIZED STEEL"
  FOR l IN lineitem FILTER l.l_partkey == p.p_partkey
  FOR o IN orders FILTER o.o_orderkey == l.l_orderkey AND o.o_orderdate >= "1995-01-01" AND o.o_orderdate <= "1996-12-31"
  FOR c IN customer FILTER c.c_custkey == o.o_custkey
  FOR n1 IN nation FILTER n1.n_nationkey == c.c_nationkey
  FOR r IN region FILTER r.r_regionkey == n1.n_regionkey AND r.r_name == "AMERICA"
  FOR s IN supplier FILTER s.s_suppkey == l.l_suppkey
  FOR n2 IN nation FILTER n2.n_nationkey == s.s_nationkey
  LET vol = {REV}
  COLLECT y = TO_NUMBER(SUBSTRING(o.o_orderdate, 0, 4)) AGGREGATE b = SUM(n2.n_name == "BRAZIL" ? vol : 0), t = SUM(vol)
  SORT y RETURN [y, b / t]""",
    9: f"""FOR p IN part FILTER p.p_name LIKE "%green%"
  FOR l IN lineitem FILTER l.l_partkey == p.p_partkey
  FOR s IN supplier FILTER s.s_suppkey == l.l_suppkey
  FOR ps IN partsupp FILTER ps.ps_partkey == l.l_partkey AND ps.ps_suppkey == l.l_suppkey
  FOR o IN orders FILTER o.o_orderkey == l.l_orderkey
  FOR n IN nation FILTER n.n_nationkey == s.s_nationkey
  COLLECT nn = n.n_name, y = TO_NUMBER(SUBSTRING(o.o_orderdate, 0, 4)) AGGREGATE profit = SUM({REV} - ps.ps_supplycost * l.l_quantity)
  SORT nn, y DESC RETURN [nn, y, profit]""",
    10: f"""FOR o IN orders FILTER o.o_orderdate >= "1993-10-01" AND o.o_orderdate < "1994-01-01"
  FOR l IN lineitem FILTER l.l_orderkey == o.o_orderkey AND l.l_returnflag == "R"
  FOR c IN customer FILTER c.c_custkey == o.o_custkey
  FOR n IN nation FILTER n.n_nationkey == c.c_nationkey
  COLLECT ck = c.c_custkey, cn = c.c_name, ca = c.c_acctbal, nn = n.n_name, cad = c.c_address, cp = c.c_phone, cc = c.c_comment AGGREGATE rev = SUM({REV})
  SORT rev DESC LIMIT 20 RETURN [ck, cn, rev, ca, nn, cad, cp, cc]""",
    11: f"""LET total = FIRST({NATION_OF_SUPPLIER} COLLECT AGGREGATE t = SUM(ps.ps_supplycost * ps.ps_availqty) RETURN t)
  {NATION_OF_SUPPLIER}
  COLLECT pk = ps.ps_partkey AGGREGATE v = SUM(ps.ps_supplycost * ps.ps_availqty)
  FILTER v > total * 0.0001
  SORT v DESC RETURN [pk, v]""",
    12: """FOR l IN lineitem FILTER l.l_shipmode IN ["MAIL", "SHIP"] AND l.l_commitdate < l.l_receiptdate AND l.l_shipdate < l.l_commitdate
    AND l.l_receiptdate >= "1994-01-01" AND l.l_receiptdate < "1995-01-01"
  FOR o IN orders FILTER o.o_orderkey == l.l_orderkey
  COLLECT m = l.l_shipmode AGGREGATE hi = SUM(o.o_orderpriority IN ["1-URGENT", "2-HIGH"] ? 1 : 0), lo = SUM(o.o_orderpriority IN ["1-URGENT", "2-HIGH"] ? 0 : 1)
  SORT m RETURN [m, hi, lo]""",
    13: """FOR c IN customer
  LET cnt = LENGTH(FOR o IN orders FILTER o.o_custkey == c.c_custkey AND NOT (o.o_comment LIKE "%special%requests%") RETURN 1)
  COLLECT k = cnt WITH COUNT INTO d SORT d DESC, k DESC RETURN [k, d]""",
    14: f"""FOR l IN lineitem FILTER l.l_shipdate >= "1995-09-01" AND l.l_shipdate < "1995-10-01"
  FOR p IN part FILTER p.p_partkey == l.l_partkey
  LET v = {REV}
  COLLECT AGGREGATE pr = SUM(p.p_type LIKE "PROMO%" ? v : 0), t = SUM(v), n = COUNT(1)
  RETURN [n > 0 ? 100.0 * pr / t : null]""",
    15: f"""LET rev = (FOR l IN lineitem FILTER l.l_shipdate >= "1996-01-01" AND l.l_shipdate < "1996-04-01" COLLECT sk = l.l_suppkey AGGREGATE t = SUM({REV}) RETURN {{sk: sk, t: t}})
  LET mx = MAX(rev[*].t)
  FOR r IN rev FILTER r.t == mx
  FOR s IN supplier FILTER s.s_suppkey == r.sk SORT s.s_suppkey RETURN [s.s_suppkey, s.s_name, s.s_address, s.s_phone, r.t]""",
    16: """FOR p IN part FILTER p.p_brand != "Brand#45" AND NOT (p.p_type LIKE "MEDIUM POLISHED%") AND p.p_size IN [49, 14, 23, 45, 19, 3, 36, 9]
  FOR ps IN partsupp FILTER ps.ps_partkey == p.p_partkey
  FILTER LENGTH(FOR s IN supplier FILTER s.s_suppkey == ps.ps_suppkey AND s.s_comment LIKE "%Customer%Complaints%" LIMIT 1 RETURN 1) == 0
  COLLECT b = p.p_brand, t = p.p_type, sz = p.p_size AGGREGATE sc = COUNT_DISTINCT(ps.ps_suppkey)
  SORT sc DESC, b, t, sz RETURN [b, t, sz, sc]""",
    17: """LET rows = (FOR p IN part FILTER p.p_brand == "Brand#23" AND p.p_container == "MED BOX"
    LET q = (FOR l IN lineitem FILTER l.l_partkey == p.p_partkey RETURN l)
    LET a = AVERAGE(q[*].l_quantity)
    FOR l IN q FILTER l.l_quantity < 0.2 * a RETURN l.l_extendedprice)
  RETURN [LENGTH(rows) > 0 ? SUM(rows) / 7.0 : null]""",
    18: """FOR g IN (FOR l IN lineitem COLLECT ok = l.l_orderkey AGGREGATE q = SUM(l.l_quantity) FILTER q > 300 RETURN {ok: ok, q: q})
  FOR o IN orders FILTER o.o_orderkey == g.ok
  FOR c IN customer FILTER c.c_custkey == o.o_custkey
  SORT o.o_totalprice DESC, o.o_orderdate LIMIT 100 RETURN [c.c_name, c.c_custkey, o.o_orderkey, o.o_orderdate, o.o_totalprice, g.q]""",
    19: f"""FOR l IN lineitem FILTER l.l_shipmode IN ["AIR", "AIR REG"] AND l.l_shipinstruct == "DELIVER IN PERSON"
  FOR p IN part FILTER p.p_partkey == l.l_partkey
  FILTER (p.p_brand == "Brand#12" AND p.p_container IN ["SM CASE", "SM BOX", "SM PACK", "SM PKG"] AND l.l_quantity >= 1 AND l.l_quantity <= 11 AND p.p_size >= 1 AND p.p_size <= 5)
    OR (p.p_brand == "Brand#23" AND p.p_container IN ["MED BAG", "MED BOX", "MED PKG", "MED PACK"] AND l.l_quantity >= 10 AND l.l_quantity <= 20 AND p.p_size >= 1 AND p.p_size <= 10)
    OR (p.p_brand == "Brand#34" AND p.p_container IN ["LG CASE", "LG BOX", "LG PACK", "LG PKG"] AND l.l_quantity >= 20 AND l.l_quantity <= 30 AND p.p_size >= 1 AND p.p_size <= 15)
  COLLECT AGGREGATE rev = SUM({REV}), n = COUNT(1) RETURN [n > 0 ? rev : null]""",
    20: """FOR p IN part FILTER p.p_name LIKE "forest%"
  FOR ps IN partsupp FILTER ps.ps_partkey == p.p_partkey
  LET q = (FOR l IN lineitem FILTER l.l_partkey == ps.ps_partkey AND l.l_suppkey == ps.ps_suppkey AND l.l_shipdate >= "1994-01-01" AND l.l_shipdate < "1995-01-01" RETURN l.l_quantity)
  FILTER LENGTH(q) > 0 AND ps.ps_availqty > 0.5 * SUM(q)
  COLLECT sk = ps.ps_suppkey
  FOR s IN supplier FILTER s.s_suppkey == sk
  FOR n IN nation FILTER n.n_nationkey == s.s_nationkey AND n.n_name == "CANADA"
  SORT s.s_name RETURN [s.s_name, s.s_address]""",
    21: """FOR n IN nation FILTER n.n_name == "SAUDI ARABIA"
  FOR s IN supplier FILTER s.s_nationkey == n.n_nationkey
  FOR l1 IN lineitem FILTER l1.l_suppkey == s.s_suppkey AND l1.l_receiptdate > l1.l_commitdate
  FOR o IN orders FILTER o.o_orderkey == l1.l_orderkey AND o.o_orderstatus == "F"
  FILTER LENGTH(FOR l2 IN lineitem FILTER l2.l_orderkey == l1.l_orderkey AND l2.l_suppkey != l1.l_suppkey LIMIT 1 RETURN 1) > 0
  FILTER LENGTH(FOR l3 IN lineitem FILTER l3.l_orderkey == l1.l_orderkey AND l3.l_suppkey != l1.l_suppkey AND l3.l_receiptdate > l3.l_commitdate LIMIT 1 RETURN 1) == 0
  COLLECT sn = s.s_name WITH COUNT INTO c SORT c DESC, sn LIMIT 100 RETURN [sn, c]""",
    22: f"""LET avgbal = AVERAGE(FOR c IN customer FILTER SUBSTRING(c.c_phone, 0, 2) IN {CODES} AND c.c_acctbal > 0.00 RETURN c.c_acctbal)
  FOR c IN customer FILTER SUBSTRING(c.c_phone, 0, 2) IN {CODES} AND c.c_acctbal > avgbal
  FILTER LENGTH(FOR o IN orders FILTER o.o_custkey == c.c_custkey LIMIT 1 RETURN 1) == 0
  COLLECT cc = SUBSTRING(c.c_phone, 0, 2) AGGREGATE n = COUNT(1), t = SUM(c.c_acctbal)
  SORT cc RETURN [cc, n, t]""",
}
