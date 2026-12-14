"""Does untimed work on the E cores and on the low-power E cores slow timed cells on the P cores of the laptop? (humemai/mmdbbench#378, #618). Three arms: QUIET, LOADED_E (cpus 4-11), LOADED_LPE (cpus 12-15). Stdlib only. Read README.md first: the rules are registered there.

Subcommands (settings come from the environment that config.env sets):
  plan     write blocks.json: the arm of every block, ABCCBA repeated (QUIET, LOADED_E, LOADED_LPE)
  run      run the blocks of blocks.json that have no record yet
  analyze  read blocks.jsonl and write verdict.json and verdict.md (the rule of README.md, section 4)
  selftest pure-function checks (no host access)

A block starts N_COPIES copies of ONE cell at once (`key_value_cli.py run-one` of the pinned harness commit, `taskset -c <P-core pair>` each) and waits for all.
QUIET: the E cores idle. LOADED_*: before the copies start, two untimed loops (nb_loop.sh: harness `load` of SQLite and of DuckDB into scratch stores of this job, each pinned to
4 E cores, each in its own systemd scope) are started; they run until the copies are done and are then stopped.
"""
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time
import uuid

ARMS = tuple(os.environ.get("ARMS", "QUIET LOADED_E LOADED_LPE").split())      # the first is the quiet arm, the others are loaded arms


class Problem(Exception):
    pass


def env(name, default=None, required=True):
    v = os.environ.get(name, default)
    if v in (None, "") and required:
        raise Problem(f"{name} is not set (config.env)")
    return v


def parse_cpus(spec):
    out = set()
    for part in str(spec).split(","):
        part = part.strip()
        if part:
            lo, sep, hi = part.partition("-")
            out |= set(range(int(lo), int(hi if sep else lo) + 1))
    return sorted(out)


def settings():
    claim = parse_cpus(env("HUMEM_HOST_CPUS"))
    s = {"n_copies": int(env("N_COPIES")), "copy_sets": env("COPY_SETS").split("/"), "nb_backends": env("NB_BACKENDS").split("/"), "all_cpus": claim,
         "nb_mem_mb": int(env("NB_MEM_MAX_MB")), "blocks": int(env("BLOCKS_PER_ARM")), "warmup": float(env("NB_WARMUP_S")),
         "gap": float(env("BLOCK_GAP_S")), "seed": int(env("SEED")), "boot_n": int(env("BOOT_N")), "foreign_max": float(env("FOREIGN_CORES_MAX")),
         "throttle_max": float(env("THROTTLE_MAX_SHARE")), "extra_blocks_max": int(env("EXTRA_BLOCKS_MAX")), "nb_busy_min": float(env("NB_BUSY_MIN")),
         "quiet_busy_max": float(env("QUIET_BUSY_MAX")), "ratio_lo": float(env("RATIO_LO")), "ratio_hi": float(env("RATIO_HI")), "ci_hi_max": float(env("CI_HI_MAX")),
         "busy_cpus": {a: parse_cpus(env(f"BUSY_CPUS_{a}")) for a in ARMS}, "nb_sets": {a: env(f"NB_SETS_{a}").split("/") for a in ARMS[1:]}}
    if len(ARMS) != 3 or s["blocks"] % 2:
        raise Problem("three arms and an even number of blocks per arm (the order is ABCCBA repeated)")
    if len(s["copy_sets"]) < s["n_copies"]:
        raise Problem("COPY_SETS has fewer cpusets than N_COPIES")
    flat = [c for x in s["copy_sets"][: s["n_copies"]] for c in parse_cpus(x)]
    if len(flat) != len(set(flat)):
        raise Problem("COPY_SETS: a cpu is in two cpusets")
    s["other_cpus"] = sorted(set(claim) - set(flat))      # the claim's cpus that run no copy: outside load shows here (amendment 2026-12-12b)
    for a, sets in s["nb_sets"].items():
        nbc = [c for x in sets for c in parse_cpus(x)]
        if len(sets) != len(s["nb_backends"]):
            raise Problem(f"NB_SETS_{a} and NB_BACKENDS differ in length")
        if set(nbc) & set(flat) or not set(nbc) <= set(s["busy_cpus"][a]):
            raise Problem(f"arm {a}: the neighbour's cpus overlap the copies' cpus or are not in BUSY_CPUS_{a}")
    return s


