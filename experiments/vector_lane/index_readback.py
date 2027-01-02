"""The distance an engine's vector index was built with, read back from the engine (humemai/mmdbbench#800).

The adapters ask for a metric in their `CREATE INDEX` (or the engine's own call) and the query names a distance. A smoke or a run that only asks proves
nothing about what the engine stored: an index created with the wrong or the default distance answers every query without an error. `read(engine)`
returns the metric of the open engine's index as its own catalog or config reports it, normalised to `l2`, `cosine` or `ip`; the cell compares it with
the metric of the dataset before the first query and writes it on the row (`index_metric_readback`). A mismatch, or an arm with no reader, is an error.
"""

import re

NORMAL = {
    "l2": "l2",
    "euclid": "l2",
    "euclidean": "l2",
    "l2_distance": "l2",
    "cosine": "cosine",
    "cos": "cosine",
    "cosine_distance": "cosine",
    "ip": "ip",
    "dot": "ip",
    "dotproduct": "ip",
    "dot_product": "ip",
    "innerproduct": "ip",
    "inner_product": "ip",
}


def _seen(x):
    """What a reader looked at, cut to 200 characters, for the error of a reader that found nothing."""
    return repr(x)[:200]


def _norm(token):
    key = str(token).strip().strip("'\"").lower()
    key = key.rsplit(".", 1)[-1]  # an enum printed as `Distance.COSINE`
    if key not in NORMAL:
        raise RuntimeError(f"the engine reports the distance {token!r}, which this reader does not know")
    return NORMAL[key]


def _arcade_rows(rows, name):
    """The row of the vector index by name. `indexType` is a Python string on the native wheel and a Java enum object on the JVM wheel, so the
    row is told apart by its metadata, which both give as a dict with `similarity` only for a vector index."""
    for r in rows:
        meta = r.get("metadata") or {}
        if r.get("name") == name and "similarity" in meta:
            return _norm(meta["similarity"])
    raise RuntimeError(
        f"no vector index {name} in the catalog of the database; saw {_seen([r.get('name') for r in rows])}"
    )


def arcade_embedded(e):
    rows = [x.to_dict() for x in e.db.query("sql", "SELECT FROM schema:indexes")]
    return _arcade_rows(rows, "Article[embedding]")


def arcade_server(e):
    return _arcade_rows(e._sql("SELECT FROM schema:indexes", query=True), "Article[embedding]")


VEC1_MODEL = {
    1: "l2",
    2: "cosine",
}  # the last uint32 (big endian) of the `v_model` row; read on the two settings the lane builds


def sqlite_vec1(e):
    blob = bytes(e.cx.execute("SELECT val FROM v_model WHERE id = 1").fetchone()[0])
    code = int.from_bytes(blob[-4:], "big")
    if code not in VEC1_MODEL:
        raise RuntimeError(f"vec1 model row ends in {code}, a distance this reader does not know")
    return VEC1_MODEL[code]


def humemdb(e):
    rows = e.cx.execute("SELECT DISTINCT similarity FROM humemdb_objects WHERE kind = 'VECTOR'").fetchall()
    if len(rows) != 1:
        raise RuntimeError(f"expected one similarity in humemdb_objects, found {rows}")
    return _norm(rows[0][0])


def surrealdb(e):
    info = e.q(f"INFO FOR TABLE {e.TABLE}")
    text = " ".join(str(v) for v in (info.get("indexes") or {}).values()) if isinstance(info, dict) else str(info)
    m = re.search(r"DIST\s+(\w+)", text)
    if not m:
        raise RuntimeError(f"no HNSW DIST in the index definition of {e.TABLE}: {_seen(text)}")
    return _norm(m.group(1))


def pgvector(e):
    with e.cx.cursor() as c:
        c.execute("SELECT indexdef FROM pg_indexes WHERE tablename = 't' AND indexdef ILIKE '%USING hnsw%'")
        rows = c.fetchall()
    if len(rows) != 1:
        raise RuntimeError(f"expected one HNSW index on t, found {len(rows)}: {_seen(rows)}")
    m = re.search(r"vector_(\w+?)_ops", rows[0][0])
    if not m:
        raise RuntimeError(f"no operator class in {_seen(rows[0][0])}")
    return _norm({"l2": "l2", "cosine": "cosine", "ip": "ip"}[m.group(1)])


def qdrant(e):
    v = e.cl.get_collection(e.COLLECTION).config.params.vectors
    return _norm(getattr(v, "distance", None) or v)


def arangodb(e):
    idx = [i for i in e.db.collection(e.COLLECTION).indexes() if i.get("type") == "vector"]
    if len(idx) != 1:
        raise RuntimeError(f"expected one vector index in {e.COLLECTION}, found {len(idx)}: {_seen(idx)}")
    return _norm((idx[0].get("params") or {})["metric"])


READERS = {
    "arcadedb_native": arcade_embedded,
    "arcadedb_jvm": arcade_embedded,
    "arcadedb_server": arcade_server,
    "arcadedb_server_native": arcade_server,
    "sqlite_vec1": sqlite_vec1,
    "humemdb": humemdb,
    "humemdb_server": humemdb,
    "surrealdb": surrealdb,
    "surrealdb_server": surrealdb,
    "pgvector": pgvector,
    "qdrant": qdrant,
    "arangodb": arangodb,
}


def read(engine):
    """The metric of the open engine's vector index, from the engine."""
    own = getattr(
        engine, "read_index_metric", None
    )  # an engine class outside the registry (the test doubles) reads its own
    if own is not None:
        return own()
    try:
        reader = READERS[engine.arm]
    except KeyError:
        raise RuntimeError(f"{engine.arm}: no reader of the index distance (index_readback.READERS)") from None
    return reader(engine)


def check(engine, metric):
    """Read the distance back and refuse a query on an index built with another. Returns the metric read."""
    got = read(engine)
    if got != metric:
        raise RuntimeError(f"{engine.arm}: the index was built with {got}, the dataset asks for {metric}")
    return got
