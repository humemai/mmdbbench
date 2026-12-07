"""Shared pieces of the table-lane harness: constants, checksums, rows, statistics, answer checks, the schedule.

Stdlib only, so every engine's environment can import it. The rules are those of PREREG-pass-1.md; a constant here that
differs from that file is a bug in one of the two, and test_table_lanes_core.py pins the ones that matter.
"""
import hashlib
import json
import math
import os
import random
import statistics
import time

HARNESS = "table_lanes/2"
SEED = 20261203
CAP_S = int(os.environ.get("TABLELANES_SMOKE_CAP_S") or 300)            # one execution of one query; only the adapter smoke in CI sets the variable (a runner must not wait 300 s for a query that is over cap on a tiny scale)
COLD_REDUCE_S = 60     # a cold execution above this leaves one timed execution
W_TIMED = 3            # timed executions after the cold one
OPS = {"point_read": 1000, "insert": 1000, "update": 1000, "delete": 1000, "read_modify_write": 500}
WARM_SHARE = 0.10
BOUND_MIN, BOUND_MAX, K_BOUND = 0.03, 0.10, 3.2
MIN_PAR, MIN_SOLO = 4, 3
AA_BAND = 0.03
BOOT, BOOT_SEED = 10000, 1
FOREIGN_CORES = 0.5
START_GAP_S, OVERLAP_MIN = 5.0, 0.9
MAX_TOPUP = 2
CLASSES = ("memory", "disk", "compute", "heat", "light")
HIGHER_IS_BETTER = ("ops_per_s",)
N_RUNS = 5
CHECK_RUNS = 3   # the strict check cell runs solo, n=3, and is not part of the parallel pass (design 3.0)
ANCHOR_MAX_S = 15 * 60
# PREREG-pass-2: table OLTP runs 20 per side, the A/A control takes two cells per engine and lane (the solo wall time nearest one second),
# the gate after round 1 stops the pass when the neighbour slot is empty for more than 15 ms (median) between two fillers.
N_RUNS_OLTP = 20
N_DRIFT_PER_STRATUM = 2
DRIFT_NEAR_S = 1.0
FILLER_GAP_MAX_S = 0.015
OLTP_HALF = 0.10
BLOCK = 5               # rounds of one Latin square
# The lanes of the study. The table lanes are the default; another lane family (experiments/document_lanes) sets its own with `use_lanes` before it
# builds a schedule or reads a verdict. A cell id has the form backend/lane/scale/workload@durability.
LANES = ["table_olap", "table_oltp"]
OLTP_LANES = ["table_oltp"]


def use_lanes(lanes, oltp_lanes):
    LANES[:] = list(lanes)
    OLTP_LANES[:] = list(oltp_lanes)


def is_oltp(cell_id):
    return any(f"/{lane}/" in cell_id for lane in OLTP_LANES)


def is_check_cell(cell_id):
    """The `strict` check cell of a write lane: solo only, n=3, never scheduled in the parallel pass."""
    return cell_id.endswith("@strict")


def schedulable(stats):
    """The solo figures the parallel schedule is built from: every cell but the check cells (a lane's `plan` command calls this before `build_schedule`)."""
    return [s for s in stats if not is_check_cell(s["id"])]


# ---------------------------------------------------------------- files and rows

def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_inputs(root, manifest):
    """Check every file of `manifest` ({"files": {relpath: {"sha256", "bytes"}}}) under `root`; return the list of problems (empty = fine)."""
    problems = []
    for rel, want in sorted(manifest["files"].items()):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            problems.append(f"missing {rel}")
        elif os.path.getsize(p) != want["bytes"]:
            problems.append(f"{rel}: {os.path.getsize(p)} bytes, expected {want['bytes']}")
        elif sha256_file(p) != want["sha256"]:
            problems.append(f"{rel}: SHA-256 differs")
    return problems


def make_manifest(root, rels):
    return {"files": {r: {"bytes": os.path.getsize(os.path.join(root, r)), "sha256": sha256_file(os.path.join(root, r))} for r in sorted(rels)}}


