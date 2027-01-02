"""The mixed-load figure per cell and the A/A control of the parallel whole-host study (PREREG-vector-lane.md sections 6 and 12). There is no solo reference."""

import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # experiments/: shared_queue.py
import memory_peak  # noqa: E402
import shared_queue as sq  # noqa: E402

METRICS = ("p50_ms", "qps", "load_s")
K_BOUND = 3.2
FLOOR = 0.03
UNDECIDABLE = 0.10


def _betacf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h


def _betai(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_cdf(t, df):
    p = 0.5 * _betai(df / 2.0, 0.5, df / (df + t * t))
    return 1.0 - p if t > 0 else p


def t_ppf(p, df):
    """Quantile of Student's t, by bisection on the CDF (p in (0.5, 1))."""
    lo, hi = 0.0, 1.0
    while t_cdf(hi, df) < p:
        hi *= 2.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def welch_ci(a, b, conf):
    """Welch interval of mean(a) - mean(b): (difference, low, high)."""
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    d = ma - mb
    va = statistics.variance(a) / len(a) if len(a) > 1 else 0.0
    vb = statistics.variance(b) / len(b) if len(b) > 1 else 0.0
    se2 = va + vb
    if se2 == 0.0:
        return d, d, d
    den = (va**2 / (len(a) - 1) if len(a) > 1 else 0.0) + (vb**2 / (len(b) - 1) if len(b) > 1 else 0.0)
    df = se2**2 / den if den > 0 else 1.0
    half = t_ppf(0.5 + conf / 2.0, df) * math.sqrt(se2)
    return d, d - half, d + half


SPEED_METRICS = ("p50_ms", "qps")
RECALL_FLOOR = 0.95  # a run whose measured recall is under this gives no speed, whatever breadth it ran at (#881)


def speed_rejected(row):
    return row.get("outcome") in ("not reached", "wrong") or (
        row.get("recall10") is not None and row["recall10"] < RECALL_FLOOR
    )


def metric_value(row, name):
    if name in SPEED_METRICS and speed_rejected(row):
        return None  # a speed at a recall under 0.95 is not a speed: the run is kept, its load time is not enough for a figure
    if name == "load_s":
        if row.get("store_phase") == "measure":
            return None  # a store-mode row carries the build's times for the record; they were not measured in a timed claim (#866)
        return (row.get("ingest_s") or 0.0) + (row.get("index_s") or 0.0)
    return row.get(name)


def log_value(row, name):
    v = metric_value(row, name)
    if v is None or v <= 0:
        return None
    return -math.log(v) if name == "qps" else math.log(v)


def decision_metrics(row):
    """The figure of a timed client cell is its throughput: its latency takes no part in the spread rule or the A/A control (#1065)."""
    return ("qps",) if row.get("clients") else METRICS


def run_index(row):
    """Mean over the decision metrics of the log of the value, sign turned for the throughput. None if a metric is missing."""
    vals = [log_value(row, m) for m in decision_metrics(row)]
    return None if any(v is None for v in vals) else statistics.fmean(vals)


def run_figure(row):
    """The figure of one valid run for the spread rule: the run index the analysis reads, as a ratio. None when a metric is missing, or the run has no figure (it is censored, #878)."""
    if run_outcome(row, None) in CENSORED:
        return None
    ix = run_index(row)
    return None if ix is None else math.exp(ix)


def sd(xs):
    return statistics.stdev(xs) if len(xs) > 1 else 0.0


def bound(own_sd, family_median_sd):
    return max(FLOOR, math.exp(K_BOUND * max(own_sd, family_median_sd)) - 1.0)


def _inside(lo, hi, b):
    return lo >= math.log(1.0 / (1.0 + b)) and hi <= math.log(1.0 + b)


def _outside(lo, hi, b):
    return lo > math.log(1.0 + b) or hi < math.log(1.0 / (1.0 + b))


# the unranked figures a row may hold, carried into the verdict as they are: owned peak memory, CPU seconds of the timed parts, disk of a built vector
# store (#901), the cold latency, the first run of each query after the restart (#799), and the build time and memory of ArcadeDB's Graph Analytical View
# (#1346, the graph lanes)
RESOURCES = ("mem_owned_mib", "cpu_window_s", "disk_bytes", "cold_ms", "gav_build_s", "gav_memory_bytes")


def over_runs(values):
    """{median, min, max, n} of the values the counted runs have (a None is no value); None when none has one. The one helper of every lane (#254)."""
    v = [x for x in values if isinstance(x, (int, float))]  # None and `not recorded` are no value
    return {"median": statistics.median(v), "min": min(v), "max": max(v), "n": len(v)} if v else None


def resource_figures(rows, speedless=None):
    """{name: over_runs} of the resources the counted runs hold. A run for which `speedless` is true gives no cold latency,
    which is a speed like the warm one."""
    found = {name: over_runs(r.get(name) for r in rows) for name in RESOURCES}
    if speedless:
        found["cold_ms"] = over_runs(r.get("cold_ms") for r in rows if not speedless(r))
    return {name: x for name, x in found.items() if x}


def load_memory_figures(rows):
    """{"load": over_runs of the peak of the whole load, stage: over_runs of its peak} of the counted runs that loaded a store: a run on a copy of a built
    store (`store_phase` measure) loaded none. None is a stage that ran and that no run could read."""
    loaded = [r for r in rows if r.get("store_phase") != "measure"]
    peaks = [{"load": r.get("load_mem_owned_mib"), **memory_peak.stage_peaks(r)} for r in loaded]
    names = dict.fromkeys(name for p in peaks for name in p)
    return {name: over_runs(p.get(name) for p in peaks) for name in names}


def spread_flag(figures, holder=None):
    """True when the cell's first `needed` run figures spread past the limit: the rule that asks for 5 runs (`sq.runs_owed`)."""
    needed, _, limit = sq.rule_of_holder(holder)
    return sq.spread_over(figures[:needed], limit)


def cell_figure(rows, index=None, metrics=METRICS, log_of=None, value_of=None):
    """The mixed-load figure of one cell from its valid runs (the first `needed` in queue order): for each decision metric the geometric mean, and
    for the run index the mean and the standard deviation (a spread of the log, about the relative spread). There is no solo reference: the figure is
    what the cell did beside its neighbours, and the neighbours are in `queue.jsonl`. `index`, `metrics` and `log_of` default to the vector lane's
    (`run_index`, `METRICS`, `log_value`); another lane passes its own index of a row and its metric names (the other lanes keep their metrics in
    `row["metrics"]`)."""
    client_tail = metrics is METRICS and bool(rows) and bool(rows[0].get("clients"))
    if client_tail:
        metrics = decision_metrics(rows[0])
    index = index or run_index
    log_of = log_of or log_value
    value_of = value_of or metric_value
    idx = [x for x in (index(r) for r in rows) if x is not None]
    out = {"n": len(idx), "index_mean": statistics.fmean(idx) if idx else None, "index_sd": sd(idx) if idx else None}
    for m in metrics:
        v = [x for x in (log_of(r, m) for r in rows) if x is not None]
        if v:
            g = math.exp(statistics.fmean(v))
            out[m] = {"geomean": 1.0 / g if m == "qps" else g, "sd_log": sd(v)}
            x = over_runs(value_of(r, m) for r in rows if log_of(r, m) is not None)
            out[m].update({k: x[k] for k in ("median", "min", "max")})
    if client_tail:  # shown beside the throughput, and deciding nothing
        timed = [r for r in rows if not speed_rejected(r)]
        tail = {k: over_runs(r.get(k) for r in timed) for k in ("p50_ms", "p95_ms", "ops")}
        if all(r.get("p99_ms") is not None for r in timed):  # only when every counted run had the operations for one
            tail["p99_ms"] = over_runs(r["p99_ms"] for r in timed)
        if any(tail.values()):
            out["tail"] = {k: x for k, x in tail.items() if x}
    return out


def aa_control(rows_a, rows_b, min_runs=4, index=None):
    """The A/A control of PREREG section 12: two copies of one cell run in the same permutation. The figure is the ratio of the mean run index of copy A to
    copy B (1 means no difference) with Welch intervals; the bound is that of section 6 with the pooled standard deviation of the two copies, and the verdict
    is PASS when the 90 percent interval lies inside the bound, FAIL when the 95 percent interval lies wholly outside it, NOT-DECIDABLE when the bound is
    above 10 percent, UNDECIDED otherwise (also with fewer than `min_runs` valid runs in a copy). `index` is the run index of a row (default: the vector lane's)."""
    index = index or run_index
    a = [x for x in (index(r) for r in rows_a) if x is not None]
    b = [x for x in (index(r) for r in rows_b) if x is not None]
    out = {"n_a": len(a), "n_b": len(b)}
    if len(a) < min_runs or len(b) < min_runs:
        out["verdict"] = "UNDECIDED"
        out["reason"] = f"fewer than {min_runs} valid runs in a copy"
        return out
    pooled = math.sqrt((sd(a) ** 2 + sd(b) ** 2) / 2.0)
    bd = bound(pooled, 0.0)
    d95, d90 = welch_ci(a, b, 0.95), welch_ci(a, b, 0.90)
    out.update(
        {
            "ratio": math.exp(d95[0]),
            "ci95": [math.exp(d95[1]), math.exp(d95[2])],
            "ci90": [math.exp(d90[1]), math.exp(d90[2])],
            "bound": bd,
            "pooled_sd": pooled,
        }
    )
    if bd > UNDECIDABLE:
        out["verdict"] = "NOT-DECIDABLE"
    elif _outside(d95[1], d95[2], bd):
        out["verdict"] = "FAIL"
    elif _inside(d90[1], d90[2], bd):
        out["verdict"] = "PASS"
    else:
        out["verdict"] = "UNDECIDED"
    return out


CENSORED = (
    sq.SETTLING_OUTCOMES
)  # a finished run with no figure (#878): the cell shows this outcome, whatever its other runs say


# `changing_top10` (changes.py, #907): its own entry of the verdict, from the second rows of the runs the cell's figure is read from. It starts no run and no figure of
# the cell reads it.
CHANGE_KINDS = ("add", "replace", "delete", "search")
CHANGE_SPEEDS = tuple(f"{kind}_{p}_ms" for kind in CHANGE_KINDS for p in ("p50", "p99"))
CHANGE_FACTS = ("recall10", "recall10_first_fifth", "recall10_last_fifth", "ops_run", "deleted_rows_returned")
CHANGE_COUNTED = ("reached", "not reached", "wrong", "over cap")


def _median(rows, name):
    values = [r[name] for r in rows if r.get(name) is not None]
    return statistics.median(values) if values else None


def _change_index(row):
    """The figure of one run for the spread: the geometric mean of the medians of the four kinds, or None when one is missing."""
    p50 = [row.get(m) for m in CHANGE_SPEEDS if m.endswith("p50_ms")]
    return statistics.geometric_mean(p50) if all(v is not None and v > 0 for v in p50) else None


def changes_figure(rows, holder=None):
    """`rows`: the changes rows of the cell's counted runs, one per run. A row counts when it is `reached`, `not reached`, `wrong` or `over cap`; every figure is the
    median over the counted rows. The latencies are there only when the outcome is `reached`: median recall@10 at least 0.95, nothing wrong, nothing over its limit."""
    counted = [r for r in rows if r.get("outcome") in CHANGE_COUNTED]
    outcomes = {}
    for r in rows:
        outcomes[r.get("outcome")] = outcomes.get(r.get("outcome"), 0) + 1
    out = {"workload": "changing_top10", "n": len(counted), "outcomes": outcomes}
    out.update({name: _median(counted, name) for name in CHANGE_FACTS})
    seen = {r["outcome"] for r in counted}
    if not counted:
        out["outcome"] = "error" if outcomes.get("error") else "not run"
    elif "wrong" in seen:
        out["outcome"] = "wrong"
    elif "over cap" in seen:
        out["outcome"] = "over cap"  # as for a cell: a run over its limit is the outcome, with no speed (#878)
    else:
        rec = out["recall10"]
        out["outcome"] = "reached" if rec is not None and rec >= RECALL_FLOOR else "not reached"
    if out["outcome"] == "reached":
        # every counted run, also one just under the floor: leaving it out would move the median
        out.update({name: _median(counted, name) for name in CHANGE_SPEEDS})
        # the operations each percentile is of, the fewest of any counted run: the page prints no p99 of fewer than 1,000
        out.update(
            {f"{kind}_ops": min(r.get(f"{kind}_ops") or 0 for r in counted) for kind in CHANGE_KINDS},
        )
        figures = [_change_index(r) for r in counted]
        out["spread"] = sq.spread_of(figures)
        out["spread_over_limit"] = sq.spread_over(figures, sq.rule_of_holder(holder)[2])
    ranged = ("recall10", *CHANGE_SPEEDS) if out["outcome"] == "reached" else ("recall10",)
    spans = {name: over_runs(r.get(name) for r in counted) for name in ranged}
    out["range"] = {name: [x["min"], x["max"]] for name, x in spans.items() if x}
    return out


def run_outcome(row, rec):
    """The outcome of a finished run: the record's own for a run that left no row (`did not finish` at the run cap, `out of memory` at the full cap), else the row's."""
    if rec is not None and rec.get("outcome") in CENSORED:
        return rec["outcome"]
    return None if row is None else row.get("outcome")


def run_valid(row, rec, foreign_busy_cores=0.0, foreign_voids=True):
    """PREREG section 12, with the shared queue (#378). `rec` is the driver's record of this run; returns (valid, reason).
    How busy the workers were (`rec["busy_fraction"]`) is recorded, never a validity rule (#378).

    A run over its limit, not finished or out of memory at the full cap is a FINISHED run (#878): it is valid, it counts toward the runs a cell needs (repeating it only
    wastes hours), and it has no figure, so the cell shows its outcome (`run_outcome`)."""
    if row.get("invalid_reason") == sq.DRIVER_BUDGET:
        return False, sq.DRIVER_BUDGET
    if rec is not None and rec.get("memory_end"):
        return (
            False,
            sq.MEMORY_END_PREFIX,
        )  # ended for memory below the cap and repeated at it, whatever its row says (#794)
    if rec is not None and rec.get("outcome") == "out of memory":
        return True, ""  # the queue confirmed a memory end at the full cap
    if rec is not None and rec.get("timeout") and rec.get("invalid_reason"):
        return False, rec["invalid_reason"]
    if row.get("cpus_ok") is False:
        return False, "wrong cpus"
    if row.get("outcome") == "wrong":
        return True, ""  # the database's own fault, never noise: no host reason voids it, and it settles its cell
    if foreign_voids and foreign_busy_cores > sq.FOREIGN_MAX_CORES:
        return False, f"foreign load above {sq.FOREIGN_MAX_CORES} busy core"
    if (
        rec is not None
        and rec.get("throttle_ms") is not None
        and rec.get("start") is not None
        and rec.get("end") is not None
    ):
        why = sq.throttle_reason(
            rec["throttle_ms"], rec["end"] - rec["start"]
        )  # #596: read from the logged record, so a restart and the verdict agree with the queue
        if why:
            return False, why
    if row.get("outcome") in CENSORED or (rec is not None and rec.get("timeout")):
        return True, ""
    if row.get("error") or row.get("outcome") in ("error", None):
        return False, "error"
    return True, ""
