#!/usr/bin/env python3
"""common.py: the rules that the runner (top-ups, the stop rule) and the analysis share. Standard library only. Every number here is registered."""
import json
import os

SLOT_CPUS = {"A": "0-5", "B": "6-11", "S": "0-11"}   # three P cores each; S is the solo width, for the solo checks
OUTSIDE_CPUS = list(range(12, 20))                    # the E cores and the system cores: no cell is pinned there
N_ROUNDS = 5
COVERAGE_MIN = 0.90          # share of a paired data run during which the other slot has a runner at work
OUTSIDE_MAX_CORES = 1.0      # mean busy cores on cpus 12-19 over a run, above which the run is invalid
THROTTLE_SHARE = 0.01        # a run "throttled" when the package throttle time is above this share of its wall time
STOP_MIN_RUNS = 20           # the stop rule is read once this many data runs exist ...
STOP_SHARE = 0.20            # ... and stops the pass when more than this share of them throttled
START_SPREAD_MAX_S = 5.0     # the two data runs of a pair start within this
STOP_DATE = "2026-12-18"     # a run started after this day (UTC) is not read
HOLD_US = 10


def read_jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def records(root):
    """Every run record of every claim under `root` (a study folder or a pulled copy), in the order written."""
    out = []
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name, "records.jsonl")
        if os.path.isfile(p):
            out += [dict(r, claim_dir=os.path.join(root, name)) for r in read_jsonl(p)]
    return sorted(out, key=lambda r: r["start"])


def overlap(a0, a1, intervals):
    """Seconds of [a0, a1] covered by the union of `intervals`."""
    got, end = 0.0, a0
    for s, e in sorted(intervals):
        s, e = max(s, end), min(e, a1)
        if e > s:
            got += e - s
            end = e
    return got


def covariates(rec, samples):
    """What the host did while one run ran, from the claim's samples (every 5 s)."""
    win = [s for s in samples if rec["start"] - 6 <= s["t"] <= rec["end"] + 6]
    if len(win) < 2:
        return None
    a, b = win[0], win[-1]
    wall = max(b["t"] - a["t"], 1e-6)

    def busy(cpus):
        tot = 0.0
        for c in cpus:
            x, y = a["cpu"].get(str(c)), b["cpu"].get(str(c))
            if x and y and y[1] > x[1]:
                tot += (y[0] - x[0]) / (y[1] - x[1])
        return round(tot, 3)

    lo, hi = (int(x) for x in SLOT_CPUS[rec["slot"]].split("-"))
    other = SLOT_CPUS["B" if rec["slot"] == "A" else "A"] if rec["slot"] != "S" else None
    temps = [s["temp_c"] for s in win if s.get("temp_c") is not None]
    mem = [s["mem_avail_gb"] for s in win if s.get("mem_avail_gb") is not None]

    def delta(key):
        return None if a.get(key) is None or b.get(key) is None else b[key] - a[key]

    core = [b["core_throttle_ms"][str(c)] - a["core_throttle_ms"][str(c)] for c in range(lo, hi + 1)
            if str(c) in a.get("core_throttle_ms", {}) and str(c) in b.get("core_throttle_ms", {})]
    pkg = delta("pkg_throttle_ms")
    return {"outside_cores": busy(OUTSIDE_CPUS), "own_cores": busy(range(lo, hi + 1)),
            "neighbour_cores": None if other is None else busy(range(int(other.split("-")[0]), int(other.split("-")[1]) + 1)),
            "temp_mean_c": round(sum(temps) / len(temps), 1) if temps else None, "temp_max_c": max(temps) if temps else None,
            "pkg_throttle_ms": pkg, "core_throttle_ms": max(core) if core else None,
            "throttled_share": None if pkg is None else round(pkg / 1000.0 / wall, 5),
            "mem_avail_min_gb": min(mem) if mem else None, "disk_read_mib": delta("disk_read_mib"), "disk_write_mib": delta("disk_write_mib")}


