# REMOVE WHEN: the footprint numbers are in the bindings docs and the disk-overhead issue is filed or dropped (see README).
# cell.py MODE ARM N DBDIR   one process, one phase of one cell. Prints progress to stderr and exactly one line "RESULT {json}" to stdout.
# MODE: load (create, load, close) | query (fresh process: open, 100 hybrid queries, close) | compact (open, COMPACT INDEX *, close)
# ARM : jvm-default jvm-2g jvm-512m native-default native-xms512m ladybug sqlite
# Same data everywhere: entity i has a seeded 1024-d unit vector, 3 edges to earlier entities (deterministic), see gen_*.
import sys, os, re, json, time, traceback
import numpy as np

MODE, ARM, N, DB = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
D, SEED, TX, NQ, K = 1024, 20261024, 100, 100, 10
KINDS = ["person", "place", "event", "topic"]; RT = ["knows", "at", "about", "mentions"]


def status(field):
    for line in open("/proc/self/status"):
        if line.startswith(field + ":"): return int(line.split()[1]) // 1024  # MiB
def reset_hwm():
    with open("/proc/self/clear_refs", "w") as f: f.write("5")


def vec_block(b):  # entities 100*b .. 100*b+99, shape (100, D) float32, unit length
    x = np.random.default_rng([SEED, b]).standard_normal((TX, D), dtype=np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)
