"""Cases 2 and 3 (deterministic): a bulk call that fails mid-way, and malformed input. One process per path (PATHMODE).

  det.py --out FILE [--total 100000 --chunk 10000]

Writes FILE: {status, subcases: [{name, ok, outcome, detail}]}. compare.py requires equal `outcome` dicts between the two paths.
"""
import argparse, json, os, shutil, sys, ctypes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ab, np, gen, load, make_schema, count, scalar, check_rows, read_range, PATHMODE, COLP, L, CROSS, TYPE)
from arcadedb._native import lib, columnar

WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))
MARKERS = ("DuplicatedKeyException", "NumberFormatException", "IllegalArgumentException", "ConversionException", "ClassCastException", "TypeError", "ValueError")


def fresh(name):
    d = f"{WORK}/det-{PATHMODE}-{name}-{os.getpid()}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    db = ab.create_database(d + "/db"); make_schema(db)
    return db, d + "/db", d


def marker(e):
    s = f"{type(e).__name__}: {e}"
    return next((m for m in MARKERS if m in s), "other")


def stored_ids(db):
    return np.array(sorted(r["id"] for r in db.query("sql", "SELECT id FROM T").to_list()), dtype=np.int64)


# ---------------------------------------------------------------- case 2
def case2(api, variant, k, total, chunk):
    name = f"c2-{api}-{variant}-k{k}"
    db, path, d = fresh(name)
    ids = np.arange(total, dtype=np.int64); pre = np.arange(0, dtype=np.int64)
    if variant == "dup_preexisting":
        pre = np.arange(total, total + chunk, dtype=np.int64)
        load(db, api, gen(pre), chunk)
        ids[k * chunk + 4] = total + 17
    elif variant == "dup_earlier_chunk":
        ids[k * chunk + 5] = 3
    elif variant == "dup_within_chunk":
        ids[k * chunk + 9] = ids[k * chunk + 2]
    cols = gen(ids)
    if variant == "wrong_type":   # a non-number for the INTEGER property grp, in chunk k
        grp = [str(x) for x in cols["grp"].tolist()] if api == "arrow" else cols["grp"].tolist()
        grp[k * chunk + 4] = "abc"; cols["grp"] = grp
    err = None
    try:
        load(db, api, cols, chunk)
    except Exception as e:
        err = e
    tx = db.is_transaction_active()
    n = count(db); scan = stored_ids(db)
    refused_upfront = err is not None and type(err).__name__ in ("TypeError", "ValueError")   # the API refused the whole call before it wrote anything
    expect = np.sort(np.concatenate([pre, np.arange(0 if refused_upfront else k * chunk, dtype=np.int64)]))
    rows_exact = bool(np.array_equal(scan, expect))
    _, torn = check_rows(read_range(db, 0, total + 2 * chunk))
    nxt = np.arange(50_000_000, 50_000_000 + chunk, dtype=np.int64)
    try:
        load(db, api, gen(nxt), chunk); next_ok = count(db) == n + chunk
    except Exception as e:
        next_ok = False
    db.close()
    db = ab.open_database(path)
    reopen_ok = count(db) == n + chunk and bool(np.array_equal(stored_ids(db), np.sort(np.concatenate([expect, nxt]))))
    db.close(); shutil.rmtree(d, ignore_errors=True)
    outcome = {"raised": err is not None, "cls": type(err).__name__ if err else None, "marker": marker(err) if err else None, "count_after_fail": n,
               "rows_exact": rows_exact, "torn_docs": torn, "tx_active_after": tx, "next_load_ok": next_ok, "reopen_ok": reopen_ok}
    ok = bool(err is not None and (outcome["cls"] == "ArcadeDBError" or refused_upfront) and n == len(expect) and rows_exact and torn == 0 and not tx and next_ok and reopen_ok
              and (variant == "wrong_type" or outcome["marker"] == "DuplicatedKeyException"))
    return {"name": name, "ok": ok, "outcome": outcome, "detail": str(err)[:300] if err else ""}


