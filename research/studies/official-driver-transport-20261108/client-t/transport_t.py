"""transport_t.py: what arm T adds to the old study's client (README.md "What differs from the old study"). Imported by speed_client.py; the caller has already put inputs/harness and inputs/stubs on sys.path.
(1) OffHTTPTransportRoute: the old study's arm X route (routes.OffHTTPRoute: same ops, same calls, same answer digests) with ONE change, the server is built with transport="http.client" (the prototype of
ArcadeData/arcadedb-drivers#187). query, command and begin/commit/rollback go over one pooled http.client connection; query_stream, batch_load, ts, vector, admin and ping (srv.ready()) stay on httpx.
(2) transport_report(route): says which transport carried the arm's calls, read from the live objects, never from the route name or an argument, plus an UNTIMED probe for the http.client transport that counts
the requests it sends (the counting wrapper is removed again, so no timed call goes through it). ASCII only. WRITTEN 2026-11-08, NEVER EXECUTED (the dry run is its first test)."""
import hashlib
import importlib.metadata as md
import inspect
import json

import routes as R


class OffHTTPTransportRoute(R.OffHTTPRoute):
    name = "off_http_t"

    def __init__(self):
        from arcadedb_driver import ArcadeDBServer, basic_auth
        self.srv = ArcadeDBServer(base_url="http://%s:%d" % (R.HOST, R.HTTP_PORT), auth=basic_auth(R.USER, R.PASSWORD), transport="http.client")
        self.db = self.srv.db(R.DB)


def transport_report(route):
    """(transport_used, details). transport_used: "http.client" when the server object holds an HttpClientTransport, "httpx" for any other driver server object (the released 0.4.0 has no option and no
    transport attribute), "lean" for the lean client, else the route name. details: the installed driver's init_sha (sha256 of arcadedb_driver/__init__.py), whether ArcadeDBServer.__init__ has a `transport`
    parameter, the wheel path from direct_url.json, the type of the database handle's bound transport and, for http.client, `probe_requests` (5 expected: query, command, begin, command, commit)."""
    srv = getattr(route, "srv", None)
    if srv is None:
        return ("lean" if route.name == "http_lean" else route.name), {"driver": False}
    import arcadedb_driver as ad
    info = {"driver": True, "option_in_signature": "transport" in inspect.signature(ad.ArcadeDBServer.__init__).parameters,
            "init_sha": hashlib.sha256(open(ad.__file__, "rb").read()).hexdigest(), "transport_name_attr": getattr(srv, "_transport_name", None),
            "bound": type(getattr(route.db, "_bound", None)).__name__}
    try:
        du = md.distribution("arcadedb-driver").read_text("direct_url.json")
        info["direct_url"] = json.loads(du).get("url") if du else None
    except Exception as e:  # noqa: BLE001 - information only
        info["direct_url"] = "error: %s" % type(e).__name__
    tr = getattr(srv, "_transport", None)
    used = "http.client" if type(tr).__name__ == "HttpClientTransport" else "httpx"
    if used == "http.client":
        n = {"requests": 0}
        orig = tr.request

        def counted(*a, **k):
            n["requests"] += 1
            return orig(*a, **k)

        tr.request = counted   # instance attribute: shadows the class method for the probe only
        try:
            route.db.query(language="sql", command="SELECT 1 AS x")
            route.db.command(language="sql", command="SELECT 1 AS x")
            with route.db.transaction() as tx:
                tx.command(language="sql", command="SELECT 1 AS x")
        finally:
            del tr.request   # the class method is back: the timed calls never see the wrapper
        info["probe_requests"] = n["requests"]
    return used, info


def transport_end(route, info):
    """After the timed phase (untimed): connections still pooled and calls re-sent on a stale connection (README: a re-sent call is reported, a run with stale_retries > 0 is listed by the scorer)."""
    tr = getattr(getattr(route, "srv", None), "_transport", None)
    if tr is not None and type(tr).__name__ == "HttpClientTransport":
        info["idle_conns_end"] = len(tr._idle)
        info["stale_retries"] = tr.stale_retries
