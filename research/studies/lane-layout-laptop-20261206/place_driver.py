"""Driver of lane-layout-laptop-20261206 (run by run_ab.sh through uv; standard library only; derived from the driver of lane-layout-20261205).

One cell per claim (OUT=w1, w2, w3 or io (one cell over the placements); OUT=disk runs the two fsync cells on two cpus; OUT=smoke is a rehearsal). For every placement of the host (config.env: slots
of cpus, one copy of the cell on every cpu of a slot) one ROUND has these runs, and all runs of all placements of a round go in a seeded shuffle:
  alone <slot>   only that slot runs (one run per slot)
  aa             the A/A slot runs alone a second time (same cpus, same cell: the noise of the alone figure)
  all            every slot runs at once
Each run: cool-down gate, copies pinned with taskset to one cpu each, barrier, warm-up, measurement (the ladder's protocol, lcommon.py), sampler of the
package temperature, the frequency and the throttle counter, and the busy share of every cpu the run does not use (foreign load).
The claim is the host's solo lane, so the driver widens its own affinity to the cpus the placements name (the solo lane holds fewer cpus than a layout
with bulk slots uses; the claim has the host to itself) and runs on DRIVER_CPU. Exit: 0 done, 2 refused, 3 three failed runs in a row or memory short,
4 the cpus cannot be used as named.
OUT=l-smoke, l-w1, l-w2, l-w3, l-io (laptop only): one cell over the placement set PLACES_L of config.env (CTL: today's layout; C4: four compare lanes, no solo lane). The claim waits until no other job unit of the host runs (wait_for_host) and refuses a run during which one started.
OUT=sys (the system-cores variants): S keeps the system cpus free of bulk copies, M lets them run there too; the bulk filler is a CPU job or a disk job; every run
also records the age of the Worker heartbeat file (every 5 s) and of the Tower's own view of it (every 20 s, /health) so the daemons are judged too.
"""
import datetime
import glob
import json
import os
import random
import subprocess
import sys
import threading
import time
import urllib.request
import re

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.environ


def parse_cpulist(s):
    out = set()
    for part in s.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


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


def proc_stat():
    """{cpu: (busy_jiffies, total_jiffies)} from /proc/stat."""
    out = {}
    with open("/proc/stat") as f:
        for ln in f:
            if ln.startswith("cpu") and ln[3].isdigit():
                p = ln.split()
                v = [int(x) for x in p[1:9]]
                idle = v[3] + v[4]
                out[int(p[0][3:])] = (sum(v) - idle, sum(v))
    return out


class Sampler(threading.Thread):
    def __init__(self, cpus, interval):
        super().__init__(daemon=True)
        self.cpus, self.interval, self.samples = cpus, interval, []
        self._stop_ev = threading.Event()
        self.stat0 = proc_stat()
        self.stat1 = None

    def _one(self):
        return {"t": time.time(), "temp_c": temp_c(), "freq_khz": {str(c): freq_khz(c) for c in self.cpus}, "pkg_throttle": pkg_throttle(self.cpus[0])}

    def run(self):
        while True:
            self.samples.append(self._one())
            if self._stop_ev.wait(self.interval):
                return

    def stop(self):
        self._stop_ev.set()
        self.join()
        self.samples.append(self._one())
        self.stat1 = proc_stat()


def hb_age_s():
    """Age in seconds of the Worker's own heartbeat snapshot (taken_at), or None."""
    try:
        with open(E["HB_FILE"]) as f:
            ta = json.load(f)["taken_at"]
        return time.time() - datetime.datetime.fromisoformat(ta).timestamp()
    except (OSError, ValueError, KeyError):
        return None


def tower_age_min():
    """Age in whole minutes of this host's host-worker snapshot as the Tower's /health page shows it ('N min ago'), or None."""
    try:
        with urllib.request.urlopen(E["TOWER_HEALTH_URL"], timeout=5) as r:
            h = r.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return None
    for m in re.finditer(r'<tr><td data-role="key".*?</tr>', h, re.S):
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", m.group(0)))
        t = re.sub(r"\|+", "|", t).replace("|-", "-").replace("-|", "-")
        if f"host-worker-{E['HOST']}.json" in t.replace("|", ""):
            mm = re.search(r"(\d+) min ago", t)
            if mm:
                return int(mm.group(1))
            return 0 if "just now" in t or " s ago" in t or "sec" in t else None
    return None


