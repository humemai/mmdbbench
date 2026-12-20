"""The 22 TPC-H queries in ArcadeDB's own SQL over record links (the validation parameters of `qgen -d`), for the four ArcadeDB table-lane classes
(`arcadedb_embedded`, `arcadedb_server` and their native builds; humemai/mmdbbench#851).

Pure text: no import of the engine, so a test can check every query without a database. The standard SQL text of the lane answers 2 of the 22 queries in ArcadeDB (Q1 and Q6, the
ones with no join): its SQL has no ad hoc `JOIN`, no `HAVING` and no `EXISTS` (design 6.2). The other 20 are written here, in the SQL ArcadeDB documents for its own data model
(https://docs.arcadedb.com/#SQL-Select), and the lane runs them as the form `sql-links` after the standard forms. That form needs the data stored the way ArcadeDB recommends for
references between records: the load stores every TPC-H foreign key a second time as a record link (`LINKS`: a `LINK` property that holds the record id of the parent), and
the plain key columns and the indexes stay. A write cell that inserts a row stores its links too (`insert_sql`). A query follows a link with a dotted path in a projection, in `WHERE` and in `GROUP BY`
(`l_order.o_cust.c_nation.n_name`), a `HAVING` is a sub-select in `FROM` with a `WHERE` on its alias, a semi-join is `IN (SELECT ...)`, a scalar sub-select over the whole set is `LET`,
and a correlated sub-select is `$parent.$current.col` on an indexed column (every one has an index of `table_tpch.INDEXES`, which `EXPLAIN` shows as `FETCH FROM INDEX`). No query joins
in Python: the database computes the answer. Each query is `(language, text)` and returns one record per row, named as the select list of the MongoDB translation
(`table_mongo_queries.QUERIES[n][2]`). Two forms of the probe of design 6.2 are avoided on purpose because they run and are wrong: `UNWIND` over two lists and a count sub-select
without an alias (every count sub-select here has an alias and is read with `[0].n`). `CASE WHEN` stands for `IF` (`if(...)` is a syntax error in ArcadeDB's SQL).
"""

REV = "l_extendedprice * (1 - l_discount)"

LINK_FORM = "sql-links"  # the name of the form in the lane's forms file and in the rows

# (child table, link property, parent table, [(child column, parent column)]): the foreign keys of TPC-H, stored as record links at load. The load order of `table_tpch.LOAD_ORDER` has
# every parent before its children, so the record id of a parent is known when a child is written.
LINKS = [
    ("nation", "n_region", "region", [("n_regionkey", "r_regionkey")]),
    ("supplier", "s_nation", "nation", [("s_nationkey", "n_nationkey")]),
    ("customer", "c_nation", "nation", [("c_nationkey", "n_nationkey")]),
    ("partsupp", "ps_part", "part", [("ps_partkey", "p_partkey")]),
    ("partsupp", "ps_supp", "supplier", [("ps_suppkey", "s_suppkey")]),
    ("orders", "o_cust", "customer", [("o_custkey", "c_custkey")]),
    ("lineitem", "l_order", "orders", [("l_orderkey", "o_orderkey")]),
    ("lineitem", "l_part", "part", [("l_partkey", "p_partkey")]),
    ("lineitem", "l_supp", "supplier", [("l_suppkey", "s_suppkey")]),
    ("lineitem", "l_ps", "partsupp", [("l_partkey", "ps_partkey"), ("l_suppkey", "ps_suppkey")]),
]
PARENT_KEYS = {  # the unique key of every table that a link points to
    "region": ("r_regionkey",),
    "nation": ("n_nationkey",),
    "supplier": ("s_suppkey",),
    "customer": ("c_custkey",),
    "part": ("p_partkey",),
    "partsupp": ("ps_partkey", "ps_suppkey"),
    "orders": ("o_orderkey",),
}
LAYOUT = "one document type per table with the foreign keys also stored as record links (`LINK OF` properties, parents loaded first, the link set from the record id of the parent's unique key)"
RID_PAGE = 100000


