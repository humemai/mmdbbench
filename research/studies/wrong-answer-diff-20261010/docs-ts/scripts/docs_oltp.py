# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Documents lane OLTP (l1_tpc.py ArcadeTPC: Part/OrderNew/Payment/Crud with UNIQUE_HASH ids): new-order, payment and the four single-record operations,
checked against a DuckDB mirror at every read and after every phase; rollback, duplicate keys, re-insert after delete, reopen, served sqlscript path."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *


def keys_for(mode, n, rnd):
    if mode == "seq":
        return list(range(1, n + 1))
    if mode == "sparse":
        s = set()
        while len(s) < n:
            s.add(rnd.randrange(1, 1 << 62))
        return sorted(s) if False else list(s)
    if mode == "neg":
        s = {-(1 << 63), (1 << 63) - 1, 0, -1, 1}
        while len(s) < n:
            s.add(rnd.randrange(-(1 << 62), 1 << 62))
        return list(s)[:n]
    if mode == "clustered":
        base = 10 ** 12
        return [base + i * 4096 for i in range(n)]
    raise ValueError(mode)


def sq(id, arc, duck, rec=False, cmd=None, ordered=False, **kw):
    op = {"op": "sql", "id": id, "text": arc, "rec": rec, "cmd": (not rec) if cmd is None else cmd, "twin": duck, "ordered": ordered}
    op.update(kw)
    return op


def state_checks(prefix):
    return [
        sq(prefix + ".part_touched", "SELECT p_partkey, stock FROM Part WHERE stock <> 100 LIMIT 1000000", "SELECT p_partkey, stock FROM part WHERE stock <> 100", rec=True),
        sq(prefix + ".part_sum", "SELECT count(*) AS n, sum(stock) AS s, sum(p_retailprice) AS p FROM Part", "SELECT count(*) AS n, sum(stock) AS s, sum(p_retailprice) AS p FROM part", rec=True),
        sq(prefix + ".orders", "SELECT okey, pkey, qty, paid FROM OrderNew LIMIT 1000000", "SELECT okey, pkey, qty, paid FROM ordernew", rec=True),
        sq(prefix + ".payments_n", "SELECT count(*) AS n FROM Payment", "SELECT count(*) AS n FROM payment", rec=True),
        sq(prefix + ".crud", "SELECT ckey, pkey, qty FROM Crud LIMIT 1000000", "SELECT ckey, pkey, qty FROM crud", rec=True),
        sq(prefix + ".crud_sum", "SELECT count(*) AS n, sum(qty) AS s, sum(price) AS p FROM Crud", "SELECT count(*) AS n, sum(qty) AS s, sum(price) AS p FROM crud", rec=True),
    ]