# ---------------------------------------------------------------- case 3a: public calls, both paths
def case3_public(total, chunk):
    out = []
    pa = __import__("pyarrow")

    def run(name, fn, expect=0):
        db, path, d = fresh(name)
        err = None
        try:
            fn(db)
        except Exception as e:
            err = e
        tx = db.is_transaction_active(); n = count(db)
        db.close(); db = ab.open_database(path); n2 = count(db); db.close(); shutil.rmtree(d, ignore_errors=True)
        o = {"raised": err is not None, "cls": type(err).__name__ if err else None, "marker": marker(err) if err else None, "count": n, "count_reopen": n2, "tx_active_after": tx}
        # a refusal of one chunk stores nothing (`expect` = the rows of the chunks committed before it); a call that is accepted must be accepted by both paths (compare.py)
        out.append({"name": name, "ok": (err is None) or (n == expect and n2 == expect and not tx), "outcome": o, "detail": str(err)[:200] if err else ""})

    ok_t = np.arange(5, dtype=np.int64)
    run("c3-ragged-columns", lambda db: db.insert_columns(TYPE, {"id": [1, 2, 3], "txt": ["a", "b"]}, commit_every=2))
    run("c3-ragged-numpy-vs-list", lambda db: db.insert_columns(TYPE, {"id": ok_t, "txt": ["a", "b"]}, commit_every=2))
    run("c3-no-columns", lambda db: db.insert_columns(TYPE, {}, commit_every=2))
    run("c3-string-as-column", lambda db: db.insert_columns(TYPE, {"id": "abc"}, commit_every=2))
    run("c3-ragged-vectors", lambda db: db.insert_columns(TYPE, {"id": [1, 2], "vec": [[1.0, 2.0, 3.0], [1.0, 2.0]]}, commit_every=10))
    run("c3-int-past-64-bits", lambda db: db.insert_columns(TYPE, {"id": [1, 2 ** 70]}, commit_every=10))
    run("c3-lone-surrogate", lambda db: db.insert_columns(TYPE, {"id": [1, 2], "txt": ["ok", "\ud800"]}, commit_every=10))
    run("c3-late-bad-value-earlier-chunks-stay", lambda db: db.insert_columns(TYPE, {"id": list(range(10)), "grp": [str(i) for i in range(9)] + ["abc"]}, commit_every=4), expect=8)
    run("c3-arrow-duplicate-names", lambda db: db.insert_arrow(TYPE, pa.Table.from_arrays([pa.array([1]), pa.array([2])], names=["id", "id"]), batch_size=1))
    run("c3-arrow-unsupported-type", lambda db: db.insert_arrow(TYPE, pa.table({"id": pa.array([1]), "m": pa.array([[("a", 1)]], pa.map_(pa.string(), pa.int64()))}), batch_size=1))
    run("c3-arrow-wrong-declared-type", lambda db: db.insert_arrow(TYPE, pa.table({"id": pa.array(["x", "y"])}), batch_size=1))
    return out


