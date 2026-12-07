"""Minimal reproducer: does SurrealDB 3.3.4 leave deleted graph rows behind in the l2 OLTP delete?

Mirrors benchmarks/experiments/l2_graph.py (SurrealGraphServer, micro, one rep):
  load  2,000 persons + the Pareto knows edges (graph_common.gen_persons/gen_edges, same seeds),
        persons via db.insert in batches of 5,000, edges via db.insert_relation, schema as the lane defines it;
  write 1,000 x  BEGIN; CREATE $n ...; RELATE $p->knows->$n ...; COMMIT;   (ids 10,000,000 + w, start persons from the lane's pick list)
  update 1,000 x UPDATE $p SET age = $a
  delete 1,000 x BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;
  then count what should be gone (the lane's person_scan / edge_scan from write_id_base).
Client: surrealdb==2.0.0 over ws, root signin, the lane's websocket options (ping_interval=None, open_timeout=60) and its
ReconnectingClient (retries a dropped socket once). No other tuning (FAIRNESS.md). The reconnect count is printed so a
leftover can be told apart from a retried call.
Usage: repro.py URL VERSION RUN [--oltp-reads] [--scans] [--tag TEXT]  -> prints one line starting with RESULT
Switches that add the pieces of the full lane cell the plain reproducer lacks (see NOTES.md):
  --oltp-reads [MODE]  MODE all (default) | warmup | warmup-point|warmup-hop1|warmup-hop2|warmup-hop3f (one warm-up op only) | timed | timed-nohop3f | hop3f | visited | sleep (see run_read_phase). all = the lane's read phase BEFORE the writes: untimed warm-up (1000 ids, 25% of the 135 s budget per op), a cold
                and a warm timed pass over the 50 pick ids (135 s budget per op, so hop3f is censored like in the lane), then
                the hop3_visited probe over 20 ids. Same SurrealQL text, same order (point, hop1, hop2, hop3f).
  --scans       the lane's person_scan / edge_scan after the write pass AND after the update pass (not only after the writes).
  --tag TEXT    free text copied into the RESULT line (the configuration name).
The server side (memory cap, cpuset, network, client in its own container) is set by bisect.sh, not here.
"""
import argparse
import random
import sys
import time

N_CITIES, AVG_OUT_DEGREE, DEGREE_CAP = 100, 20, 1000
GRAPH_SEED, PICK_SEED = 20260708, 777
READ_BUDGET_S, WARMUP_SHARE, WARMUP_IDS, VISITED_SAMPLE, HOP3F_MIN_AGE = 135.0, 0.25, 1000, 20, 41
N_PERSONS, N_Q, CRUD_OPS, WRITE_BASE, INGEST_BATCH, UPDATE_AGE = 2_000, 50, 1000, 10_000_000, 5_000, 44


def gen_persons(n, seed=GRAPH_SEED):
    rng = random.Random(seed)
    for i in range(n):
        yield i, f"person_{i}", rng.randint(18, 90), f"city_{rng.randrange(N_CITIES)}"


def gen_edges(n_persons, seed=GRAPH_SEED + 1):
    rng = random.Random(seed)
    for src in range(n_persons):
        out_deg = min(DEGREE_CAP, max(1, int(rng.paretovariate(1.16))))
        fill = max(0, rng.randint(0, 2 * AVG_OUT_DEGREE - 2) - out_deg)
        seen = set()
        for _ in range(out_deg + fill):
            dst = rng.randrange(n_persons)
            if dst != src and dst not in seen:
                seen.add(dst)
                yield src, dst, rng.randint(1990, 2026)


def pick_query_ids(n_persons, n_queries, seed=PICK_SEED):
    rng = random.Random(seed)
    return [rng.randrange(n_persons) for _ in range(n_queries)]


WS_OPTIONS = {"ping_interval": None, "open_timeout": 60}
_DROPPED = ("connectionclosed", "no close frame", "connection closed", "websocketexception", "connectionreset",
            "broken pipe", "not connected", "socket is closed", "eof occurred")


def apply_ws_options():
    import surrealdb.connections.blocking_ws as bws
    orig = bws.ws_sync.connect

    def connect(*a, **kw):
        for k, v in WS_OPTIONS.items():
            kw.setdefault(k, v)
        return orig(*a, **kw)
    bws.ws_sync.connect = connect


class ReconnectingClient:
    """The lane's surreal_common.ReconnectingClient, same logic."""
    def __init__(self, open_fn):
        self._open_fn, self._c, self.reconnects = open_fn, open_fn(), 0

    def __getattr__(self, name):
        attr = getattr(self._c, name)
        if not callable(attr) or name == "close":
            return attr

        def call(*a, **kw):
            try:
                return attr(*a, **kw)
            except Exception as e:  # noqa: BLE001
                if not any(m in f"{e.__class__.__name__}: {e}".lower() for m in _DROPPED):
                    raise
                print(f"RECONNECT on {name}: {e.__class__.__name__}: {e}", file=sys.stderr, flush=True)
                try:
                    self._c.close()
                except Exception:  # noqa: BLE001
                    pass
                self._c = self._open_fn()
                self.reconnects += 1
                return getattr(self._c, name)(*a, **kw)
        return call


