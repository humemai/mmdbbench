#!/usr/bin/env python3
"""Client side of the durability audit (see audit.py for the README).

One function per engine: set the engine up, read the real setting back FROM the running engine, run
the insert loop, and write a JSON file with the read-back values and the three time windows (idle,
the 1,000 inserts, the time after). The loop is one writer, one row per statement, autocommit, so
every insert is one commit. Nothing here is timed for a result: the window times only tell audit.py
which strace lines belong to the inserts.
"""

import argparse
import json
import sys
import time
import urllib.request


def timed(n, fn, idle_s, post_s):
    """Warm up, then an idle window, then n calls of fn(i), then wait so that delayed syncs show in the post window."""
    for i in range(20):
        fn(-1 - i)
    time.sleep(0.5)
    i0 = time.time()
    time.sleep(idle_s)
    i1 = time.time()
    t0 = time.time()
    for i in range(n):
        fn(i)
    t1 = time.time()
    time.sleep(post_s + 0.3)
    return {"idle": [i0, i1], "window": [t0, t1]}


def http(method, url, body=None, headers=None, timeout=60):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


def wait_for(fn, what, seconds=240):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            return fn()
        except Exception as e:  # engine still starting
            last = e
            time.sleep(1)
    raise RuntimeError(f"{what} not ready: {last!r}")


# ---------------------------------------------------------------- PostgreSQL family
def p_postgresql(a, rec, timescale=False):
    import psycopg

    c = wait_for(
        lambda: psycopg.connect(f"host=127.0.0.1 port={a.port} user=postgres dbname=postgres", autocommit=True),
        "postgres",
    )
    if timescale:
        c.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
        c.execute("CREATE TABLE m(ts timestamptz NOT NULL, host text, v float8)")
        c.execute("SELECT create_hypertable('m','ts')")
        sql, mk = "INSERT INTO m(ts, host, v) VALUES (now(), %s, %s)", lambda i: (f"h{i % 10}", float(i))
        rec["timescaledb_version"] = c.execute(
            "SELECT extversion FROM pg_extension WHERE extname='timescaledb'"
        ).fetchone()[0]
    else:
        c.execute("CREATE TABLE t(id int, v text)")
        sql, mk = "INSERT INTO t(id, v) VALUES (%s, %s)", lambda i: (i, "x" * 50)
    names = [
        "synchronous_commit",
        "fsync",
        "wal_sync_method",
        "full_page_writes",
        "commit_delay",
        "wal_writer_delay",
        "synchronous_standby_names",
    ]
    rec["readback"] = {n: c.execute("SELECT current_setting(%s)", (n,)).fetchone()[0] for n in names}
    rec["readback"]["server_version"] = c.execute("SHOW server_version").fetchone()[0]
    rec["readback_command"] = (
        "SELECT current_setting('synchronous_commit'), current_setting('fsync'), current_setting('wal_sync_method')"
    )
    rec.update(timed(a.n, lambda i: c.execute(sql, mk(i)), a.idle, a.post))
    rec["rows_after"] = c.execute("SELECT count(*) FROM " + ("m" if timescale else "t")).fetchone()[0]


def p_timescaledb(a, rec):
    p_postgresql(a, rec, timescale=True)


# ---------------------------------------------------------------- embedded engines
SQLITE_VARIANTS = {
    "strict": ("WAL", "FULL"),
    "bounded": ("WAL", "NORMAL"),
    "library_default": (None, None),
    "wal_extra": ("WAL", "EXTRA"),
}


def _sqlite_open(a):
    import os
    import sqlite3

    cx = sqlite3.connect(os.path.join(a.data, "t.db"), isolation_level=None)
    jm, sy = SQLITE_VARIANTS[a.variant]
    if jm:
        cx.execute(f"PRAGMA journal_mode={jm}")
        cx.execute(f"PRAGMA synchronous={sy}")
    return cx


def _sqlite_readback(cx):
    return {
        "journal_mode": cx.execute("PRAGMA journal_mode").fetchone()[0],
        "synchronous": cx.execute("PRAGMA synchronous").fetchone()[0],
        "synchronous_legend": "0 OFF, 1 NORMAL, 2 FULL, 3 EXTRA",
        "sqlite_version": cx.execute("SELECT sqlite_version()").fetchone()[0],
        "fullfsync": cx.execute("PRAGMA fullfsync").fetchone()[0],
    }