def links_of(table):
    return [(prop, parent, pairs) for child, prop, parent, pairs in LINKS if child == table]


def link_ddl(table):
    """The `CREATE PROPERTY` statements of the links of a table."""
    return [f"CREATE PROPERTY {table}.{prop} LINK OF {parent}" for prop, parent, _ in links_of(table)]


def rid_page_sql(table, last=None, page=RID_PAGE):
    """One page of (key columns, record id) of a table in record id order; `last` is the record id that the previous page ended with."""
    where = f"WHERE @rid > {last} " if last else ""
    return f"SELECT {', '.join(PARENT_KEYS[table])}, @rid AS rid FROM {table} {where}ORDER BY @rid LIMIT {page}"


def read_rid_map(select, table, page=RID_PAGE):
    """{key: record id text} of a loaded parent table, read in pages by record id; `select(sql)` returns the list of records. A one-column key is the value, a two-column key a tuple."""
    keys, out, last = PARENT_KEYS[table], {}, None
    while True:
        docs = select(rid_page_sql(table, last, page))
        for d in docs:
            out[d[keys[0]] if len(keys) == 1 else tuple(d[k] for k in keys)] = str(d["rid"])
        if len(docs) < page:
            return out
        last = str(docs[-1]["rid"])


def insert_sql(table, columns):
    """One row of an OLTP write cell, with its links: the parent of each link is found by its unique key inside the statement, as an application that keeps links has to do. The
    parameters are named (`:p0` is the first column): ArcadeDB 26.12.1 does not count a `?` inside a sub-select of `INSERT ... SET`."""
    at = {c: f":p{i}" for i, c in enumerate(columns)}
    sets = [f"{c} = {at[c]}" for c in columns]
    for prop, parent, pairs in links_of(table):
        where = " AND ".join(f"{pc} = {at[c]}" for c, pc in pairs)
        sets.append(f"{prop} = (SELECT @rid AS r FROM {parent} WHERE {where})[0].r")
    return f"INSERT INTO {table} SET " + ", ".join(sets)


def with_links(table, doc, maps):
    """The record of a row with its links set (the record id of each parent, found by the row's foreign key in `maps`)."""
    for prop, parent, pairs in links_of(table):
        key = tuple(doc[c] for c, _ in pairs)
        doc[prop] = maps[parent][key[0] if len(key) == 1 else key]
    return doc


