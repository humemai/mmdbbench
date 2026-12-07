"""Command line of the vector lane: plan, check-data, build, cell, run-plan, verdict, smoke. See docs/reproduce.md and PREREG-vector-lane.md."""
import argparse
import hashlib
import json
import os
import sys

from . import cell as cellmod
from . import containers, datasets, engines, queue_run, schedule, verdict

import bench_common  # noqa: E402  (engines puts experiments/ on sys.path)
import shared_queue as sq  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS = os.path.dirname(HERE)
ARM_DEPS = {
    "arcadedb_native": ["numpy", "arcadedb{spec}"],
    "arcadedb_jvm": ["numpy", "arcadedb-jvm{spec}"],
    "duckdb_vss": ["numpy", "pyarrow", "duckdb==2.0.1"],
    "sqlite_vec": ["numpy", "sqlite-vec"],
    "pgvector": ["numpy", "psycopg[binary]", "pgvector"],
    "qdrant": ["numpy", "qdrant-client==1.20.0"],
    "redis": ["numpy", "redis==8.2.0"],
    "mongodb": ["numpy", "pymongo==4.20.2"],
    "arangodb": ["numpy", "python-arango==8.3.8"],
    "ladybugdb": ["numpy", "pyarrow", "ladybug==0.23.1"],
}


def cell_argv(arm, ds, args_list, arcadedb_spec=""):
    """The command of one cell: `uv run` with the dependencies of its arm, then `python -m vector_lane cell ...`."""
    withs = []
    for d in ARM_DEPS[arm] + ["h5py"]:
        withs += ["--with", d.format(spec=arcadedb_spec)]
    return ["env", f"PYTHONPATH={EXPERIMENTS}", "uv", "run", "--no-project", *withs, "python", "-m", "vector_lane", "cell",
            "--arm", arm, "--dataset", ds, *args_list]


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def cmd_plan(a):
    s = schedule.build_schedule(schedule.small_cells(engines.support_table()), seed=a.seed)
    schedule.check_schedule(s)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    print(f"{len(s['cells'])} cells, {len(s['solo'])} solo runs, {len(s['anchors'])} anchors, {s['needed']} valid queue runs per cell; seed {s['seed']}")


def cmd_check_data(a):
    man = datasets.load_manifest(a.data_root)
    for ds_id, spec in datasets.SPECS.items():
        if spec.fmt == "bigann":
            p = os.path.join(a.data_root, spec.base)
            if not os.path.exists(p):
                print(f"{ds_id}: base file missing"); continue
            n = datasets.rows_in_file(p, spec.dim)
            hdr = datasets.read_header(p)[0]
            print(f"{ds_id}: base {n} rows from the file size (header says {hdr}); expected {spec.n_base}: {'ok' if n == spec.n_base else 'MISMATCH'}")
    if man:
        bad = [e["file"] for e in man["entries"] if os.path.getsize(os.path.join(a.data_root, e["file"])) != e["bytes"]
               ] if all(os.path.exists(os.path.join(a.data_root, e["file"])) for e in man["entries"]) else ["incomplete copy"]
        print("manifest sizes:", "ok" if not bad else f"differ or missing: {bad}")
        return 0 if not bad else 1
    return 0


def cmd_cell(a):
    containers.install_term_handlers()      # the driver ends a `repeat` run with SIGTERM: the engine must still be closed (containers.py)
    cpus = cellmod.parse_cpus(a.cpus or os.environ.get("VECLANE_CPUS", "")) or None
    row = cellmod.run_cell(a.arm, a.dataset, a.rep, a.mode, a.data_root, a.workdir, cpus, mem_gib=a.mem_gib, heap=a.heap,
                           calibrate=a.calibrate, oppoints_path=a.oppoints, smoke_base=a.smoke_base, n_base=a.n_base,
                           n_queries=a.n_queries, verify_sha=a.verify_sha, store_root=a.store_root)
    if a.out and os.environ.get("VECLANE_ROLE", "data") == "data":
        cellmod.append_row(a.out, row)
    print(json.dumps({k: row.get(k) for k in ("backend", "dataset", "rep", "outcome", "recall10", "operating_breadth", "p50_ms", "qps",
                                              "ingest_s", "index_s", "error", "reason")}))
    return 0 if row.get("outcome") in ("reached", "not reached", "cannot express") else 1


