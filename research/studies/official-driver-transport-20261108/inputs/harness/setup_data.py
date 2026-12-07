#!/usr/bin/env python3
"""Create the schema and load the data over HTTP (requests), as the lanes do. Run once per server container. ASCII only."""
import json, sys, time, requests
from common import *

rq = requests.Session(); rq.auth = (USER, PASSWORD)
base = "http://%s:%d/api/v1" % (HOST, HTTP_PORT)

def cmd(command, language="sql", params=None, endpoint="command"):
    body = {"language": language, "command": command}
    if params is not None: body["params"] = params
    r = rq.post("%s/%s/%s" % (base, endpoint, DB), json=body, timeout=3600)
    if r.status_code >= 400:
        raise RuntimeError("%s -> %s %s" % (command[:80], r.status_code, r.text[:300]))
    return r.json().get("result", [])

t0 = time.time()
for ddl in ["CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.name STRING",
            "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING", "CREATE PROPERTY Person.grp INTEGER",
            "CREATE INDEX ON Person (id) UNIQUE", "CREATE INDEX ON Person (grp) NOTUNIQUE",
            "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER",
            "CREATE DOCUMENT TYPE Crud", "CREATE PROPERTY Crud.ckey LONG", "CREATE PROPERTY Crud.pkey LONG",
            "CREATE PROPERTY Crud.qty INTEGER", "CREATE PROPERTY Crud.price DOUBLE", "CREATE PROPERTY Crud.grp INTEGER",
            "CREATE INDEX ON Crud (ckey) UNIQUE_HASH", "CREATE INDEX ON Crud (grp) NOTUNIQUE",
            "CREATE DOCUMENT TYPE BulkDoc", "CREATE PROPERTY BulkDoc.id LONG", "CREATE PROPERTY BulkDoc.name STRING",
            "CREATE PROPERTY BulkDoc.val DOUBLE", "CREATE PROPERTY BulkDoc.tag STRING",
            "CREATE VERTEX TYPE BulkPerson", "CREATE PROPERTY BulkPerson.id LONG", "CREATE PROPERTY BulkPerson.name STRING",
            "CREATE PROPERTY BulkPerson.age INTEGER", "CREATE PROPERTY BulkPerson.city STRING",
            "CREATE VERTEX TYPE Article", "CREATE PROPERTY Article.vid INTEGER", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS"]:
    cmd(ddl)

# graph: the lane's /batch JSONL, WAL on, edge count given
lines = []
for i, name, age, city, grp in persons():
    lines.append(json.dumps({"@type": "vertex", "@class": "Person", "@id": "p%d" % i, "id": i, "name": name, "age": age, "city": city, "grp": grp}))
ne = 0
for a, b, since in edges():
    lines.append(json.dumps({"@type": "edge", "@class": "KNOWS", "@from": "p%d" % a, "@to": "p%d" % b, "since": since})); ne += 1
r = rq.post("%s/batch/%s?wal=true&expectedEdgeCount=%d" % (base, DB, ne), data=("\n".join(lines) + "\n").encode(),
            headers={"Content-Type": "application/x-ndjson"}, timeout=3600)
r.raise_for_status(); print("graph batch:", r.json(), "%.1fs" % (time.time() - t0))

# documents: INSERT ... CONTENT :rows, 5,000 per request
rows = []
for row in crud_rows():
    rows.append(row)
    if len(rows) >= 5000:
        cmd("INSERT INTO Crud CONTENT :rows", params={"rows": rows}); rows = []
if rows: cmd("INSERT INTO Crud CONTENT :rows", params={"rows": rows})
print("crud:", cmd("SELECT count(*) AS n FROM Crud", endpoint="query"), "%.1fs" % (time.time() - t0))

# vectors
vecs = vectors(); rows = []
for vid in range(N_VECS):
    rows.append({"vid": vid, "embedding": vecs[vid].tolist()})
    if len(rows) >= 2000:
        cmd("INSERT INTO Article CONTENT :rows", params={"rows": rows}); rows = []
if rows: cmd("INSERT INTO Article CONTENT :rows", params={"rows": rows})
t1 = time.time()
cmd('CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { "dimensions": %d, "similarity": "EUCLIDEAN", "maxConnections": %d, '
    '"beamWidth": %d, "storeVectorsInGraph": false, "addHierarchy": true }' % (DIM, M, EF_CONSTRUCTION))
print("vector index built in %.1fs" % (time.time() - t1))
print("counts:", cmd("SELECT count(*) AS n FROM Person", endpoint="query"), cmd("SELECT count(*) AS n FROM KNOWS", endpoint="query"),
      cmd("SELECT count(*) AS n FROM Article", endpoint="query"), "total %.1fs" % (time.time() - t0))

# time series
for typ in ("Point", "PointIn"):
    try: cmd("DROP TYPE %s" % typ)
    except RuntimeError: pass
    cmd(TS_DDL % typ)
r = rq.post("%s/ts/%s/write?precision=s" % (base, DB), data="\n".join(ts_lines()).encode(), headers={"Content-Type": "text/plain"}, timeout=600)
r.raise_for_status()
print("timeseries:", cmd("SELECT count(*) AS n FROM Point", endpoint="query"))