def append_row(path, row):
    """One row, one write, one fsync, never edited (docs/results-schema.md)."""
    line = json.dumps(row, sort_keys=True, default=str) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def cell_id(row):
    """backend/lane/scale/workload@durability: the key of a cell in every file of the harness."""
    return f"{row['backend']}/{row['lane']}/{row['scale']}/{row['workload']}@{row.get('durability_class') or '-'}"


# ---------------------------------------------------------------- statistics

def bootstrap_median(values, resamples=BOOT, seed=BOOT_SEED, alpha=0.05):
    """Median and the (alpha/2, 1 - alpha/2) points of `resamples` resampled medians from random.Random(seed)."""
    v = list(values)
    if not v:
        return None, None, None
    rng = random.Random(seed)
    n = len(v)
    meds = sorted(statistics.median([v[rng.randrange(n)] for _ in range(n)]) for _ in range(resamples))
    lo = meds[int(resamples * alpha / 2)]
    hi = meds[min(resamples - 1, int(resamples * (1 - alpha / 2)))]
    return statistics.median(v), lo, hi


def _betacf(a, b, x):
    tiny, qab, qap, qam = 1e-30, a + b, a + 1, a - 1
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
        if abs(delta - 1.0) < 3e-16:
            break
    return h


def _t_cdf(t, df):
    x = df / (df + t * t)
    lb = math.lgamma(df / 2) + math.lgamma(0.5) - math.lgamma(df / 2 + 0.5)
    bt = math.exp(df / 2 * math.log(x) + 0.5 * math.log(1 - x) - lb) if 0 < x < 1 else 0.0
    ib = bt * _betacf(df / 2, 0.5, x) / (df / 2) if x < (df / 2 + 1) / (df / 2 + 1.5 + 0.5) else 1 - bt * _betacf(0.5, df / 2, 1 - x) / 0.5
    p = 0.5 * ib
    return 1 - p if t > 0 else p


def t_quantile(p, df):
    """Student t quantile by bisection on the exact CDF (no scipy)."""
    lo, hi = 0.0, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2
        if _t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def welch(par, solo, level):
    """(difference of means, low, high) of a Welch t interval; the inputs are indexes (log scale)."""
    d = statistics.mean(par) - statistics.mean(solo)
    vp, vs = statistics.variance(par) / len(par), statistics.variance(solo) / len(solo)
    se = math.sqrt(vp + vs)
    if se == 0:
        return d, d, d
    df = (vp + vs) ** 2 / (vp ** 2 / (len(par) - 1) + vs ** 2 / (len(solo) - 1))
    h = t_quantile(0.5 + level / 2, df) * se
    return d, d - h, d + h


def sign(metric):
    return -1.0 if metric in HIGHER_IS_BETTER else 1.0


def run_index(metrics):
    """Mean over the decision metrics of the log of the value, sign turned for a throughput. None if a metric is missing or not positive."""
    vals = []
    for m, v in sorted(metrics.items()):
        if v is None or not v > 0:
            return None
        vals.append(sign(m) * math.log(v))
    return statistics.mean(vals) if vals else None


def metric_series(runs):
    """{metric: [signed log value per run]} over runs that all carry the metric."""
    names = sorted({m for r in runs for m in r["metrics"]})
    return {m: [sign(m) * math.log(r["metrics"][m]) for r in runs if r["metrics"].get(m)] for m in names}


def sd(values):
    return statistics.stdev(values) if len(values) > 1 else None