def claim_problems(claim_dir):
    """The Worker's own end record of a claim: a halt or a job beside it voids the claim's runs. No record (a rehearsal) says nothing."""
    p = os.path.join(claim_dir, "lane-evidence.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as fh:
        ev = json.load(fh)
    out = []
    if ev.get("halted_by"):
        out.append(f"the Worker halted the claim: {ev['halted_by']}")
    if ev.get("host_co_runners"):
        out.append(f"the claim had co-runners: {ev['host_co_runners']}")
    for k in ("governor_ok", "turbo_ok", "latency_ok"):
        if ev.get(k) is False:
            out.append(f"{k} is false")
    return out


def invalid_reasons(rec, all_recs, samples_by_claim):
    """Why a data, anchor or solo-check run may not be read ([] when it may). Throttle and the temperature gate void nothing (as for the solo rows,
    experiments/PROTOCOL.md section 2): they are covariates and the stop rule. A run that ended at its cap is censored, not invalid."""
    why = []
    if rec["verdict"] not in ("PASS", "TIMEOUT"):
        why.append(f"runner verdict {rec['verdict']}: {rec.get('note', '')[:120]}")
    for r in rec.get("rows", []):
        if r.get("cpu_dma_latency_us") != HOLD_US or r.get("cpu_dma_latency_held") is not True:
            why.append("a row is not at the 10 us idle hold")
            break
    for r in rec.get("rows", []):
        got = [r.get(k) for k in ("cpuset", "server_cpuset") if r.get(k) is not None]
        if any(x != SLOT_CPUS[rec["slot"]] for x in got):
            why.append(f"a row ran on cpus {got}, not {SLOT_CPUS[rec['slot']]}")
            break
    same = [x for x in all_recs if x["claim_dir"] == rec["claim_dir"] and x["unit"] == rec["unit"] and x["run"] != rec["run"]]
    wall = max(rec["end"] - rec["start"], 1e-6)
    if rec["unit_kind"] == "pair":
        cov = overlap(rec["start"], rec["end"], [(x["start"], x["end"]) for x in same if x["slot"] != rec["slot"]]) / wall
        if cov < COVERAGE_MIN:
            why.append(f"the neighbour covered {cov:.2f} of the run, below {COVERAGE_MIN}")
        peers = [x for x in same if x["role"] == "data"]
        if peers and abs(peers[0]["start"] - rec["start"]) > START_SPREAD_MAX_S:
            why.append(f"the pair started {abs(peers[0]['start'] - rec['start']):.1f} s apart")
    elif any(overlap(rec["start"], rec["end"], [(x["start"], x["end"])]) > 0 for x in same):
        why.append("another run overlapped a run that should be alone")
    if rec.get("foreign_containers"):
        why.append(f"containers that are not this pass's: {rec['foreign_containers']}")
    cov = covariates(rec, samples_by_claim.get(rec["claim_dir"], []))
    if cov is None:
        why.append("no host samples for the run")
    elif cov["outside_cores"] > OUTSIDE_MAX_CORES:
        why.append(f"{cov['outside_cores']:.2f} busy cores outside the slots (limit {OUTSIDE_MAX_CORES})")
    if rec.get("start_utc", "")[:10] > STOP_DATE:
        why.append(f"started after {STOP_DATE}")
    why += claim_problems(rec["claim_dir"])
    return why


def samples_by_claim(recs):
    return {d: read_jsonl(os.path.join(d, "samples.jsonl")) for d in sorted({r["claim_dir"] for r in recs})}


def counted(recs, samples):
    """{(cell, role, round): the first run that may be read}: the first one counts, a repeat only replaces an invalid one."""
    out = {}
    for r in recs:
        if r["role"] not in ("data", "anchor", "solocheck") or r["claim"].startswith("m"):
            continue
        key = (r["cell"], r["role"], r["round"])
        if key not in out and not invalid_reasons(r, recs, samples):
            out[key] = r
    return out


def throttle_state(recs, samples):
    """(data runs with covariates, how many throttled): the stop rule's input."""
    n = hot = 0
    for r in recs:
        if r["role"] == "data" and not r["claim"].startswith("m"):
            c = covariates(r, samples.get(r["claim_dir"], []))
            if c and c["throttled_share"] is not None:
                n += 1
                hot += c["throttled_share"] > THROTTLE_SHARE
    return n, hot


def stop_rule_tripped(recs, samples):
    n, hot = throttle_state(recs, samples)
    return n >= STOP_MIN_RUNS and hot > STOP_SHARE * n