def common_cell_args(a, out_dir):
    return ["--data-root", a.data_root, "--workdir", a.workdir, "--mem-gib", str(a.mem_gib), "--heap", a.heap,
            "--oppoints", os.path.join(out_dir, "oppoints.json"), "--out", os.path.join(out_dir, "rows.jsonl")]


def store_args(a, arm):
    """`--store-root` for the cells of an arm that has a store copy; an arm with none (a served engine) runs as one claim, and says so in its row (`store_phase` single)."""
    return ["--store-root", a.store_root] if getattr(a, "store_root", None) and engines.ENGINES[arm].COPY_KIND else []


def build_argv(arm, ds, args_list, arcadedb_spec=""):
    """The command of the build phase of one cell, with the same dependencies as its measure runs."""
    argv = cell_argv(arm, ds, args_list, arcadedb_spec)
    argv[argv.index("cell")] = "build"
    return argv


def cmd_build(a):
    """Build the store of every copyable cell of the plan (or of --arm and --dataset) into --store-root: untimed, a `bulk` claim, never on the solo lane. A cell whose
    engine has no store copy is listed with the reason and stays one claim."""
    import subprocess
    containers.install_term_handlers()
    if a.one:
        cpus = cellmod.parse_cpus(a.cpus or "") or None
        meta = cellmod.build_cell(a.arm, a.dataset, a.store_root, a.data_root, a.workdir, cpus, mem_gib=a.mem_gib, heap=a.heap, smoke_base=a.smoke_base,
                                  n_base=a.n_base, n_queries=a.n_queries, verify_sha=a.verify_sha)
        print(json.dumps({k: meta.get(k) for k in ("arm", "dataset", "n", "logical_sha256", "store_sha256", "copy_kind", "ingest_s", "index_s", "build_s", "skipped")}))
        return 0
    if not a.schedule:
        raise SystemExit("build needs --schedule (every copyable cell of the plan) or --one with --arm and --dataset")
    s = json.load(open(a.schedule, encoding="utf-8"))
    spec = f"=={a.arcadedb}" if a.arcadedb else ""
    rc = 0
    for cid in s["cells"]:
        arm, ds = schedule.split_cell(cid)
        if engines.ENGINES[arm].COPY_KIND is None:
            print(f"{cid}: no store built, one claim: {engines.ENGINES[arm].COPY_NOTE}", flush=True)
            continue
        if cellmod.store.read_meta(cellmod.store.store_dir(a.store_root, arm, ds)) is not None:
            print(f"{cid}: store already built", flush=True)
            continue
        extra = ["--one", "--store-root", a.store_root, "--data-root", a.data_root, "--workdir", a.workdir, "--mem-gib", str(a.mem_gib), "--heap", a.heap]
        rc |= subprocess.run(build_argv(arm, ds, extra, spec), check=False).returncode != 0
    return int(rc)


def cmd_run_plan(a):
    try:
        return run_plan(a)
    finally:
        containers.sweep_dead_owners()      # the end of the claim: nothing of this phase may stay up


def run_plan(a):
    import subprocess
    s = json.load(open(a.schedule, encoding="utf-8"))
    os.makedirs(a.out_dir, exist_ok=True)
    base = common_cell_args(a, a.out_dir)
    spec = f"=={a.arcadedb}" if a.arcadedb else ""
    if a.phase in ("solo", "topup"):
        todo = s["solo"]
        if a.phase == "topup":
            todo = schedule.solo_topups(todo, read_rows(os.path.join(a.out_dir, "rows.jsonl")), lambda x: verdict.run_valid(x, None)[0])
            print(f"topup: {len(todo)} solo runs: " + ", ".join(f"{r['cell']} rep {r['rep']}" for r in todo), flush=True)
        for r in todo:
            arm, ds = schedule.split_cell(r["cell"])
            extra = ["--rep", str(r["rep"]), "--mode", "solo", "--cpus", "0-11"] + (["--calibrate"] if r["rep"] == 1 else []) + store_args(a, arm)
            env = dict(os.environ, VECLANE_CPUS="0-11")
            subprocess.run(["taskset", "-c", "0-11"] + cell_argv(arm, ds, base + extra, spec), env=env, check=False)
    elif a.phase == "anchors":
        cfg = queue_config(a)
        cpus = cfg.workers[0]                      # an anchor is the cell alone on the cpus of one worker
        for r in s["anchors"]:
            arm, ds = schedule.split_cell(r["cell"])
            env = dict(os.environ, VECLANE_CPUS=cpus, VECLANE_WORKER="0", VECLANE_ROLE="data")
            subprocess.run(["taskset", "-c", cpus] + cell_argv(arm, ds, base + ["--rep", "1", "--mode", "anchor", "--cpus", cpus] + store_args(a, arm), spec),
                           env=env, check=False)
    else:
        run_queue(a, s, base, spec)
    return 0