def bounds(cells):
    """cells: {cell: {"family": f, "solo": [runs]}}. Returns {cell: {"s", "index", "metrics": {m: B}} or None}."""
    own, own_m = {}, {}
    for c, v in cells.items():
        idx = [run_index(r["metrics"]) for r in v["solo"]]
        idx = [x for x in idx if x is not None]
        own[c] = sd(idx)
        own_m[c] = {m: sd(s) for m, s in metric_series(v["solo"]).items()}
    fam, fam_m = {}, {}
    for c, v in cells.items():
        if own[c] is not None:
            fam.setdefault(v["family"], []).append(own[c])
            for m, s in own_m[c].items():
                if s is not None:
                    fam_m.setdefault((v["family"], m), []).append(s)
    out = {}
    for c, v in cells.items():
        if own[c] is None:
            out[c] = None
            continue
        s = max(own[c], statistics.median(fam[v["family"]]))
        mets = {m: max(BOUND_MIN, math.exp(K_BOUND * max(x, statistics.median(fam_m[(v["family"], m)]))) - 1)
                for m, x in own_m[c].items() if x is not None}
        out[c] = {"s": s, "index": max(BOUND_MIN, math.exp(K_BOUND * s) - 1), "metrics": mets}
    return out


def verdict(par, solo, b, caps, per_metric):
    """par, solo: indexes per valid run; per_metric {m: (par, solo, bound)}. Returns (verdict, ratio, (lo90, hi90) as ratios, why)."""
    def ratio(x):
        return math.exp(x)
    if b is None or len(solo) < 2:
        return "UNDECIDED", None, None, "no bound: fewer than two solo runs"
    if b > BOUND_MAX:
        d = statistics.mean(par) - statistics.mean(solo) if par else None
        return "NOT-DECIDABLE", None if d is None else ratio(d), None, f"the solo spread gives a bound of {b:.1%}, above {BOUND_MAX:.0%}"
    if caps >= 2:
        return "FAIL", None, None, f"{caps} data runs ended at their cap"
    if len(par) < 2:
        return "UNDECIDED", None, None, f"{len(par)} valid parallel runs"
    d, lo90, hi90 = welch(par, solo, 0.90)
    iv = (ratio(lo90), ratio(hi90))
    lim = math.log1p(b)
    if len(par) >= MIN_PAR and len(solo) >= MIN_SOLO:
        _, lo, hi = welch(par, solo, 0.95)
        if lo > lim or hi < -lim:
            return "FAIL", ratio(d), iv, "the index is outside the bound"
        for m, (p, s, bm) in sorted(per_metric.items()):
            if len(p) >= 2 and len(s) >= 2:
                _, lo, hi = welch(p, s, 0.95)
                if lo > math.log1p(bm) or hi < -math.log1p(bm):
                    return "FAIL", ratio(d), iv, f"metric {m} is outside its bound"
    if len(par) < MIN_PAR or len(solo) < MIN_SOLO or caps:
        return "UNDECIDED", ratio(d), iv, f"{len(par)} valid parallel runs, {len(solo)} solo runs, {caps} at the cap"
    if -lim <= lo90 and hi90 <= lim:
        return "PASS", ratio(d), iv, ""
    return "UNDECIDED", ratio(d), iv, "the interval reaches over the bound"


def verdict_oltp(par, base, caps):
    """PREREG-pass-2 section 6: a table OLTP cell is decided by the interval of its ratio (parallel runs against the cell's anchors), not by the
    solo-spread bound. Returns (verdict, ratio, (lo90, hi90) as ratios, why)."""
    lim = math.log1p(OLTP_HALF)
    if len(base) < MIN_SOLO or len(par) < MIN_PAR:
        return "UNDECIDED", None, None, f"{len(par)} valid parallel runs, {len(base)} anchor runs"
    d, lo, hi = welch(par, base, 0.95)
    d9, lo90, hi90 = welch(par, base, 0.90)
    iv = (math.exp(lo90), math.exp(hi90))
    if caps >= 2:
        return "FAIL", math.exp(d), iv, f"{caps} data runs ended at their cap"
    if lo > lim or hi < -lim:
        return "FAIL", math.exp(d), iv, "the 95 percent interval of the ratio is outside plus or minus 10 percent"
    if (hi - lo) / 2 > lim:
        return "NOT-DECIDABLE", math.exp(d), iv, f"the 95 percent interval of the ratio is wider than plus or minus {OLTP_HALF:.0%}"
    if not caps and -lim <= lo90 and hi90 <= lim:
        return "PASS", math.exp(d), iv, ""
    return "UNDECIDED", math.exp(d), iv, "the 90 percent interval reaches over the limit"


