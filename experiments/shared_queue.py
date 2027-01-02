"""The shared queue of the parallel pass (humemai/mmdbbench#378): one list of runs, N equal workers, one memory budget.

Replaces the two fixed slots and the pairing of neighbours. Every lane driver calls this module and keeps no pairing of its own. Stdlib only, no host
access: the driver passes in the function that starts a run, so the whole of it runs under test with fake runs that only sleep.

The rules (issue #378, design decided with the owner on 2026-12-06):

* Workers: slots, not cpus. Every run is placed on the same cpus (all usable cores of one kind) and gets the same share of them as a CPU quota; no run
  has cores of its own (2026-12-24). The number of slots, the share, and the placement follow from the job's cores (`worker_sets.py`).
* Memory: one budget for the host. A run starts only when its need (the measured solo peak of its cell plus a margin) fits the free part of the
  budget given what runs now. If the next run in the queue does not fit, the first later run that does is taken. Each run also gets a cgroup limit
  of its need up to the registered cell cap (`cgroup_prefix`), so one under-declared cell cannot take its neighbours' memory (that run is invalid and is repeated).
* Order: a seeded balanced shuffle. `build_queue` draws many seeded shuffles and keeps the one with the lowest neighbour-balance score. Two runs of
  one cell never run at once: the queue builder minimises the predicted conflicts and the runner never starts a cell that is already running.
* Runs: three valid repetitions per cell and independently per A/A copy. A spare is a possible replacement for an invalid
  attempt. A completed cell never starts again as filler. Keep all valid variability. Historical schedules can explicitly carry
  the spread rule from #689. Their recorded targets still govern replay and analysis.
* Top-up (owner decision 2026-12-08, the pass is not capped at the 6 queued): when the queue is used up and a cell still lacks valid runs, the runner
  appends a block: one run per short cell, and nothing else (no filler runs; humemai/mmdbbench#378, #587). The block is ordered by the same seeded shuffle
  and `neighbour_score` (seed from the base seed and the block number). Blocks repeat until every cell is complete. Workers may idle in such a block;
  that is recorded, never a validity rule.
* Memory (#878): the memory limit of a timed run is 1.2 times one calibration peak, a guess. The first run of a cell that ends for memory below the cell's full cap (`queue["full_mb"]`)
  is invalid with a reason that starts `MEMORY_END_PREFIX`; it is not one of the cell's own invalid runs, and the cell's memory need rises to the full cap for every later run of it.
  An end at the full cap is the cell's outcome `out of memory`: the driver records it as a finished run without a figure, so it is not repeated.
* Stops: a cell whose runs are invalid for its own reason `MAX_OWN_INVALID` (3) times (a crash, settings that differ, out of memory; not a reason that starts
  with "foreign", which is the host's) is broken: no more runs of it, reported under `broken` with the reasons, and the pass goes on for the others. The pass also stops, with the cells reported short and the reason under `stopped`, when `MAX_STALL` blocks in a row
  give no new valid run of a short cell (#589).
* Record: per run, the runs that overlapped it and for how long, and the share of the run during which all workers were busy (`busy_fraction`).
* Validity: a run is invalid only for a cause outside the harness, and `finish` decides which (a calibration run is never invalid for foreign load either, #794): a crash or error, a wrong result, out of memory, or foreign
  load (a process or container that is not part of the pass), or throttling over the registered bound (`THROTTLE_MAX_SHARE`, 3 percent of the run's wall
  time, humemai/mmdbbench#596). The throttled time of a run is the delta of the host's package throttle counter between its start and its end; runs overlap,
  so the share is an upper bound for each of them. A throttled run is invalid for a cause outside the cell (it never breaks a cell) and is topped up. A calibration run
  (`throttle_voids=False`) only records its throttle time and share (`throttle_ms`, `throttle_share`) and is never invalid for it: it measures a memory peak, which does not
  depend on the clock speed, and voiding it under steady heat wasted hours and could stall cells (`MAX_STALL`). How busy the workers were is never a validity
  rule, because the harness itself decides it: the old rule "all workers busy for 90 percent of the run" voided 443 document runs, since a top-up
  block with few runs cannot keep the host busy. The neighbours and the load are recorded and reported.
"""

import glob
import json
import math
import os
import random
import re
import signal
import subprocess
import time

import hostjob


NEEDED = 3  # valid runs per cell (humemai/mmdbbench#1081)
NEEDED_SPREAD = None  # fixed count unless replaying the earlier rule (#689)
SPREAD_LIMIT = 0.05  # largest over smallest figure of those runs, minus 1
SPARE_SHARE = 0.2  # spare runs queued per cell: ceil(needed * SPARE_SHARE), at least 1 (3 needed gives 4 queued)
TRIES = 300  # seeded shuffles drawn by `build_queue`
CONFLICT_WEIGHT = 1_000_000
MAX_OWN_INVALID = 3  # invalid runs of one cell before the cell is broken
MAX_STALL = 3  # top-up blocks in a row without a new valid run of a short cell before the pass stops
THROTTLE_MAX_SHARE = 0.03  # a run whose host was throttled for more than this share of its wall time is invalid (PREREGs, amendments of 2026-12-12; #596)
THROTTLE_PREFIX = "throttled"  # its reason starts so: the host's heat, not the cell's, so it never breaks a cell either
SETTLING_OUTCOMES = (
    "over cap",
    "did not finish",
    "out of memory",
    "over the limit",
    "not finished",
    "wrong",
)  # a finished run with one of these outcomes SETTLES its cell (#878): the cell is over its limit, out of memory at its full cap, never finishes, or answered wrong (the database's own fault, never noise), so no further run of it is started, in the timed pass, in a restart, in every lane
MARKS_FILE = "peaks_censored.json"  # beside a lane's peaks.json: {cell: outcome} of the peaks that come from a censored calibration run


