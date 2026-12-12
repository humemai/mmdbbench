#!/usr/bin/env python3
"""Probes of engine behaviour through the bindings, run on two wheels (26.9.1 from PyPI, official 26.10.1)
so each claim in the release notes and each known-issues entry gets a before and an after.

Usage: python probes.py <label> [probe names...]   (one JSON line per probe on stdout)

Every probe opens its own database in a temp dir, never raises out of this file, and returns a
short JSON-able value.  The JVM gets 1 GB of heap; nothing here times anything.
"""

import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from decimal import Decimal

import arcadedb_embedded as adb

HEAP = {"jvm_kwargs": {"heap_size": "1g"}}
ROOT = tempfile.mkdtemp(
    prefix="probe-", dir=os.environ.get("PROBE_TMP", "$BUILD_SCRATCH/release-rehearsal-26101/probe-tmp")
)
PROBES = {}


def probe(fn):
    PROBES[fn.__name__] = fn
    return fn


def newdb(name):
    p = os.path.join(ROOT, name)
    return adb.create_database(p, **HEAP)


def rows(db, lang, q, *a):
    return db.query(lang, q, *a).to_list()


def cnt(db, q, *a):
    return rows(db, "sql", "SELECT count(*) AS c FROM (" + q + ")", *a)[0]["c"]


def attempt(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return "RAISES %s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:160])


@probe
def decimal_scale_8885():
    with newdb("dec") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.b DECIMAL")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET b = :v", {"v": Decimal("19.90")})

        def q(s, p):
            return len(rows(db, "sql", s, p))

        return {
            "eq_param_19.9": attempt(lambda: q("SELECT FROM T WHERE b = :v", {"v": Decimal("19.9")})),
            "in_param": attempt(lambda: q("SELECT FROM T WHERE b IN :v", {"v": [Decimal("19.9")]})),
            "eq_string_literal": attempt(lambda: len(rows(db, "sql", "SELECT FROM T WHERE b = '19.9'"))),
        }


@probe
def bool_index_8887():
    with newdb("bool") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.a BOOLEAN")
        db.command("sql", "CREATE INDEX ON T (a) NOTUNIQUE")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET a = true")
        return {
            "eq_1": attempt(lambda: len(rows(db, "sql", "SELECT FROM T WHERE a = ?", 1))),
            "eq_'true'": attempt(lambda: len(rows(db, "sql", "SELECT FROM T WHERE a = ?", "true"))),
            "eq_True": attempt(lambda: len(rows(db, "sql", "SELECT FROM T WHERE a = ?", True))),
        }


@probe
def long_above_2_53_8888():
    with newdb("long") as db:
        db.command("opencypher", "CREATE (:C {b: %d})" % (2**53)) if False else None
        db.command("sql", "CREATE VERTEX TYPE C")
        db.command("sql", "CREATE PROPERTY C.b LONG")
        with db.transaction():
            db.command("sql", "CREATE VERTEX C SET b = %d" % (2**53))
            db.command("sql", "CREATE VERTEX C SET b = %d" % (2**53 + 1))

        def c(v):
            return len(rows(db, "opencypher", "MATCH (n:C) WHERE n.b = $v RETURN n.b AS b", {"v": v}))

        return {
            "float_2^53": attempt(lambda: c(float(2**53))),
            "Decimal_2^53+1": attempt(lambda: c(Decimal(2**53 + 1))),
            "int_2^53+1": attempt(lambda: c(2**53 + 1)),
        }


@probe
def by_item_contains_8890():
    with newdb("byitem") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.l LIST OF DOUBLE")
        db.command("sql", "CREATE INDEX ON T (l BY ITEM) NOTUNIQUE")
        db.command("sql", "CREATE DOCUMENT TYPE U")
        db.command("sql", "CREATE PROPERTY U.l LIST OF DOUBLE")
        db.command("sql", "CREATE DOCUMENT TYPE M")
        db.command("sql", "CREATE PROPERTY M.m MAP OF DOUBLE")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET l = [7.0, 8.5]")
            db.command("sql", "INSERT INTO U SET l = [7.0, 8.5]")
            db.command("sql", "INSERT INTO M SET m = {'x': 7.0}")
        return {
            "indexed_list_contains_7": attempt(lambda: len(rows(db, "sql", "SELECT FROM T WHERE l CONTAINS ?", 7))),
            "unindexed_list_contains_7": attempt(lambda: len(rows(db, "sql", "SELECT FROM U WHERE l CONTAINS ?", 7))),
            "map_containsvalue_7": attempt(lambda: len(rows(db, "sql", "SELECT FROM M WHERE m CONTAINSVALUE ?", 7))),
        }