def p_sqlite(a, rec):
    cx = _sqlite_open(a)
    cx.execute("CREATE TABLE t(id INTEGER, v TEXT)")
    rec["readback"] = _sqlite_readback(cx)
    rec["readback_command"] = "PRAGMA journal_mode; PRAGMA synchronous; SELECT sqlite_version()"
    rec.update(timed(a.n, lambda i: cx.execute("INSERT INTO t VALUES (?, ?)", (i, "x" * 50)), a.idle, a.post))
    rec["rows_after"] = cx.execute("SELECT count(*) FROM t").fetchone()[0]


def p_sqlite_vec(a, rec):
    import sqlite_vec

    cx = _sqlite_open(a)
    cx.enable_load_extension(True)
    sqlite_vec.load(cx)
    cx.enable_load_extension(False)
    cx.execute("CREATE VIRTUAL TABLE v USING vec0(emb float[8])")
    rec["readback"] = {**_sqlite_readback(cx), "vec_version": cx.execute("SELECT vec_version()").fetchone()[0]}
    rec["readback_command"] = "PRAGMA journal_mode; PRAGMA synchronous; SELECT vec_version()"
    vec = sqlite_vec.serialize_float32([0.5] * 8)
    rec.update(
        timed(a.n, lambda i: cx.execute("INSERT INTO v(rowid, emb) VALUES (?, ?)", (i + 100, vec)), a.idle, a.post)
    )
    rec["rows_after"] = cx.execute("SELECT count(*) FROM v").fetchone()[0]


def p_duckdb(a, rec):
    import os
    import duckdb

    con = duckdb.connect(os.path.join(a.data, "t.duckdb"))
    con.execute("CREATE TABLE t(id INTEGER, v VARCHAR)")
    rows = con.execute(
        "SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%checkpoint%' OR name ILIKE '%wal%' OR name ILIKE '%sync%' OR name ILIKE '%fsync%' OR name ILIKE '%durab%'"
    ).fetchall()
    rec["readback"] = {
        "duckdb_version": con.execute("SELECT version()").fetchone()[0],
        "settings_matching_wal_sync_checkpoint": {r[0]: r[1] for r in rows},
    }
    rec["readback_command"] = (
        "SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%wal%' OR '%sync%' OR '%checkpoint%'"
    )
    rec.update(timed(a.n, lambda i: con.execute("INSERT INTO t VALUES (?, ?)", [i, "x" * 50]), a.idle, a.post))
    rec["rows_after"] = con.execute("SELECT count(*) FROM t").fetchone()[0]


def p_ladybug(a, rec):
    import os
    import ladybug as lb

    db = lb.Database(os.path.join(a.data, "lbdb"))
    conn = lb.Connection(db)
    conn.execute("CREATE NODE TABLE P(id INT64, v STRING, PRIMARY KEY(id))")
    rb = {"ladybug_version": getattr(lb, "__version__", "?")}
    for q in (
        "CALL db_version() RETURN *",
        "CALL current_setting('checkpoint_threshold') RETURN *",
        "CALL current_setting('auto_checkpoint') RETURN *",
    ):
        try:
            r = conn.execute(q)
            rb[q] = [list(x) for x in r.get_all()] if hasattr(r, "get_all") else str(r)
        except Exception as e:
            rb[q] = f"error: {e.__class__.__name__}: {str(e)[:120]}"
    rec["readback"] = rb
    rec["readback_command"] = "CALL db_version(); CALL current_setting('checkpoint_threshold')"
    rec.update(
        timed(
            a.n, lambda i: conn.execute("CREATE (:P {id: $id, v: $v})", {"id": i + 100, "v": "x" * 50}), a.idle, a.post
        )
    )
    rec["rows_after"] = list(conn.execute("MATCH (p:P) RETURN count(*)").get_all()[0])[0]


