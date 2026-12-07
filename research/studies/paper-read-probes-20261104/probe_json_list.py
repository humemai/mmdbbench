"""Probe 1 (UNTIMED, orientation): what the second walk in native ResultSet.to_json_list costs on the result shapes the paper reads with it, and whether
to_json_list can return a value json.dumps refuses.

Code under test (ArcadeData/arcadedb-python origin/main, same bytes as the CI wheels of 413f54ffe1):
  _native/database.py:293-296  to_json_list = [json_native(row) for row in self._drain_dicts()]   (rank 2 of BACKLOG-bindings "Paper-path ranking")
  _native/codec.py:359-383     loads(): a reply text without the escaped tag takes plain json.loads (no object_hook)
  _native/codec.py:398-415     json_native(): epoch millis for datetime/date, float for Decimal, list for set, recursion over list and dict; no RID branch

Question (a): on the shapes the paper's timed paths read with .to_json_list() (l2_graph run_cypher: point / 1-hop / 2-hop / 3-hop counts, OLAP top-10 and
histogram queries, LSQB single counts; l3_sparse search: 10 rows of id, score), what share of the statement is the json_native walk, and what would
skipping it for an untagged reply save? Question (b): can a reply carry tags that decode to a value json.dumps refuses (numpy arrays from "B"/"BL",
RID from "R", Decimal, ...)? The probe runs every shape three ways (to_list, to_json_list, to_json_list with json_native patched to identity), splits one
more run into drain and walk, and prints a cProfile split. The fixture reproduces the RESULT SHAPES (rows, column count, value types), not the lane's
graph traversals: the engine time of a real hop query is larger, so the shares printed here are an upper bound for the paper's Cypher reads except the
`point` shape, which is an index lookup like the lane's point read.

Shapes (ncols/types are the lane's): point (1 row: str, int), agg1 (1 row: int, float; hop1 and OLAP aggregates), agg_n (1 row: int; hop2/hop3f/LSQB),
top10_2col (10 rows: int, int; top_degree), top10_3col (10 rows: str, float, int; friend_age_by_city), hist100 (100 rows: int, int; degree_dist),
scan4_r1/r10/r100/r1000/r10000 (rows of int, str, int, str; person_scan), sparse10 (10 rows: int, float; the sparse search `SELECT id, score`).

Env: PROBE_N (persons, default 10000), PROBE_REPS_SCALE (float, default 1.0; SMOKE uses 0.02), PROBE_SHAPES (comma list), PROBE_VEC_ROWS (default 1000).
Run: uv run --no-project --with <native wheel> --with numpy==2.5.4 python -I probe_json_list.py   (see run.sh for the pinned form)
Output lines: ENV, PATH, RESULT, PROFILE, FINDING, NOTE, CHECK, DONE (see README.md).
"""
import cProfile
import importlib.util
import json
import os
import pstats
import statistics
import sys
from datetime import date, datetime
from decimal import Decimal

_here = os.path.dirname(os.path.abspath(__file__))
_common = os.path.join(_here, os.pardir, "paper-ingest-probes-20261104", "_common.py")
if not os.path.isfile(_common):
    print(f"probe_json_list: missing {_common} (shared helpers of the sibling probe folder)", file=sys.stderr)
    sys.exit(2)
_spec = importlib.util.spec_from_file_location("probe_common", _common)
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

import numpy as np  # noqa: E402

import arcadedb  # noqa: E402

BACKEND = arcadedb.__backend__
if BACKEND != "native":
    print(f"probe_json_list: needs the native wheel (backend is {BACKEND!r}); the JVM to_json_list is Java-side batched JSON", file=sys.stderr)
    sys.exit(2)

from arcadedb._native import codec, lib  # noqa: E402
from arcadedb._native import database as ndb  # noqa: E402

N = int(os.environ.get("PROBE_N", "10000"))
SCALE = float(os.environ.get("PROBE_REPS_SCALE", "1.0"))
VEC_ROWS = int(os.environ.get("PROBE_VEC_ROWS", "1000"))
VARIANTS = ("to_list", "to_json_list", "identity", "split")
RUN = None


