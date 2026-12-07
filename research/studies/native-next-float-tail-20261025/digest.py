#!/usr/bin/env python3
"""sha256 of DECODED rows (floats as the 8 bytes of the double, so -0.0 and the float32 widening are compared bit for bit) for queries whose rows
span the first reply and the later batches. Same data as probe.py (seed 7, 100k documents, 32-float vectors) plus 4 extra documents (empty, missing,
3-float and 8-float special vectors). BACKEND=native (NAT=<extracted wheel dir>, optional ARCADEDB_NATIVE_LIB) or BACKEND=jvm (JVMDIR=<extracted JVM wheel dir>).
usage: digest.py OUT.json DBDIR"""
import hashlib, json, os, random, shutil, struct, sys
out, dbdir = sys.argv[1], sys.argv[2]
if os.environ["BACKEND"] == "native":
    os.environ["ARCADEDB_BACKEND"] = "native"; sys.path.insert(0, os.environ["NAT"]); import arcadedb_native as a
else:
    sys.path.insert(0, os.environ["JVMDIR"]); import arcadedb_embedded as a
if os.path.exists(dbdir): shutil.rmtree(dbdir)
rng = random.Random(7); ND, DIM = 100_000, 32
CATS = [f"category-{i}" for i in range(20)]
rows = [{"id": i, "grp": i % 10, "val": rng.random() * 1000, "cat": CATS[i % 20], "txt": "t" + "x" * rng.randint(5, 29),
         "vec": [rng.random() for _ in range(DIM)]} for i in range(ND)]
f32 = lambda x: struct.unpack("f", struct.pack("f", x))[0]
rows += [{"id": ND, "grp": 0, "val": 0.0, "cat": "e", "txt": "e", "vec": []},
         {"id": ND + 1, "grp": 0, "val": 0.0, "cat": "n", "txt": "n"},
         {"id": ND + 2, "grp": 0, "val": 0.0, "cat": "s", "txt": "s", "vec": [f32(0.1), f32(-2.5), f32(1e-45)]},
         {"id": ND + 3, "grp": 0, "val": 0.0, "cat": "x", "txt": "x", "vec": [f32(x) for x in (float("inf"), float("-inf"), -0.0, 0.0, 1e-45, 3.4028235e38, 0.1, -123456.789)]}]
db = a.create_database(dbdir)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
for s in range(0, len(rows), 10_000):
    db.insert_many("D", rows[s:s + 10_000])
def norm(v):
    if v is None: return "N"
    if isinstance(v, float): return "nan" if v != v else struct.pack("<d", v).hex()
    if isinstance(v, (list, tuple)) or (hasattr(v, "__iter__") and not isinstance(v, (str, bytes, dict))):
        return "[" + ",".join(norm(float(x)) for x in v) + "]"
    return repr(v)
res = {}
for name, q in (("rows10k", "SELECT id, grp, val, cat, txt, vec FROM D WHERE id < 10000 ORDER BY id"),
                ("rows100k", "SELECT id, grp, val, cat, txt, vec FROM D ORDER BY id"),
                ("tail_rows", "SELECT id, vec FROM D WHERE id >= 99990 ORDER BY id")):
    got = db.query("sql", q).to_list(); h = hashlib.sha256()
    for r in got:
        h.update("|".join(f"{k}={norm(r.get(k))}" for k in sorted(r.keys())).encode()); h.update(b"\n")
    res[name] = {"rows": len(got), "sha256": h.hexdigest()[:20]}
json.dump(res, open(out, "w"), indent=1); db.close()
