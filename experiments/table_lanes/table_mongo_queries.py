"""The 22 TPC-H queries as MongoDB aggregation pipelines (the validation parameters of `qgen -d`), for the table-lane class `MongoEngine` (humemai/mmdbbench#328).

Pure data: no import of pymongo, so a test can check the shape of every pipeline without a server. One collection per TPC-H table, money is `Decimal128` and dates are BSON dates: a constant
here is a Python `Decimal` or `datetime`, which the class's codec sends in those types (`table_engine_mongodb.exact_codec`). A join is `$lookup` (the vendor's equality join, on an indexed field of the joined collection), a correlated subquery is a `$lookup` with a `pipeline` and `let`,
a scalar subquery over the whole set is `$setWindowFields` with the default window (the whole partition), a `NOT IN` or `NOT EXISTS` is a `$lookup` whose result must be empty.
Every one of the 22 queries has a form in the aggregation framework (https://www.mongodb.com/docs/manual/reference/operator/aggregation-pipeline/ , 9.0), so no query of this class is
`cannot express`; a wrong answer is `wrong` and a server error is `error`.

Each entry: (collection, pipeline, columns of the select list in order, scalar, parameters the translation relies on). `scalar` is a query without GROUP BY.
"""

from decimal import Decimal

from table_native import date_plus
from table_tpch import utc as day

STAGES = {"$match", "$group", "$sort", "$limit", "$project", "$lookup", "$unwind", "$addFields", "$setWindowFields"}


def rev(p=""):
    """l_extendedprice * (1 - l_discount) of the lineitem fields under the prefix `p` (`l.` after a join)."""
    return {"$multiply": [f"${p}l_extendedprice", {"$subtract": [1, f"${p}l_discount"]}]}


def lk(frm, local, foreign, as_, pipeline=None, let=None):
    d = {"from": frm, "localField": local, "foreignField": foreign, "as": as_}
    if let:
        d["let"] = let
    if pipeline:
        d["pipeline"] = pipeline
    return {"$lookup": d}


def join(frm, local, foreign, as_, pipeline=None, let=None):
    return [lk(frm, local, foreign, as_, pipeline, let), {"$unwind": f"${as_}"}]


def year(path):
    return {"$year": path}


def between(field, lo, hi):
    """lo <= field < hi on a date column, the bounds as ISO text."""
    return {field: {"$gte": day(lo), "$lt": day(hi)}}


