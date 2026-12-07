# cProfile of N awaited one-row reads through an async route inside ONE running loop (the timed shape of client_run.py), aggregated by layer; usage: profile_async.py ROUTE [N=3000]
import cProfile, pstats, sys, os, collections, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
name = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
r = R.make_route(name); afn = r.aops()["sql.read1"]
async def run(a, b):
    for i in range(a, b): await afn(i)
r.loop.run_until_complete(run(0, 500))
pr = cProfile.Profile()
async def timed():
    pr.enable(); await run(500, 500 + N); pr.disable()
r.loop.run_until_complete(timed())
st = pstats.Stats(pr).stats
LAY = [("facade/generated (arcadedb_driver)", "arcadedb_driver"), ("httpx", "/httpx/"), ("httpcore", "/httpcore/"), ("h11", "/h11/"), ("anyio/sniffio", "/anyio/"), ("anyio/sniffio", "/sniffio/"), ("asyncio (loop, tasks, selectors)", "/asyncio/"), ("asyncio (loop, tasks, selectors)", "/selectors.py"), ("harness", "driver-profile")]
def lay(f):
    for n, p in LAY:
        if p in f: return n
    return None
memo = {}
def owner(key, seen=()):
    if key in memo: return memo[key]
    L = lay(key[0])
    if L or key in seen: return L or "other"
    callers = st[key][4]
    if not callers: return "other (stdlib/builtins, unattributed)"
    best = max(callers.items(), key=lambda kv: kv[1][0])[0]
    memo[key] = owner(best, seen + (key,)) if best in st else "other (stdlib/builtins, unattributed)"
    return memo[key]
agg = collections.defaultdict(lambda: [0, 0.0]); tot = 0; tt_all = 0.0
for key, (cc, nc, tt, ct, callers) in st.items():
    tot += nc; tt_all += tt
    if key[0] == "~" and ("recv" in key[2] or "select" in key[2] or "poll" in key[2] or "epoll" in key[2]):
        agg["socket recv / selector wait (server wait)"][0] += nc; agg["socket recv / selector wait (server wait)"][1] += tt; continue
    o = owner(key); agg[o][0] += nc; agg[o][1] += tt
print("route=%s sql.read1 awaited in one loop, N=%d: %.0f function calls per request, cProfile tottime %.0f us per request" % (name, N, tot / N, tt_all / N * 1e6))
print("| layer | calls per request | share of calls | tottime per request (us, cProfile-inflated) |"); print("|---|---|---|---|")
for n, (c, t) in sorted(agg.items(), key=lambda kv: -kv[1][0]):
    print("| %s | %.0f | %.0f%% | %.1f |" % (n, c / N, 100 * c / tot, t / N * 1e6))
r.close()
