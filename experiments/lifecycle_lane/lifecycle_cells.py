"""The cells of the lifecycle lane and the executor of one run (design 3.11): the growth life, the kill life, their measurements and the series output.

A cell is (backend, lane, scale, workload, durability class) as in the table lanes. The lane is `lifecycle`; the workload is `growth` (ten steps, with the
maintenance and the clean restarts) or `kill` (the first three steps killed at seeded points); growth runs at `bounded`, kill at `bounded` and at `strict` (the check cell). The row of a cell carries its
steps (`steps`), and every row says `kind: standin` while the source is the seeded stand-in.
"""

import os
import shutil
import statistics
import sys
import time
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import lifecycle_data as data  # noqa: E402
import lifecycle_engines as engines  # noqa: E402
import lifecycle_kill as kill  # noqa: E402
import lifecycle_oracle as oracle  # noqa: E402
import lifecycle_served as served_mod  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402
import pagecache  # noqa: E402

HARNESS = "lifecycle_lane/1"
LANE = "lifecycle"
WORKLOADS = ("growth", "kill")
COLD_MAX_RESIDENT = 0.10  # decided 2026-12-07 (PREREG section 6): the share of the data files that may be resident in the page cache for a reopen to count as cold (design 3.11: "verified cold")
INV5_RULE = oracle.INV5_RULE_WINDOW  # the INV5 rule of the code a run is built from: the amendment of 2026-12-12 (#660) applies to the next run; rows recorded before it carry no `inv5_rule` and were judged under `original`
INV2_RULE = oracle.INV2_RULE_AGE  # the INV2 rule, the same way: the amendment of 2026-12-22 (#915) applies to the next run; a row with no `inv2_rule` was judged under `original`
KILLS_SMALL = 10  # kills of one life (design 3.11: 10 seeded points; the plan is 5 lives at the small size, 1 life at the large size, per engine and class)


CELL_BUDGET_S = int(
    os.environ.get("LIFECYCLE_CELL_BUDGET_S") or 3300
)  # one cell (a growth or a kill life) of one engine; past it the cell is `not finished` with the step it reached (#740). 300 s under the whole-cell limit of every lane (3,600 s, `core.cell_limit_s`, #866, enforced from outside): this budget starts after engine open, so it must end first for the row to keep its progress; the longest cell of the 12-18 pass took 1,262 s


def budget_text(s):
    """`2 h`, `90 min`, `45 s`: the budget as a reader says it."""
    s = int(s)
    for unit, size in (("h", 3600), ("min", 60)):
        if s >= size and s % size == 0:
            return f"{s // size} {unit}"
    return f"{s} s"


@dataclass
class Cfg:
    budget_s: float = CELL_BUDGET_S  # the time budget of one cell, counted from the start of its body (#740)
    settle_s: float = 0.0  # decided 0 s on 2026-12-07 (PREREG section 6): the wait before size and memory are read ("after the engine settles")
    idle_s: float = 1.0  # the idle point of the memory after restart
    kills: int = KILLS_SMALL
    verify_state: bool = (
        True  # read the whole state back at the end of every step and compare it with the model (untimed)
    )
    drop_cache: bool = True


def cell_list(backends, scale):
    """The growth and the kill workloads at `bounded`, and the `kill` workload once more at `strict` (the check cell, design 3.0 and 3.11) for every engine that has a strict
    setting of its own: an engine flagged `stricter` or `class unreachable` has the `bounded` cells only."""
    out = []
    for b in backends:
        for w in WORKLOADS:
            for klass in engines.classes_of(b) if w == engines.CHECK_WORKLOAD else (engines.DEFAULT_CLASS,):
                out.append({"backend": b, "lane": LANE, "scale": scale, "workload": w, "durability_class": klass})
    return out


