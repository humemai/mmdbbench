"""One repetition of one cell: load, build, operating point, timed pass, recall; returns one row (PREREG-vector-lane.md sections 2, 3 and 8).

Two ways to run it: monolithic (`run_cell` with no `store_root`: load and build inside the run) or as a measure run on a built store (`store_root`: `build_cell` made
the store in an earlier claim, see store.py, #326). The timed pass, the recall and the operating point are the same code in both."""

import dataclasses
import functools
import hashlib
import json
import os
import platform
import random
import shutil
import time
import uuid

import cell_budget  # noqa: E402
import client_runner  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import shared_queue as sq  # noqa: E402
import numpy as np

from . import (
    changes,
    client_cells,
    containers,
    covariates,
    datasets,
    index_readback,
    limits,
    scoped,
    scoring,
    store,
    verdict,
)
from .engines import bc
from .engines import ENGINES, CannotExpress, Config, NotInstalled
from .schedule import SEED
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import pagecache  # noqa: E402
import row_provenance  # noqa: E402
from . import index_settings

WORKLOAD = "unfiltered_top10"
EXACT_QUERIES = (
    200  # PREREG section 3: an exact-scan arm times a fixed random subset of the queries, the same for every dataset
)
EXACT_WARM = 20  # and warms with the first 20 of that subset


def exact_scan_subset(n_queries, dataset, count=EXACT_QUERIES, seed=SEED):
    """The sorted indices of the fixed subset of queries an exact-scan arm runs: drawn by the registered seed and the dataset id, so it is
    the same in every repetition and every mode, and does not depend on the arm."""
    if n_queries <= count:
        return list(range(n_queries))
    return sorted(random.Random(f"{seed}/exact-subset/{dataset}").sample(range(n_queries), count))