def censored_peak(outcome, peak_mib, at_cap, cap_mib):
    """The peak that a calibration run which ENDED with a censored outcome (`SETTLING_OUTCOMES`) saves, one rule for every lane (#794): it is a finished
    calibration, never a missing one. It is the memory the run used; out of memory at the lane cap, or no reading at the cap, is the cap `cap_mib`. None: no
    reading below the cap, so the cell is calibrated again at the cap."""
    if outcome != "out of memory" and peak_mib is not None:
        return peak_mib
    return float(cap_mib) if at_cap else None


def write_marks(folder, marks):
    """Merge `marks` {cell: censored outcome, or None for a cell whose run answered} into `MARKS_FILE` of `folder`, atomically. No file when nothing is censored."""
    path = os.path.join(folder, MARKS_FILE)
    had = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            had = json.load(f)
    now = {c: o for c, o in dict(had, **marks).items() if o}
    if now != had:
        with open(path + ".new", "w", encoding="utf-8") as f:
            json.dump(now, f, indent=1, sort_keys=True)
        os.replace(path + ".new", path)


OVER_CAP_PREFIX = "over memory cap"  # a reason that starts so (a first calibration run that hit its smaller cap, #676) ends the cell in this block at once: the driver runs it again at the lane cap
FOREIGN_MAX_CORES = 0.5  # the one threshold of foreign load for every lane (#878): a run is invalid when the mean busy load outside the pass's own cpus, over its timed part, is above this many cores. 0.5 is the figure the table-driver lanes registered (PREREG-pass-1.md section 10); the vector lane had 1.0, measured over the whole run with setup and load in it, and now reads the timed part like the others
MEMORY_END_PREFIX = "ended for memory below the full cap"  # a reason that starts so (a timed run that hit its learned limit, which was a guess from one calibration run, #878): the cell is queued again at its full cap, for every engine alike, and the run counts toward nothing
FOREIGN_PREFIX = "foreign"  # a reason that starts so (foreign CPU, foreign container, foreign load) is the host's, not the cell's: it never breaks a cell


DRIVER_BUDGET = "driver budget"
HOST_REASONS = (FOREIGN_PREFIX, THROTTLE_PREFIX, DRIVER_BUDGET)


class QueueError(Exception):
    """A config or a queue that the driver must refuse to start with."""


# ---------------------------------------------------------------- config


def parse_cpus(spec):
    """'0-5,8,10-11' to a sorted list of cpu numbers."""
    out = set()
    for part in str(spec).replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        lo, sep, hi = part.partition("-")
        try:
            a, b = int(lo), int(hi if sep else lo)
        except ValueError:
            raise QueueError(f"bad cpu list {spec!r}") from None
        if b < a:
            raise QueueError(f"bad cpu range {part!r}")
        out |= set(range(a, b + 1))
    return sorted(out)


def format_cpus(cpus):
    cpus = sorted(cpus)
    parts, i = [], 0
    while i < len(cpus):
        j = i
        while j + 1 < len(cpus) and cpus[j + 1] == cpus[j] + 1:
            j += 1
        parts.append(str(cpus[i]) if i == j else f"{cpus[i]}-{cpus[j]}")
        i = j + 1
    return ",".join(parts)


class QueueConfig:
    """slots: how many runs go at once (a worker is a slot, not a set of cpus); share: the cpus of the quota of each run; placement: the cpu list every run
    is placed on, the same for all of them; budget_mb: the memory budget of the host; margin_mb: added to a cell's solo peak."""

    def __init__(self, slots, share, placement, budget_mb, margin_mb):
        if not slots or slots < 1:
            raise QueueError("the queue driver needs the workers (worker_sets.py)")
        cpus = parse_cpus(placement)
        if not cpus or not share or share < 1:
            raise QueueError("a worker has no cpus")
        if slots * share > len(cpus):
            raise QueueError(
                f"{slots} workers of {share} cpus each need {slots * share} cpus, the placement {placement} has {len(cpus)}"
            )
        if budget_mb is None or budget_mb <= 0:
            raise QueueError("the queue driver needs a memory budget (MiB) greater than 0; there is no default")
        if margin_mb is None or margin_mb < 0:
            raise QueueError("the queue driver needs a memory margin (MiB), 0 or more; there is no default")
        self.slots, self.share, self.placement = int(slots), int(share), format_cpus(cpus)
        self.budget_mb = int(budget_mb)
        self.margin_mb = int(margin_mb)

    @property
    def n(self):
        return self.slots

    def as_dict(self):
        return {
            "slots": self.slots,
            "share": self.share,
            "placement": self.placement,
            "budget_mb": self.budget_mb,
            "margin_mb": self.margin_mb,
        }


_CLIENTS = re.compile(r"\.\d+clients(?=@|~|$)")  # the client count in a cell's key, in front of its class and of `~aa`


_CONTROL = re.compile(r"[~@]aa$")  # an A/A copy: `~aa` in the table lanes, `@aa` in the vector lane


def client_group(cell, cells):
    """The cells of `cells` that are `cell`'s test (same database, same test) at any client count, its A/A copies and itself included; [] for a cell
    whose key names no client count. One test has the same total CPU and memory at every client count (docs/decisions.md, #1065)."""

    def test(c):
        return _CLIENTS.sub("", _CONTROL.sub("", c))

    if not _CLIENTS.search(cell):
        return []
    return [c for c in cells if _CLIENTS.search(c) and test(c) == test(cell)]


def without_clients(cell):
    """The test without a client count of the client cell `cell`, or of its A/A copy; None when `cell` names no client count. Not every test has one."""
    return _CLIENTS.sub("", _CONTROL.sub("", cell)) if _CLIENTS.search(cell) else None


def is_copy(cell):
    """True for the id of an A/A copy."""
    return bool(_CONTROL.search(cell))


def _count(cell):
    return int(_CLIENTS.search(cell)[0][1 : -len("clients")])


def calibration_cell(cell, cells, exclude=()):
    """The cell whose calibration run stands for `cell`: the one of its test in `cells` with the most clients, one left out of the pass (`exclude`) and the A/A
    copies not among them; `cell` itself when it names no client count."""
    group = [c for c in client_group(cell, cells) if not is_copy(c) and c not in exclude]
    return max(group, key=_count) if group else cell