def durability_fields(engine_key, klass):
    """What a row says about its class beyond the class itself (design 3.0, 6.6): the setting, the loss window and whether it fits 1 s, from the `bounded` table of 6.6 (the strict
    setting from the strict table for the check cell). The read-back comes from the running worker, `LifeHandle.run_stats`."""
    b = engines.BOUNDED_BY_KEY.get(engine_key)
    if b is None:
        return {}
    if klass == engines.CHECK_CLASS and b["flag"] == "none":
        return {
            "durability_setting": engines.BY_KEY[engine_key]["strict"],
            "loss_window": "none: an acknowledged commit is on stable storage before the acknowledgement",
            "window_within_1s": "not applicable",
        }
    return {"durability_setting": b["setting"], "loss_window": b["window"], "window_within_1s": b["fits_1s"]}


def base_row(engine_key, klass):
    """What every row of the lane carries: the data kind, the engine kind, the class flag of design 3.0 and the state of the vector part."""
    cls = engines.engine_class(engine_key)
    return {
        "kind": data.KIND,
        "dataset": data.SOURCE,
        "harness": HARNESS,
        "lane": LANE,
        "backend": engine_key,
        "durability_class": klass,
        **hostjob.cell_fields(),  # the cell's cores and CPU quota (mmdbbench#754)
        "engine_kind": "test double" if cls.double else "engine",
        "class_flag": engines.class_flag(engine_key, klass),
        "vector": "present" if cls.has_vector else f"does not apply ({cls.vector_note})",
        **durability_fields(engine_key, klass),
        **({"transaction": "no multi-statement transaction"} if getattr(cls, "NO_TXN", False) else {}),
    }


# ---------------------------------------------------------------- page cache and memory


# ---------------------------------------------------------------- the parent-side handle (the interface of the table lanes' engines)


class LifeHandle(tl.Engine):
    """The harness side of an engine that runs in a worker process. `open` starts the worker and creates the schema; the settings come back from it. For a served engine it
    also owns the container (data directory `store`, bind-mounted): the worker holds the client, `stop` and `spawn` stop and start the container for a clean restart."""

    klass = "in-process"

    def __init__(self, name, cpus="0-5", mem_gb=6, durability=engines.DEFAULT_CLASS, seed=data.SEED, dim=16, nice=None):
        self.cpus, self.mem_gb, self.durability = (
            cpus,
            mem_gb,
            engines.require_class(durability),
        )  # this lane checks its own classes; it does not use what the table lanes register
        self.cx, self.extra = None, {}
        self.name, self.seed, self.dim, self.nice = name, seed, dim, nice
        self.worker, self.info, self.store, self.root = None, {}, None, None
        self.cls = engines.engine_class(name)
        self.box = None
        self.db_t0 = self.docker_start_s = (
            None  # of the last `spawn`: the start of the database's own work (a served engine: the container's `State.StartedAt`; an embedded one: the worker's `open`), and how long `docker start` took
        )
        self.start_lead_s = self.worker_start_s = None
        self.klass = self.cls.klass

    def spawn(self, create):
        env = kill.worker_env(self.cls, self.mem_gb)
        if self.cls.served:
            if self.box is None:
                self.box = served_mod.box(self.name, self.cls, self.durability, self.store, self.cpus, self.mem_gb)
            env = served_mod.box_env(self.box)
        w = kill.WorkerProc(
            self.name,
            self.store,
            self.durability,
            self.seed,
            self.dim,
            env=env,
            nice=self.nice,
            taskset=None,
            stderr_path=os.path.join(self.root, "worker.err"),
        )
        # the worker process starts before the container: its own start-up is the harness's work, so the database's clock (`db_t0`) starts when `docker start` has returned (#879)
        self.db_t0, self.docker_start_s, self.start_lead_s, self.worker_start_s = None, None, None, None
        t_spawn = time.perf_counter()
        try:
            if self.box is not None and not self.box.running():
                self.box.restart() if self.box.created else self.box.start()
                self.db_t0, self.docker_start_s, self.start_lead_s = (
                    self.box.started_at,
                    self.box.last_start_s,
                    self.box.start_lead_s,
                )
        except BaseException:
            w.kill9()
            raise
        rep = w.call({"cmd": "open", "create": create}, kill.open_wait_s(create))
        if not rep.get("ok"):
            w.kill9()
            raise RuntimeError(rep.get("error"))
        if self.box is None and rep.get("t_open"):
            self.db_t0 = kill.at_perf(rep["t_open"])  # an embedded engine: the moment the worker began `open`
            self.worker_start_s = (
                self.db_t0 - t_spawn
            )  # the start of the process and its harness imports, not the database's
        self.worker, self.info = w, rep
        return rep

    @property
    def server_in_scope(self):
        """A served engine whose server is a child of the harness in the test's one container (`served_mod.ChildBox`)."""
        return hasattr(self.cls, "child")

    @property
    def server_member(self):
        """The identity of the server as `ChildBox.restart` last checked it."""
        return getattr(self.box, "member", None)

    def open(self, store, run_dir, writable):
        self.root, self.store = run_dir, os.path.join(run_dir, "store")
        os.makedirs(run_dir, exist_ok=True)
        self.spawn(True)

    def stop(self):
        """A clean stop: the worker's close, then for a served engine the container's stop. Returns the seconds it took."""
        t = time.perf_counter()
        self.worker.stop()
        if self.box is not None:
            self.box.stop()
        return time.perf_counter() - t

    def close(self):
        try:
            if self.worker is not None and self.worker.alive():
                self.worker.stop()
        finally:
            self.worker = None
            if self.box is not None:
                self.box.remove()
                self.box = None

    def version(self):
        return self.info["version"]

    def settings(self):
        of_cpus = getattr(self.cls, "settings_of_cpus", None)
        return {**self.info.get("settings", {}), **(of_cpus(self.cpus) if of_cpus and self.cpus else {})}

    def expected_settings(self):
        return self.cls.expected_settings(self.durability)

    def run_stats(self):
        return {
            **{
                k: v
                for k, v in base_row(self.name, self.durability).items()
                if k not in ("backend", "durability_class", "harness", "lane")
            },
            "durability_readback": self.settings(),
            **(
                {"index_readback": self.info["index"]} if "index" in self.info else {}
            ),  # the index an engine built at its own defaults, as the server reports it (Qdrant 1.21.0)
            **(self.box.server_stats() if self.box is not None else {}),
        }


