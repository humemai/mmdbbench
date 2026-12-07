"""Where does the Graph Analytical View's gain go on property-reading Cypher aggregations?

Synthetic persons+KNOWS graph from the benchmark's own generator, loaded with GraphBatch; the view created exactly
as the graph lane creates it (PROPERTIES (id, name, age, city) EDGE PROPERTIES (since), UPDATE MODE OFF). Each query
is timed with the view READY and after DROP, same database, answers compared.

    uv run python gav_probe.py <n_persons> <reps>
"""
import os, shutil, statistics, sys, tempfile, time
sys.path.insert(0, os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/benchmarks/experiments"))
from graph_common import gen_persons, gen_edges  # noqa: E402
import arcadedb_embedded as arcadedb  # noqa: E402

N, REPS = int(sys.argv[1]), int(sys.argv[2])
MODE = sys.argv[3] if len(sys.argv) > 3 else "time"
Q = {
    "top_degree (no property)": "MATCH (p:Person)-[:KNOWS]->(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 10",
    "same_city_edges (city x2)": "MATCH (a:Person)-[:KNOWS]->(b:Person) WHERE a.city = b.city RETURN a.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10",
    "friend_age_by_city (city+age)": "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN p.city AS c, avg(f.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10",
    "control: city only": "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN p.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10",
    "control: far age only": "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN avg(f.age) AS a, count(*) AS n",
    "rewrite: p.city once per p": "MATCH (p:Person) WITH p, p.city AS c MATCH (p)-[:KNOWS]->(f:Person) RETURN c, avg(f.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10",
    "control: far id only": "MATCH (p:Person)-[:KNOWS]->(f:Person) RETURN sum(f.id) AS s, count(*) AS n",
}
d = tempfile.mkdtemp(prefix="gav-", dir=os.path.expanduser("~/gavprobe"))
db = arcadedb.create_database(os.path.join(d, "db"))
for ddl in ("CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id LONG", "CREATE PROPERTY Person.name STRING",
            "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.city STRING", "CREATE INDEX ON Person (id) UNIQUE",
            "CREATE EDGE TYPE KNOWS", "CREATE PROPERTY KNOWS.since INTEGER"):
    db.command("sql", ddl)
persons = [{"id": i, "name": n, "age": a, "city": c} for i, n, a, c in gen_persons(N)]
edges = list(gen_edges(N))
t = time.perf_counter()
rid = {}
with db.graph_batch(use_wal=True, expected_edge_count=len(edges)) as gb:
    for s in range(0, len(persons), 5000):
        ch = persons[s:s + 5000]
        for p, r in zip(ch, gb.create_vertices("Person", ch)):
            rid[p["id"]] = r
    for s in range(0, len(edges), 5000):
        ch = edges[s:s + 5000]
        gb.new_edges([rid[a] for a, _, _ in ch], "KNOWS", [rid[b] for _, b, _ in ch], [{"since": x} for _, _, x in ch])
print(f"LOAD {N:,} persons, {len(edges):,} edges in {time.perf_counter() - t:.1f} s, engine {arcadedb.__version__}", flush=True)


def answer(q):
    return [tuple(round(v, 6) if isinstance(v, float) else v for v in r.to_dict().values()) for r in db.query("opencypher", q)]


def timed(q):
    answer(q)
    ts = []
    for _ in range(REPS):
        s = time.perf_counter(); answer(q); ts.append((time.perf_counter() - s) * 1000)
    return statistics.median(ts), answer(q)


def build_view():
    s = time.perf_counter()
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW probe_gav VERTEX TYPES (Person) EDGE TYPES (KNOWS) "
                      "PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF")
    while True:
        st = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'probe_gav'").to_list()
        if st and str(st[0].get("status")).upper() == "READY":
            return time.perf_counter() - s
        time.sleep(0.05)


def jfr(label, keys, seconds):
    """Sample the engine while it repeats the chosen queries; top self frames and top engine frames per query."""
    import jpype
    Recording, Configuration = jpype.JClass("jdk.jfr.Recording"), jpype.JClass("jdk.jfr.Configuration")
    for k in keys:
        rec = Recording(Configuration.getConfiguration("profile"))
        rec.start()
        t = time.perf_counter(); n = 0
        while time.perf_counter() - t < seconds:
            answer(Q[k]); n += 1
        rec.stop()
        out = os.path.expanduser(f"~/gavprobe/{label}-{k.split()[-1].strip("()").replace(":", "")}.jfr")
        rec.dump(jpype.JClass("java.nio.file.Path").of(out)); rec.close()
        print(f"JFR {label} {k}: {n} runs in {seconds} s -> {out}", flush=True)
        summarize(out)


def summarize(path, top=18):
    """Self (top-of-stack) and inclusive counts over jdk.ExecutionSample, read in-process (the laptop JDK has no jfr tool)."""
    import collections, jpype
    RF = jpype.JClass("jdk.jfr.consumer.RecordingFile")
    self_c, incl = collections.Counter(), collections.Counter()
    total = 0
    for e in RF.readAllEvents(jpype.JClass("java.nio.file.Path").of(path)):
        if str(e.getEventType().getName()) != "jdk.ExecutionSample" or e.getStackTrace() is None:
            continue
        frames = list(e.getStackTrace().getFrames())
        names = [(str(f.getMethod().getType().getName()), str(f.getMethod().getName())) for f in frames]
        if not names or not any("arcadedb" in t for t, _ in names):
            continue
        fr = [f"{t.split('.')[-1]}.{m}" for t, m in names]
        total += 1
        self_c[fr[0]] += 1
        for m in set(fr):
            incl[m] += 1
    print(f"  samples in engine: {total}")
    print("  SELF:  " + "; ".join(f"{m} {100 * c / total:.0f}%" for m, c in self_c.most_common(top)))
    print("  INCL:  " + "; ".join(f"{m} {100 * c / total:.0f}%" for m, c in incl.most_common(40)))


def plan(k):
    rows = db.query("opencypher", "PROFILE " + Q[k]).to_list()
    return rows


if MODE == "jfr":
    keys = ["control: city only", "control: far age only", "friend_age_by_city (city+age)"]
    jfr("noview", keys, 20)
    build_view()
    jfr("view", keys, 20)
    db.close(); shutil.rmtree(d); sys.exit()
if MODE == "profile":
    build_view()
    for k in Q:
        print(f"PROFILE {k}")
        rs = db.query("opencypher", "PROFILE " + Q[k])
        rs.to_list()
        p = rs._java_result_set.getExecutionPlan()
        print(p.get().prettyPrint(0, 2) if p.isPresent() else "no plan")
    db.close(); shutil.rmtree(d); sys.exit()

no_view = {k: timed(q) for k, q in Q.items()}
build_s = build_view()
with_view = {k: timed(q) for k, q in Q.items()}
print(f"VIEW built in {build_s:.2f} s")
for k in Q:
    (a, ans_a), (b, ans_b) = no_view[k], with_view[k]
    print(f"RESULT {k:32s} no view {a:9.1f} ms  view {b:9.1f} ms  gain {a / b:5.2f}x  answers identical {ans_a == ans_b}", flush=True)
db.close(); shutil.rmtree(d)