def borrow_calibration(values, cells):
    """`values` {cell: calibration figure}, and for each client cell of `cells` without one the figure of the same test with the most clients above its own count
    that has one: only that one is calibrated (`calibration_cell`). A cell never takes the figure of a smaller count."""
    have = {}  # test -> {count: figure}, read in one pass: this runs after every calibration run
    for c, v in values.items():
        if without_clients(c) is not None and not is_copy(c):
            have.setdefault(without_clients(c), {})[_count(c)] = v
    out = dict(values)
    for c in cells:
        test = without_clients(c)
        if c in out or test is None:
            continue
        more = {n: v for n, v in have.get(test, {}).items() if n > _count(c)}
        if more:
            out[c] = more[max(more)]
    return out


def fewer_clients(cell, cells):
    """The cells of `cells` that are `cell`'s test with fewer clients, their A/A copies included, the fewest first; [] when `cell` names no client count."""
    return sorted((c for c in client_group(cell, cells) if _count(c) < _count(cell)), key=lambda c: (_count(c), c))


def share_max(values, exclude=()):
    """{cell: figure} with every client count of one test at the largest figure among them. A count left out of the pass (`exclude`, which takes its A/A
    copy with it) lends none."""
    left_out = set(exclude)
    eligible = [c for c in values if c not in left_out and _CONTROL.sub("", c) not in left_out]
    return {c: max((values[o] for o in client_group(c, eligible)), default=values[c]) for c in values}


def need_mb(cfg, peak_mb):
    return int(math.ceil(peak_mb)) + cfg.margin_mb


def cell_limit_mb(need, full_mb):
    """The host reserves the margin even when the cell cannot spend it (#1154)."""
    return int(need if full_mb is None else min(need, full_mb))


def charge_mb(cfg, peak_mb, weight=1):
    """What a run takes from the budget: its need once per memory-limited consumer (`weight`: 2 for a served cell in a calibration block, whose client scope and
    server container can each reach the cap, #678), never above the budget: a run charged the whole budget runs alone."""
    return min(need_mb(cfg, peak_mb) * weight, cfg.budget_mb)


def split_by_peak(cells, peaks_mb, cfg):
    """(queued, solo_only): a cell without a measured peak, or one whose need exceeds the whole budget, stays solo and is never queued."""
    queued, solo_only = [], {}
    for c in cells:
        p = peaks_mb.get(c)
        if p is None:
            solo_only[c] = "no measured solo peak"
        elif need_mb(cfg, p) > cfg.budget_mb:
            solo_only[c] = f"need {need_mb(cfg, p)} MiB is above the budget {cfg.budget_mb} MiB"
        else:
            queued.append(c)
    return queued, solo_only


STOP = {"requested": False}


def install_stop_handler():
    """SIGTERM (a stop of the host job) sets STOP, so `cgroup_prefix` starts no new cell and the queue ends its running cells; returns the previous handler.
    Only in the main thread; elsewhere a no-op."""
    try:
        return signal.signal(signal.SIGTERM, lambda signum, frame: STOP.update(requested=True))
    except ValueError:
        return None


def cgroup_prefix(limit_mb, name, cores=None):
    """The command prefix that puts a run in its own cgroup scope with a hard memory limit (user scope, no swap) and, given the cell's `cores`, a CPU
    quota of that many cpus (`CPUQuota`) over a period of 10 ms (`CPUQuotaPeriodSec`): the quota is the signal engines read to size their pools (DuckDB,
    the JVM and Go runtimes read the cgroup quota; an affinity mask alone is invisible to some, FAIRNESS F6, mmdbbench#754)."""
    quota = (
        ["-p", f"CPUQuota={cores * 100}%", "-p", f"CPUQuotaPeriodSec={hostjob.CPU_PERIOD_US // 1000}ms"]
        if cores
        else []
    )
    if STOP["requested"]:
        raise SystemExit(128 + signal.SIGTERM)  # the driver was told to stop: no new cell starts
    return [
        "systemd-run",
        "--user",
        "--scope",
        "--quiet",
        "--collect",
        f"--unit={name}",
        "-p",
        f"MemoryMax={int(limit_mb)}M",
        "-p",
        "MemorySwapMax=0",
        *quota,
        *hostjob.scope_job_properties(),  # under a host job the scope ends with the job's unit (a stop of the job must not leave cells running)
    ]


# ---------------------------------------------------------------- the queue


def spread_of(figures):
    """Largest over smallest figure, minus 1; None when there are fewer than 2 figures or one is missing or not positive."""
    if len(figures) < 2 or any(f is None or not f > 0 for f in figures):
        return None
    return max(figures) / min(figures) - 1.0


SPREAD_TOLERANCE = 1e-9  # a spread of exactly the limit (1.05 over 1.0) is not over it, whatever the round-off


def runs_used(rows, figure_of, holder=None):
    """The runs a cell's figure is read from: its first `rows` (valid runs, in the order they finished) up to `runs_owed` of them, so exactly the first `needed` when
    their figures spread by at most the limit and the first `needed_spread` otherwise; a valid run beyond that stays in the raw rows and is not in the figure (#731).
    `figure_of(row)` is the lane's run figure, the one the queue's spread rule read (`rec["figure"]`); `holder` is the saved schedule or queue (None: the rule of a run before #689)."""
    return rows[: runs_owed([figure_of(r) for r in rows], holder)]


def spread_over(figures, limit):
    """True when the figures spread by more than `limit` (largest over smallest, minus 1)."""
    s = spread_of(figures)
    return s is not None and s > limit + SPREAD_TOLERANCE


def rule_of_holder(holder):
    """(needed, needed_spread, spread_limit) saved in a schedule or queue, never the current defaults. A holder with `needed_spread` is the rule of #689 (base `needed` 3 when it names none); one without it is the rule of a run before (5 runs for every cell, no spread rule)."""
    holder = holder or {}
    n = holder.get("needed")
    n = next(iter(n.values()), None) if isinstance(n, dict) else n
    n = n or (NEEDED if "needed_spread" in holder else 5)
    return n, holder.get("needed_spread", n), holder.get("spread_limit", SPREAD_LIMIT)