def emb(i): return vec_block(i // TX)[i % TX]
def key(i): return f"e{i:07d}"
def ets(i): return 1_700_000_000_000 + i * 1000
def targets(i): return [((i * 2654435761) >> (8 * k)) % i for k in range(3)] if i > 0 else []
def probes(): return [int(p) for p in np.random.default_rng([SEED, 999999]).integers(1, N, NQ)]


def du(path):
    """allocated and apparent bytes of every file under path, grouped by kind"""
    groups, alloc, app = {}, 0, 0
    if os.path.isfile(path): paths = [path]
    else: paths = [os.path.join(r, f) for r, _, fs in os.walk(path) for f in fs]
    for p in paths:
        try: st = os.stat(p)
        except OSError: continue
        a, s = st.st_blocks * 512, st.st_size
        g = re.sub(r"\d+", "#", os.path.basename(p))
        g = re.sub(r"(Entity|REL|Rel)_#", r"\1_#", g)
        groups[g] = groups.get(g, 0) + a; alloc += a; app += s
    return {"alloc": alloc, "apparent": app, "groups": groups}


R = {"mode": MODE, "arm": ARM, "n": N}
t_start = time.time()


def finish(status_="ok"):
    R["status"] = status_; R["wall_s"] = round(time.time() - t_start, 1)
    R["rss_end_mib"] = status("VmRSS"); R["hwm_mib"] = status("VmHWM")
    print("RESULT " + json.dumps(R), flush=True)


def log(m): print(f"[{ARM} n={N} {MODE} {time.time() - t_start:7.1f}s rss={status('VmRSS')}M hwm={status('VmHWM')}M] {m}", file=sys.stderr, flush=True)


# ------------------------------------------------------------------ ArcadeDB (jvm and native wheels)
def arcade():
    jvm = ARM.startswith("jvm")
    if jvm:
        import arcadedb_embedded as a
    else:
        import arcadedb_native as a
    R["wheel"] = a.__version__
    f32 = a.to_java_float_array  # documented way to bind a float32 vector (docs/guide/vectors.md)
    kw = {}
    if ARM == "jvm-2g": kw = {"heap_size": "2g"}
    elif ARM == "jvm-512m": kw = {"heap_size": "512m"}
    elif ARM == "native-xms512m": kw = {"jvm_args": "-Xms512m"}
    R["rss_import_mib"] = status("VmRSS")
    opener = a.create_database if MODE == "load" else a.open_database
    db = opener(DB, jvm_kwargs=kw) if kw else opener(DB)
    try:
        import jpype
        S = jpype.JClass("java.lang.System"); RT_ = jpype.JClass("java.lang.Runtime").getRuntime()
        R["runtime"] = f"{S.getProperty('java.vm.name')} {S.getProperty('java.vm.version')}"
        R["java_max_heap_mib"] = int(RT_.maxMemory()) // 2**20
    except Exception as e:
        R["runtime"] = f"native-isolate ({getattr(a, 'NATIVE_IMAGE', '?')})"; R["runtime_probe"] = f"{type(e).__name__}"
    R["rss_open_mib"] = status("VmRSS"); log("opened")
    if MODE == "load":
        for s in ("CREATE VERTEX TYPE Entity", "CREATE PROPERTY Entity.key STRING", "CREATE PROPERTY Entity.name STRING",
                  "CREATE PROPERTY Entity.kind STRING", "CREATE PROPERTY Entity.ts LONG", "CREATE PROPERTY Entity.embedding ARRAY_OF_FLOATS",
                  "CREATE EDGE TYPE REL", "CREATE PROPERTY REL.rtype STRING", "CREATE PROPERTY REL.ts LONG",
                  "CREATE INDEX ON Entity (key) UNIQUE",
                  'CREATE INDEX ON Entity (embedding) LSM_VECTOR METADATA {"dimensions": %d, "similarity": "COSINE"}' % D):
            db.command("sql", s)
        R["rss_schema_mib"] = status("VmRSS"); log("schema + indexes created")
        t0 = time.time()
        for b in range(N // TX + (N % TX > 0)):
            vb = vec_block(b)
            with db.transaction():
                for j in range(min(TX, N - b * TX)):
                    i = b * TX + j
                    db.command("sql", "CREATE VERTEX Entity SET key=?, name=?, kind=?, ts=?, embedding=?",
                               key(i), f"entity {i}", KINDS[i % 4], ets(i), f32(vb[j].tolist()))
                    for k, t in enumerate(targets(i)):
                        db.command("sql", "CREATE EDGE REL FROM (SELECT FROM Entity WHERE key=?) TO (SELECT FROM Entity WHERE key=?) SET rtype=?, ts=?",
                                   key(i), key(t), RT[(i + k) % 4], ets(i))
            if b % max(1, (N // TX) // 10) == 0: log(f"loaded {(b + 1) * TX}")
        R["load_s_untimed_info"] = round(time.time() - t0, 1)  # information only, no speed claim
        R["peak_load_mib"] = status("VmHWM"); R["rss_after_load_mib"] = status("VmRSS")
        R["n_vertices"] = db.query("sql", "SELECT count(*) AS c FROM Entity").first().get("c")
        R["n_edges"] = db.query("sql", "SELECT count(*) AS c FROM REL").first().get("c")
        R["disk_after_load_open"] = du(DB); log("loaded")
        db.close(); R["disk_after_close"] = du(DB); R["rss_after_close_mib"] = status("VmRSS")
    elif MODE == "query":
        reset_hwm(); log("query phase")
        bad = 0; rows_ok = 0; top1_ok = 0
        for p in probes():
            r = db.query("sql", "SELECT key, out('REL').key AS nbrs FROM (SELECT expand(record) FROM (SELECT expand(vectorNeighbors('Entity[embedding]', ?, %d))))" % K, f32(emb(p).tolist())).to_list()
            keys = [x["key"] for x in r]
            ok = len(r) == K and keys[0] == key(p) and all(sorted(x["nbrs"] or []) == sorted(key(t) for t in targets(int(x["key"][1:]))) for x in r)
            r2 = db.query("sql", "SELECT expand(out('REL')) FROM Entity WHERE key = ?", key(p)).to_list()
            ok2 = sorted(x["key"] for x in r2) == sorted(key(t) for t in targets(p))
            rows_ok += (len(r) == K); top1_ok += (bool(keys) and keys[0] == key(p)); bad += (not (ok and ok2))
        R["queries"] = NQ; R["q_wrong"] = bad; R["q_rows_eq_10"] = rows_ok; R["q_top1_is_probe"] = top1_ok
        R["peak_query_mib"] = status("VmHWM"); R["rss_after_query_mib"] = status("VmRSS")
        R["disk_after_query_open"] = du(DB)
        db.close(); R["disk_after_query_close"] = du(DB)
    elif MODE == "compact":
        R["disk_before"] = du(DB)
        t0 = time.time(); db.command("sql", "COMPACT INDEX *"); R["compact_s"] = round(time.time() - t0, 1)
        db.close(); R["disk_after_compact"] = du(DB)
    finish()


# ------------------------------------------------------------------ LadybugDB
def ladybug():
    import ladybug as lb
    R["wheel"] = "ladybug " + getattr(lb, "__version__", "?"); R["runtime"] = "native (ladybug)"; R["rss_import_mib"] = status("VmRSS")
    db = lb.Database(DB); conn = lb.Connection(db); R["rss_open_mib"] = status("VmRSS")
    if MODE == "load":
        conn.execute(f"CREATE NODE TABLE Entity(key STRING PRIMARY KEY, name STRING, kind STRING, ts INT64, embedding FLOAT[{D}])")
        conn.execute("CREATE REL TABLE REL(FROM Entity TO Entity, rtype STRING, ts INT64)")
        for b in range(N // TX + (N % TX > 0)):
            vb = vec_block(b); conn.execute("BEGIN TRANSACTION")
            for j in range(min(TX, N - b * TX)):
                i = b * TX + j
                conn.execute("CREATE (:Entity {key:$k, name:$n, kind:$kd, ts:$ts, embedding:$e})",
                             {"k": key(i), "n": f"entity {i}", "kd": KINDS[i % 4], "ts": ets(i), "e": vb[j].tolist()})
                for k, t in enumerate(targets(i)):
                    conn.execute("MATCH (a:Entity {key:$a}), (b:Entity {key:$b}) CREATE (a)-[:REL {rtype:$r, ts:$ts}]->(b)",
                                 {"a": key(i), "b": key(t), "r": RT[(i + k) % 4], "ts": ets(i)})
            conn.execute("COMMIT")
            if b % max(1, (N // TX) // 10) == 0: log(f"loaded {(b + 1) * TX}")
        try:
            conn.execute("INSTALL VECTOR"); conn.execute("LOAD VECTOR")
            conn.execute("CALL CREATE_VECTOR_INDEX('Entity', 'emb_idx', 'embedding')"); R["vector_index"] = "hnsw"
        except Exception as e: R["vector_index"] = f"none: {type(e).__name__}: {str(e)[:150]}"
        R["peak_load_mib"] = status("VmHWM"); R["rss_after_load_mib"] = status("VmRSS"); R["disk_after_load_open"] = du(DB)
        del conn; del db; import gc; gc.collect(); R["disk_after_close"] = du(DB); R["rss_after_close_mib"] = status("VmRSS")
    else:
        reset_hwm(); bad = 0; rows_ok = 0; top1_ok = 0
        try:
            conn.execute("LOAD VECTOR")
            conn.execute("CALL QUERY_VECTOR_INDEX('Entity','emb_idx',$q,1) RETURN node.key", {"q": emb(1).tolist()}).get_all(); how = "hnsw"
        except Exception: how = "brute"
        R["vector_query"] = how
        for p in probes():
            q = emb(p).tolist()
            if how == "hnsw":
                top = conn.execute(f"CALL QUERY_VECTOR_INDEX('Entity','emb_idx',$q,{K}) RETURN node.key, distance ORDER BY distance", {"q": q}).get_all()
            else:
                top = conn.execute(f"MATCH (n:Entity) RETURN n.key, array_cosine_similarity(n.embedding, $q) AS s ORDER BY s DESC LIMIT {K}", {"q": q}).get_all()
            keys = [x[0] for x in top]
            hop = {}
            for kk, mm in conn.execute("MATCH (n:Entity)-[:REL]->(m:Entity) WHERE n.key IN $ks RETURN n.key, m.key", {"ks": keys}).get_all(): hop.setdefault(kk, []).append(mm)
            rs = top
            ok = len(rs) == K and keys[0] == key(p) and all(sorted(hop.get(x[0], [])) == sorted(key(t) for t in targets(int(x[0][1:]))) for x in rs)
            r2 = conn.execute("MATCH (n:Entity {key:$k})-[:REL]->(m:Entity) RETURN m.key", {"k": key(p)}).get_all()
            ok2 = sorted(x[0] for x in r2) == sorted(key(t) for t in targets(p))
            rows_ok += (len(rs) == K); top1_ok += (bool(keys) and keys[0] == key(p)); bad += (not (ok and ok2))
        R.update(queries=NQ, q_wrong=bad, q_rows_eq_10=rows_ok, q_top1_is_probe=top1_ok, peak_query_mib=status("VmHWM"), rss_after_query_mib=status("VmRSS"), disk_after_query_open=du(DB))
    finish()


# ------------------------------------------------------------------ SQLite + sqlite-vec
def sqlite():
    import sqlite3, sqlite_vec
    R["wheel"] = f"sqlite {sqlite3.sqlite_version} + sqlite-vec {sqlite_vec.__version__ if hasattr(sqlite_vec, '__version__') else '?'}"; R["runtime"] = "native (sqlite)"
    R["rss_import_mib"] = status("VmRSS")
    c = sqlite3.connect(DB); c.enable_load_extension(True); sqlite_vec.load(c); c.enable_load_extension(False); R["rss_open_mib"] = status("VmRSS")
    if MODE == "load":
        c.executescript("CREATE TABLE entity(id INTEGER PRIMARY KEY, key TEXT UNIQUE, name TEXT, kind TEXT, ts INTEGER);"
                        "CREATE TABLE rel(src INTEGER, dst INTEGER, rtype TEXT, ts INTEGER); CREATE INDEX rel_src ON rel(src);"
                        f"CREATE VIRTUAL TABLE vec USING vec0(embedding float[{D}] distance_metric=cosine);")
        for b in range(N // TX + (N % TX > 0)):
            vb = vec_block(b)
            with c:
                for j in range(min(TX, N - b * TX)):
                    i = b * TX + j
                    c.execute("INSERT INTO entity VALUES (?,?,?,?,?)", (i + 1, key(i), f"entity {i}", KINDS[i % 4], ets(i)))
                    c.execute("INSERT INTO vec(rowid, embedding) VALUES (?,?)", (i + 1, sqlite_vec.serialize_float32(vb[j].tolist())))
                    for k, t in enumerate(targets(i)): c.execute("INSERT INTO rel VALUES (?,?,?,?)", (i + 1, t + 1, RT[(i + k) % 4], ets(i)))
            if b % max(1, (N // TX) // 10) == 0: log(f"loaded {(b + 1) * TX}")
        R["vector_index"] = "none (vec0 brute force)"
        R["peak_load_mib"] = status("VmHWM"); R["rss_after_load_mib"] = status("VmRSS"); R["disk_after_load_open"] = du(DB)
        c.close(); R["disk_after_close"] = du(DB); R["rss_after_close_mib"] = status("VmRSS")
    else:
        reset_hwm(); bad = 0; rows_ok = 0; top1_ok = 0
        for p in probes():
            q = sqlite_vec.serialize_float32(emb(p).tolist())
            rs = c.execute("SELECT e.key, v.distance, e.id FROM (SELECT rowid, distance FROM vec WHERE embedding MATCH ? AND k=?) v JOIN entity e ON e.id = v.rowid ORDER BY v.distance", (q, K)).fetchall()
            nb = lambda eid: sorted(r[0] for r in c.execute("SELECT e2.key FROM rel JOIN entity e2 ON e2.id = rel.dst WHERE rel.src=?", (eid,)))
            keys = [x[0] for x in rs]
            ok = len(rs) == K and keys[0] == key(p) and all(nb(x[2]) == sorted(key(t) for t in targets(int(x[0][1:]))) for x in rs)
            r2 = c.execute("SELECT e2.key FROM entity e JOIN rel ON rel.src=e.id JOIN entity e2 ON e2.id=rel.dst WHERE e.key=?", (key(p),)).fetchall()
            ok2 = sorted(x[0] for x in r2) == sorted(key(t) for t in targets(p))
            rows_ok += (len(rs) == K); top1_ok += (bool(keys) and keys[0] == key(p)); bad += (not (ok and ok2))
        R.update(queries=NQ, q_wrong=bad, q_rows_eq_10=rows_ok, q_top1_is_probe=top1_ok, peak_query_mib=status("VmHWM"), rss_after_query_mib=status("VmRSS"), disk_after_query_open=du(DB))
    finish()


try:
    {"ladybug": ladybug, "sqlite": sqlite}.get(ARM, arcade)()
except BaseException as e:
    traceback.print_exc()
    R["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    finish("oom" if "OutOfMemory" in repr(e) else "error")
    sys.exit(0 if "OutOfMemory" in repr(e) else 1)