def scenario(nparts, kmode, ncrud, norders, seed, tag, served=True):
    rnd = random.Random(seed)
    pk = keys_for(kmode, nparts, rnd)
    pf = f"{W}/oltp-part-{tag}.tsv"
    with open(pf, "w") as f:
        for k in pk:
            f.write(f"{k}\t{round(rnd.uniform(900, 2100), 2)!r}\t100\n")
    ops = [{"op": "fresh"}]
    for t in ("CREATE DOCUMENT TYPE Part", "CREATE PROPERTY Part.p_partkey LONG", "CREATE INDEX ON Part (p_partkey) UNIQUE_HASH",
              "CREATE DOCUMENT TYPE OrderNew", "CREATE PROPERTY OrderNew.okey LONG", "CREATE INDEX ON OrderNew (okey) UNIQUE_HASH",
              "CREATE DOCUMENT TYPE Payment", "CREATE DOCUMENT TYPE Crud", "CREATE PROPERTY Crud.ckey LONG", "CREATE INDEX ON Crud (ckey) UNIQUE_HASH"):
        ops.append({"op": "sql", "id": "ddl:" + t[:40], "text": t, "cmd": True})
    for t in ("CREATE TABLE part (p_partkey BIGINT PRIMARY KEY, p_retailprice DOUBLE, stock BIGINT)",
              "CREATE TABLE ordernew (okey BIGINT PRIMARY KEY, pkey BIGINT, qty BIGINT, paid BIGINT)",
              "CREATE TABLE payment (okey BIGINT, pkey BIGINT, amount DOUBLE)",
              "CREATE TABLE crud (ckey BIGINT PRIMARY KEY, pkey BIGINT, qty BIGINT, price DOUBLE)"):
        ops.append({"op": "twin", "text": t})
    ops.append({"op": "load", "type": "Part", "file": pf, "cols": "LDL", "names": ["p_partkey", "p_retailprice", "stock"], "mode": "sync", "commit": 10000})
    ops.append({"op": "load_twin", "twin_table": "part", "file": pf, "names": ["p_partkey", "p_retailprice", "stock"], "twin_types": ["BIGINT", "DOUBLE", "BIGINT"]})
    ops += state_checks("0.loaded")
    absent = [k for k in (-(1 << 63) + 1, 123456789, 2 ** 40 + 7) if k not in set(pk)]

    def lookups(prefix, ks):
        r = []
        for k in ks:
            r.append(sq(f"{prefix}.part[{k}]", "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k", f"SELECT p_retailprice, stock FROM part WHERE p_partkey={k}", rec=True, params={"k": k}))
        return r

    sample = rnd.sample(pk, min(len(pk), 300)) + absent
    ops += lookups("1.lookups", sample)

    # new-order and payment, as the lane runs them (one transaction each)
    orders = []
    for i in range(norders):
        k = rnd.choice(pk) if rnd.random() < 0.97 else absent[0]
        ok = 5_000_000 + i
        orders.append((ok, k))
        ops += [{"op": "begin", "twin": "BEGIN"},
                sq(f"2.no{i}.sel", "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k", f"SELECT p_retailprice, stock FROM part WHERE p_partkey={k}", rec=True, params={"k": k}),
                sq(f"2.no{i}.ins", "INSERT INTO OrderNew SET okey=:o, pkey=:p, qty=1, paid=0", f"INSERT INTO ordernew VALUES ({ok}, {k}, 1, 0)", params={"o": ok, "p": k}),
                sq(f"2.no{i}.upd", "UPDATE Part SET stock = stock - 1 WHERE p_partkey=:k", f"UPDATE part SET stock = stock - 1 WHERE p_partkey={k}", params={"k": k}),
                {"op": "commit", "twin": "COMMIT"}]
    ops += state_checks("2.after_new_orders")
    for i, (ok, k) in enumerate(orders[: norders // 2]):
        ops += [{"op": "begin", "twin": "BEGIN"},
                sq(f"3.pay{i}.sel", "SELECT pkey, qty FROM OrderNew WHERE okey=:o", f"SELECT pkey, qty FROM ordernew WHERE okey={ok}", rec=True, params={"o": ok}),
                sq(f"3.pay{i}.upd", "UPDATE OrderNew SET paid = 1 WHERE okey=:o", f"UPDATE ordernew SET paid = 1 WHERE okey={ok}", params={"o": ok}),
                sq(f"3.pay{i}.ins", "INSERT INTO Payment SET okey=:o, pkey=:p, amount=1.0", f"INSERT INTO payment VALUES ({ok}, {k}, 1.0)", params={"o": ok, "p": k}),
                {"op": "commit", "twin": "COMMIT"}]
    ops += state_checks("3.after_payments")

    # the four single-record operations
    ck = keys_for("seq" if kmode == "seq" else kmode, ncrud, random.Random(seed + 1))
    for i, c in enumerate(ck):
        p = rnd.choice(pk)
        ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"4.ci{i}", "INSERT INTO Crud SET ckey=:c, pkey=:p, qty=1, price=9.99", f"INSERT INTO crud VALUES ({c}, {p}, 1, 9.99)", params={"c": c, "p": p}), {"op": "commit", "twin": "COMMIT"}]
    for i, c in enumerate(ck):
        ops.append(sq(f"4.cr{i}", "SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", f"SELECT ckey, pkey, qty FROM crud WHERE ckey={c}", rec=True, params={"c": c}))
    ops += state_checks("4.after_crud_insert")
    for i, c in enumerate(ck):
        ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"5.cu{i}", "UPDATE Crud SET qty = 2 WHERE ckey=:c", f"UPDATE crud SET qty = 2 WHERE ckey={c}", params={"c": c}), {"op": "commit", "twin": "COMMIT"}]
    ops += state_checks("5.after_crud_update")
    # duplicate insert must fail on both
    c0 = ck[0]
    ops += [{"op": "begin"}, sq("6.dup", "INSERT INTO Crud SET ckey=:c, pkey=1, qty=1, price=1.0", None, params={"c": c0}),
            {"op": "commit", "id": "6.dupc", "twin": None}, {"op": "expect", "id": "6.dup.expect", "any_err": ["6.dup", "6.dupc"], "what": "a duplicate key in a UNIQUE_HASH index"}]
    ops += [{"op": "twin", "text": "ROLLBACK"} if False else {"op": "note", "text": "dup done"}]
    ops += state_checks("6.after_dup")
    # rollback of an insert, an update and a delete
    ops += [{"op": "begin", "twin": "BEGIN"},
            sq("7.rb_ins", "INSERT INTO Crud SET ckey=:c, pkey=1, qty=9, price=1.0", "INSERT INTO crud VALUES (777000777, 1, 9, 1.0)", params={"c": 777000777}),
            sq("7.rb_upd", "UPDATE Crud SET qty = 77 WHERE ckey=:c", f"UPDATE crud SET qty = 77 WHERE ckey={c0}", params={"c": c0}),
            sq("7.rb_del", "DELETE FROM Crud WHERE ckey=:c", f"DELETE FROM crud WHERE ckey={ck[1] if len(ck) > 1 else c0}", params={"c": ck[1] if len(ck) > 1 else c0}),
            sq("7.rb_in", "SELECT count(*) AS n, sum(qty) AS s FROM Crud", "SELECT count(*) AS n, sum(qty) AS s FROM crud", rec=True),
            sq("7.rb_pt", "SELECT ckey, qty FROM Crud WHERE ckey=:c", "SELECT ckey, qty FROM crud WHERE ckey=777000777", rec=True, params={"c": 777000777}),
            {"op": "rollback", "twin": "ROLLBACK"}]
    ops += state_checks("7.after_rollback")
    ops.append(sq("7.rb_pt2", "SELECT ckey, qty FROM Crud WHERE ckey=:c", "SELECT ckey, qty FROM crud WHERE ckey=777000777", rec=True, params={"c": 777000777}))
    # delete every other, read, re-insert some
    for i, c in enumerate(ck):
        if i % 2 == 0:
            ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"8.cd{i}", "DELETE FROM Crud WHERE ckey=:c", f"DELETE FROM crud WHERE ckey={c}", params={"c": c}), {"op": "commit", "twin": "COMMIT"}]
    for i, c in enumerate(ck):
        ops.append(sq(f"8.cr{i}", "SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", f"SELECT ckey, pkey, qty FROM crud WHERE ckey={c}", rec=True, params={"c": c}))
    ops += state_checks("8.after_crud_delete")
    for i, c in enumerate(ck):
        if i % 4 == 0:
            ops += [{"op": "begin", "twin": "BEGIN"}, sq(f"9.re{i}", "INSERT INTO Crud SET ckey=:c, pkey=:p, qty=1, price=9.99", f"INSERT INTO crud VALUES ({c}, 5, 1, 9.99)", params={"c": c, "p": 5}), {"op": "commit", "twin": "COMMIT"}]
    for i, c in enumerate(ck):
        ops.append(sq(f"9.cr{i}", "SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", f"SELECT ckey, pkey, qty FROM crud WHERE ckey={c}", rec=True, params={"c": c}))
    ops += state_checks("9.after_reinsert")
    ops.append({"op": "reopen"})
    ops += state_checks("A.reopen")
    ops += lookups("A.reopen", sample[:150] + absent)
    for i, c in enumerate(ck):
        ops.append(sq(f"A.cr{i}", "SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", f"SELECT ckey, pkey, qty FROM crud WHERE ckey={c}", rec=True, params={"c": c}))
    if served:
        ops.append({"op": "serve"})
        ops += state_checks("B.served")
        ops += lookups("B.served", sample[:100] + absent)
        # the served arm's transactions: one sqlscript per transaction with bound parameters
        for i in range(min(200, norders)):
            k = rnd.choice(pk)
            ok = 6_000_000 + i
            ops.append(sq(f"B.no{i}", "SELECT p_retailprice, stock FROM Part WHERE p_partkey = :pk;INSERT INTO OrderNew SET okey = :o, pkey = :pk, qty = 1, paid = 0;UPDATE Part SET stock = stock - 1 WHERE p_partkey = :pk",
                          f"INSERT INTO ordernew VALUES ({ok}, {k}, 1, 0); UPDATE part SET stock = stock - 1 WHERE p_partkey = {k}", cmd=True, lang="sqlscript", params={"pk": k, "o": ok}))
        for i in range(min(100, norders)):
            ok = 6_000_000 + i
            ops.append(sq(f"B.pay{i}", "SELECT pkey, qty FROM OrderNew WHERE okey = :o;INSERT INTO Payment SET okey = :o, amount = 1.0;UPDATE OrderNew SET paid = 1 WHERE okey = :o",
                          f"INSERT INTO payment VALUES ({ok}, NULL, 1.0); UPDATE ordernew SET paid = 1 WHERE okey = {ok}", cmd=True, lang="sqlscript", params={"o": ok}))
        ops += state_checks("B.served_after")
        ops.append({"op": "unserve"})
        ops += state_checks("C.after_unserve")
    return ops


def run(nparts, kmode, ncrud, norders, seed, builds=("main", "off"), jdks=("25",), apc=None):
    import duckdb
    tag = f"oltp-{kmode}-{nparts}-c{ncrud}-o{norders}-s{seed}"
    ops = scenario(nparts, kmode, ncrud, norders, seed, tag)
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag, apc=apc)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None} java {eng[0]['java'] if eng else None}")
            for r in recs:
                if r.get("op") in ("load",) and (r.get("failures") or 0):
                    print("   LOAD FAILURES", r)
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    nparts, kmode, ncrud, norders, seed = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    builds = sys.argv[6].split(",") if len(sys.argv) > 6 else ["main", "off"]
    jdks = sys.argv[7].split(",") if len(sys.argv) > 7 else ["25"]
    run(nparts, kmode, ncrud, norders, seed, builds, jdks)
