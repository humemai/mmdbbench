"""A mixed parallel pass: one plan and one shared queue over the cells of several lanes (humemai/mmdbbench#588).

Today each lane's `run_ab.sh par` runs its own shared queue, so a document pass only packs document cells. Here the cells of every lane are one
queue (`shared_queue.build_queue`): one random permutation over all cells, the best of the seeded shuffles by `neighbour_score`, with the modality as
one more balance term. Every lane keeps its own harness: its schedule (`plan`, with its A/A copy, so the noise floor is measured per modality), its
cells, its child command (`<lane>_cli.py run-one`), its work folder and its rows file, and its analysis (`analyze`, unchanged). This module only merges
the cell lists, runs one memory budget (`--budget-gb`, the host's) over all of them, and sends every run to its own lane's `start` and `finish`.

A cell of the queue is `<lane>|<cell id>`: the lane name keeps the cell ids of two lanes apart. Rows land in the lane's own rows file with a `modality`
column; the neighbour record of a run (`overlaps`) names the neighbours with their lane. Setup, loads and the solo pass of every lane are done before the
pass (the lanes' own phases); the lanes' `plan` writes `schedule.json` in each work folder.

    uv run --no-project python experiments/mixed_pass.py deps|calibrate|plan|balance|parallel|analyze ...   (see docs/reproduce-next.md for the environment: `deps` prints the lanes' `--with` union)
    uv run --no-project python experiments/mixed_pass.py plan --work DIR --budget-gb 56 --margin-mb 256 \\
        --lane "document=experiments/document_lanes/document_cli.py parallel --data-root ... --work ... --run-name 26.12 ..." \\
        --lane "table=experiments/table_lanes/table_cli.py parallel --data-root ... --work ... --run-name 26.12 ..."

A `--lane` is `NAME=PATH-TO-LANE-CLI` and then the lane's own arguments, the ones its `run_ab.sh` gives `parallel`. The lanes that run through the table
driver are supported (table, document, key-value, lifecycle, time series, text search, cross model, graph). The vector lane has its own harness and joins as
`vector=experiments/vector_lane/__main__.py run-plan --phase queue ...` (`VectorLane`). `calibrate` runs the calibration block of every lane (as `parallel` does before its timed runs) and writes the peaks, with no timed run; `plan` builds the
merged queue and writes it without running anything (the queue `parallel` then runs, once every peak is saved); `balance --work DIR` prints how even that
queue's shuffle is, from `DIR/queue_mixed.json` alone; `parallel` calibrates what is not calibrated yet, builds and runs the queue.
"""

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import client_runner  # noqa: E402
import humemdb_pin  # noqa: E402
import row_provenance  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import worker_sets  # noqa: E402

SEP = "|"
VECTOR_DEPS = [
    "numpy==2.6.0"
]  # what the vector lane's own process imports; each cell child brings the packages of its arm (`vector_lane.__main__.ARM_DEPS`)


def work_store(work, cell):
    """Where a cell of a table-driver lane opens its store, unless its lane CLI says otherwise (`store_of_cell`): `<work>/store/<backend>`."""
    return os.path.join(work, "store", cell["backend"])


PARTS = (
    "one",
    "clients",
)  # the two parts of a pass (#898): the cells without a client count in their name (one operation after another), and the cells that name one, 1 included,
# which run as their own queue: the same CPU quota at every client count, for the server and all clients together (#1065)


def in_part(cid, part):
    """True when the lane's cell `cid` belongs to the part of the pass `part` (None: the whole pass)."""
    return part is None or core.is_client_cell(cid) == (part == "clients")


def part_tag(part):
    """The suffix of the queue and result files of the client-count part, so that both parts keep their own in one `--work` (they share the peaks and the excluded cells)."""
    return "_clients" if part == "clients" else ""


def queue_path(work, part=None):
    return os.path.join(work, f"queue_mixed{part_tag(part)}.json")


def result_path(work, pass_id, part=None):
    """The result status file of one pass (`queue_mixed_result-<hash of the pass id>.json`): two passes in one `--work` keep their own `short`, `broken` and `stopped`."""
    name = f"queue_mixed{part_tag(part)}_result-{hashlib.sha256(pass_id.encode()).hexdigest()[:16]}.json"
    return os.path.join(work, name)


def key(lane, cid):
    return f"{lane}{SEP}{cid}"


def split_key(k):
    lane, _, cid = k.partition(SEP)
    return lane, cid


