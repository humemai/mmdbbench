# cumulative calls and cProfile time per named phase for the shipped driver's sql.read1 (restricted to the timed loop). usage: profile_tree.py [N=3000]
import cProfile, pstats, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
r = R.make_route("off_http"); fn = r.ops()["sql.read1"]
for i in range(500): fn(i)
pr = cProfile.Profile(); pr.enable()
for i in range(N): fn(500 + i)
pr.disable()
st = pstats.Stats(pr)
want = [
 ("ArcadeDBDatabase.query", "__init__.py", "query"),
 ("  build_query_request", "data.py", "build_query_request"),
 ("  execute_query_post.sync_detailed", "execute_query_post.py", "sync_detailed"),
 ("    _get_kwargs (to_dict, quote, headers)", "execute_query_post.py", "_get_kwargs"),
 ("    httpx.Client.request", "_client.py", "request"),
 ("      Client.build_request", "_client.py", "build_request"),
 ("        _merge_url", "_client.py", "_merge_url"),
 ("        Request.__init__", "_models.py", "__init__"),
 ("        encode_request/encode_json", "_content.py", "encode_request"),
 ("      Client.send", "_client.py", "send"),
 ("        _send_handling_auth", "_client.py", "_send_handling_auth"),
 ("        _send_handling_redirects", "_client.py", "_send_handling_redirects"),
 ("        _send_single_request", "_client.py", "_send_single_request"),
 ("          HTTPTransport.handle_request", "default.py", "handle_request"),
 ("            ConnectionPool.handle_request (httpcore)", "connection_pool.py", "handle_request"),
 ("            Http11Connection.handle_request", "http11.py", "handle_request"),
 ("              _send_request_headers", "http11.py", "_send_request_headers"),
 ("              _receive_response_headers", "http11.py", "_receive_response_headers"),
 ("              _receive_event / h11 next_event", "http11.py", "_receive_event"),
 ("      response.read / iter_bytes (body)", "_models.py", "read"),
 ("      Response.json", "_models.py", "json"),
 ("    _parse_response (QueryResponse.from_dict)", "execute_query_post.py", "_parse_response"),
 ("    _build_response", "execute_query_post.py", "_build_response"),
 ("  unwrap", "unwrap.py", "unwrap"),
 ("  to_envelope", "data.py", "to_envelope"),
]
rows = {}
for (fname, line, func), (cc, nc, tt, ct, callers) in st.stats.items():
    for label, f, fu in want:
        if fname.endswith("/" + f) and func == fu:
            if label.strip().startswith("Request.__init__") and "Request" not in "": pass
            rows.setdefault(label, []).append((nc, ct, line))
print("| phase | calls | cumulative calls-inclusive time per request (us, cProfile-inflated) |")
print("|---|---|---|")
for label, f, fu in want:
    for nc, ct, line in rows.get(label, []):
        print("| %s (line %d) | %.1f | %.1f |" % (label, line, nc / N, ct / N * 1e6))
r.close()