def rows(res):
    if isinstance(res, list) and res and isinstance(res[0], dict) and "result" in res[0]:
        res = res[-1]["result"]
    return res if isinstance(res, list) else ([res] if res is not None else [])


_FRIENDS = "array::concat(->knows->person, <-knows<-person)"
_HOP2 = ("array::complement(array::flatten(array::map(" + _FRIENDS + ", |$a| "
         + "array::concat($a->knows->person, $a<-knows<-person))), [$p])")
_HOP3 = ("array::flatten(array::map(" + _FRIENDS + ", |$a| array::complement(array::flatten(array::map("
         + "array::complement(array::concat($a->knows->person, $a<-knows<-person), [id]), |$b| "
         + "array::concat($b->knows->person, $b<-knows<-person))), [$a])))")
READS = {  # copied from l2_graph.SurrealGraph (e49424326e); order is the lane's
    "point": "SELECT name, age FROM ONLY $p",
    "hop1": ("SELECT array::len(" + _FRIENDS + ") AS n, "
             "math::mean(array::concat(->knows->person.age, <-knows<-person.age)) AS a FROM ONLY $p"),
    "hop2": "SELECT array::len(array::distinct(" + _HOP2 + ")) AS n FROM ONLY $p",
    "hop3f": ("SELECT array::len(array::distinct(array::filter(" + _HOP3 + ", |$x| $x.age > "
              + str(HOP3F_MIN_AGE) + "))) AS n FROM ONLY $p"),
}
VISITED = "SELECT array::len(array::distinct(" + _HOP3 + ")) AS n FROM ONLY $p"


READ_MODES = ("all", "warmup", "timed", "timed-nohop3f", "hop3f", "visited", "sleep",
              "warmup-point", "warmup-hop1", "warmup-hop2", "warmup-hop3f")
SLEEP_S = 280  # the full read phase took 277-282 s in the lane-like runs (read phase done ... s)


class Lat:
    """Per-op query latency log: count, max, errors. A timed pass is never cancelled: the budget is checked BETWEEN queries."""
    def __init__(self):
        self.d = {}

    def q(self, db, op, text, params):
        t = time.perf_counter()
        try:
            db.query(text, params)
        except Exception as e:  # noqa: BLE001
            print(f"READ ERROR {op}: {e.__class__.__name__}: {e}", file=sys.stderr, flush=True)
            raise
        finally:
            dt = time.perf_counter() - t
            n, mx, tot = self.d.get(op, (0, 0.0, 0.0))
            self.d[op] = (n + 1, max(mx, dt), tot + dt)
        return dt

    def report(self):
        for op, (n, mx, tot) in self.d.items():
            print(f"latency {op}: n={n} max={mx:.2f}s mean={tot / n:.3f}s", file=sys.stderr, flush=True)


def run_read_phase(db, rid, ids, mode="all"):
    """The lane's OLTP read phase (l2_graph.main, workload oltp), minus timing statistics and digests; mode picks a sub-phase
    (all: everything; warmup: the untimed 1000-id warm-up of all four ops; timed: the cold+warm timed passes of all four ops;
    timed-nohop3f: the same without hop3f; hop3f: the cold+warm timed passes of hop3f only (135 s budget, censored);
    visited: the 20-id hop3_visited probe; sleep: wait SLEEP_S seconds, no read at all)."""
    t0 = time.perf_counter()
    if mode == "sleep":
        time.sleep(SLEEP_S)
        print(f"read phase (sleep) done {time.perf_counter() - t0:.0f}s", file=sys.stderr, flush=True)
        return
    lat = Lat()
    if mode in ("all", "warmup") or mode.startswith("warmup-"):
        only = mode[len("warmup-"):] if mode.startswith("warmup-") else None   # warmup-<op>: only that op of the warm-up, same ids, same cap
        warm = random.Random(PICK_SEED + 1).sample([i for i in range(N_PERSONS) if i not in set(ids)], WARMUP_IDS)
        for op, q in READS.items():
            if only and op != only:
                continue
            cap, o0, n = READ_BUDGET_S * WARMUP_SHARE, time.perf_counter(), 0
            for pid in warm:
                if n and time.perf_counter() - o0 > cap:
                    break
                lat.q(db, "warmup-" + op, q, {"p": rid(pid)}); n += 1
            print(f"warmup {op}: {n} reads", file=sys.stderr, flush=True)
    if mode in ("all", "timed", "timed-nohop3f", "hop3f"):
        ops = {k: v for k, v in READS.items() if (mode != "timed-nohop3f" or k != "hop3f") and (mode != "hop3f" or k == "hop3f")}
        spent, cut = {op: 0.0 for op in ops}, set()
        for prefix in ("cold", "warm"):
            for op, q in ops.items():
                if op in cut:
                    continue
                answered = 0
                for pid in ids:
                    if spent[op] > READ_BUDGET_S:
                        cut.add(op); break
                    spent[op] += lat.q(db, prefix + "-" + op, q, {"p": rid(pid)}); answered += 1
                print(f"{prefix} pass {op}: {answered}/{len(ids)} starts, {spent[op]:.1f}s spent"
                      + (" (censored between queries: no query was cancelled)" if op in cut else ""), file=sys.stderr, flush=True)
    if mode in ("all", "visited"):
        for pid in ids[:VISITED_SAMPLE]:
            lat.q(db, "visited", VISITED, {"p": rid(pid)})
    lat.report()
    print(f"read phase ({mode}) done {time.perf_counter() - t0:.0f}s", file=sys.stderr, flush=True)