# ---------------------------------------------------------------- probes


def exact_topk(p, state, qs, filters, k):
    """The exact top-k by squared L2 of every query over the present set with the court type filter: ties by the lowest id."""
    import numpy as np

    ids = np.array(sorted(state), dtype=np.int64)
    vers = np.array([state[i] for i in ids.tolist()], dtype=np.int64)
    vec = data.vectors_np(p.seed, ids, vers, p.dim)
    types = np.array([data.COURTS[data.court_of(p.seed, i, v)][2] for i, v in zip(ids.tolist(), vers.tolist())])
    out = []
    for q, f in zip(qs, filters):
        idx = np.nonzero(types == f)[0]
        d = ((vec[idx] - np.array(q, dtype=np.float32)) ** 2).sum(axis=1)
        out.append(ids[idx][np.lexsort((ids[idx], d))[:k]].tolist())
    return out


def med(xs):
    return statistics.median(xs) if xs else None


def run_probes(w, model, state, step, p, info, deleted_ids=()):
    """The fixed probe set after a step, answers checked against the model: point get by id, a count by court, and where the engine has a vector model the filtered
    top-10 of the held-out queries with its recall against the exact answer over the live set."""
    ids, courts = model.probe_ids(step, state), data.probe_courts(p)
    msg = {"cmd": "probe", "ids": ids, "courts": courts, "k": p.k}
    qs = filters = exact = None
    if info.get("has_vector"):
        qs, filters = data.query_vectors(p.seed, p.queries, p.dim)
        exact = exact_topk(p, state, qs, filters, p.k)
        msg.update({"queries": [list(q) for q in qs], "filters": filters})
    rep = w.call(msg, 3600)
    wrong = sum(1 for i, ver, bad in rep["point"]["answers"] if ver != state.get(i) or bad)
    court_wrong = sum(1 for c, n in rep["court"]["answers"].items() if n != model.count_by_court(state, c))
    out = {
        "point_get_median_ms": med(rep["point"]["ms"]),
        "count_by_court_median_ms": med(rep["court"]["ms"]),
        "point_get_wrong": wrong,
        "count_by_court_wrong": court_wrong,
    }
    if qs is None:
        out.update(
            {"vector_topk_median_ms": None, "recall_at_10": None, "vector": "does not apply", "deleted_returned": None}
        )
    else:
        res = rep["vector"]["results"]
        chk = oracle.check_vector(
            lambda q, k, f, it=iter(res): next(it),
            set(state),
            qs,
            filters,
            lambda qi: exact[qi],
            p.k,
            deleted=deleted_ids,
        )
        out.update(
            {
                "vector_topk_median_ms": med(rep["vector"]["ms"]),
                "recall_at_10": chk["recall_at_10"],
                "vector": "present",
                "deleted_returned": chk["deleted_returned"],
                "not_live_returned": chk["not_live_returned"],
            }
        )
        if chk["deleted_returned"] or chk["not_live_returned"]:
            out["outcome"] = "wrong"
    return out, wrong + court_wrong