def class_verdict(verdicts):
    """verdicts: list of cell verdict strings of one neighbour class."""
    dec = [v for v in verdicts if v in ("PASS", "FAIL", "UNDECIDED")]
    if not dec:
        return "UNDECIDED"
    fail = sum(v == "FAIL" for v in dec)
    if fail / len(dec) >= 0.2:
        return "FAIL"
    if fail == 0 and sum(v == "PASS" for v in dec) / len(dec) >= 0.8:
        return "PASS"
    return "UNDECIDED"


def aa_control(ratios):
    """Pooled A/A control over drift-check ratios (check index minus solo mean index, as ratios). Clean when the bootstrap interval contains 1 or lies inside 1 -+ AA_BAND."""
    if len(ratios) < 3:
        return {"clean": False, "n": len(ratios), "why": "fewer than 3 checks"}
    med, lo, hi = bootstrap_median(ratios)
    clean = (lo <= 1.0 <= hi) or (lo >= 1 - AA_BAND and hi <= 1 + AA_BAND)
    return {"clean": bool(clean), "n": len(ratios), "median": med, "lo": lo, "hi": hi}


# ---------------------------------------------------------------- answers

def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cell_equal(a, b):
    """Integer, text and date values exactly; other numbers within 0.0051 absolute or 1e-9 relative (PREREG section 11)."""
    if a is None or b is None:
        return a is None and b is None
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        if _is_int(a) and _is_int(b):
            return int(float(a)) == int(float(b))
        d = abs(na - nb)
        return d <= 0.0051 or d <= 1e-9 * max(abs(na), abs(nb))
    return str(a).strip() == str(b).strip()


def _is_int(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    if isinstance(x, float):
        return False
    s = str(x).strip()
    return s.lstrip("+-").isdigit()


def rows_equal(got, want):
    """(ok, note). `got` and `want` are lists of row sequences. Same order is `ok`; same multiset in another order is `order_tied`."""
    if len(got) != len(want):
        return False, f"{len(got)} rows, expected {len(want)}"
    if any(len(g) != len(w) for g, w in zip(got, want)):
        return False, "column count differs"
    if all(all(cell_equal(x, y) for x, y in zip(g, w)) for g, w in zip(got, want)):
        return True, ""
    rest = list(want)
    for g in got:
        for i, w in enumerate(rest):
            if all(cell_equal(x, y) for x, y in zip(g, w)):
                del rest[i]
                break
        else:
            return False, "a row differs"
    return True, "order_tied"


def digest_rows(rows):
    """Order-sensitive digest of a result, taken outside the clock from the timed execution's own rows."""
    h = hashlib.sha256()
    for r in rows:
        h.update(("|".join("" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v)) for v in r) + "\n").encode("utf-8"))
    return h.hexdigest()[:16]


def parse_answer_file(text):
    """The kit's `answers/qN.out`: a header line, then rows `a|b|c` (some end with `|`), padded with spaces."""
    lines = [x for x in text.splitlines() if x.strip()]
    rows = []
    for ln in lines[1:]:
        parts = [p.strip() for p in ln.split("|")]
        if parts and parts[-1] == "":
            parts = parts[:-1]
        rows.append(parts)
    return rows


# ---------------------------------------------------------------- classes and the schedule

def assign_classes(stats):
    """stats: list of {"id", "rss", "io_rate", "cores", "heat"}. The top fifth by each criterion in the order memory, disk, compute, heat; the rest is light."""
    n = len(stats)
    base, extra = divmod(n, 5)
    sizes = [base + (1 if i < extra else 0) for i in range(5)]
    keys = ["rss", "io_rate", "cores", "heat"]
    left = {s["id"]: s for s in stats}
    out = {}
    for cls, key, size in zip(CLASSES[:4], keys, sizes):
        pick = sorted(left, key=lambda i: (-(left[i].get(key) or 0.0), i))[:size]
        for i in pick:
            out[i] = cls
            del left[i]
    for i in left:
        out[i] = "light"
    return out


