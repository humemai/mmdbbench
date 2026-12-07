"""Records around and beyond the page size (64 KB): inserts, reads, grows, shrinks, deletes, rollbacks and a reopen on a type whose STRING values run from empty to 1 MB, behind a UNIQUE_HASH id index
and with a sorted index on a short prefix column; every read compared with DuckDB (length, both ends, whole-value equality with a bound parameter)."""
import sys, os, random, string
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_oltp import sq

SIZES = [0, 1, 10, 100, 1000, 10_000, 30_000, 65_000, 65_500, 65_535, 65_536, 65_537, 70_000, 131_072, 200_000, 1_000_000]


def mk(rnd, n):
    if n == 0:
        return ""
    base = "".join(rnd.choice(string.ascii_letters + string.digits) for _ in range(min(n, 97)))
    return (base * (n // len(base) + 1))[:n]


def scenario(nrec, nupd, seed, tag):
    rnd = random.Random(seed)
    ops = [{"op": "fresh"}]
    for t in ("CREATE DOCUMENT TYPE R BUCKETS 2", "CREATE PROPERTY R.id LONG", "CREATE PROPERTY R.s STRING", "CREATE PROPERTY R.p STRING", "CREATE INDEX ON R (id) UNIQUE_HASH", "CREATE INDEX ON R (p) NOTUNIQUE"):
        ops.append({"op": "sql", "id": "ddl:" + t[:30], "text": t, "cmd": True})
    ops.append({"op": "twin", "text": "CREATE TABLE r (id BIGINT, s VARCHAR, p VARCHAR)"})
    state = {}

    def reads(prefix, ids):
        r = []
        for i in ids:
            v = state.get(i)
            r.append(sq(f"{prefix}.r{i}", "SELECT id, s.length() AS l, s.left(20) AS a, s.right(20) AS b, p FROM R WHERE id = :i", f"SELECT id, length(s) AS l, left(s, 20) AS a, right(s, 20) AS b, p FROM r WHERE id = {i}", rec=True, params={"i": i}))
            if v is not None and len(v[0]) <= 140_000:
                r.append(sq(f"{prefix}.eq{i}", "SELECT count(*) AS n FROM R WHERE id = :i AND s = :v", f"SELECT count(*) AS n FROM r WHERE id = {i} AND s = '{v[0]}'", rec=True, params={"i": i, "v": v[0]}))
        return r

    def full(prefix):
        return [sq(f"{prefix}.sum", "SELECT count(*) AS n, sum(s.length()) AS tl, min(s.length()) AS mn, max(s.length()) AS mx FROM R", "SELECT count(*) AS n, sum(length(s)) AS tl, min(length(s)) AS mn, max(length(s)) AS mx FROM r", rec=True),
                sq(f"{prefix}.bylen", "SELECT s.length() AS l, count(*) AS n FROM R GROUP BY l ORDER BY l", "SELECT length(s) AS l, count(*) AS n FROM r GROUP BY l ORDER BY l", rec=True, ordered=True),
                sq(f"{prefix}.byp", "SELECT p, count(*) AS n FROM R GROUP BY p ORDER BY p", "SELECT p, count(*) AS n FROM r GROUP BY p ORDER BY p", rec=True, ordered=True)]

    ids = list(range(nrec))
    for i in ids:
        n = rnd.choice(SIZES)
        s = mk(rnd, n)
        p = f"p{i % 7}"
        state[i] = (s, p)
        ops.append({"op": "begin", "twin": "BEGIN"})
        ops.append(sq(f"ins{i}", "INSERT INTO R SET id = :i, s = :s, p = :p", f"INSERT INTO r VALUES ({i}, '{s}', '{p}')", params={"i": i, "s": s, "p": p}))
        ops.append({"op": "commit", "twin": "COMMIT"})
    ops += reads("A", ids)
    ops += full("A.full")
    for u in range(nupd):
        i = rnd.choice(ids)
        if i not in state:
            continue
        r = rnd.random()
        ops.append({"op": "begin", "twin": "BEGIN"})
        if r < 0.5:
            n = rnd.choice(SIZES)
            s = mk(rnd, n)
            ops.append(sq(f"upd{u}", "UPDATE R SET s = :s WHERE id = :i", f"UPDATE r SET s = '{s}' WHERE id = {i}", params={"i": i, "s": s}))
            commit = rnd.random() > 0.3
            ops.append({"op": "commit", "twin": "COMMIT"} if commit else {"op": "rollback", "twin": "ROLLBACK"})
            if commit:
                state[i] = (s, state[i][1])
        elif r < 0.75:
            ops.append(sq(f"del{u}", "DELETE FROM R WHERE id = :i", f"DELETE FROM r WHERE id = {i}", params={"i": i}))
            commit = rnd.random() > 0.3
            ops.append({"op": "commit", "twin": "COMMIT"} if commit else {"op": "rollback", "twin": "ROLLBACK"})
            if commit:
                del state[i]
        else:
            n = rnd.choice(SIZES)
            s = mk(rnd, n)
            ops.append(sq(f"upd2{u}", "UPDATE R SET s = :s, p = 'moved' WHERE id = :i", f"UPDATE r SET s = '{s}', p = 'moved' WHERE id = {i}", params={"i": i, "s": s}))
            ops.append({"op": "commit", "twin": "COMMIT"})
            state[i] = (s, "moved")
        ops += reads(f"U{u}", [i])
    ops += reads("B", list(state)[:60])
    ops += full("B.full")
    ops.append({"op": "reopen"})
    ops += reads("C", list(state)[:80])
    ops += full("C.full")
    ops.append({"op": "serve"})
    ops += reads("D.served", list(state)[:20])
    ops += full("D.full")
    ops.append({"op": "unserve"})
    return ops


def run(nrec, nupd, seed, builds, jdks):
    import duckdb
    tag = f"bigrec-{nrec}-u{nupd}-s{seed}"
    ops = scenario(nrec, nupd, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag, heap="1g")
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} ops {len(ops)}")
            duck = duckdb.connect()
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4].split(","), sys.argv[5].split(","))