def p_chroma(a, rec):
    import os
    import sqlite3
    import chromadb

    c = chromadb.PersistentClient(path=a.data)
    col = c.create_collection("tbl", embedding_function=None)
    rec["readback"] = {"chromadb_version": chromadb.__version__}
    rec["readback_command"] = "chromadb.__version__; PRAGMA journal_mode on chroma.sqlite3 (a second connection)"
    rec.update(timed(a.n, lambda i: col.add(ids=[f"id{i}"], embeddings=[[0.1, 0.2, 0.3, 0.4]]), a.idle, a.post))
    rec["rows_after"] = col.count()
    try:
        s = sqlite3.connect(os.path.join(a.data, "chroma.sqlite3"))
        rec["readback"]["chroma_sqlite_journal_mode"] = s.execute("PRAGMA journal_mode").fetchone()[0]
        s.close()
    except Exception as e:
        rec["readback"]["chroma_sqlite_journal_mode"] = f"error: {e!r}"[:120]


def p_lancedb(a, rec):
    import lancedb

    db = lancedb.connect(a.data)
    tbl = db.create_table("t", data=[{"id": 0, "vector": [0.1, 0.2, 0.3, 0.4]}])
    rec["readback"] = {"lancedb_version": lancedb.__version__}
    rec["readback_command"] = "lancedb.__version__ (no durability setting is readable)"
    rec.update(timed(a.n, lambda i: tbl.add([{"id": i + 100, "vector": [0.1, 0.2, 0.3, 0.4]}]), a.idle, a.post))
    rec["rows_after"] = tbl.count_rows()


def p_surrealdb_embedded(a, rec):
    import os
    from surrealdb import Surreal

    db = Surreal("surrealkv://" + os.path.join(a.data, "skv"))
    db.use("t", "t")
    rec["readback"] = {"SURREAL_SYNC_DATA_env": os.environ.get("SURREAL_SYNC_DATA", "<unset>")}
    rec["readback_command"] = (
        "environment of the process (the core reads SURREAL_SYNC_DATA when the datastore opens); no SurrealQL read-back"
    )
    rec.update(timed(a.n, lambda i: db.query("CREATE r SET i = $i, v = $v", {"i": i, "v": "x" * 50}), a.idle, a.post))
    rec["rows_after"] = db.query("SELECT count() FROM r GROUP ALL")


def _pick(st, needle):
    """Entries of an ArcadeDB `settings` value (a dict, or a list of entries) that mention needle, as plain JSON."""
    if isinstance(st, dict):
        return {k: v for k, v in st.items() if needle in str(k)}
    return [
        json.loads(json.dumps(list(e) if isinstance(e, (list, tuple)) else e, default=str))
        for e in list(st or [])
        if needle in str(e)
    ]


def p_arcadedb_jvm(a, rec):
    import os
    import arcadedb_embedded as arc  # the module of the pinned 26.8.1 wheel

    flush = {"txWalFlush_1": "1", "txWalFlush_2": "2", "txWalFlush_0": "0"}[a.variant]
    db = arc.create_database(
        os.path.join(a.data, "d"), jvm_kwargs={"heap_size": "1g", "jvm_args": f"-Darcadedb.txWalFlush={flush}"}
    )
    db.command("sql", "CREATE DOCUMENT TYPE T")
    rb = {"version": getattr(arc, "__version__", "?")}
    try:
        res = db.query("sql", "SELECT settings FROM schema:database").to_list()
        st = res[0].get("settings") if hasattr(res[0], "get") else res[0].to_dict().get("settings")
        rb["settings_txWalFlush"] = _pick(st, "txWalFlush")
    except Exception as e:
        rb["settings_txWalFlush"] = f"error: {e!r}"[:160]
    rec["readback"] = rb
    rec["readback_command"] = "SELECT settings FROM schema:database (the txWalFlush entry)"

    def one(i):
        db.begin()
        db.command("sql", "INSERT INTO T SET i = :i, v = :v", {"i": i, "v": "x" * 50})
        db.commit()

    rec.update(timed(a.n, one, a.idle, a.post))
    rec["rows_after"] = str(db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0])
    db.close()