class Lane:
    """One lane of the pass: its name, its `driver.parallel_pass` arguments (ctx, schedule, cells) and `setup`, which puts the harness globals of the lane
    (`core.HARNESS`, the lane registration, `driver.CLI`) in place; it is called before every step that reads them."""

    def __init__(self, name, ctx, schedule, cells, setup=None, analyze=None, deps=(), store_of_cell=work_store):
        if SEP in name or not name:
            raise sq.QueueError(f"bad lane name {name!r}")
        self.name, self.ctx, self.schedule, self.cells = name, ctx, schedule, cells
        self.setup = setup or (lambda: None)
        self.analyze = analyze  # a callable: the lane's own `analyze`
        self.deps = list(deps)  # the `--with` packages of the lane's wrapper
        self.store_of_cell = store_of_cell  # (work, cell) -> the store the cell opens, None when it opens none, or None for the lane: no store check
        self.setup()
        self.cbid = {core.cell_id(c): c for c in cells}
        for aa in core.aa_pairs(schedule):  # the A/A copies of this lane's control cells
            if aa["cell"] in self.cbid:
                self.cbid[aa["copy"]] = self.cbid[aa["cell"]]

    @property
    def seed(self):
        return self.schedule["seed"]

    @property
    def run_name(self):
        return self.ctx.get("run_name")

    def missing_stores(self):
        """{path: the lane step that makes it} of the stores the cells of this lane open that are not on disk."""
        if not self.store_of_cell:
            return {}
        queued = (
            c for c in self.cells if core.cell_id(c) in self.schedule["needed"]
        )  # a cell the schedule does not run is never opened
        paths = {self.store_of_cell(self.ctx["work"], c) for c in queued}
        return {p: "load" for p in sorted(p for p in paths if p) if not os.path.isdir(p)}

    def peaks(self, learned, exclude=()):
        return driver.timed_needs(self.schedule, learned, self.ctx, self.cbid, exclude)

    def read_peaks(self):
        return driver.read_peaks(self.ctx, self.schedule)

    def calibrate(self, cfg, log, exclude=()):
        """The lane's calibration block (its own, as `driver.parallel_pass` runs it): returns the learned peaks {cell: MiB}. An excluded cell is retried when its cap fits the budget."""
        self.setup()
        return driver.calibrate(self.ctx, cfg, self.schedule, self.cbid, log, exclude=exclude)

    def refuse_client_cells(self, cells):
        """The driver's refusal of a test with a client count that cannot have one budget (`refuse_clients_beside_server`), before anything runs."""
        self.setup()
        driver.refuse_clients_beside_server(self.ctx, [self.cbid[c] for c in cells])

    def calibration_plan(self, cfg, exclude=()):
        """{cell: {"full": cap in MiB, "first": first limit or None, "weight": charges}} of the cells that still need a calibration run (the driver's own list), for the one calibration queue of all lanes (#878)."""
        self.setup()
        todo = driver.calibration_todo(self.ctx, cfg, self.schedule, self.cbid, exclude)
        first = driver.calibration_first_caps(self.ctx, self.schedule, todo)
        weights = driver.queue_weights(self.ctx, {c: self.cbid[c] for c in todo})
        floor = {
            c: driver.memory_floor_mb(self.ctx, self.cbid[c]) for c in todo
        }  # the queue admits what the run will take (#883)
        return {
            c: {
                "full": max(float(self.schedule["peaks_mb"][c]), floor[c]),
                "first": first.get(c),
                "weight": weights.get(c, 1),
            }
            for c in todo
        }

    def calibration_hooks(self, cfg, caps, log):
        """`start` and `finish` of this lane's calibration runs at `caps` {cell: MiB} (never data); each run's peak is written as it ends."""
        self.setup()
        ctx = dict(self.ctx, claim_cpus=cfg.placement)
        return driver.lane_hooks(
            ctx, cfg, self.schedule, self.cbid, caps, calibration=True, row_extra={"modality": self.name}, log=log
        )

    def calibration_over(self, small):
        """The cells that reached, or failed at, their first limit `small` {cell: MiB}: they run again at the cap."""
        self.setup()
        return driver.calibration_went_over(self.ctx, self.schedule, small)

    def missing_peaks(self, peaks):
        """The cells the calibration block must give a peak (the driver's own list: capped, needed, not the A/A copy) that `peaks` lacks."""
        sch = self.schedule
        return sorted(
            c
            for c, src in sch["peak_source"].items()
            if src == "cap"
            and c in sch["needed"]
            and c in self.cbid
            and not c.endswith(core.AA_SUFFIX)
            and c not in peaks
            and sch["peaks_mb"][c] > 0
        )

    def items(self, learned, cfg, exclude=()):
        """(items, solo_only): the cells this lane puts in the queue, each {needed, wall, cls, peak, aa} (`aa`: it is the lane's A/A copy; `wall` is the solo wall time the queue predicts overlaps
        from, None when the lane has none; `peak` the memory need in MiB before the margin), and the cells that stay out with their reasons."""
        lp = self.peaks(learned, exclude)
        cells, out = split_excluded(
            [c for c in self.schedule["needed"] if c in self.cbid], set(exclude), core.AA_SUFFIX
        )
        queued, solo = sq.split_by_peak(cells, lp, cfg)
        queued = self.add_controls(queued, lp)
        full = sq.share_max(self.schedule["peaks_mb"], exclude)
        items = {
            c: dict(
                needed=self.schedule["needed"][c],
                rule={k: self.schedule[k] for k in ("needed_spread", "spread_limit") if k in self.schedule},
                wall=self.schedule["cells"][c]["wall"],
                cls=self.schedule["classes"][c],
                peak=lp[c],
                full=full[c],
                aa=c.endswith(core.AA_SUFFIX),
            )
            for c in queued
        }
        return items, dict(self.schedule.get("solo_only", {}), **solo, **{c: EXCLUDED_WHY for c in out})

    def add_controls(self, queued, lp):
        """`queued` with an A/A control for every client count (and for the cells without one) that lost the schedule's: left out by `calibrate
        --allow-missing` or over the budget. It is picked from the admitted cells the same way (`core.aa_cell`), so a restart picks the same one."""
        covered = {core.client_count(c) for c in queued if c.endswith(core.AA_SUFFIX)}
        pools = {}
        for c in queued:
            if core.client_count(c) not in covered:
                pools.setdefault(core.client_count(c), []).append(c)
        s = self.schedule
        for pool in pools.values():
            c = core.aa_cell(s["cells"], pool)
            copy = c + core.AA_SUFFIX
            for name in ("cells", "classes", "peaks_mb", "peak_source", "needed"):
                if c in s.get(name, {}):
                    s[name][copy] = s[name][c]
            self.cbid[copy] = self.cbid[c]
            lp[copy] = lp[c]
            queued = [*queued, copy]
        return queued

    def record_not_run(self, cells, pass_id):
        """The rows of the cells {cell: (outcome, cell)} that the pass does not run because the same test failed there."""
        pairs = []
        for cid, (outcome, source) in cells.items():
            form = {"outcome": outcome, "error": not_run_text(source, outcome), "not_run_after": source}
            if sq.is_copy(cid):  # the row of an A/A copy says that its control was not run
                form["aa_copy"] = True
            pairs.append((self.cbid[cid], form))
        driver.write_static_rows(self.ctx, pairs, mixed_pass=pass_id)  # one read of the rows for all of them

    def hooks(self, cfg, pass_id, learned, log):
        """The `start` and `finish` of `shared_queue.run_queue` for this lane's runs (their job `cell` is the lane's own cell id)."""
        ctx = dict(self.ctx, claim_cpus=cfg.placement)
        return driver.lane_hooks(
            ctx,
            cfg,
            self.schedule,
            self.cbid,
            self.peaks(learned),
            row_extra={"modality": self.name, "mixed_pass": pass_id},
            log=log,
        )

    def resume_rows(self, pass_id):
        """The data rows of this pass already on disk, for the provenance check of a resume (#878)."""
        return driver.resume_rows(self.ctx, pass_id)

    def have(self, cells, pass_id):
        """Valid parallel runs of this pass already on disk, per cell (a restart does not repeat them)."""
        return driver.have_valid(self.ctx, set(cells), mixed_pass=pass_id)

    def have_settled(self, cells, pass_id):
        """{cell: outcome} of the cells a finished run of this pass already settled."""
        return driver.have_settled(self.ctx, set(cells), mixed_pass=pass_id)

    def have_bad(self, cells, pass_id):
        """{cell: [reasons]} of this pass's runs on disk that were invalid for the cell's own reason."""
        return driver.have_bad(self.ctx, set(cells), mixed_pass=pass_id)

    def have_figures(self, cells, pass_id):
        """{cell: [figure of each valid run]} of the same runs: what the spread rule reads on a restart."""
        return driver.have_figures(self.ctx, set(cells), mixed_pass=pass_id)


def not_run_text(source, outcome):
    how = "with fewer clients" if sq.without_clients(source) else "without a client count"
    return f"not run: the same test {how} ({source}) ended as `{outcome}`"


def failed_without_clients(lane, cells, pass_id):
    """{cell: (outcome, test without a client count)} of the queued client cells `cells` of `lane` whose test without a client count ended, in a valid run of
    this pass, over its time limit, out of memory, or with a wrong answer (`shared_queue.SETTLING_OUTCOMES`): the database's own failure, so the test is not run
    again with 1, 2, or 4 clients. The A/A copy of such a cell is among them. A test that has no such counterpart, or whose counterpart has no finished run, runs."""
    plain = {c: sq.without_clients(c) for c in cells}
    tests = {p for p in plain.values() if p}
    settled = lane.have_settled(tests | {p + core.AA_SUFFIX for p in tests}, pass_id)
    # as in the verdict: one wrong answer of the test or of its A/A copy ends it as `wrong`, whatever its other runs say
    suffixes = ("", core.AA_SUFFIX, "@aa")  # the vector lane names its copy `@aa`
    for p in tests:
        if any(settled.get(p + s) == "wrong" for s in suffixes):
            settled[p] = "wrong"
    return {c: (settled[p], p) for c, p in plain.items() if p in settled}


EXCLUDED_WHY = "excluded: allowed to stay without a peak (calibrate --allow-missing)"


def split_excluded(cells, exclude, aa_suffix):
    """(kept, out): `out` are the cells named in `exclude` and the A/A copy (`<cell><aa_suffix>`) of each; `kept` the rest, in order."""
    out = [c for c in cells if c in exclude or (c.endswith(aa_suffix) and c[: -len(aa_suffix)] in exclude)]
    return [c for c in cells if c not in out], out