def vector_check(w, state, p):
    """INV6 after a kill (design 3.11): the filtered top-10 of the held-out queries against the exact answer over the state that the restarted engine holds (`state`: id -> version).
    A returned id that is not in that state is `not_live_returned`; the recall must reach the floor."""
    qs, filters = data.query_vectors(p.seed, p.queries, p.dim)
    exact = exact_topk(p, state, qs, filters, p.k)
    rep = w.call(
        {"cmd": "probe", "ids": [], "courts": [], "k": p.k, "queries": [list(q) for q in qs], "filters": filters}, 3600
    )
    if not rep.get("ok"):
        return {
            "ok": False,
            "recall_at_10": None,
            "not_live_returned": None,
            "deleted_returned": None,
            "floor": oracle.INV6_RECALL_FLOOR,
            "error": f"the vector search failed after the kill: {rep.get('error')}",
        }  # INV6 fails and the kill history stays
    return oracle.check_vector(
        lambda q, k, f, it=iter(rep["vector"]["results"]): next(it), set(state), qs, filters, lambda qi: exact[qi], p.k
    )


# ---------------------------------------------------------------- restart


def mem_of(w):
    m = w.call({"cmd": "mem"}, 60)
    return {k: m.get(k) for k in ("RssAnon", "RssFile", "VmRSS")}