def runs_owed(figures, holder=None):
    """The valid runs a cell owes, read from the figures of the runs it has and the rule saved in `holder` (a schedule or queue): `needed_spread` once its first `needed` runs spread by more than the limit, else `needed`. No holder is the rule of a run before #689 (5)."""
    needed, needed_spread, spread_limit = rule_of_holder(holder)
    return (
        needed_spread
        if needed_spread > needed and len(figures) >= needed and spread_over(figures[:needed], spread_limit)
        else needed
    )


def aa_min_runs(holder):
    """Valid runs a copy needs for an A/A verdict: 4 as before #689, or 3 when the cells need 3 or fewer: never below 3, so one identical run cannot pass."""
    return max(3, min(4, rule_of_holder(holder)[0]))


def add_needed_args(parser):
    """New plans use a fixed count. Only saved schedules can carry the historical spread rule."""
    parser.add_argument(
        "--needed", type=int, default=NEEDED, help="plan: valid runs every cell needs (default %(default)s)"
    )


def needed_kwargs(a):
    """Fixed run count for a new plan."""
    needed = getattr(a, "needed", NEEDED)
    if needed < 1:
        raise SystemExit(f"--needed must be at least 1, got {needed}")
    return {"needed": needed}


def rule_of(needed, needed_spread, spread_limit):
    """The schedule keys of the rule: empty when a spread cell would get no more runs than any other (fixed count)."""
    return (
        {"needed_spread": needed_spread, "spread_limit": spread_limit}
        if needed_spread is not None and needed_spread > needed
        else {}
    )


def spares_for(needed):
    return max(1, int(math.ceil(needed * SPARE_SHARE)))


def _simulate(order, durations, n_workers):
    """List scheduling of the order on n_workers with the expected durations: returns [(start, end)] indexed like `order`."""
    free = [0.0] * n_workers
    out = []
    for job in order:
        w = min(range(n_workers), key=lambda i: (free[i], i))
        s = free[w]
        e = s + durations.get(job[0], 1.0)
        free[w] = e
        out.append((s, e))
    return out


def overlap_events(order, n_workers, durations=None):
    """(cell_i, cell_j, overlap) of every pair of runs of an order of (cell, rep) jobs whose predicted times overlap (the simulation of `neighbour_score`)."""
    durations = durations or {}
    iv = _simulate(order, durations, n_workers)
    idx = sorted(range(len(order)), key=lambda i: iv[i][0])
    for a, i in enumerate(idx):
        si, ei = iv[i]
        for j in idx[a + 1 :]:
            sj, ej = iv[j]
            if sj >= ei:
                break
            ov = min(ei, ej) - max(si, sj)
            if ov > 0:
                yield order[i][0], order[j][0], ov


def neighbour_score(order, n_workers, durations=None, classes=None, modalities=None):
    """(conflicts, imbalance, score) of an order of (cell, rep) jobs from the predicted overlaps.

    conflicts: pairs of runs of one cell predicted to overlap in time. imbalance: the sum over unordered cell pairs of the squared predicted overlap
    time, plus, when `classes` ({cell: class}) is given, the sum over (cell, neighbour class) of the squared overlap. With the total overlap fixed,
    the sum of squares is smallest when every cell meets every other cell (and class) about equally often and no neighbour repeats. `modalities`
    ({cell: modality}, a mixed pass over several lanes) adds one more term of the same kind: the sum over (cell, neighbour modality) of the squared
    overlap, so every engine of a modality meets the other modalities for about the same time."""
    pair, per_class, per_mod, conflicts = {}, {}, {}, 0
    for ci, cj, ov in overlap_events(order, n_workers, durations):
        if ci == cj:
            conflicts += 1
            continue
        key = (ci, cj) if ci < cj else (cj, ci)
        pair[key] = pair.get(key, 0.0) + ov
        if classes:
            per_class[(ci, classes.get(cj))] = per_class.get((ci, classes.get(cj)), 0.0) + ov
            per_class[(cj, classes.get(ci))] = per_class.get((cj, classes.get(ci)), 0.0) + ov
        if modalities:
            per_mod[(ci, modalities.get(cj))] = per_mod.get((ci, modalities.get(cj)), 0.0) + ov
            per_mod[(cj, modalities.get(ci))] = per_mod.get((cj, modalities.get(ci)), 0.0) + ov
    imbalance = (
        sum(v * v for v in pair.values())
        + sum(v * v for v in per_class.values())
        + sum(v * v for v in per_mod.values())
    )
    return conflicts, imbalance, conflicts * CONFLICT_WEIGHT + imbalance


def _shuffle_apart(jobs, rng, k, prev=()):
    """A seeded shuffle of (cell, rep) jobs in which no cell repeats within k consecutive positions where that can be avoided: each step draws among the
    cells not in the last k-1 positions, weighted by the square of the runs they still have (so the last runs are not all one cell)."""
    left = {}
    for c, r in jobs:
        left.setdefault(c, []).append(r)
    for rs in left.values():
        rng.shuffle(rs)
    out, recent = [], list(prev)[-(k - 1) :] if k > 1 else []
    while left:
        elig = [c for c in sorted(left) if c not in recent] or sorted(left)
        c = rng.choices(elig, weights=[len(left[x]) ** 2 for x in elig])[0]
        out.append((c, left[c].pop()))
        if not left[c]:
            del left[c]
        recent = (recent + [c])[-(k - 1) :] if k > 1 else []
    return out


