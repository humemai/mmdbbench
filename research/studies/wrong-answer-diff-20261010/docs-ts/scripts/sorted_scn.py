# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""PR #9299 (merged 2026-10-06 14:20Z, #9291): CREATE INDEX ... METADATA {"buildMode": "SORTED"} on a populated type. The same table, indexes built sorted and (control) default, answers
against DuckDB: nulls, duplicates, hot keys, NaN and -0.0, long and non-ASCII strings, composite keys, a UNIQUE index over a unique and over a duplicated column."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
import docs_scn
from docs_scn import q, queries, point_lookups, gen, LI_NAMES, LI_KINDS, LI_DUCK

SORTED = ' METADATA {"buildMode": "SORTED"}'


def scenario(n, seed, flavor, tag, mode):
    f = f"{W}/data-{tag}.tsv"
    gen(n, seed, flavor, f)
    md = SORTED if mode == "sorted" else ""
    ops = [{"op": "fresh"}, {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE DOCUMENT TYPE LineItem BUCKETS 3"}]
    for nm, k in zip(LI_NAMES, LI_KINDS):
        ops.append({"op": "sql", "id": "ddl." + nm, "cmd": True, "text": f"CREATE PROPERTY LineItem.{nm} " + {"S": "STRING", "L": "LONG", "D": "DOUBLE"}[k]})
    ops.append({"op": "load", "type": "LineItem", "file": f, "cols": LI_KINDS, "names": LI_NAMES, "mode": "async", "par": 3, "twin_table": "lineitem", "twin_types": LI_DUCK})
    keys = list(range(1, 6)) + [n // 8 + 1, 999999]
    for i, (cols, kind) in enumerate([("l_shipdate", "NOTUNIQUE"), ("l_orderkey", "NOTUNIQUE"), ("l_extendedprice", "NOTUNIQUE"), ("l_shipmode", "NOTUNIQUE"),
                                      ("l_partkey, l_returnflag", "NOTUNIQUE"), ("l_discount", "NOTUNIQUE")]):
        ops.append({"op": "sql", "id": f"ix{i}", "text": f"CREATE INDEX ON LineItem ({cols}) {kind}{md}", "cmd": True})
    ops.append({"op": "sql", "id": "ix.list", "text": "SELECT name, typeName, type, properties, unique FROM schema:indexes WHERE typeName = 'LineItem'", "cmd": False})
    P = "S"
    ops += queries(f"{P}.q", full=True)
    ops += point_lookups(f"{P}.ok", keys)
    extra = [
        ("by_price_eq", "SELECT count(*) AS n FROM LineItem WHERE l_extendedprice = 24386.67", None, False),
        ("by_price_range", "SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_extendedprice >= 20000.0 AND l_extendedprice < 30000.0", None, False),
        ("by_price_order", "SELECT l_extendedprice FROM LineItem ORDER BY l_extendedprice DESC LIMIT 30", "SELECT l_extendedprice FROM lineitem ORDER BY l_extendedprice DESC NULLS LAST LIMIT 30", True),
        ("by_mode_eq", "SELECT count(*) AS n, sum(l_extendedprice) AS s FROM LineItem WHERE l_shipmode = 'AIR'", None, False),
        ("by_mode_in", "SELECT count(*) AS n FROM LineItem WHERE l_shipmode IN ['AIR', 'RAIL', 'SHIP']", "SELECT count(*) AS n FROM lineitem WHERE l_shipmode IN ('AIR', 'RAIL', 'SHIP')", False),
        ("by_mode_range", "SELECT count(*) AS n FROM LineItem WHERE l_shipmode >= 'MAIL' AND l_shipmode < 'SHIP'", None, False),
        ("composite_eq", "SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_partkey = 7 AND l_returnflag = 'R'", None, False),
        ("composite_prefix", "SELECT count(*) AS n FROM LineItem WHERE l_partkey = 7", None, False),
        ("composite_range", "SELECT count(*) AS n FROM LineItem WHERE l_partkey >= 3 AND l_partkey < 9 AND l_returnflag = 'A'", None, False),
        ("disc_eq", "SELECT count(*) AS n FROM LineItem WHERE l_discount = 0.05", None, False),
        ("disc_between", "SELECT count(*) AS n FROM LineItem WHERE l_discount BETWEEN 0.02 AND 0.06", None, False),
        ("disc_null", "SELECT count(*) AS n FROM LineItem WHERE l_discount IS NULL", None, False),
        ("ship_null", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate IS NULL", None, False),
        ("okey_order", "SELECT l_orderkey, l_partkey, l_shipdate FROM LineItem ORDER BY l_orderkey, l_partkey, l_shipdate, l_quantity, l_extendedprice LIMIT 40", None, True),
        ("okey_range", "SELECT count(*) AS n, sum(l_quantity) AS s FROM LineItem WHERE l_orderkey > 100 AND l_orderkey <= 5000", None, False),
    ]
    for name, arc, duck, ordered in extra:
        ops.append(q(f"{P}.x.{name}", arc, duck or docs_scn.duckify(arc), ordered=ordered))
    # mutations through the freshly built indexes, then everything again, then a reopen
    ops.append(q("M1", "UPDATE LineItem SET l_shipdate = '1998-12-01', l_shipmode = 'FOB' WHERE l_partkey = 5", "UPDATE lineitem SET l_shipdate = '1998-12-01', l_shipmode = 'FOB' WHERE l_partkey = 5", rec=False, cmd=True))
    ops.append(q("M2", "DELETE FROM LineItem WHERE l_shipdate < '1993-03-01' OR l_shipmode = 'MAIL'", "DELETE FROM lineitem WHERE l_shipdate < '1993-03-01' OR l_shipmode = 'MAIL'", rec=False, cmd=True))
    ops.append(q("M3", "UPDATE LineItem SET l_extendedprice = l_extendedprice + 1.0 WHERE l_orderkey % 11 = 0", "UPDATE lineitem SET l_extendedprice = coalesce(l_extendedprice, 0) + 1.0 WHERE l_orderkey % 11 = 0", rec=False, cmd=True))
    ops += queries(f"{P}.after_dml", full=True)
    for name, arc, duck, ordered in extra:
        ops.append(q(f"{P}.after_dml.x.{name}", arc, duck or docs_scn.duckify(arc), ordered=ordered))
    ops.append({"op": "reopen"})
    ops += queries(f"{P}.reopen", full=True)
    for name, arc, duck, ordered in extra:
        ops.append(q(f"{P}.reopen.x.{name}", arc, duck or docs_scn.duckify(arc), ordered=ordered))
    # a UNIQUE index over a unique column and over a column with duplicates (must refuse, in both modes)
    f2 = f"{W}/data-{tag}-u.tsv"
    with open(f2, "w") as fh:
        for i in range(2000):
            fh.write(f"{i * 7 + 3}\t{i % 13}\n")
    ops.append({"op": "sql", "id": "u.ddl", "cmd": True, "text": "CREATE DOCUMENT TYPE U"})
    ops.append({"op": "sql", "id": "u.p1", "cmd": True, "text": "CREATE PROPERTY U.id LONG"})
    ops.append({"op": "sql", "id": "u.p2", "cmd": True, "text": "CREATE PROPERTY U.g LONG"})
    ops.append({"op": "twin", "text": "CREATE TABLE u (id BIGINT, g BIGINT)"})
    ops.append({"op": "load", "type": "U", "file": f2, "cols": "LL", "names": ["id", "g"], "mode": "sync", "commit": 5000})
    ops.append({"op": "load_twin", "twin_table": "u", "file": f2, "names": ["id", "g"], "twin_types": ["BIGINT", "BIGINT"]})
    ops.append({"op": "sql", "id": "u.uniq_ok", "text": f"CREATE INDEX ON U (id) UNIQUE{md}", "cmd": True})
    ops.append({"op": "sql", "id": "u.uniq_dup", "text": f"CREATE INDEX ON U (g) UNIQUE{md}", "cmd": True})
    ops.append({"op": "expect", "id": "u.uniq_dup.expect", "any_err": ["u.uniq_dup"], "what": "a UNIQUE index over a column with duplicates must be refused"})
    for k in (3, 10, 13997, 5, 14000):
        ops.append(q(f"u.pt{k}", "SELECT id, g FROM U WHERE id = :k", f"SELECT id, g FROM u WHERE id = {k}", rec=True, params={"k": k}))
    ops.append(q("u.g_scan", "SELECT g, count(*) AS n FROM U GROUP BY g ORDER BY g", "SELECT g, count(*) AS n FROM u GROUP BY g ORDER BY g", rec=True, ordered=True))
    ops.append(q("u.dup_insert", "INSERT INTO U SET id = 3, g = 99", None, rec=False, cmd=True))
    ops.append({"op": "expect", "id": "u.dup_insert.expect", "any_err": ["u.dup_insert"], "what": "inserting a duplicate id into the UNIQUE index must be refused"})
    ops.append(q("u.count_after", "SELECT count(*) AS n FROM U", "SELECT count(*) AS n FROM u", rec=True))
    # a case-insensitive collated index, built sorted or default: no oracle (the collation semantics are ArcadeDB's own), so the answers of the two builds are compared with each other
    words = ["abc", "Abc", "ABC", "abC", "b", "B", "ba", "BA", "\u00e9a", "\u00c9A", "x" * 200, "X" * 200, "", " ", "a b", "A B", "zz", "ZZ", "Zz"]
    rnd = random.Random(seed + 77)
    f3 = f"{W}/data-{tag}-ci.tsv"
    with open(f3, "w") as fh:
        for i in range(3000):
            fh.write(f"{i}\t{rnd.choice(words)}\t{i % 5}\n")
    ops.append({"op": "sql", "id": "ci.ddl", "cmd": True, "text": "CREATE DOCUMENT TYPE C BUCKETS 2"})
    ops.append({"op": "sql", "id": "ci.p0", "cmd": True, "text": "CREATE PROPERTY C.id LONG"})
    ops.append({"op": "sql", "id": "ci.p1", "cmd": True, "text": "CREATE PROPERTY C.p STRING"})
    ops.append({"op": "sql", "id": "ci.p2", "cmd": True, "text": "CREATE PROPERTY C.g LONG"})
    ops.append({"op": "load", "type": "C", "file": f3, "cols": "LSL", "names": ["id", "p", "g"], "mode": "async", "par": 3})
    ops.append({"op": "sql", "id": "ci.idx", "cmd": True, "text": f"CREATE INDEX ON C (p COLLATE ci) NOTUNIQUE{md}"})
    ops.append({"op": "sql", "id": "ci.idx2", "cmd": True, "text": f"CREATE INDEX ON C (g, p COLLATE ci) NOTUNIQUE{md}"})
    for w in words[:12] + ["abc ", "zzz", "\u00e9A"]:
        ops.append({"op": "sql", "id": f"ci.eq[{w[:12]}]", "text": "SELECT count(*) AS n, min(id) AS lo, max(id) AS hi FROM C WHERE p = :v", "params": {"v": w}})
        ops.append({"op": "sql", "id": f"ci.ge[{w[:12]}]", "text": "SELECT count(*) AS n FROM C WHERE p >= :v", "params": {"v": w}})
        ops.append({"op": "sql", "id": f"ci.lt[{w[:12]}]", "text": "SELECT count(*) AS n FROM C WHERE p < :v", "params": {"v": w}})
        ops.append({"op": "sql", "id": f"ci.g_eq[{w[:12]}]", "text": "SELECT count(*) AS n FROM C WHERE g = 2 AND p = :v", "params": {"v": w}})
    ops.append({"op": "sql", "id": "ci.grp", "text": "SELECT p, count(*) AS n FROM C GROUP BY p ORDER BY p"})
    ops.append({"op": "sql", "id": "ci.ord", "text": "SELECT id, p FROM C ORDER BY p, id LIMIT 60"})
    ops.append({"op": "sql", "id": "ci.in", "text": "SELECT count(*) AS n FROM C WHERE p IN ['abc', 'ZZ', 'b']"})
    ops.append({"op": "sql", "id": "ci.list", "text": "SELECT name, properties, collations FROM schema:indexes WHERE typeName = 'C'"})
    return ops


def cmp_modes(tag_s, tag_d, b, j):
    """The case-insensitive group: every recorded answer of the sorted build against the default build, same engine."""
    import json
    def load(tag):
        out = {}
        for l in open(f"{W}/out/{tag}-{b}-{j}.jsonl"):
            r = json.loads(l)
            if r.get("id", "").startswith("ci.") and "rows" in r:
                out[r["id"]] = sorted(map(tuple, r["rows"])) if not r["id"] in ("ci.ord",) else [tuple(x) for x in r["rows"]]
            elif r.get("id", "").startswith("ci.") and r.get("err"):
                out[r["id"]] = ("ERR", r["err"][:120])
        return out
    s, d = load(tag_s), load(tag_d)
    diffs = [k for k in sorted(set(s) | set(d)) if s.get(k) != d.get(k) and k != "ci.list" and k not in ("ci.idx", "ci.idx2")]
    print(f"   case-insensitive index: {len(s)} answers sorted-built vs {len(d)} default-built: {len(diffs)} differ", (diffs[:6] if diffs else ""))
    for k in diffs[:4]:
        print("     ", k, "sorted:", str(s.get(k))[:160], "default:", str(d.get(k))[:160])
    for k in ("ci.idx", "ci.idx2"):
        print("     ", k, "sorted:", str(s.get(k))[:100], "| default:", str(d.get(k))[:100])


def run(n, seed, flavor, builds, jdks, modes):
    import duckdb
    for mode in modes:
        tag = f"sorted-{mode}-{flavor}-{n}-s{seed}"
        ops = scenario(n, seed, flavor, tag, mode)
        for b in builds:
            for j in jdks:
                recs, el = run_java(b, j, ops, tag)
                eng = [r for r in recs if r.get("op") == "engine"]
                print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
                for r in recs:
                    if r.get("id", "").startswith(("ix", "u.uniq")) and r.get("err"):
                        print("   DDL", r["id"], r["err"][:200])
                duck = duckdb.connect()
                duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
                check(ops, recs, duck, f"{tag}-{b}-{j}")
                if len(modes) == 2 and mode == modes[1]:
                    cmp_modes(f"sorted-{modes[0]}-{flavor}-{n}-s{seed}", tag, b, j)


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4].split(","), sys.argv[5].split(","), sys.argv[6].split(","))