class VectorLane:
    """The vector lane in a mixed pass. It has its own harness, not the table driver's (`vector_lane`: its schedule, its cells that are `arm/dataset`, its
    child `python -m vector_lane cell`, its rows and its `verdict`), so this adapter gives the pass the same methods as `Lane`: calibration block, queue
    items, hooks and the valid runs of a restart. The lane's own code does the work (`vector_lane.__main__` and `queue_run.queue_hooks`), as in its
    `run-plan --phase queue`. The vector lane has no solo pass, so the wall time of a cell is that of its calibration run (`calibration_walls`)."""

    def __init__(self, name, a, vm):
        if SEP in name or not name:
            raise sq.QueueError(f"bad lane name {name!r}")
        if a.cmd != "run-plan" or a.phase != "queue" or a.dry_run:
            raise sq.QueueError("the vector lane joins with `run-plan --phase queue` (no --dry-run)")
        self.name, self.a, self.vm = name, a, vm
        self.sched = json.load(open(a.schedule, encoding="utf-8"))
        self.ctx = {"work": a.out_dir, "run_name": a.run_name}
        self.deps = list(VECTOR_DEPS)
        self.spec = f"=={a.arcadedb}" if a.arcadedb else ""
        self.peaks_path = a.peaks or os.path.join(a.out_dir, "peaks.json")
        self.rows_path = os.path.join(a.out_dir, "rows.jsonl")
        self.log_path = os.path.join(a.out_dir, "queue.jsonl")
        os.makedirs(a.out_dir, exist_ok=True)
        self.pass_id = None  # the id of the pass (set before `analyze`): the verdict reads only its rows and records
        self.mixed_work = None  # the folder of the mixed pass (`--work`), set before `analyze`: its result file is the one the verdict reports

        def analyze():
            if not self.mixed_work or not self.pass_id:
                raise sq.QueueError(
                    "analyze of the vector lane needs --work and a pass id, the folder and the identity of the mixed pass (its result file)"
                )
            argv = ["verdict", "--out-dir", a.out_dir, "--schedule", a.schedule, "--lane", name]
            for part in (None, "clients"):  # the queue of the client counts has its own status file
                argv += ["--result", result_path(self.mixed_work, self.pass_id, part)]
            argv += ["--pass-id", self.pass_id]
            return vm.cmd_verdict(vm.parser().parse_args(argv))

        self.analyze = analyze

    @property
    def seed(self):
        return self.sched["seed"]

    @property
    def run_name(self):
        return self.a.run_name

    def setup(self):
        pass

    def refuse_client_cells(self, cells):
        """Nothing to refuse: every served arm of this lane has its server inside the test's one container (#1112)."""

    def missing_stores(self):
        """{path: the lane step that makes it} of the built stores (`--store-root`) of the cells that have a store copy; a cell with none runs as one claim."""
        root = getattr(self.a, "store_root", None)
        if not root:
            return {}
        out = {}
        for cid in self.sched["cells"]:
            arm, ds = self.vm.schedule.split_cell(cid)
            path = self.vm.cellmod.store.store_dir(root, arm, ds)
            if self.vm.engines.ENGINES[arm].COPY_KIND is None:
                continue
            # cmd_cell reports a capped or OOM build without opening a store.
            limits = self.vm.limits
            if limits.over_cap_record(self.a.workdir, limits.load_name(arm, ds)):
                continue
            store = self.vm.cellmod.store
            # Stop before starting any lane if the stored build belongs to another release.
            try:
                meta = store.read_meta(path, arm=arm)
            except store.StoreError as exc:
                raise sq.QueueError(f"lane {self.name}: {exc}") from exc
            if meta is None or not os.path.exists(os.path.join(path, store.DB)):
                out[path] = "build"
        return out

    def read_peaks(self):
        saved = json.load(open(self.peaks_path, encoding="utf-8")) if os.path.exists(self.peaks_path) else {}
        return sq.borrow_calibration(saved, self.sched["cells"])

    def calibrate(self, cfg, log, exclude=()):
        peaks = self.read_peaks()
        missing = [c for c in self.sched["cells"] if c not in peaks]
        if exclude:  # an excluded cell is retried when its cap fits the budget, skipped (not refused) when it does not
            _, too_big = self.vm.queue_run.split_by_need(missing, self.a.mem_gib * 1024, {}, cfg)
            missing = [c for c in missing if c not in too_big or c not in set(exclude)]
        if missing:  # a cell with no learned peak is calibrated once, never as data (PREREG-vector-lane.md section 12)
            self.vm.calibrate_cells(self.a, self.sched, cfg, self.spec, missing, peaks, self.peaks_path)
        return self.read_peaks()

    def missing_peaks(self, peaks):
        return sorted(c for c in self.sched["cells"] if c not in peaks)

    def calibration_plan(self, cfg, exclude=()):
        vm, a = self.vm, self.a
        peaks = self.read_peaks()
        missing = [c for c in self.sched["cells"] if c not in peaks]
        if exclude:
            _, too_big = vm.queue_run.split_by_need(missing, a.mem_gib * 1024, {}, cfg)
            missing = [c for c in missing if c not in too_big or c not in set(exclude)]
        # of the client counts of one test only the largest runs; a cell left out of the pass is still retried
        missing = [
            c for c in missing if c in set(exclude) or sq.calibration_cell(c, self.sched["cells"], exclude) == c
        ]
        cap = float(a.mem_gib * 1024)
        first = float(getattr(a, "calibration_first_gb", vm.FIRST_LIMIT_GIB) or 0) * 1024
        two = bool(first) and first < cap and not a.no_cgroup
        return {c: {"full": cap, "first": first if two else None, "weight": 1} for c in missing}

    def calibration_hooks(self, cfg, caps, log):
        a, vm = self.a, self.vm
        base = vm.common_cell_args(a, a.out_dir)
        rows_path = os.path.join(a.out_dir, "rows_CALIBRATION.jsonl")
        base = base[: base.index("--out")] + ["--out", rows_path]
        log_path = os.path.join(a.out_dir, "queue_CALIBRATION.jsonl")
        argv_for = vm.timed_argv_for(a, self.spec, base, True)

        def save(job=None, record=None):
            vm.save_peaks_file(a, rows_path, log_path, self.peaks_path)

        return vm.queue_run.queue_hooks(
            cfg,
            argv_for,
            lambda: vm.read_rows(rows_path),
            log_path,
            cgroup=not a.no_cgroup,
            cap_s=self.sched["run_cap_s"],
            env_extra={"VECLANE_MODALITY": self.name},
            throttle_voids=False,
            full_mb=a.mem_gib * 1024,
            calibration=True,
            change_rows=lambda: vm.read_rows(vm.changes.path_for(rows_path)),
            after_run=save,
        )

    def calibration_over(self, small):
        log_path = os.path.join(self.a.out_dir, "queue_CALIBRATION.jsonl")
        return set(self.vm.cells_over_first_limit(log_path, list(small), self.a.mem_gib * 1024))

    def calibration_walls(self):
        """{cell: seconds} from start to end of the calibration run of each cell, as the queue recorded them: the vector rows carry no wall time. A run that
        finished counts, also one without a figure (over its limit, out of memory, or stopped at the run cap); a failed one does not. The lane's own
        `calibrate` logs its runs at the lane cap apart (`_FALLBACK`), and the later run of a cell replaces the earlier one."""
        out_dir, censored = self.a.out_dir, self.vm.verdict.CENSORED
        rows = {r.get("exec_id"): r for r in self.vm.read_rows(os.path.join(out_dir, "rows_CALIBRATION.jsonl"))}
        walls = {}
        for name in ("queue_CALIBRATION.jsonl", "queue_CALIBRATION_FALLBACK.jsonl"):
            for rec in self.vm.queue_run.read_log(os.path.join(out_dir, name)):
                if rec.get("invalid_reason"):
                    continue
                row = rows.get(rec.get("exec_id"))
                outcome = None if row is None else row.get("outcome")
                answered = row is not None and not row.get("error") and outcome not in ("error", None)
                if answered or outcome in censored or rec.get("outcome") in censored:
                    walls[rec["cell"]] = max(rec["end"] - rec["start"], 1e-6)
        return walls

    def items(self, learned, cfg, exclude=()):
        suffix = self.vm.schedule.CONTROL_SUFFIX
        cells, out = split_excluded(self.vm.schedule.queue_cells(self.sched), set(exclude), suffix)
        try:  # excluded cells are out before the admission check: their default cap may not fit a small budget
            needs = self.vm.block_needs(self.a, cells, learned, cfg, False)
        except SystemExit as e:  # the lane's own refusal: a cell above the whole budget stops the start
            raise sq.QueueError(str(e))
        walls = sq.borrow_calibration(
            self.calibration_walls(), self.sched["cells"]
        )  # no run of a cell yet: the placeholder, which `balance` refuses, as in the other lanes
        return {
            c: dict(
                needed=self.sched["needed"],
                rule={k: self.sched[k] for k in ("needed_spread", "spread_limit") if k in self.sched},
                wall=walls.get(self.vm.schedule.real_cell(c), core.FALLBACK_WALL_S),
                cls="vector",
                peak=needs[c],
                full=self.a.mem_gib * 1024,
                aa=c.endswith(suffix),
                searched=self.vm.schedule.real_cell(c) in walls,  # its wall holds the search for the operating point
                unlogged=self.vm.schedule.real_cell(c) not in walls and self.vm.schedule.real_cell(c) in learned,
            )
            for c in cells
        }, {c: EXCLUDED_WHY for c in out}

    def record_not_run(self, cells, pass_id):
        """The rows of the cells {cell: (outcome, cell)} that the pass does not run because the same test failed there."""
        have = {
            r.get("cell")
            for r in self.vm.read_rows(self.rows_path)
            if r.get("mode") == "static" and r.get("mixed_pass") == pass_id
        }
        for cid, (outcome, source) in cells.items():
            if cid not in have:
                row = {"cell": cid, "mode": "static", "role": "static", "mixed_pass": pass_id, "outcome": outcome}
                row.update(not_run_after=source, error=not_run_text(source, outcome))
                core.append_row(self.rows_path, row_provenance.stamp(row))

    def hooks(self, cfg, pass_id, learned, log):
        a = self.a
        argv_for = self.vm.timed_argv_for(a, self.spec, self.vm.common_cell_args(a, a.out_dir), calibration=False)
        return self.vm.queue_run.queue_hooks(
            cfg,
            argv_for,
            lambda: self.vm.read_rows(self.rows_path),
            self.log_path,
            cgroup=not a.no_cgroup,
            cap_s=self.sched["run_cap_s"],
            env_extra={"VECLANE_MODALITY": self.name, "VECLANE_MIXED_PASS": pass_id},
            full_mb=a.mem_gib * 1024,
            change_rows=lambda: self.vm.read_rows(self.vm.changes.path_for(self.rows_path)),
        )

    def resume_rows(self, pass_id):
        return [
            r
            for r in self.vm.read_rows(self.rows_path)
            if r.get("mixed_pass") == pass_id and r.get("role", "data") == "data"
        ]

    def have(self, cells, pass_id):
        return self.vm.valid_have(self.rows_path, self.log_path, calibration=False, mixed_pass=pass_id)

    def have_settled(self, cells, pass_id):
        return self.vm.valid_settled(self.rows_path, self.log_path, pass_id)

    def have_bad(self, cells, pass_id):
        return {}  # the vector lane's own-invalid runs are not carried over a restart

    def have_figures(self, cells, pass_id):
        return self.vm.valid_figures(self.rows_path, self.log_path, mixed_pass=pass_id)


