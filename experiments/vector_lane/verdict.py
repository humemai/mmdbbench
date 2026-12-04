"""Parallel against solo, per cell, with the pre-registered bound (PREREG-vector-lane.md section 6)."""
import math
import statistics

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
    den = (va ** 2 / (len(a) - 1) if len(a) > 1 else 0.0) + (vb ** 2 / (len(b) - 1) if len(b) > 1 else 0.0)
    df = se2 ** 2 / den if den > 0 else 1.0
    half = t_ppf(0.5 + conf / 2.0, df) * math.sqrt(se2)
    return d, d - half, d + half


def metric_value(row, name):
    if name == "load_s":
        return (row.get("ingest_s") or 0.0) + (row.get("index_s") or 0.0)
    return row.get(name)


def log_value(row, name):
    v = metric_value(row, name)
    if v is None or v <= 0:
        return None
    return -math.log(v) if name == "qps" else math.log(v)


def run_index(row):
    """Mean over the decision metrics of the log of the value, sign turned for the throughput. None if a metric is missing."""
    vals = [log_value(row, m) for m in METRICS]
    return None if any(v is None for v in vals) else statistics.fmean(vals)


def sd(xs):
    return statistics.stdev(xs) if len(xs) > 1 else 0.0


def bound(own_sd, family_median_sd):
    return max(FLOOR, math.exp(K_BOUND * max(own_sd, family_median_sd)) - 1.0)


def _inside(lo, hi, b):
    return lo >= math.log(1.0 / (1.0 + b)) and hi <= math.log(1.0 + b)


def _outside(lo, hi, b):
    return lo > math.log(1.0 + b) or hi < math.log(1.0 / (1.0 + b))


def cell_verdict(solo_rows, par_rows, family_median_sd=0.0, family_median_metric_sd=None):
    """Verdict of one cell. Rows are valid runs only. Returns a dict with the verdict, the ratio, its intervals and the bound."""
    family_median_metric_sd = family_median_metric_sd or {}
    if not any(r.get("outcome") == "reached" for r in solo_rows):
        return {"verdict": "NOT-TIMED", "reason": "no solo run reached the target"}
    si = [run_index(r) for r in solo_rows]
    pi = [run_index(r) for r in par_rows]
    si, pi = [x for x in si if x is not None], [x for x in pi if x is not None]
    own = sd(si)
    b = bound(own, family_median_sd)
    out = {"bound": b, "n_solo": len(si), "n_parallel": len(pi), "solo_sd": own}
    if b > UNDECIDABLE:
        out["verdict"] = "NOT-DECIDABLE"
        return out
    if len(pi) < 4 or len(si) < 3:
        out["verdict"] = "UNDECIDED"
        out["reason"] = "fewer than 4 valid data runs or fewer than 3 valid solo runs"
        return out
    d95 = welch_ci(pi, si, 0.95)
    d90 = welch_ci(pi, si, 0.90)
    out.update({"ratio": math.exp(d95[0]), "ci95": [math.exp(d95[1]), math.exp(d95[2])],
                "ci90": [math.exp(d90[1]), math.exp(d90[2])]})
    per = {}
    metric_fail = False
    for m in METRICS:
        s_m = [log_value(r, m) for r in solo_rows]
        p_m = [log_value(r, m) for r in par_rows]
        s_m, p_m = [x for x in s_m if x is not None], [x for x in p_m if x is not None]
        if len(s_m) < 2 or len(p_m) < 2:
            continue
        bm = bound(sd(s_m), family_median_metric_sd.get(m, 0.0))
        dm = welch_ci(p_m, s_m, 0.95)
        per[m] = {"ratio": math.exp(dm[0]), "ci95": [math.exp(dm[1]), math.exp(dm[2])], "bound": bm}
        if _outside(dm[1], dm[2], bm):
            metric_fail = True
    out["metrics"] = per
    if _outside(d95[1], d95[2], b) or metric_fail:
        out["verdict"] = "FAIL"
    elif _inside(d90[1], d90[2], b):
        out["verdict"] = "PASS"
    else:
        out["verdict"] = "UNDECIDED"
    return out


def arm_class(cell_verdicts):
    """FAIL at 20 percent FAIL of the PASS, FAIL and UNDECIDED cells; PASS when none FAIL and at least 80 percent PASS; else UNDECIDED."""
    vs = [v for v in cell_verdicts if v in ("PASS", "FAIL", "UNDECIDED")]
    if not vs:
        return "UNDECIDED"
    f, p = vs.count("FAIL"), vs.count("PASS")
    if f / len(vs) >= 0.20:
        return "FAIL"
    if f == 0 and p / len(vs) >= 0.80:
        return "PASS"
    return "UNDECIDED"


def neighbour_coverage(run, windows):
    """Share of the run's wall time [start, end] that the windows (the neighbour's runs and repeats) cover."""
    s, e = run
    if e <= s:
        return 0.0
    covered = 0.0
    cur = s
    for ws, we in sorted(windows):
        ws, we = max(ws, cur), min(we, e)
        if we > ws:
            covered += we - ws
            cur = we
    return covered / (e - s)


def run_valid(row, pair, other_windows, foreign_busy_cores=0.0):
    """PREREG section 7. `pair` is the driver's record of this run (start skew); returns (valid, reason)."""
    if row.get("error") or row.get("outcome") in ("error", None):
        return False, "error"
    if row.get("cpus_ok") is False:
        return False, "wrong cpus"
    if pair is not None:
        if pair.get("start_skew_s", 0.0) > 5.0:
            return False, "pair started more than 5 s apart"
        if other_windows is not None and neighbour_coverage((row["started_at"], row["ended_at"]), other_windows) < 0.9:
            return False, "neighbour ran less than 90 percent of the run"
    if foreign_busy_cores > 1.0:
        return False, "foreign load above 1.0 busy core"
    return True, ""