def make_pairs(cells, rng, pool=None):
    """cells: [{"id", "class", "wall"}]. Returns five rounds of pairs [(x, y, y_is_standin)]: in round r a cell of class i meets class (r - i) mod 5.
    Every cell is data once per round. A pair has `x` as data; `y` is data unless the flag says it is a stand-in neighbour.
    Each cell has a phase h in {0, 1} (alternating inside its class); its slot in round r is A when (r + h) is even, so it has 2 or 3 runs in
    slot A. Two cells can only be partners when their phases differ. `pool` (default: `cells`) is where stand-in neighbours come from: a stand-in is
    never data, so it may be any cell of the class that is needed."""
    pool = pool or cells
    jit = {c["id"]: c["wall"] * math.exp(rng.gauss(0, 0.3)) for c in pool}
    phase = {}
    grp = {}
    for i in range(5):
        members = sorted((c for c in cells if c["class"] == CLASSES[i]), key=lambda c: (-jit[c["id"]], c["id"]))
        for k, c in enumerate(members):
            phase[c["id"]] = k % 2
            grp[(i, k % 2)] = grp.get((i, k % 2), []) + [c["id"]]
    byclass = {i: [c for c in pool if c["class"] == CLASSES[i]] for i in range(5)}
    rounds = []
    for r in range(5):
        pairs = []
        for i in range(5):
            j = (r - i) % 5
            if j < i:
                continue
            if i == j:
                a, b = list(grp.get((i, 0), [])), list(grp.get((i, 1), []))
                while a and b:
                    pairs.append((a.pop(0), b.pop(0), False))
                for x in a + b:
                    pairs.append((x, _standin(byclass[j], x, jit), True))
                continue
            for hi, hj in ((0, 1), (1, 0)):
                a, b = list(grp.get((i, hi), [])), list(grp.get((j, hj), []))
                while a and b:
                    pairs.append((a.pop(0), b.pop(0), False))
                for x in a:
                    pairs.append((x, _standin(byclass[j], x, jit), True))
                for y in b:
                    pairs.append((y, _standin(byclass[i], y, jit), True))
        rounds.append(pairs)
    return rounds, phase


def _standin(pool, target, jit):
    pool = [c["id"] for c in pool if c["id"] != target] or [target]
    return min(pool, key=lambda i: abs(math.log(jit[i] / jit[target])))


def orient(rounds, phase, offset=0):
    """Slots from the phases: a data cell is in A when (round + phase) is even; its partner is in the other slot. Returns a flat list of units."""
    units = []
    for r, pairs in enumerate(rounds, 1):
        for x, y, standin in pairs:
            x_in_a = (r + phase[x]) % 2 == 0
            xs, ys = {"cell": x, "data": True}, {"cell": y, "data": not standin}
            units.append({"kind": "pair", "round": r + offset, "A": xs if x_in_a else ys, "B": ys if x_in_a else xs})
    return units


def runs_per_side(cell_id):
    return N_RUNS_OLTP if is_oltp(cell_id) else N_RUNS


def drift_cells(cells):
    """cells: [{"id", "wall"}]. Two cells per engine and lane (the id has the form backend/lane/...), whose solo wall time is nearest to one second;
    ties by id. The rule does not look at the spread of a cell (PREREG-pass-2 section 4)."""
    strata = {}
    for c in cells:
        b, lane = c["id"].split("/")[:2]
        strata.setdefault((b, lane), []).append(c)
    out = []
    for key in sorted(strata):
        pick = sorted(strata[key], key=lambda c: (abs(math.log(max(c["wall"], 1e-6) / DRIFT_NEAR_S)), c["id"]))[:N_DRIFT_PER_STRATUM]
        out += [c["id"] for c in pick]
    return out


