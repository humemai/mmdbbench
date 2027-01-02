"""Command line of the vector lane: plan, check-data, build, cell, run-plan, verdict, smoke. See docs/reproduce-vector.md and PREREG-vector-lane.md."""

import argparse
import hashlib
import json
import math
import os
import statistics
import sys
import time

from . import cell as cellmod
from . import changes, contained, containers, datasets, engines, limits, queue_run, schedule, scoring, verdict

import bench_common  # noqa: E402  (engines puts experiments/ on sys.path)
import client_runner  # noqa: E402
import humemdb_pin  # noqa: E402
import one_container  # noqa: E402
import row_provenance  # noqa: E402
import shared_queue as sq  # noqa: E402
import worker_sets  # noqa: E402

PEAK_FACTOR = (
    1.2  # PREREG section 12: the need of a cell in the timed queue is 1.2 times its learned peak, never above the cap
)
HERE = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS = os.path.dirname(HERE)
ARM_DEPS = {
    "arcadedb_native": ["numpy==2.6.0", "arcadedb{spec}"],
    "arcadedb_jvm": ["numpy==2.6.0", "arcadedb-jvm{spec}"],
    "arcadedb_server": [
        "numpy==2.6.0"
    ],  # the server of the JVM image (arcadedb_build.image): no wheel, the client is the standard library
    "arcadedb_server_native": ["numpy==2.6.0"],  # the server of the native image
    "sqlite_vec1": [
        "numpy==2.6.0",
        "apsw==3.55.0.0",
    ],  # the SQLite library of the release that vec1 is pinned to (vec1_ext.py)
    "humemdb": ["numpy==2.6.0", humemdb_pin.REQUIREMENT],
    "humemdb_server": ["numpy==2.6.0", humemdb_pin.REQUIREMENT],
    "surrealdb": ["numpy==2.6.0", "surrealdb[embedded]==3.0.0"],
    "surrealdb_server": ["numpy==2.6.0", "surrealdb[embedded]==3.0.0"],
    "pgvector": ["numpy==2.6.0", "psycopg[binary]==3.3.11", "pgvector==0.5.1"],
    "qdrant": ["numpy==2.6.0", "qdrant-client==1.21.0"],
    "arangodb": ["numpy==2.6.0", "python-arango==8.4.0"],
}


def cell_argv(arm, ds, args_list, arcadedb_spec=""):
    """The command of one cell: `uv run` with the dependencies of its arm, then `python -m vector_lane cell ...`."""
    withs, uv_env = [], []
    for d in ARM_DEPS[arm] + ["h5py"]:
        withs += ["--with", d.format(spec=arcadedb_spec)]
    if engines.ENGINES[arm].in_test_container:
        # the interpreter runs inside the database's image too: the system's cannot (`one_container.python_paths`)
        # the variable, not `--managed-python`: uv refuses the flag when a kit sets UV_PYTHON_PREFERENCE
        uv_env = ["UV_PYTHON_PREFERENCE=only-managed"]
    return [
        "env",
        f"PYTHONPATH={EXPERIMENTS}",
        *uv_env,
        "uv",
        "run",
        "--no-project",
        *withs,
        "python",
        "-m",
        "vector_lane",
        "cell",
        "--arm",
        arm,
        "--dataset",
        ds,
        *args_list,
    ]


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def cmd_plan(a):
    cells = schedule.with_client_cells(schedule.cells_for_size(engines.support_table(), a.size))
    control = schedule.CONTROL_CELL if a.size == "small" else "sqlite_vec1/sift10m"
    s = schedule.build_schedule(cells, control=control, seed=a.seed, **sq.needed_kwargs(a))
    schedule.check_schedule(s)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    print(
        f"{len(s['cells'])} cells and the A/A copy {s['control']['copy']}, {s['needed']} valid runs per cell, run cap {s['run_cap_s']} s; seed {s['seed']}"
    )


def cmd_check_data(a):
    man = datasets.load_manifest(a.data_root)
    for ds_id, spec in datasets.SPECS.items():
        if spec.fmt == "bigann":
            p = os.path.join(a.data_root, spec.base)
            if not os.path.exists(p):
                print(f"{ds_id}: base file missing")
                continue
            n = datasets.rows_in_file(p, spec.dim, dtype=spec.dtype)
            hdr = datasets.read_header(p)[0]
            print(
                f"{ds_id}: base {n} rows from the file size (header says {hdr}); expected {spec.n_base}: {'ok' if n == spec.n_base else 'MISMATCH'}"
            )
    if man:
        bad = (
            [e["file"] for e in man["entries"] if os.path.getsize(os.path.join(a.data_root, e["file"])) != e["bytes"]]
            if all(os.path.exists(os.path.join(a.data_root, e["file"])) for e in man["entries"])
            else ["incomplete copy"]
        )
        print("manifest sizes:", "ok" if not bad else f"differ or missing: {bad}")
        return 0 if not bad else 1
    return 0


def smoke_files(data_root, spec):
    """(smoke base, smoke query) part files of a dataset in the layout `make-smoke-data` writes, or None where the full published file is there or the
    dataset is not in Big-ANN binary format (then a prefix of the real file is read)."""
    if spec.fmt != "bigann":
        return None, None
    base = os.path.join(data_root, spec.base)
    qfile = os.path.join(data_root, spec.queries)
    return (
        None if os.path.exists(base) else os.path.join(data_root, os.path.dirname(spec.base), "parts_base", "part000")
    ), (
        None
        if os.path.exists(qfile)
        else os.path.join(data_root, os.path.dirname(spec.queries), "parts_query", "part000")
    )


def cmd_cell(a):
    """One run of one cell, under the cap of one query seen from outside (#866): the run is a forked child of its own process group, writes the deadline of the
    query it is in into a slot file, and this process ends it, with its group and its container, when a query is past the cap plus the grace. It then writes the
    run's row as `over cap`. A run whose store build passed the load cap writes that row at once and opens nothing."""
    containers.install_term_handlers()  # the driver ends a `repeat` run with SIGTERM: the engine must still be closed (containers.py)
    if engines.ENGINES[a.arm].in_test_container and not one_container.inside():
        return cell_in_container(a)
    if one_container.inside():
        one_container.adopt()
    core = limits.core
    if getattr(a, "out", None):
        os.environ.setdefault("VECLANE_SERVER_LOG", os.path.abspath(a.out) + ".server.log")
    if a.store_root:
        rec = limits.over_cap_record(a.workdir, limits.load_name(a.arm, a.dataset))
        if rec:
            row = cellmod.base_row(a.arm, a.dataset, a.rep, a.mode, {})
            row.update(
                {
                    "outcome": rec.get("outcome", "over cap"),  # `out of memory` for a build killed for memory (#952)
                    "cap_s": rec["cap_s"],
                    "error": rec["error"],
                    "load_over_cap": True,
                    "store_phase": "measure",
                }
            )
            return _append_over_cap(a, row)
    os.makedirs(a.workdir, exist_ok=True)
    slot_path = os.path.join(a.workdir, f"cell-{os.getpid()}.cap")
    try:
        return core.run_supervised(lambda: _cell_once(a), slot_path, lambda slot, path: _record_killed(a, slot, path))
    finally:
        containers.sweep_dead_owners()  # the end of the claim: a killed run's container goes with it


def cell_in_container(a):
    """The cell as the one container of its test (`contained.py`). A cell that the kernel ended for memory before it wrote its row gets one here."""
    out = os.path.abspath(a.out) if a.out else None
    before = len(queue_run.read_log(out)) if out else 0
    before_changes = len(queue_run.read_log(changes.path_for(out))) if out else 0
    paths = [os.path.dirname(os.path.abspath(p)) for p in (a.out, a.oppoints) if p]
    for p in paths:
        os.makedirs(p, exist_ok=True)
    rc, oom, peak = contained.run(
        a.argv,
        engines.ENGINES[a.arm],
        cpus=a.cpus,
        mem_gib=a.mem_gib,
        workdir=a.workdir,
        data_root=a.data_root,
        writable=paths,
        # a part file named on the command may lie outside the data root; its folder is mounted, as is the built store's
        readable=[
            *([os.path.dirname(os.path.abspath(a.smoke_base))] if a.smoke_base else []),
            *([a.store_root] if a.store_root else []),
        ],
    )
    if oom and out:
        note_container_oom(a, out, (before, before_changes), rc, peak)
    return rc


