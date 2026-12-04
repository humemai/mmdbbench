"""One repetition of one cell: load, build, operating point, timed pass, recall; returns one row (PREREG-vector-lane.md sections 2, 3 and 8)."""
import dataclasses
import json
import os
import random
import time

from . import containers, covariates, datasets, scoring
from .engines import bc
from .engines import ENGINES, CannotExpress, Config, NotInstalled
from .schedule import SEED

WORKLOAD = "unfiltered_top10"
EXACT_QUERIES = 200      # PREREG section 3: an exact-scan arm times a fixed random subset of the queries, the same for every dataset
EXACT_WARM = 20          # and warms with the first 20 of that subset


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


def load_oppoints(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_oppoint(path, cell, point):
    cur = load_oppoints(path)
    cur[cell] = {k: point[k] for k in ("outcome", "breadth", "recall", "tried")}
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=1)
    os.replace(tmp, path)


def base_row(arm, ds_id, rep, mode, extra):
    spec = datasets.SPECS[ds_id]
    row = {"backend": arm, "lane": "vector", "scale": spec.size if not extra.get("smoke") else "smoke",
           "workload": WORKLOAD, "durability_class": "-", "rep": rep, "mode": mode, "dataset": ds_id, "metric": spec.engine_metric,
           "score_metric": spec.score_metric, "dim": spec.dim, "k": scoring.K, "target": scoring.TARGET, "tolerance": spec.tol,
           "slot": os.environ.get("VECLANE_SLOT"), "pair": os.environ.get("VECLANE_PAIR"),
           "neighbour": os.environ.get("VECLANE_NEIGHBOUR"), "role": os.environ.get("VECLANE_ROLE", "data"), "error": None}
    row.update({k: v for k, v in extra.items() if k != "smoke"})
    return row


def run_search_pass(engine, queries, k=scoring.K):
    ids, secs = [], []
    for q in queries:
        t0 = time.perf_counter()
        r = engine.search(q, k)
        secs.append(time.perf_counter() - t0)
        ids.append(r)
    return ids, secs


def run_cell(arm, ds_id, rep, mode, data_root, workdir, cpus, mem_gib=24, heap="16g", calibrate=False,
             oppoints_path=None, smoke_base=None, smoke_query=None, n_base=None, n_queries=None, verify_sha=False, extra=None, durability=bc.DEFAULT_CLASS):
    extra = dict(extra or {})
    if smoke_base or n_base:
        extra["smoke"] = True
    cell = f"{arm}/{ds_id}"
    row = base_row(arm, ds_id, rep, mode, extra)
    row["mem_cap"] = f"{mem_gib}g"
    spec = datasets.SPECS[ds_id]
    cpuset = os.environ.get("VECLANE_CPUS")
    row["cpus_ok"] = (sorted(os.sched_getaffinity(0)) == sorted(parse_cpus(cpuset))) if cpuset else None
    row["started_at"] = time.time()
    containers.sweep_dead_owners()          # a container that an owner that is gone left behind holds memory the cell may need
    sampler = covariates.Sampler().start()
    engine = None
    try:
        eng_cls = ENGINES[arm]
        eng_cls.check_metric(spec.engine_metric)
        ds = datasets.load_dataset(ds_id, data_root, n_base=n_base, n_queries=n_queries, smoke_base_file=smoke_base,
                                   smoke_query_file=smoke_query, verify_sha=verify_sha)
        if eng_cls.breadth_kind is None and not smoke_base and not n_base:
            idx = exact_scan_subset(len(ds.queries), ds_id)
            row["query_subset"] = {"of": len(ds.queries), "count": len(idx), "warm": min(EXACT_WARM, len(idx)), "seed": SEED}
            ds = dataclasses.replace(ds, queries=ds.queries[idx], gt_ids=ds.gt_ids[idx], gt_scores=ds.gt_scores[idx])
        row.update({"n": ds.n_base, "n_queries": len(ds.queries), "gt_source": ds.gt_source, "files": ds.files})
        cfg = Config(spec.dim, spec.engine_metric, len(cpus) if cpus else (os.cpu_count() or 1), mem_gib=mem_gib,
                     cpuset=",".join(map(str, sorted(cpus))) if cpus else None, workdir=workdir, heap=heap, durability=durability)
        engine = eng_cls(cfg)
        engine.open()
        engine.load(ds.base)
        engine.build_index()
        row.update({"ingest_s": engine.ingest_s, "index_s": engine.index_s, "breadth_kind": engine.breadth_kind,
                    "breadth_note": engine.breadth_note or None})
        if engine.breadth_kind is None:
            point = {"outcome": "reached", "breadth": None, "recall": None, "tried": []}
        elif calibrate:
            def measure(b):
                engine.set_breadth(b)
                ids, _ = run_search_pass(engine, ds.queries)
                return scoring.recall_by_score(spec.score_metric, ds.base, ds.queries, ids, ds.gt_scores, spec.tol)[0]
            point = scoring.select_operating_point(measure)
            if oppoints_path:
                save_oppoint(oppoints_path, cell, point)
            row["calibrated"] = True
        else:
            known = load_oppoints(oppoints_path).get(cell)
            if not known:
                raise RuntimeError(f"no operating point stored for {cell}; run its first solo repetition with --calibrate")
            point = known
        row["operating_breadth"] = point["breadth"]
        row["calibration_tried"] = point["tried"] or None
        if engine.breadth_kind is not None:
            engine.set_breadth(point["breadth"])
        run_search_pass(engine, ds.queries[:row["query_subset"]["warm"]] if "query_subset" in row else ds.queries)   # warm pass, untimed
        t0 = time.perf_counter()
        ids, secs = run_search_pass(engine, ds.queries)
        wall = time.perf_counter() - t0
        rec, _ = scoring.recall_by_score(spec.score_metric, ds.base, ds.queries, ids, ds.gt_scores, spec.tol)
        row.update(scoring.latency_summary(secs))
        row["qps"] = len(ds.queries) / wall
        row["recall10"] = rec
        row["outcome"] = ("reached" if rec >= scoring.TARGET else "not reached") if point["outcome"] == "reached" else "not reached"
        row["best_recall10"] = point["recall"] if point["outcome"] != "reached" else rec
        row.update(engine.row_fields())
    except CannotExpress as e:
        row.update({"outcome": "cannot express", "error": None, "reason": str(e)})
    except NotInstalled as e:
        row.update({"outcome": "error", "error": f"not installed: {e}"})
    except Exception as e:  # a failure is a result
        row.update({"outcome": "error", "error": f"{type(e).__name__}: {e}"})
    finally:
        if engine is not None:
            try:
                engine.close()
            except Exception as e:
                row["close_error"] = f"{type(e).__name__}: {e}"
        containers.sweep_dead_owners()      # also what this cell's own close missed, once its process is the only owner left to judge
        row["ended_at"] = time.time()
        row.update(sampler.stop())
    return row


def append_row(path, row):
    line = json.dumps(row, default=str) + "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)
