# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# q3_buildmode.py: probe (iii) of FINDINGS-2.md. CORRECTNESS ONLY, no timing: does an index built after the load with METADATA {"buildMode": "SORTED"} answer exactly as the default build?
# Four types (UNIQUE/NOTUNIQUE x default/SORTED) get the same 20,000 shuffled rows, then the index; checked: index count = scan count, 400 point lookups, 20 range counts,
# a duplicate insert on UNIQUE is refused, a populated type with duplicate keys refuses a UNIQUE index in both modes (and leaves no index), CHECK DATABASE, and all again after close/reopen.
import sys, random
import arcadedb_embedded as adb
from qcommon import *
N = 20_000
rng = random.Random(7); ids = list(range(N)); rng.shuffle(ids)
rows_u = [{"id": i, "v": (i * 7919) % N} for i in ids]                      # unique ids
rows_n = [{"id": i % 2000, "v": i} for i in ids]                            # 10 rows per id (NOTUNIQUE)
def exp_range(rows, a, b): return sum(1 for r in rows if a <= r["id"] < b)
def verify(db, label, out):
    ok = True
    for t, rows, uniq in (("TU", rows_u, True), ("TUS", rows_u, True), ("TN", rows_n, False), ("TNS", rows_n, False)):
        n_idx = db.query("sql", f"SELECT count(*) AS c FROM {t} WHERE id >= 0").first().get("c"); n_scan = db.query("sql", f"SELECT count(*) AS c FROM {t} WHERE v + 0 >= 0").first().get("c")
        bad = int(n_idx != N or n_scan != N)
        for k in rng.sample(range(2000 if not uniq else N), 400):
            got = sorted(r.get("v") for r in db.query("sql", f"SELECT v FROM {t} WHERE id = ?", k).to_list())
            want = sorted(r["v"] for r in rows if r["id"] == k) if not uniq else [(k * 7919) % N]
            bad += int(got != want)
        for a in rng.sample(range(0, 1900), 20):
            bad += int(db.query("sql", f"SELECT count(*) AS c FROM {t} WHERE id >= ? AND id < ?", a, a + 97).first().get("c") != exp_range(rows, a, a + 97))
        c_ok, c_txt = check(db); idx_names = sorted(str(i.getName()) for i in db.schema.get_indexes() if str(i.getName()).startswith(t + "["))
        out.append(f"{label}\t{t}\tindex_count={n_idx}\tscan_count={n_scan}\tmismatches={bad}\tindexes={idx_names}\tcheck={c_txt}"); ok &= (bad == 0 and c_ok)
    return ok
def main():
    p = fresh("q3"); os.makedirs(p); path = os.path.join(p, "db"); out = []
    db = adb.create_database(path)
    for t in ("TU", "TUS", "TN", "TNS", "TD"): db.command("sql", f"CREATE DOCUMENT TYPE {t}"); db.command("sql", f"CREATE PROPERTY {t}.id LONG")
    for t, rows in (("TU", rows_u), ("TUS", rows_u), ("TN", rows_n), ("TNS", rows_n)): db.insert_many(t, rows)
    db.command("sql", "CREATE INDEX ON TU (id) UNIQUE"); db.command("sql", 'CREATE INDEX ON TUS (id) UNIQUE METADATA {"buildMode": "SORTED"}')
    db.command("sql", "CREATE INDEX ON TN (id) NOTUNIQUE"); db.command("sql", 'CREATE INDEX ON TNS (id) NOTUNIQUE METADATA {"buildMode": "SORTED"}')
    ok = verify(db, "after-build", out)
    for t in ("TU", "TUS"):
        try:
            with db.transaction(): db.command("sql", f"INSERT INTO {t} SET id = 5, v = -1")
            out.append(f"dup-insert\t{t}\tACCEPTED (bad)"); ok = False
        except Exception as e: out.append(f"dup-insert\t{t}\trefused: {type(e).__name__}")
    db.insert_many("TD", [{"id": i % 5000} for i in range(10_000)])                  # every key twice
    for label, meta in (("default", ""), ("sorted", ' METADATA {"buildMode": "SORTED"}')):
        try:
            db.command("sql", f"CREATE INDEX ON TD (id) UNIQUE{meta}"); out.append(f"dup-data\t{label}\tINDEX CREATED (bad)"); ok = False; db.command("sql", "DROP INDEX `TD[id]`")
        except Exception as e:
            left = [str(i.getName()) for i in db.schema.get_indexes() if str(i.getName()).startswith("TD[")]; out.append(f"dup-data\t{label}\trefused: {type(e).__name__}; indexes left: {left}"); ok &= not left
    db.close(); db = adb.open_database(path); ok &= verify(db, "after-reopen", out); db.close()
    print("\n".join(out)); print("\nALL EQUAL" if ok else "\nDIFFERENCE FOUND"); shutil.rmtree(p, ignore_errors=True)
main()