# ---------------------------------------------------------------- plan

def arm_order(n_per_arm, arms=None):
    """A B C C B A, repeated: n_per_arm blocks of each of the three arms (n_per_arm even), so a drift in the host hits all arms alike."""
    a, b, c = arms or ARMS
    assert n_per_arm % 2 == 0
    return [a, b, c, c, b, a] * (n_per_arm // 2)


def plan(s):
    return [{"id": f"B{i + 1:02d}", "arm": arm, "seq": i + 1, "extra": False} for i, arm in enumerate(arm_order(s["blocks"]))]


# ---------------------------------------------------------------- host readings

def cpu_stat():
    """{cpu: (busy_ticks, total_ticks)} from /proc/stat; busy = total - idle - iowait."""
    out = {}
    for ln in open("/proc/stat"):
        f = ln.split()
        if f and f[0].startswith("cpu") and f[0] != "cpu":
            v = [int(x) for x in f[1:9]]
            out[int(f[0][3:])] = (sum(v) - v[3] - v[4], sum(v))
    return out


def e_busy(before, after, e_cpus):
    """(busy cpu seconds, busy share) of the E cores between two readings."""
    hz = os.sysconf("SC_CLK_TCK")
    b = sum(after[c][0] - before[c][0] for c in e_cpus)
    t = sum(after[c][1] - before[c][1] for c in e_cpus)
    return b / hz, (b / t if t else None)


def unit_cpu_s(unit):
    r = subprocess.run(["systemctl", "--user", "show", "-p", "CPUUsageNSec", "--value", unit], capture_output=True, text=True)
    try:
        return int(r.stdout.strip()) / 1e9
    except ValueError:
        return None


def unit_active(unit):
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0


def read_affinity(pid):
    try:
        for ln in open(f"/proc/{pid}/status"):
            if ln.startswith("Cpus_allowed_list:"):
                return parse_cpus(ln.split(":", 1)[1].strip())
    except OSError:
        pass
    return None


def read_row(path):
    row = None
    try:
        for ln in open(path):
            if ln.startswith("ROW "):
                row = json.loads(ln[4:])
    except OSError:
        pass
    return row


def judge_run(row, rc, s):
    """The reason a copy is invalid, or None: a crash, out of memory, foreign CPU, throttle above the bound. A slow run is never a reason."""
    if row is None:
        return "crash: no row" + (" (killed, exit 137: out of memory)" if rc in (137, -9) else f" (exit {rc})")
    if row.get("outcome") in ("error", "wrong", "over cap", "not run", "cannot express") or not row.get("exec_t0") or not row.get("exec_t1"):
        return f"crash: outcome {row.get('outcome')}: {str(row.get('error'))[:120]}"
    f = row.get("foreign_cores_mean")
    if f is not None and f > s["foreign_max"]:
        return f"foreign CPU {f:.2f} cores outside the claim"
    t = row.get("throttle_ms")
    wall = row["exec_t1"] - row["exec_t0"]
    if t is not None and wall > 0 and t / 1000.0 / wall > s["throttle_max"]:
        return f"throttle {t} ms in {wall:.1f} s"
    return None


def nb_lines(path, t_from):
    """The loads that ended after t_from: [(backend, t0, t1, rc)]."""
    out = []
    try:
        for ln in open(path):
            f = ln.split()
            if len(f) == 4 and float(f[2]) >= t_from:
                out.append((f[0], float(f[1]), float(f[2]), int(f[3])))
    except OSError:
        pass
    return out


# ---------------------------------------------------------------- run

def copy_argv(idx, s, cell_json, paths, run_id):
    cpus = s["copy_sets"][idx]
    cli = ["uv", "run", "--no-project", "python", "-I", paths["cli"], "run-one", "--cell-json", cell_json, "--work", paths["work"], "--data-root", paths["data"],
           "--claim-cpus", paths["claim_cpus"], "--mem-gb", str(paths["mem_gb"]), "--run-dir", os.path.join(paths["work"], "run", run_id), "--cpus", cpus]
    return ["taskset", "-c", cpus] + cli, cpus


def start_neighbour(blk, s, paths):
    nbs = []
    for i, (backend, cpus) in enumerate(zip(s["nb_backends"], s["nb_sets"][blk["arm"]])):
        w = os.path.join(paths["nb_root"], f"{blk['id']}-{i}")
        os.makedirs(w, exist_ok=True)
        subprocess.run(["cp", os.path.join(paths["work"], "params.json"), w], check=True)
        unit = f"eneigh-{blk['id']}-{i}-{uuid.uuid4().hex[:6]}.scope"
        log = os.path.join(paths["logs"], f"nb-{blk['id']}-{i}.log")
        argv = ["systemd-run", "--user", "--scope", "--quiet", "--collect", f"--unit={unit[:-6]}", "-p", "CPUWeight=100", "-p", f"MemoryMax={s['nb_mem_mb']}M", "-p", "MemorySwapMax=0",
                "taskset", "-c", cpus, "bash", os.path.join(paths["here"], "nb_loop.sh"), backend, w, cpus, log]
        p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=open(log + ".sd", "w"), start_new_session=True)
        nbs.append({"slot": i, "backend": backend, "cpus": cpus, "unit": unit, "log": log, "work": w, "p": p})
    return nbs