def ns():
    import time

    return time.perf_counter_ns()


def _identity(value):
    return value


CY = "opencypher"
SHAPES = [
    dict(name="point", lang=CY, text="MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age",
         args=lambda rep: ({"id": (rep * 7919) % N},), rows=lambda: 1, reps=1500, lane="l2 point read"),
    dict(name="agg1", lang=CY, text="MATCH (p:Person) WHERE p.age > 40 RETURN count(p) AS n, avg(p.age) AS a",
         args=lambda rep: (), rows=lambda: 1, reps=300, lane="l2 hop1 / OLAP aggregate (int, float)"),
    dict(name="agg_n", lang=CY, text="MATCH (p:Person) WHERE p.age > 40 RETURN count(DISTINCT p.city) AS n",
         args=lambda rep: (), rows=lambda: 1, reps=300, lane="l2 hop2 / hop3f / LSQB count"),
    dict(name="top10_2col", lang=CY, text="MATCH (p:Person) RETURN p.age AS d, count(*) AS n ORDER BY n DESC, d ASC LIMIT 10",
         args=lambda rep: (), rows=lambda: 10, reps=200, lane="l2 top_degree"),
    dict(name="top10_3col", lang=CY, text="MATCH (p:Person) RETURN p.city AS c, avg(p.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10",
         args=lambda rep: (), rows=lambda: 10, reps=200, lane="l2 friend_age_by_city"),
    dict(name="hist100", lang=CY, text="MATCH (p:Person) RETURN p.age AS deg, count(*) AS n ORDER BY deg",
         args=lambda rep: (), rows=lambda: min(100, N), reps=200, lane="l2 degree_dist"),
]
for _n in (1, 10, 100, 1000, 10000):
    SHAPES.append(dict(
        name=f"scan4_r{_n}", lang=CY,
        text="MATCH (q:Person) WHERE q.id < $f RETURN q.id AS id, q.name AS name, q.age AS age, q.city AS city",
        args=(lambda n: (lambda rep: ({"f": n},)))(_n), rows=(lambda n: (lambda: min(n, N)))(_n),
        reps={1: 1000, 10: 800, 100: 400, 1000: 100, 10000: 25}[_n], lane="l2 person_scan (untimed in the lane; width and count)"))
SHAPES.append(dict(name="sparse10", lang="sql", text="SELECT id, score FROM Doc ORDER BY id LIMIT 10",
                   args=lambda rep: (), rows=lambda: 10, reps=500, lane="l3_sparse search result (id, score)"))
PROFILED = {"point": 600, "top10_3col": 150, "scan4_r1000": 60}


def reps_for(sh):
    return max(5, int(sh["reps"] * SCALE))


# ----------------------------------------------------------------------------------------------------------------------------- fixture


def build_graph_db():
    db, d = RUN.new_db(arcadedb, "jl")
    db.command("sql", "CREATE VERTEX TYPE Person")
    for p, t in (("id", "INTEGER"), ("name", "STRING"), ("age", "INTEGER"), ("city", "STRING")):
        db.command("sql", f"CREATE PROPERTY Person.{p} {t}")
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE_HASH")
    rows = [{"id": j, "name": f"person_{j}", "age": 20 + (j * 7) % 100, "city": f"city_{j % 50}"} for j in range(N)]
    with db.graph_batch(batch_size=10_000, commit_every=10_000, use_wal=True) as gb:
        gb.create_vertices("Person", rows)
    db.command("sql", "CREATE DOCUMENT TYPE Doc")
    db.command("sql", "CREATE PROPERTY Doc.id INTEGER")
    db.command("sql", "CREATE PROPERTY Doc.score FLOAT")
    db.insert_many("Doc", [{"id": j, "score": float(np.float32(j * 0.37))} for j in range(1000)], commit_every=1000)
    return db, d


# ----------------------------------------------------------------------------------------------------------------------------- one call, four ways


