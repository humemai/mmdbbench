import json
from arcadedb_driver import ArcadeDBServer, basic_auth, ArcadeDBError
import httpx
srv = ArcadeDBServer(base_url="http://127.0.0.1:2580", auth=basic_auth("root", "dbbenchpass"))
db = srv.db("bench")
e = db.query(language="sql", command="SELECT ckey, pkey, qty FROM Crud WHERE ckey = :c", params={"c": 5})
print("sql named:", e)
e = db.query(language="sql", command="SELECT ckey, pkey, qty FROM Crud WHERE ckey = ?", params={"0": 5})
print("sql ?/0:", e)
e = db.query(language="sql", command="SELECT ckey, pkey, qty FROM Crud WHERE ckey = ?", params={"1": 5}) if False else None
e = db.query(language="cypher", command="MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age", params={"id": 5})
print("cy no limit:", e)
e = db.query(language="cypher", command="MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age", params={"id": 5}, limit=-1)
print("cy limit -1:", e)
for lim in (None, -1, 10):
    e = db.query(language="cypher", command="MATCH (p:Person) WHERE p.grp = $g RETURN p.id AS id", params={"g": 3}, limit=lim)
    print("cy100 limit", lim, e.returned, e.limit, e.truncated)
    e = db.query(language="sql", command="SELECT ckey FROM Crud WHERE grp = :g", params={"g": 3}, limit=lim)
    print("sql100 limit", lim, e.returned, e.limit, e.truncated)
# default cap on a big unlimited read
for lang, q in (("sql", "SELECT ckey FROM Crud"), ("cypher", "MATCH (p:Person) RETURN p.id AS id")):
    for lim in (None, -1):
        try:
            e = db.query(language=lang, command=q, limit=lim)
            print("big", lang, lim, e.returned, e.limit, e.truncated)
        except ArcadeDBError as x:
            print("big", lang, lim, "ERR", x.status, str(x)[:100])
e = db.command(language="sql", command="UPDATE Crud SET qty = :q WHERE ckey = :c", params={"q": 1, "c": 5})
print("update:", e)
e = db.command(language="cypher", command="MATCH (q:Person) WHERE q.id = $id SET q.age = $age", params={"id": 5, "age": db.query(language="cypher", command="MATCH (p:Person) WHERE p.id = 5 RETURN p.age AS a").result[0]["a"]})
print("cy update:", e)
# raw headers of the response
c = srv.raw.get_httpx_client()
r = c.post("/api/v1/query/bench", json={"language":"sql","command":"SELECT ckey FROM Crud WHERE grp = :g","params":{"g":3}})
print(r.request.headers); print(r.headers, r.http_version, len(r.content))
# vector
import numpy as np
q = np.random.default_rng(14).standard_normal(96).astype(np.float32).tolist()
e = db.query(language="sql", command="SELECT vid FROM (SELECT expand(vectorNeighbors(:idx, :q, :k, :ef))) ORDER BY distance", params={"idx":"Article[embedding]","q":q,"k":10,"ef":100})
print("vec:", e.result[:3], e.returned)
# pool
print(c._transport._pool.connections if hasattr(c._transport, "_pool") else None, c._transport._pool._max_connections, c._transport._pool._max_keepalive_connections, c._transport._pool._keepalive_expiry)
print("retries", getattr(c._transport._pool, "_retries", None))