def load_lane(spec):
    """`NAME=PATH-TO-LANE-CLI arg arg ...` to a Lane: the lane's own parser reads the arguments, its `parallel_lane` gives the pass."""
    head, _, rest = spec.partition(" ")
    name, eq, path = head.partition("=")
    if not eq:
        raise sq.QueueError(f"--lane wants NAME=PATH-TO-LANE-CLI [args], got {spec!r}")
    path = os.path.abspath(path)
    if (
        os.path.basename(os.path.dirname(path)) == "vector_lane"
    ):  # a package with relative imports: imported by name, as `python -m vector_lane` does
        mod = importlib.import_module("vector_lane.__main__")
    else:
        sp = importlib.util.spec_from_file_location("mixed_lane_" + name.replace("-", "_"), path)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
    if not hasattr(mod, "parallel_lane") and not hasattr(mod, "timed_argv_for"):
        raise sq.QueueError(f"{path} has no parallel_lane: its lane does not run through the table driver")
    argv = shlex.split(rest)
    if (
        os.path.basename(os.path.dirname(path)) == "vector_lane"
    ):  # the vector lane: its own harness, not the table driver's
        return VectorLane(name, mod.parser().parse_args(argv), mod)
    setup = getattr(mod, "setup", None)
    if setup:
        setup()
    a = mod.parser().parse_args(argv)
    ctx, sched, cells = mod.parallel_lane(a)
    an = mod.parser().parse_args(["analyze"] + argv[1:]) if argv[:1] == ["parallel"] else None
    return Lane(
        name,
        ctx,
        sched,
        cells,
        setup,
        (lambda: mod.cmd_analyze(an)) if an else None,
        wrapper_deps(path),
        getattr(mod, "store_of_cell", work_store),
    )


def wrapper_deps(cli_path):
    """The `--with` packages of the lane's `run_ab.sh` (its `cli()` line, next to the lane CLI): what the lane's children import. [] when it has no wrapper."""
    sh = os.path.join(os.path.dirname(os.path.abspath(cli_path)), "run_ab.sh")
    if os.path.basename(os.path.dirname(sh)) == "vector_lane":
        return list(VECTOR_DEPS)
    if not os.path.exists(sh):
        return []
    out = []
    for line in open(sh, encoding="utf-8"):
        if line.startswith("cli()"):
            for m in re.finditer(r"--with\s+(?:'([^']+)'|\"([^\"]+)\"|(\S+))", line):
                spec = next(g for g in m.groups() if g).replace("$HUMEMDB_VERSION", humemdb_pin.VERSION)  # humemdb.env
                d = re.fullmatch(
                    r"\$\{([A-Za-z_][A-Za-z0-9_]*):-([^}]+)\}", spec
                )  # a default such as ${KV_ARCADE_PACKAGE:-arcadedb==26.12.1.post1}; the variable, when set and not empty, replaces it
                out.append((os.environ.get(d.group(1)) or d.group(2)) if d else spec)
    return out


def dist_name(spec):
    return re.split(r"[=<>!~\[ ;]", spec, maxsplit=1)[0]


def union_deps(lane_deps):
    """The union of the lanes' `--with` specs, or a QueueError when two lanes pin one package differently (no single environment can hold both)."""
    loose = [f"{s} ({lane})" for lane, specs in lane_deps.items() for s in specs if "==" not in s]
    if loose:
        # a package that is not pinned is resolved to the newest release when each command starts, so a pass of days could run on two versions of it (humemai/mmdbbench#873)
        raise sq.QueueError(
            "a package without a version in the lanes' `--with`: "
            + ", ".join(sorted(loose))
            + ". Pin it in the lane's run_ab.sh"
        )
    pins = {}
    for lane, specs in lane_deps.items():
        for s in specs:
            pins.setdefault(dist_name(s).lower().replace("_", "-"), {}).setdefault(s, []).append(lane)
    clash = {n: v for n, v in pins.items() if len(v) > 1}
    if clash:
        raise sq.QueueError(
            "the lanes pin one package differently, so no one environment holds them all: "
            + "; ".join(
                f"{n}: " + ", ".join(f"{s} ({'/'.join(ls)})" for s, ls in v.items()) for n, v in sorted(clash.items())
            )
            + ". Move the lanes to one pin, or run them in separate passes"
        )
    return sorted(s for v in pins.values() for s in v)


def check_stores(lanes):
    """The precondition of a pass: setup and loads of every modality are done, so every store a cell opens is on disk. A lane with a store missing would
    fail at its first run, after the other lanes started; refuse here, naming the lane, the path and the step."""
    for ln in lanes:
        missing = ln.missing_stores()
        if missing:
            path, step = next(iter(missing.items()))
            raise sq.QueueError(
                f"lane {ln.name}: {len(missing)} store(s) missing, first {path}; run the lane's `{step}` for it, then plan again"
            )


def check_env(lanes):
    """The children of the mixed pass run with this process's Python (`sys.executable`), not with the `--with` of each lane's wrapper. Refuse to start when a
    package of a participating lane's wrapper is not installed here, naming the command that builds the environment."""
    from importlib import metadata

    missing = []
    for s in union_deps({ln.name: ln.deps for ln in lanes}):
        try:
            metadata.version(dist_name(s))
        except metadata.PackageNotFoundError:
            missing.append(s)
    if missing:
        raise sq.QueueError(
            f"the environment lacks {missing}; start the pass with the union of the lanes' packages: "
            "`mapfile -t W < <(uv run --no-project python experiments/mixed_pass.py deps --lane ...)` and "
            '`uv run --no-project "${W[@]}" python -I experiments/mixed_pass.py parallel ...` (docs/reproduce-next.md)'
        )