def note_container_oom(a, out, seen, rc, peak):
    """The rows of a cell whose container ran out of memory: one here when the run wrote none, and one for the changes when it ended in them."""
    mine = os.environ.get("VECLANE_EXEC")
    before, before_changes = seen  # how many rows and changes rows were there before this run
    error = f"the test's container ran out of memory (exit {rc})"
    rows = [r for r in queue_run.read_log(out)[before:] if r.get("exec_id") == mine]
    if not rows:
        row = cellmod.base_row(a.arm, a.dataset, a.rep, a.mode, {})
        row.update(outcome="error", error=error, server_oom_killed=True, cgroup_peak_mib=peak)
        cellmod.append_row(out, row)
        return
    row = rows[-1]
    second = changes.path_for(out)
    if (
        rc
        and changes.wanted(datasets.SPECS[a.dataset], row)
        and not row.get("server_oom_killed")
        and not any(r.get("exec_id") == mine for r in queue_run.read_log(second)[before_changes:])
    ):
        lost = {k: row[k] for k in changes.COPIED if k in row}
        lost.update(
            workload=changes.WORKLOAD, cap_phase="changes", outcome="error", error=error, server_oom_killed=True
        )
        cellmod.append_row(second, lost)


def _append_over_cap(a, row):
    if a.out and os.environ.get("VECLANE_ROLE", "data") == "data":
        cellmod.append_row(a.out, row)
    print(json.dumps({k: row.get(k) for k in ("backend", "dataset", "rep", "outcome", "error")}))
    return 1


def _record_killed(a, slot, slot_path):
    """The run was ended from outside because a query passed the cap: its row is the one the run had published before its passes, with the over-cap fields."""
    core = limits.core
    hit = slot.overdue_entry(core.CAP_GRACE_S)
    late = os.path.exists(
        slot_path + ".late"
    )  # a step that came back after its deadline, inside the grace: the entry is disarmed already
    try:
        row = json.load(open(slot_path + ".partial"))
    except (OSError, ValueError):
        row = cellmod.base_row(a.arm, a.dataset, a.rep, a.mode, {})
    if row.get("invalid_reason") == sq.DRIVER_BUDGET:
        containers.sweep_dead_owners()
        return _append_over_cap(a, row)
    if hit and hit[0] == core.CELL_SLOT:
        scope, cap = "cell", hit[1]
        why = f"the cell passed its limit of {cap:g} s; the run was stopped from outside"
    elif row.get("cap_phase") == "load" and (hit is None or hit[1] != core.CAP_S or late):
        scope = "load"
        cap = hit[1] if hit else limits.load_cap_s(datasets.SPECS[a.dataset])
        why = f"the load with its index build passed its limit of {cap:g} s; the run was stopped from outside"
    else:
        scope, cap = "query", hit[1] if hit else core.CAP_S
        why = f"one query passed the cap of {cap:g} s; the run was stopped from outside"
    row.update(
        {
            "outcome": "over cap",
            "cap_s": cap,
            "cap_scope": scope,
            "error": why,
            "cap_enforced_by": "driver",
        }
    )
    if cellmod.killed_inside():
        row["server_oom_killed"] = True
    containers.sweep_dead_owners()
    if row.get("cap_phase") == "changes":
        _write(a, row, changes.path_for(a.out) if a.out else None)
        return 0
    return _append_over_cap(a, row)


def _cell_once(a):
    cpus = cellmod.parse_cpus(a.cpus or os.environ.get("VECLANE_CPUS", "")) or None
    smoke_base, smoke_query = a.smoke_base, None
    if a.smoke_data:
        smoke_base, smoke_query = smoke_files(a.data_root, datasets.SPECS[a.dataset])
    n_base, n_queries = a.n_base, a.n_queries
    if (
        a.smoke_data
    ):  # the stand-in files hold SMOKE_ROWS vectors and SMOKE_QUERIES queries: an explicit count still overrides
        n_base = n_base or SMOKE_ROWS
        n_queries = n_queries or SMOKE_QUERIES
    spec = datasets.SPECS[a.dataset]
    # the limit of the whole cell, counted from the start of the cell's process (the engine's opening included), enforced from outside it (#881)
    deadline = time.monotonic() + limits.cell_limit_s(spec) if limits.cell_limit_s(spec) else None
    written = []
    with limits.core.cell_limit(limits.cell_limit_s(spec)) as guard:

        def after(engine, row, ds):
            _check_cell_limit(guard, spec, row)
            _write(a, row)
            written.append(True)
            left = None if deadline is None else deadline - time.monotonic()
            second = changes.run(engine, row, ds, spec, a.data_root, left)
            _write(a, second, changes.path_for(a.out) if a.out else None)
            print(changes.line(second))

        row = cellmod.run_cell(
            a.arm,
            a.dataset,
            a.rep,
            a.mode,
            a.data_root,
            a.workdir,
            cpus,
            mem_gib=a.mem_gib,
            heap=a.heap,
            calibrate=a.calibrate,
            oppoints_path=a.oppoints,
            calibrate_if_missing=a.calibrate_if_missing,
            smoke_base=smoke_base,
            smoke_query=smoke_query,
            n_base=n_base,
            n_queries=n_queries,
            verify_sha=a.verify_sha,
            store_root=a.store_root,
            after=None if a.clients else after,  # the vector writes are a one-client test
            clients=a.clients,
        )
        if not written:
            _check_cell_limit(guard, spec, row)
    if not written:
        _write(a, row)
    print(
        json.dumps(
            {
                k: row.get(k)
                for k in (
                    "backend",
                    "dataset",
                    "rep",
                    "outcome",
                    "recall10",
                    "operating_breadth",
                    "p50_ms",
                    "qps",
                    "ingest_s",
                    "index_s",
                    "error",
                    "reason",
                )
            }
        )
    )
    return 0 if row.get("outcome") in ("reached", "not reached", "cannot express") else 1


def _check_cell_limit(guard, spec, row):
    """A run back after the deadline of its cell but inside the grace period is over its limit as well, and not a figure."""
    if guard.passed() and row.get("invalid_reason") != sq.DRIVER_BUDGET:
        row.update(
            {
                "outcome": "over cap",
                "cap_s": limits.cell_limit_s(spec),
                "cap_scope": "cell",
                "error": f"the cell passed its limit of {limits.cell_limit_s(spec):g} s",
                "cap_enforced_by": "cell",
            }
        )


def _write(a, row, path=None):
    if a.out and os.environ.get("VECLANE_ROLE", "data") == "data":
        cellmod.append_row(path or a.out, row)


def common_cell_args(a, out_dir):
    return [
        "--data-root",
        a.data_root,
        "--workdir",
        a.workdir,
        "--mem-gib",
        str(a.mem_gib),
        *(["--heap", a.heap] if a.heap else []),  # absent in the registered pass, which uses the common heap ceiling
        "--oppoints",
        os.path.join(out_dir, "oppoints.json"),
        "--out",
        os.path.join(out_dir, "rows.jsonl"),
    ]


def store_args(a, arm, clients):
    """`--store-root` for a test with a client count of an arm that has a store copy: it searches a copy of the built store. A test without a client count builds inside
    each of its runs (load time, build time and build memory are its results), as does an arm with no copy; its row says `store_phase` single."""
    stored = clients and getattr(a, "store_root", None) and engines.ENGINES[arm].COPY_KIND
    return ["--store-root", a.store_root] if stored else []


