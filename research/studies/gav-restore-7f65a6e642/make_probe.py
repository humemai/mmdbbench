#!/usr/bin/env python3
"""Derive ex21_probe.py from the repo's example 21 without touching the repo: before the Phase 6 require() calls, print the restored
nodeCount/edgeCount/status and keep polling for 20 s to see whether the counts ever converge (permanent loss vs slow restore); never raise there."""
import sys
src = open("$REPOS/humemai/arcadedb-embedded-python/bindings/python/examples/21_graph_analytical_view_sql.py").read()
old = '''        restored_metadata = wait_for_gav_status(reopened_db, GAV_NAME, {"READY"})
'''
new = '''        restored_metadata = wait_for_gav_status(reopened_db, GAV_NAME, {"READY"})
        print(f"PROBE restored status={restored_metadata['status']} nodeCount={restored_metadata['nodeCount']} edgeCount={restored_metadata['edgeCount']} expected nodes={expected_sync_nodes} edges={expected_sync_edges}", flush=True)
        _t0 = time.perf_counter()
        while time.perf_counter() - _t0 < 20:
            time.sleep(5)
            _m = fetch_gav_metadata(reopened_db, GAV_NAME)
            print(f"PROBE +{time.perf_counter()-_t0:.0f}s status={_m['status']} nodeCount={_m['nodeCount']} edgeCount={_m['edgeCount']}", flush=True)
        _vc = list(reopened_db.query("sql", "SELECT count(*) AS c FROM City"))[0].get("c")
        _ec = list(reopened_db.query("sql", "SELECT count(*) AS c FROM ROAD"))[0].get("c")
        print(f"PROBE live record counts City={_vc} ROAD={_ec}", flush=True)
        _mm = restored_metadata
        if _mm["nodeCount"] != expected_sync_nodes or _mm["edgeCount"] != expected_sync_edges:
            print("PROBE RESULT=FAIL", flush=True)
            raise SystemExit(3)
        print("PROBE RESULT=PASS", flush=True)
'''
assert src.count(old) == 1
open("ex21_probe.py", "w").write(src.replace(old, new))
