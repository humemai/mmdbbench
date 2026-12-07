# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Index maintenance and bound-parameter types: the same table behind UNIQUE_HASH, UNIQUE (LSM), NOTUNIQUE and no index, queried by point lookup with every parameter
type, after key updates, batch deletes, rollbacks, re-inserts and a reopen, against DuckDB."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_oltp import sq, keys_for

KINDS = [("K1", "UNIQUE_HASH"), ("K2", "UNIQUE"), ("K3", None), ("K4", "NOTUNIQUE"), ("K5", "NOTUNIQUE_HASH")]


def scenario(n, kmode, seed, tag):
    rnd = random.Random(seed)
    keys = keys_for(kmode, n, rnd)
    f = f"{W}/idx-{tag}.tsv"
    with open(f, "w") as fh:
        for i, k in enumerate(keys):
            fh.write(f"{k}\t{i}\t{rnd.choice('ABC')}\n")
    ops = [{"op": "fresh"}]
    for t, idx in KINDS:
        ops.append({"op": "sql", "id": f"ddl.{t}", "cmd": True, "text": f"CREATE DOCUMENT TYPE {t}"})
        ops.append({"op": "sql", "id": f"ddl.{t}.k", "cmd": True, "text": f"CREATE PROPERTY {t}.k LONG"})
        ops.append({"op": "sql", "id": f"ddl.{t}.v", "cmd": True, "text": f"CREATE PROPERTY {t}.v LONG"})
        ops.append({"op": "sql", "id": f"ddl.{t}.c", "cmd": True, "text": f"CREATE PROPERTY {t}.c STRING"})
        if idx:
            ops.append({"op": "sql", "id": f"ddl.{t}.idx", "cmd": True, "text": f"CREATE INDEX ON {t} (k) {idx}"})
        ops.append({"op": "twin", "text": f"CREATE TABLE {t.lower()} (k BIGINT, v BIGINT, c VARCHAR)"})
        ops.append({"op": "load", "type": t, "file": f, "cols": "LLS", "names": ["k", "v", "c"], "mode": "sync", "commit": 5000})
        ops.append({"op": "load_twin", "twin_table": t.lower(), "file": f, "names": ["k", "v", "c"], "twin_types": ["BIGINT", "BIGINT", "VARCHAR"]})
    absent = [k for k in (123456789, -(1 << 63) + 7, 2 ** 40 + 3) if k not in set(keys)]
    sample = rnd.sample(keys, min(n, 60)) + absent + [keys[0], keys[-1]]

    def lookups(ph):
        r = []
        for t, _ in KINDS:
            tl = t.lower()
            for k in sample:
                r.append(sq(f"{ph}.{t}.long[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": k}))
                r.append(sq(f"{ph}.{t}.lit[{k}]", f"SELECT k, v FROM {t} WHERE k = {k}", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True))
            for k in sample[:12]:
                if -(2 ** 31) <= k < 2 ** 31:
                    r.append(sq(f"{ph}.{t}.int[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": {"$int": k}}))
                    r.append(sq(f"{ph}.{t}.short[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": {"$short": k}}) if -(2 ** 15) <= k < 2 ** 15 else sq(f"{ph}.{t}.noop{k}", "SELECT 1 AS x", None))
                if abs(k) < 2 ** 52:
                    r.append(sq(f"{ph}.{t}.dbl[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": float(k)}))
                    r.append(sq(f"{ph}.{t}.dbllit[{k}]", f"SELECT k, v FROM {t} WHERE k = {k}.0", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True))
                r.append(sq(f"{ph}.{t}.dec[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": {"$dec": str(k)}}))
                r.append(sq(f"{ph}.{t}.str[{k}]", f"SELECT k, v FROM {t} WHERE k = :k", f"SELECT k, v FROM {tl} WHERE k = {k}", rec=True, params={"k": str(k)}))
            ins = ", ".join(str(k) for k in sample[:10])
            r.append(sq(f"{ph}.{t}.in", f"SELECT count(*) AS n, sum(v) AS s FROM {t} WHERE k IN [{ins}]", f"SELECT count(*) AS n, sum(v) AS s FROM {tl} WHERE k IN ({ins})", rec=True))
            r.append(sq(f"{ph}.{t}.inparam", f"SELECT count(*) AS n, sum(v) AS s FROM {t} WHERE k IN :ks", f"SELECT count(*) AS n, sum(v) AS s FROM {tl} WHERE k IN ({ins})", rec=True, params={"ks": sample[:10]}))
            r.append(sq(f"{ph}.{t}.range", f"SELECT count(*) AS n FROM {t} WHERE k >= {sample[0]} AND k < {sample[1]}", f"SELECT count(*) AS n FROM {tl} WHERE k >= {sample[0]} AND k < {sample[1]}", rec=True))
            r.append(sq(f"{ph}.{t}.all", f"SELECT k, v, c FROM {t}", f"SELECT k, v, c FROM {tl}", rec=True))
            r.append(sq(f"{ph}.{t}.sum", f"SELECT count(*) AS n, sum(k) AS sk, sum(v) AS sv FROM {t}", f"SELECT count(*) AS n, sum(k) AS sk, sum(v) AS sv FROM {tl}", rec=True))
        return r

    ops += lookups("0.fresh")
    # key updates, one transaction each, then batch updates and deletes
    for t, _ in KINDS:
        tl = t.lower()
        uniq = t in ("K1", "K2")
        for i, k in enumerate(sample[:20]):
            nk = k + 1 if (-(2 ** 62) < k < 2 ** 62) else 0
            if uniq and nk in set(keys):
                continue
            ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"1.{t}.updkey{i}", f"UPDATE {t} SET k = :n WHERE k = :k", f"UPDATE {tl} SET k = {nk} WHERE k = {k}", params={"n": nk, "k": k}), {"op": "commit", "twin": "COMMIT"}]
        ins = ", ".join(str(k) for k in sample[20:40])
        ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"1.{t}.delin", f"DELETE FROM {t} WHERE k IN [{ins}]", f"DELETE FROM {tl} WHERE k IN ({ins})"), {"op": "commit", "twin": "COMMIT"}]
        ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"1.{t}.updin", f"UPDATE {t} SET v = v + 1000000 WHERE k IN [{ins}] OR c = 'A'", f"UPDATE {tl} SET v = v + 1000000 WHERE k IN ({ins}) OR c = 'A'"), {"op": "commit", "twin": "COMMIT"}]
        for i, k in enumerate(sample[20:30]):
            ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"1.{t}.reins{i}", f"INSERT INTO {t} SET k = :k, v = 7, c = 'Z'", f"INSERT INTO {tl} VALUES ({k}, 7, 'Z')", params={"k": k}), {"op": "commit", "twin": "COMMIT"}]
        ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"2.{t}.rb_del", f"DELETE FROM {t} WHERE c = 'B'", f"DELETE FROM {tl} WHERE c = 'B'"),
                sq(f"2.{t}.rb_ins", f"INSERT INTO {t} SET k = 555555555, v = 1, c = 'Q'", f"INSERT INTO {tl} VALUES (555555555, 1, 'Q')"),
                sq(f"2.{t}.rb_in", f"SELECT count(*) AS n FROM {t} WHERE k = 555555555", f"SELECT count(*) AS n FROM {tl} WHERE k = 555555555", rec=True),
                {"op": "rollback", "twin": "ROLLBACK"}]
    ops += lookups("3.after_dml")
    ops.append({"op": "reopen"})
    ops += lookups("4.reopen")
    ops.append({"op": "serve"})
    ops += lookups("5.served")
    ops.append({"op": "unserve"})
    return ops


def run(n, kmode, seed, builds, jdks):
    import duckdb
    tag = f"idx-{kmode}-{n}-s{seed}"
    ops = scenario(n, kmode, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            for r in recs:
                if r.get("op") == "load" and r.get("failures"):
                    print("   LOAD FAILURES", r)
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4].split(","), sys.argv[5].split(","))