def build_argv(arm, ds, args_list, arcadedb_spec=""):
    """The command of the build phase of one cell, with the same dependencies as its measure runs."""
    argv = cell_argv(arm, ds, args_list, arcadedb_spec)
    argv[argv.index("cell")] = "build"
    return argv


def cmd_build(a):
    """Build the store of every copyable cell of the plan (or of --arm and --dataset) into --store-root: untimed, a `bulk` claim, never on the solo lane. A cell whose
    engine has no store copy is listed with the reason and stays one claim. A served arm's build runs in its one container, like its cells. The caller gives the
    memory limit of an embedded build: a scope around this command."""
    import subprocess

    containers.install_term_handlers()
    if a.one and engines.ENGINES[a.arm].in_test_container and not one_container.inside():
        return build_in_container(a)
    if a.one:
        if one_container.inside():
            one_container.adopt()
        cpus = cellmod.parse_cpus(a.cpus or "") or None
        try:
            meta = cellmod.build_cell(
                a.arm,
                a.dataset,
                a.store_root,
                a.data_root,
                a.workdir,
                cpus,
                mem_gib=a.mem_gib,
                heap=a.heap,
                smoke_base=a.smoke_base,
                n_base=a.n_base,
                n_queries=a.n_queries,
                verify_sha=a.verify_sha,
            )
        except cellmod.store.StoreError as exc:
            raise SystemExit(str(exc)) from exc
        print(
            json.dumps(
                {
                    k: meta.get(k)
                    for k in (
                        "arm",
                        "dataset",
                        "n",
                        "logical_sha256",
                        "store_sha256",
                        "copy_kind",
                        "ingest_s",
                        "index_s",
                        "build_s",
                        "skipped",
                    )
                }
            )
        )
        return 0
    if not a.schedule:
        raise SystemExit("build needs --schedule (every copyable cell of the plan) or --one with --arm and --dataset")
    s = json.load(open(a.schedule, encoding="utf-8"))
    spec = f"=={a.arcadedb}" if a.arcadedb else ""
    # Stale releases and missing index evidence require a fresh root.
    for cid in s["cells"]:
        arm, ds = schedule.split_cell(cid)
        if arm in ("humemdb", "humemdb_server", "surrealdb"):
            try:
                cellmod.store.read_meta(cellmod.store.store_dir(a.store_root, arm, ds), arm=arm)
            except cellmod.store.StoreError as exc:
                raise SystemExit(str(exc)) from exc
    rc = 0
    for arm, ds in dict.fromkeys(
        map(schedule.split_cell, s["cells"])
    ):  # the cells of all client counts share one store
        cid = schedule.cell_id(arm, ds)
        if engines.ENGINES[arm].COPY_KIND is None:
            print(f"{cid}: no store built, one claim: {engines.ENGINES[arm].COPY_NOTE}", flush=True)
            continue
        sdir = cellmod.store.store_dir(a.store_root, arm, ds)
        try:
            meta = cellmod.store.read_meta(sdir, arm=arm)
        except cellmod.store.StoreError as e:
            raise SystemExit(str(e)) from e
        if meta is not None:
            print(f"{cid}: store already built", flush=True)
            continue
        extra = [
            "--one",
            "--store-root",
            a.store_root,
            "--data-root",
            a.data_root,
            "--workdir",
            a.workdir,
            "--mem-gib",
            str(a.mem_gib),
            *(["--heap", a.heap] if a.heap else []),
            *(["--cpus", a.cpus] if a.cpus else []),
        ]
        name = limits.load_name(arm, ds)
        rec = limits.over_cap_record(a.workdir, name)
        if rec:  # a build that passed the cap or ran out of memory is not tried again; its record is what the later phases read
            outcome = rec.get("outcome", "over cap")
            print(f"{cid}: build {outcome} (record load_over_cap_{name}.json), not tried again", flush=True)
            continue
        argv = build_argv(arm, ds, extra, spec)
        # the build is a child process of this one: under the shared load cap (#866) it is ended from outside as a process group, its partial store removed and
        # its container swept; the dataset's own size picks the figure
        rc |= (
            limits.build_supervised(
                a.workdir,
                name,
                cellmod.store.store_dir(a.store_root, arm, ds),
                datasets.SPECS[ds],
                lambda argv=argv: subprocess.run(argv, check=False).returncode,
            )
            != 0
        )
        if limits.over_cap_error(a.workdir, name):
            containers.sweep_dead_owners()  # the killed build's container: its owner is gone now
    return int(rc)


def build_in_container(a):
    """The build of a served arm as the one container of its test (`contained.py`), so its server has the memory and cores it has in a cell."""
    for p in (a.store_root, a.workdir):
        os.makedirs(p, exist_ok=True)
    rc, oom, _ = contained.run(
        a.argv,
        engines.ENGINES[a.arm],
        cpus=a.cpus,
        mem_gib=a.mem_gib,
        workdir=a.workdir,
        data_root=a.data_root,
        writable=[a.store_root],
        readable=[os.path.dirname(os.path.abspath(a.smoke_base))] if a.smoke_base else [],
    )
    if oom:  # the supervisor of the build records `out of memory`; the container is gone, so it cannot ask it
        limits.core.publish_cap_row({"server_oom_killed": True}, ".oom")
        return rc or 1
    return rc


def cmd_run_plan(a):
    try:
        return run_plan(a)
    finally:
        containers.sweep_dead_owners()  # the end of the claim: nothing of this phase may stay up


def run_plan(a):
    s = json.load(open(a.schedule, encoding="utf-8"))
    os.makedirs(a.out_dir, exist_ok=True)
    spec = f"=={a.arcadedb}" if a.arcadedb else ""
    cfg = queue_config(a)
    peaks_path = a.peaks or os.path.join(a.out_dir, "peaks.json")
    peaks = json.load(open(peaks_path, encoding="utf-8")) if os.path.exists(peaks_path) else {}
    missing = [c for c in s["cells"] if c not in peaks]
    if a.phase == "calibrate":
        calibrate_cells(a, s, cfg, spec, missing, peaks, peaks_path)
        return 0
    if missing:  # the learned peaks come first: a cell absent from peaks.json is calibrated, once, never as data (PREREG section 12)
        calibrate_cells(a, s, cfg, spec, missing, peaks, peaks_path)
        peaks = json.load(open(peaks_path, encoding="utf-8")) if os.path.exists(peaks_path) else {}
    run_block(a, s, cfg, spec, schedule.queue_cells(s), peaks, peaks_path, calibration=False)
    return 0


def queue_config(a):
    """The workers config of the shared queue (worker_sets.py); without a budget and a margin the pass does not start."""
    try:
        return worker_sets.queue_config(a.budget_gb, a.margin_mb)
    except sq.QueueError as e:
        sys.exit(f"QUEUE_CONFIG: {e}")


def block_needs(a, cells, peaks, cfg, calibration, cap_mb=None):
    """The memory need of every cell of a block in MiB, before the margin. Calibration block: the lane cap (`--mem-gib`, 24 GiB), because nothing is known yet.
    Timed block: ceil(1.2 x the cell's learned peak), never above the cap; a cell with no learned peak needs the cap. The copy of the control cell takes the
    figure of its original. A cell whose need plus margin is above the whole budget stops the start (that is the only refusal)."""
    cap = cap_mb or a.mem_gib * 1024
    measured = (
        {}
        if calibration
        else {
            c: min(cap, int(math.ceil(PEAK_FACTOR * peaks[schedule.real_cell(c)])))
            for c in cells
            if schedule.real_cell(c) in peaks
        }
    )
    need, too_big = queue_run.split_by_need(cells, cap, measured, cfg)
    if too_big:
        sys.exit("QUEUE_CONFIG: " + "; ".join(f"{c}: {why}" for c, why in sorted(too_big.items())))
    return sq.share_max(need)  # every client count of one test is booked with the largest need among them