def run_once(db, sh, rep, variant):
    """(statement ns, method ns, walk ns, rows). `method` is the to_list / to_json_list call; for `split` it is the drain and `walk` the json_native pass."""
    args = sh["args"](rep)
    t0 = ns()
    rs = db.query(sh["lang"], sh["text"], *args)
    t1 = ns()
    walk = 0
    if variant == "to_list":
        out = rs.to_list()
        t2 = ns()
    elif variant == "to_json_list":
        out = rs.to_json_list()
        t2 = ns()
    elif variant == "identity":
        saved = ndb.json_native
        ndb.json_native = _identity
        try:
            out = rs.to_json_list()
        finally:
            ndb.json_native = saved
        t2 = ns()
    else:  # split: the two halves of to_json_list, timed apart (json_native from the codec, the function to_json_list calls)
        dicts = rs._drain_dicts()
        t2 = ns()
        out = [codec.json_native(row) for row in dicts]
        walk = ns() - t2
    return t1 - t0, t2 - t1, walk, out


def canon(rows):
    return sorted(json.dumps(r, sort_keys=True) for r in rows)


def census(db, sh):
    """Untimed pass with a wrapped `loads`: how many reply texts carry the escaped tag, how many have a float tail, reply bytes."""
    stat = dict(calls=0, tagged=0, floats=0, chars=0, b_tags=0)
    orig = ndb.loads

    def loads(text, floats=None):
        stat["calls"] += 1
        stat["chars"] += len(text)
        if codec._TAG_ESCAPED in text:
            stat["tagged"] += 1
            stat["b_tags"] += text.count('"B",')
        if floats is not None:
            stat["floats"] += 1
        return orig(text, floats)

    ndb.loads = loads
    try:
        for rep in range(3):
            run_once(db, sh, rep, "to_json_list")
    finally:
        ndb.loads = orig
    return {k: v / 3 for k, v in stat.items()}  # per run of the statement


def do_shape(db, sh):
    name = sh["name"]
    want_rows = sh["rows"]()
    cen = census(db, sh)
    outs = {v: run_once(db, sh, 0, v)[3] for v in VARIANTS}
    nrows = len(outs["to_json_list"])
    ncols = len(outs["to_json_list"][0]) if nrows else 0
    tagged = cen["tagged"] > 0
    equal = canon(outs["to_list"]) == canon(outs["to_json_list"]) == canon(outs["identity"]) == canon(outs["split"])
    try:
        json.dumps(outs["to_json_list"])
        dumps_ok = True
    except TypeError as e:
        dumps_ok = False
        print(f"FINDING shape={name} json_dumps_refused {e}", flush=True)
    reps = reps_for(sh)
    samples = {v: [] for v in VARIANTS}
    stmt, walk = [], []
    for rep in range(3):  # discarded warm-up of each variant
        for v in VARIANTS:
            run_once(db, sh, rep, v)
    for rep in range(reps):
        k = rep % len(VARIANTS)
        for v in VARIANTS[k:] + VARIANTS[:k]:  # rotate the order: no variant is always first
            t_q, t_m, t_w, _ = run_once(db, sh, rep, v)
            samples[v].append(t_m)
            stmt.append(t_q)
            if v == "split":
                walk.append(t_w)
    med = {v: statistics.median(samples[v]) / 1e3 for v in VARIANTS}
    stmt_us, walk_us = statistics.median(stmt) / 1e3, statistics.median(walk) / 1e3
    total_split = stmt_us + med["split"] + walk_us
    print(
        f"RESULT json_list shape={name} lang={sh['lang']} lane={sh['lane']!r} rows={nrows} cols={ncols} reply_bytes_per_row={cen['chars'] / max(1, nrows):.0f} "
        f"tagged_replies={cen['tagged']:.0f}/{cen['calls']:.0f} reps={reps} stmt_us={stmt_us:.2f} to_list_us={med['to_list']:.2f} "
        f"to_json_list_us={med['to_json_list']:.2f} identity_us={med['identity']:.2f} drain_us={med['split']:.2f} walk_us={walk_us:.2f} "
        f"walk_ns_per_row={walk_us * 1e3 / max(1, nrows):.0f} walk_share_of_to_json_list_pct={100 * walk_us / (med['split'] + walk_us):.1f} "
        f"walk_share_of_statement_pct={100 * walk_us / total_split:.1f} json_over_list_pct_of_statement={100 * (med['to_json_list'] - med['to_list']) / (stmt_us + med['to_list']):.1f} "
        f"identity_saves_pct_of_statement={100 * (med['to_json_list'] - med['identity']) / (stmt_us + med['to_json_list']):.1f}",
        flush=True,
    )
    ok = nrows == want_rows and dumps_ok and (tagged or equal)
    RUN.check(f"json_list.{name}", ok,
              f"rows={nrows}/{want_rows} untagged={0 if tagged else 1} outputs_equal={1 if equal else 0} (to_list, to_json_list, identity-patched, split) json_dumps={'ok' if dumps_ok else 'REFUSED'}")


