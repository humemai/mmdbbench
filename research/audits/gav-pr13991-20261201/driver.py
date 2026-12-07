"""Runs mmdbbench's l2_graph.py (graph analytics, sf1full) with one change for ArcadeData/arcadedb PR 13991.

GAV_ARM=off|auto: after the load, the database is closed and opened twice, with arcadedb.gavAutoCreate
false (off) or true (auto). The first open keeps the default limits, the second raises
arcadedb.gavAutoCreateMaxEdges to GAV_MAX_EDGES. The auto arm then waits until '_auto' is READY.
Both arms run the same open sequence, so they differ only in the setting. BENCH_GAV=0 is set for
both, so the harness itself builds no view.

GAV_ARM=explicit: the harness unchanged (BENCH_GAV=1, its own CREATE GRAPH ANALYTICAL VIEW l2gav).

What the engine reports about its views after each open goes to the JSON file GAV_INFO_OUT.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.environ["MMDBBENCH_EXPERIMENTS"])
import l2_graph  # noqa: E402

ARM = os.environ["GAV_ARM"]
INFO_OUT = os.environ["GAV_INFO_OUT"]
MAX_EDGES = os.environ.get("GAV_MAX_EDGES", "20000000")
DB_PATH = "/tmp/l2_arcade"
INFO = {"arm": ARM}


def _views(db):
    return db.query("sql", "SELECT FROM schema:graphAnalyticalViews").to_json_list()


def _save():
    with open(INFO_OUT, "w") as f:
        json.dump(INFO, f, indent=1, default=str)


def _engine_facts(info):
    import jpype
    try:
        constants = jpype.JClass("com.arcadedb.Constants")
        info["engine_version"] = str(constants.getVersion())
    except Exception as e:  # recorded, never fatal
        info["engine_version_error"] = repr(e)
    runtime = jpype.JClass("java.lang.Runtime").getRuntime()
    info["max_heap_bytes"] = int(runtime.maxMemory())


_orig_post_build = l2_graph.ArcadeGraphEmbedded.post_build


def post_build(self, workload):
    import _arcadedb_import
    import jpype
    _engine_facts(INFO)
    if ARM == "explicit":
        _orig_post_build(self, workload)
        INFO["views_after_build"] = _views(self.db)
        _save()
        return
    arcadedb = _arcadedb_import.load()
    gc = jpype.JClass("com.arcadedb.GlobalConfiguration")
    gc.GAV_AUTO_CREATE.setValue("true" if ARM == "auto" else "false")
    INFO["setting_gavAutoCreate"] = str(gc.GAV_AUTO_CREATE.getValue())
    INFO["default_max_edges"] = str(gc.GAV_AUTO_CREATE_MAX_EDGES.getValue())
    INFO["default_max_heap_percent"] = str(gc.GAV_AUTO_CREATE_MAX_HEAP_PERCENT.getValue())

    # 1. open with the default limits
    self.db.close()
    t0 = time.perf_counter()
    self.db = arcadedb.open_database(DB_PATH)
    INFO["open_default_limits_s"] = round(time.perf_counter() - t0, 3)
    INFO["views_default_limits"] = _views(self.db)
    self.db.close()

    # 2. open with the edge limit raised above the sf1full graph
    gc.GAV_AUTO_CREATE_MAX_EDGES.setValue(MAX_EDGES)
    INFO["raised_max_edges"] = str(gc.GAV_AUTO_CREATE_MAX_EDGES.getValue())
    t0 = time.perf_counter()
    self.db = arcadedb.open_database(DB_PATH)
    INFO["open_raised_limit_s"] = round(time.perf_counter() - t0, 3)
    if ARM == "auto":
        deadline = time.time() + 3600
        while True:
            rows = [r for r in _views(self.db) if r.get("name") == "_auto"]
            status = rows[0].get("status") if rows else None
            if status == "READY":
                break
            if not rows or status in ("FAILED", "ERROR") or time.time() > deadline:
                INFO["views_raised_limit"] = _views(self.db)
                _save()
                raise RuntimeError(f"automatic view not READY: {rows}")
            time.sleep(0.2)
        # from the start of the open to READY, polled every 0.2 s
        self.gav_build_s = round(time.perf_counter() - t0, 3)
        INFO["open_to_ready_s"] = self.gav_build_s
    else:
        self.gav_build_s = 0.0
    INFO["views_raised_limit"] = _views(self.db)
    _save()


l2_graph.ArcadeGraphEmbedded.post_build = post_build

if __name__ == "__main__":
    try:
        l2_graph.main()
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