def queue_config(a):
    """The workers config of the shared queue: no default; without it the pass does not start (humem-ops#771)."""
    try:
        return sq.QueueConfig.from_args(a.workers, a.budget_gb, a.margin_mb)
    except sq.QueueError as e:
        sys.exit(f"QUEUE_CONFIG: {e}")


def run_queue(a, s, base, spec):
    cfg = queue_config(a)
    peaks = json.load(open(a.peaks, encoding="utf-8")) if a.peaks else {}
    queued, solo_only = sq.split_by_peak(s["cells"], peaks, cfg)
    q = sq.build_queue(queued, cfg.n, needed=s["needed"], seed=s["seed"])
    probs = sq.check_queue(q)
    qpath = os.path.join(a.out_dir, "queue.json")
    with open(qpath, "w", encoding="utf-8") as f:
        json.dump(dict(q, config=cfg.as_dict(), solo_only=solo_only, problems=probs), f, indent=1)
    print(f"queue: {len(q['jobs'])} runs of {len(queued)} cells on {cfg.n} workers {cfg.workers}, score {q['score']}, {len(solo_only)} cells stay solo", flush=True)
    if probs:
        sys.exit("QUEUE_PROBLEMS: " + "; ".join(probs[:5]))
    rows_path = os.path.join(a.out_dir, "rows.jsonl")
    jobs = {j["job"]: j for j in q["jobs"]}

    def argv_for(job):
        arm, ds = schedule.split_cell(job["cell"])
        return cell_argv(arm, ds, base + ["--rep", str(job["rep"]), "--mode", "parallel"] + store_args(a, arm), spec)

    have = {}
    for r in read_rows(rows_path):
        if r.get("mode") == "parallel" and r.get("job") in jobs:
            ok, _ = verdict.run_valid(r, next((x for x in queue_run.read_log(os.path.join(a.out_dir, "queue.jsonl")) if x["job"] == r["job"]), None))
            if ok:
                have[jobs[r["job"]]["cell"]] = have.get(jobs[r["job"]]["cell"], 0) + 1
    res = queue_run.run_queue_phase(cfg, q, peaks, argv_for, lambda: read_rows(rows_path), os.path.join(a.out_dir, "queue.jsonl"),
                                    cgroup=not a.no_cgroup, have=have)
    print(f"queue done: valid runs {sum(res['valid'].values())}, cells short {res['short']}, never started {len(res['dropped'])}")