def profile_shape(db, sh, calls):
    pr = cProfile.Profile()
    pr.enable()
    for rep in range(calls):
        db.query(sh["lang"], sh["text"], *sh["args"](rep)).to_json_list()
    pr.disable()
    st = pstats.Stats(pr)
    total = st.total_tt
    jn = [(k, v) for k, v in st.stats.items() if k[2] == "json_native"]
    jn_tt = sum(v[2] for _, v in jn)
    jn_ct = max((v[3] for _, v in jn), default=0.0)
    print(f"PROFILE shape={sh['name']} calls={calls} total_s={total:.4f} json_native_calls={sum(v[1] for _, v in jn)} json_native_tt_share_pct={100 * jn_tt / total:.1f} "
          f"json_native_ct_share_pct={100 * jn_ct / total:.1f} (cProfile inflates Python-level calls relative to C calls: an upper bound)", flush=True)
    top = sorted(st.stats.items(), key=lambda kv: -kv[1][2])[:8]
    for i, (k, v) in enumerate(top, 1):
        print(f"PROFILE_TOP shape={sh['name']} rank={i} func={os.path.basename(k[0])}:{k[1]}({k[2]}) calls={v[1]} tt_share_pct={100 * v[2] / total:.1f}", flush=True)


# ----------------------------------------------------------------------------------------------------------------------------- (b) tags


def vec_check(db, src, bin_on):
    name = f"json_list.vec.bin_{'on' if bin_on else 'off'}"
    saved = ndb._BINARY_REPLY
    ndb._BINARY_REPLY = bin_on
    stat = dict(calls=0, tagged=0, floats=0, b_tags=0)
    orig = ndb.loads

    def loads(text, floats=None):
        stat["calls"] += 1
        if codec._TAG_ESCAPED in text:
            stat["tagged"] += 1
            stat["b_tags"] += text.count('"B",')
        if floats is not None:
            stat["floats"] += 1
        return orig(text, floats)

    sql = "SELECT id, emb4, emb96 FROM Vec ORDER BY id"
    try:
        ndb.loads = loads
        try:
            rows = db.query("sql", sql).to_json_list()
        finally:
            ndb.loads = orig
        as_list = db.query("sql", sql).to_list()
        text = json.dumps(rows)  # TypeError here means to_json_list returned a non-JSON value
        types_ok = all(type(r["emb96"]) is list and type(r["emb4"]) is list and type(r["emb96"][0]) is float for r in rows)
        vals_ok = (len(rows) == len(src["id"])
                   and np.array_equal(np.asarray([r["id"] for r in rows]), src["id"])
                   and np.array_equal(np.asarray([r["emb4"] for r in rows], dtype=np.float32), src["emb4"])
                   and np.array_equal(np.asarray([r["emb96"] for r in rows], dtype=np.float32), src["emb96"]))
        exercised = (stat["floats"] > 0) if bin_on else (stat["floats"] == 0)
        print(f"PATH json_list_vectors bin_reply={'on' if bin_on else 'off'} rows={len(rows)} replies={stat['calls']} tagged_replies={stat['tagged']} "
              f"replies_with_float_tail={stat['floats']} b_tags={stat['b_tags']} to_list_type={type(as_list[0]['emb96']).__name__} "
              f"to_json_list_type={type(rows[0]['emb96']).__name__} json_chars={len(text)}", flush=True)
        RUN.check(name, types_ok and vals_ok and exercised,
                  f"json_dumps=ok list_of_float={1 if types_ok else 0} values_equal_float32_source={1 if vals_ok else 0} binary_path_exercised={1 if exercised else 0}")
    except Exception as e:  # noqa: BLE001
        RUN.check(name, False, f"error {type(e).__name__}: {e}")
    finally:
        ndb._BINARY_REPLY = saved
        ndb.loads = orig