# ---------------------------------------------------------------- served engines over HTTP
def p_arangodb(a, rec):
    base = f"http://127.0.0.1:{a.port}/_db/_system"
    wait_for(lambda: http("GET", f"http://127.0.0.1:{a.port}/_api/version"), "arangodb")
    wfs = a.variant == "strict"
    http("POST", base + "/_api/collection", {"name": "c", "waitForSync": wfs})
    rec["readback"] = {
        "version": http("GET", f"http://127.0.0.1:{a.port}/_api/version")["version"],
        "collection_waitForSync": http("GET", base + "/_api/collection/c/properties")["waitForSync"],
    }
    try:
        opts = http("GET", f"http://127.0.0.1:{a.port}/_admin/options")
        rec["readback"]["rocksdb_options"] = {
            k: v for k, v in opts.items() if k.startswith("rocksdb.") and ("sync" in k or "wal" in k)
        }
    except Exception as e:
        rec["readback"]["rocksdb_options"] = f"error: {e!r}"[:100]
    rec["readback_command"] = "GET /_api/collection/c/properties (waitForSync); GET /_admin/options"
    rec.update(timed(a.n, lambda i: http("POST", base + "/_api/document/c", {"v": "x" * 50, "i": i}), a.idle, a.post))
    rec["rows_after"] = http("GET", base + "/_api/collection/c/count")["count"]


def p_cratedb(a, rec):
    url = f"http://127.0.0.1:{a.port}/_sql"
    wait_for(lambda: http("POST", url, {"stmt": "SELECT 1"}), "cratedb")
    dur = "ASYNC" if a.variant == "async" else "REQUEST"
    http(
        "POST",
        url,
        {
            "stmt": f"CREATE TABLE t(id INT, v TEXT) CLUSTERED INTO 1 SHARDS WITH (number_of_replicas=0, \"translog.durability\"='{dur}', \"translog.sync_interval\"='5s')"
        },
    )
    r1 = http("POST", url, {"stmt": "SELECT settings['translog'] FROM information_schema.tables WHERE table_name='t'"})
    r2 = http("POST", url, {"stmt": "SELECT version['number'] FROM sys.nodes"})
    rec["readback"] = {"table_translog_settings": r1["rows"], "version": r2["rows"]}
    rec["readback_command"] = "SELECT settings['translog'] FROM information_schema.tables WHERE table_name = 't'"
    rec.update(
        timed(
            a.n,
            lambda i: http("POST", url, {"stmt": "INSERT INTO t(id, v) VALUES (?, ?)", "args": [i, "x" * 50]}),
            a.idle,
            a.post,
        )
    )
    http("POST", url, {"stmt": "REFRESH TABLE t"})
    rec["rows_after"] = http("POST", url, {"stmt": "SELECT count(*) FROM t"})["rows"]


def p_elasticsearch(a, rec):
    base = f"http://127.0.0.1:{a.port}"
    wait_for(lambda: http("GET", base + "/_cluster/health?wait_for_status=yellow&timeout=5s"), "elasticsearch")
    dur = "async" if a.variant == "async" else "request"
    http(
        "PUT",
        base + "/i",
        {
            "settings": {
                "index": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0,
                    "translog": {"durability": dur, "sync_interval": "5s"},
                }
            }
        },
    )
    s = http("GET", base + "/i/_settings?include_defaults=true&flat_settings=true")["i"]
    flat = {**s.get("defaults", {}), **s.get("settings", {})}
    rec["readback"] = {
        "version": http("GET", base + "/")["version"]["number"],
        "translog": {k: v for k, v in flat.items() if "translog" in k and ("durability" in k or "sync" in k)},
    }
    rec["readback_command"] = "GET /i/_settings?include_defaults=true&flat_settings=true (keys index.translog.*)"
    rec.update(timed(a.n, lambda i: http("PUT", base + f"/i/_doc/{i + 100}", {"v": "x" * 50, "i": i}), a.idle, a.post))
    http("POST", base + "/i/_refresh")
    rec["rows_after"] = http("GET", base + "/i/_count")["count"]


def p_neo4j(a, rec):
    url = f"http://127.0.0.1:{a.port}/db/neo4j/query/v2"
    hdr = {"Accept": "application/json"}

    def q(stmt, params=None):
        return http("POST", url, {"statement": stmt, "parameters": params or {}}, hdr)

    wait_for(lambda: q("RETURN 1"), "neo4j")
    rb = {}
    for key, stmt in (
        ("components", "CALL dbms.components() YIELD name, versions RETURN name, versions"),
        (
            "settings",
            "SHOW SETTINGS YIELD name, value WHERE name CONTAINS 'tx_log' OR name CONTAINS 'checkpoint' OR name CONTAINS 'sync' OR name CONTAINS 'flush' OR name CONTAINS 'fsync' RETURN name, value",
        ),
    ):
        try:
            rb[key] = q(stmt)["data"]["values"]
        except Exception as e:
            rb[key] = f"error: {e!r}"[:160]
    rec["readback"] = rb
    rec["readback_command"] = (
        "SHOW SETTINGS YIELD name, value WHERE name CONTAINS 'tx_log' OR 'checkpoint' OR 'sync' OR 'flush'"
    )
    rec.update(timed(a.n, lambda i: q("CREATE (:P {id: $id, v: $v})", {"id": i, "v": "x" * 50}), a.idle, a.post))
    rec["rows_after"] = q("MATCH (p:P) RETURN count(p)")["data"]["values"]