def refuse_mixed_parts(cells, cfg, part):
    """A cell with a client count needs the two-core workers of `--part clients`: a pass without `--part` has one-core workers."""
    clients = [k for k in cells if core.is_client_cell(split_key(k)[1])]
    if part is None and cfg.n > 1 and clients:
        raise sq.QueueError(
            f"{len(clients)} cells with a client count (first: {clients[0]}) need their own queue: run `--part one` and `--part clients`"
        )


def merge(lanes, cfg, learned=None, seed=None, tries=sq.TRIES, exclude=(), part=None):
    """The one queue of all lanes. `learned` is {lane: {cell: peak}} (the lane's peaks.json). Returns (queue, solo_only): the queue over `<lane>|<cell>`
    keys, with every lane's A/A copy and its own `needed`; `solo_only` is {key: reason} of the cells that stay out (no measured peak, above the budget, or
    named in `exclude`: the '<lane>|<cell>' keys that `calibrate --allow-missing` left without a peak). `part` (`PARTS`) keeps only that part's cells."""
    seeds = {ln.seed for ln in lanes}
    if seed is None:
        if len(seeds) != 1:
            raise sq.QueueError(f"the lanes' schedules have different seeds {sorted(seeds)}; pass --seed")
        seed = seeds.pop()
    if len({ln.name for ln in lanes}) != len(lanes):
        raise sq.QueueError("two lanes have one name")
    cells, needed, durations, classes, modalities, peaks, solo_only, aa_cells = [], {}, {}, {}, {}, {}, {}, []
    full = {}  # the full cap of every queued cell: a first memory end sends the cell here (#878)
    excluded = set(exclude)
    flagged = {"searched": [], "unlogged": []}  # the vector lane's marks on its walls, for `balance`
    rules = set()  # the base `needed` and the spread rule of every queued cell: one for the whole pass
    for ln in lanes:
        mine = {split_key(k)[1] for k in excluded if split_key(k)[0] == ln.name}
        items, solo = ln.items((learned or {}).get(ln.name, {}), cfg, exclude=mine)
        clients = [c for c in items if in_part(c, part) and core.is_client_cell(c)]
        if clients:
            ln.refuse_client_cells(clients)
        for c, why in solo.items():
            if in_part(c, part):
                solo_only[key(ln.name, c)] = why
        for c, it in items.items():
            if not in_part(c, part):
                continue
            k = key(ln.name, c)
            cells.append(k)
            needed[k] = it["needed"]
            rules.add((it["needed"], tuple(sorted(it.get("rule", {}).items()))))
            if it["wall"] is not None:
                durations[k] = it["wall"]
            classes[k] = key(ln.name, it["cls"])  # a class name of one lane never meets the same name of another
            modalities[k] = ln.name
            peaks[k] = it["peak"]
            full[k] = it.get("full", it["peak"])
            if it["aa"]:
                aa_cells.append(k)
            for mark, marked in flagged.items():
                if it.get(mark):
                    marked.append(k)
    if not cells:
        raise sq.QueueError("no cell is queued in any lane")
    refuse_mixed_parts(cells, cfg, part)
    if len(rules) > 1:
        raise sq.QueueError(
            f"the lanes' schedules have different run rules {sorted(rules)}; regenerate the schedules with the same --needed"
        )
    queue = sq.build_queue(
        cells,
        cfg.n,
        needed=needed,
        seed=seed,
        tries=tries,
        durations=durations,
        classes=classes,
        modalities=modalities,
        **dict(rules.pop()[1]),
    )
    queue["peaks_mb"] = peaks
    queue["full_mb"] = full
    queue["durations"] = (
        durations  # what `balance` reads to simulate the overlaps again (cells without a solo wall time count one unit)
    )
    queue["classes"] = classes
    queue["aa_cells"] = sorted(aa_cells)
    queue.update({f"{mark}_walls": sorted(marked) for mark, marked in flagged.items()})
    return queue, solo_only


def summary(queue, solo_only):
    """The merged plan in a few lines: runs per modality (A/A copies counted separately) and the score."""
    mods = queue["modalities"]
    per = {}
    for j in queue["jobs"]:
        m = mods[j["cell"]]
        per.setdefault(m, {"cells": set(), "runs": 0, "aa_runs": 0})
        per[m]["cells"].add(j["cell"])
        per[m]["runs"] += 1
        per[m]["aa_runs"] += j["cell"] in queue["aa_cells"]
    lines = [
        f"queue: {len(queue['jobs'])} runs of {len(queue['needed'])} cells in {len(per)} modalities, {queue['n_workers']} workers, "
        f"score {queue['score']} (conflicts {queue['conflicts']}, variant {queue['variant']} of {queue['tries']}), {len(solo_only)} cells stay solo"
    ]
    for m in sorted(per):
        v = per[m]
        lines.append(
            f"  {m}: {len(v['cells'])} cells, {v['runs']} runs queued, of which {v['aa_runs']} of the A/A copy"
        )
    return lines


def placeholder_walls(queue):
    """The queued cells whose wall time is the one a lane's `plan` gives a cell it has no run of (`core.FALLBACK_WALL_S`)."""
    return sorted(
        c for c, w in (queue.get("durations") or {}).items() if c in queue["needed"] and w == core.FALLBACK_WALL_S
    )


def balance_report(queue, top=3):
    """The shuffle's balance from a built queue (`queue_mixed.json`), as lines; no threshold is applied. The overlaps are simulated again as the score does
    (`shared_queue.overlap_events`: the predicted solo wall time of a cell, one unit when it has none; time is in those units). Per modality M and other
    modality N: the mean over the cells of M of the time spent beside cells of N, and per M the min, max and max/min of those means over N. Then the cell
    pairs met most and least (pairs of one modality included; a pair never met has 0)."""
    mods = queue.get("modalities") or {}
    cells = sorted(queue["needed"])
    durations, classes = queue.get("durations") or {}, queue.get("classes") or None
    order = [(j["cell"], j["rep"]) for j in queue["jobs"]]
    workers = min(queue["n_workers"], len(queue["needed"]))  # no cell runs twice at once: the other workers stay idle
    conflicts, imbalance, score = sq.neighbour_score(order, workers, durations, classes, mods or None)
    pair, beside = {}, {}  # beside[(cell, modality)]: time of the cell beside cells of that modality
    for ci, cj, ov in sq.overlap_events(order, workers, durations):
        if ci == cj:
            continue
        pair[(ci, cj) if ci < cj else (cj, ci)] = pair.get((ci, cj) if ci < cj else (cj, ci), 0.0) + ov
        for a, b in ((ci, cj), (cj, ci)):
            beside[(a, mods.get(b))] = beside.get((a, mods.get(b)), 0.0) + ov
    lines = [
        f"balance: {len(order)} runs of {len(cells)} cells, {queue['n_workers']} workers, score {score:g} (conflicts {conflicts}, imbalance {imbalance:g}); "
        f"the queue file records score {queue['score']:g}"
        + ("" if abs(score - queue["score"]) <= 1e-6 * max(1.0, abs(score)) else " (they differ)")
    ]
    alone = workers == 1
    needed, timed = queue["needed"], [c for c in cells if c in durations]
    hours = sum(needed[c] * durations[c] for c in timed) / 3600
    untimed = [(mods or {}).get(c, "?") for c in cells if c not in durations]
    left_out = ", ".join(f"{m} {untimed.count(m)}" for m in sorted(set(untimed)))
    lines.append(
        f"  estimate: {hours:.1f} worker-hours at the queued runs, about {hours / workers:.1f} h on {workers} workers "
        + (
            "before any replacements or historical spread top-ups"
            if queue.get("needed_spread")
            else "before any replacements"
        )
        + f"; {len(untimed)} cells have no wall time and are not counted"
        + (f" ({left_out})" if untimed else "")
        + (
            f"; {len(queue['searched_walls'])} vector cells are timed by their calibration run, which also searches for the operating point, "
            "so their part is an upper bound"
            if queue.get("searched_walls")
            else ""
        )
    )
    unmeasured = placeholder_walls(queue)
    if unmeasured:
        lines.append(
            f"  NOT AN ESTIMATE: {len(unmeasured)} cells have the placeholder wall of {core.FALLBACK_WALL_S:.0f} s, not a measured one "
            f"(plan each lane again after calibrate): {', '.join(unmeasured[:5])}"
        )
    if queue.get("unlogged_walls"):
        lines.append(
            f"  {len(queue['unlogged_walls'])} vector cells have a saved peak and no logged calibration run: delete their entries from the lane's "
            f"peaks.json and calibrate again: {', '.join(queue['unlogged_walls'])}"
        )
    if alone:
        lines.append("  no neighbours to balance: one cell runs at a time")
        return lines
    names = sorted(set(mods.values()))
    for m in names:
        mine = [c for c in cells if mods[c] == m]
        means = {n: sum(beside.get((c, n), 0.0) for c in mine) / len(mine) for n in names if n != m}
        if not means:
            continue
        lo, hi = min(means.values()), max(means.values())
        lines.append(
            f"  {m} ({len(mine)} cells): mean time per cell beside "
            + ", ".join(f"{n} {v:.1f}" for n, v in sorted(means.items()))
            + f"; min {lo:.1f}, max {hi:.1f}, ratio "
            + (f"{hi / lo:.2f}" if lo > 0 else "inf")
        )
    allpairs = {(a, b): pair.get((a, b), 0.0) for i, a in enumerate(cells) for b in cells[i + 1 :]}
    ranked = sorted(allpairs.items(), key=lambda kv: (kv[1], kv[0]))
    never = sum(1 for _, v in ranked if v == 0)
    lines.append(f"  cell pairs: {len(ranked)}, never met {never}")
    lines.append("  most met: " + "; ".join(f"{a} + {b} {v:.1f}" for (a, b), v in reversed(ranked[-top:])))
    lines.append("  least met: " + "; ".join(f"{a} + {b} {v:.1f}" for (a, b), v in ranked[:top]))
    return lines