def outside_mem(n=3):
    """The n largest memory users outside this job: names only, RSS of one name added up in MB (as the Tower's `outside_mem`); skips every descendant of this process (copies, neighbour)."""
    ppid, comm, rss = {}, {}, {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                st = open(f"/proc/{d}/status").read()
                f = dict(ln.split(":", 1) for ln in st.splitlines() if ":" in ln)
                ppid[int(d)], comm[int(d)], rss[int(d)] = int(f["PPid"]), f["Name"].strip(), int(f.get("VmRSS", "0 kB").split()[0])
            except (OSError, KeyError, ValueError):
                continue
    mine, grow = {os.getpid()}, True
    while grow:
        new = {p for p, q in ppid.items() if q in mine} - mine
        mine |= new
        grow = bool(new)
    tot = {}
    for p in rss:
        if p not in mine and rss[p]:
            tot[comm[p]] = tot.get(comm[p], 0) + rss[p]
    return [{"name": k, "mb": round(v / 1024)} for k, v in sorted(tot.items(), key=lambda kv: -kv[1])[:n]]


def stop_neighbour(nbs):
    for n in nbs:
        subprocess.run(["systemctl", "--user", "stop", n["unit"]], capture_output=True)
    for n in nbs:
        try:
            n["p"].wait(timeout=30)
        except subprocess.TimeoutExpired:
            n["p"].kill()
        if unit_active(n["unit"]):
            raise Problem(f"neighbour scope {n['unit']} is still active after stop")
        subprocess.run(["rm", "-rf", "--", n["work"]], check=True)       # under nb_root of this job only


def run_block(blk, s, cell_json, paths):
    nbs = start_neighbour(blk, s, paths) if blk["arm"] != ARMS[0] else []
    t_nb = time.time()
    time.sleep(s["warmup"] if nbs else 0)
    nb_alive_start = all(unit_active(n["unit"]) for n in nbs)
    procs = []
    st0, nb0, t_start = cpu_stat(), [unit_cpu_s(n["unit"]) for n in nbs], time.time()
    for i in range(s["n_copies"]):
        rid = uuid.uuid4().hex[:12]
        argv, cpus = copy_argv(i, s, cell_json, paths, rid)
        out, err = os.path.join(paths["logs"], rid + ".out"), os.path.join(paths["logs"], rid + ".err")
        p = subprocess.Popen(argv, stdout=open(out, "w"), stderr=open(err, "w"), env=dict(os.environ, TABLELANES_RUN_ID=rid), start_new_session=True)
        procs.append({"run_id": rid, "p": p, "out": out, "err": err, "cpuset": cpus})
    time.sleep(3)
    for x in procs:
        x["affinity"] = read_affinity(x["p"].pid)
    for x in procs:
        x["rc"] = x["p"].wait()
    t_end = time.time()
    st1, nb1 = cpu_stat(), [unit_cpu_s(n["unit"]) for n in nbs]
    nb_alive_end = all(unit_active(n["unit"]) for n in nbs)
    omem = outside_mem()
    stop_neighbour(nbs)
    win = t_end - t_start
    busy_s, busy_share = e_busy(st0, st1, s["busy_cpus"][blk["arm"]])
    other_busy_s, _ = e_busy(st0, st1, s["other_cpus"])
    nb_cpu = [None if a is None or b is None else b - a for a, b in zip(nb0, nb1)]
    nb_cpu_total = sum(x for x in nb_cpu if x is not None)
    loads = {n["slot"]: nb_lines(n["log"], t_nb) for n in nbs}
    why_block = None
    if nbs and not (nb_alive_start and nb_alive_end):
        why_block = "neighbour: a loop was not running through the block"
    elif any(r[3] != 0 for ls in loads.values() for r in ls):
        why_block = "neighbour crash: a load step failed or was skipped (see nb-*.log.err)"
    runs = []
    for x in procs:
        row = read_row(x["out"])
        why = judge_run(row, x["rc"], s)
        want = parse_cpus(x["cpuset"])
        if why is None and x["affinity"] is not None and x["affinity"] != want:
            why = f"setup: copy ran on cpus {x['affinity']}, wanted {want}"
        r = {"run_id": x["run_id"], "cpuset": x["cpuset"], "affinity": x["affinity"], "rc": x["rc"], "invalid_reason": why, "valid": why is None}
        if row:
            for k in ("outcome", "exec_t0", "exec_t1", "wall_s", "cpu_s", "maxrss_mib", "foreign_cores_mean", "foreign_cores_max", "foreign_top", "throttle_ms",
                      "temp_start_c", "temp_end_c", "temp_max_c", "metrics", "engine_version"):
                r[k] = row.get(k)
            if row.get("exec_t0") and row.get("exec_t1"):
                r["run_s"] = row["exec_t1"] - row["exec_t0"]
        if why:
            try:
                r["stderr_tail"] = open(x["err"]).read()[-400:]
            except OSError:
                pass
        runs.append(r)
    foreign_all = (other_busy_s - nb_cpu_total) / max(win, 1e-6)      # cores of CPU on the cpus that run no copy, beyond the neighbour (a copy's own start-up and warm-up on its P core is not foreign)
    if why_block is None and foreign_all > s["foreign_max"]:
        why_block = f"foreign CPU {foreign_all:.2f} cores on the cpus that run no copy, beyond the neighbour (outside_mem {omem})"
    valid = why_block is None and all(r["valid"] for r in runs)
    return {"block": blk["id"], "arm": blk["arm"], "seq": blk["seq"], "extra": blk.get("extra", False), "t_start": t_start, "t_end": t_end, "window_s": win,
            "e_busy_cpu_s": busy_s, "e_busy_share": busy_share, "neighbour_cpu_s": nb_cpu_total if nbs else 0.0, "neighbour_cpu_s_by_slot": nb_cpu, "foreign_host_cores": foreign_all, "outside_mem": omem,
            "neighbour_loads": {str(k): [list(r) for r in v] for k, v in loads.items()}, "invalid_reason": why_block, "runs": runs, "valid": valid}


def load_records(path):
    out = []
    if os.path.exists(path):
        for ln in open(path):
            if ln.strip():
                out.append(json.loads(ln))
    return out


def cmd_run(s, work):
    paths = {"cli": env("KV_CLI"), "work": env("KV_WORK"), "data": env("KV_DATA"), "claim_cpus": env("HUMEM_HOST_CPUS"), "mem_gb": int(env("KV_MEM_GB")),
             "logs": os.path.join(work, "logs"), "nb_root": os.path.join(work, "nb"), "here": os.path.dirname(os.path.abspath(__file__))}
    os.makedirs(paths["logs"], exist_ok=True)
    os.makedirs(paths["nb_root"], exist_ok=True)
    os.sched_setaffinity(0, parse_cpus(paths["claim_cpus"]))
    cell_json = env("CELL_JSON")
    queue = json.load(open(os.path.join(work, "blocks.json")))
    rec_path = os.path.join(work, "blocks.jsonl")
    recs = load_records(rec_path)
    done = {r["block"] for r in recs}
    log = lambda m: print(time.strftime("%H:%M:%S"), m, flush=True)       # noqa: E731
    pending = [b for b in queue if b["id"] not in done]
    own_invalid = {}
    for r in recs:
        if not r["valid"]:
            own_invalid[r["arm"]] = own_invalid.get(r["arm"], 0) + 1
    first = True
    while pending:
        blk = pending.pop(0)
        if not first:
            time.sleep(s["gap"])
        first = False
        log(f"block {blk['id']} {blk['arm']} ({s['n_copies']} copies at once)")
        rec = run_block(blk, s, cell_json, paths)
        with open(rec_path, "a") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")
        times = [r["run_s"] for r in rec["runs"] if r.get("run_s")]
        sh = rec["e_busy_share"]
        log(f"  valid={rec['valid']} run times s: " + ", ".join(f"{t:.1f}" for t in times) + f"; E busy share {sh:.2f}, neighbour cpu s {rec['neighbour_cpu_s']:.0f}"
            + ("" if rec["valid"] else "  INVALID: " + "; ".join(sorted({r['invalid_reason'] for r in rec['runs'] if r['invalid_reason']} | ({rec['invalid_reason']} if rec["invalid_reason"] else set())))))
        if not rec["valid"]:
            own_invalid[blk["arm"]] = own_invalid.get(blk["arm"], 0) + 1
            if own_invalid[blk["arm"]] > s["extra_blocks_max"]:
                log(f"STOP: {s['extra_blocks_max'] + 1} invalid blocks of {blk['arm']}; reported, not repeated")
                pending = [b for b in pending if b["arm"] != blk["arm"]]
                continue
            pending.append({"id": f"X{blk['arm']}{own_invalid[blk['arm']]}", "arm": blk["arm"], "seq": 100 + own_invalid[blk["arm"]], "extra": True})
    return 0


# ---------------------------------------------------------------- analysis

def block_median_and_spread(times):
    m = statistics.fmean(times)
    sp = {"maxmin": max(times) / min(times), "cv": statistics.stdev(times) / m} if len(times) >= 2 else {"maxmin": None, "cv": None}
    return {"median": statistics.median(times), **sp}


def bootstrap_ratio_ci(loaded, quiet, n, seed):
    """95% CI of median(LOADED block medians) / median(QUIET block medians): each arm's blocks resampled with replacement, percentile interval."""
    rng = random.Random(seed)
    rs = []
    for _ in range(n):
        a = statistics.median(rng.choices(loaded, k=len(loaded)))
        b = statistics.median(rng.choices(quiet, k=len(quiet)))
        rs.append(a / b)
    rs.sort()
    return rs[int(0.025 * (n - 1))], rs[int(math.ceil(0.975 * (n - 1)))]


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def analyze(recs, s):
    out = {"rule": {"ratio": [s["ratio_lo"], s["ratio_hi"]], "ci_hi_max": s["ci_hi_max"], "nb_busy_min": s["nb_busy_min"], "quiet_busy_max": s["quiet_busy_max"]}, "arms": {}, "loaded": {}}
    for arm in ARMS:
        bl = [r for r in recs if r["arm"] == arm and r["valid"]]
        st = [block_median_and_spread([x["run_s"] for x in r["runs"]]) for r in bl]
        rows = sum(1 for r in bl for x in r["runs"] if x.get("run_s"))
        out["arms"][arm] = {"valid_blocks": len(bl), "invalid_blocks": sum(1 for r in recs if r["arm"] == arm and not r["valid"]), "rows": rows,
                            "block_medians_s": [x["median"] for x in st], "median_of_block_medians_s": med([x["median"] for x in st]),
                            "excess_median": med([None if x["maxmin"] is None else x["maxmin"] - 1 for x in st]), "cv_median": med([x["cv"] for x in st]),
                            "e_busy_share_median": med([r["e_busy_share"] for r in bl]), "e_busy_cpu_s_median": med([r["e_busy_cpu_s"] for r in bl]),
                            "neighbour_cpu_s_median": med([r["neighbour_cpu_s"] for r in bl])}
    q = out["arms"][ARMS[0]]
    out["rows_ok"] = all(out["arms"][a]["rows"] > 0 for a in ARMS)
    for arm in ARMS[1:]:
        l = out["arms"][arm]
        v = {"complete": q["valid_blocks"] >= s["blocks"] and l["valid_blocks"] >= s["blocks"]}
        if q["block_medians_s"] and l["block_medians_s"]:
            r = l["median_of_block_medians_s"] / q["median_of_block_medians_s"]
            lo, hi = bootstrap_ratio_ci(l["block_medians_s"], q["block_medians_s"], s["boot_n"], s["seed"])
            v.update({"ratio": r, "ci": [lo, hi], "pass_ratio": s["ratio_lo"] <= r <= s["ratio_hi"], "pass_ci": hi <= s["ci_hi_max"]})
        else:
            v.update({"ratio": None, "ci": None, "pass_ratio": False, "pass_ci": False})
        v["neighbour_ok"] = (l["e_busy_share_median"] is not None and l["e_busy_share_median"] >= s["nb_busy_min"]
                             and q["e_busy_share_median"] is not None and q["e_busy_share_median"] <= s["quiet_busy_max"])
        v["allowed"] = bool(v["complete"] and v["pass_ratio"] and v["pass_ci"] and v["neighbour_ok"])
        out["loaded"][arm] = v
    return out


def verdict_md(v):
    lines = ["| arm | valid blocks | rows | median of block medians (s) | median (max/min - 1) | median CV | median busy share of its cores | median busy cpu s | median neighbour cpu s |", "|---|---|---|---|---|---|---|---|---|"]
    f = lambda x, d=4: "-" if x is None else f"{x:.{d}f}"      # noqa: E731
    for arm in ARMS:
        a = v["arms"][arm]
        lines.append(f"| {arm} | {a['valid_blocks']} (invalid {a['invalid_blocks']}) | {a['rows']} | {f(a['median_of_block_medians_s'], 2)} | {f(a['excess_median'])} | {f(a['cv_median'])} | "
                     f"{f(a['e_busy_share_median'], 3)} | {f(a['e_busy_cpu_s_median'], 1)} | {f(a['neighbour_cpu_s_median'], 1)} |")
    lines += ["", "| arm / QUIET | ratio | 95% CI (bootstrap over blocks) | ratio within rule | CI upper bound within rule | complete | neighbour check | allowed |", "|---|---|---|---|---|---|---|---|"]
    for arm, x in v["loaded"].items():
        ci = x["ci"]
        lines.append(f"| {arm} | {f(x['ratio'], 4)} | {'-' if ci is None else f'{ci[0]:.4f} to {ci[1]:.4f}'} | {x['pass_ratio']} | {x['pass_ci']} | {x['complete']} | {x['neighbour_ok']} | {x['allowed']} |")
    lines += ["", f"Rows scored in every arm: {v['rows_ok']}"]
    for arm, x in v["loaded"].items():
        lines.append(f"Untimed work on the {arm} cores may run beside timed P-core cells: {x['allowed']}")
    return "\n".join(lines) + "\n"


def cmd_analyze(s, work):
    recs = load_records(os.path.join(work, "blocks.jsonl"))
    v = analyze(recs, s)
    json.dump(v, open(os.path.join(work, "verdict.json"), "w"), indent=1)
    open(os.path.join(work, "verdict.md"), "w").write(verdict_md(v))
    print(verdict_md(v))
    if not v["rows_ok"]:
        print("e_neighbour: an arm has no scored rows", file=sys.stderr)
        return 3
    return 0


# ---------------------------------------------------------------- selftest

def selftest():
    assert arm_order(2, ("Q", "E", "L")) == ["Q", "E", "L", "L", "E", "Q"] and len(arm_order(6, ("Q", "E", "L"))) == 18
    for n in (2, 6):
        o = arm_order(n, ("Q", "E", "L"))
        assert all(o.count(a) == n for a in "QEL")
    st = block_median_and_spread([10, 11, 12])
    assert abs(st["maxmin"] - 1.2) < 1e-9 and st["median"] == 11 and abs(st["cv"] - 1 / 11) < 1e-9
    assert block_median_and_spread([5.0])["maxmin"] is None
    s = {"blocks": 2, "boot_n": 500, "seed": 1, "ratio_lo": 0.98, "ratio_hi": 1.02, "ci_hi_max": 1.03, "nb_busy_min": 0.25, "quiet_busy_max": 0.05}
    A = ARMS

    def rec(arm, times, share, valid=True):
        return {"arm": arm, "valid": valid, "runs": [{"run_s": t} for t in times], "e_busy_share": share, "e_busy_cpu_s": share * 80, "neighbour_cpu_s": 0 if arm == A[0] else 40}
    def mk(t1, t2):
        return [rec(A[0], [10, 10.1], 0.01), rec(A[0], [10.05, 10.1], 0.01), rec(A[1], [10, 10.1], 0.5), rec(A[1], [10.05, 10.1], 0.5), rec(A[2], t1, 0.5), rec(A[2], t2, 0.5)]
    v = analyze(mk([10, 10.1], [10.05, 10.1]), s)
    assert v["loaded"][A[1]]["allowed"] and v["loaded"][A[2]]["allowed"] and abs(v["loaded"][A[2]]["ratio"] - 1.0) < 1e-9, v
    v = analyze(mk([10.5, 10.6], [10.55, 10.6]), s)
    assert v["loaded"][A[1]]["allowed"] and not v["loaded"][A[2]]["allowed"] and not v["loaded"][A[2]]["pass_ratio"]
    assert not analyze(mk([10, 10.1], [10.05, 10.1])[:5], s)["loaded"][A[2]]["allowed"]        # one arm has 1 valid block of 2: not complete
    lo, hi = bootstrap_ratio_ci([10.0, 10.2, 9.9, 10.1], [10.0, 10.1, 10.0, 9.9], 500, 1)
    assert lo <= hi
    assert judge_run(None, 137, {}).startswith("crash")
    ok = {"outcome": "answered", "exec_t0": 1.0, "exec_t1": 101.0, "foreign_cores_mean": 0.1, "throttle_ms": 500}
    lim = {"foreign_max": 0.5, "throttle_max": 0.01}
    assert judge_run(ok, 0, lim) is None and "foreign" in judge_run(dict(ok, foreign_cores_mean=0.9), 0, lim) and "throttle" in judge_run(dict(ok, throttle_ms=1500), 0, lim)
    assert parse_cpus("0,1") == [0, 1] and parse_cpus("4-7") == [4, 5, 6, 7]
    assert isinstance(outside_mem(), list)
    print("selftest ok")
    return 0


def main(argv):
    if len(argv) < 2 or argv[1] not in ("plan", "run", "analyze", "selftest"):
        print(__doc__)
        return 2
    if argv[1] == "selftest":
        return selftest()
    work = env("STUDY_WORK")
    os.makedirs(work, exist_ok=True)
    s = settings()
    if argv[1] == "plan":
        b = plan(s)
        json.dump(b, open(os.path.join(work, "blocks.json"), "w"), indent=1)
        print(f"{len(b)} blocks: " + " ".join(f"{x['id']}:{x['arm']}" for x in b))
        return 0
    return cmd_run(s, work) if argv[1] == "run" else cmd_analyze(s, work)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except Problem as e:
        print(f"e_neighbour: {e}", file=sys.stderr)
        sys.exit(2)
