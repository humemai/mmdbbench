# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Model-based churn: random insert / delete / key-update / value-update transactions (with random rollbacks) on the same table behind UNIQUE_HASH, UNIQUE, NOTUNIQUE,
NOTUNIQUE_HASH and no index, no statement ever creating a transient duplicate on a unique index. After every transaction: the whole table against DuckDB and point lookups of
the keys just touched (index path) and of keys just removed."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_oltp import sq

KINDS = [("U1", "UNIQUE_HASH", True), ("U2", "UNIQUE", True), ("U3", None, True), ("N1", "NOTUNIQUE", False), ("N2", "NOTUNIQUE_HASH", False), ("N3", None, False)]


def scenario(nops_tx, seed, tag, keyspace=60):
    rnd = random.Random(seed)
    ops = [{"op": "fresh"}]
    for t, idx, uniq in KINDS:
        ops.append({"op": "sql", "id": f"ddl.{t}", "cmd": True, "text": f"CREATE DOCUMENT TYPE {t}"})
        ops.append({"op": "sql", "id": f"ddl.{t}.k", "cmd": True, "text": f"CREATE PROPERTY {t}.k LONG"})
        ops.append({"op": "sql", "id": f"ddl.{t}.v", "cmd": True, "text": f"CREATE PROPERTY {t}.v LONG"})
        if idx:
            ops.append({"op": "sql", "id": f"ddl.{t}.idx", "cmd": True, "text": f"CREATE INDEX ON {t} (k) {idx}"})
        ops.append({"op": "twin", "text": f"CREATE TABLE {t.lower()} (k BIGINT, v BIGINT)"})
    state = {t: [] for t, _, _ in KINDS}      # list of [k, v]
    n = 0
    for tx in range(nops_tx):
        for t, idx, uniq in KINDS:
            tl = t.lower()
            st = state[t]
            snap = [list(x) for x in st]
            ops.append({"op": "begin", "twin": "BEGIN"})
            touched = set()
            for j in range(rnd.randint(1, 6)):
                n += 1
                present = [x[0] for x in st]
                r = rnd.random()
                if r < 0.35 or not st:
                    k = rnd.randrange(keyspace)
                    if uniq and k in present:
                        continue
                    v = rnd.randrange(1000)
                    ops.append(sq(f"c{tx}.{t}.ins{j}", "INSERT INTO %s SET k = :k, v = :v" % t, f"INSERT INTO {tl} VALUES ({k}, {v})", params={"k": k, "v": v}))
                    st.append([k, v]); touched.add(k)
                elif r < 0.55:
                    k = rnd.choice(present)
                    ops.append(sq(f"c{tx}.{t}.del{j}", "DELETE FROM %s WHERE k = :k" % t, f"DELETE FROM {tl} WHERE k = {k}", params={"k": k}))
                    st[:] = [x for x in st if x[0] != k]; touched.add(k)
                elif r < 0.75:
                    k = rnd.choice(present)
                    nk = rnd.randrange(keyspace)
                    if uniq and (nk in present):
                        continue
                    ops.append(sq(f"c{tx}.{t}.updk{j}", "UPDATE %s SET k = :n WHERE k = :k" % t, f"UPDATE {tl} SET k = {nk} WHERE k = {k}", params={"n": nk, "k": k}))
                    for x in st:
                        if x[0] == k:
                            x[0] = nk
                    touched.add(k); touched.add(nk)
                else:
                    k = rnd.choice(present)
                    v = rnd.randrange(1000)
                    ops.append(sq(f"c{tx}.{t}.updv{j}", "UPDATE %s SET v = :v WHERE k = :k" % t, f"UPDATE {tl} SET v = {v} WHERE k = {k}", params={"v": v, "k": k}))
                    for x in st:
                        if x[0] == k:
                            x[1] = v
                    touched.add(k)
            # inside the transaction, before the outcome: the uncommitted state must be visible to its own reads
            ops.append(sq(f"c{tx}.{t}.in_tx_all", f"SELECT k, v FROM {t}", f"SELECT k, v FROM {tl}", rec=True))
            for k in sorted(touched)[:4]:
                ops.append(sq(f"c{tx}.{t}.in_tx_pt{k}", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": k}))
            if rnd.random() < 0.3:
                ops.append({"op": "rollback", "twin": "ROLLBACK"})
                st[:] = snap
            else:
                ops.append({"op": "commit", "id": f"c{tx}.{t}.commit", "twin": "COMMIT"})
            ops.append(sq(f"c{tx}.{t}.all", f"SELECT k, v FROM {t}", f"SELECT k, v FROM {tl}", rec=True))
            for k in sorted(touched)[:5]:
                ops.append(sq(f"c{tx}.{t}.pt{k}", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": k}))
            ops.append(sq(f"c{tx}.{t}.cnt", f"SELECT count(*) AS n, sum(k) AS sk FROM {t} WHERE k >= 10 AND k < 40", f"SELECT count(*) AS n, sum(k) AS sk FROM {tl} WHERE k >= 10 AND k < 40", rec=True))
    ops.append({"op": "reopen"})
    for t, idx, uniq in KINDS:
        tl = t.lower()
        ops.append(sq(f"z.{t}.all", f"SELECT k, v FROM {t}", f"SELECT k, v FROM {tl}", rec=True))
        for k in range(0, keyspace, 3):
            ops.append(sq(f"z.{t}.pt{k}", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": k}))
    return ops


def run(nops_tx, seed, builds, jdks):
    import duckdb
    tag = f"churn-{nops_tx}-s{seed}"
    ops = scenario(nops_tx, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} ops {len(ops)}")
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","))
