"""Driver of concurrency-ladder-20261204 (run by run_ab.sh through uv; standard library only).

For every (workload, sweep, k) it runs REPS times, in a permuted order per repetition: k copies of one workload at the same time, each pinned with taskset to
its own cpu, after a cool-down gate; one row per run goes to OUT/rows.jsonl (resumable: a finished run is not repeated). The package temperature and the
frequency of every used cpu are sampled every SAMPLE_S seconds by a thread of this process. Exit: 0 done, 2 refused, 3 three failed runs in a row or
memory short, 4 the cpu layout is not the one config.env names.
"""
import glob
import json
import os
import random
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.environ


def env_f(name):
    return float(E[name])


def parse_cpulist(s):
    out = set()
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def siblings(cpu):
    with open(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list") as f:
        return parse_cpulist(f.read().strip())


def find_temp_file():
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            with open(os.path.join(d, "name")) as f:
                if f.read().strip() == E["TEMP_CHIP"]:
                    p = os.path.join(d, E["TEMP_INPUT"])
                    if os.path.exists(p):
                        return p
        except OSError:
            continue
    return None


TEMP_FILE = find_temp_file()


def temp_c():
    if TEMP_FILE is None:
        return None
    try:
        with open(TEMP_FILE) as f:
            return int(f.read().strip()) / 1000.0
    except (OSError, ValueError):
        return None


def freq_khz(cpu):
    try:
        with open(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def pkg_throttle(cpu):
    try:
        with open(f"/sys/devices/system/cpu/cpu{cpu}/thermal_throttle/package_throttle_count") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def mem_avail_gb():
    with open("/proc/meminfo") as f:
        for ln in f:
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) / 1048576.0
    return 0.0


class Sampler(threading.Thread):
    """One sample at start and then every SAMPLE_S seconds until stop(): package temperature, frequency of each used cpu, package throttle count."""

    def __init__(self, cpus, interval):
        super().__init__(daemon=True)
        self.cpus, self.interval, self.samples = cpus, interval, []
        self._stop_ev = threading.Event()

    def run(self):
        while True:
            self.samples.append({"t": time.time(), "temp_c": temp_c(), "freq_khz": {str(c): freq_khz(c) for c in self.cpus}, "pkg_throttle": pkg_throttle(self.cpus[0])})
            if self._stop_ev.wait(self.interval):
                return

    def stop(self):
        self._stop_ev.set()
        self.join()
        self.samples.append({"t": time.time(), "temp_c": temp_c(), "freq_khz": {str(c): freq_khz(c) for c in self.cpus}, "pkg_throttle": pkg_throttle(self.cpus[0])})


def cool_down(min_s, cap_s, gate_c):
    """Wait min_s, then until the package is below gate_c or cap_s have passed since the start. Returns (waited_s, temp, gate_ok)."""
    t0 = time.time()
    time.sleep(min_s)
    while True:
        t = temp_c()
        waited = time.time() - t0
        if t is None or t < gate_c:
            return waited, t, True
        if waited >= cap_s:
            return waited, t, False
        time.sleep(2)


def sweep_cpus(name, allowed):
    order = [int(x) for x in E[f"SWEEP_ORDER_{name}"].split()]
    keep = [c for c in order if c in allowed]
    if name == "ht":
        # copies on hyperthread siblings: consecutive cpus of the order must be sibling pairs, else the layout is not the one the config names
        for c in keep:
            if len(siblings(c)) < 2:
                sys.exit(f"driver.py: sweep ht needs hyperthread siblings, cpu {c} has none (HOST={E['HOST']}); exiting")
    else:
        for c in keep:
            sib = siblings(c) - {c}
            if sib & set(keep):
                sys.exit(f"driver.py: sweep {name}: cpu {c} shares a core with {sorted(sib & set(keep))}; the layout differs from config.env (HOST={E['HOST']}); exiting")
    return keep


def build_units(phase, allowed):
    smoke = phase == "smoke"
    sweeps = E["PHASE_LADDER_E_SWEEPS"].split() if phase == "ladder-e" else E["PHASE_LADDER_SWEEPS"].split()
    if phase == "ladder-e" and not E.get("PHASE_LADDER_E_SWEEPS"):
        sys.exit("driver.py: phase ladder-e exists only on the mini (HOST=mini)")
    ks = [int(x) for x in (E["SMOKE_KS"] if smoke else E["KS"]).split()]
    wls = (E.get("WORKLOADS") or (E["SMOKE_WORKLOADS"] if smoke else "w1 w2 w3 w4")).split()
    units, notes = [], []
    for sw in sweeps:
        cpus = sweep_cpus(sw, allowed)
        for w in wls:
            for k in ks:
                if k > len(cpus):
                    notes.append(f"skipped {w} {sw} k={k}: only {len(cpus)} allowed cpus in the sweep order ({' '.join(map(str, cpus))})")
                    continue
                units.append((w, sw, k, cpus[:k]))
    return units, notes


SCRIPTS = {"w1": "w1_sqlite.py", "w2": "w2_stream.py", "w3": "w3_topk.py", "w4": "w4_fsync.py"}


def workload_args(w, smoke):
    if w == "w1":
        return ["--rows", E["SMOKE_W1_ROWS"] if smoke else E["W1_ROWS"], "--seed", E["SEED"]]
    if w == "w2":
        return ["--mib", E["SMOKE_W2_MIB"] if smoke else E["W2_MIB"], "--chunk_mib", E["W2_CHUNK_MIB"]]
    if w == "w3":
        return ["--rows", E["SMOKE_W3_ROWS"] if smoke else E["W3_ROWS"], "--dim", E["W3_DIM"], "--topk", E["W3_TOPK"], "--seed", E["SEED"]]
    return ["--dir", E["W4_DIR"], "--rec", E["W4_REC_BYTES"]]


def summarise(samples, t_from, t_to, cpus):
    inw = [s for s in samples if t_from <= s["t"] <= t_to]
    temps = [s["temp_c"] for s in inw if s["temp_c"] is not None]
    per_cpu = {}
    for c in cpus:
        v = [s["freq_khz"][str(c)] for s in inw if s["freq_khz"].get(str(c)) is not None]
        per_cpu[str(c)] = sum(v) / len(v) / 1000.0 if v else None
    vals = [v for v in per_cpu.values() if v is not None]
    th = [s["pkg_throttle"] for s in samples if s["pkg_throttle"] is not None]
    temps_sorted = sorted(temps)
    return {
        "n_samples": len(inw),
        "temp_max_c": max(temps) if temps else None,
        "temp_med_c": temps_sorted[len(temps_sorted) // 2] if temps else None,
        "freq_mean_mhz": sum(vals) / len(vals) if vals else None,
        "freq_by_cpu_mhz": per_cpu,
        "pkg_throttle_delta": (th[-1] - th[0]) if len(th) >= 2 else None,
    }


def run_one(unit, rep, pos, out, smoke, gate):
    w, sw, k, cpus = unit
    runid = f"{w}-{sw}-k{k}-r{rep}"
    raw = os.path.join(out, "raw", runid)
    os.makedirs(raw, exist_ok=True)
    sync = os.path.join(raw, "sync")
    os.makedirs(sync, exist_ok=True)
    for f in glob.glob(os.path.join(sync, "*")):
        os.unlink(f)
    warm, dur, win = [float(E[("SMOKE_" if smoke else "") + n]) for n in ("WARM_S", "DUR_S", "WIN_S")]
    cool_min, cool_cap = float(E["SMOKE_COOL_MIN_S" if smoke else "COOL_MIN_S"]), float(E["SMOKE_COOL_CAP_S" if smoke else "COOL_CAP_S"])
    per = dict(kv.split("=") for kv in E["MEM_PER_COPY_GB"].split())
    need = k * float(per[w]) * (0.3 if smoke else 1.0)
    waited, t_before, gate_ok = cool_down(cool_min, cool_cap, gate)
    avail = mem_avail_gb()
    if avail - need < float(E["MEM_FLOOR_GB"]):
        print(f"driver.py: {runid}: MemAvailable {avail:.1f} GB, copies need about {need:.1f} GB, floor {E['MEM_FLOOR_GB']} GB: refused", flush=True)
        sys.exit(3)
    procs = []
    for i, cpu in enumerate(cpus):
        cmd = ["taskset", "-c", str(cpu), "uv", "run", "--no-project", "--quiet", "--python", E["PYV"], "--with", f"numpy=={E['NUMPY']}", "python",
               os.path.join(HERE, SCRIPTS[w]), "--id", str(i), "--sync", sync, "--warm", str(warm), "--dur", str(dur), "--win", str(win),
               "--out", os.path.join(raw, f"copy{i}.json")] + workload_args(w, smoke)
        procs.append(subprocess.Popen(cmd, stdout=open(os.path.join(raw, f"copy{i}.out"), "w"), stderr=open(os.path.join(raw, f"copy{i}.err"), "w"), cwd=HERE))
    row = {"study": "concurrency-ladder-20261204", "host": E["HOST"], "phase": E["PHASE"], "scale": "smoke" if smoke else "full", "workload": w,
           "sweep": sw, "k": k, "rep": rep, "pos": pos, "unit": f"{w}-{sw}-k{k}", "cpus": cpus, "cool_wait_s": round(waited, 1), "temp_before_c": t_before,
           "gate_c": gate, "gate_ok": gate_ok, "mem_avail_gb_before": round(avail, 2), "warm_s": warm, "dur_s": dur, "win_s": win, "ok": False}
    sampler = None
    samples = []
    try:
        deadline = time.time() + 300
        while time.time() < deadline:
            ready = len(glob.glob(os.path.join(sync, "ready.*")))
            if ready == k:
                break
            if any(p.poll() is not None for p in procs):
                break
            time.sleep(0.1)
        else:
            row["error"] = "copies not ready in 300 s"
        if len(glob.glob(os.path.join(sync, "ready.*"))) == k and "error" not in row:
            t0 = time.time() + 1.0
            with open(os.path.join(sync, "go.tmp"), "w") as f:
                f.write(repr(t0))
            os.replace(os.path.join(sync, "go.tmp"), os.path.join(sync, "go"))
            sampler = Sampler(cpus, float(E["SAMPLE_S"]))
            sampler.start()
            end_by = t0 + warm + dur + 120
            for p in procs:
                try:
                    p.wait(timeout=max(1.0, end_by - time.time()))
                except subprocess.TimeoutExpired:
                    row["error"] = "copy still running 120 s after the end"
                    break
            sampler.stop()
            samples = sampler.samples
            sampler = None
        else:
            row.setdefault("error", "a copy exited before it was ready")
    finally:
        if sampler is not None:
            sampler.stop()
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
    copies = []
    for i in range(k):
        try:
            with open(os.path.join(raw, f"copy{i}.json")) as f:
                r = json.load(f)
            copies.append({x: r[x] for x in ("copy", "cpus", "threads", "ops", "ops_per_s", "units_per_s", "unit", "p50_us", "p99_us", "max_us",
                                              "win_ops_min", "win_ops_max", "win_p99_us_median", "start_epoch", "measured_s")})
        except (OSError, ValueError, KeyError):
            row.setdefault("error", f"copy {i} wrote no result (see {raw}/copy{i}.err)")
    row["copies"] = copies
    if len(copies) == k and all(c["ops"] > 0 for c in copies):
        row["ok"] = True
        row.pop("error", None)
    if copies and samples:
        t_from = min(c["start_epoch"] for c in copies) + warm
        row.update(summarise(samples, t_from, t_from + dur, cpus))
        with open(os.path.join(raw, "samples.json"), "w") as f:
            json.dump(samples, f)
    return row


def main():
    out = E["OUT"]
    phase = out
    E["PHASE"] = phase
    smoke = phase == "smoke"
    allowed = parse_cpulist(open("/proc/self/status").read().split("Cpus_allowed_list:")[1].split("\n")[0].strip())
    units, notes = build_units(phase, allowed)
    for n in notes:
        print(n, flush=True)
    reps = int(E["REPS"])
    rows_path = os.path.join(out, "rows.jsonl")
    done = set()
    if os.path.exists(rows_path):
        with open(rows_path) as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("ok"):
                    done.add((r["unit"], r["rep"]))
    gate = float(E["GATE_C"])
    print(f"host {E['HOST']} phase {phase} units {len(units)} reps {reps} runs {len(units) * reps} allowed {sorted(allowed)} temp_file {TEMP_FILE}", flush=True)
    fails = 0
    for rep in range(reps):
        order = list(units)
        random.Random(f"{E['SEED']}-{phase}-{rep}").shuffle(order)
        for pos, unit in enumerate(order):
            uid = f"{unit[0]}-{unit[1]}-k{unit[2]}"
            if (uid, rep) in done:
                continue
            row = run_one(unit, rep, pos, out, smoke, gate)
            with open(rows_path, "a") as f:
                f.write(json.dumps(row) + "\n")
            st = "ok" if row["ok"] else "FAILED " + str(row.get("error"))
            tp = [c["units_per_s"] for c in row["copies"]]
            print(f"rep {rep} pos {pos} {uid}: {st} median per-copy {sorted(tp)[len(tp) // 2] if tp else None} {row['copies'][0]['unit'] if row['copies'] else ''}/s temp_max {row.get('temp_max_c')} gate_ok {row['gate_ok']}", flush=True)
            fails = 0 if row["ok"] else fails + 1
            if fails >= 3:
                print("driver.py: three runs in a row failed", flush=True)
                sys.exit(3)
    print("done", flush=True)


if __name__ == "__main__":
    main()