# ---------------------------------------------------------------- case 3b: the packer's lower-level entry (columnar path only)
def case3_packer(total, chunk):
    import ctypes
    if PATHMODE != "columnar":
        return [{"name": "c3-packer-level", "ok": True, "outcome": {"n/a": "the JSON path has no table entry"}, "detail": "n/a on the json path"}]
    db, path, d = fresh("c3-packer")
    out = []

    def send(columns, mutate=None, commit=10_000, header_edit=None):
        rows, packed = columnar.pack(columns, columnar.Declared(known={}))
        spec = columnar.spec_of(packed)
        if mutate: mutate(spec, packed)
        h = json.loads(columnar.header_of(rows, commit, packed))
        if header_edit: header_edit(h)
        reply = json.loads(lib.call(COLP, db._h, lib.b(TYPE), lib.b(json.dumps(h)), spec, len(spec)))
        return reply

    small = {"id": np.arange(5), "txt": ["a", "bb", "ccc", "dddd", "eeeee"]}
    nulls = {"id": np.arange(16), "txt": ["a"] * 8 + [None] * 8}
    big = {"id": np.arange(1000), "txt": ["t%d" % i for i in range(1000)]}

    cases = {
        "id-bytes-too-few": lambda: send(small, lambda s, p: s.__setitem__(1, 8)),
        "offsets-decreasing": lambda: send(small, lambda s, p: ((ctypes.c_int32 * 6).from_address(s[6]).__setitem__(2, 9), (ctypes.c_int32 * 6).from_address(s[6]).__setitem__(3, 4))),
        "offsets-past-the-bytes": lambda: send(small, lambda s, p: s.__setitem__(9, 3)),
        "bitmap-too-short": lambda: send(nulls, lambda s, p: s.__setitem__(11, 1)),
        "unknown-kind": lambda: send(small, None, header_edit=lambda h: h["cols"][0].__setitem__(1, "z")),
        "negative-n": lambda: send(small, None, header_edit=lambda h: h.__setitem__("n", -1)),
        "n-larger-than-the-arrays": lambda: send(small, None, header_edit=lambda h: h.__setitem__("n", 5000)),
        "late-bad-offsets-commit-100": lambda: send(big, lambda s, p: ((ctypes.c_int32 * 1001).from_address(s[6]).__setitem__(700, 1), ), commit=100),
        "late-short-id-bytes-commit-100": lambda: send(big, lambda s, p: s.__setitem__(1, 800 * 8), commit=100),
        "entry-count-not-multiple-of-six": lambda: json.loads(lib.call(COLP, db._h, lib.b(TYPE), lib.b(json.dumps({"n": 3, "commit": 0, "cols": [["id", "q", 0]]})), columnar.spec_of(columnar.pack({"id": np.arange(3)}, columnar.Declared(known={}))[1]), 5)),
        "two-columns-one-entry": lambda: send(small, None, header_edit=lambda h: h["cols"].pop()),
    }
    for name, fn in cases.items():
        n0 = count(db)
        try:
            reply = fn(); err = None
        except Exception as e:
            reply, err = None, e
        n1 = count(db)
        refused = (reply is not None and not reply.get("ok")) or err is not None
        out.append({"name": "c3-packer-" + name, "ok": bool(refused and n1 == n0 == 0 and not db.is_transaction_active()),
                    "outcome": {"refused": refused, "rows_stored": n1 - n0, "crash": False}, "detail": json.dumps(reply)[:200] if reply else str(err)[:200]})
    good = db.insert_columns(TYPE, small, commit_every=10) == 5 and count(db) == 5
    out.append({"name": "c3-packer-usable-afterwards", "ok": bool(good), "outcome": {"usable": bool(good)}, "detail": ""})
    db.close(); shutil.rmtree(d, ignore_errors=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--total", type=int, default=100_000); ap.add_argument("--chunk", type=int, default=10_000)
    a = ap.parse_args()
    subs = []
    nchunks = a.total // a.chunk
    ks = [k for k in (1, 3, nchunks - 3) if 0 < k < nchunks] or [1]
    for api in ("insert_many", "arrow"):
        for k in ks:
            subs.append(case2(api, "dup_earlier_chunk", k, a.total, a.chunk))
        for k in [0] + ks[:2]:
            subs.append(case2(api, "dup_within_chunk", k, a.total, a.chunk))
        for k in (0, ks[0]):
            subs.append(case2(api, "dup_preexisting", k, a.total, a.chunk))
        subs.append(case2(api, "wrong_type", ks[0], a.total, a.chunk))
    for v, k in (("dup_earlier_chunk", 3), ("dup_within_chunk", 2)):   # the merged default commit_every=1000: exactly k*1000 rows stay
        subs.append(case2("insert_many_default", v, k, 10_000, 1000))
    subs += case3_public(a.total, a.chunk)
    subs += case3_packer(a.total, a.chunk)
    for s in subs:
        L(f"{'ok  ' if s['ok'] else 'FAIL'} {s['name']} {json.dumps(s['outcome'])}")
    colp = CROSS.get(COLP, 0)
    void = []
    if PATHMODE == "columnar" and colp == 0: void.append("no columnar crossing happened")
    if PATHMODE == "json" and colp != 0: void.append("json path sent a columnar crossing")
    status = "VOID" if void else ("PASS" if all(s["ok"] for s in subs) else "FAIL")
    res = {"case": "det", "unit": f"det-{PATHMODE}", "path": PATHMODE, "status": status, "void": void, "crossings": dict(CROSS), "subcases": subs}
    tmp = a.out + ".new"; json.dump(res, open(tmp, "w"), indent=1, default=str); os.replace(tmp, a.out)
    L("UNIT " + json.dumps({"unit": res["unit"], "status": status, "void": void, "failed": [s["name"] for s in subs if not s["ok"]]}))