def parse_cpus(spec):
    out = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out |= set(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


OPPOINT_TAG = (
    "@" + index_settings.TAG  # a saved choice of search effort belongs to the index settings it was measured on (#1315)
)


def load_oppoints(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_oppoint(path, cell, point):
    """One shared file for every cell of a pass: the read, the change and the write are under a lock, so that two cells that choose their effort at the same time cannot lose one (#881)."""
    import fcntl

    with open(path + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cur = load_oppoints(path)
        cur[cell] = {k: point[k] for k in ("outcome", "breadth", "recall", "tried")}
        tmp = path + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cur, f, indent=1)
        os.replace(tmp, path)


def split_queries(n):
    """(calibration positions, timed positions): the queries that choose the search effort, and the others, which are timed and scored. Disjoint, so that no query that
    chose the effort is also one that is measured at it (#881)."""
    cal = [i for i in range(n) if i % scoring.CALIBRATION_EVERY == scoring.CALIBRATION_EVERY - 1]
    cal_set = set(cal)
    return cal, [i for i in range(n) if i not in cal_set]


def shared_group(row):
    """The one cgroup of the client and the server of a test in one container, or None."""
    eng = ENGINES.get(row.get("backend"))
    budget = row.get("driver_budget")
    return budget["group"] if budget and eng is not None and eng.in_test_container else None


def engine_cores(cpus):
    """The cores an engine of a cell placed on `cpus` (a list, or None) is told: the cell's share under the queue, else every cpu of the list."""
    if cpus:
        return hostjob.cores_of(",".join(map(str, sorted(cpus))))
    return os.cpu_count() or 1


def base_row(arm, ds_id, rep, mode, extra):
    spec = datasets.SPECS[ds_id]
    row = {
        "backend": arm,
        "lane": "vector",
        "scale": spec.size if not extra.get("smoke") else "smoke",
        "workload": scoped.WORKLOADS.get(spec.scope, WORKLOAD),
        "durability_class": "-",
        **hostjob.cell_fields(),  # the cell's cores and CPU quota (mmdbbench#754)
        "cell_cpus": os.environ.get("VECLANE_CPUS"),  # the cpus the queue placed it on, shared with its neighbours
        "rep": rep,
        "mode": mode,
        "dataset": ds_id,
        "metric": spec.engine_metric,
        "score_metric": spec.score_metric,
        "dim": spec.dim,
        "k": scoring.K,
        "target": scoring.TARGET,
        "tolerance": spec.tol,
        "worker": os.environ.get("VECLANE_WORKER"),
        "job": os.environ.get("VECLANE_JOB"),
        "role": os.environ.get("VECLANE_ROLE", "data"),
        "error": None,
        "host": platform.node(),
        "harness_commit": row_provenance.harness_commit(),  # what wrote this row (#878); the engine's version and image come with its own fields
    }
    for col, var in (
        ("modality", "VECLANE_MODALITY"),
        ("mixed_pass", "VECLANE_MIXED_PASS"),
        ("exec_id", "VECLANE_EXEC"),
    ):
        if os.environ.get(
            var
        ):  # a mixed pass (mixed_pass.py) names its modality and its id; a per-lane pass has neither
            row[col] = os.environ[var]
    row.update({k: v for k, v in extra.items() if k != "smoke"})
    row.pop(
        "driver_budget_rechecked", None
    )  # only this run's own check may certify its budget, never a field passed in
    row["budget_shared"] = False  # until the live check proves it, so a run that ends early claims nothing
    return row


def run_search_pass(engine, queries, k=scoring.K, conds=None):
    """The answers and the seconds of each query. Every query runs under the shared cap of one query (`core.CAP_S`, 300 s, #866): the deadline is written into the
    run's slot file before the query, outside the timed span, and `cmd_cell`'s supervisor ends the run from outside if the query holds the process past it. A query
    that returns after the cap, or fails after running past it, is over cap here (`OverCap`)."""
    core = limits.core
    ids, secs = [], []
    for i, q in enumerate(queries):
        if conds is not None:
            engine.cond = conds[i]  # the tenant or the range of this query, set outside the timed span
        core.arm_cap(core.CAP_S)
        t0 = time.perf_counter()
        try:
            r = engine.search(q, k)
        except Exception as e:
            if time.perf_counter() - t0 > core.CAP_S:
                raise limits.OverCap(
                    f"one query failed after running past the cap of {core.CAP_S} s ({type(e).__name__})"
                ) from e
            raise
        finally:
            dt = time.perf_counter() - t0
            core.disarm_cap()
        if dt > core.CAP_S:
            raise limits.OverCap(f"one query took {dt:.0f} s, past the cap of {core.CAP_S} s")
        secs.append(dt)
        ids.append(r)
    return ids, secs


def cold_fields(row, secs, recall):
    """The median of the first pass after the restart, each query's first run (#799). None when the restart did not happen, a
    search-effort choice searched the store first in this process (the pass is then not cold), or the pass missed the recall
    floor of a speed."""
    cold = row.get("cache_drop_restart_done") and not row.get("calibrated") and recall >= verdict.RECALL_FLOOR
    return {"cold_ms": scoring.latency_summary(secs)["p50_ms"] if cold else None}


def answers_sha256(ids):
    """SHA-256 of the answers of a pass: the returned ids of every query, in query order. Equal in a monolithic run and a measure run on a copy of the same build."""
    return hashlib.sha256(json.dumps([[int(x) for x in r] for r in ids], separators=(",", ":")).encode()).hexdigest()


def note_server(row, engine):
    """The server of a served arm on the row: its process is in the driver's container, so its peak and CPU are theirs."""
    if member := getattr(engine, "member", None):
        row["scoped_server"] = dict(member)


def set_breadth(row, engine, value):
    """Apply a search effort. For HumemDB as a server this starts another server, so the row names that one, and the published row too: the driver completes it
    when it has to end the run."""
    engine.set_breadth(value)
    if getattr(engine, "member", None):
        note_server(row, engine)
        limits.core.publish_cap_row(row)


def _measure_scoped(row, engine, spec, ds, cell, calibrate, calibrate_if_missing, oppoints_path, clients=None):
    """The passes of a search within a scope (scoped.py, #899): the effort on tuning queries, else the exact search within the scope; then warm and timed passes on other queries."""
    n, queries = ds.n_base, ds.queries
    values = scoped.field_values(spec.scope, n)
    conds = scoped.conditions(spec.scope, n, len(queries))
    cal_idx, time_idx = split_queries(len(queries))
    time_idx = time_idx[: scoped.MEASURED_QUERIES]
    cal_idx = (
        cal_idx[: scoped.TUNING_QUERIES] or time_idx
    )  # too few queries to hold some back: chosen on the timed ones, as in an unfiltered cell

    def subset(idx):
        qs, cs = queries[idx], [conds[i] for i in idx]
        thresholds = ds.gt_scores[idx] if ds.gt_source == "precomputed-scope" else None
        return qs, cs, scoped.Answers(spec.engine_metric, ds.base, qs, values, cs, thresholds=thresholds)

    def run(qs, cs):
        return run_search_pass(engine, qs, conds=cs)[0]

    point = {"outcome": "exact", "breadth": None, "recall": None, "tried": []}
    one_point = getattr(engine, "one_point", False)
    choice = engine.breadth_kind is not None or one_point
    if choice:
        key = (
            f"{cell}{OPPOINT_TAG}@n{scoped.TUNING_QUERIES}"  # a choice belongs to the number of queries it was made on
        )
        stored = load_oppoints(oppoints_path).get(key)
        if calibrate or (calibrate_if_missing and not stored):
            qs, cs, answers = subset(cal_idx)

            def measure(b):
                if b is not None:
                    set_breadth(row, engine, b)
                return answers.recall(ds.base, qs, run(qs, cs), spec.tol)[0]

            point = scoped.choose(measure, engine.set_exact, (None,) if one_point else scoring.LADDER)
            if oppoints_path and cal_idx is not time_idx:  # a choice made on the timed queries is for this run only
                save_oppoint(oppoints_path, key, point)
            row["calibrated"] = True
        elif not stored:
            raise RuntimeError(
                f"no operating point stored for {cell}; run the first run of the cell with --calibrate or --calibrate-if-missing"
            )
        else:
            point = stored
        if point["outcome"] == "exact":
            engine.set_exact()
        elif not one_point:
            set_breadth(row, engine, point["breadth"])
    exact_scan = point["outcome"] == "exact"
    if exact_scan:
        time_idx = time_idx[: scoped.EXACT_MEASURED]
    qs, cs, answers = subset(time_idx)
    row.update(
        {
            "scope_field": scoped.FIELDS[spec.scope],
            "scope_rows_median": int(np.median(answers.sizes)),
            "scope_rows_min": min(answers.sizes),
            "scope_rows_max": max(answers.sizes),
            "n_queries": len(qs),
            "n_calibration_queries": len(cal_idx) if choice else 0,
            "search_effort": "exact" if exact_scan else "none" if one_point else "ladder",
            "operating_breadth": point["breadth"],
            "calibration_target": scoring.CHOICE_TARGET if choice else None,
            "calibration_recall10": point["recall"],
            "calibration_tried": point["tried"] or None,
        }
    )
    if clients:
        client_cells.measure(
            row,
            engine,
            clients,
            qs,
            cs,
            lambda i, ids: answers.one(ds.base, qs, i, ids, spec.tol),
        )
        row["outcome"] = (
            "wrong" if row["rows_outside_scope"] else "reached" if row["recall10"] >= scoring.TARGET else "not reached"
        )
        row["best_recall10"] = row["recall10"]
        return
    warm = slice(EXACT_WARM) if exact_scan else slice(None)
    first_ids, first = run_search_pass(engine, qs[warm], conds=cs[warm])  # warm pass; its median is the cold figure
    first_recall, _, outside = answers.recall(ds.base, qs[warm], first_ids, spec.tol)
    row.update(
        cold_fields(row, first, 0.0 if outside else first_recall)
    )  # outside the scope: not an answer of this search
    humemdb_engine.watch(engine)
    memory_peak.window_mark("start")  # the CPU window is the timed loop only (#901)
    t0 = time.perf_counter()
    ids, secs = run_search_pass(engine, qs, conds=cs)
    wall = time.perf_counter() - t0
    memory_peak.window_mark("end", len(qs))
    humemdb_engine.stop(engine, row)
    rec, short, outside = answers.recall(ds.base, qs, ids, spec.tol)
    row["answers_sha256"] = answers_sha256(ids)
    row.update(scoring.latency_summary(secs))
    row.update({"qps": len(qs) / wall, "recall10": rec, "best_recall10": rec})
    row.update({"short_answers": short, "rows_outside_scope": outside})
    row["outcome"] = "wrong" if outside else "reached" if rec >= scoring.TARGET else "not reached"


def build_cell(
    arm,
    ds_id,
    store_root,
    data_root,
    workdir,
    cpus,
    mem_gib=24,
    heap=None,
    smoke_base=None,
    smoke_query=None,
    n_base=None,
    n_queries=None,
    verify_sha=False,
    durability=bc.DEFAULT_CLASS,
):
    """The build phase of one cell (a `bulk` claim): load, build the index, close, and write the store with its `store.json`. Returns the record, or
    {"skipped": reason} for an engine that has no store copy (its cell stays one claim). Raises when a built store is already there: a store is never rebuilt in place."""
    spec = datasets.SPECS[ds_id]
    eng_cls = scoped.engine_class(arm, spec.scope) if spec.scope else ENGINES[arm]
    eng_cls.check_metric(spec.engine_metric)
    if eng_cls.COPY_KIND is None:
        return {"arm": arm, "dataset": ds_id, "skipped": eng_cls.COPY_NOTE}
    sdir = store.store_dir(store_root, arm, ds_id)
    if store.read_meta(sdir, arm=arm) is not None:
        raise FileExistsError(
            f"{sdir} holds a built store ({store.META}); a store is not rebuilt in place, remove the folder to build it again"
        )
    limits.core._begin_load()  # from here the store folder is this build's: a stopped or killed build may delete it
    shutil.rmtree(sdir, ignore_errors=True)  # a folder with no record is the leftover of a build that did not finish
    ds = datasets.load_dataset(
        ds_id,
        data_root,
        n_base=n_base,
        n_queries=n_queries,
        smoke_base_file=smoke_base,
        smoke_query_file=smoke_query,
        verify_sha=verify_sha,
    )
    path = os.path.join(sdir, store.DB)
    cfg = Config(
        spec.dim,
        spec.engine_metric,
        engine_cores(cpus),
        mem_gib=mem_gib,
        cpuset=",".join(map(str, sorted(cpus))) if cpus else None,
        workdir=workdir,
        heap=heap,
        durability=durability,
        path=path,
        large=spec.size == "large" and not (smoke_base or n_base),
        mem_limit_mb=int(os.environ["VECLANE_MEM_LIMIT_MB"]) if os.environ.get("VECLANE_MEM_LIMIT_MB") else None,
    )
    engine = eng_cls(cfg)
    memory_peak.start_stages()
    t0 = time.perf_counter()
    try:
        engine.open()
        memory_peak.stage("data")
        engine.load(ds.base)
        memory_peak.stage("index")
        engine.build_index()
        memory_peak.stage("check")
        n_stored = engine.row_count()
        if eng_cls.in_test_container:
            engine.settle_before_restart()  # what a served engine needs before a stop that a restart can trust
        state = engine.built_state()
        fields = {
            k: v
            for k, v in engine.row_fields().items()
            if k in ("engine_version", "engine_backend", "durability_class_engine", "durability_readback")
            or k.startswith("surrealdb_settle_")
            or k.endswith(
                ("_index_settings", "_index_definition", "_index_ddl")
            )  # what the engine reports of its index
        }
        memory_peak.stage("finish")  # the close: a checkpoint, a flush
        if eng_cls.in_test_container:
            engine._stop_server()  # checked: a store whose server had to be killed is never published
    finally:
        try:
            engine.close()
        finally:
            stages = memory_peak.stage_fields()  # a failed load must not leave its sampler running
    build_s = time.perf_counter() - t0
    if n_stored != ds.n_base:
        raise RuntimeError(f"{arm}/{ds_id}: the engine reads back {n_stored} vectors, the data has {ds.n_base}")
    meta = {
        "format": store.STORE_FORMAT,
        "arm": arm,
        "dataset": ds_id,
        "n": int(ds.base.shape[0]),
        "dim": spec.dim,
        "metric": spec.engine_metric,
        "logical_sha256": store.logical_sha256(ds.base, spec.engine_metric),
        "store_sha256": store.tree_sha256(path),
        "disk_bytes": memory_peak.store_disk_bytes(sdir),
        "copy_kind": eng_cls.COPY_KIND,
        "copy_note": eng_cls.COPY_NOTE,
        "state": state,
        "ingest_s": engine.ingest_s,
        "index_s": engine.index_s,
        "build_s": build_s,
        "built_at": time.time(),
        "smoke": bool(smoke_base or n_base),
        "mem_gib": mem_gib,
        "heap": engine.cfg.heap,
        **stages,
        **fields,
    }
    store.write_meta(sdir, meta)
    return meta


def run_cell(
    arm,
    ds_id,
    rep,
    mode,
    data_root,
    workdir,
    cpus,
    mem_gib=24,
    heap=None,
    calibrate=False,
    oppoints_path=None,
    calibrate_if_missing=False,
    smoke_base=None,
    smoke_query=None,
    n_base=None,
    n_queries=None,
    verify_sha=False,
    extra=None,
    durability=bc.DEFAULT_CLASS,
    store_root=None,
    after=None,
    clients=None,
):
    """`after(engine, row, data set)`: called for the unfiltered text embedding cell with its row complete, while the engine is still open (changes.py, #907)."""
    extra = dict(extra or {})
    if smoke_base or n_base:
        extra["smoke"] = True
    if clients:  # the search effort is the one the one-client cell chose (same key below): never chosen again where one is stored (#1065)
        calibrate, calibrate_if_missing = False, True
    cell = f"{arm}/{ds_id}"
    row = base_row(arm, ds_id, rep, mode, extra)
    if clients:
        row.update(workload=client_runner.with_clients(row["workload"], clients), clients=clients)
    row["mem_cap"] = f"{mem_gib}g"
    spec = datasets.SPECS[ds_id]
    cpuset = os.environ.get("VECLANE_CPUS")
    row["cpus_ok"] = (sorted(os.sched_getaffinity(0)) == sorted(parse_cpus(cpuset))) if cpuset else None
    row["started_at"] = time.time()
    try:
        allocation = cell_budget.driver_fields(memory_key="VECLANE_MEM_LIMIT_MB")
        row.update(allocation)
    except (OSError, KeyError, ValueError) as exc:
        row.update(outcome="error", invalid_reason=sq.DRIVER_BUDGET, error=str(exc))
        return row
    containers.sweep_dead_owners()  # a container that an owner that is gone left behind holds memory the cell may need
    sampler = covariates.Sampler().start()
    # owned and file memory, one reading per second, client and containers at the same tick (#901). In the test's one container the cgroup holds the server too.
    meter = memory_peak.start_meter(shared_group=shared_group(row))
    engine = None
    full_ds = None
    run_id = uuid.uuid4().hex[:8]
    try:
        eng_cls = scoped.engine_class(arm, spec.scope) if spec.scope else ENGINES[arm]
        eng_cls.check_metric(spec.engine_metric)
        ds = datasets.load_dataset(
            ds_id,
            data_root,
            n_base=n_base,
            n_queries=n_queries,
            smoke_base_file=smoke_base,
            smoke_query_file=smoke_query,
            verify_sha=verify_sha,
        )
        full_ds = ds  # before the queries are split
        if spec.scope:
            row.update(
                {
                    "n": ds.n_base,
                    "files": ds.files,
                    "gt_source": ds.gt_source if ds.gt_source == "precomputed-scope" else "bruteforce-scope",
                }
            )
        elif eng_cls.exact_scan and not smoke_base and not n_base:
            idx = exact_scan_subset(len(ds.queries), ds_id)
            row["query_subset"] = {
                "of": len(ds.queries),
                "count": len(idx),
                "warm": min(EXACT_WARM, len(idx)),
                "seed": SEED,
            }
            ds = dataclasses.replace(ds, queries=ds.queries[idx], gt_ids=ds.gt_ids[idx], gt_scores=ds.gt_scores[idx])
        cal_ds = None
        if not spec.scope and not eng_cls.exact_scan and len(ds.queries) >= scoring.CALIBRATION_EVERY:
            # an approximate arm chooses its effort on queries that are never timed; one with no effort to choose times the same queries as the others
            cal_idx, time_idx = split_queries(len(ds.queries))
            if eng_cls.breadth_kind is not None:
                cal_ds = dataclasses.replace(
                    ds, queries=ds.queries[cal_idx], gt_ids=ds.gt_ids[cal_idx], gt_scores=ds.gt_scores[cal_idx]
                )
                row["n_calibration_queries"] = len(cal_idx)
            ds = dataclasses.replace(
                ds, queries=ds.queries[time_idx], gt_ids=ds.gt_ids[time_idx], gt_scores=ds.gt_scores[time_idx]
            )
        if not spec.scope:
            row.update({"n": ds.n_base, "n_queries": len(ds.queries), "gt_source": ds.gt_source, "files": ds.files})
        cfg = Config(
            spec.dim,
            spec.engine_metric,
            engine_cores(cpus),
            mem_gib=mem_gib,
            cpuset=",".join(map(str, sorted(cpus))) if cpus else None,
            workdir=workdir,
            heap=heap,
            durability=durability,
            run_id=run_id,
            large=spec.size == "large" and not extra.get("smoke"),
            mem_limit_mb=int(os.environ["VECLANE_MEM_LIMIT_MB"]) if os.environ.get("VECLANE_MEM_LIMIT_MB") else None,
        )
        row["container_memory_limit"] = cfg.container_memory() if os.environ.get("VECLANE_MEM_LIMIT_MB") else None
        if store_root is None:
            row["store_phase"] = "single"  # load and build inside this claim
            engine = eng_cls(cfg)
            engine.open()
            meter.reset()  # the engine is open: what the harness did before it is out of the figures
            # the load with its index build has its own limit (3,600 s at the small size), enforced from outside the process like the limit of one query; the whole cell has
            # another, armed by `cmd_cell` (#881). The row so far is published first, so that a run ended in the load is a row, not a gap.
            row["cap_phase"] = "load"
            limits.core.publish_cap_row(row)
            load_cap = limits.load_cap_s(spec)
            if load_cap:
                limits.core.arm_cap(load_cap)
            memory_peak.start_stages()
            try:
                memory_peak.stage("data")
                engine.load(ds.base)
                memory_peak.stage("index")
                engine.build_index()
                memory_peak.stage("check")
                limits.core.exit_if_late()  # a load that came back after its limit but before the driver acted is over it as well
                limits.core.disarm_cap()
                row.update({"ingest_s": engine.ingest_s, "index_s": engine.index_s})
                # T6: the build and the settle step are done; stop the engine, drop its own files from the page cache, start it again on the same store and
                # wait until it answers with the same rows. The queries start from there. The restart and the drop are outside every timed window.
                pagecache.DROPS.reset()
                if eng_cls.RESTARTABLE:
                    engine.restart_cold()
                    row["disk_bytes"] = getattr(engine, "built_disk_bytes", memory_peak.NOT_RECORDED)
                    row.update(pagecache.DROPS.fields(restart_done=True))
                    if not pagecache.DROPS.ok():
                        row["outcome"] = "cache drop failed"
                        raise store.StoreError(
                            f"cache drop failed: {row.get('cache_drop_error') or 'nothing was dropped'}"
                        )
                else:
                    row.update({"cache_drop_outcome": "not wired", "cache_drop_restart_done": False})
            finally:
                row.update(memory_peak.stage_fields())  # a failed load has its figures too, and no sampler left
        else:
            row["store_phase"] = (
                "measure"  # the build was an earlier claim (store.py): its times are recorded, not measured here
            )
            if eng_cls.COPY_KIND is None:
                raise store.StoreError(f"{arm} has no store copy, so its cell is one claim: {eng_cls.COPY_NOTE}")
            sdir = store.store_dir(store_root, arm, ds_id)
            meta = store.check_store(sdir, arm, ds_id, ds.base, spec.engine_metric, eng_cls)
            if arm.startswith("arcadedb") and "arcadedb_index_settings" not in meta:
                raise store.StoreError(f"{sdir}: built without a read-back of its index settings: build it again")
            copy_dir = os.path.join(workdir, f"measure-{run_id}")
            cfg.path = os.path.join(copy_dir, store.DB)
            row["store_copy_s"] = store.copy_store(os.path.join(sdir, store.DB), cfg.path)
            if store.tree_sha256(cfg.path) != meta["store_sha256"]:
                raise store.StoreError(f"{sdir}: the copy differs from the recorded SHA-256 of the stored bytes")
            # T6: the check above read the whole copy into the page cache; it leaves before the engine opens it (the open is the restart)
            pagecache.DROPS.reset()
            pagecache.DROPS.evict("store copy", cfg.path)
            row.update(pagecache.DROPS.fields(restart_done=False))
            if pagecache.DROPS.failed():
                row["outcome"] = "cache drop failed"
                raise store.StoreError(f"cache drop failed: {row['cache_drop_error']}")
            engine = eng_cls(cfg)
            engine.restore_state(meta.get("state") or {})  # a store built before `state` was recorded is embedded
            engine.open(existing=True)
            if eng_cls.in_test_container:
                engine.check_after_restart()
            meter.reset()  # the engine is open: what the harness did before it is out of the figures  # the copy, the hashes and the drop above are the harness's: the peaks count from here
            row["cache_drop_restart_done"] = True  # the engine started on the dropped copy
            if engine.row_count() != meta["n"]:
                raise store.StoreError(
                    f"{sdir}: the engine reads back {engine.row_count()} vectors from the copy, the build stored {meta['n']}"
                )
            engine.ingest_s, engine.index_s = meta["ingest_s"], meta["index_s"]
            row.update(
                {
                    # what the one build of this store took: not a figure of this run
                    "store_build": {
                        k: meta[k]
                        for k in ("ingest_s", "index_s", "build_s", "load_mem_owned_mib", "load_stages")
                        if k in meta
                    },
                    "disk_bytes": meta["disk_bytes"],  # of the built store: a copy fills the holes of sparse files
                    "store_sha256": meta["store_sha256"],
                    "store_logical_sha256": meta["logical_sha256"],
                    "store_copy_kind": meta["copy_kind"],
                    "store_built_at": meta["built_at"],
                    "store_engine_version": meta.get("engine_version"),
                    **{k: v for k, v in meta.items() if k.startswith("surrealdb_settle_")},
                    **{
                        k: v
                        for k, v in meta.items()
                        if k.endswith(("_index_settings", "_index_definition", "_index_ddl"))
                    },
                }
            )
        row["index_metric_readback"] = index_readback.check(
            engine, spec.engine_metric
        )  # the index answers with the distance the dataset asks for
        row.update({"breadth_kind": engine.breadth_kind, "breadth_note": engine.breadth_note or None})
        # Reopening a built index or opening a private copy can change the driver's placement.
        # Check again before either search path tunes or reads an operating point.
        if allocation:
            try:
                if cell_budget.driver_fields(memory_key="VECLANE_MEM_LIMIT_MB") != allocation:
                    raise ValueError("driver budget changed during vector setup")
            except (OSError, KeyError, ValueError) as exc:
                row.update(outcome="error", invalid_reason=sq.DRIVER_BUDGET, error=str(exc))
                limits.core.publish_cap_row(row)  # preserve the rejection if the supervisor ends cleanup
                return row
            row["driver_budget_rechecked"] = True
        note_server(row, engine)
        row.update(cell_budget.shared_fields(row, separate=False))
        row["cap_phase"] = "query"
        limits.core.publish_cap_row(
            row
        )  # the row so far: the supervisor completes it as `over cap` if a query has to be ended from outside (#866)
        row["timed_t0"] = (
            time.time()
        )  # the timed part starts here: the driver reads foreign load from this moment, not from the copy and the open (#878)
        if (
            spec.scope
        ):  # a search within a scope has its own passes (#899); the `finally` below ends its run like every other
            _measure_scoped(row, engine, spec, ds, cell, calibrate, calibrate_if_missing, oppoints_path, clients)
            row.update(meter.cpu_fields())
            require_cpu_reading(row)
            row.update(engine.row_fields())
            return row
        if engine.breadth_kind is None:
            point = {"outcome": "reached", "breadth": None, "recall": None, "tried": []}
        elif calibrate or (calibrate_if_missing and not load_oppoints(oppoints_path).get(cell + OPPOINT_TAG)):
            cal = cal_ds or ds  # a dataset with too few queries to hold some back chooses on the timed ones

            def measure(b):
                set_breadth(row, engine, b)
                ids, _ = run_search_pass(engine, cal.queries)
                return scoring.recall_by_score(spec.score_metric, ds.base, cal.queries, ids, cal.gt_scores, spec.tol)[0]

            point = scoring.select_operating_point(measure, target=scoring.CHOICE_TARGET)
            if oppoints_path:
                save_oppoint(oppoints_path, cell + OPPOINT_TAG, point)
            row["calibrated"] = True
        else:
            known = load_oppoints(oppoints_path).get(cell + OPPOINT_TAG)
            if not known:
                raise RuntimeError(
                    f"no operating point stored for {cell}; run the first run of the cell with --calibrate or --calibrate-if-missing"
                )
            point = known
        row["operating_breadth"] = point["breadth"]
        row["calibration_target"] = scoring.CHOICE_TARGET if engine.breadth_kind is not None else None
        row["calibration_recall10"] = point["recall"]
        row["calibration_tried"] = point["tried"] or None
        if engine.breadth_kind is not None:
            set_breadth(row, engine, point["breadth"])
        if clients:
            scored = functools.partial(scoring.recall_by_score, spec.score_metric, ds.base)
            client_cells.measure(
                row,
                engine,
                clients,
                ds.queries,
                None,
                lambda i, ids: (scored(ds.queries[i : i + 1], [ids], ds.gt_scores[i : i + 1], spec.tol)[0], 0, 0),
            )
            row.update(meter.cpu_fields())
            rec = row["recall10"]
            row["outcome"] = "reached" if point["outcome"] == "reached" and rec >= scoring.TARGET else "not reached"
            row["best_recall10"] = point["recall"] if point["outcome"] != "reached" else rec
            require_cpu_reading(row)
            row.update(engine.row_fields())
            return row
        n_warm = row["query_subset"]["warm"] if "query_subset" in row else len(ds.queries)
        first_ids, first = run_search_pass(engine, ds.queries[:n_warm])  # warm pass; its median is the cold figure
        first_recall, _ = scoring.recall_by_score(
            spec.score_metric, ds.base, ds.queries[:n_warm], first_ids, ds.gt_scores[:n_warm], spec.tol
        )
        row.update(cold_fields(row, first, first_recall))
        humemdb_engine.watch(engine)
        memory_peak.window_mark("start")
        t0 = time.perf_counter()
        ids, secs = run_search_pass(engine, ds.queries)
        wall = time.perf_counter() - t0
        memory_peak.window_mark("end", len(ds.queries))
        humemdb_engine.stop(engine, row)
        row.update(meter.cpu_fields())
        rec, _ = scoring.recall_by_score(spec.score_metric, ds.base, ds.queries, ids, ds.gt_scores, spec.tol)
        row["answers_sha256"] = answers_sha256(ids)
        row.update(scoring.latency_summary(secs))
        row["qps"] = len(ds.queries) / wall
        row["recall10"] = rec
        row["outcome"] = (
            ("reached" if rec >= scoring.TARGET else "not reached") if point["outcome"] == "reached" else "not reached"
        )
        row["best_recall10"] = point["recall"] if point["outcome"] != "reached" else rec
        require_cpu_reading(row)
        row.update(engine.row_fields())
    except limits.OverCap as e:
        row.update({"outcome": "over cap", "cap_s": e.cap_s, "error": str(e)})
    except CannotExpress as e:
        row.update({"outcome": "cannot express", "error": None, "reason": str(e)})
    except store.StoreError as e:
        row.update(
            {
                "outcome": row.get("outcome") if row.get("outcome") == "cache drop failed" else "error",
                "error": f"StoreError: {e}",
            }
        )
    except NotInstalled as e:
        row.update({"outcome": "error", "error": f"not installed: {e}"})
    except cell_budget.Rejected as e:  # the server's placement or limit, as the checks of the driver's own
        row.update(outcome="error", invalid_reason=sq.DRIVER_BUDGET, error=str(e))
    except Exception as e:  # a failure is a result
        row.update({"outcome": "error", "error": f"{type(e).__name__}: {e}"})
    finally:
        row.update(meter.stop())  # the last sample, before the engine closes
        humemdb_engine.stop(engine, row)  # what was counted before an error
        if arm in ("humemdb", "humemdb_server"):
            row.setdefault(humemdb_engine.FIELD, None)  # null: no timed search ran
        written = False
        try:
            if engine is not None and after is not None and changes.wanted(spec, row):
                written = True
                _finish_row(row, sampler)
                # Reserve the same tuning positions even on exact engines (#1068).
                _, idx = split_queries(len(full_ds.queries))
                evaluation = dataclasses.replace(
                    full_ds, queries=full_ds.queries[idx], gt_ids=full_ds.gt_ids[idx], gt_scores=full_ds.gt_scores[idx]
                )
                after(engine, row, evaluation)
        finally:  # also when the changes end the process (SIGTERM): the engine is closed
            if engine is not None:
                try:
                    engine.close()
                except Exception as e:
                    row["close_error"] = f"{type(e).__name__}: {e}"
            if store_root is not None:
                shutil.rmtree(
                    os.path.join(workdir, f"measure-{run_id}"), ignore_errors=True
                )  # the copy of the store is this run's own
            containers.sweep_dead_owners()  # also what this cell's own close missed, once its process is the only owner left to judge
            if not written:
                _finish_row(row, sampler)
    return row


def _finish_row(row, sampler):
    row["ended_at"] = time.time()
    if one_container.inside():
        row["cgroup_peak_mib"] = memory_peak.own_peak_mib()  # one peak, the test's container's, with the server in it
    if killed_inside():
        row["server_oom_killed"] = True
    row.update(sampler.stop())


def require_cpu_reading(row):
    """An answer whose CPU window could not be read (`cpu_meter_error`) is no valid run, as in the other lanes; a wrong answer stays one."""
    if row.get("cpu_meter_error") and row.get("outcome") in ("reached", "not reached"):
        row.update(outcome="error", error=row["cpu_meter_error"], invalid_reason=row["cpu_meter_error"])


def killed_inside():
    """True when the kernel killed a process of the test's one container for memory (or a child server's Java heap ran out)."""
    return one_container.inside() and (memory_peak.oom_kill_count() or 0) > 0


def append_row(path, row):
    line = json.dumps(row, default=str) + "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)