def timed_argv_for(a, spec, base, calibration):
    """`argv_for(job)` of a block: the command of one run of the job's cell (`base` is `common_cell_args`). `--smoke` runs every cell on the first
    `SMOKE_ROWS` vectors of the stand-in files `make-smoke-data` writes (the smoke of the mixed pass, humemai/mmdbbench#648); never a study."""

    def argv_for(job):
        arm, ds = schedule.split_cell(job["cell"])
        mode = (
            ["--mode", "calibration", "--calibrate"]
            if calibration
            else ["--mode", "parallel", "--calibrate-if-missing"]
        )
        smoke = (
            ["--smoke-data", "--n-base", str(SMOKE_ROWS), "--n-queries", str(SMOKE_QUERIES)]
            if getattr(a, "smoke", False)
            else []
        )
        clients = schedule.clients_of(job["cell"])
        counted = ["--clients", str(clients)] if clients else []
        stored = store_args(a, arm, clients)
        return cell_argv(arm, ds, base + ["--rep", str(job["rep"])] + mode + smoke + counted + stored, spec)

    return argv_for


def valid_figures(rows_path, log_path, mixed_pass=None):
    """{cell: [figure of each valid timed run, in finish order]} of a restart: what the spread rule reads (`verdict.run_figure`). The order is `cmd_verdict`'s
    (the record's `end`, falling back to its `start`), so a restart and the verdict pick the same first runs when runs of a cell finish out of start order."""
    qlog = queue_run.read_log(log_path)
    record_of = queue_run.record_index(qlog)
    found = []  # (end, cell, figure)
    for r in read_rows(rows_path):
        rec = record_of(r)
        if rec is not None and r.get("mode") == "parallel" and r.get("mixed_pass") == mixed_pass:
            if rec.get("outcome") not in verdict.CENSORED and verdict.run_valid(r, rec, rec["foreign_busy_cores"])[0]:
                found.append((rec.get("end") or rec.get("start") or 0.0, rec["cell"], verdict.run_figure(r)))
    for x in finished_without_row(
        qlog, mixed_pass
    ):  # the run cap, out of memory at the full cap: finished runs with no figure (#878)
        found.append((x.get("end") or x.get("start") or 0.0, x["cell"], None))
    out = {}
    for _, cell, fig in sorted(found, key=lambda t: t[0]):
        out.setdefault(cell, []).append(fig)
    return out


def finished_without_row(qlog, mixed_pass=None):
    """The queue records of runs that ended with no row of their own and count as finished runs of their cell: stopped at the run cap (`did not finish`) or killed for memory at the
    full cap (`out of memory`). A restart counts them and does not repeat them (#878)."""
    return [
        x
        for x in qlog
        if x.get("outcome") in verdict.CENSORED and not x.get("invalid_reason") and x.get("mixed_pass") == mixed_pass
    ]


def valid_settled(rows_path, log_path, mixed_pass=None):
    """{cell: outcome} of the cells a finished run of this pass already settled (over its limit, did not finish, out of memory at the full cap): a restart starts none of their jobs (#878)."""
    out = {}
    record_of = queue_run.record_index(queue_run.read_log(log_path))
    for r in read_rows(rows_path):
        rec = record_of(r)
        if rec is not None and r.get("mode") == "parallel" and r.get("mixed_pass") == mixed_pass:
            outcome = verdict.run_outcome(r, rec)  # the record's: an `over cap` row at the cap may be out of memory
            if outcome in sq.SETTLING_OUTCOMES and verdict.run_valid(r, rec, rec["foreign_busy_cores"])[0]:
                out.setdefault(rec["cell"], outcome)
    for x in finished_without_row(queue_run.read_log(log_path), mixed_pass):
        out.setdefault(x["cell"], x["outcome"])
    for cell, outcome in list(out.items()):
        if outcome == "wrong":
            out.setdefault(queue_run.twin_of(cell), outcome)
    return out


def valid_have(rows_path, log_path, calibration, mixed_pass=None):
    """Valid runs of a restart per cell: read from the logged records (they have the cell), never from the first queue: top-up jobs (`t1-000`) are not in
    it. Only the rows of this pass count: a mixed pass (`mixed_pass` = its id) counts the rows with its id, a per-lane pass the rows with none."""
    have = {}
    record_of = queue_run.record_index(queue_run.read_log(log_path))
    for r in read_rows(rows_path):
        rec = record_of(r)
        if (
            rec is not None
            and rec.get("outcome") not in verdict.CENSORED  # counted once, from its record
            and r.get("mode") == ("calibration" if calibration else "parallel")
            and r.get("mixed_pass") == mixed_pass
        ):
            ok, _ = verdict.run_valid(
                r, None if calibration else rec, rec["foreign_busy_cores"], foreign_voids=not calibration
            )
            if ok:
                have[rec["cell"]] = have.get(rec["cell"], 0) + 1
    if not calibration:
        for x in finished_without_row(queue_run.read_log(log_path), mixed_pass):
            have[x["cell"]] = have.get(x["cell"], 0) + 1
    return have


def run_block(a, s, cfg, spec, cells, peaks, peaks_path, calibration, cap_mb=None, name_tag=""):
    """One block of the queue: the calibration block (each missing cell once, never data) or the timed queue (every cell until 5 valid runs)."""
    tag = ("_CALIBRATION" if calibration else "") + name_tag
    if not cells:
        print("calibration: every cell has a learned peak, nothing to calibrate", flush=True)
        return
    needs = block_needs(a, cells, peaks, cfg, calibration, cap_mb)
    n_order = max(1, min(cfg.n, len(cells)))
    q = sq.build_queue(
        cells,
        n_order,
        needed=1 if calibration else s["needed"],
        seed=s["seed"],
        **({} if calibration else {k: s[k] for k in ("needed_spread", "spread_limit") if k in s}),
    )
    if calibration:
        for j in q["jobs"]:
            j["job"] = "c" + j["job"][1:]
    else:
        q["full_mb"] = {
            c: a.mem_gib * 1024 for c in cells
        }  # a run that ends for memory below this is queued again at it, for every arm alike (#878)
    probs = sq.check_queue(q)
    with open(os.path.join(a.out_dir, f"queue{tag}.json"), "w", encoding="utf-8") as f:
        json.dump(
            dict(
                q,
                config=cfg.as_dict(),
                needs_mb=needs,
                control=s["control"],
                run_cap_s=s["run_cap_s"],
                problems=probs,
                calibration=calibration,
                peak_factor=PEAK_FACTOR,
                peaks_file=peaks_path,
            ),
            f,
            indent=1,
        )
    what = "calibration block (never data)" if calibration else "queue"
    print(
        f"{what}: {len(q['jobs'])} runs of {len(cells)} cells on {cfg.n} workers of {cfg.share} cpus on {cfg.placement}, memory budget {cfg.budget_mb} MiB, score {q['score']}",
        flush=True,
    )
    if probs:
        sys.exit("QUEUE_PROBLEMS: " + "; ".join(probs[:5]))
    if a.dry_run:
        dry_run(a, cfg, q, needs, s, title=what)
        return
    base = common_cell_args(a, a.out_dir)
    rows_path = os.path.join(a.out_dir, f"rows{'_CALIBRATION' if calibration else ''}.jsonl")
    if calibration:
        base = base[: base.index("--out")] + ["--out", rows_path]
    log_path = os.path.join(a.out_dir, f"queue{tag}.jsonl")

    argv_for = timed_argv_for(a, spec, base, calibration)
    # a calibration block holds only cells with no peak, so no earlier run of one counts: a run that filled its first limit is valid and still measured again (#794)
    have = {} if calibration else valid_have(rows_path, log_path, calibration)
    figures = {} if calibration else valid_figures(rows_path, log_path)

    def save_learned_peaks(job=None, record=None):
        """A calibration run's peak is written as the run ends, not when the block ends: an interrupted calibration keeps what it measured (#878)."""
        save_peaks_file(a, rows_path, log_path, peaks_path)

    if not calibration:
        row_provenance.require_known("start the pass", smoke=a.no_cgroup)
    res = queue_run.run_queue_phase(
        cfg,
        q,
        needs,
        argv_for,
        lambda: read_rows(rows_path),
        log_path,
        cgroup=not a.no_cgroup,
        have=have,
        have_figures=figures,
        settled={} if calibration else valid_settled(rows_path, log_path),
        cap_s=s["run_cap_s"],
        busy_required=not calibration,
        throttle_voids=not calibration,  # a calibration run measures a memory peak: heat is recorded, never a reason
        full_mb=a.mem_gib * 1024,
        calibration=calibration,
        change_rows=lambda: read_rows(changes.path_for(rows_path)),
        after_run=save_learned_peaks if calibration else None,
    )
    print(
        f"{what} done: valid runs {sum(res['valid'].values())}, cells short {res['short']}, broken {res['broken'] or 'none'}, stopped {res['stopped'] or 'none'}, never started {len(res['dropped'])}"
    )
    with open(
        os.path.join(a.out_dir, f"result{tag}.json"), "w", encoding="utf-8"
    ) as f:  # what the pass says about the cells it could not complete
        json.dump(
            {
                "valid": res["valid"],
                "short": res["short"],
                "broken": res["broken"],
                "stopped": res["stopped"],
                "never_started": len(res["dropped"]),
                "topup_blocks": len({j["block"] for j in res["topups"]}) if res.get("topups") else 0,
            },
            f,
            indent=1,
        )
    if calibration:
        learned = save_peaks_file(a, rows_path, log_path, peaks_path)
        lost = sorted(c for c in cells if c not in learned)
        print(
            f"learned peaks of {len(learned)} cells written to {peaks_path}; no peak read for {lost or 'none'} (these cells need the cap)"
        )