def p_memgraph(a, rec):
    from neo4j import GraphDatabase

    drv = wait_for(lambda: _mg_driver(GraphDatabase, a.port), "memgraph")
    with drv.session() as s:
        rows = s.run("SHOW CONFIG").values()
        rec["readback"] = {
            r[0]: r[2]
            for r in rows
            if any(k in r[0] for k in ("wal", "snapshot", "flush", "sync", "durab", "storage_mode", "recover"))
        }
        rec["readback_command"] = "SHOW CONFIG (keys with wal, snapshot, flush, sync)"
        rec.update(
            timed(a.n, lambda i: s.run("CREATE (:P {id: $id, v: $v})", id=i, v="x" * 50).consume(), a.idle, a.post)
        )
        rec["rows_after"] = s.run("MATCH (p:P) RETURN count(p)").single()[0]
    drv.close()


def _mg_driver(GraphDatabase, port):
    d = GraphDatabase.driver(f"bolt://127.0.0.1:{port}", auth=None)
    d.verify_connectivity()
    return d


def p_qdrant(a, rec):
    base = f"http://127.0.0.1:{a.port}"
    wait_for(lambda: http("GET", base + "/collections"), "qdrant")
    http("PUT", base + "/collections/c", {"vectors": {"size": 4, "distance": "Cosine"}})
    info = http("GET", base + "/collections/c")["result"]
    rec["readback"] = {
        "version": http("GET", base + "/")["version"],
        "wal_config": info["config"]["wal_config"],
        "flush_interval_sec": info["config"]["optimizer_config"].get("flush_interval_sec"),
    }
    rec["readback_command"] = "GET /collections/c (config.wal_config, config.optimizer_config.flush_interval_sec)"

    def pts(i):
        return {"points": [{"id": i + 100, "vector": [0.1, 0.2, 0.3, 0.4]}]}

    rec.update(timed(a.n, lambda i: http("PUT", base + "/collections/c/points?wait=true", pts(i)), a.idle, a.post))
    rec["rows_after"] = http("POST", base + "/collections/c/points/count", {"exact": True})["result"]["count"]


def p_surrealdb_server(a, rec):
    import base64

    base = f"http://127.0.0.1:{a.port}"
    hdr = {
        "Accept": "application/json",
        "Content-Type": "text/plain",
        "Surreal-NS": "t",
        "Surreal-DB": "t",
        "Authorization": "Basic " + base64.b64encode(b"root:root").decode(),
    }

    def q(sql, ns=True):
        h = hdr if ns else {k: v for k, v in hdr.items() if k not in ("Surreal-NS", "Surreal-DB")}
        res = http("POST", base + "/sql", sql.encode(), h)
        bad = [r for r in res if r.get("status") != "OK"]
        if bad:
            raise RuntimeError(f"surreal statement failed: {bad[0]}")
        return res

    wait_for(lambda: http("GET", base + "/health"), "surrealdb")
    q("DEFINE NAMESPACE IF NOT EXISTS t; USE NS t; DEFINE DATABASE IF NOT EXISTS t;", ns=False)
    rec["readback"] = {"version": http("GET", base + "/version")}
    try:
        rec["readback"]["startup_log_sync_lines"] = [
            ln.split("Z ", 1)[-1] for ln in open(a.server_out, errors="replace").read().splitlines() if "ync mode" in ln
        ][:4] or ["no 'Sync mode' line in the startup log"]
    except OSError:
        pass
    rec["readback_command"] = "the server's startup log line `Sync mode: ...`; GET /version"
    rec.update(
        timed(
            a.n,
            lambda i: q(f"CREATE r SET i = {i}, v = 'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'"),
            a.idle,
            a.post,
        )
    )
    rec["rows_after"] = q("SELECT count() FROM r GROUP ALL")[0]["result"]