def over_share_report(rows_by_part):
    """Lines that say how many runs of each part used more CPU than their cell's share (`cpu_cores_used_mean` above `cell_cores`), with their cells and
    values (2026-12-24). `rows_by_part` is {part name: [(cell, row)]}. Information only: nothing is voided for it."""
    lines = []
    for part, rows in rows_by_part.items():
        read = [(c, r) for c, r in rows if r.get("cpu_cores_used_mean") is not None and r.get("cell_cores")]
        over = [(c, r) for c, r in read if r["cpu_cores_used_mean"] > r["cell_cores"]]
        lines.append(
            f"cpu use, {part}: {len(over)} of {len(read)} rows with a reading used more than the share ({len(rows) - len(read)} rows have none)"
            + ("" if not over else ":")
        )
        lines += [f"  {c}: {r['cpu_cores_used_mean']:.2f} cores, share {r['cell_cores']}" for c, r in over]
    return lines


def rows_by_part(lanes, pass_id):
    """{part name: [(lane|cell, row)]} of the data rows of the pass."""
    out = {"one-after-another rows": [], "client-count rows": []}
    for ln in lanes:
        ln.setup()
        for r in ln.resume_rows(pass_id):
            if isinstance(ln, VectorLane):
                cid = f"{r['backend']}/{r['dataset']}"
                if r.get("clients"):
                    cid = client_runner.with_clients(cid, r["clients"])
            else:
                cid = core.row_key(r)
            part = "client-count rows" if core.is_client_cell(cid) else "one-after-another rows"
            out[part].append((key(ln.name, cid), r))
    return out


def write_queue(work, queue, cfg, solo_only, lanes, part=None):
    probs = sq.check_queue(queue)
    os.makedirs(work, exist_ok=True)
    path = queue_path(work, part)
    with open(path, "w") as fh:
        json.dump(
            dict(queue, config=cfg.as_dict(), solo_only=solo_only, problems=probs, lanes=[ln.name for ln in lanes]),
            fh,
            indent=1,
        )
    return path, probs


def default_pass_id(lanes):
    """The identity of a mixed pass: its (lane, run name) pairs. A restart of the same pass has the same id; a per-lane pass has none."""
    pairs = sorted((ln.name, str(ln.run_name)) for ln in lanes)  # the pairing of lane and run name, in no lane order
    return "mixed-" + json.dumps(pairs, separators=(",", ":"))


def excluded_path(work):
    return os.path.join(work, "excluded_cells.json")


def require_fresh_calibration(lanes, work):
    """Check all lanes before any calibration starts. A run name does not isolate saved peaks."""
    paths = [excluded_path(work)]
    for lane in lanes:
        cells = lane.sched["cells"] if isinstance(lane, VectorLane) else lane.schedule["needed"]
        if not cells:
            raise sq.QueueError(f"fresh calibration found an empty schedule for {lane.name}")
        root = lane.ctx["work"]
        paths.append(os.path.join(root, "rows.jsonl"))
        if isinstance(lane, VectorLane):
            peaks = lane.peaks_path
            rows = os.path.join(root, "rows_CALIBRATION.jsonl")
            paths.extend(
                (
                    rows,
                    lane.vm.changes.path_for(rows),
                    os.path.join(root, "queue_CALIBRATION.jsonl"),
                    os.path.join(root, "queue_CALIBRATION_FALLBACK.jsonl"),
                    os.path.join(root, "oppoints.json"),
                    lane.log_path,
                    lane.vm.changes.path_for(lane.rows_path),
                )
            )
        else:
            peaks = os.path.join(root, "peaks.json")
            sources = lane.schedule.get("peak_source", {})
            for cell in lane.schedule["needed"]:
                if sources.get(cell) != "cap":
                    raise sq.QueueError(
                        f"fresh calibration needs a cap for {key(lane.name, cell)}, found {sources.get(cell)!r}"
                    )
            if lane.schedule.get("unmeasured") is not True:
                raise sq.QueueError(
                    f"fresh calibration needs an unmeasured schedule for {lane.name}. Rebuild it in a clean work directory"
                )
            # calibration_todo takes the intersection. A new comparison must cover the whole runnable roster.
            requested = set(lane.cbid)
            planned = set(cells)
            if requested != planned:
                details = []
                if requested - planned:
                    details.append(f"missing from schedule: {min(requested - planned)}")
                if planned - requested:
                    details.append(f"no longer runnable: {min(planned - requested)}")
                raise sq.QueueError(
                    f"fresh calibration roster mismatch for {lane.name} ({', '.join(details)}). "
                    "Rebuild the lane plan with the same arguments"
                )
        paths.extend((peaks, os.path.join(os.path.dirname(os.path.abspath(peaks)), sq.MARKS_FILE)))
    for path in paths:
        try:
            os.lstat(path)
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise sq.QueueError(f"cannot check calibration state at {path}: {exc}") from exc
        raise sq.QueueError(f"fresh calibration found {path}. Use new work directories or resume without --fresh")


def read_excluded(work):
    """The '<lane>|<cell>' keys that `calibrate --allow-missing` left out of the pass, kept next to the queue; empty when there are none."""
    path = excluded_path(work)
    return set(json.load(open(path, encoding="utf-8"))) if os.path.exists(path) else set()


def lane_exclusions(lane, keys):
    """The cells of `lane` named in the '<lane>|<cell>' `keys`."""
    return {split_key(k)[1] for k in keys if split_key(k)[0] == lane.name}