def build_queue(
    cells,
    n_workers,
    needed=NEEDED,
    seed=20261207,
    tries=TRIES,
    durations=None,
    classes=None,
    spares=None,
    modalities=None,
    needed_spread=None,
    spread_limit=SPREAD_LIMIT,
):
    """The queue: `needed` runs of every cell in a first block, the spares in a second block at the end, each block shuffled by a seed. Of `tries`
    seeded variants the one with the lowest `neighbour_score` is taken. `needed` is an int or {cell: int}. `modalities` ({cell: modality}) is the one
    random permutation of a mixed pass over several lanes: the score then balances the modalities too, and the queue records the map for the top-up blocks.
    `needed_spread` (int or None): the valid runs of a cell whose first `needed` valid runs spread by more than `spread_limit`; it is recorded in the queue and
    `run_queue` adds the runs in top-up blocks. Returns a JSON-able dict."""
    cells = sorted(cells)
    if n_workers < 1:
        raise QueueError("n_workers must be at least 1")
    at_once = min(
        n_workers, len(cells)
    )  # no cell runs twice at once (`run_queue`): with fewer cells than workers, workers stay idle
    need = {c: (needed[c] if isinstance(needed, dict) else needed) for c in cells}
    spare = {
        c: (spares[c] if isinstance(spares, dict) else spares) if spares is not None else spares_for(need[c])
        for c in cells
    }
    best = None
    for variant in range(tries):
        rng = random.Random(f"{seed}/{variant}")
        block1 = [(c, r) for c in cells for r in range(1, need[c] + 1)]
        block2 = [(c, need[c] + r) for c in cells for r in range(1, spare[c] + 1)]
        block1 = _shuffle_apart(block1, rng, at_once)
        order = block1 + _shuffle_apart(block2, rng, at_once, [c for c, _ in block1])
        conflicts, imbalance, score = neighbour_score(order, at_once, durations, classes, modalities)
        if best is None or score < best[0]:
            best = (score, variant, order, conflicts, imbalance)
        if score == 0:
            break
    score, variant, order, conflicts, imbalance = best
    out = {
        "seed": seed,
        "variant": variant,
        "tries": tries,
        "n_workers": n_workers,
        "needed": need,
        "score": score,
        "conflicts": conflicts,
        "imbalance": imbalance,
        "jobs": [
            {"job": f"q{i:04d}", "cell": c, "rep": r, "block": 1 if r <= need[c] else 2}
            for i, (c, r) in enumerate(order)
        ],
    }
    if modalities:
        out["modalities"] = {c: modalities[c] for c in cells}
    if needed_spread:
        out["needed_spread"], out["spread_limit"] = needed_spread, spread_limit
    return out


def check_queue(q):
    """Problems of a queue (empty list = fine): the runs of every cell, the spares in the second block, no run of one cell twice in a row of n_workers."""
    problems = []
    per = {}
    for j in q["jobs"]:
        per.setdefault(j["cell"], []).append(j)
    for c, need in q["needed"].items():
        reps = sorted(j["rep"] for j in per.get(c, []))
        if reps[:need] != list(range(1, need + 1)):
            problems.append(f"{c}: reps {reps}")
        if any(j["block"] != (1 if j["rep"] <= need else 2) for j in per.get(c, [])):
            problems.append(f"{c}: a spare is not in block 2")
    blocks = [j["block"] for j in q["jobs"]]
    if blocks != sorted(blocks):
        problems.append("block 2 does not follow block 1")
    k = min(q["n_workers"], len(q["needed"]))
    jobs = q["jobs"]
    for i in range(len(jobs)):
        window = [j["cell"] for j in jobs[i : i + k]]
        if len(window) != len(set(window)):
            problems.append(f"position {i}: a cell twice among {k} consecutive runs")
            break
    return problems


# ---------------------------------------------------------------- overlaps


def _end(o):
    """The end of a run; one that is still running ends after everything judged now."""
    return float("inf") if o.get("t1") is None else o["t1"]


def overlaps_of(rec, others, t_from=None, t_to=None):
    """[{job, cell, seconds}] for every other run that overlapped `rec` (dicts with t0, t1, job, cell) within [t_from, t_to] (default: the whole run)."""
    a = rec["t0"] if t_from is None else t_from
    b = rec["t1"] if t_to is None else t_to
    out = []
    for o in others:
        if o is rec:
            continue
        s, e = max(a, o["t0"]), min(b, _end(o))
        if e > s:
            out.append({"job": o["job"], "cell": o["cell"], "seconds": round(e - s, 3)})
    return out


def busy_fraction(rec, others, n_workers, t_from=None, t_to=None):
    """Share of `rec`'s time (t0 to t1, or the window t_from to t_to, for example the timed section of the run) during which n_workers runs were
    running, itself included."""
    a = rec["t0"] if t_from is None else t_from
    b = rec["t1"] if t_to is None else t_to
    if b <= a:
        return 0.0
    ev = []
    for o in others:
        if o is rec:
            continue
        s, e = max(a, o["t0"]), min(b, _end(o))
        if e > s:
            ev += [(s, 1), (e, -1)]
    ev.sort()
    cur, last, full = 1, a, 0.0
    for t, d in ev:
        if cur >= n_workers:
            full += t - last
        cur += d
        last = t
    if cur >= n_workers:
        full += b - last
    return full / (b - a)


# ---------------------------------------------------------------- the runner


def sysfs_throttle_ms(root="/sys/devices/system/cpu"):
    """The host's package throttle counter in ms (the largest `package_throttle_total_time_ms` of any cpu), or None where the kernel has none."""
    vals = []
    for f in glob.glob(os.path.join(root, "cpu[0-9]*", "thermal_throttle", "package_throttle_total_time_ms")):
        try:
            with open(f) as fh:
                vals.append(int(fh.read()))
        except (OSError, ValueError):
            pass
    return max(vals) if vals else None


def throttle_reason(throttle_ms, wall_s, bound=THROTTLE_MAX_SHARE):
    """The invalid reason for a run throttled over the bound, else None. `throttle_ms` None (no counter) never voids."""
    if throttle_ms is None or wall_s <= 0:
        return None
    share = throttle_ms / (wall_s * 1000.0)
    if share > bound:
        return f"{THROTTLE_PREFIX} {share:.1%} of the run (bound {bound:.0%})"
    return None


