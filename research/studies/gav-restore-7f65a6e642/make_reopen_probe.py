#!/usr/bin/env python3
"""Derive ex21_reopen_probe.py from the repo's example 21 (repo untouched). Right after Phase 6's wait_for_gav_status(READY) it records the
schema:graphAnalyticalViews row, runs the example's own post-reopen queries (SQL MATCH), then queries the planner routes through the view
(OpenCypher MATCH, SQL out()/in(), algo.wcc), re-reads the row after each step, times each query, and compares the results with each
other and with the values the example computed before the close. Never raises; exits 0."""
import sys
src = open("$REPOS/humemai/arcadedb-embedded-python/bindings/python/examples/21_graph_analytical_view_sql.py").read()
old = '''        restored_metadata = wait_for_gav_status(reopened_db, GAV_NAME, {"READY"})
'''
new = '''        restored_metadata = wait_for_gav_status(reopened_db, GAV_NAME, {"READY"})
        import datetime as _dt
        def _row(tag):
            m = fetch_gav_metadata(reopened_db, GAV_NAME)
            print(f"PROBE {_dt.datetime.now():%H:%M:%S.%f} row[{tag}] status={m['status']} nodeCount={m['nodeCount']} edgeCount={m['edgeCount']} mem={m['memoryUsageBytes']} buildMs={m['buildDurationMs']}", flush=True)
            return m
        def _t(tag, fn):
            t0 = time.perf_counter()
            try:
                r = fn()
            except Exception as e:
                r = "ERROR %s: %s" % (type(e).__name__, str(e)[:300])
            print(f"PROBE {_dt.datetime.now():%H:%M:%S.%f} t[{tag}] {time.perf_counter()-t0:.3f}s -> {str(r)[:160]}", flush=True)
            return r
        def _first(lang, q):
            rows = list(reopened_db.query(lang, q))
            return rows
        print(f"PROBE restored status={restored_metadata['status']} nodeCount={restored_metadata['nodeCount']} edgeCount={restored_metadata['edgeCount']} expected nodes={expected_sync_nodes} edges={expected_sync_edges}", flush=True)
        _row("after-wait")
        a_direct = _t("A1 sql MATCH direct sample", lambda: query_direct_neighbor_sample(reopened_db, anchor_code, args.sample_limit))
        a_two = _t("A2 sql MATCH two-hop", lambda: query_two_hop_summary(reopened_db, anchor_code))
        a_in = _t("A3 sql MATCH inbound", lambda: query_hub_inbound_count(reopened_db, hub_code))
        a_reg = _t("A4 sql region", lambda: query_region_sample(reopened_db, min(args.sample_limit, args.regions)))
        _row("after-A")
        b_two = _t("B1 cypher two-hop distinct", lambda: _first("opencypher", f"MATCH (a:City {{code:'{anchor_code}'}})-[:ROAD]->(b:City)-[:ROAD]->(d:City) RETURN count(DISTINCT d.code) AS n")[0].get("n"))
        _row("after-B1")
        b_sql2 = _t("B2 sql out().out() distinct", lambda: len({r.get("code") for r in _first("sql", f"SELECT expand(out('ROAD').out('ROAD')) FROM City WHERE code = '{anchor_code}'")}))
        _row("after-B2")
        b_in = _t("B3 cypher inbound distinct", lambda: _first("opencypher", f"MATCH (s:City)-[:ROAD]->(h:City {{code:'{hub_code}'}}) RETURN count(DISTINCT s.code) AS n")[0].get("n"))
        b_sqlin = _t("B3b sql in() distinct", lambda: len({r.get("code") for r in _first("sql", f"SELECT expand(in('ROAD')) FROM City WHERE code = '{hub_code}'")}))
        b_dir = _t("B4 sql out() sample", lambda: sorted(r.get("code") for r in _first("sql", f"SELECT expand(out('ROAD')) FROM City WHERE code = '{anchor_code}'"))[: args.sample_limit])
        b_wcc = _t("B5 algo.wcc", lambda: (lambda r: (r[0].get("nodes"), r[0].get("comps")))(_first("opencypher", "CALL algo.wcc() YIELD node, componentId RETURN count(*) AS nodes, count(DISTINCT componentId) AS comps")))
        _row("after-B")
        time.sleep(2)
        _row("final+2s")
        _vc = _t("C1 City count", lambda: _first("sql", "SELECT count(*) AS c FROM City")[0].get("c"))
        _ec = _t("C2 ROAD count", lambda: _first("sql", "SELECT count(*) AS c FROM ROAD")[0].get("c"))
        a_dir_codes = [r["code"] for r in a_direct] if isinstance(a_direct, list) else None
        two_a = a_two.get("destination_count") if isinstance(a_two, dict) else None
        print(f"PROBE CMP twohop sqlMATCH={two_a} cypher={b_two} sqlOutOut={b_sql2} -> {'EQ' if two_a == b_two == b_sql2 else 'DIFF'}", flush=True)
        print(f"PROBE CMP inbound sqlMATCH={a_in} cypher={b_in} sqlIn={b_sqlin} beforeClose={inbound_after_sync} -> {'EQ' if a_in == b_in == b_sqlin == inbound_after_sync else 'DIFF'}", flush=True)
        print(f"PROBE CMP direct sqlMATCH={a_dir_codes} sqlOut={b_dir} -> {'EQ' if a_dir_codes == b_dir else 'DIFF'}", flush=True)
        print(f"PROBE CMP wcc nodes={b_wcc} expectedNodes={expected_sync_nodes} City={_vc} ROAD={_ec} expectedEdges={expected_sync_edges} -> {'EQ' if isinstance(b_wcc, tuple) and b_wcc[0] == expected_sync_nodes == _vc and _ec == expected_sync_edges else 'DIFF'}", flush=True)
        raise SystemExit(0)
'''
assert src.count(old) == 1
open("ex21_reopen_probe.py", "w").write(src.replace(old, new))