def save_peaks_file(a, rows_path, log_path, peaks_path):
    """Merge what the calibration runs on file say into peaks.json, atomically, and the censored ones into the file beside it (`sq.write_marks`). Returns the
    peaks learned from those runs."""
    marks = {}
    learned = queue_run.learn_peaks(
        qlog=queue_run.read_log(log_path),
        rows=read_rows(rows_path),
        full_mb=a.mem_gib * 1024,
        changes=read_rows(changes.path_for(rows_path)),
        marks=marks,
    )
    had = {}
    if os.path.exists(peaks_path):
        with open(peaks_path, encoding="utf-8") as f:
            had = json.load(f)
    tmp = peaks_path + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dict(had, **learned), f, indent=1, sort_keys=True)
    os.replace(tmp, peaks_path)
    sq.write_marks(os.path.dirname(os.path.abspath(peaks_path)), marks)
    return learned


FIRST_LIMIT_GIB = 8  # the first limit of a calibration run: several fit the budget at once; a run that reaches 95 percent of it, or fails for memory, runs again at the cap (#878)


def calibrate_cells(a, s, cfg, spec, cells, peaks, peaks_path):
    """The calibration of `cells` in two steps (PREREG-vector-lane.md section 12, #878): every cell first runs once under the first limit (`--calibration-first-gb`, 8 GiB); a cell whose run reached
    95 percent of it, or failed for memory, runs again at the lane cap. A peak is written as each run ends (`run_block`). The engine's own settings follow the lane's `--mem-gib` in both steps."""
    cap = a.mem_gib * 1024
    first = int(round(float(getattr(a, "calibration_first_gb", FIRST_LIMIT_GIB) or 0) * 1024))
    if not cells:
        return
    if not first or first >= cap or a.no_cgroup:
        run_block(a, s, cfg, spec, cells, peaks, peaks_path, calibration=True)
        return
    log_path = os.path.join(a.out_dir, "queue_CALIBRATION.jsonl")
    over = set(cells_over_first_limit(log_path, cells, cap))  # a restart: these go to the cap at once
    step1 = [c for c in cells if c not in over]
    if step1:
        run_block(a, s, cfg, spec, step1, peaks, peaks_path, calibration=True, cap_mb=first)
        if a.dry_run:
            return  # nothing ran: there is no first-step result to read
    again = cells_over_first_limit(log_path, cells, cap)
    peaks = json.load(open(peaks_path, encoding="utf-8")) if os.path.exists(peaks_path) else {}
    again = sorted(
        set(again) | {c for c in cells if c not in peaks}
    )  # no peak after the first step (a failure): the lane cap decides
    if again:
        print(
            f"calibration: {len(again)} cells go to the lane cap of {cap} MiB (they reached the first limit or failed)",
            flush=True,
        )
        run_block(a, s, cfg, spec, again, peaks, peaks_path, calibration=True, cap_mb=cap, name_tag="_FALLBACK")


def cells_over_first_limit(log_path, cells, cap_mb):
    """The cells with a calibration run below the cap that reached its limit (`queue_run.reached_limit`, over the rows beside the log)."""
    rows_path = os.path.join(os.path.dirname(log_path), "rows_CALIBRATION.jsonl")
    readings = queue_run.run_readings(read_rows(rows_path), read_rows(changes.path_for(rows_path)))
    return sorted(
        {
            r["cell"]
            for r in queue_run.read_log(log_path)
            if r["cell"] in set(cells)
            and not r.get("invalid_reason")
            and (r.get("need_mb") or 0) < cap_mb
            and queue_run.reached_limit(r, readings(r), cap_mb)
        }
    )


def dry_run(a, cfg, q, peaks, s, show=10, title="queue"):
    """Print the first `show` starts the queue would make, with their cores and memory, without starting any engine: the real admission code runs
    over fake runs that last a made-up time (60 to 600 s from the cell name), so the first starts are the real ones and later ones are only an example."""
    import hashlib

    class Fake:
        def __init__(self, end, clock):
            self.end, self.clock = end, clock

        def poll(self):
            return 0 if self.clock() >= self.end else None

        def kill(self):
            self.end = 0

    now = [0.0]
    starts, active = [], []

    def start(job, cpus, need):
        d = 60 + int(hashlib.sha256(job["cell"].encode()).hexdigest()[:4], 16) % 541
        active[:] = [(e, n) for e, n in active if e > now[0]]
        active.append((now[0] + d, need))
        starts.append((job, cpus, need, now[0], sum(n for _, n in active)))
        return Fake(now[0] + d, lambda: now[0])

    def sleep(dt):
        now[0] += dt

    sq.run_queue(
        cfg,
        q,
        peaks,
        start,
        lambda job, proc, rec: None,
        clock=lambda: now[0],
        sleep=sleep,
        poll_s=5.0,
        log=lambda *_: None,
    )
    print(
        f"dry run, {title}: first {show} of {len(starts)} starts with made-up run times of 60 to 600 s; nothing was started"
    )
    for job, cpus, need, t, used in starts[:show]:
        print(
            f"  t={t:5.0f} s  {job['job']}  {job['cell']:<28} rep {job['rep']}  worker {job['worker']} cpus {cpus:<6} need {need:>6} MiB  declared in use {used:>6} of {cfg.budget_mb} MiB"
        )
    return 0