def run_queue(
    cfg,
    queue,
    peaks_mb,
    start,
    finish,
    clock=time.time,
    sleep=time.sleep,
    poll_s=0.05,
    log=print,
    have=None,
    throttle_read=None,
    weights=None,
    have_figures=None,
    throttle_voids=True,
    full_mb=None,
    settled=None,
    have_bad=None,
    carry_up=False,
):
    """Run the queue. With `carry_up` (the timed pass), a client cell starts only when its test has ended at every smaller client count, and a smaller count that
    is settled (`SETTLING_OUTCOMES`, the database's own failure) settles it too, without a run (`carried` in the result). `settled` {cell: outcome}: the cells a finished run already settled (a restart): none of their jobs starts (#878). `have_bad` {cell: [reasons]}: the runs of a restart that were invalid for the cell's own reason; they count toward `MAX_OWN_INVALID`, so a restart does not give a broken cell three more runs (#878). `full_mb` {cell: MiB} (default: `queue["full_mb"]`) is the full cap of a cell: a run that `finish` ends with a reason starting `MEMORY_END_PREFIX` raises that cell's entry in `peaks_mb` (the caller's dict, changed in place, so the hooks that read it see it too) to this figure, and the queue starts the cell's later runs with it. The rule of the queue (`needed_spread`, `spread_limit`): when a cell's first `needed` valid runs are in and their figures (`rec["figure"]`, set by `finish` for a valid run, greater than 0; `have_figures` {cell: [figures in run order]} for the runs of a restart) spread by more than the limit, the cell needs `needed_spread` valid runs; the added runs are top-up runs. A queue without the keys needs `needed` for every cell. `weights` {cell: n} (default 1): a cell with n memory-limited consumers is charged n times its need against the budget (`charge_mb`). `start(job, cpus, need_mb) -> proc` starts a run placed on `cpus`, the shared placement (`job["worker"]` is its slot; proc has `.poll()`, None while running, and `.kill()`);
    `finish(job, proc, rec) -> reason or None` reads the run's row after it ended, where rec holds t0, t1, worker, cpus, need_mb, overlaps,
    busy_fraction and `window(a, b)`, which gives (overlaps, busy_fraction) within a window such as the timed section of the run. `finish` returns the
    final reason (None = valid); how busy the workers were is recorded, never a reason. `throttle_read() -> ms or None` (e.g. `sysfs_throttle_ms`) is the
    host's throttle counter: it is read at the start and the end of every run, `rec["throttle_ms"]` is the delta, and a run over `THROTTLE_MAX_SHARE` of
    its wall time (`rec["throttle_reason"]`, set at completion, before `finish` runs, so a driver can persist the final decision) that `finish` found valid becomes invalid with a reason starting `throttled`. None (the default) records nothing and voids nothing. `throttle_voids=False` (a calibration block, which only measures memory peaks) records `throttle_ms` and `rec["throttle_share"]` but leaves `rec["throttle_reason"]` None, so the run is never invalid for heat.
    Returns {"records", "valid", "short", "dropped", "broken", "stopped", "topups"}: the log of every run, the valid runs per cell, the cells below
    `needed`, the runs never started, {cell: [reasons]} of the cells broken by `MAX_OWN_INVALID` runs invalid for their own reason, {cell: reason} of
    the cells the pass gave up on (`MAX_STALL` blocks without progress), the jobs of the top-up blocks (see the top), and {cell: (outcome, cell it is from)}
    of the cells that `carry_up` settled."""
    needed = dict(queue["needed"])  # a cell's target: raised to `needed_spread` by the spread rule
    spread_to, spread_limit = queue.get("needed_spread"), queue.get("spread_limit", SPREAD_LIMIT)
    figures = {c: list((have_figures or {}).get(c, [])) for c in needed}
    weights = weights or {}
    full_mb = queue.get("full_mb") or {} if full_mb is None else full_mb
    for j in queue["jobs"]:
        if need_mb(cfg, peaks_mb[j["cell"]]) > cfg.budget_mb:
            raise QueueError(
                f"{j['cell']}: need {need_mb(cfg, peaks_mb[j['cell']])} MiB is above the budget {cfg.budget_mb} MiB; it stays solo"
            )
    valid = {
        c: (have or {}).get(c, 0) for c in needed
    }  # `have`: finished runs of a cell already on disk (a restart of the pass)
    pending, skipped = (
        [],
        {},
    )  # a restart never repeats a finished run: the first `have[c]` jobs of a cell (so a complete cell too) are not started (#878)
    for j in queue["jobs"]:
        if skipped.get(j["cell"], 0) < valid.get(j["cell"], 0):
            skipped[j["cell"]] = skipped.get(j["cell"], 0) + 1
        else:
            pending.append(j)
    running = {}  # worker index -> (job, proc, rec)
    records = []
    own_bad = {
        c: list(v) for c, v in (have_bad or {}).items() if c in needed
    }  # cell -> reasons of its runs invalid for their own reason
    broken = {c: list(v) for c, v in own_bad.items() if len(v) >= MAX_OWN_INVALID}
    stopped = {}
    settled = dict(
        settled or {}
    )  # cell -> outcome: a cell settled by a finished run (`SETTLING_OUTCOMES`) starts nothing more
    pending[:] = [j for j in pending if j["cell"] not in settled]
    topups = []
    seed = queue.get("seed", 0)
    next_rep = {}
    for j in queue["jobs"]:
        next_rep[j["cell"]] = max(next_rep.get(j["cell"], 0), j["rep"])
    state = {"blocks": 0, "stall": 0, "valid_at_block": None, "evaluated": None}

    def check_spread(c):
        n = needed[c]
        if spread_to and spread_to > n and len(figures[c]) >= n and valid[c] >= n:
            if spread_over(figures[c][:n], spread_limit):
                needed[c] = spread_to
                log(
                    f"queue: {c} spread {spread_of(figures[c][:n]):.1%} over its first {n} valid runs, it needs {spread_to}"
                )

    carried = {}  # cell -> (outcome, the cell with fewer clients that ended so)
    below = {c: fewer_clients(c, needed) for c in needed} if carry_up else {}

    def carry():
        for c, lower in sorted(below.items(), key=lambda kv: len(kv[1])):  # the fewest clients first
            # only once every smaller count and its copy are done: a wrong answer of either wins, as in the verdict
            if c in settled or valid[c] >= needed[c] or blocked(c):
                continue
            ended = [o for o in lower if o in settled]
            wrong = [o for o in ended if settled[o] == "wrong"]
            # an A/A copy ends its cell only with a wrong answer
            source = next((o for o in wrong or ended if wrong or not is_copy(o)), None)
            if source is None:
                continue
            outcome = settled[source]
            source = carried.get(source, (None, source))[1]  # the cell that ran
            settled[c] = outcome
            carried[c] = (outcome, source)
            log(f"queue: {c} is not run: {source} ended as {outcome}")

    def blocked(c):
        """True while the test of `c` still has runs to do with fewer clients."""
        return any(active(o) and valid[o] < needed[o] for o in below.get(c, ()))

    for c in needed:
        check_spread(c)
    if have:  # a restart: a cell that already has its runs starts nothing more, not even a spare job (#878)
        pending[:] = [j for j in pending if valid[j["cell"]] < needed[j["cell"]]]

    def active(c):
        return c not in broken and c not in stopped and c not in settled

    def used():
        return sum(r["charge_mb"] for _, _, r in running.values())

    def complete():
        return all(valid[c] >= n for c, n in needed.items() if active(c))

    def expected(c):
        ok = [
            r["t1"] - r["t0"] for r in records if r["cell"] == c and r["t1"] is not None and not r.get("invalid_reason")
        ]
        if not ok:
            ok = [r["t1"] - r["t0"] for r in records if r["t1"] is not None]
        if not ok:
            return 1.0
        ok.sort()
        return max(ok[len(ok) // 2], 1e-6)

    def topup():
        """Append one block: one run per short cell. Returns nothing; the jobs go to `pending`."""
        run_cells = [j["cell"] for j, _, _ in running.values()]
        waiting = run_cells + [j["cell"] for j in pending]  # only cells that wait for fewer clients are pending here
        short_cells = sorted(c for c in needed if active(c) and valid[c] + waiting.count(c) < needed[c])
        inflight_open = sorted({c for c in run_cells if active(c) and valid[c] < needed[c]})
        protected = set(short_cells) | set(inflight_open)
        if not protected:
            return
        total_valid = sum(min(valid[c], n) for c, n in needed.items())
        # a block counts as a stall only after every run of it has ended (#595): the jobs of a block leave `pending` when they start, so an empty `pending` says nothing about whether they finished
        last = 2 + state["blocks"]
        block_open = any(j["block"] == last for j, _, _ in running.values()) or any(
            j["block"] == last and not blocked(j["cell"]) for j in pending
        )
        if block_open:
            return  # the newest block still has runs: evaluate it, then append, once it has ended (else completions that alternate could keep a block open forever and the stop never runs)
        if short_cells and state["valid_at_block"] is not None and state["evaluated"] != state["blocks"]:
            state["evaluated"] = state["blocks"]
            state["stall"] = state["stall"] + 1 if total_valid == state["valid_at_block"] else 0
        if state["stall"] >= MAX_STALL:
            gave_up = sorted(
                c for c in protected if c not in run_cells
            )  # a cell with a run in flight is never stopped under that run
            for c in gave_up:
                stopped[c] = f"{MAX_STALL} top-up blocks in a row gave no new valid run"
            if gave_up:
                log(f"queue: stop {gave_up}, {MAX_STALL} top-up blocks in a row gave no new valid run")
            state["stall"], state["valid_at_block"] = (
                0,
                total_valid,
            )  # the cells still in flight get their own MAX_STALL blocks
            return
        k = state["blocks"] + 1

        def new_job(c):
            next_rep[c] = next_rep.get(c, 0) + 1
            return (c, next_rep[c])

        jobs = [new_job(c) for c in short_cells]
        if not jobs:
            return
        state["blocks"] = k
        best = None
        for variant in range(TRIES):
            vr = random.Random(f"{seed}/topup{k}/{variant}")
            order = _shuffle_apart(jobs, vr, cfg.n)
            sc = neighbour_score(order, cfg.n, {c: expected(c) for c, _ in jobs}, modalities=queue.get("modalities"))[2]
            if best is None or sc < best[0]:
                best = (sc, order)
        for i, (c, r) in enumerate(best[1]):
            job = {"job": f"t{k}-{i:03d}", "cell": c, "rep": r, "block": 2 + k}
            pending.append(job)
            topups.append(job)
        state["valid_at_block"] = total_valid
        log(f"queue: top-up block {k}: {len(jobs)} run(s) of {short_cells}")

    def prune():
        for j in [j for j in pending if not active(j["cell"]) or valid[j["cell"]] >= needed[j["cell"]]]:
            pending.remove(j)
            dropped_extra.append(j["job"])

    def admit():
        free_w = [w for w in range(cfg.n) if w not in running]
        running_cells = {j["cell"] for j, _, _ in running.values()}
        for w in free_w:
            pick = None
            for j in pending:
                if j["cell"] in running_cells or blocked(j["cell"]):
                    continue
                if charge_mb(cfg, peaks_mb[j["cell"]], weights.get(j["cell"], 1)) + used() > cfg.budget_mb:
                    continue
                pick = j
                break
            if pick is None:
                return
            pending.remove(pick)
            need = need_mb(cfg, peaks_mb[pick["cell"]])
            rec = {
                "job": pick["job"],
                "cell": pick["cell"],
                "rep": pick["rep"],
                "block": pick["block"],
                "worker": w,
                "cpus": cfg.placement,
                "need_mb": need,
                "charge_mb": charge_mb(cfg, peaks_mb[pick["cell"]], weights.get(pick["cell"], 1)),
                "t0": clock(),
                "t1": None,
                "extra": valid[pick["cell"]] >= needed[pick["cell"]],
            }
            rec["throttle_at_start"] = throttle_read() if throttle_read else None
            proc = start(dict(pick, worker=w), cfg.placement, need)  # `worker` is the slot: the run's identity
            running[w] = (pick, proc, rec)
            running_cells.add(pick["cell"])
            records.append(rec)

    dropped_extra = []
    finished = []
    previous_handler = install_stop_handler()
    try:
        carry()  # what a restart found settled
        while True:
            if STOP["requested"]:
                raise SystemExit(128 + signal.SIGTERM)  # the host job is being stopped: no new run
            t = clock()
            for w in [w for w, (_, p, _) in running.items() if p.poll() is not None]:
                finished.append(running.pop(w))
                r = finished[-1][2]
                r["t1"] = t
                # the end counter is read at completion, before any `finish` callback reads rows, writes logs or removes containers, so the delta and the wall time have the same boundaries
                t_end = throttle_read() if throttle_read else None
                t_beg = r.pop("throttle_at_start", None)
                r["throttle_ms"] = None if t_end is None or t_beg is None else max(0, t_end - t_beg)
                wall = r["t1"] - r["t0"]
                r["throttle_share"] = (
                    None if r["throttle_ms"] is None or wall <= 0 else r["throttle_ms"] / (wall * 1000.0)
                )
                r["throttle_reason"] = throttle_reason(r["throttle_ms"], wall) if throttle_voids else None
            for job, proc, rec in finished:
                rec["overlaps"] = overlaps_of(rec, records)
                rec["busy_fraction"] = busy_fraction(rec, records, cfg.n)
                rec["window"] = lambda a, b, rec=rec: (
                    overlaps_of(rec, records, a, b),
                    busy_fraction(rec, records, cfg.n, a, b),
                )
                reason = finish(job, proc, rec)
                del rec["window"]
                if reason is None:
                    reason = rec[
                        "throttle_reason"
                    ]  # a backstop: the drivers' `finish` read `rec["throttle_reason"]` themselves, before they persisted the row
                rec["valid"] = reason is None
                if reason:
                    rec["invalid_reason"] = reason
                    bad = own_bad.setdefault(rec["cell"], [])
                    full = full_mb.get(rec["cell"])
                    if str(reason).startswith(MEMORY_END_PREFIX):
                        if full is not None and peaks_mb[rec["cell"]] < full and need_mb(cfg, full) <= cfg.budget_mb:
                            for other in client_group(rec["cell"], peaks_mb):  # every client count keeps one limit
                                peaks_mb[other] = max(peaks_mb[other], min(full, full_mb.get(other, full)))
                            peaks_mb[rec["cell"]] = (
                                full  # back in the queue at the full cap, not one of its own invalid runs
                            )
                            rec["raised_to_mb"] = full
                            log(
                                f"queue: {rec['cell']} ended for memory at {rec['need_mb']} MiB, it runs again at its full cap of {full} MiB"
                            )
                        else:
                            bad.append(reason)  # no higher cap to go to: the end counts as the cell's own
                    elif not str(reason).startswith(HOST_REASONS):
                        bad.append(reason)
                    if (len(bad) >= MAX_OWN_INVALID or str(reason).startswith(OVER_CAP_PREFIX)) and rec[
                        "cell"
                    ] not in broken:
                        broken[rec["cell"]] = list(bad)
                        log(f"queue: {rec['cell']} is broken, {len(bad)} runs invalid for their own reason: {bad}")
                else:
                    valid[rec["cell"]] += 1
                    figures[rec["cell"]].append(rec.get("figure"))
                    check_spread(rec["cell"])
                    if rec.get("settled") and rec["cell"] not in settled:
                        settled[rec["cell"]] = rec[
                            "settled"
                        ]  # `finish` names the outcome of a run that settles its cell (`SETTLING_OUTCOMES`)
                        if rec.get("twin") in needed:  # the A/A copy and its cell are one cell to a wrong answer
                            settled.setdefault(rec["twin"], rec["settled"])
                        log(
                            f"queue: {rec['cell']} is settled by its first run: {rec['settled']}, no further run is started"
                        )
                log(
                    f"queue {rec['job']} {rec['cell']} rep {rec['rep']} worker {rec['worker']}: {'valid' if rec['valid'] else 'INVALID ' + reason}"
                )
            finished = []
            carry()
            prune()
            if not complete() and all(blocked(j["cell"]) for j in pending):
                topup()
            if not complete():
                admit()
            if not running:
                break  # complete, or nothing left that could start (the queue is used up)
            sleep(poll_s)
    except SystemExit as e:
        if e.code == 128 + signal.SIGTERM:
            # stopped (also from `cgroup_prefix` in the middle of an admit): end the running ones; under a host job their scopes also end with the job's unit
            for _, proc, _ in running.values():
                proc.kill()
            log(f"queue: stop requested, {len(running)} run(s) ended, {len(pending)} never started")
        raise
    finally:
        if previous_handler is not None:
            signal.signal(signal.SIGTERM, previous_handler)
    dropped = [j["job"] for j in pending] + dropped_extra
    short = {
        c: n - valid[c] for c, n in needed.items() if valid[c] < n and c not in settled
    }  # a settled cell is not short
    return {
        "records": records,
        "valid": valid,
        "short": short,
        "dropped": dropped,
        "broken": broken,
        "stopped": stopped,
        "settled": settled,
        "carried": carried,
        "topups": topups,
        "needed": needed,
    }


def popen_start(argv_for, share, cwd=None, env=None, cgroup=False):
    """A `start` for `run_queue` that runs `argv_for(job, cpus, need_mb)` under taskset on the shared placement `cpus`, with `share` cpus of quota (the
    child reads it from `MMDB_CELL_CORES`; a cgroup scope when `cgroup`), as a child process."""

    def start(job, cpus, need):
        argv = ["taskset", "-c", cpus] + argv_for(job, cpus, need)
        if cgroup:
            argv = cgroup_prefix(need, "mmdbq-" + job["job"], share) + argv
        child = dict(os.environ if env is None else env, **{hostjob.CELL_CORES_ENV: str(share)})
        return subprocess.Popen(argv, cwd=cwd, env=child, start_new_session=True)

    return start