def mixed_check(db):
    name = "json_list.mixed"
    try:
        db.command("sql", "CREATE DOCUMENT TYPE Mixed")
        for p, t in (("id", "INTEGER"), ("d", "DATE"), ("dt", "DATETIME"), ("dec", "DECIMAL"), ("f", "FLOAT"), ("s", "STRING")):
            db.command("sql", f"CREATE PROPERTY Mixed.{p} {t}")
        db.insert_many("Mixed", [{"id": 1, "d": date(2026, 1, 2), "dt": datetime(2026, 1, 2, 3, 4, 5, 123000), "dec": Decimal("1.25"), "f": 2.5, "s": "x"}],
                       commit_every=10)
        sql = "SELECT id, d, dt, dec, f, s FROM Mixed"
        stat = dict(calls=0, tagged=0)
        orig = ndb.loads

        def loads(text, floats=None):
            stat["calls"] += 1
            stat["tagged"] += 1 if codec._TAG_ESCAPED in text else 0
            return orig(text, floats)

        ndb.loads = loads
        try:
            rows = db.query("sql", sql).to_json_list()
        finally:
            ndb.loads = orig
        raw = db.query("sql", sql).to_list()
        json.dumps(rows)
        r = rows[0]
        types_ok = type(r["d"]) is int and type(r["dt"]) is int and type(r["dec"]) is float
        print(f"PATH json_list_mixed tagged_replies={stat['tagged']}/{stat['calls']} to_list_types=d:{type(raw[0]['d']).__name__},dt:{type(raw[0]['dt']).__name__},"
              f"dec:{type(raw[0]['dec']).__name__} to_json_list_values=d:{r['d']!r},dt:{r['dt']!r},dec:{r['dec']!r} "
              f"(expected d=1767312000000 dt=1767323045123 dec=1.25 if the engine keeps UTC wall clock)", flush=True)
        RUN.check(name, types_ok and stat["tagged"] > 0, f"json_dumps=ok date_dt_int_millis_decimal_float={1 if types_ok else 0} tagged_replies={stat['tagged']}")
    except Exception as e:  # noqa: BLE001
        RUN.check(name, False, f"error {type(e).__name__}: {e}")