def measure_restart(h, ids, cfg, log=lambda *_: None):
    """Clean restart (design 3.11): stop time; then two reopens, warm (the page cache as the run left it) and cold (the data files dropped from the cache and the
    residency read back), each timed to the first answer, which must equal the answer before the stop. Memory of the worker before the stop, after the first
    answer and at idle."""
    w = h.worker
    before = w.call({"cmd": "answer", "ids": ids}, 600)
    out = {
        "mem_before": mem_of(w),
        "mem_of": "the client process (the server's memory is not read yet)" if h.cls.served else "the engine process",
    }
    for mode in ("warm", "cold"):
        stop_s = h.stop()
        out.setdefault("stop_s", stop_s)
        verified = frac = None
        if mode == "cold":
            refused = False
            if cfg.drop_cache:
                try:
                    pagecache.evict(
                        h.store, verify=False
                    )  # the shared drop (per-file fsync, own files only); the residency below is the proof
                except RuntimeError:
                    refused = True  # a refused placement (tmpfs, overlay) or an unreadable file is never counted cold
            frac = pagecache.resident_fraction(h.store)
            verified = None if frac is None else (frac <= COLD_MAX_RESIDENT and not refused)
        t0 = time.perf_counter()
        info = h.spawn(False)
        t0 = (
            h.db_t0 or t0
        )  # a served engine: the database's own work starts when `docker start` has returned; the command is reported beside the times (#879)
        open_s = time.perf_counter() - t0
        a = h.worker.call({"cmd": "answer", "ids": ids}, 600)
        first_s = time.perf_counter() - t0
        m1 = mem_of(h.worker)
        time.sleep(cfg.idle_s)
        out[mode] = {
            "open_s": open_s,
            "engine_open_s": info.get("open_s"),
            "docker_start_s": h.docker_start_s,
            "start_lead_s": h.start_lead_s,
            "worker_start_s": h.worker_start_s,
            "first_answer_s": first_s,
            "answer_equal": all(a[k] == before[k] for k in ("count", "ledger", "points")),
            "mem_after_first": m1,
            "mem_idle": mem_of(h.worker),
            "settings_ok": all(
                str(info.get("settings", {}).get(k)) == str(v) for k, v in h.expected_settings().items()
            ),
        }
        if mode == "cold":
            out[mode].update({"verified_cold": verified, "resident_fraction": frac})
        log(f"restart {mode}: first answer {first_s:.3f} s, equal {out[mode]['answer_equal']}")
    out["jvm_heap_after_gc"] = None
    return out


# ---------------------------------------------------------------- the growth life


def run_growth(h, sched, model, cfg, base, log=lambda *_: None, deadline=None):
    """Ten steps on the engine of `h`: the step's operations in order (the timed sample and the untimed rest, the same order for every engine), then size, probes,
    the maintenance figures and, at the restart steps, the clean restart. Returns the list of step rows.
    Past `deadline` (time.monotonic) the run ends between two operations with `kill.CellBudget`, which says the step and the operation it reached and carries the steps done (#740)."""
    p, ops, steps = sched.params, sched.ops, []
    pos, deleted = 0, set()
    for s in range(1, p.steps + 1):
        lat, rows_timed, counts = (
            {k: [] for k in ("insert", "update", "delete", "expire", "maintain", "checkpoint")},
            0,
            {},
        )
        maint = None
        while pos < len(ops) and ops[pos]["s"] == s:
            if deadline is not None and time.monotonic() > deadline:
                raise kill.CellBudget(
                    {"step": s, "steps_total": p.steps, "op_no": pos, "ops_total": len(ops), "steps": steps}
                )
            op = ops[pos]
            k = op["k"]
            counts[k] = counts.get(k, 0) + 1
            before = engines.dir_bytes(h.store) if k == "maintain" else None
            rep = kill.timed_call(
                h.worker, {"cmd": "op", "op": op}, f"operation {pos} ({k})"
            )  # an operation past the cap is `over cap` whatever the client waits (#879)
            can_not = str(h.info.get("forms", {}).get(k, "")).startswith("cannot express")
            if (
                op["t"] and not can_not
            ):  # an operation the engine cannot express is not run: its ~0 ms is no time, and stays out of the medians (#879)
                lat[k].append(rep["s"])
                if k == "insert":
                    rows_timed += op["hi"] - op["lo"]
            if k == "maintain":
                maint = {
                    "form": h.info["forms"].get("maintain"),
                    "size_before": before,
                    "size_after": engines.dir_bytes(h.store),
                    "time_s": rep["s"],
                }
            pos += 1
        state = model.after(pos)
        time.sleep(cfg.settle_s)
        size = engines.dir_bytes(h.store)
        row = dict(
            base,
            step=s,
            live_rows=len(state),
            ops=counts,
            size_bytes=size,
            size_per_live_row=size / len(state) if state else None,
            load_rate_rows_s=(rows_timed / sum(lat["insert"])) if lat["insert"] and sum(lat["insert"]) > 0 else None,
            mix=list(p.mix),
            timed={
                k: {
                    "n": len(v),
                    "median_ms": med(v) * 1000 if v else None,
                    "p95_ms": sorted(v)[min(len(v) - 1, int(0.95 * len(v)))] * 1000 if v else None,
                }
                for k, v in lat.items()
                if v
            },
        )
        if maint:
            row["maintain"] = maint
        deleted |= (
            {i for o in ops[:pos] if o["k"] == "delete" for i in [o["id"]]} if h.info.get("has_vector") else set()
        )
        probe, bad = run_probes(h.worker, model, state, s, p, h.info, deleted - set(state))
        row["probe"] = probe
        bad_state = 0
        if cfg.verify_state:
            t_v = time.monotonic()
            st = h.worker.call({"cmd": "state"}, 3600)
            if deadline is not None:
                deadline += (
                    time.monotonic() - t_v
                )  # the check is untimed: it does not use up the budget of the cell (#879)
            got = kill.state_of(st)
            bad_state = (
                (0 if got == state else 1)
                + len(st["bad"])
                + (0 if tuple(st["ledger"]) == (model.ledger_a(pos), data.LEDGER_TOTAL - model.ledger_a(pos)) else 1)
            )
            row["state_check"] = {
                "equal": got == state,
                "bad_rows": len(st["bad"]),
                "ledger_ok": tuple(st["ledger"]) == (model.ledger_a(pos), data.LEDGER_TOTAL - model.ledger_a(pos)),
            }
        row["answer_ok"] = (bad + bad_state) == 0 and probe.get(
            "outcome"
        ) != "wrong"  # a deleted or not-live id that the vector search returns is `wrong` (PREREG 5)
        if s in p.restart_steps:
            row["restart"] = measure_restart(h, model.probe_ids(s, state)[:20], cfg, log)
        steps.append(row)
        log(
            f"step {s}: {len(state)} live rows, {size} bytes, load {row['load_rate_rows_s']}, answer_ok {row['answer_ok']}"
        )
    return steps