def cmd_verdict(a):
    """The mixed-load figure of every cell and the A/A control, from rows.jsonl and queue.jsonl (PREREG section 12). A cell with more valid runs than
    needed is read by its first 3 valid runs in finish order, or its first 5 when those 3 spread by more than 5 percent (the rule saved in the schedule, `sq.runs_used`, #731); a copy of the control cell is read by the job's queue cell, not by its arm and dataset."""
    rows = read_rows(os.path.join(a.out_dir, "rows.jsonl"))
    rule_holder = json.load(
        open(getattr(a, "schedule", None) or os.path.join(a.out_dir, "queue.json"), encoding="utf-8")
    )
    ctl = rule_holder["control"]
    pass_id = getattr(
        a, "pass_id", None
    )  # a mixed pass reads its own rows and records; standalone, the ones that have no pass id
    qlog = [x for x in queue_run.read_log(os.path.join(a.out_dir, "queue.jsonl")) if x.get("mixed_pass") == pass_id]
    rows = [r for r in rows if r.get("mixed_pass") == pass_id]
    not_run = {r["cell"]: r for r in rows if r.get("not_run_after")}  # their test without a client count failed
    row_provenance.refuse_mix([r for r in rows if r.get("role", "data") == "data"], "analyse")
    record_of = queue_run.record_index(
        qlog
    )  # the logged records have the cell of every run, top-up jobs (`t1-000`) included
    valid, attempts, invalid, refused = {}, {}, {}, {}
    for r in sorted(
        (r for r in rows if record_of(r)), key=lambda r: record_of(r).get("end") or record_of(r).get("start") or 0.0
    ):  # the order the runs finished: the order the queue read their figures in (#731)
        if r.get("mode") != "parallel" or r.get("role", "data") != "data":
            continue
        rec = record_of(r)
        if rec.get("outcome") in verdict.CENSORED:
            continue  # the run is counted once, from its record, below
        cid = rec["cell"]
        ok, why = verdict.run_valid(r, rec, rec["foreign_busy_cores"])
        attempts[cid] = attempts.get(cid, 0) + 1
        if ok:
            valid.setdefault(cid, []).append(dict(r, _end=rec.get("end") or rec.get("start") or 0.0))
        else:
            refused.setdefault(cid, []).append(r)  # no figure, but it says which durability setting ran
        if not ok and not why.startswith((*sq.HOST_REASONS, "wrong cpus")):
            invalid.setdefault(cid, []).append(why)  # invalid for the cell's own reason (an error), not the host's
    # a run that ended with no row of its own and counts as finished (the run cap, out of memory at the full cap) is a censored run of its cell (#878)
    for rec in qlog:
        if rec.get("outcome") in verdict.CENSORED:
            attempts[rec["cell"]] = attempts.get(rec["cell"], 0) + 1
            if rec.get("invalid_reason"):
                continue
            valid.setdefault(rec["cell"], []).append(
                {
                    "outcome": rec["outcome"],
                    "exec_id": rec.get("exec_id"),
                    "job": rec["job"],
                    "_end": rec.get("end") or rec.get("start") or 0.0,
                }
            )
    for runs in valid.values():
        runs.sort(key=lambda r: r["_end"])
    second = {}  # the changes row of a run, by the id its cell row has; the first one written wins
    for r in read_rows(changes.path_for(os.path.join(a.out_dir, "rows.jsonl"))):
        if r.get("mixed_pass") == pass_id and r.get("role", "data") == "data":
            second.setdefault(r.get("exec_id") or r.get("job"), r)
    cells, changed = {}, {}
    for cid in sorted({x["cell"] for x in qlog} | set(rule_holder.get("cells", [])) | {ctl["copy"]}):
        rs = valid.get(cid, [])
        runs = sq.runs_used(rs, verdict.run_figure, rule_holder)
        counts = {}
        for r in rs:
            counts[verdict.run_outcome(r, None)] = counts.get(verdict.run_outcome(r, None), 0) + 1
        for why in invalid.get(cid, []):
            counts[why] = counts.get(why, 0) + 1
        censor = [verdict.run_outcome(r, None) for r in runs if verdict.run_outcome(r, None) in verdict.CENSORED]
        every = sorted(
            rs + (valid.get(ctl["copy"], []) if cid == ctl.get("cell") else []), key=lambda r: r.get("_end", 0.0)
        )  # one wrong run of the cell or of its A/A copy ends it as `wrong`
        wrong_at = next((i for i, r in enumerate(every) if verdict.run_outcome(r, None) == "wrong"), None)
        if wrong_at is not None:
            outcome, fig = "wrong", {"n": 0, "index_mean": None, "index_sd": None}
        elif censor:
            outcome, fig = (
                censor[0],
                {"n": 0, "index_mean": None, "index_sd": None},
            )  # over the limit, not finished or out of memory: that outcome, no figure
        else:
            fig = verdict.cell_figure(runs)
            outcome = "answered" if rs else "not run"
            if len(invalid.get(cid, [])) >= sq.MAX_OWN_INVALID and len(rs) < sq.runs_owed(
                [verdict.run_figure(r) for r in rs], rule_holder
            ):
                outcome, fig = (
                    "broken",
                    {"n": 0, "index_mean": None, "index_sd": None},
                )  # three runs invalid for the cell's own reason: its outcome and the reasons, no number (#878)
            elif runs and all(r.get("outcome") == "not reached" for r in runs):
                outcome = "not reached"  # a finished run (recall under the floor): no speed; the recall stays on the figure (#881)
        fig.update(
            {
                "outcome": outcome,
                "censored": outcome in verdict.CENSORED or outcome in ("not run", "broken"),
                "outcomes": counts,
                "reasons": sorted(set(invalid.get(cid, []))),
            }
        )
        if wrong_at is not None:
            fig["right_before_wrong"] = sum(
                1 for r in every[:wrong_at] if verdict.run_outcome(r, None) not in verdict.CENSORED
            )
        fig["spread_over_limit"] = verdict.spread_flag([verdict.run_figure(r) for r in rs], rule_holder)
        durability = engines.bc.durability_of([*rs, *refused.get(cid, [])])
        if durability:
            fig["durability"] = durability
        # A run on a prebuilt store has no load time and so no run index, but it has its search figures.
        if fig.get("n") or any(isinstance(fig.get(m), dict) for m in verdict.SPEED_METRICS):
            fig["resources"] = verdict.resource_figures(runs, speedless=verdict.speed_rejected)
        memory = verdict.load_memory_figures(runs)
        if memory:  # none of a cell that searched a copy of a built store: it loaded nothing
            fig["load_memory"] = memory
        fig["n_valid"] = len(rs)
        fig["runs_used"] = [
            r.get("exec_id") or r.get("job") for r in runs
        ]  # the executions the figure is read from (a restart reuses a job id, #733); the others stay in rows.jsonl
        fig["attempts"] = attempts.get(cid, 0)
        fig["did_not_finish"] = sum(1 for r in rs if verdict.run_outcome(r, None) == "did not finish")
        fig["outcomes_of_runs_used"] = sorted({verdict.run_outcome(r, None) for r in runs}, key=str)
        recalls = [r["recall10"] for r in runs if r.get("recall10") is not None]
        fig[
            "recall10"
        ] = {  # the page prints the recall next to every speed: the lowest and the mean of the runs the figure is read from (#881)
            "min": min(recalls) if recalls else None,
            "mean": sum(recalls) / len(recalls) if recalls else None,
            "median": statistics.median(recalls) if recalls else None,
            "max": max(recalls) if recalls else None,
            "runs_with_a_speed": sum(1 for r in runs if verdict.run_index(r) is not None),
        }
        if cid in not_run and not rs:
            fig.update(outcome=not_run[cid]["outcome"], censored=True, error=not_run[cid]["error"])
            fig["not_run_after"] = not_run[cid]["not_run_after"]
        cells[cid] = fig
        mine = [second[x] for x in fig["runs_used"] if x in second]
        if mine:
            changed[cid] = verdict.changes_figure(mine, rule_holder)
            # one wrong run ends the entry as `wrong`: also one the figure is not read from, or one of the A/A copy
            ran = [second[x] for x in ((r.get("exec_id") or r.get("job")) for r in every) if x in second]
            changed[cid] = verdict.changes_figure(
                [*mine, *(r for r in ran if r.get("outcome") == "wrong" and r not in mine)], rule_holder
            )
    pass_result = {}
    for rpath in getattr(a, "result", None) or [os.path.join(a.out_dir, "result.json")]:
        if not os.path.exists(rpath):  # a mixed pass that ran one part only has one status file
            continue
        with open(rpath, encoding="utf-8") as f:
            status = json.load(f)
        for k in ("short", "broken", "stopped"):
            v = status.get(k)
            if isinstance(v, dict):
                pass_result[k] = {**(pass_result.get(k) or {}), **v}
            elif v is not None:
                pass_result[k] = [*(pass_result.get(k) or []), *v]
    lane = getattr(a, "lane", None)
    if lane:  # a mixed pass's result holds the cells of every lane as `<lane>|<cell>`: this lane's own, by its cell id
        pre = lane + "|"
        pass_result = {
            k: {c[len(pre) :]: v for c, v in x.items() if c.startswith(pre)}
            if isinstance(x, dict)
            else [c[len(pre) :] for c in x if c.startswith(pre)]
            for k, x in pass_result.items()
            if k in ("short", "broken", "stopped") and x is not None
        }
    result = {
        "pass": {k: pass_result.get(k) for k in ("short", "broken", "stopped")},
        "cells": cells,
        "changes": changed,  # `changing_top10` per engine (#907); apart from `cells`, which nothing of it touches
        "aa_control": dict(
            verdict.aa_control(
                sq.runs_used(valid.get(ctl["cell"], []), verdict.run_figure, rule_holder),
                sq.runs_used(valid.get(ctl["copy"], []), verdict.run_figure, rule_holder),
                min_runs=sq.aa_min_runs(rule_holder),
            ),
            cell=ctl["cell"],
            copy=ctl["copy"],
        ),
    }
    text = json.dumps(result, indent=1)
    path = os.path.join(a.out_dir, "verdict.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text + "\n")
    os.replace(path + ".tmp", path)
    print(text)
    return 0


SMOKE_ROWS, SMOKE_QUERIES, SMOKE_CENTERS = 10_000, 100, 32


def cmd_make_smoke_data(a):
    """Tiny synthetic stand-ins in the layout `smoke` reads (the first part of the published base and query files, Big-ANN binary format): a mixture of Gaussians (unit length where the metric is inner product), so
    that a graph index can reach the recall floor at a small breadth. Not a dataset of the lane: the answers are computed by brute force (`bruteforce-smoke`)."""
    import numpy as np

    for ds_id in a.datasets:
        spec = datasets.SPECS[ds_id]
        rng = np.random.default_rng(int.from_bytes(hashlib.sha256(f"smoke/{ds_id}".encode()).digest()[:8], "little"))
        centers = rng.normal(size=(SMOKE_CENTERS, spec.dim)).astype(np.float32)
        if (
            spec.fmt == "hdf5"
        ):  # the published file is one HDF5 file (train, test, neighbors, distances); the smoke recomputes the answers on its prefix
            import h5py

            path = os.path.join(a.data_root, spec.hdf5)
            if os.path.exists(
                path
            ):  # a real published file may sit in this root: only a stand-in of an earlier run (it carries the attribute) is replaced
                try:
                    with h5py.File(path, "r") as old:
                        standin = bool(old.attrs.get("mmdbbench_smoke_standin", False))
                except OSError:
                    standin = False
                if not standin:
                    raise SystemExit(
                        f"{path} exists and is not a stand-in of make-smoke-data: it will not be overwritten"
                    )
            os.makedirs(os.path.dirname(path), exist_ok=True)

            def pick(n):
                return centers[rng.integers(0, SMOKE_CENTERS, n)] + 0.3 * rng.normal(size=(n, spec.dim)).astype(
                    np.float32
                )

            tmp = (
                path + ".tmp"
            )  # written aside and renamed, so an interrupted write leaves no half file under the real name
            with h5py.File(tmp, "w") as f:
                f.attrs["mmdbbench_smoke_standin"] = True
                f["train"] = pick(SMOKE_ROWS).astype("<f4")
                f["test"] = pick(SMOKE_QUERIES).astype("<f4")
                f["neighbors"] = np.zeros((SMOKE_QUERIES, 100), dtype="<u4")  # replaced by brute force in the smoke
                f["distances"] = np.zeros((SMOKE_QUERIES, 100), dtype="<f4")
            os.replace(tmp, path)
            print(f"{path}: {SMOKE_ROWS} x {spec.dim}")
            continue
        for rel, n, part in ((spec.base, SMOKE_ROWS, "parts_base"), (spec.queries, SMOKE_QUERIES, "parts_query")):
            x = centers[rng.integers(0, SMOKE_CENTERS, n)] + 0.3 * rng.normal(size=(n, spec.dim)).astype(np.float32)
            if spec.dtype == "u1":
                x = np.clip(np.rint(128 + 24 * x), 0, 255)
            elif spec.similarities:
                x *= 0.5 if part == "parts_base" else 0.03
            elif spec.engine_metric in ("ip", "cosine"):
                x /= np.linalg.norm(x, axis=1, keepdims=True)
            path = os.path.join(a.data_root, os.path.dirname(rel), part, "part000")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(np.array([n, spec.dim], dtype="<u4").tobytes())
                f.write(x.astype(spec.dtype).tobytes())
            print(f"{path}: {n} x {spec.dim}")
    return 0


def _smoke_changes(a, engine, row, ds, spec):
    second = changes.run(engine, row, ds, spec, a.data_root)
    cellmod.append_row(os.path.join(a.out_dir, "smoke_changes_rows.jsonl"), second)
    print(changes.line(second))
    return second


def smoke_in_container(a, arm, ds_id):
    """The smoke of one cell of an arm that runs in the test's one container."""
    argv = ["smoke", "--arms", arm, "--datasets", ds_id]
    for flag, value in (
        ("--data-root", a.data_root),
        ("--workdir", a.workdir),
        ("--out-dir", a.out_dir),
        ("--mem-gib", a.mem_gib),
        ("--durability", a.durability),
        ("--cpus", a.cpus),
        ("--heap", a.heap),
        ("--n-base", a.n_base),
        ("--n-queries", a.n_queries),
        ("--clients", a.clients),
    ):
        if value is not None:
            argv += [flag, str(value)]
    rc, _, _ = contained.run(
        argv,
        engines.ENGINES[arm],
        cpus=a.cpus,
        mem_gib=a.mem_gib,
        workdir=a.workdir,
        data_root=a.data_root,
        writable=[a.out_dir],
    )
    return rc


def cmd_smoke(a):
    """Every scheduled arm on a 10,000-vector prefix with brute-force answers (labelled bruteforce-smoke), seconds, nothing timed."""
    containers.install_term_handlers()
    if one_container.inside():
        one_container.adopt()
    if a.clients:  # a smoke checks that the test works: a short window, which `MMDB_CLIENTS_RUN_S` still overrides
        os.environ.setdefault(client_runner.RUN_ENV, "1")
    rc = 0
    os.makedirs(a.out_dir, exist_ok=True)
    for arm in a.arms or engines.SCHEDULED:
        for ds_id in a.datasets:
            if engines.ENGINES[arm].in_test_container and not one_container.inside():
                rc |= smoke_in_container(a, arm, ds_id) != 0
                continue
            spec = datasets.SPECS[ds_id]
            smoke_base, smoke_query = smoke_files(a.data_root, spec)
            if spec.engine_metric not in engines.ENGINES[arm].metrics:
                print(f"{arm}/{ds_id}: cannot express ({spec.engine_metric})")
            second = []
            row = cellmod.run_cell(
                arm,
                ds_id,
                1,
                "smoke",
                a.data_root,
                a.workdir,
                cellmod.parse_cpus(a.cpus) if a.cpus else None,
                mem_gib=a.mem_gib,
                heap=a.heap,
                calibrate=True,
                clients=a.clients,
                oppoints_path=os.path.join(a.out_dir, "oppoints.json"),
                smoke_base=smoke_base,
                smoke_query=smoke_query,
                n_base=a.n_base,
                n_queries=a.n_queries,
                durability=a.durability,
                after=None
                if a.clients
                else lambda engine, row, ds, spec=spec: second.append(_smoke_changes(a, engine, row, ds, spec)),
            )
            cellmod.append_row(os.path.join(a.out_dir, "smoke_rows.jsonl"), row)
            if any(x["outcome"] in ("error", "wrong", "over cap") for x in second):
                rc = 1  # the smoke is the one run of the real write forms before a pass
            print(
                arm,
                ds_id,
                row.get("outcome"),
                row.get("recall10"),
                row.get("operating_breadth"),
                row.get("p50_ms"),
                row.get("error") or row.get("reason") or "",
            )
            near = (
                row.get("outcome") == "not reached" and (row.get("best_recall10") or 0) >= scoring.SMOKE_BEST_FLOOR
            )  # a fresh graph index a few points under the target still passes the smoke
            rc |= not (row.get("outcome") in ("reached", "cannot express") or near)
            print(
                json.dumps(
                    {
                        k: row.get(k)
                        for k in ("durability_class_engine", "durability_readback", "recall10", "gt_source")
                    },
                    default=str,
                )
            )
    return int(rc)


def parser():
    p = argparse.ArgumentParser(prog="vector_lane")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("--size", choices=("small", "large"), default="small")
    sq.add_needed_args(s)
    s.add_argument("--out", required=True)
    s.add_argument("--seed", type=int, default=schedule.SEED)
    s.set_defaults(f=cmd_plan)
    s = sub.add_parser("check-data")
    s.add_argument("--data-root", required=True)
    s.set_defaults(f=cmd_check_data)

    def cellopts(s):
        s.add_argument("--data-root", required=True)
        s.add_argument("--workdir", default=bench_common.workdir_path("vector_lane"))
        s.add_argument("--mem-gib", type=int, default=24)
        s.add_argument(
            "--heap",
            default=None,
            help="explicit heap for diagnostics or historical replays only. Omit for the common cell budget",
        )

    s = sub.add_parser("cell")
    cellopts(s)
    s.add_argument("--arm", required=True, choices=sorted(engines.ENGINES))
    s.add_argument("--dataset", required=True, choices=sorted(datasets.SPECS))
    s.add_argument("--rep", type=int, default=1)
    s.add_argument(
        "--clients",
        type=int,
        choices=client_runner.CLIENT_COUNTS,
        help="time the search with this many clients (#1065)",
    )
    s.add_argument("--mode", default="parallel")
    s.add_argument("--cpus")
    s.add_argument("--calibrate", action="store_true")
    s.add_argument(
        "--calibrate-if-missing",
        action="store_true",
        help="calibrate only when no operating point is stored for the cell (the first run of a cell in the queue)",
    )
    s.add_argument("--oppoints")
    s.add_argument("--out")
    s.add_argument("--smoke-base")
    s.add_argument(
        "--smoke-data", action="store_true", help="read the stand-in files of `make-smoke-data` (see `smoke_files`)"
    )
    s.add_argument("--n-base", type=int)
    s.add_argument("--n-queries", type=int)
    s.add_argument("--verify-sha", action="store_true")
    s.add_argument(
        "--store-root", help="measure on a copy of the store built there (`build`), never load or build in this run"
    )
    s.set_defaults(f=cmd_cell)
    s = sub.add_parser("build")
    cellopts(s)
    s.add_argument("--store-root", required=True, help="where stores are kept: <root>/<arm>/<dataset>/{db,store.json}")
    s.add_argument("--schedule", help="build every copyable cell of this plan")
    s.add_argument("--arcadedb", default="", help="version of the ArcadeDB wheels")
    s.add_argument(
        "--one", action="store_true", help="(internal) build the cell of --arm and --dataset in this process"
    )
    s.add_argument("--arm", choices=sorted(engines.ENGINES))
    s.add_argument("--dataset", choices=sorted(datasets.SPECS))
    s.add_argument("--cpus")
    s.add_argument("--smoke-base")
    s.add_argument("--n-base", type=int)
    s.add_argument("--n-queries", type=int)
    s.add_argument("--verify-sha", action="store_true")
    s.set_defaults(f=cmd_build)
    s = sub.add_parser("run-plan")
    cellopts(s)
    s.add_argument("--schedule", required=True)
    s.add_argument("--out-dir", required=True)
    s.add_argument("--phase", choices=("calibrate", "queue"), required=True)
    s.add_argument(
        "--dry-run",
        action="store_true",
        help="queue: print the first 10 starts with their cores and memory and stop; no engine runs",
    )
    s.add_argument(
        "--budget-gb", type=float, default=None, help="queue: the memory budget of the host in GiB, no default"
    )
    s.add_argument(
        "--margin-mb",
        type=int,
        default=None,
        help="queue: MiB added to the memory need of a cell (its declared cap or its figure of --peaks), no default",
    )
    s.add_argument(
        "--peaks",
        default=None,
        help="queue: JSON {cell: learned peak in MiB}, read and written by the calibration block (default: <out-dir>/peaks.json); a cell in it is not calibrated again",
    )
    s.add_argument("--no-cgroup", action="store_true", help="queue: no cgroup memory limit per run (smoke only)")
    s.add_argument(
        "--calibration-first-gb",
        type=float,
        default=FIRST_LIMIT_GIB,
        help="calibration: the first memory limit in GiB (default 8); a cell that reaches 95 percent of it or fails for memory runs again at --mem-gib; 0 calibrates every cell at --mem-gib",
    )
    s.add_argument(
        "--smoke",
        action="store_true",
        help="queue: every cell on the stand-in files of `make-smoke-data` (a smoke of the pass, never a study)",
    )
    s.add_argument("--run-name", default="unnamed", help="the name of the run in a mixed pass (mixed_pass.py)")
    s.add_argument("--arcadedb", default="", help="version of the ArcadeDB wheels, for example 26.12.1")
    s.add_argument(
        "--store-root",
        help="measure every cell that has a store copy on a copy of its built store (`build`); a cell with no copy runs as one claim",
    )
    s.set_defaults(f=cmd_run_plan)
    s = sub.add_parser("verdict")
    s.add_argument("--out-dir", required=True)
    s.add_argument(
        "--schedule", help="the schedule whose control is read (default: the `control` of <out-dir>/queue.json)"
    )
    s.add_argument(
        "--result",
        action="append",
        help="the pass result to report, repeatable and merged (default: <out-dir>/result.json; a mixed pass: its queue_mixed_result.json files)",
    )
    s.add_argument(
        "--pass-id", help="a mixed pass: the id of the pass whose rows and records are read (default: those with none)"
    )
    s.add_argument("--lane", help="a mixed pass: the name of this lane in it, whose cells of the result are reported")
    s.set_defaults(f=cmd_verdict)
    s = sub.add_parser("smoke")
    cellopts(s)
    s.add_argument("--out-dir", required=True)
    s.add_argument("--arms", nargs="*")
    s.add_argument("--cpus")
    s.add_argument("--datasets", nargs="+", default=["cohere1m", "sift1m", "cohere1m-tenant", "cohere1m-filtered"])
    s.add_argument("--n-base", type=int, default=10_000)
    s.add_argument("--n-queries", type=int, default=100)
    s.add_argument(
        "--clients", type=int, choices=client_runner.CLIENT_COUNTS, help="smoke the tests with this many clients"
    )
    s.add_argument("--durability", choices=engines.bc.CLASSES, default=engines.bc.DEFAULT_CLASS)
    s.set_defaults(f=cmd_smoke)
    s = sub.add_parser("make-smoke-data")
    s.add_argument("--data-root", required=True)
    s.add_argument("--datasets", nargs="+", default=["cohere1m", "sift1m"])
    s.set_defaults(f=cmd_make_smoke_data)
    return p


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    a = parser().parse_args(argv)
    a.argv = argv  # what a cell in one container runs again there
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