def cmd_verdict(a):
    rows = read_rows(os.path.join(a.out_dir, "rows.jsonl"))
    by_job = {r["job"]: r for r in queue_run.read_log(os.path.join(a.out_dir, "queue.jsonl"))}
    by = {}
    for r in sorted(rows, key=lambda r: (r.get("job") or "")):
        cid = f"{r['backend']}/{r['dataset']}"
        by.setdefault(cid, {"solo": [], "parallel": [], "anchor": []})
        if r["mode"] == "solo":
            ok, _ = verdict.run_valid(r, None)
            if ok:
                by[cid]["solo"].append(r)
        elif r["mode"] == "parallel" and r.get("role", "data") == "data":
            rec = by_job.get(r.get("job"))
            ok, _ = verdict.run_valid(r, rec, rec["foreign_busy_cores"] if rec else 0.0) if rec else (False, "no queue record")
            if ok:
                by[cid]["parallel"].append(r)
    for d in by.values():
        d["parallel"] = d["parallel"][:schedule.NEEDED]      # a cell with more valid runs than needed is read by its first ones in queue order
    fam = {}
    for cid, d in by.items():
        sdv = verdict.sd([x for x in (verdict.run_index(r) for r in d["solo"]) if x is not None])
        fam.setdefault(cid.split("/")[0], []).append(sdv)
    out = {}
    for cid, d in sorted(by.items()):
        arm = cid.split("/")[0]
        med = sorted(fam[arm])[len(fam[arm]) // 2]
        out[cid] = verdict.cell_verdict(d["solo"], d["parallel"], family_median_sd=med)
    arms = {}
    for cid, v in out.items():
        arms.setdefault(cid.split("/")[0], []).append(v["verdict"])
    result = {"cells": out, "arms": {k: verdict.arm_class(v) for k, v in arms.items()}}
    print(json.dumps(result, indent=1))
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
        for rel, n, part in ((spec.base, SMOKE_ROWS, "parts_base"), (spec.queries, SMOKE_QUERIES, "parts_query")):
            x = centers[rng.integers(0, SMOKE_CENTERS, n)] + 0.3 * rng.normal(size=(n, spec.dim)).astype(np.float32)
            if spec.engine_metric == "ip":      # inner-product embeddings are published unit length (Cohere), and an engine that offers only the unit-length form of the distance needs it
                x /= np.linalg.norm(x, axis=1, keepdims=True)
            path = os.path.join(a.data_root, os.path.dirname(rel), part, "part000")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(np.array([n, spec.dim], dtype="<u4").tobytes())
                f.write(x.astype("<f4").tobytes())
            print(f"{path}: {n} x {spec.dim}")
    return 0


def cmd_smoke(a):
    """Every scheduled arm on a 10,000-vector prefix with brute-force answers (labelled bruteforce-smoke), seconds, nothing timed."""
    containers.install_term_handlers()
    rc = 0
    os.makedirs(a.out_dir, exist_ok=True)
    for arm in a.arms or engines.SCHEDULED:
        for ds_id in a.datasets:
            spec = datasets.SPECS[ds_id]
            base = os.path.join(a.data_root, spec.base)
            smoke_base = None if os.path.exists(base) else os.path.join(a.data_root, os.path.dirname(spec.base), "parts_base", "part000")
            qfile = os.path.join(a.data_root, spec.queries)
            smoke_query = None if os.path.exists(qfile) else os.path.join(a.data_root, os.path.dirname(spec.queries), "parts_query", "part000")
            if spec.engine_metric not in engines.ENGINES[arm].metrics:
                print(f"{arm}/{ds_id}: cannot express ({spec.engine_metric})")
            row = cellmod.run_cell(arm, ds_id, 1, "smoke", a.data_root, a.workdir, cellmod.parse_cpus(a.cpus) if a.cpus else None,
                                   mem_gib=a.mem_gib, heap=a.heap, calibrate=True,
                                   oppoints_path=os.path.join(a.out_dir, "oppoints.json"),
                                   smoke_base=smoke_base if spec.fmt == "bigann" else None,
                                   smoke_query=smoke_query if spec.fmt == "bigann" else None, n_base=a.n_base, n_queries=a.n_queries, durability=a.durability)
            cellmod.append_row(os.path.join(a.out_dir, "smoke_rows.jsonl"), row)
            print(arm, ds_id, row.get("outcome"), row.get("recall10"), row.get("operating_breadth"), row.get("p50_ms"), row.get("error") or row.get("reason") or "")
            rc |= row.get("outcome") not in ("reached", "cannot express")
            print(json.dumps({k: row.get(k) for k in ("durability_class_engine", "durability_readback", "recall10", "gt_source")}, default=str))
    return int(rc)


def main(argv=None):
    p = argparse.ArgumentParser(prog="vector_lane")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan"); s.add_argument("--out", required=True); s.add_argument("--seed", type=int, default=schedule.SEED)
    s.set_defaults(f=cmd_plan)
    s = sub.add_parser("check-data"); s.add_argument("--data-root", required=True); s.set_defaults(f=cmd_check_data)

    def cellopts(s):
        s.add_argument("--data-root", required=True); s.add_argument("--workdir", default=bench_common.workdir_path("vector_lane"))
        s.add_argument("--mem-gib", type=int, default=24); s.add_argument("--heap", default="16g")
    s = sub.add_parser("cell"); cellopts(s)
    s.add_argument("--arm", required=True, choices=sorted(engines.ENGINES)); s.add_argument("--dataset", required=True, choices=sorted(datasets.SPECS))
    s.add_argument("--rep", type=int, default=1); s.add_argument("--mode", default="solo"); s.add_argument("--cpus")
    s.add_argument("--calibrate", action="store_true"); s.add_argument("--oppoints"); s.add_argument("--out")
    s.add_argument("--smoke-base"); s.add_argument("--n-base", type=int); s.add_argument("--n-queries", type=int)
    s.add_argument("--verify-sha", action="store_true")
    s.add_argument("--store-root", help="measure on a copy of the store built there (`build`), never load or build in this run"); s.set_defaults(f=cmd_cell)
    s = sub.add_parser("build"); cellopts(s)
    s.add_argument("--store-root", required=True, help="where stores are kept: <root>/<arm>/<dataset>/{db,store.json}")
    s.add_argument("--schedule", help="build every copyable cell of this plan"); s.add_argument("--arcadedb", default="", help="version of the ArcadeDB wheels")
    s.add_argument("--one", action="store_true", help="(internal) build the cell of --arm and --dataset in this process")
    s.add_argument("--arm", choices=sorted(engines.ENGINES)); s.add_argument("--dataset", choices=sorted(datasets.SPECS)); s.add_argument("--cpus")
    s.add_argument("--smoke-base"); s.add_argument("--n-base", type=int); s.add_argument("--n-queries", type=int); s.add_argument("--verify-sha", action="store_true")
    s.set_defaults(f=cmd_build)
    s = sub.add_parser("run-plan"); cellopts(s)
    s.add_argument("--schedule", required=True); s.add_argument("--out-dir", required=True)
    s.add_argument("--phase", choices=("solo", "topup", "anchors", "queue"), required=True)
    s.add_argument("--workers", default=None, help="anchors, queue: the equal pinned cpusets of the shared queue, separated by '/', for example 0-3/4-7 (no default: humem-ops#771)")
    s.add_argument("--budget-gb", type=float, default=None, help="queue: the memory budget of the host in GiB, no default")
    s.add_argument("--margin-mb", type=int, default=None, help="queue: MiB added to the solo peak of a cell for its memory need, no default")
    s.add_argument("--peaks", default=None, help="queue: JSON {cell: measured solo peak in MiB}; a cell without a figure stays solo")
    s.add_argument("--no-cgroup", action="store_true", help="queue: no cgroup memory limit per run (smoke only)")
    s.add_argument("--arcadedb", default="", help="version of the ArcadeDB wheels, for example 26.12.1")
    s.add_argument("--store-root", help="measure every cell that has a store copy on a copy of its built store (`build`); a cell with no copy runs as one claim")
    s.set_defaults(f=cmd_run_plan)
    s = sub.add_parser("verdict"); s.add_argument("--out-dir", required=True); s.set_defaults(f=cmd_verdict)
    s = sub.add_parser("smoke"); cellopts(s)
    s.add_argument("--out-dir", required=True); s.add_argument("--arms", nargs="*"); s.add_argument("--cpus")
    s.add_argument("--datasets", nargs="+", default=["wiki768", "caselaw1536"])
    s.add_argument("--n-base", type=int, default=10_000); s.add_argument("--n-queries", type=int, default=100)
    s.add_argument("--durability", choices=engines.bc.CLASSES, default=engines.bc.DEFAULT_CLASS)
    s.set_defaults(f=cmd_smoke)
    s = sub.add_parser("make-smoke-data"); s.add_argument("--data-root", required=True)
    s.add_argument("--datasets", nargs="+", default=["wiki768", "caselaw1536"]); s.set_defaults(f=cmd_make_smoke_data)
    a = p.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