@probe
def unique_composite_prefix_8806():
    with newdb("ucomp") as db:
        db.command("sql", "CREATE DOCUMENT TYPE Point")
        db.command("sql", "CREATE PROPERTY Point.host STRING")
        db.command("sql", "CREATE PROPERTY Point.ts LONG")
        db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE")
        n, hosts = 300_000, 10
        batch = []
        for i in range(n):
            batch.append({"host": "host_%d" % (i % hosts), "ts": i})
        db.insert_many("Point", batch, commit_every=1000)
        return {
            "count_host_7_expect_30000": attempt(
                lambda: rows(db, "sql", "SELECT count(*) AS c FROM Point WHERE host = 'host_7'")[0]["c"]
            ),
            "count_host_7_with_ts_bound": attempt(
                lambda: rows(
                    db, "sql", "SELECT count(*) AS c FROM Point WHERE host = ? AND ts >= ?", "host_7", -(2**63)
                )[0]["c"]
            ),
        }


@probe
def update_moves_indexed_key_8814():
    with newdb("halloween") as db:
        db.command("sql", "CREATE VERTEX TYPE V")
        db.command("sql", "CREATE PROPERTY V.a INTEGER")
        db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE")
        with db.transaction():
            for a in range(2000):
                db.command("sql", "CREATE VERTEX V SET a = ?", a)
        with db.transaction():
            res = db.command("sql", "UPDATE V SET a = a + 10 WHERE a BETWEEN 0 AND 1000").to_list()
        return {
            "update_result_count_expect_1001": res[0].get("count") if res else None,
            "records_with_a_over_1000_and_under_1011_expect_10": cnt(db, "SELECT FROM V WHERE a > 1000 AND a < 1011"),
        }


@probe
def tx_index_range_reads_8817():
    with newdb("txrange") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.k INTEGER")
        db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE")
        db.insert_many("T", ({"k": 10 + i} for i in range(200_000)), commit_every=5000)
        db.command("sql", "REBUILD INDEX `T[k]`") if False else None
        db.begin()
        db.command("sql", "INSERT INTO T SET k = 5")
        out = {
            "range_k_lt_8_in_tx_expect_1": attempt(
                lambda: rows(db, "sql", "SELECT count(*) AS c FROM T WHERE k < 8")[0]["c"]
            ),
            "min_k_in_tx_expect_5": attempt(lambda: rows(db, "sql", "SELECT min(k) AS m FROM T")[0]["m"]),
        }
        db.rollback()
        return out


@probe
def hash_index_delete_8829():
    with newdb("hashdel") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.id INTEGER")
        db.command("sql", "CREATE PROPERTY T.k INTEGER")
        db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE_HASH")
        db.insert_many("T", ({"id": i, "k": i % 1000} for i in range(30_000)), commit_every=5000)
        failed = 0
        for t in range(30):
            try:
                with db.transaction():
                    db.command("sql", "DELETE FROM T WHERE id >= ? AND id < ?", t * 1000, (t + 1) * 1000)
            except Exception:  # noqa: BLE001
                failed += 1
        return {"failed_transactions_of_30_expect_0": failed, "left_expect_0": cnt(db, "SELECT FROM T")}


@probe
def null_strategy_upper_bound_8833():
    with newdb("nullstrat") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.p INTEGER")
        db.command("sql", "CREATE INDEX ON T (p) NOTUNIQUE NULL_STRATEGY INDEX")
        with db.transaction():
            for p in range(10):
                db.command("sql", "INSERT INTO T SET p = ?", p)
            for _ in range(3):
                db.command("sql", "INSERT INTO T SET x = 1")
        return {
            "count_p_lt_2_expect_2": attempt(
                lambda: rows(db, "sql", "SELECT count(*) AS c FROM T WHERE p < 2")[0]["c"]
            ),
            "first_p_le_0_expect_0": attempt(
                lambda: rows(db, "sql", "SELECT p FROM T WHERE p <= 0 ORDER BY p LIMIT 1")[0].get("p")
            ),
        }


