# client-side cProfile of 3,000 bound one-row SQL reads through one route (not a timing result: profiling slows everything; read the shares only)
import cProfile, pstats, sys, os, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
name = sys.argv[1]
r = R.make_route(name); fn = r.ops()["sql.read1"]
for i in range(500): fn(i)
pr = cProfile.Profile(); pr.enable()
for i in range(3000): fn(500 + i)
pr.disable()
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(14); print(name); print("\n".join(s.getvalue().splitlines()[:34]))
# connection state
try:
    c = r.srv.raw.get_httpx_client(); print("pool connections:", c._transport._pool.connections)
except Exception as e:
    try:
        c = r.srv.raw.get_async_httpx_client(); print("pool connections:", c._transport._pool.connections)
    except Exception as e2: print("n/a", e2)
r.close()
