"""SurrealDB 3.3.4 (RocksDB): acknowledged `BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;` leaves records and edges behind after a read warm-up.

Starts nothing: connects to a fresh SurrealDB server. Start one per run (exact command, v3.3.4 amd64 by digest):

  docker run -d --rm --name surreal334 -p 127.0.0.1:8000:8000 --memory 4g --memory-swap 4g --shm-size 4g --cpuset-cpus 8-11 \
    surrealdb/surrealdb@sha256:0d25256bbbe25235beb0ae8d785065fbafade32169956c5b468daebc67de31df \
    start --user root --pass root --log info "rocksdb:/tmp/surreal/db?sync=never"

  (comparison, v3.2.4: surrealdb/surrealdb@sha256:6a5002363ff5b000b72a55f985203e951e3175e578002954b0e38f113e48a698, same arguments;
   --cpuset-cpus 8-11 = 4 cores on our machine, use any 4 cores; wait for "Started web server" in `docker logs`.)

Run (client: python surrealdb==2.0.0, the only dependency):

  uv run --no-project --with surrealdb==2.0.0 python -I standalone_repro.py ws://127.0.0.1:8000/rpc 3.3.4 1 [--reads point,hop1,hop2,hop3f]

Steps: (1) load 2,000 `person` records and about 40,000 `knows` edges; (2) read warm-up: the listed read queries over 1,000 person ids, each query
kind capped at 33.75 s by not starting new ids (nothing is cancelled); (3) 1,000 x `BEGIN; CREATE $n ...; RELATE $p->knows->$n ...; COMMIT;`;
(4) 1,000 x `UPDATE $n SET age = 44`; (5) 1,000 x `BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;`; (6) count what is left of the created ids.
Expected: 0 persons and 0 edges left. Prints one line starting with RESULT; exit code 0 if the run completed (leftovers are data, not an error).
Use a fresh server container for every run: the effect appears in some runs, not all (see the issue for the rates).
"""
import random
import sys
import time

N_PERSONS, N_CITIES, AVG_OUT_DEGREE, DEGREE_CAP = 2_000, 100, 20, 1000
GRAPH_SEED, PICK_SEED, N_PICKS, WARMUP_IDS, WARMUP_CAP_S = 20260708, 777, 50, 1000, 135.0 * 0.25
OPS, WRITE_BASE, BATCH = 1000, 10_000_000, 5_000

_FRIENDS = "array::concat(->knows->person, <-knows<-person)"
_HOP2 = ("array::complement(array::flatten(array::map(" + _FRIENDS + ", |$a| "
         + "array::concat($a->knows->person, $a<-knows<-person))), [$p])")
_HOP3 = ("array::flatten(array::map(" + _FRIENDS + ", |$a| array::complement(array::flatten(array::map("
         + "array::complement(array::concat($a->knows->person, $a<-knows<-person), [id]), |$b| "
         + "array::concat($b->knows->person, $b<-knows<-person))), [$a])))")
READS = {
    "point": "SELECT name, age FROM ONLY $p",
    "hop1": ("SELECT array::len(" + _FRIENDS + ") AS n, "
             "math::mean(array::concat(->knows->person.age, <-knows<-person.age)) AS a FROM ONLY $p"),
    "hop2": "SELECT array::len(array::distinct(" + _HOP2 + ")) AS n FROM ONLY $p",
    "hop3f": ("SELECT array::len(array::distinct(array::filter(" + _HOP3 + ", |$x| $x.age > 41))) AS n FROM ONLY $p"),
}


def gen_edges():
    rng = random.Random(GRAPH_SEED + 1)
    for src in range(N_PERSONS):
        out_deg = min(DEGREE_CAP, max(1, int(rng.paretovariate(1.16))))
        fill = max(0, rng.randint(0, 2 * AVG_OUT_DEGREE - 2) - out_deg)
        seen = set()
        for _ in range(out_deg + fill):
            dst = rng.randrange(N_PERSONS)
            if dst != src and dst not in seen:
                seen.add(dst)
                yield src, dst, rng.randint(1990, 2026)


