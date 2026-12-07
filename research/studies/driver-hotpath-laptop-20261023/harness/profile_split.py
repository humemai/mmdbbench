# client-side cProfile of N bound one-row reads through one route, restricted to the timed loop, aggregated by layer.
# C builtins are charged to the layer that CALLED them (their callers in the pstats table); the two socket reads are a separate row (they wait for the server).
# Not a timing result (cProfile slows every Python call): read call counts exactly and time shares as indications only.
# usage: profile_split.py ROUTE [OP=sql.read1] [N=3000] [--top]
import cProfile, pstats, sys, os, collections, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
name = sys.argv[1]; op = sys.argv[2] if len(sys.argv) > 2 else "sql.read1"; N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
r = R.make_route(name); fn = r.ops()[op]
for i in range(500): fn(i)
pr = cProfile.Profile(); pr.enable()
for i in range(N): fn(500 + i)
pr.disable()
st = pstats.Stats(pr)
LAYERS = [
    ("facade (arcadedb_driver/__init__, facade/, errors, _internal)", lambda f: "arcadedb_driver" in f and "_generated" not in f),
    ("generated code (api module, models, types, attrs-generated methods)", lambda f: "_generated" in f or "attrs generated" in f),
    ("httpx", lambda f: "/httpx/" in f),
    ("httpcore", lambda f: "/httpcore/" in f),
    ("h11", lambda f: "/h11/" in f),
    ("requests/urllib3", lambda f: "/requests/" in f or "/urllib3/" in f),
    ("proto_patch (prototype facade)", lambda f: "proto_patch" in f),
    ("stdlib json (loads/dumps wrappers)", lambda f: "/json/" in f),
    ("stdlib http.client/email/socket/others (lean path)", lambda f: "/lib/python3" in f or f.startswith("<frozen") or "/usr/lib" in f),
    ("harness (route lambdas, params)", lambda f: "driver-profile" in f),
]
def layer_of(fname):
    for n, pred in LAYERS:
        if pred(fname):
            return n
    return "other"
LIBS = {"facade (arcadedb_driver/__init__, facade/, errors, _internal)", "generated code (api module, models, types, attrs-generated methods)", "httpx", "httpcore", "h11",
        "requests/urllib3", "proto_patch (prototype facade)", "harness (route lambdas, params)"}
stats = st.stats
memo = {}
def owner(key, seen=()):
    """The library layer a frame belongs to: its own layer when it is library code, otherwise the layer of its busiest caller (stdlib and builtins are charged to the library that called them)."""
    if key in memo:
        return memo[key]
    L = layer_of(key[0])
    if L in LIBS or key in seen:
        memo[key] = L if L in LIBS else "other"
        return memo[key]
    callers = stats[key][4]
    if not callers:
        memo[key] = L
        return L
    best = max(callers.items(), key=lambda kv: kv[1][0] if isinstance(kv[1], tuple) else 0)[0]
    memo[key] = owner(best, seen + (key,)) if best in stats else L
    return memo[key]
agg = collections.OrderedDict((n, [0, 0.0]) for n, _ in LAYERS if n in LIBS); agg["other"] = [0, 0.0]
agg["stdlib json (loads/dumps wrappers)"] = [0, 0.0]
agg["socket recv (waits for the server)"] = [0, 0.0]
agg["stdlib http.client/email/socket (the lean path itself)"] = [0, 0.0]
tot_calls = 0; tot_time = 0.0
for key, (cc, nc, tt, ct, callers) in stats.items():
    fname, line, func = key
    tot_calls += nc; tot_time += tt
    if fname == "~" and ("'recv'" in func or "'recv_into'" in func):
        agg["socket recv (waits for the server)"][0] += nc; agg["socket recv (waits for the server)"][1] += tt; continue
    o = owner(key)
    if o == "other" or (o not in LIBS):
        o = "stdlib http.client/email/socket (the lean path itself)"
    agg[o][0] += nc; agg[o][1] += tt
print("route=%s op=%s N=%d: %.0f function calls per request (total incl. builtins), cProfile tottime %.0f us per request" % (name, op, N, tot_calls / N, tot_time / N * 1e6))
print("| layer | calls per request | share of calls | tottime per request (us, cProfile-inflated) | share of time |")
print("|---|---|---|---|---|")
for n, (c, t) in agg.items():
    if c:
        print("| %s | %.0f | %.0f%% | %.1f | %.0f%% |" % (n, c / N, 100 * c / tot_calls, t / N * 1e6, 100 * t / tot_time))
if "--top" in sys.argv:
    s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(25)
    print("\n".join(s.getvalue().splitlines()[:50]))
r.close()