# ---------------------------------------------------------------- the executor of one cell


def execute(cell, eng, store, run_dir, sched_dir, cfg, claim_cpus, emit, seed=data.SEED, log=lambda *_: None):
    """Run one cell once; `emit(row, hard)` receives the finished row. `eng` is a LifeHandle."""
    workload, klass = cell["workload"], cell["durability_class"]
    key = eng.name
    base = base_row(key, klass)
    emit = hostjob.emit_with_cell_fields(
        emit, None
    )  # top-level rows carry the cell fields like base_row (mmdbbench#754)

    def body(row, on_cap):
        row["exec_t0"] = time.time()
        deadline = time.monotonic() + cfg.budget_s if cfg.budget_s else None
        try:
            run_cell_body(row, deadline)
        except kill.CellBudget as e:
            # a result for the lane, not a failure of the harness: the cell keeps its row as a time bound, with the step it reached (#740, decisions: a censored cell)
            r = e.reached
            where = (
                f"step {r['step']} of {r['steps_total']}, operation {r['op_no']} of {r['ops_total']}"
                if "step" in r
                else f"operation {r['op_no']} of {r['ops_total']}, {r['kills_done']} kills made"
            )
            row.update(
                {
                    "outcome": "not finished",
                    "budget_s": cfg.budget_s,
                    "error": f"not finished within {budget_text(cfg.budget_s)}: reached {where}",
                    "reached": {k: v for k, v in r.items() if k != "steps"},
                    "metrics": {},
                }
            )
            if r.get("steps"):
                row["steps"] = r["steps"]

    def run_cell_body(row, deadline):
        if (
            engines.class_flag(key, klass) == "class unreachable" and klass == engines.CHECK_CLASS
        ):  # the engine has the `bounded` cell; only the class it cannot reach is not run
            row.update(
                {"outcome": "class unreachable", "error": f"{key} cannot reach the {klass} class", "metrics": {}}
            )
            return
        row["forms"] = eng.info["forms"]
        row.update(
            {k: v for k, v in eng.info.items() if k.startswith("arcadedb_")}
        )  # which of the four ArcadeDB versions ran (form, build, package, release)
        if workload == "growth":
            sched = data.read_schedule(sched_dir, "growth")
            model = data.Model(sched)
            steps = run_growth(eng, sched, model, cfg, base, log, deadline)
            row.update(
                {
                    "steps": steps,
                    "answer_ok": all(s["answer_ok"] for s in steps),
                    "ops_total": len(sched),
                    "schedule_ops": len(sched),
                    "mix": list(sched.params.mix),
                }
            )
            lat = [s["timed"][k]["median_ms"] for s in steps for k in s["timed"] if s["timed"][k]["median_ms"]]
            rates = [s["load_rate_rows_s"] for s in steps if s["load_rate_rows_s"]]
            row["metrics"] = {"median_ms": med(lat), "ops_per_s": med(rates)} if row["answer_ok"] else {}
            row["outcome"] = (
                "answered" if row["answer_ok"] else "wrong"
            )  # a wrong answer is a finding of this lane: the row stays, with no timing figure (#878)
        else:
            sched = data.read_schedule(sched_dir, "kill")
            model = data.Model(sched)
            eng.close()
            shutil.rmtree(eng.store, ignore_errors=True)
            pts, short = kill.plan_kills(sched, cfg.kills, seed, engines.engine_class(key).NOT_SENT)
            life = kill.run_life(
                sched,
                key,
                klass,
                os.path.join(run_dir, "life"),
                pts,
                seed=seed,
                dim=sched.params.dim,
                log=log,
                model=model,
                expect=eng.expected_settings(),
                cpus=eng.cpus,
                mem_gb=eng.mem_gb,
                vector_check=lambda w, state: vector_check(w, state, sched.params),
                inv5_rule=INV5_RULE,
                inv2_rule=INV2_RULE,
                deadline=deadline,
            )
            ks = life["kills"]
            row.update(
                {
                    "kills": [dict(k, **base) for k in ks],
                    "kills_planned": cfg.kills,
                    "kills_done": len(ks),
                    "inv5_rule": INV5_RULE,
                    "inv2_rule": INV2_RULE,
                    "short_windows": short,
                    "completed": life["completed"],
                    "final": life.get("final"),
                    "summary": kill.summary(ks, klass, eng.cls.NO_TXN) if ks else "no kill was made",
                    "process_kill_note": PROCESS_KILL_NOTE,
                }
            )
            if eng.cls.NO_TXN:  # a tear is a finding about the engine: the count goes on the row with the words that explain it (design 3.11, #336)
                row.update(
                    {
                        "torn_kills": sum(1 for k in ks if k.get("torn")),
                        "torn_parts": sum(k.get("torn") or 0 for k in ks),
                    }
                )
            age, flagged = kill.oldest_lost(ks)
            row["lost_age_ms_max"] = age
            row["window_flag"] = oracle.OLDER_THAN_WINDOW if flagged else None
            fails = sorted({f for k in ks for f in k.get("failures", [])})
            row["failures"] = fails
            rec = [k["recovery_s"] * 1000 for k in ks if k.get("recovery_s")]
            row["answer_ok"] = (
                not fails and life["completed"] and bool(life.get("final") and life["final"]["state_equal"])
            )
            row["metrics"] = {"median_ms": med(rec)} if rec and row["answer_ok"] else {}
            row["outcome"] = "answered" if row["answer_ok"] else "wrong"  # a finding, kept with no timing figure (#878)

    return tcells.run_limited(
        cell, eng, store, run_dir, claim_cpus, emit, True, body, harness=HARNESS, cold_start=False
    )  # the same whole-cell limit from outside as every lane (#866); `budget_s` is the check inside, at the same figure


PROCESS_KILL_NOTE = (
    "A SIGKILL of the process leaves the operating system's page cache intact, so data that reached write() survives even where no sync was made: the kill shows "
    "in-process buffering, atomicity and recovery and does not show the difference an fsync makes. Results read 'no loss in N kills', never 'durable'."
)