def rows(res):
    return res if isinstance(res, list) else ([res] if res is not None else [])


def main(url, version, run, reads):
    import surrealdb.connections.blocking_ws as bws
    from surrealdb import RecordID, Surreal
    orig = bws.ws_sync.connect   # websocket options only: no keep-alive pings, 60 s open timeout
    bws.ws_sync.connect = lambda *a, **kw: orig(*a, **{"ping_interval": None, "open_timeout": 60, **kw})
    db = Surreal(url)
    db.signin({"username": "root", "password": "root"})
    db.use("bench", "bench")
    db.query("DEFINE TABLE person SCHEMALESS; DEFINE TABLE knows TYPE RELATION IN person OUT person SCHEMALESS")
    rng = random.Random(GRAPH_SEED)
    db.insert("person", [{"id": RecordID("person", i), "pid": i, "name": f"person_{i}", "age": rng.randint(18, 90),
                          "city": f"city_{rng.randrange(N_CITIES)}"} for i in range(N_PERSONS)])
    buf, n_edges = [], 0
    for src, dst, since in gen_edges():
        buf.append({"in": RecordID("person", src), "out": RecordID("person", dst), "since": since}); n_edges += 1
        if len(buf) >= BATCH:
            db.insert_relation("knows", buf); buf = []
    if buf:
        db.insert_relation("knows", buf)
    rid = lambda i: RecordID("person", int(i))  # noqa: E731
    r = random.Random(PICK_SEED); picks = [r.randrange(N_PERSONS) for _ in range(N_PICKS)]
    warm = random.Random(PICK_SEED + 1).sample([i for i in range(N_PERSONS) if i not in set(picks)], WARMUP_IDS)
    t0 = time.perf_counter()
    for op in reads:
        o0, n = time.perf_counter(), 0
        for pid in warm:
            if n and time.perf_counter() - o0 > WARMUP_CAP_S:
                break
            db.query(READS[op], {"p": rid(pid)}); n += 1
        print(f"warm-up {op}: {n} reads in {time.perf_counter() - o0:.1f}s", file=sys.stderr, flush=True)
    t1 = time.perf_counter()
    for w in range(OPS):
        n = WRITE_BASE + w
        db.query("BEGIN; CREATE $n SET pid = $nid, name = $name, age = 33, city = 'city_0'; RELATE $p->knows->$n SET since = 2026; COMMIT;",
                 {"n": rid(n), "nid": n, "name": f"w{n}", "p": rid(picks[w % N_PICKS])})
    for w in range(OPS):
        db.query("UPDATE $n SET age = 44", {"n": rid(WRITE_BASE + w)})
    written = len(rows(db.query("SELECT pid FROM person WHERE pid >= $f", {"f": WRITE_BASE})))
    for w in range(OPS):
        db.query("BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;", {"n": rid(WRITE_BASE + w)})
    lp = sorted(x["pid"] for x in rows(db.query("SELECT pid FROM person WHERE pid >= $f", {"f": WRITE_BASE})))
    le = sorted(x["dst"] for x in rows(db.query("SELECT out.pid AS dst FROM knows WHERE out.pid >= $f", {"f": WRITE_BASE})))
    print(f"RESULT version={version} run={run} reads={','.join(reads) or '-'} edges_loaded={n_edges} persons_created={written} "
          f"leftover_persons={len(lp)} leftover_edges={len(le)} ids={lp or '-'} edge_dst_ids={le or '-'} "
          f"warmup_secs={t1 - t0:.1f} write_secs={time.perf_counter() - t1:.1f}", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    reads = ["point", "hop1", "hop2", "hop3f"]
    if "--reads" in a:
        i = a.index("--reads"); reads = [x for x in a[i + 1].split(",") if x]; del a[i:i + 2]
    assert len(a) == 3 and all(x in READS for x in reads), "usage: standalone_repro.py URL VERSION RUN [--reads point,hop1,hop2,hop3f]"
    main(a[0], a[1], a[2], reads)
