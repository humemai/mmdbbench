"""Native vs JVM behaviour probe for arcadedb-python (eight suspected differences, P3 to P10).

Usage: python -I probe.py <workdir>

Prints `PROBE backend <name>` first, then one line `PROBE <id> <json>` per scenario. Every scenario runs in its own
child process (a fresh database, and a fresh JVM on the JVM build), so a crash, a hang or a segfault in one scenario
shows up as a `crash` or `timeout` outcome and the others still run. It uses only the public API that tests/ use.
The workdir must be a folder on disk (not /tmp, not /dev/shm); the caller passes one under ~/build-scratch.
"""

import datetime
import json
import os
import shutil
import subprocess  # nosec B404 - runs this same file as a child
import sys

SCENARIO_TIMEOUT_S = 900
MSG_LEN = 120


def exc_info(e):
    return {"exc": type(e).__name__, "msg": " ".join(str(e).split())[:MSG_LEN]}


def count(db, type_name):
    return list(db.query("sql", f"SELECT count(*) AS c FROM {type_name}"))[0].get("c")


def try_count(db, type_name):
    try:
        return count(db, type_name)
    except Exception as e:  # noqa: BLE001
        return exc_info(e)


# ----------------------------------------------------------------------------------------------- scenarios


def p3(db):
    """PRODUCT quantization readiness guard: per bucket (JVM) or whole type (native)?"""
    out = {}
    db.command("sql", "CREATE VERTEX TYPE T BUCKETS 4")
    db.command("sql", "CREATE PROPERTY T.id INTEGER")
    db.command("sql", "CREATE PROPERTY T.v ARRAY_OF_FLOATS")
    index = db.create_vector_index(
        "T",
        "v",
        dimensions=8,
        quantization="PRODUCT",
        pq_subspaces=4,
        pq_clusters=16,
        build_graph_now=False,
    )
    with db.transaction():
        for i in range(20):
            vec = [((i * 7 + j * 3) % 17) / 17.0 + i * 0.01 for j in range(8)]
            db.command("sql", "INSERT INTO T SET id = ?, v = ?", i, vec)
    out["total"] = try_count(db, "T")
    out["buckets"] = [try_count(db, f"bucket:T_{b}") for b in range(4)]
    try:
        index.build_graph_now()
        out["build"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["build"] = exc_info(e)
    try:
        hits = index.find_nearest_approximate([0.1] * 8, k=3)
        out["search"] = len(hits)
    except Exception as e:  # noqa: BLE001
        out["search"] = exc_info(e)
    return out


def p4(db):
    """graph_batch() default commit size: 5,000 buffered edges, the last one to a RID that does not exist."""
    out = {}
    db.command("sql", "CREATE VERTEX TYPE A")
    db.command("sql", "CREATE VERTEX TYPE B")
    db.command("sql", "CREATE EDGE TYPE E")
    with db.graph_batch() as setup:
        ra = setup.create_vertices("A", [{"id": i} for i in range(3000)])
        rb = setup.create_vertices("B", [{"id": i} for i in range(3000)])
    out["vertices"] = [try_count(db, "A"), try_count(db, "B")]
    src = [ra[i % 3000] for i in range(5000)]
    dst = [rb[(i * 7 + 1) % 3000] for i in range(5000)]
    bucket, pos = str(rb[-1]).lstrip("#").split(":")
    dst[-1] = f"#{bucket}:{int(pos) + 1_000_000}"
    out["bad_rid"] = dst[-1]
    batch = db.graph_batch()
    stage = "new_edges"
    try:
        batch.new_edges(src, "E", dst)
        stage = "flush"
        batch.flush()
        out["outcome"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["outcome"] = dict(exc_info(e), stage=stage)
    out["edges_after_flush"] = try_count(db, "E")
    try:
        batch.close()
        out["close"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["close"] = exc_info(e)
    out["edges_after_close"] = try_count(db, "E")
    return out


def p5(db):
    """insert_many default commit_every: a generator that raises at row 5,000."""
    db.command("sql", "CREATE DOCUMENT TYPE D")

    def rows():
        for i in range(10_000):
            if i == 5000:
                raise ValueError("generator failed at row 5000")
            yield {"k": i}

    out = {}
    try:
        out["returned"] = db.insert_many("D", rows())
    except Exception as e:  # noqa: BLE001
        out["outcome"] = exc_info(e)
    out["active_tx"] = db.is_transaction_active()
    out["committed"] = try_count(db, "D")
    return out


def p6(db):
    """schema.drop_index of an index that does not exist, force=True."""
    try:
        db.schema.drop_index("Nope", force=True)
        return {"outcome": "ok"}
    except Exception as e:  # noqa: BLE001
        return {"outcome": exc_info(e)}


def p7(db):
    """save() of a record object whose stored record changed after it was read."""
    out = {}
    db.command("sql", "CREATE DOCUMENT TYPE D")
    with db.transaction():
        doc = db.new_document("D")
        doc.set("a", 1)
        doc.set("b", 1)
        doc.save()
        rid = str(doc.get_identity())
    rec = db.lookup_by_rid(rid)  # read into a Python object
    mutable = rec.modify()
    with db.transaction():  # the stored record changes after the read
        db.command("sql", f"UPDATE {rid} SET b = 2")
    stage = "set"
    try:
        mutable.set("a", 10)
        stage = "save"
        with db.transaction():
            mutable.save()
            stage = "commit"
        out["outcome"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["outcome"] = dict(exc_info(e), stage=stage)
    try:
        row = list(db.query("sql", "SELECT a, b FROM D"))[0]
        out["stored"] = {"a": row.get("a"), "b": row.get("b")}
    except Exception as e:  # noqa: BLE001
        out["stored"] = exc_info(e)
    return out


def p8(db):
    """insert_many into an EDGE type with a datetime value (plus a plain-row control)."""
    out = {}
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE EDGE TYPE E")
    try:
        out["plain"] = {
            "returned": db.insert_many("E", [{"k": 1}]),
        }
    except Exception as e:  # noqa: BLE001
        out["plain"] = exc_info(e)
    out["count_after_plain"] = try_count(db, "E")
    rows = [{"k": 2, "when": datetime.datetime(2026, 7, 25, 12, 0, 0)}]
    try:
        out["datetime"] = {"returned": db.insert_many("E", rows)}
    except Exception as e:  # noqa: BLE001
        out["datetime"] = exc_info(e)
    out["count_after_datetime"] = try_count(db, "E")
    out["active_tx"] = db.is_transaction_active()
    return out


def p9(db):
    """create_index(unique=True, index_type=FULL_TEXT): read back uniqueness, then insert a duplicate."""
    import arcadedb

    out = {}
    db.command("sql", "CREATE DOCUMENT TYPE T")
    db.command("sql", "CREATE PROPERTY T.p STRING")
    try:
        db.schema.create_index(
            "T", ["p"], unique=True, index_type=arcadedb.IndexType.FULL_TEXT
        )
        out["create"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["create"] = exc_info(e)
    try:
        rows = db.query(
            "sql", "SELECT name, type, unique FROM schema:indexes WHERE typeName = 'T'"
        ).to_list()
        out["indexes"] = sorted(
            (
                {"type": r.get("type"), "unique": r.get("unique")}
                for r in rows
            ),
            key=json.dumps,
        )
    except Exception as e:  # noqa: BLE001
        out["indexes"] = exc_info(e)
    for n in (1, 2):
        try:
            with db.transaction():
                db.command("sql", "INSERT INTO T SET p = 'same'")
            out[f"insert{n}"] = "ok"
        except Exception as e:  # noqa: BLE001
            out[f"insert{n}"] = exc_info(e)
    out["count"] = try_count(db, "T")
    return out


def p10(db):
    """Delete a vertex that has edges through the record API: edge count and the other vertex's edges."""
    out = {}
    db.command("sql", "CREATE VERTEX TYPE Node")
    db.command("sql", "CREATE EDGE TYPE Links")
    with db.transaction():
        a = db.new_vertex("Node").set("name", "A").save()
        b = db.new_vertex("Node").set("name", "B").save()
        a.new_edge("Links", b).save()
        a_rid = str(a.get_identity())
        b_rid = str(b.get_identity())
    out["edges_before"] = try_count(db, "Links")
    try:
        with db.transaction():
            db.lookup_by_rid(a_rid).delete()
        out["delete"] = "ok"
    except Exception as e:  # noqa: BLE001
        out["delete"] = exc_info(e)
    out["edges_after"] = try_count(db, "Links")
    out["nodes_after"] = try_count(db, "Node")
    try:
        other = db.lookup_by_rid(b_rid)
        out["b_in_edges"] = len(other.get_in_edges("Links"))
        out["b_both_edges"] = len(other.get_both_edges("Links"))
    except Exception as e:  # noqa: BLE001
        out["b_edges_api"] = exc_info(e)
    try:
        row = list(
            db.query(
                "sql",
                f"SELECT inE('Links').size() AS i, outE('Links').size() AS o FROM {b_rid}",
            )
        )[0]
        out["b_sql"] = {"in": row.get("i"), "out": row.get("o")}
    except Exception as e:  # noqa: BLE001
        out["b_sql"] = exc_info(e)
    return out


SCENARIOS = {
    "P3": p3,
    "P4": p4,
    "P5": p5,
    "P6": p6,
    "P7": p7,
    "P8": p8,
    "P9": p9,
    "P10": p10,
}


# ----------------------------------------------------------------------------------------------- harness


def run_one(sid, workdir):
    """Child: one scenario in a fresh database; the result goes to <workdir>/<sid>.result before shutdown."""
    import arcadedb

    result = None
    db = None
    try:
        folder = os.path.join(workdir, sid.lower())
        os.makedirs(folder)
        db = arcadedb.create_database(os.path.join(folder, "db"))
        result = SCENARIOS[sid](db)
    except Exception as e:  # noqa: BLE001
        result = {"fatal": exc_info(e)}
    finally:
        try:
            if db is not None and db.is_open():
                db.close()
        except Exception as e:  # noqa: BLE001
            if isinstance(result, dict):
                result["close_failed"] = exc_info(e)
    tmp = os.path.join(workdir, f"{sid}.result.tmp")
    with open(tmp, "w") as f:
        json.dump(result, f, sort_keys=True, default=str)
    os.replace(tmp, os.path.join(workdir, f"{sid}.result"))
    return 0


def run_child(sid, workdir):
    log = os.path.join(workdir, f"{sid}.log")
    cmd = [sys.executable, "-I", os.path.abspath(__file__), "--one", sid, workdir]
    status = None
    with open(log, "w") as lf:
        try:
            rc = subprocess.run(  # nosec B603 - fixed argv, this file
                cmd, stdout=lf, stderr=subprocess.STDOUT, timeout=SCENARIO_TIMEOUT_S
            ).returncode
        except subprocess.TimeoutExpired:
            rc = None
            status = {"timeout_s": SCENARIO_TIMEOUT_S}
    path = os.path.join(workdir, f"{sid}.result")
    if os.path.isfile(path):
        with open(path) as f:
            result = json.load(f)
        if rc not in (0, None):
            result = dict(result, exit_code_after_result=rc)
        return result
    if status is None:
        status = {"crash": {"exit_code": rc}}
    return status


def main(argv):
    if len(argv) == 4 and argv[1] == "--one":
        return run_one(argv[2], argv[3])
    if len(argv) != 2:
        print("usage: probe.py <workdir>", file=sys.stderr)
        return 2
    workdir = os.path.realpath(argv[1])
    if workdir == "/tmp" or workdir.startswith(("/tmp/", "/dev/shm")):
        print("workdir must be on disk, not /tmp or /dev/shm", file=sys.stderr)
        return 2
    import arcadedb

    print(f"PROBE backend {json.dumps(arcadedb.__backend__)}", flush=True)
    for sid in SCENARIOS:
        shutil.rmtree(os.path.join(workdir, sid.lower()), ignore_errors=True)
        for suffix in (".result", ".log"):
            try:
                os.remove(os.path.join(workdir, sid + suffix))
            except FileNotFoundError:
                pass
        os.makedirs(workdir, exist_ok=True)
        result = run_child(sid, workdir)
        print(f"PROBE {sid} {json.dumps(result, sort_keys=True, default=str)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
