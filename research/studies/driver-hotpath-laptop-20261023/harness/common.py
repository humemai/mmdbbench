"""Shared constants and data generation for the protocol audit (round 3). ASCII only."""
import numpy as np

HOST = "127.0.0.1"
HTTP_PORT, PG_PORT, BOLT_PORT, GRPC_PORT = 2680, 5532, 7787, 50151
USER, PASSWORD, DB = "root", "dbbenchpass", "bench"

N_PERSONS = 20_000
N_EDGES = 100_000
N_CRUD = 100_000
N_VECS = 20_000
DIM = 96
GRPSZ = 100            # rows per grp (the 100-row read)
M, EF_CONSTRUCTION, EF_SEARCH, TOPK = 32, 100, 100, 10   # the dense lane's values (l3d_dense.py)
N_QUERIES = 200         # distinct query vectors cycled
BULK_ROWS = 10_000
INSERT_BASE = 1_000_000  # ids at or above this are the audit's own writes; removed after every block
BULK_BASE = 2_000_000

def persons():
    rng = np.random.default_rng(11)
    ages = rng.integers(18, 80, N_PERSONS)
    for i in range(N_PERSONS):
        yield i, "n%d" % i, int(ages[i]), "city_%d" % (i % 100), i // GRPSZ

def edges():
    rng = np.random.default_rng(12)
    seen = set()
    while len(seen) < N_EDGES:
        a = int(rng.integers(0, N_PERSONS)); b = int(rng.integers(0, N_PERSONS))
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            yield a, b, 2000 + (a + b) % 27

def crud_rows():
    for i in range(N_CRUD):
        yield {"ckey": i, "pkey": i % 1000, "qty": 1, "price": 9.99, "grp": i // GRPSZ}

def vectors():
    rng = np.random.default_rng(13)
    return rng.standard_normal((N_VECS, DIM)).astype(np.float32)

def queries():
    rng = np.random.default_rng(14)
    return rng.standard_normal((N_QUERIES, DIM)).astype(np.float32)

def bulk_doc_rows(base, n=BULK_ROWS):
    return [{"id": base + i, "name": "b%d" % (base + i), "val": (base + i) * 0.5, "tag": "t%d" % (i % 10)} for i in range(n)]

# time series (the l4_tsbs native arm's type and statements, small)
TS_T0 = 1_700_000_000          # seconds
TS_HOSTS, TS_POINTS = 10, 8640  # 86,400 points, one every 10 s per host
TS_INGEST = 10_000
TS_LAST_SQL = "SELECT ts, uu FROM Point WHERE host = 'host_0' ORDER BY ts DESC LIMIT 1"
TS_RANGE_SQL = ("SELECT ts.timeBucket('1m', ts) AS m, max(uu) AS v FROM Point WHERE host = 'host_0' AND ts >= %d AND ts < %d GROUP BY m ORDER BY m"
                % (TS_T0 * 1000, (TS_T0 + 3600) * 1000))
TS_DDL = "CREATE TIMESERIES TYPE %s TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 1"

def ts_lines(typ="Point"):
    for h in range(TS_HOSTS):
        for k in range(TS_POINTS):
            yield "%s,host=host_%d uu=%s,us=%s,ui=%s %d" % (typ, h, float((k * 7 + h) % 100), float((k * 3 + h) % 100), float((k * 11 + h) % 100), TS_T0 + k * 10)

def ts_ingest_points():
    return [("host_%d" % (i % 10), 1_800_000_000 + i, float(i % 100), float(i % 97), float(i % 89)) for i in range(TS_INGEST)]