class DaemonProbe(threading.Thread):
    """Every 5 s the age of the Worker's heartbeat file, every 20 s the Tower's own view of it: the daemons' side of the bulk-on-system-cores variants."""

    def __init__(self):
        super().__init__(daemon=True)
        self.hb, self.tw = [], []
        self._stop_ev = threading.Event()

    def run(self):
        n = 0
        while True:
            a = hb_age_s()
            if a is not None:
                self.hb.append(a)
            if n % 4 == 0:
                w = tower_age_min()
                if w is not None:
                    self.tw.append(w)
            n += 1
            if self._stop_ev.wait(5.0):
                return

    def stop(self):
        self._stop_ev.set()
        self.join()

    def summary(self):
        late = float(E["HB_LATE_S"])
        return {"hb_n": len(self.hb), "hb_age_max_s": round(max(self.hb), 1) if self.hb else None, "hb_late_n": sum(1 for x in self.hb if x > late),
                "tower_n": len(self.tw), "tower_age_max_min": max(self.tw) if self.tw else None,
                "tower_stale_n": sum(1 for x in self.tw if x >= int(E["TOWER_STALE_MIN"]))}


def foreign_busy(s0, s1, used, ignore):
    """Busy share (0..1) per cpu of the cpus this run does not use (and that are not the driver's), over the sampler's span."""
    out = {}
    for c, (b0, t0) in s0.items():
        if c in used or c in ignore or c not in s1:
            continue
        b1, t1 = s1[c]
        out[str(c)] = round((b1 - b0) / (t1 - t0), 3) if t1 > t0 else None
    return out


def own_unit():
    """The systemd unit this process runs in (the Worker starts every job as its own unit), or None."""
    try:
        with open("/proc/self/cgroup") as f:
            for ln in f:
                m = re.search(r"([^/]+\.service)\s*$", ln.strip())
                if m:
                    return m.group(1)
    except OSError:
        pass
    return None


def other_units():
    """Names of the running job units of the Worker (humem-job-*) other than this one. The Worker does not give one job the whole host (humem-ops#780), so the study checks it itself."""
    if E.get("STUDY_DRY") == "1":
        return []
    r = subprocess.run(["systemctl", "--user", "list-units", "humem-job-*", "--no-legend", "--plain", "--all"], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"place_driver.py: systemctl --user list-units failed ({r.returncode}): {r.stderr.strip()}", flush=True)
        sys.exit(4)
    me = own_unit()
    out = []
    for ln in r.stdout.splitlines():
        p = ln.split()
        if len(p) >= 4 and p[2] == "active" and p[0] != me:
            out.append(p[0])
    return sorted(out)


def wait_for_host(label):
    """Poll every 30 s until no other job unit runs; give up after HOST_WAIT_S (exit 3). Returns the seconds waited."""
    t0 = time.time()
    last = None
    while True:
        u = other_units()
        if not u:
            return round(time.time() - t0, 1)
        if time.time() - t0 > float(E["HOST_WAIT_S"]):
            print(f"place_driver.py: {label}: other job units still run after {E['HOST_WAIT_S']} s: {u}", flush=True)
            sys.exit(3)
        if u != last:
            print(f"place_driver.py: {label}: waiting for the host, other job units: {u}", flush=True)
            last = u
        time.sleep(30)


def cool_down(min_s, cap_s, gate_c):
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