def rid_findings(db):
    """Informational (FINDING, never a CHECK): values json_native leaves alone but json.dumps refuses. Code reading: codec.json_native has no RID branch
    and `_restore_map` keys are not walked."""
    rid = codec.RID("#1:0")
    for label, value in (("RID value", {"link": rid}), ("RID in list", {"links": [rid, rid]}), ("map with RID key", {rid: 1})):
        try:
            json.dumps(codec.json_native(value))
            out = "ok"
        except TypeError as e:
            out = f"TypeError: {e}"
        print(f"FINDING json_native_unit case={label!r} json_dumps={out}", flush=True)
    attempts = []
    try:
        db.command("sql", "CREATE DOCUMENT TYPE Tgt")
        db.command("sql", "CREATE DOCUMENT TYPE Lnk")
        db.command("sql", "CREATE PROPERTY Lnk.ref LINK")
        got = list(db.command("sql", "INSERT INTO Tgt SET x = 1"))
        link = got[0].get_rid()
        db.command("sql", f"INSERT INTO Lnk SET ref = {link}")  # nosec B608 - an rid the engine just returned
        attempts.append(("LINK property", "SELECT ref FROM Lnk"))
        db.command("sql", "CREATE VERTEX TYPE FV")
        db.command("sql", "CREATE EDGE TYPE FE")
        db.command("sql", "CREATE PROPERTY FV.k INTEGER")
        a = list(db.command("sql", "CREATE VERTEX FV SET k = 1"))[0].get_rid()
        b = list(db.command("sql", "CREATE VERTEX FV SET k = 2"))[0].get_rid()
        db.command("sql", f"CREATE EDGE FE FROM {a} TO {b}")  # nosec B608 - rids the engine just returned
        attempts.append(("out() of a vertex", "SELECT out() AS o FROM FV WHERE k = 1"))
        attempts.append(("edge ends", "SELECT out, in FROM FE"))
    except Exception as e:  # noqa: BLE001
        print(f"NOTE rid fixture partial: {type(e).__name__}: {e}", flush=True)
    for label, sql in attempts:
        try:
            rows = db.query("sql", sql).to_json_list()

            def walk(v, acc):
                if isinstance(v, dict):
                    for k, x in v.items():
                        walk(k, acc)
                        walk(x, acc)
                elif isinstance(v, list):
                    for x in v:
                        walk(x, acc)
                elif isinstance(v, codec.RID):
                    acc.append(v)

            acc = []
            walk(rows, acc)
            try:
                json.dumps(rows)
                out = "ok"
            except TypeError as e:
                out = f"TypeError: {e}"
            print(f"FINDING engine_reply case={label!r} rid_objects_in_to_json_list={len(acc)} json_dumps={out} sample={rows[:1]!r}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"NOTE rid case {label!r} failed: {type(e).__name__}: {e}", flush=True)


def main():
    global RUN
    RUN = C.Run("json_list")
    RUN.env_line(arcadedb)
    print(f"PATH json_list_library next_bin={getattr(lib, 'NEXT_BIN', '?')} binary_params={getattr(lib, 'BINARY_PARAMS', '?')} bin_reply={ndb._BINARY_REPLY} "
          f"first_batch={ndb._FIRST_BATCH} next_batch={ndb._NEXT_BATCH} persons={N} source=_native/database.py:293-296 (to_json_list), _native/codec.py:359-383 (loads), :398-415 (json_native)",
          flush=True)
    want = [s for s in os.environ.get("PROBE_SHAPES", ",".join(s["name"] for s in SHAPES)).split(",") if s]
    shapes = [s for s in SHAPES if s["name"] in want]
    RUN.expect(*[f"json_list.{s['name']}" for s in shapes], "json_list.vec.bin_on", "json_list.vec.bin_off", "json_list.mixed")
    db, d = build_graph_db()
    try:
        run_once(db, shapes[0], 0, "to_json_list")
        for sh in shapes:
            try:
                do_shape(db, sh)
            except Exception as e:  # noqa: BLE001
                RUN.check(f"json_list.{sh['name']}", False, f"error {type(e).__name__}: {e}")
        for sh in shapes:
            if sh["name"] in PROFILED:
                profile_shape(db, sh, max(10, int(PROFILED[sh["name"]] * SCALE)))
        rid_findings(db)
    finally:
        RUN.drop(db, d)
    rng = np.random.default_rng(11)
    src = dict(id=np.arange(VEC_ROWS), emb4=rng.standard_normal((VEC_ROWS, 4)).astype(np.float32), emb96=rng.standard_normal((VEC_ROWS, 96)).astype(np.float32))
    vdb, vd = RUN.new_db(arcadedb, "vec")
    try:
        vdb.command("sql", "CREATE DOCUMENT TYPE Vec")
        vdb.command("sql", "CREATE PROPERTY Vec.id INTEGER")
        vdb.command("sql", "CREATE PROPERTY Vec.emb4 ARRAY_OF_FLOATS")
        vdb.command("sql", "CREATE PROPERTY Vec.emb96 ARRAY_OF_FLOATS")
        vdb.insert_columns("Vec", {"id": src["id"], "emb4": src["emb4"], "emb96": src["emb96"]}, commit_every=VEC_ROWS)
        vec_check(vdb, src, True)
        vec_check(vdb, src, False)
        mixed_check(vdb)
    except Exception as e:  # noqa: BLE001
        print(f"NOTE vector fixture failed: {type(e).__name__}: {e}", flush=True)
    finally:
        RUN.drop(vdb, vd)
    return RUN.finish()


if __name__ == "__main__":
    sys.exit(main())