def main(url, version, run, oltp_reads="", scans=False, tag=""):
    from surrealdb import RecordID, Surreal
    apply_ws_options()

    def open_():
        c = Surreal(url)
        c.signin({"username": "root", "password": "root"})
        c.use("bench", "bench")
        return c
    db = ReconnectingClient(open_)
    db.query("REMOVE TABLE IF EXISTS knows; REMOVE TABLE IF EXISTS person")
    db.query("DEFINE TABLE person SCHEMALESS; DEFINE TABLE knows TYPE RELATION IN person OUT person SCHEMALESS")
    buf = []
    for i, name, age, city in gen_persons(N_PERSONS):
        buf.append({"id": RecordID("person", i), "pid": i, "name": name, "age": age, "city": city})
        if len(buf) >= INGEST_BATCH:
            db.insert("person", buf); buf = []
    if buf:
        db.insert("person", buf)
    buf = []
    for src, dst, since in gen_edges(N_PERSONS):
        buf.append({"in": RecordID("person", src), "out": RecordID("person", dst), "since": since})
        if len(buf) >= INGEST_BATCH:
            db.insert_relation("knows", buf); buf = []
    if buf:
        db.insert_relation("knows", buf)
    rid = lambda i: RecordID("person", int(i))  # noqa: E731
    ids = pick_query_ids(N_PERSONS, N_Q)
    if oltp_reads:
        run_read_phase(db, rid, ids, oltp_reads)
    t0 = time.perf_counter()
    for w in range(CRUD_OPS):
        n = WRITE_BASE + w
        db.query("BEGIN; CREATE $n SET pid = $nid, name = $name, age = 33, city = 'city_0'; "
                 "RELATE $p->knows->$n SET since = 2026; COMMIT;",
                 {"n": rid(n), "nid": n, "name": f"w{n}", "p": rid(ids[w % len(ids)])})
    persons_w = rows(db.query("SELECT pid FROM person WHERE pid >= $f", {"f": WRITE_BASE}))
    edges_w = rows(db.query("SELECT in.pid AS src, out.pid AS dst FROM knows WHERE out.pid >= $f", {"f": WRITE_BASE}))
    for w in range(CRUD_OPS):
        db.query("UPDATE $p SET age = $a", {"p": rid(WRITE_BASE + w), "a": UPDATE_AGE})
    if scans:
        rows(db.query("SELECT pid, name, age, city FROM person WHERE pid >= $f", {"f": WRITE_BASE}))
        rows(db.query("SELECT in.pid AS src, out.pid AS dst FROM knows WHERE out.pid >= $f", {"f": WRITE_BASE}))
    for w in range(CRUD_OPS):
        db.query("BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;", {"n": rid(WRITE_BASE + w)})
    persons = rows(db.query("SELECT pid FROM person WHERE pid >= $f", {"f": WRITE_BASE}))
    edges = rows(db.query("SELECT in.pid AS src, out.pid AS dst FROM knows WHERE out.pid >= $f", {"f": WRITE_BASE}))
    lp = sorted(r["pid"] for r in persons)
    le = sorted(r["dst"] for r in edges)
    print(f"RESULT version={version} run={run} tag={tag or '-'} written_persons={len(persons_w)} written_edges={len(edges_w)} "
          f"leftover_persons={len(lp)} leftover_edges={len(le)} ids={lp or '-'} edge_dst_ids={le or '-'} "
          f"reconnects={db.reconnects} secs={time.perf_counter() - t0:.1f}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("url"); ap.add_argument("version"); ap.add_argument("run")
    ap.add_argument("--oltp-reads", nargs="?", const="all", default="", choices=READ_MODES); ap.add_argument("--scans", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    main(a.url, a.version, a.run, a.oltp_reads, a.scans, a.tag)