def p_questdb(a, rec):
    import urllib.parse

    base = f"http://127.0.0.1:{a.port}"

    def q(sql):
        return http("GET", base + "/exec?query=" + urllib.parse.quote(sql))

    wait_for(lambda: q("SELECT 1"), "questdb")
    q("CREATE TABLE t(ts TIMESTAMP, host SYMBOL, v DOUBLE) TIMESTAMP(ts) PARTITION BY DAY WAL")
    rb = {}
    for key, sql in (
        (
            "commit_mode",
            "SELECT * FROM (SHOW PARAMETERS) WHERE property_path LIKE 'cairo.commit%' OR property_path LIKE '%wal.sync%' OR property_path LIKE '%sync%'",
        ),
        ("version", "SELECT build()"),
    ):
        try:
            rb[key] = q(sql).get("dataset")
        except Exception as e:
            rb[key] = f"error: {e!r}"[:160]
    rec["readback"] = rb
    rec["readback_command"] = "SELECT * FROM (SHOW PARAMETERS) WHERE property_path LIKE 'cairo.commit%'"
    rec.update(timed(a.n, lambda i: q(f"INSERT INTO t VALUES (now(), 'h{i % 10}', {i}.0)"), a.idle, a.post))
    cnt = None
    for _ in range(40):
        cnt = q("SELECT count() FROM t").get("dataset")
        if cnt and cnt[0][0] >= a.n + 20:
            break
        time.sleep(1)
    rec["rows_after"] = cnt


def p_arcadedb_server(a, rec):
    import base64

    base = f"http://127.0.0.1:{a.port}"
    auth = {"Authorization": "Basic " + base64.b64encode(b"root:playwithdata").decode()}
    wait_for(lambda: http("GET", base + "/api/v1/ready", None, auth), "arcadedb")
    http("POST", base + "/api/v1/server", {"command": "create database d"}, auth)

    def cmd(sql):
        return http("POST", base + "/api/v1/command/d", {"language": "sql", "command": sql}, auth)

    cmd("CREATE DOCUMENT TYPE T")
    rb = {"txWalFlush_requested_in_JAVA_OPTS": a.variant}
    try:
        rb["server_info"] = http("GET", base + "/api/v1/server?mode=basic", None, auth)
    except Exception as e:
        rb["server_info"] = f"error: {e!r}"[:100]
    for sql in ("SELECT version() AS v", "SELECT settings FROM schema:database"):
        try:
            res = cmd(sql)["result"]
            if "settings" in sql:
                st = res[0].get("settings", {}) if res else {}
                res = _pick(st, "txWalFlush")
            rb[sql] = res
        except Exception as e:
            rb[sql] = f"error: {e!r}"[:100]
    rec["readback"] = rb
    rec["readback_command"] = "SELECT settings FROM schema:database (the txWalFlush entry); SELECT version()"
    rec.update(
        timed(
            a.n,
            lambda i: cmd(f"INSERT INTO T SET i = {i}, v = 'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'"),
            a.idle,
            a.post,
        )
    )
    rec["rows_after"] = cmd("SELECT count(*) AS c FROM T")["result"]


def _resp(args):
    out = b"*%d\r\n" % len(args)
    for x in args:
        b = x if isinstance(x, bytes) else str(x).encode()
        out += b"$%d\r\n%s\r\n" % (len(b), b)
    return out


def p_redis(a, rec):
    import socket

    s = wait_for(lambda: socket.create_connection(("127.0.0.1", a.port), timeout=10), "redis")
    f = s.makefile("rb")

    def call(*args):
        s.sendall(_resp(args))
        line = f.readline()
        if line[:1] == b"$":
            n = int(line[1:])
            return f.read(n + 2)[:-2].decode()
        if line[:1] == b"*":
            n = int(line[1:])
            out = []
            for _ in range(n):
                h = f.readline()
                m = int(h[1:])
                out.append(f.read(m + 2)[:-2].decode())
            return out
        return line.strip().decode()

    rec["readback"] = {
        k: call("CONFIG", "GET", k)
        for k in ("appendonly", "appendfsync", "save", "no-appendfsync-on-rewrite", "aof-use-rdb-preamble")
    }
    info = call("INFO", "persistence")
    rec["readback"]["info_persistence"] = {
        ln.split(":")[0]: ln.split(":")[1]
        for ln in info.splitlines()
        if ln.startswith(("aof_enabled", "rdb_last_save_time", "aof_last_write_status"))
    }
    rec["readback"]["redis_version"] = [
        ln for ln in call("INFO", "server").splitlines() if ln.startswith("redis_version")
    ]
    rec["readback_command"] = "CONFIG GET appendonly appendfsync save; INFO persistence"
    rec.update(timed(a.n, lambda i: call("SET", f"k{i}", "x" * 50), a.idle, a.post))
    rec["rows_after"] = call("DBSIZE")