@probe
def cypher_subtype_range_8834():
    with newdb("subrange") as db:
        db.command("sql", "CREATE VERTEX TYPE P")
        db.command("sql", "CREATE PROPERTY P.a INTEGER")
        db.command("sql", "CREATE VERTEX TYPE Q EXTENDS P")
        db.command("sql", "CREATE VERTEX TYPE R EXTENDS P")
        db.command("sql", "CREATE INDEX ON P (a) NOTUNIQUE")
        with db.transaction():
            db.command("sql", "CREATE VERTEX P SET a = 600")
            db.command("sql", "CREATE VERTEX Q SET a = 700")
            db.command("sql", "CREATE VERTEX R SET a = 800")
        return {
            "match_Q_a_gt_500_expect_1": attempt(
                lambda: len(rows(db, "opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS a"))
            )
        }


@probe
def cypher_hash_only_range_8835():
    with newdb("hashrange") as db:
        db.command("sql", "CREATE VERTEX TYPE H")
        db.command("sql", "CREATE PROPERTY H.k INTEGER")
        db.command("sql", "CREATE INDEX ON H (k) NOTUNIQUE_HASH")
        with db.transaction():
            for k in range(10):
                db.command("sql", "CREATE VERTEX H SET k = ?", k)
        return {
            "cypher_k_gt_5_expect_4": attempt(
                lambda: len(rows(db, "opencypher", "MATCH (n:H) WHERE n.k > 5 RETURN n.k AS k"))
            ),
            "cypher_k_eq_5_expect_1": attempt(
                lambda: len(rows(db, "opencypher", "MATCH (n:H) WHERE n.k = 5 RETURN n.k AS k"))
            ),
        }


@probe
def decimal_literal_8872():
    with newdb("declit") as db:
        db.command("sql", "CREATE DOCUMENT TYPE D")
        db.command("sql", "CREATE PROPERTY D.dec DECIMAL")
        with db.transaction():
            db.command("sql", "INSERT INTO D SET dec = 12345678901234567890.123456789012345678")
            db.command("sql", "INSERT INTO D SET dec = '12345678901234567890.123456789012345678'")
            db.command(
                "sql", "INSERT INTO D SET dec = :dec", {"dec": Decimal("12345678901234567890.123456789012345678")}
            )
            db.command("sql", "INSERT INTO D SET dec = ?", Decimal("12345678901234567890.123456789012345678"))
        return {
            "stored_unquoted_literal_then_quoted_named_positional": [
                str(r["dec"]) for r in rows(db, "sql", "SELECT dec FROM D")
            ]
        }


@probe
def unparseable_datetime_8090():
    with newdb("baddt") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.d DATETIME")

        def go():
            with db.transaction():
                db.command("sql", "INSERT INTO T SET d = 'not a date'")
            return "stored: %r" % rows(db, "sql", "SELECT d FROM T")[0].get("d")

        return {"insert_garbage_into_DATETIME": attempt(go)}


@probe
def map_value_wrong_type_9110():
    with newdb("badmap") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.m MAP OF INTEGER")

        def go():
            with db.transaction():
                db.command("sql", "INSERT INTO T SET m = {'x': 'abc'}")
            return "stored: %r" % rows(db, "sql", "SELECT m FROM T")[0].get("m")

        return {"insert_text_into_MAP_OF_INTEGER": attempt(go)}


@probe
def truncate_nonempty_vertex_type_8042():
    with newdb("trunc") as db:
        db.command("sql", "CREATE VERTEX TYPE V")
        with db.transaction():
            db.command("sql", "CREATE VERTEX V SET a = 1")
        r = attempt(lambda: db.command("sql", "TRUNCATE TYPE V") and "no error")
        return {"truncate_nonempty_vertex_type": r, "records_left": cnt(db, "SELECT FROM V")}


@probe
def count_distinct_8889():
    with newdb("cd") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        with db.transaction():
            for v in (1, 1, 2, 3, 3):
                db.command("sql", "INSERT INTO T SET v = ?", v)
        return {
            "count_distinct_expect_3": attempt(lambda: rows(db, "sql", "SELECT count(DISTINCT v) AS c FROM T")[0]["c"])
        }