def build_schedule(stats, seed=SEED):
    """stats: [{"id", "rss", "io_rate", "cores", "heat", "wall"}] from the solo runs. Returns the schedule dict (JSON-able).
    Rounds 1 to 5 hold every cell (one Latin square of the five classes); rounds 6 to 20 hold the table OLTP cells only, three more squares.
    Every data cell also gets one anchor per round (the cell alone in its slot of that round), before or after the round's pairs, by seeded coin."""
    rng = random.Random(seed)
    classes = assign_classes(stats)
    cells = [{"id": s["id"], "class": classes[s["id"]], "wall": s["wall"]} for s in stats]
    rounds, phase = make_pairs(cells, rng)
    units = orient(rounds, phase)
    oltp = [c for c in cells if is_oltp(c["id"])]
    for k in range(1, N_RUNS_OLTP // BLOCK):
        if not oltp:
            break
        rk, pk = make_pairs(oltp, rng, pool=cells)
        units += orient(rk, pk, offset=BLOCK * k)
    wall = {c["id"]: c["wall"] for c in cells}
    by_round = {}
    for u in units:
        by_round.setdefault(u["round"], []).append(u)
    sched = [{"kind": "drift", "when": "start", "cell": c} for c in drift_cells(cells)]
    for r in sorted(by_round):
        pairs = by_round[r]
        pre, post = [], []
        for u in pairs:
            for slot in ("A", "B"):
                if u[slot]["data"] and wall[u[slot]["cell"]] <= ANCHOR_MAX_S:
                    a = {"kind": "anchor", "slot": slot, "cell": u[slot]["cell"], "round": r}
                    (pre if rng.random() < 0.5 else post).append(a)
        rng.shuffle(pre)
        rng.shuffle(post)
        sched += pre + pairs + post
    sched += [{"kind": "drift", "when": "end", "cell": c} for c in drift_cells(cells)]
    return {"seed": seed, "classes": classes, "cells": {c["id"]: {"class": c["class"], "wall": c["wall"]} for c in cells}, "units": sched,
            "drift_cells": drift_cells(cells), "max_round": max(by_round) if by_round else 0}


def schedule_check(sched):
    """Problems of a schedule: every data cell once per round of its n (5 or 20), in each block of five rounds it met every class once and had
    2 or 3 runs in slot A, and every data round of a cell with a short wall time has one anchor."""
    problems = []
    classes = sched["classes"]
    data_rounds, met, slots, anchors = {}, {}, {}, {}
    for u in sched["units"]:
        if u["kind"] == "anchor":
            anchors.setdefault(u["cell"], []).append(u["round"])
        if u["kind"] != "pair":
            continue
        for s, o in (("A", "B"), ("B", "A")):
            if u[s]["data"]:
                data_rounds.setdefault(u[s]["cell"], []).append(u["round"])
                met.setdefault(u[s]["cell"], []).append((u["round"], classes[u[o]["cell"]]))
                slots.setdefault(u[s]["cell"], []).append((u["round"], s))
    for c in classes:
        n = runs_per_side(c)
        if sorted(data_rounds.get(c, [])) != list(range(1, n + 1)):
            problems.append(f"{c}: rounds {sorted(data_rounds.get(c, []))}")
        if sched["cells"][c]["wall"] <= ANCHOR_MAX_S and sorted(anchors.get(c, [])) != list(range(1, n + 1)):
            problems.append(f"{c}: anchors in rounds {sorted(anchors.get(c, []))}")
        for k in range(n // BLOCK):
            lo, hi = BLOCK * k, BLOCK * (k + 1)
            if sorted(x for r, x in met.get(c, []) if lo < r <= hi) != sorted(CLASSES):
                problems.append(f"{c}: neighbour classes in rounds {lo + 1} to {hi}")
            na = sum(1 for r, x in slots.get(c, []) if lo < r <= hi and x == "A")
            if na not in (2, 3):
                problems.append(f"{c}: {na} runs in slot A in rounds {lo + 1} to {hi}")
    return problems