def calibrate_together(lanes, cfg, log=print, exclude=None, part=None):
    """The calibration of every lane in ONE queue over the one memory budget, the largest limits first (#878): a lane no longer calibrates alone while the others wait. Step 1 runs every cell that
    needs a peak at its first limit (the lane's smaller one, else its cap); step 2 runs again, at the cap, the cells that reached the first limit or failed at it. Each run's peak is written as the run ends
    (the lane's hooks), so an interrupted calibration keeps what it measured. Returns {lane: peaks}."""
    exclude = exclude or {}
    for ln in lanes:  # every queued cell of every lane, before the first run of any
        out = set(exclude.get(ln.name, ()))
        clients = [
            c
            for c in getattr(ln, "schedule", {}).get("needed", {})
            if c in ln.cbid
            and in_part(c, part)
            and core.is_client_cell(c)
            and c.removesuffix(core.AA_SUFFIX) not in out
        ]
        if clients:
            ln.refuse_client_cells(clients)
    plans = {
        ln.name: {c: p for c, p in ln.calibration_plan(cfg, exclude.get(ln.name, ())).items() if in_part(c, part)}
        for ln in lanes
    }  # a part's cells run on that part's workers, the ones they are timed on
    by_name = {ln.name: ln for ln in lanes}
    # an excluded cell whose cap fits the budget is calibrated again: it is planned, so it is checked too
    for ln in lanes:
        retried = [c for c in plans[ln.name] if core.is_client_cell(c)]
        if retried:
            ln.refuse_client_cells(retried)
    refuse_mixed_parts([key(n, c) for n, p in plans.items() for c in p], cfg, part)
    if not any(plans.values()):
        log("calibration: every cell has a peak, nothing to calibrate")
        return {ln.name: ln.read_peaks() for ln in lanes}

    def run_step(step, caps_of):
        caps = {key(lane, c): cap for lane, cs in caps_of.items() for c, cap in cs.items()}
        if not caps:
            return
        weights = {key(lane, c): plans[lane][c]["weight"] for lane, cs in caps_of.items() for c in cs}
        jobs = sorted(
            caps, key=lambda k: (-caps[k], k)
        )  # the largest first: the big runs start while the budget is empty
        q = {"needed": {k: 1 for k in jobs}, "jobs": [], "n_workers": cfg.n, "seed": 0}
        for i, k in enumerate(jobs):
            q["jobs"].append({"job": f"c{step}{i:04d}", "cell": k, "rep": 1, "block": 1})
        hooks = {lane: by_name[lane].calibration_hooks(cfg, caps_of[lane], log) for lane in caps_of}
        log(
            f"calibration step {step} (never data): {len(jobs)} runs of {len(caps_of)} lanes, limits {sorted({int(v) for v in caps.values()}, reverse=True)} MiB, one queue"
        )

        def start(job, cpus, need):
            lane, cid = split_key(job["cell"])
            by_name[lane].setup()  # the lanes share the harness globals: the one that runs now puts its own in place
            return hooks[lane][0](dict(job, cell=cid), cpus, need)

        def finish(job, proc, rec):
            lane, cid = split_key(job["cell"])
            by_name[lane].setup()
            return hooks[lane][1](dict(job, cell=cid), proc, rec)

        sq.run_queue(
            cfg,
            q,
            caps,
            start,
            finish,
            clock=driver.time.time,
            sleep=driver.time.sleep,
            poll_s=driver.QUEUE_POLL_S,
            log=log,
            weights=weights,
            throttle_read=sq.sysfs_throttle_ms,
            throttle_voids=False,  # a calibration run measures a memory peak: heat is recorded, never a reason
        )

    step1 = {lane: {c: (p["first"] or p["full"]) for c, p in plan.items()} for lane, plan in plans.items() if plan}
    for lane, plan in plans.items():
        for c, p in plan.items():
            if sq.need_mb(cfg, p["first"] or p["full"]) > cfg.budget_mb:
                raise sq.QueueError(
                    f"{key(lane, c)}: the calibration limit needs more than the budget {cfg.budget_mb} MiB"
                )
    run_step(1, step1)
    step2 = {}
    for lane, plan in plans.items():
        small = {c: p["first"] for c, p in plan.items() if p["first"]}
        again = set(by_name[lane].calibration_over(small)) if small else set()
        # a cell that ran at its smaller first limit and still has no peak, whatever the reason (reached it, failed, was cut), runs at its cap
        got = by_name[lane].read_peaks()
        again |= {c for c in small if c not in got}
        if again:
            step2[lane] = {c: plan[c]["full"] for c in sorted(again)}
    for lane, cs in step2.items():
        for c, cap in cs.items():
            if sq.need_mb(cfg, cap) > cfg.budget_mb:
                raise sq.QueueError(
                    f"{key(lane, c)}: the cap of {cap} MiB needs more than the budget {cfg.budget_mb} MiB"
                )
    if step2:
        log(f"calibration: {sum(len(v) for v in step2.values())} cells run again at their cap")
    run_step(2, step2)
    return {ln.name: ln.read_peaks() for ln in lanes}


def calibrate_all(lanes, cfg, log=print, allow_missing=(), work=None, part=None):
    """The calibration block of `mixed_pass` alone: each lane's cells without a learned peak run once, their peaks are written, no timed run starts.
    Returns {lane: peaks}. `parallel` afterwards finds every peak and calibrates nothing. A cell the pass needs that still has no peak (a failed
    calibration run) is a QueueError listing them, since `parallel` would calibrate it and queue it, a queue other than the one `plan` showed; the
    peaks that were written stay, so a rerun calibrates only the missing cells. `allow_missing` ('<lane>|<cell>' keys, e.g. cells the driver
    reported broken) may stay out; with `work` they are written to `excluded_cells.json` there (together with the ones an earlier call kept, as far as
    they still have no peak), and `plan` and `parallel` leave them out of the queue."""
    check_stores(lanes)
    check_env(lanes)
    allowed = set(allow_missing) | (read_excluded(work) if work else set())
    out = calibrate_together(lanes, cfg, log, {ln.name: lane_exclusions(ln, allowed) for ln in lanes}, part)
    missing = [key(ln.name, c) for ln in lanes for c in ln.missing_peaks(out[ln.name]) if in_part(c, part)]
    excluded = sorted(k for k in missing if k in allowed)
    if work:  # the other part's excluded cells stay excluded
        excluded = sorted({*excluded, *(k for k in read_excluded(work) if not in_part(split_key(k)[1], part))})
    missing = [k for k in missing if k not in allowed]
    if missing:
        raise sq.QueueError(
            f"calibration is incomplete: {len(missing)} cells have no peak: {missing}; the saved peaks stay, run `calibrate` again "
            "(or name a broken cell with --allow-missing)"
        )
    if work:
        os.makedirs(work, exist_ok=True)
        with open(excluded_path(work), "w", encoding="utf-8") as fh:
            json.dump(excluded, fh, indent=1)
    return out