QUERIES = {
    2: (
        "sql",
        """SELECT ps_supp.s_acctbal AS s_acctbal, ps_supp.s_name AS s_name, ps_supp.s_nation.n_name AS n_name, ps_partkey AS p_partkey, ps_part.p_mfgr AS p_mfgr,
  ps_supp.s_address AS s_address, ps_supp.s_phone AS s_phone, ps_supp.s_comment AS s_comment FROM partsupp
  WHERE ps_partkey IN (SELECT p_partkey FROM part WHERE p_size = 15 AND p_type LIKE '%BRASS') AND ps_supp.s_nation.n_region.r_name = 'EUROPE'
  AND ps_supplycost = (SELECT min(ps_supplycost) AS m FROM partsupp WHERE ps_partkey = $parent.$current.ps_partkey AND ps_supp.s_nation.n_region.r_name = 'EUROPE')[0].m
  ORDER BY s_acctbal DESC, n_name, s_name, p_partkey LIMIT 100""",
    ),
    3: (
        "sql",
        f"""SELECT l_orderkey, sum({REV}) AS revenue, l_order.o_orderdate AS o_orderdate, l_order.o_shippriority AS o_shippriority FROM lineitem
  WHERE l_shipdate > '1995-03-15' AND l_order.o_orderdate < '1995-03-15' AND l_order.o_cust.c_mktsegment = 'BUILDING'
  GROUP BY l_orderkey, l_order.o_orderdate, l_order.o_shippriority ORDER BY revenue DESC, o_orderdate LIMIT 10""",
    ),
    4: (
        "sql",
        """SELECT o_orderpriority, count(*) AS order_count FROM orders WHERE o_orderdate >= '1993-07-01' AND o_orderdate < '1993-10-01'
  AND (SELECT count(*) AS n FROM lineitem WHERE l_orderkey = $parent.$current.o_orderkey AND l_commitdate < l_receiptdate)[0].n > 0
  GROUP BY o_orderpriority ORDER BY o_orderpriority""",
    ),
    5: (
        "sql",
        f"""SELECT l_supp.s_nation.n_name AS n_name, sum({REV}) AS revenue FROM lineitem
  WHERE l_order.o_orderdate >= '1994-01-01' AND l_order.o_orderdate < '1995-01-01' AND l_supp.s_nation.n_region.r_name = 'ASIA'
  AND l_supp.s_nationkey = l_order.o_cust.c_nationkey GROUP BY l_supp.s_nation.n_name ORDER BY revenue DESC""",
    ),
    7: (
        "sql",
        f"""SELECT supp_nation, cust_nation, l_year, sum(rev) AS revenue FROM (
  SELECT l_supp.s_nation.n_name AS supp_nation, l_order.o_cust.c_nation.n_name AS cust_nation, l_shipdate.substring(0, 4) AS l_year, {REV} AS rev FROM lineitem
  WHERE l_shipdate >= '1995-01-01' AND l_shipdate <= '1996-12-31') WHERE (supp_nation = 'FRANCE' AND cust_nation = 'GERMANY') OR (supp_nation = 'GERMANY' AND cust_nation = 'FRANCE')
  GROUP BY supp_nation, cust_nation, l_year ORDER BY supp_nation, cust_nation, l_year""",
    ),
    8: (
        "sql",
        f"""SELECT o_year, b / t AS mkt_share FROM (SELECT l_order.o_orderdate.substring(0, 4) AS o_year, sum(CASE WHEN l_supp.s_nation.n_name = 'BRAZIL' THEN {REV} ELSE 0 END) AS b, sum({REV}) AS t FROM lineitem
  WHERE l_part.p_type = 'ECONOMY ANODIZED STEEL' AND l_order.o_orderdate >= '1995-01-01' AND l_order.o_orderdate <= '1996-12-31' AND l_order.o_cust.c_nation.n_region.r_name = 'AMERICA'
  GROUP BY l_order.o_orderdate.substring(0, 4)) ORDER BY o_year""",
    ),
    9: (
        "sql",
        f"""SELECT nation, o_year, sum(amount) AS sum_profit FROM (SELECT l_supp.s_nation.n_name AS nation, l_order.o_orderdate.substring(0, 4) AS o_year,
  {REV} - l_ps.ps_supplycost * l_quantity AS amount FROM lineitem WHERE l_part.p_name LIKE '%green%') GROUP BY nation, o_year ORDER BY nation, o_year DESC""",
    ),
    10: (
        "sql",
        f"""SELECT l_order.o_cust.c_custkey AS c_custkey, l_order.o_cust.c_name AS c_name, sum({REV}) AS revenue, l_order.o_cust.c_acctbal AS c_acctbal,
  l_order.o_cust.c_nation.n_name AS n_name, l_order.o_cust.c_address AS c_address, l_order.o_cust.c_phone AS c_phone, l_order.o_cust.c_comment AS c_comment FROM lineitem
  WHERE l_returnflag = 'R' AND l_order.o_orderdate >= '1993-10-01' AND l_order.o_orderdate < '1994-01-01'
  GROUP BY l_order.o_cust.c_custkey, l_order.o_cust.c_name, l_order.o_cust.c_acctbal, l_order.o_cust.c_phone, l_order.o_cust.c_nation.n_name, l_order.o_cust.c_address, l_order.o_cust.c_comment
  ORDER BY revenue DESC LIMIT 20""",
    ),
    11: (
        "sql",
        """SELECT ps_partkey, value FROM (SELECT ps_partkey, sum(ps_supplycost * ps_availqty) AS value FROM partsupp WHERE ps_supp.s_nation.n_name = 'GERMANY' GROUP BY ps_partkey)
  LET $t = (SELECT sum(ps_supplycost * ps_availqty) AS s FROM partsupp WHERE ps_supp.s_nation.n_name = 'GERMANY')
  WHERE value > $t[0].s * 0.0001 ORDER BY value DESC""",
    ),
    12: (
        "sql",
        """SELECT l_shipmode, sum(CASE WHEN l_order.o_orderpriority IN ['1-URGENT', '2-HIGH'] THEN 1 ELSE 0 END) AS high_line_count, sum(CASE WHEN l_order.o_orderpriority IN ['1-URGENT', '2-HIGH'] THEN 0 ELSE 1 END) AS low_line_count
  FROM lineitem WHERE l_shipmode IN ['MAIL', 'SHIP'] AND l_commitdate < l_receiptdate AND l_shipdate < l_commitdate AND l_receiptdate >= '1994-01-01' AND l_receiptdate < '1995-01-01'
  GROUP BY l_shipmode ORDER BY l_shipmode""",
    ),
    13: (
        "sql",
        """SELECT c_count, count(*) AS custdist FROM (SELECT (SELECT count(*) AS n FROM orders WHERE o_custkey = $parent.$current.c_custkey AND NOT (o_comment LIKE '%special%requests%'))[0].n AS c_count FROM customer)
  GROUP BY c_count ORDER BY custdist DESC, c_count DESC""",
    ),
    14: (
        "sql",
        f"""SELECT 100.0 * pr / t AS promo_revenue FROM (SELECT sum(CASE WHEN l_part.p_type LIKE 'PROMO%' THEN {REV} ELSE 0 END) AS pr, sum({REV}) AS t FROM lineitem WHERE l_shipdate >= '1995-09-01' AND l_shipdate < '1995-10-01')""",
    ),
    15: (
        "sql",
        f"""SELECT s_suppkey, l_supp.s_name AS s_name, l_supp.s_address AS s_address, l_supp.s_phone AS s_phone, total_revenue FROM
  (SELECT l_suppkey AS s_suppkey, l_supp, sum({REV}) AS total_revenue FROM lineitem WHERE l_shipdate >= '1996-01-01' AND l_shipdate < '1996-04-01' GROUP BY l_suppkey, l_supp)
  LET $m = (SELECT max(r) AS m FROM (SELECT sum({REV}) AS r FROM lineitem WHERE l_shipdate >= '1996-01-01' AND l_shipdate < '1996-04-01' GROUP BY l_suppkey))
  WHERE total_revenue = $m[0].m ORDER BY s_suppkey""",
    ),
    16: (
        "sql",
        """SELECT p_brand, p_type, p_size, count(distinct(ps_suppkey)) AS supplier_cnt FROM (SELECT ps_part.p_brand AS p_brand, ps_part.p_type AS p_type, ps_part.p_size AS p_size, ps_suppkey FROM partsupp
  WHERE ps_part.p_brand <> 'Brand#45' AND NOT (ps_part.p_type LIKE 'MEDIUM POLISHED%') AND ps_part.p_size IN [49, 14, 23, 45, 19, 3, 36, 9]
  AND ps_suppkey NOT IN (SELECT s_suppkey FROM supplier WHERE s_comment LIKE '%Customer%Complaints%')) GROUP BY p_brand, p_type, p_size ORDER BY supplier_cnt DESC, p_brand, p_type, p_size""",
    ),
    17: (
        "sql",
        """SELECT sum(l_extendedprice) / 7.0 AS avg_yearly FROM lineitem WHERE l_partkey IN (SELECT p_partkey FROM part WHERE p_brand = 'Brand#23' AND p_container = 'MED BOX')
  AND l_quantity < (SELECT 0.2 * avg(l_quantity) AS a FROM lineitem WHERE l_partkey = $parent.$current.l_partkey)[0].a""",
    ),
    18: (
        "sql",
        """SELECT l_order.o_cust.c_name AS c_name, l_order.o_cust.c_custkey AS c_custkey, l_orderkey AS o_orderkey, l_order.o_orderdate AS o_orderdate, l_order.o_totalprice AS o_totalprice, sum_qty
  FROM (SELECT l_orderkey, l_order, sum(l_quantity) AS sum_qty FROM lineitem GROUP BY l_orderkey, l_order) WHERE sum_qty > 300 ORDER BY o_totalprice DESC, o_orderdate LIMIT 100""",
    ),
    19: (
        "sql",
        f"""SELECT sum({REV}) AS revenue FROM lineitem WHERE l_shipmode IN ['AIR', 'AIR REG'] AND l_shipinstruct = 'DELIVER IN PERSON' AND (
  (l_part.p_brand = 'Brand#12' AND l_part.p_container IN ['SM CASE', 'SM BOX', 'SM PACK', 'SM PKG'] AND l_quantity >= 1 AND l_quantity <= 11 AND l_part.p_size >= 1 AND l_part.p_size <= 5)
  OR (l_part.p_brand = 'Brand#23' AND l_part.p_container IN ['MED BAG', 'MED BOX', 'MED PKG', 'MED PACK'] AND l_quantity >= 10 AND l_quantity <= 20 AND l_part.p_size >= 1 AND l_part.p_size <= 10)
  OR (l_part.p_brand = 'Brand#34' AND l_part.p_container IN ['LG CASE', 'LG BOX', 'LG PACK', 'LG PKG'] AND l_quantity >= 20 AND l_quantity <= 30 AND l_part.p_size >= 1 AND l_part.p_size <= 15))""",
    ),
    20: (
        "sql",
        """SELECT s_name, s_address FROM (SELECT ps_supp.s_name AS s_name, ps_supp.s_address AS s_address FROM partsupp
  WHERE ps_partkey IN (SELECT p_partkey FROM part WHERE p_name LIKE 'forest%') AND ps_supp.s_nation.n_name = 'CANADA'
  AND ps_availqty > (SELECT 0.5 * sum(l_quantity) AS q FROM lineitem WHERE l_partkey = $parent.$current.ps_partkey AND l_suppkey = $parent.$current.ps_suppkey
  AND l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01')[0].q) GROUP BY s_name, s_address ORDER BY s_name""",
    ),
    21: (
        "sql",
        """SELECT l_supp.s_name AS s_name, count(*) AS numwait FROM lineitem WHERE l_suppkey IN (SELECT s_suppkey FROM supplier WHERE s_nation.n_name = 'SAUDI ARABIA') AND l_receiptdate > l_commitdate AND l_order.o_orderstatus = 'F'
  AND (SELECT count(*) AS n FROM lineitem WHERE l_orderkey = $parent.$current.l_orderkey AND l_suppkey <> $parent.$current.l_suppkey)[0].n > 0
  AND (SELECT count(*) AS n FROM lineitem WHERE l_orderkey = $parent.$current.l_orderkey AND l_suppkey <> $parent.$current.l_suppkey AND l_receiptdate > l_commitdate)[0].n = 0
  GROUP BY l_supp.s_name ORDER BY numwait DESC, s_name LIMIT 100""",
    ),
    22: (
        "sql",
        """SELECT cntrycode, count(*) AS numcust, sum(c_acctbal) AS totacctbal FROM (SELECT c_phone.substring(0, 2) AS cntrycode, c_acctbal FROM customer
  WHERE c_phone.substring(0, 2) IN ['13', '31', '23', '29', '30', '18', '17']
  AND c_acctbal > (SELECT avg(c_acctbal) AS a FROM customer WHERE c_acctbal > 0.00 AND c_phone.substring(0, 2) IN ['13', '31', '23', '29', '30', '18', '17'])[0].a
  AND (SELECT count(*) AS n FROM orders WHERE o_custkey = $parent.$current.c_custkey)[0].n = 0) GROUP BY cntrycode ORDER BY cntrycode""",
    ),
}