@probe
def sum_long_overflow_8972():
    with newdb("sumof") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.v LONG")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET v = 9223372036854775807")
            db.command("sql", "INSERT INTO T SET v = 10")
        r = attempt(lambda: rows(db, "sql", "SELECT sum(v) AS s FROM T")[0]["s"])
        return {"sum_of_Long.MAX_plus_10_expect_9223372036854775817": repr(r)}


@probe
def update_nested_map_key_and_set_remove_8027_8032():
    with newdb("nested") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET m = {'a': 1, 'b': 2}, l = [1, 2, 3]")
        with db.transaction():
            db.command("sql", "UPDATE T SET m.a = 99")
        with db.transaction():
            db.command("sql", "UPDATE T SET l[1] = 77")
        r = rows(db, "sql", "SELECT m, l FROM T")[0]
        return {"after_UPDATE_m.a=99_and_l[1]=77": {"m": r.get("m"), "l": r.get("l")}}


@probe
def insert_many_parallel_rejected_record():
    with newdb("par") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T BUCKETS 4")
        db.command("sql", "CREATE PROPERTY T.k INTEGER")
        db.command("sql", "CREATE INDEX ON T (k) UNIQUE")
        return {
            "insert_many_parallel_duplicate_key": attempt(
                lambda: db.insert_many("T", [{"k": 1}, {"k": 1}, {"k": 2}], parallel=True)
            )
        }


@probe
def timebucket_type_7610():
    with newdb("tb") as db:
        db.command("sql", "CREATE TIMESERIES TYPE TempData TIMESTAMP ts TAGS (sensor_id STRING) FIELDS (value DOUBLE)")
        with db.transaction():
            db.command("sql", "INSERT INTO TempData SET ts = 3600000, sensor_id = 'A', value = 10.0")
            db.command("sql", "INSERT INTO TempData SET ts = 3601000, sensor_id = 'A', value = 20.0")
        r = rows(
            db,
            "sql",
            "SELECT ts.timeBucket('1h', ts) AS hour, avg(value) AS avg_val FROM TempData GROUP BY hour ORDER BY hour",
        )
        h = r[0]["hour"]
        return {"bucket_value": repr(h), "python_type": type(h).__name__, "tzinfo": str(getattr(h, "tzinfo", None))}


@probe
def parallel_scan_in_transaction():
    with newdb("parscan") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T BUCKETS 4")
        db.command("sql", "CREATE PROPERTY T.v INTEGER")
        db.insert_many("T", ({"v": i % 100} for i in range(100_000)), commit_every=10000)

        def plan(label):
            r = rows(db, "sql", "EXPLAIN SELECT count(*) AS c FROM T WHERE v > 50")
            txt = json.dumps(r, default=str)
            return {
                "mentions_parallel": "arallel" in txt,
                "plan_head": (r[0].get("executionPlanAsString") or txt)[:300].replace("\n", " | ") if r else None,
            }

        out = {"outside_transaction": plan("out")}
        db.begin()
        out["inside_transaction_nothing_written"] = plan("in-empty")
        db.command("sql", "INSERT INTO T SET v = 1")
        out["inside_transaction_after_a_write"] = plan("in-written")
        db.rollback()
        return out


@probe
def sysdate_utc_offset_8892():
    # JVM zone comes from TZ (the JVM reads it at start); run this probe in a process with TZ=Asia/Seoul
    with newdb("sysd") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.t DATETIME")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET t = sysdate()")
        v = rows(db, "sql", "SELECT t FROM T")[0]["t"]
        import datetime as dt

        now = dt.datetime.now(dt.timezone.utc)
        if v.tzinfo is None:
            v_utc = v.replace(tzinfo=dt.timezone.utc)
        else:
            v_utc = v.astimezone(dt.timezone.utc)
        return {
            "TZ": os.environ.get("TZ"),
            "stored_minus_now_seconds_expect_about_0": round((v_utc - now).total_seconds()),
        }


def main():
    label = sys.argv[1]
    names = sys.argv[2:] or list(PROBES)
    for n in names:
        t0 = time.time()
        try:
            out = PROBES[n]()
        except Exception as e:  # noqa: BLE001
            out = "PROBE-ERROR %s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:200])
            traceback.print_exc(file=sys.stderr)
        print(
            json.dumps({"wheel": label, "probe": n, "seconds": round(time.time() - t0, 1), "result": out}, default=str),
            flush=True,
        )
    shutil.rmtree(ROOT, ignore_errors=True)


if __name__ == "__main__":
    main()