def mixed_pass(lanes, cfg, work, seed=None, log=print, pass_id=None, part=None):
    """Calibrate each lane's capped cells (as `driver.parallel_pass` does), build the one queue, write `queue_mixed.json` and run it. Returns
    `shared_queue.run_queue`'s result, whose cells are `<lane>|<cell>` keys."""
    pass_id = pass_id or default_pass_id(lanes)
    check_env(lanes)
    row_provenance.require_known(
        "start the pass",
        smoke=any(ln.ctx.get("no_cgroup") or getattr(getattr(ln, "a", None), "no_cgroup", False) for ln in lanes),
    )
    check_stores(lanes)
    excluded = read_excluded(work)
    learned = calibrate_together(lanes, cfg, log, {ln.name: lane_exclusions(ln, excluded) for ln in lanes}, part)
    queue, solo_only = merge(lanes, cfg, learned, seed, exclude=excluded, part=part)
    queue["pass_id"] = pass_id
    path, probs = write_queue(work, queue, cfg, solo_only, lanes, part)
    if part:  # a lane with no cell in this part has no run, no resume and no static row here
        lanes = [ln for ln in lanes if any(split_key(k)[0] == ln.name for k in queue["needed"])]
    for line in summary(queue, solo_only):
        log(line)
    log(f"queue sha256 {core.sha256_file(path)[:16]}")
    if probs:
        raise SystemExit("QUEUE_PROBLEMS: " + "; ".join(probs[:5]))
    by_name = {ln.name: ln for ln in lanes}
    hooks, have, have_figures, have_bad, settled = {}, {}, {}, {}, {}
    for ln in lanes:
        ln.setup()
        row_provenance.refuse_mix(ln.resume_rows(pass_id), "resume the pass", current=row_provenance.harness_commit())
        if ln.ctx.get("static"):
            driver.write_static_rows(
                ln.ctx
            )  # the cells the lane does not run get their row from the pass itself (#878)
        hooks[ln.name] = ln.hooks(cfg, pass_id, learned[ln.name], log)
        queued = [split_key(k)[1] for k in queue["needed"] if split_key(k)[0] == ln.name]
        for c, n in ln.have(queued, pass_id).items():
            have[key(ln.name, c)] = n
        for c, v in ln.have_figures(queued, pass_id).items():
            have_figures[key(ln.name, c)] = v
        for c, v in ln.have_settled(queued, pass_id).items():
            settled[key(ln.name, c)] = v
        for c, v in ln.have_bad(queued, pass_id).items():
            have_bad[key(ln.name, c)] = v
        if part == "clients":  # the part `one` has run: a database that failed a test there is not tried with clients
            skipped = failed_without_clients(ln, queued, pass_id)
            ln.record_not_run(skipped, pass_id)
            for c, (outcome, plain) in skipped.items():
                settled[key(ln.name, c)] = outcome
                log(f"queue: {key(ln.name, c)} is not run: {plain} ended as {outcome}")

    def start(job, cpus, need):
        lane, cid = split_key(job["cell"])
        by_name[lane].setup()
        return hooks[lane][0](dict(job, cell=cid), cpus, need)

    def finish(job, proc, rec):
        lane, cid = split_key(job["cell"])
        by_name[lane].setup()
        reason = hooks[lane][1](dict(job, cell=cid), proc, rec)
        if rec.get("twin"):  # the lane names the A/A twin of a wrong cell by its own id; the queue knows `lane|cell`
            rec["twin"] = key(lane, rec["twin"])
        return reason

    res = sq.run_queue(
        cfg,
        queue,
        queue["peaks_mb"],
        start,
        finish,
        clock=driver.time.time,
        sleep=driver.time.sleep,
        poll_s=driver.QUEUE_POLL_S,
        log=log,
        have=have,
        have_bad=have_bad,
        have_figures=have_figures,
        settled=settled,
        throttle_read=sq.sysfs_throttle_ms,
        carry_up=True,  # a test that failed with fewer clients is not run with more
    )
    for ln in lanes:
        ln.setup()
        ln.record_not_run(
            {
                split_key(c)[1]: (outcome, split_key(source)[1])
                for c, (outcome, source) in res.get("carried", {}).items()
                if split_key(c)[0] == ln.name
            },
            pass_id,
        )
    log(
        f"queue done: {sum(res['valid'].values())} valid runs, cells short {res['short']}, broken {sorted(res.get('broken', {}))}, "
        f"stopped {sorted(res.get('stopped', {}))}, never started {len(res['dropped'])}, top-up runs {len(res.get('topups', []))}"
    )
    with open(result_path(work, pass_id, part), "w") as fh:
        json.dump({k: res.get(k) for k in ("valid", "short", "broken", "stopped", "dropped", "topups")}, fh, indent=1)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["calibrate", "plan", "balance", "parallel", "analyze", "deps"])
    ap.add_argument(
        "--work",
        help="the folder of the merged queue (queue_mixed.json, queue_mixed_result-<pass>.json); plan and parallel",
    )
    ap.add_argument("--pass-id", help="the identity of the pass in its rows (default: its lanes and run names)")
    ap.add_argument(
        "--fresh", action="store_true", help="calibrate only: refuse earlier peaks, rows, exclusions and solo estimates"
    )
    ap.add_argument(
        "--lane",
        action="append",
        help="NAME=PATH-TO-LANE-CLI and the lane's own arguments (see the top)",
    )
    ap.add_argument(
        "--budget-gb", type=float, help="the memory budget of the host in GiB, one for all lanes (no default)"
    )
    ap.add_argument(
        "--margin-mb", type=int, help="MiB added to the solo peak of a cell for its memory need (no default)"
    )
    ap.add_argument(
        "--allow-missing",
        action="append",
        default=[],
        help="calibrate: a '<lane>|<cell>' that may stay without a peak (a cell the driver reported broken); kept in <work>/excluded_cells.json and left out of plan and parallel; repeatable",
    )
    ap.add_argument("--seed", type=int, help="the seed of the permutation (default: the lanes' schedule seed)")
    ap.add_argument(
        "--part",
        choices=PARTS,
        help="calibrate, plan, balance and parallel: only the cells without a client count or only the cells that name one, 1 included (two physical cores of quota each in both parts, shared by the server and all clients, worker_sets.py); default: every cell, on one-core workers, which refuses cells with a client count",
    )
    a = ap.parse_args(argv)
    if a.fresh and a.cmd != "calibrate":
        ap.error("--fresh applies only to calibrate")
    if a.cmd == "deps":  # before any lane is loaded: loading needs the packages
        try:
            specs = union_deps({s.partition("=")[0]: wrapper_deps(s.partition("=")[2].split(" ")[0]) for s in a.lane})
        except sq.QueueError as e:
            raise SystemExit(f"MIXED_ENV: {e}")
        print("\n".join(x for s in specs for x in ("--with", s)))
        return 0
    if a.cmd != "analyze" and not a.work:
        raise SystemExit("--work is required")
    if a.cmd == "balance":  # reads the built queue only: no lane is loaded
        path = queue_path(a.work, a.part)
        if not os.path.exists(path):
            raise SystemExit(f"no {path}: run `plan` first")
        queue = json.load(open(path, encoding="utf-8"))
        print("\n".join(balance_report(queue)))
        return 1 if placeholder_walls(queue) else 0
    if not a.lane:
        raise SystemExit("--lane is required")
    try:
        if a.cmd == "analyze":
            lanes = [load_lane(s) for s in a.lane]
            pid = a.pass_id or default_pass_id(lanes)
            table_analyze.PASS_ID = pid
            for ln in lanes:
                ln.setup()
                if isinstance(ln, VectorLane):
                    ln.mixed_work, ln.pass_id = a.work, pid
                if ln.analyze is None:
                    raise sq.QueueError(f"lane {ln.name}: give its arguments starting with `parallel`")
                ln.analyze()
            print("\n".join(over_share_report(rows_by_part(lanes, pid))))
            return 0
        cores = {
            "one": worker_sets.MIXED_ONE_CLIENT_CORES,
            "clients": worker_sets.CLIENT_COUNT_CORES,
            None: worker_sets.STANDALONE_CORES,
        }[a.part]
        cfg = worker_sets.queue_config(a.budget_gb, a.margin_mb, cores)
        lanes = [load_lane(s) for s in a.lane]
        if a.cmd == "calibrate":
            if a.fresh:
                require_fresh_calibration(lanes, a.work)
            peaks = calibrate_all(lanes, cfg, allow_missing=a.allow_missing, work=a.work, part=a.part)
            print(f"calibrated: {', '.join(f'{n} {len(p)} peaks' for n, p in sorted(peaks.items()))}")
            return 0
        if a.cmd == "parallel":
            mixed_pass(lanes, cfg, a.work, a.seed, pass_id=a.pass_id, part=a.part)
            return 0
        check_stores(lanes)
        learned = {ln.name: ln.read_peaks() for ln in lanes}
        queue, solo_only = merge(lanes, cfg, learned, a.seed, exclude=read_excluded(a.work), part=a.part)
    except sq.QueueError as e:
        raise SystemExit(f"QUEUE_CONFIG: {e}")
    path, probs = write_queue(a.work, queue, cfg, solo_only, lanes, a.part)
    print("\n".join(summary(queue, solo_only)))
    print(f"wrote {path}, sha256 {core.sha256_file(path)[:16]}, {len(probs)} problems")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