def build():
    q = {}
    # Q1: the pricing summary
    q[1] = (
        "lineitem",
        [
            {"$match": {"l_shipdate": {"$lte": day(date_plus("1998-12-01", days=-90))}}},
            {
                "$group": {
                    "_id": {"f": "$l_returnflag", "s": "$l_linestatus"},
                    "sum_qty": {"$sum": "$l_quantity"},
                    "sum_base_price": {"$sum": "$l_extendedprice"},
                    "sum_disc_price": {"$sum": rev()},
                    "sum_charge": {"$sum": {"$multiply": [rev(), {"$add": [1, "$l_tax"]}]}},
                    "avg_qty": {"$avg": "$l_quantity"},
                    "avg_price": {"$avg": "$l_extendedprice"},
                    "avg_disc": {"$avg": "$l_discount"},
                    "count_order": {"$sum": 1},
                }
            },
            {"$sort": {"_id.f": 1, "_id.s": 1}},
            {
                "$project": {
                    "_id": 0,
                    "l_returnflag": "$_id.f",
                    "l_linestatus": "$_id.s",
                    "sum_qty": 1,
                    "sum_base_price": 1,
                    "sum_disc_price": 1,
                    "sum_charge": 1,
                    "avg_qty": 1,
                    "avg_price": 1,
                    "avg_disc": 1,
                    "count_order": 1,
                }
            },
        ],
        [
            "l_returnflag",
            "l_linestatus",
            "sum_qty",
            "sum_base_price",
            "sum_disc_price",
            "sum_charge",
            "avg_qty",
            "avg_price",
            "avg_disc",
            "count_order",
        ],
        False,
        ["'1998-12-01'", "interval '90' day"],
    )
    # Q2: minimum cost supplier; the correlated min() is a window over the parts' European suppliers
    q[2] = (
        "part",
        [
            {"$match": {"p_size": 15, "p_type": {"$regex": "BRASS$"}}},
            *join("partsupp", "p_partkey", "ps_partkey", "ps"),
            *join("supplier", "ps.ps_suppkey", "s_suppkey", "s"),
            *join("nation", "s.s_nationkey", "n_nationkey", "n"),
            *join("region", "n.n_regionkey", "r_regionkey", "r", pipeline=[{"$match": {"r_name": "EUROPE"}}]),
            {"$setWindowFields": {"partitionBy": "$p_partkey", "output": {"min_cost": {"$min": "$ps.ps_supplycost"}}}},
            {"$match": {"$expr": {"$eq": ["$ps.ps_supplycost", "$min_cost"]}}},
            {"$sort": {"s.s_acctbal": -1, "n.n_name": 1, "s.s_name": 1, "p_partkey": 1}},
            {"$limit": 100},
            {
                "$project": {
                    "_id": 0,
                    "s_acctbal": "$s.s_acctbal",
                    "s_name": "$s.s_name",
                    "n_name": "$n.n_name",
                    "p_partkey": 1,
                    "p_mfgr": 1,
                    "s_address": "$s.s_address",
                    "s_phone": "$s.s_phone",
                    "s_comment": "$s.s_comment",
                }
            },
        ],
        ["s_acctbal", "s_name", "n_name", "p_partkey", "p_mfgr", "s_address", "s_phone", "s_comment"],
        False,
        ["p_size = 15", "'%brass'", "'europe'"],
    )
    # Q3: shipping priority
    q[3] = (
        "customer",
        [
            {"$match": {"c_mktsegment": "BUILDING"}},
            *join(
                "orders",
                "c_custkey",
                "o_custkey",
                "o",
                pipeline=[{"$match": {"o_orderdate": {"$lt": day("1995-03-15")}}}],
            ),
            *join(
                "lineitem",
                "o.o_orderkey",
                "l_orderkey",
                "l",
                pipeline=[{"$match": {"l_shipdate": {"$gt": day("1995-03-15")}}}],
            ),
            {
                "$group": {
                    "_id": {"k": "$o.o_orderkey", "d": "$o.o_orderdate", "p": "$o.o_shippriority"},
                    "revenue": {"$sum": rev("l.")},
                }
            },
            {"$sort": {"revenue": -1, "_id.d": 1}},
            {"$limit": 10},
            {
                "$project": {
                    "_id": 0,
                    "l_orderkey": "$_id.k",
                    "revenue": 1,
                    "o_orderdate": "$_id.d",
                    "o_shippriority": "$_id.p",
                }
            },
        ],
        ["l_orderkey", "revenue", "o_orderdate", "o_shippriority"],
        False,
        ["'building'", "'1995-03-15'"],
    )
    # Q4: order priority checking; EXISTS is a lookup limited to one match
    q[4] = (
        "orders",
        [
            {"$match": between("o_orderdate", "1993-07-01", date_plus("1993-07-01", months=3))},
            lk(
                "lineitem",
                "o_orderkey",
                "l_orderkey",
                "l",
                pipeline=[
                    {"$match": {"$expr": {"$lt": ["$l_commitdate", "$l_receiptdate"]}}},
                    {"$limit": 1},
                    {"$project": {"_id": 1}},
                ],
            ),
            {"$match": {"$expr": {"$gt": [{"$size": "$l"}, 0]}}},
            {"$group": {"_id": "$o_orderpriority", "order_count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "o_orderpriority": "$_id", "order_count": 1}},
        ],
        ["o_orderpriority", "order_count"],
        False,
        ["'1993-07-01'", "interval '3' month"],
    )
    # Q5: local supplier volume, from the region down
    q[5] = (
        "region",
        [
            {"$match": {"r_name": "ASIA"}},
            *join("nation", "r_regionkey", "n_regionkey", "n"),
            *join("customer", "n.n_nationkey", "c_nationkey", "c"),
            *join(
                "orders",
                "c.c_custkey",
                "o_custkey",
                "o",
                pipeline=[{"$match": between("o_orderdate", "1994-01-01", "1995-01-01")}],
            ),
            *join("lineitem", "o.o_orderkey", "l_orderkey", "l"),
            *join("supplier", "l.l_suppkey", "s_suppkey", "s"),
            {"$match": {"$expr": {"$eq": ["$s.s_nationkey", "$n.n_nationkey"]}}},
            {"$group": {"_id": "$n.n_name", "revenue": {"$sum": rev("l.")}}},
            {"$sort": {"revenue": -1}},
            {"$project": {"_id": 0, "n_name": "$_id", "revenue": 1}},
        ],
        ["n_name", "revenue"],
        False,
        ["'asia'", "'1994-01-01'", "interval '1' year"],
    )
    # Q6: forecasting revenue change
    q[6] = (
        "lineitem",
        [
            {
                "$match": {
                    **between("l_shipdate", "1994-01-01", "1995-01-01"),
                    "l_discount": {"$gte": Decimal("0.05"), "$lte": Decimal("0.07")},
                    "l_quantity": {"$lt": 24},
                }
            },
            {"$group": {"_id": None, "revenue": {"$sum": {"$multiply": ["$l_extendedprice", "$l_discount"]}}}},
        ],
        ["revenue"],
        True,
        ["'1994-01-01'", "0.06 - 0.01", "0.06 + 0.01", "l_quantity < 24"],
    )
    # Q7: volume shipping, from the two nations down
    q[7] = (
        "nation",
        [
            {"$match": {"n_name": {"$in": ["FRANCE", "GERMANY"]}}},
            *join("supplier", "n_nationkey", "s_nationkey", "s"),
            *join(
                "lineitem",
                "s.s_suppkey",
                "l_suppkey",
                "l",
                pipeline=[{"$match": {"l_shipdate": {"$gte": day("1995-01-01"), "$lte": day("1996-12-31")}}}],
            ),
            *join("orders", "l.l_orderkey", "o_orderkey", "o"),
            *join("customer", "o.o_custkey", "c_custkey", "c"),
            *join("nation", "c.c_nationkey", "n_nationkey", "n2"),
            {
                "$match": {
                    "$or": [{"n_name": "FRANCE", "n2.n_name": "GERMANY"}, {"n_name": "GERMANY", "n2.n_name": "FRANCE"}]
                }
            },
            {
                "$group": {
                    "_id": {"s": "$n_name", "c": "$n2.n_name", "y": year("$l.l_shipdate")},
                    "revenue": {"$sum": rev("l.")},
                }
            },
            {"$sort": {"_id.s": 1, "_id.c": 1, "_id.y": 1}},
            {
                "$project": {
                    "_id": 0,
                    "supp_nation": "$_id.s",
                    "cust_nation": "$_id.c",
                    "l_year": "$_id.y",
                    "revenue": 1,
                }
            },
        ],
        ["supp_nation", "cust_nation", "l_year", "revenue"],
        False,
        ["'france'", "'germany'", "'1995-01-01'", "'1996-12-31'"],
    )
    # Q8: national market share, from the part down
    q[8] = (
        "part",
        [
            {"$match": {"p_type": "ECONOMY ANODIZED STEEL"}},
            *join("lineitem", "p_partkey", "l_partkey", "l"),
            *join(
                "orders",
                "l.l_orderkey",
                "o_orderkey",
                "o",
                pipeline=[{"$match": {"o_orderdate": {"$gte": day("1995-01-01"), "$lte": day("1996-12-31")}}}],
            ),
            *join("customer", "o.o_custkey", "c_custkey", "c"),
            *join("nation", "c.c_nationkey", "n_nationkey", "n1"),
            *join("region", "n1.n_regionkey", "r_regionkey", "r", pipeline=[{"$match": {"r_name": "AMERICA"}}]),
            *join("supplier", "l.l_suppkey", "s_suppkey", "s"),
            *join("nation", "s.s_nationkey", "n_nationkey", "n2"),
            {
                "$group": {
                    "_id": year("$o.o_orderdate"),
                    "brazil": {"$sum": {"$cond": [{"$eq": ["$n2.n_name", "BRAZIL"]}, rev("l."), 0]}},
                    "total": {"$sum": rev("l.")},
                }
            },
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "o_year": "$_id", "mkt_share": {"$divide": ["$brazil", "$total"]}}},
        ],
        ["o_year", "mkt_share"],
        False,
        ["'brazil'", "'america'", "'economy anodized steel'", "'1995-01-01'", "'1996-12-31'"],
    )
    # Q9: product type profit measure
    q[9] = (
        "part",
        [
            {"$match": {"p_name": {"$regex": "green"}}},
            *join("lineitem", "p_partkey", "l_partkey", "l"),
            *join("supplier", "l.l_suppkey", "s_suppkey", "s"),
            *join(
                "partsupp",
                "l.l_partkey",
                "ps_partkey",
                "ps",
                let={"sk": "$l.l_suppkey"},
                pipeline=[{"$match": {"$expr": {"$eq": ["$ps_suppkey", "$$sk"]}}}],
            ),
            *join("orders", "l.l_orderkey", "o_orderkey", "o"),
            *join("nation", "s.s_nationkey", "n_nationkey", "n"),
            {
                "$group": {
                    "_id": {"n": "$n.n_name", "y": year("$o.o_orderdate")},
                    "sum_profit": {
                        "$sum": {"$subtract": [rev("l."), {"$multiply": ["$ps.ps_supplycost", "$l.l_quantity"]}]}
                    },
                }
            },
            {"$sort": {"_id.n": 1, "_id.y": -1}},
            {"$project": {"_id": 0, "nation": "$_id.n", "o_year": "$_id.y", "sum_profit": 1}},
        ],
        ["nation", "o_year", "sum_profit"],
        False,
        ["'%green%'"],
    )
    # Q10: returned item reporting
    q[10] = (
        "orders",
        [
            {"$match": between("o_orderdate", "1993-10-01", date_plus("1993-10-01", months=3))},
            *join("lineitem", "o_orderkey", "l_orderkey", "l", pipeline=[{"$match": {"l_returnflag": "R"}}]),
            *join("customer", "o_custkey", "c_custkey", "c"),
            *join("nation", "c.c_nationkey", "n_nationkey", "n"),
            {
                "$group": {
                    "_id": "$c.c_custkey",
                    "revenue": {"$sum": rev("l.")},
                    "c_name": {"$first": "$c.c_name"},
                    "c_acctbal": {"$first": "$c.c_acctbal"},
                    "n_name": {"$first": "$n.n_name"},
                    "c_address": {"$first": "$c.c_address"},
                    "c_phone": {"$first": "$c.c_phone"},
                    "c_comment": {"$first": "$c.c_comment"},
                }
            },
            {"$sort": {"revenue": -1}},
            {"$limit": 20},
            {
                "$project": {
                    "_id": 0,
                    "c_custkey": "$_id",
                    "c_name": 1,
                    "revenue": 1,
                    "c_acctbal": 1,
                    "n_name": 1,
                    "c_address": 1,
                    "c_phone": 1,
                    "c_comment": 1,
                }
            },
        ],
        ["c_custkey", "c_name", "revenue", "c_acctbal", "n_name", "c_address", "c_phone", "c_comment"],
        False,
        ["'1993-10-01'", "interval '3' month", "l_returnflag = 'r'"],
    )
    # Q11: important stock identification; the scalar subquery is a window over all groups
    q[11] = (
        "nation",
        [
            {"$match": {"n_name": "GERMANY"}},
            *join("supplier", "n_nationkey", "s_nationkey", "s"),
            *join("partsupp", "s.s_suppkey", "ps_suppkey", "ps"),
            {
                "$group": {
                    "_id": "$ps.ps_partkey",
                    "value": {"$sum": {"$multiply": ["$ps.ps_supplycost", "$ps.ps_availqty"]}},
                }
            },
            {"$setWindowFields": {"output": {"total": {"$sum": "$value"}}}},
            {"$match": {"$expr": {"$gt": ["$value", {"$multiply": ["$total", Decimal("0.0001")]}]}}},
            {"$sort": {"value": -1}},
            {"$project": {"_id": 0, "ps_partkey": "$_id", "value": 1}},
        ],
        ["ps_partkey", "value"],
        False,
        ["'germany'", "0.0001000000"],
    )
    # Q12: shipping modes and order priority
    q[12] = (
        "lineitem",
        [
            {
                "$match": {
                    "l_shipmode": {"$in": ["MAIL", "SHIP"]},
                    **between("l_receiptdate", "1994-01-01", "1995-01-01"),
                    "$expr": {
                        "$and": [
                            {"$lt": ["$l_commitdate", "$l_receiptdate"]},
                            {"$lt": ["$l_shipdate", "$l_commitdate"]},
                        ]
                    },
                }
            },
            *join("orders", "l_orderkey", "o_orderkey", "o"),
            {
                "$group": {
                    "_id": "$l_shipmode",
                    "high_line_count": {
                        "$sum": {"$cond": [{"$in": ["$o.o_orderpriority", ["1-URGENT", "2-HIGH"]]}, 1, 0]}
                    },
                    "low_line_count": {
                        "$sum": {"$cond": [{"$in": ["$o.o_orderpriority", ["1-URGENT", "2-HIGH"]]}, 0, 1]}
                    },
                }
            },
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "l_shipmode": "$_id", "high_line_count": 1, "low_line_count": 1}},
        ],
        ["l_shipmode", "high_line_count", "low_line_count"],
        False,
        ["'mail'", "'ship'", "'1994-01-01'", "interval '1' year"],
    )
    # Q13: customer distribution; the left outer join is a lookup that keeps customers with no match (an empty array)
    q[13] = (
        "customer",
        [
            lk(
                "orders",
                "c_custkey",
                "o_custkey",
                "o",
                pipeline=[
                    {"$match": {"o_comment": {"$not": {"$regex": "special.*requests"}}}},
                    {"$project": {"_id": 1}},
                ],
            ),
            {"$project": {"c_count": {"$size": "$o"}}},
            {"$group": {"_id": "$c_count", "custdist": {"$sum": 1}}},
            {"$sort": {"custdist": -1, "_id": -1}},
            {"$project": {"_id": 0, "c_count": "$_id", "custdist": 1}},
        ],
        ["c_count", "custdist"],
        False,
        ["'%special%requests%'"],
    )
    # Q14: promotion effect
    q[14] = (
        "lineitem",
        [
            {"$match": between("l_shipdate", "1995-09-01", date_plus("1995-09-01", months=1))},
            *join("part", "l_partkey", "p_partkey", "p"),
            {
                "$group": {
                    "_id": None,
                    "promo": {
                        "$sum": {"$cond": [{"$regexMatch": {"input": "$p.p_type", "regex": "^PROMO"}}, rev(), 0]}
                    },
                    "total": {"$sum": rev()},
                }
            },
            {"$project": {"_id": 0, "promo_revenue": {"$divide": [{"$multiply": [100, "$promo"]}, "$total"]}}},
        ],
        ["promo_revenue"],
        True,
        ["'1995-09-01'", "interval '1' month", "'promo%'"],
    )
    # Q15: top supplier; the view is the first group, its max() a window
    q[15] = (
        "lineitem",
        [
            {"$match": between("l_shipdate", "1996-01-01", date_plus("1996-01-01", months=3))},
            {"$group": {"_id": "$l_suppkey", "total_revenue": {"$sum": rev()}}},
            {"$setWindowFields": {"output": {"max_revenue": {"$max": "$total_revenue"}}}},
            {"$match": {"$expr": {"$eq": ["$total_revenue", "$max_revenue"]}}},
            *join("supplier", "_id", "s_suppkey", "s"),
            {"$sort": {"_id": 1}},
            {
                "$project": {
                    "_id": 0,
                    "s_suppkey": "$_id",
                    "s_name": "$s.s_name",
                    "s_address": "$s.s_address",
                    "s_phone": "$s.s_phone",
                    "total_revenue": 1,
                }
            },
        ],
        ["s_suppkey", "s_name", "s_address", "s_phone", "total_revenue"],
        False,
        ["'1996-01-01'", "interval '3' month"],
    )
    # Q16: parts and suppliers relationship; NOT IN is a lookup that must be empty, count(DISTINCT) is $addToSet and $size
    q[16] = (
        "part",
        [
            {
                "$match": {
                    "p_brand": {"$ne": "Brand#45"},
                    "p_type": {"$not": {"$regex": "^MEDIUM POLISHED"}},
                    "p_size": {"$in": [49, 14, 23, 45, 19, 3, 36, 9]},
                }
            },
            *join("partsupp", "p_partkey", "ps_partkey", "ps"),
            lk(
                "supplier",
                "ps.ps_suppkey",
                "s_suppkey",
                "bad",
                pipeline=[{"$match": {"s_comment": {"$regex": "Customer.*Complaints"}}}, {"$project": {"_id": 1}}],
            ),
            {"$match": {"$expr": {"$eq": [{"$size": "$bad"}, 0]}}},
            {
                "$group": {
                    "_id": {"b": "$p_brand", "t": "$p_type", "s": "$p_size"},
                    "supp": {"$addToSet": "$ps.ps_suppkey"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "p_brand": "$_id.b",
                    "p_type": "$_id.t",
                    "p_size": "$_id.s",
                    "supplier_cnt": {"$size": "$supp"},
                }
            },
            {"$sort": {"supplier_cnt": -1, "p_brand": 1, "p_type": 1, "p_size": 1}},
        ],
        ["p_brand", "p_type", "p_size", "supplier_cnt"],
        False,
        ["'brand#45'", "'medium polished%'", "(49, 14, 23, 45, 19, 3, 36, 9)", "'%customer%complaints%'"],
    )
    # Q17: small-quantity-order revenue; the correlated avg() is taken over the lineitems the lookup brings
    q[17] = (
        "part",
        [
            {"$match": {"p_brand": "Brand#23", "p_container": "MED BOX"}},
            lk("lineitem", "p_partkey", "l_partkey", "l"),
            {"$addFields": {"avg_qty": {"$avg": "$l.l_quantity"}}},
            {"$unwind": "$l"},
            {"$match": {"$expr": {"$lt": ["$l.l_quantity", {"$multiply": [Decimal("0.2"), "$avg_qty"]}]}}},
            {"$group": {"_id": None, "total": {"$sum": "$l.l_extendedprice"}}},
            {"$project": {"_id": 0, "avg_yearly": {"$divide": ["$total", Decimal("7.0")]}}},
        ],
        ["avg_yearly"],
        True,
        ["'brand#23'", "'med box'", "7.0", "0.2"],
    )
    # Q18: large volume customer; the HAVING subquery is the group and its match
    q[18] = (
        "lineitem",
        [
            {"$group": {"_id": "$l_orderkey", "sum_qty": {"$sum": "$l_quantity"}}},
            {"$match": {"sum_qty": {"$gt": 300}}},
            *join("orders", "_id", "o_orderkey", "o"),
            *join("customer", "o.o_custkey", "c_custkey", "c"),
            {"$sort": {"o.o_totalprice": -1, "o.o_orderdate": 1}},
            {"$limit": 100},
            {
                "$project": {
                    "_id": 0,
                    "c_name": "$c.c_name",
                    "c_custkey": "$c.c_custkey",
                    "o_orderkey": "$_id",
                    "o_orderdate": "$o.o_orderdate",
                    "o_totalprice": "$o.o_totalprice",
                    "sum_qty": 1,
                }
            },
        ],
        ["c_name", "c_custkey", "o_orderkey", "o_orderdate", "o_totalprice", "sum_qty"],
        False,
        ["> 300"],
    )
    # Q19: discounted revenue
    q[19] = (
        "lineitem",
        [
            {"$match": {"l_shipmode": {"$in": ["AIR", "AIR REG"]}, "l_shipinstruct": "DELIVER IN PERSON"}},
            *join("part", "l_partkey", "p_partkey", "p"),
            {
                "$match": {
                    "$or": [
                        {
                            "p.p_brand": "Brand#12",
                            "p.p_container": {"$in": ["SM CASE", "SM BOX", "SM PACK", "SM PKG"]},
                            "l_quantity": {"$gte": 1, "$lte": 11},
                            "p.p_size": {"$gte": 1, "$lte": 5},
                        },
                        {
                            "p.p_brand": "Brand#23",
                            "p.p_container": {"$in": ["MED BAG", "MED BOX", "MED PKG", "MED PACK"]},
                            "l_quantity": {"$gte": 10, "$lte": 20},
                            "p.p_size": {"$gte": 1, "$lte": 10},
                        },
                        {
                            "p.p_brand": "Brand#34",
                            "p.p_container": {"$in": ["LG CASE", "LG BOX", "LG PACK", "LG PKG"]},
                            "l_quantity": {"$gte": 20, "$lte": 30},
                            "p.p_size": {"$gte": 1, "$lte": 15},
                        },
                    ]
                }
            },
            {"$group": {"_id": None, "revenue": {"$sum": rev()}}},
        ],
        ["revenue"],
        True,
        [
            "'brand#12'",
            "'brand#23'",
            "'brand#34'",
            "l_quantity <= 1 + 10",
            "l_quantity <= 20 + 10",
            "'deliver in person'",
        ],
    )
    # Q20: potential part promotion; the correlated sum() is a lookup with let, and a part-supplier pair with no lineitem has a NULL sum, so it is dropped (size > 0)
    q[20] = (
        "part",
        [
            {"$match": {"p_name": {"$regex": "^forest"}}},
            *join("partsupp", "p_partkey", "ps_partkey", "ps"),
            lk(
                "lineitem",
                "ps.ps_partkey",
                "l_partkey",
                "l",
                let={"sk": "$ps.ps_suppkey"},
                pipeline=[
                    {
                        "$match": {
                            "$expr": {"$eq": ["$l_suppkey", "$$sk"]},
                            **between("l_shipdate", "1994-01-01", "1995-01-01"),
                        }
                    },
                    {"$project": {"l_quantity": 1}},
                ],
            ),
            {
                "$match": {
                    "$expr": {
                        "$and": [
                            {"$gt": [{"$size": "$l"}, 0]},
                            {"$gt": ["$ps.ps_availqty", {"$multiply": [Decimal("0.5"), {"$sum": "$l.l_quantity"}]}]},
                        ]
                    }
                }
            },
            {"$group": {"_id": "$ps.ps_suppkey"}},
            *join("supplier", "_id", "s_suppkey", "s"),
            *join("nation", "s.s_nationkey", "n_nationkey", "n", pipeline=[{"$match": {"n_name": "CANADA"}}]),
            {"$sort": {"s.s_name": 1}},
            {"$project": {"_id": 0, "s_name": "$s.s_name", "s_address": "$s.s_address"}},
        ],
        ["s_name", "s_address"],
        False,
        ["'forest%'", "'canada'", "'1994-01-01'", "0.5"],
    )
    # Q21: suppliers who kept orders waiting; EXISTS and NOT EXISTS are lookups limited to one match, with let on the supplier of l1
    q[21] = (
        "nation",
        [
            {"$match": {"n_name": "SAUDI ARABIA"}},
            *join("supplier", "n_nationkey", "s_nationkey", "s"),
            *join(
                "lineitem",
                "s.s_suppkey",
                "l_suppkey",
                "l1",
                pipeline=[{"$match": {"$expr": {"$gt": ["$l_receiptdate", "$l_commitdate"]}}}],
            ),
            *join("orders", "l1.l_orderkey", "o_orderkey", "o", pipeline=[{"$match": {"o_orderstatus": "F"}}]),
            lk(
                "lineitem",
                "l1.l_orderkey",
                "l_orderkey",
                "l2",
                let={"sk": "$l1.l_suppkey"},
                pipeline=[
                    {"$match": {"$expr": {"$ne": ["$l_suppkey", "$$sk"]}}},
                    {"$limit": 1},
                    {"$project": {"_id": 1}},
                ],
            ),
            lk(
                "lineitem",
                "l1.l_orderkey",
                "l_orderkey",
                "l3",
                let={"sk": "$l1.l_suppkey"},
                pipeline=[
                    {
                        "$match": {
                            "$expr": {
                                "$and": [{"$ne": ["$l_suppkey", "$$sk"]}, {"$gt": ["$l_receiptdate", "$l_commitdate"]}]
                            }
                        }
                    },
                    {"$limit": 1},
                    {"$project": {"_id": 1}},
                ],
            ),
            {"$match": {"$expr": {"$and": [{"$gt": [{"$size": "$l2"}, 0]}, {"$eq": [{"$size": "$l3"}, 0]}]}}},
            {"$group": {"_id": "$s.s_name", "numwait": {"$sum": 1}}},
            {"$sort": {"numwait": -1, "_id": 1}},
            {"$limit": 100},
            {"$project": {"_id": 0, "s_name": "$_id", "numwait": 1}},
        ],
        ["s_name", "numwait"],
        False,
        ["'saudi arabia'", "o_orderstatus = 'f'"],
    )
    # Q22: global sales opportunity; the scalar subquery is a window of the positive balances, NOT EXISTS a lookup that must be empty
    codes = ["13", "31", "23", "29", "30", "18", "17"]
    q[22] = (
        "customer",
        [
            {"$addFields": {"cc": {"$substrBytes": ["$c_phone", 0, 2]}}},
            {"$match": {"cc": {"$in": codes}}},
            {"$addFields": {"pos": {"$cond": [{"$gt": ["$c_acctbal", 0]}, "$c_acctbal", "$$REMOVE"]}}},
            {"$setWindowFields": {"output": {"avg_pos": {"$avg": "$pos"}}}},
            {"$match": {"$expr": {"$gt": ["$c_acctbal", "$avg_pos"]}}},
            lk("orders", "c_custkey", "o_custkey", "o", pipeline=[{"$limit": 1}, {"$project": {"_id": 1}}]),
            {"$match": {"$expr": {"$eq": [{"$size": "$o"}, 0]}}},
            {"$group": {"_id": "$cc", "numcust": {"$sum": 1}, "totacctbal": {"$sum": "$c_acctbal"}}},
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "cntrycode": "$_id", "numcust": 1, "totacctbal": 1}},
        ],
        ["cntrycode", "numcust", "totacctbal"],
        False,
        ["('13', '31', '23', '29', '30', '18', '17')", "c_acctbal > 0.00"],
    )
    return q


QUERIES = build()