def summarise(samples, t_from, t_to, cpus):
    inw = [s for s in samples if t_from <= s["t"] <= t_to]
    temps = sorted(s["temp_c"] for s in inw if s["temp_c"] is not None)
    per_cpu = {}
    for c in cpus:
        v = [s["freq_khz"][str(c)] for s in inw if s["freq_khz"].get(str(c)) is not None]
        per_cpu[str(c)] = sum(v) / len(v) / 1000.0 if v else None
    vals = [v for v in per_cpu.values() if v is not None]
    th = [s["pkg_throttle"] for s in samples if s["pkg_throttle"] is not None]
    return {"n_samples": len(inw), "temp_max_c": temps[-1] if temps else None, "temp_med_c": temps[len(temps) // 2] if temps else None,
            "freq_mean_mhz": sum(vals) / len(vals) if vals else None, "pkg_throttle_delta": (th[-1] - th[0]) if len(th) >= 2 else None}


def med(v):
    v = sorted(x for x in v if x is not None)
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2 if v else None


SCRIPTS = {"w1": "w1_sqlite.py", "w2": "w2_stream.py", "w3": "w3_topk.py", "w4s": "w4_fsync.py", "w4l": "w4_fsync.py", "w4i": "w4_fsync.py"}


def cell_args(cell, smoke):
    if cell == "w1":
        return ["--rows", E["SMOKE_W1_ROWS"] if smoke else E["W1_ROWS"], "--seed", E["SEED"]]
    if cell == "w2":
        return ["--mib", E["W2_MIB"], "--chunk_mib", E["W2_CHUNK_MIB"]]
    if cell == "w3":
        return ["--rows", E["W3_ROWS"], "--dim", E["W3_DIM"], "--topk", E["W3_TOPK"], "--seed", E["SEED"]]
    return ["--dir", E["W4_DIR"], "--rec", E["W4L_REC_BYTES" if cell == "w4l" else "W4S_REC_BYTES"]]


def parse_slots(spec, cell):
    """'solo=4,5 bulk=12,13@w4i' -> [(slot, [cpus], cell)]; a slot without @ runs the run's own cell."""
    slots = []
    for tok in spec.split():
        s, c = tok.split("=")
        sc = cell
        if "@" in c:
            c, sc = c.split("@")
        slots.append((s, sorted(parse_cpulist(c)), sc))
    return slots


def placements(cells):
    """{cell: {placement: [(slot, [cpus]), ...]}}: the host's placements for a compute cell, the disk plan D (two copies on two cpus) for the fsync cells."""
    out = {}
    for cell in cells:
        if cell in ("w4s", "w4l"):
            out[cell] = {"D": [("a", [int(E["DISK_A"])], cell), ("b", [int(E["DISK_B"])], cell)]}
        elif cell == "sys":
            out[cell] = {name: parse_slots(E[f"SYS_{name}"], "w1") for name in E["SYS_PLACES"].split()}
        else:
            pl = {}
            for name in E["PLACES_L"].split():
                pl[name] = parse_slots(E[f"PLACE_L_{name}"], cell)
            out[cell] = pl
    return out


def run_one(cell, pname, kind, slotname, slots, rep, pos, out, smoke, gate, driver_cpu, ignore):
    if kind == "alone":
        active = [x for x in slots if x[0] == slotname]
    elif kind == "aa":
        active = [x for x in slots if x[0] == slots[0][0]]
    else:
        active = list(slots)
    runid = f"{cell}-{pname}-{kind}" + (f"-{slotname}" if kind == "alone" else "") + f"-r{rep}"
    raw = os.path.join(out, "raw", runid)
    os.makedirs(raw, exist_ok=True)
    sync = os.path.join(raw, "sync")
    os.makedirs(sync, exist_ok=True)
    for f in glob.glob(os.path.join(sync, "*")):
        os.unlink(f)
    warm, dur, win = [float(E[("SMOKE_" if smoke else "") + n]) for n in ("WARM_S", "DUR_S", "WIN_S")]
    cool_min, cool_cap = float(E["SMOKE_COOL_MIN_S" if smoke else "COOL_MIN_S"]), float(E["SMOKE_COOL_CAP_S" if smoke else "COOL_CAP_S"])
    per = dict(kv.split("=") for kv in E["MEM_PER_COPY_GB"].split())
    need = sum(len(c) * float(per[sc]) for _, c, sc in active) * (0.3 if smoke else 1.0)
    host_wait = wait_for_host(runid)
    waited, t_before, gate_ok = cool_down(cool_min, cool_cap, gate)
    avail = mem_avail_gb()
    if avail - need < float(E["MEM_FLOOR_GB"]):
        print(f"place_driver.py: {runid}: MemAvailable {avail:.1f} GB, copies need about {need:.1f} GB, floor {E['MEM_FLOOR_GB']} GB: refused", flush=True)
        sys.exit(3)
    copies_spec = []
    for s, cpus, sc in active:
        for c in cpus:
            copies_spec.append((len(copies_spec), s, c, sc))
    procs = []
    for i, s, cpu, sc in copies_spec:
        cmd = ["taskset", "-c", str(cpu)] + (["nice", "-n", E["BULK_NICE"]] if s == "bulk" else []) + ["uv", "run", "--no-project", "--quiet", "--python", E["PYV"], "--with", f"numpy=={E['NUMPY']}", "python",
               os.path.join(HERE, SCRIPTS[sc]), "--id", str(i), "--sync", sync, "--warm", str(warm), "--dur", str(dur), "--win", str(win),
               "--out", os.path.join(raw, f"copy{i}.json")] + cell_args(sc, smoke)
        procs.append(subprocess.Popen(cmd, stdout=open(os.path.join(raw, f"copy{i}.out"), "w"), stderr=open(os.path.join(raw, f"copy{i}.err"), "w"), cwd=HERE))
    used = sorted(c for _, _, c, _ in copies_spec)
    row = {"study": "lane-layout-laptop-20261206", "host": E["HOST"], "phase": E["PHASE"], "scale": "smoke" if smoke else "full", "cell": cell, "slot_cells": {s: sc for s, _, sc in slots}, "placement": pname,
           "kind": kind, "slot": slotname if kind == "alone" else None, "rep": rep, "pos": pos, "run": runid, "cpus": used, "cool_wait_s": round(waited, 1), "host_wait_s": host_wait,
           "temp_before_c": t_before, "gate_c": gate, "gate_ok": gate_ok, "mem_avail_gb_before": round(avail, 2), "warm_s": warm, "dur_s": dur, "ok": False}
    sampler = None
    samples = []
    k = len(procs)
    try:
        deadline = time.time() + 300
        while time.time() < deadline:
            if len(glob.glob(os.path.join(sync, "ready.*"))) == k:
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
            sampler = Sampler(used, float(E["SAMPLE_S"]))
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
            row["foreign_busy"] = foreign_busy(sampler.stat0, sampler.stat1, set(used), ignore)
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
    slot_rows = {}
    good = True
    units_after = other_units()
    row["other_units_after"] = units_after
    if units_after:
        row["error"] = f"another job unit ran beside the study: {units_after}"
        good = False
    for i, s, cpu, _sc in copies_spec:
        try:
            with open(os.path.join(raw, f"copy{i}.json")) as f:
                r = json.load(f)
            if r["cpus"] != [cpu]:
                row.setdefault("error", f"copy {i} ran with cpus {r['cpus']}, not [{cpu}]")
                good = False
            slot_rows.setdefault(s, []).append({"cpu": cpu, "units_per_s": r["units_per_s"], "unit": r["unit"], "p50_us": r["p50_us"], "p99_us": r["p99_us"],
                                                "ops": r["ops"], "start_epoch": r["start_epoch"], "win_ops_min": r["win_ops_min"], "win_ops_max": r["win_ops_max"]})
        except (OSError, ValueError, KeyError):
            row.setdefault("error", f"copy {i} wrote no result (see {raw}/copy{i}.err)")
            good = False
    row["slots"] = {s: {"cpus": [x["cpu"] for x in v], "per_copy": [x["units_per_s"] for x in v], "median": med([x["units_per_s"] for x in v]),
                        "min": min(x["units_per_s"] for x in v), "p50_us": med([x["p50_us"] for x in v]), "p99_us": med([x["p99_us"] for x in v]),
                        "unit": v[0]["unit"]} for s, v in slot_rows.items()}
    if good and len(copies_spec) == sum(len(v) for v in slot_rows.values()) and all(x["ops"] > 0 for v in slot_rows.values() for x in v):
        row["ok"] = True
        row.pop("error", None)
    if slot_rows and samples:
        t_from = min(x["start_epoch"] for v in slot_rows.values() for x in v) + warm
        row.update(summarise(samples, t_from, t_from + dur, used))
        with open(os.path.join(raw, "samples.json"), "w") as f:
            json.dump(samples, f)
    return row


def main():
    out = E["OUT"]
    E["PHASE"] = out
    smoke = out == "l-smoke"
    cells = {"l-smoke": ["w1", "w4i"], "l-w1": ["w1"], "l-w2": ["w2"], "l-w3": ["w3"], "l-io": ["w4i"]}[out]
    if "PLACES_L" not in E:
        print(f"place_driver.py: OUT={out} needs PLACES_L, which config.env defines for the laptop only (HOST={E['HOST']})", flush=True)
        sys.exit(2)
    plan = placements(cells)
    need_cpus = set()
    for cell in cells:
        for sl in plan[cell].values():
            for _, c, _sc in sl:
                need_cpus.update(c)
    driver_cpu = int(E["DRIVER_CPU"])
    before = sorted(os.sched_getaffinity(0))
    try:
        os.sched_setaffinity(0, need_cpus | {driver_cpu})
        os.sched_setaffinity(0, {driver_cpu})
    except OSError as e:
        print(f"place_driver.py: cannot use cpus {sorted(need_cpus | {driver_cpu})} from affinity {before}: {e}", flush=True)
        sys.exit(4)
    # the children are started by taskset, which needs the same right: prove it once with the widest set
    probe = subprocess.run(["taskset", "-c", ",".join(map(str, sorted(need_cpus))), "true"], capture_output=True, text=True)
    if probe.returncode != 0:
        print(f"place_driver.py: taskset cannot use cpus {sorted(need_cpus)}: {probe.stderr.strip()}", flush=True)
        sys.exit(4)
    ignore = {driver_cpu}
    print(f"host {E['HOST']} out {out} affinity before {before}, driver on {driver_cpu}, cells {cells}, placements {[(c, list(plan[c])) for c in cells]}", flush=True)
    reps = int(E["SMOKE_REPS"] if smoke else E["REPS"])
    gate = float(E["GATE_C"])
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
                    done.add(r["run"])
    units = []
    for cell in cells:
        for pname, slots in plan[cell].items():
            full = cell != "sys" or pname == E["SYS_REF"]
            for rep in range(reps):
                for s, _, _ in slots:
                    if full or s == "bulk":
                        units.append((rep, cell, pname, "alone", s, slots))
                if full:
                    units.append((rep, cell, pname, "aa", None, slots))
                units.append((rep, cell, pname, "all", None, slots))
    print(f"runs {len(units)} rounds {reps}", flush=True)
    fails = 0
    for rep in range(reps):
        order = [u for u in units if u[0] == rep]
        random.Random(f"{E['SEED']}-{out}-{rep}").shuffle(order)
        for pos, (_, cell, pname, kind, slot, slots) in enumerate(order):
            rid = f"{cell}-{pname}-{kind}" + (f"-{slot}" if kind == "alone" else "") + f"-r{rep}"
            if rid in done:
                continue
            row = run_one(cell, pname, kind, slot, slots, rep, pos, out, smoke, gate, driver_cpu, ignore)
            with open(rows_path, "a") as f:
                f.write(json.dumps(row) + "\n")
            st = "ok" if row["ok"] else "FAILED " + str(row.get("error"))
            meds = {s: round(v["median"], 1) for s, v in row["slots"].items()}
            print(f"rep {rep} pos {pos} {rid}: {st} {meds} temp_max {row.get('temp_max_c')} gate_ok {row['gate_ok']}", flush=True)
            fails = 0 if row["ok"] else fails + 1
            if fails >= 3:
                print("place_driver.py: three runs in a row failed", flush=True)
                sys.exit(3)
    print("done", flush=True)


if __name__ == "__main__":
    main()
