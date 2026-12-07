#!/usr/bin/env python3
"""REMOVE WHEN: the json-list-untagged-ab-laptop-20261104 study is finished. kinds_probe.py ARM (A|B): the output differential. Prints `DIFF <json>`: the canonical to_json_list rows of untagged shapes (strings, ints, floats, bools, None, lists, maps), a tagged row (DATE, DATETIME, DECIMAL), a 300-row result whose first reply is untagged and a later one tagged (and the reverse),
a 1000-row vector result (float-tail replies), the json_native call counts, and the link cases (a LINK property, a list of links, a map value, an integer-key map): rows and whether json.dumps accepts them. diff_check.py: everything is identical on A and B except the link cases (A returns RID objects json.dumps refuses, B the text) and an integer-key map (the probe's JSON round trip stringifies keys, so diff_check only checks B)."""
import datetime as dt, decimal, hashlib, json, os, shutil, sys
import numpy as np
import arcadedb as a
import arcadedb._native.database as dbmod
ARM = sys.argv[1]; root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"kinds_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path); out = {}; real = dbmod.json_native; walks = [0]
def counting(v): walks[0] += 1; return real(v)
dbmod.json_native = counting
def ddl(*s):
    for x in s: db.command("sql", x).close()
def run(key, q, lang="sql"):
    walks[0] = 0; rows = db.query(lang, q).to_json_list()
    try: json.dumps(rows); dumps = True
    except TypeError: dumps = False
    out[key] = {"rows": json.loads(json.dumps(rows, default=repr, sort_keys=True)), "walks": walks[0], "dumps": dumps}
ddl("CREATE DOCUMENT TYPE U", "CREATE PROPERTY U.i INTEGER", "CREATE PROPERTY U.s STRING", "CREATE PROPERTY U.f DOUBLE", "CREATE PROPERTY U.b BOOLEAN", "CREATE PROPERTY U.l LIST", "CREATE PROPERTY U.m MAP",
    "CREATE DOCUMENT TYPE Tg", "CREATE PROPERTY Tg.id INTEGER", "CREATE PROPERTY Tg.d DATE", "CREATE PROPERTY Tg.dt DATETIME", "CREATE PROPERTY Tg.x DECIMAL",
    "CREATE DOCUMENT TYPE Mx", "CREATE PROPERTY Mx.id INTEGER", "CREATE PROPERTY Mx.d DATE", "CREATE DOCUMENT TYPE My", "CREATE PROPERTY My.id INTEGER", "CREATE PROPERTY My.d DATE",
    "CREATE DOCUMENT TYPE Vc", "CREATE PROPERTY Vc.id INTEGER", "CREATE PROPERTY Vc.v ARRAY_OF_FLOATS", "CREATE DOCUMENT TYPE Ik", "CREATE PROPERTY Ik.m MAP")
db.insert_many("U", [{"i": k, "s": f"s{k}" + "é", "f": k / 8, "b": k % 2 == 0, "l": [1, "x", None, 2.5], "m": {"k": [1, {"z": None}]}} for k in range(5)], commit_every=1000)
db.insert_many("Tg", [{"id": 1, "d": dt.date(2026, 1, 2), "dt": dt.datetime(2026, 1, 2, 3, 4, 5, 678000), "x": decimal.Decimal("1.50")}], commit_every=1000)
db.insert_many("Mx", [{"id": k, **({"d": dt.date(2026, 1, 2)} if k >= 270 else {})} for k in range(300)], commit_every=1000)
db.insert_many("My", [{"id": k, **({"d": dt.date(2026, 1, 2)} if k < 10 else {})} for k in range(300)], commit_every=1000)
rng = np.random.default_rng(3)
db.insert_many("Vc", [{"id": k, "v": [float(np.float32(x)) for x in rng.standard_normal(16)]} for k in range(1000)], commit_every=1000)
db.insert_many("Ik", [{"m": {1: "a", 2: "b"}}], commit_every=1000)
ddl("CREATE VERTEX TYPE P", "CREATE PROPERTY P.friend LINK", "CREATE PROPERTY P.friends LIST OF LINK")
with db.transaction():
    db.command("sql", "CREATE VERTEX P SET n = 'a'").close(); db.command("sql", "CREATE VERTEX P SET n = 'b'").close()
    db.command("sql", "UPDATE P SET friend = (SELECT FROM P WHERE n = 'a'), friends = (SELECT FROM P) WHERE n = 'b'").close()
for key, q in (("untagged", "SELECT i, s, f, b, l, m FROM U ORDER BY i"), ("tagged", "SELECT id, d, dt, x FROM Tg"), ("untagged_then_tagged", "SELECT id, d FROM Mx ORDER BY id"), ("tagged_then_untagged", "SELECT id, d FROM My ORDER BY id"),
               ("vectors", "SELECT id, v FROM Vc ORDER BY id"), ("link_column", "SELECT @rid AS r FROM P ORDER BY n"), ("link_props", "SELECT friend, friends FROM P WHERE n = 'b'"), ("link_in_map", "SELECT {'k': @rid} AS m FROM P WHERE n = 'b'"), ("int_key_map", "SELECT m FROM Ik")):
    run(key, q)
out["vectors"]["rows"] = hashlib.sha256(json.dumps(out["vectors"]["rows"], sort_keys=True).encode()).hexdigest()   # 1000 rows: compare by hash
print("DIFF " + json.dumps({"arm": ARM, "kinds": out}, sort_keys=True), flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0)