def p_mongodb(a, rec):
    from pymongo import MongoClient
    from pymongo.write_concern import WriteConcern

    c = wait_for(lambda: _mongo(MongoClient, a.port), "mongod")
    adm = c.admin
    try:
        adm.command("replSetInitiate", {"_id": "rs0", "members": [{"_id": 0, "host": f"127.0.0.1:{a.port}"}]})
    except Exception as e:
        rec["initiate"] = repr(e)[:120]
    wait_for(
        lambda: adm.command("hello")["isWritablePrimary"] or (_ for _ in ()).throw(RuntimeError("not primary")),
        "primary",
    )
    wc = {"j_false": WriteConcern(w=1, j=False), "j_true": WriteConcern(w=1, j=True), "default_rwc": None}[a.variant]
    coll = c.t.get_collection("t", write_concern=wc) if wc else c.t.t
    coll.insert_one({"_id": -999})

    def ss():
        return adm.command("serverStatus")["wiredTiger"]["log"]

    before = ss()
    rb = {
        "explicit_write_concern": None if wc is None else wc.document,
        "getDefaultRWConcern": {
            k: v
            for k, v in adm.command("getDefaultRWConcern").items()
            if k in ("defaultWriteConcern", "defaultReadConcern")
        },
        "writeConcernMajorityJournalDefault": adm.command("replSetGetConfig")["config"].get(
            "writeConcernMajorityJournalDefault"
        ),
        "version": adm.command("buildInfo")["version"],
    }
    rec["readback_command"] = (
        "db.adminCommand({getDefaultRWConcern:1}); rs.conf().writeConcernMajorityJournalDefault; the write concern of the collection handle; serverStatus().wiredTiger.log"
    )
    rec.update(timed(a.n, lambda i: coll.insert_one({"_id": i, "v": "x" * 50}), a.idle, a.post))
    after = ss()
    rb["wiredTiger_log_sync_operations_delta"] = after.get("log sync operations", 0) - before.get(
        "log sync operations", 0
    )
    rb["wiredTiger_log_flush_operations_delta"] = after.get("log flush operations", 0) - before.get(
        "log flush operations", 0
    )
    rec["readback"] = rb
    rec["rows_after"] = c.t.t.count_documents({})


def _mongo(MongoClient, port):
    c = MongoClient(f"mongodb://127.0.0.1:{port}/?directConnection=true", serverSelectionTimeoutMS=3000)
    c.admin.command("ping")
    return c


PROBES = {
    "postgresql": p_postgresql,
    "timescaledb": p_timescaledb,
    "sqlite": p_sqlite,
    "sqlite_vec": p_sqlite_vec,
    "duckdb": p_duckdb,
    "ladybug": p_ladybug,
    "chroma": p_chroma,
    "lancedb": p_lancedb,
    "surrealdb_embedded": p_surrealdb_embedded,
    "arangodb": p_arangodb,
    "cratedb": p_cratedb,
    "elasticsearch": p_elasticsearch,
    "neo4j": p_neo4j,
    "memgraph": p_memgraph,
    "qdrant": p_qdrant,
    "surrealdb_server": p_surrealdb_server,
    "questdb": p_questdb,
    "arcadedb_server": p_arcadedb_server,
    "arcadedb-jvm": p_arcadedb_jvm,
    "redis": p_redis,
    "mongodb": p_mongodb,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("engine")
    ap.add_argument("variant")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--idle", type=float, default=3.0)
    ap.add_argument("--post", type=float, default=2.0)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--data", default="")
    ap.add_argument("--server-out", default="")
    a = ap.parse_args()
    rec = {"engine": a.engine, "variant": a.variant}
    PROBES[a.engine](a, rec)
    with open(a.out, "w") as fh:
        json.dump(rec, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
