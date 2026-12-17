#!/usr/bin/env python3
"""Helper of the kit eload_ab (humemai/mmdbbench#742): core sets, one measured run, the verdict.

  eab.py sets [--limit N]            print `P=<cpus> E=<cpus>` from /sys/devices/cpu_core/cpus and cpu_atom/cpus (limit: the first N of each, smoke)
  eab.py run --arm A|B --cell ID --out REC.jsonl --samples FILE --pcpus P --ecpus E --rows ROWS --backend B --workload W [--load-cmd CMD ...] -- CMD...
  eab.py analyze --records REC.jsonl [--records ...] --out DIR

A run: cool down to COOL_MAX_C (the package temperature, hwmon coretemp), record that start temperature, start the E-core load for arm B and let it warm up,
run CMD pinned by the caller, read the throttle counter and the P and E busy shares from /proc/stat around the cell, kill the load, write one JSON line.
"""

import argparse
import glob
import json
import os
import signal
import subprocess
import sys
import time


def cpulist(text):
    out = []
    for part in text.strip().split(","):
        if not part:
            continue
        a, _, b = part.partition("-")
        out.extend(range(int(a), int(b or a) + 1))
    return out


def fmt(cpus):
    """The cpus as ranges (0-3,8): the form taskset, the harness and the Worker read."""
    out, i = [], 0
    cpus = sorted(cpus)
    while i < len(cpus):
        j = i
        while j + 1 < len(cpus) and cpus[j + 1] == cpus[j] + 1:
            j += 1
        out.append(str(cpus[i]) if i == j else f"{cpus[i]}-{cpus[j]}")
        i = j + 1
    return ",".join(out)


def core_sets(limit=0):
    p = cpulist(open("/sys/devices/cpu_core/cpus").read())
    e = cpulist(open("/sys/devices/cpu_atom/cpus").read())
    if limit:
        p, e = p[:limit], e[:limit]
    return p, e


def pkg_temp():
    for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            if open(h + "/name").read().strip() != "coretemp":
                continue
            for lab in glob.glob(h + "/temp*_label"):
                if open(lab).read().strip().startswith("Package"):
                    return int(open(lab.replace("_label", "_input")).read()) / 1000.0
        except OSError:
            continue
    return None


def last_sample(path):
    """The last complete JSON line of the Worker's live samples file, or None."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 65536))
            lines = f.read().decode(errors="replace").splitlines()
    except OSError:
        return None
    for ln in reversed(lines):
        try:
            return json.loads(ln)
        except ValueError:
            continue
    return None


def sample_after(path, t, wait_s=100):
    """The first sample with a time at or after t (the Worker writes about one a minute), waiting up to wait_s; the latest one if none came."""
    end = time.time() + wait_s
    while True:
        s = last_sample(path)
        if s and s.get("t", 0) >= t:
            return s
        if time.time() > end:
            return s
        time.sleep(2)


def proc_stat():
    out = {}
    for ln in open("/proc/stat"):
        if ln.startswith("cpu") and ln[3].isdigit():
            f = ln.split()
            v = [int(x) for x in f[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            out[int(f[0][3:])] = (sum(v[:8]), idle)
    return out


def busy(a, b, cpus):
    tot = sum(b[c][0] - a[c][0] for c in cpus)
    idl = sum(b[c][1] - a[c][1] for c in cpus)
    return (1.0 - idl / tot) if tot > 0 else None


def cool(max_c, timeout_s):
    t0 = time.time()
    while True:
        t = pkg_temp()
        if t is None or t <= max_c:
            return t, False
        if time.time() - t0 > timeout_s:
            return t, True
        time.sleep(5)


def read_rows(path):
    try:
        return [json.loads(x) for x in open(path) if x.strip()]
    except OSError:
        return []


def cmd_run(a):
    pc, ec = cpulist(a.pcpus), cpulist(a.ecpus)
    if set(pc) & set(ec):
        print("refused: P and E core sets overlap", file=sys.stderr)
        return 2
    s0 = last_sample(a.samples)
    if s0 is None:
        print(f"no sample in {a.samples}: a timed run never starts without a heat check", file=sys.stderr)
        return 2
    n_rows = len(read_rows(a.rows))
    start_c, cool_timeout = cool(a.cool_max_c, a.cool_timeout_s)
    load = None
    if a.arm == "B":
        load = subprocess.Popen(
            ["taskset", "-c", a.ecpus, "nice", "-n", str(a.load_nice), "bash", "-c", a.load_cmd],
            start_new_session=True,
            stdout=open(a.out + ".load.log", "ab"),
            stderr=subprocess.STDOUT,
        )
        time.sleep(a.load_warm_s)
        if load.poll() is not None:
            print("the E-core load died during warm-up", file=sys.stderr)
            return 3
    s_start = last_sample(a.samples)
    t_start = time.time()
    st0 = proc_stat()
    temps = []
    proc = subprocess.Popen(a.command, stdout=open(a.out + ".cell.log", "ab"), stderr=subprocess.STDOUT)
    while proc.poll() is None:
        t = pkg_temp()
        if t is not None:
            temps.append(t)
        time.sleep(1)
    st1 = proc_stat()
    t_end = time.time()
    load_alive = load is not None and load.poll() is None
    if load is not None:
        try:
            os.killpg(load.pid, signal.SIGTERM)
            load.wait(timeout=30)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(load.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    s_end = sample_after(a.samples, t_end)
    new = [
        r
        for r in read_rows(a.rows)[n_rows:]
        if r.get("backend") == a.backend and r.get("workload") == a.workload and r.get("mode") == "solo"
    ]
    ok = [r for r in new if r.get("valid") is True]
    cell_s = (ok[-1]["exec_t1"] - ok[-1]["exec_t0"]) if ok else None
    thr = None
    win = None
    if s_start and s_end and "throttle_ms" in s_start and "throttle_ms" in s_end:
        thr = s_end["throttle_ms"] - s_start["throttle_ms"]
        win = (s_end["t"] - s_start["t"]) * 1000.0
    rec = {
        "cell": a.cell,
        "arm": a.arm,
        "block": a.block,
        "pos": a.pos,
        "attempt": a.attempt,
        "exit": proc.returncode,
        "rows": len(new),
        "valid_rows": len(ok),
        "cell_s": cell_s,
        "median_ms": ok[-1].get("median_ms") if ok else None,
        "wall_s": t_end - t_start,
        "start_c": start_c,
        "cool_timeout": cool_timeout,
        "temp_mean_c": sum(temps) / len(temps) if temps else None,
        "temp_max_c": max(temps) if temps else None,
        "throttle_ms": thr,
        "throttle_window_ms": win,
        "throttle_share": (thr / win) if thr is not None and win else None,
        "p_busy": busy(st0, st1, pc),
        "e_busy": busy(st0, st1, ec),
        "load_alive_at_end": load_alive if load is not None else None,
        "t_start": t_start,
    }
    with open(a.out, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec))
    if proc.returncode != 0 or not ok:
        return 1
    return 0


def mean(x):
    return sum(x) / len(x) if x else None


def block_valid(recs, tol_c, e_busy_min):
    """A block (ABBA of one cell) counts when every run has a valid scored row, the start temperatures spread at most tol_c, and arm B's E cores were loaded."""
    why = []
    if len(recs) != 4:
        why.append(f"{len(recs)} runs, not 4")
    if any(not r.get("valid_rows") for r in recs):
        why.append("a run has no valid scored row")
    st = [r["start_c"] for r in recs if r.get("start_c") is not None]
    if st and max(st) - min(st) > tol_c:
        why.append(f"start temperatures spread {max(st) - min(st):.1f} C > {tol_c}")
    if any(r.get("cool_timeout") for r in recs):
        why.append("a cool-down timed out")
    for r in recs:
        if r["arm"] == "B" and (r.get("e_busy") is None or r["e_busy"] < e_busy_min or not r.get("load_alive_at_end")):
            why.append("arm B's E cores were not loaded")
            break
    return not why, why


def share_of(arm):
    return mean([r["throttle_share"] for r in arm if r["throttle_share"] is not None])


def fnum(x, n=3):
    return "n/a" if x is None else f"{x:.{n}f}"


def cmd_blockok(a):
    recs = []
    for p in a.records:
        recs += [json.loads(x) for x in open(p) if x.strip()]
    b = [r for r in recs if r["cell"] == a.cell and r["block"] == a.block and r["attempt"] == a.attempt]
    ok, why = block_valid(b, a.start_tol_c, a.e_busy_min)
    print("block ok" if ok else "block INVALID: " + "; ".join(why))
    return 0 if ok else 1


def cmd_analyze(a):
    recs = []
    for p in a.records:
        recs += [json.loads(x) for x in open(p) if x.strip()]
    cells = {}
    for r in recs:
        cells.setdefault(r["cell"], []).append(r)
    out = {"cells": {}, "pass": None}
    lines = [
        "| cell | A1 s | A2 s | B1 s | B2 s | A/A spread | B vs A | bar | throttle A | throttle B | start C (max-min) | P busy A/B | E busy A/B | verdict |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    allok = True
    for cell, rs in sorted(cells.items()):
        blocks = {}
        for r in rs:
            blocks.setdefault((r["block"], r["attempt"]), []).append(r)
        counted = None
        for k in sorted(blocks):
            b = sorted(blocks[k], key=lambda r: r["pos"])
            ok, why = block_valid(b, a.start_tol_c, a.e_busy_min)
            if ok:
                counted = b
        entry = {"blocks_tried": len(blocks)}
        if counted is None:
            entry.update(verdict="NO VALID BLOCK", pass_=False)
            allok = False
            lines.append(f"| {cell} | | | | | | | | | | | | | NO VALID BLOCK |")
            out["cells"][cell] = entry
            continue
        A = [r for r in counted if r["arm"] == "A"]
        B = [r for r in counted if r["arm"] == "B"]
        ta, tb = [r["cell_s"] for r in A], [r["cell_s"] for r in B]
        ma, mb = mean(ta), mean(tb)
        spread = abs(ta[0] - ta[1]) / ma
        bar = max(spread, a.floor)
        delta = abs(mb - ma) / ma
        sa, sb = share_of(A), share_of(B)
        time_ok = delta <= bar
        thr_ok = (sb or 0.0) <= (sa or 0.0)
        starts = [r["start_c"] for r in counted if r["start_c"] is not None]
        entry.update(
            A_s=ta,
            B_s=tb,
            aa_spread=spread,
            b_vs_a=(mb - ma) / ma,
            bar=bar,
            throttle_A=sa,
            throttle_B=sb,
            time_ok=time_ok,
            throttle_ok=thr_ok,
            pass_=time_ok and thr_ok,
            start_c=starts,
            p_busy_A=mean([r["p_busy"] for r in A]),
            p_busy_B=mean([r["p_busy"] for r in B]),
            e_busy_A=mean([r["e_busy"] for r in A]),
            e_busy_B=mean([r["e_busy"] for r in B]),
            temp_max_A=max(r["temp_max_c"] for r in A),
            temp_max_B=max(r["temp_max_c"] for r in B),
        )
        allok = allok and entry["pass_"]
        lines.append(
            f"| {cell} | {fnum(ta[0], 2)} | {fnum(ta[1], 2)} | {fnum(tb[0], 2)} | {fnum(tb[1], 2)} | {spread * 100:.2f}% | {(mb - ma) / ma * 100:+.2f}% | {bar * 100:.2f}% | {fnum(sa, 4)} | {fnum(sb, 4)} | "
            f"{max(starts) - min(starts):.1f} | {fnum(entry['p_busy_A'], 2)}/{fnum(entry['p_busy_B'], 2)} | {fnum(entry['e_busy_A'], 2)}/{fnum(entry['e_busy_B'], 2)} | {'PASS' if entry['pass_'] else 'FAIL'} |"
        )
        out["cells"][cell] = entry
    out["pass"] = allok and len(cells) >= a.min_cells
    os.makedirs(a.out, exist_ok=True)
    json.dump(out, open(os.path.join(a.out, "verdict.json"), "w"), indent=1)
    text = (
        "\n".join(lines)
        + f"\n\nRULE (PREREG.md section 4): every cell passes (|mean B - mean A| / mean A <= max(A/A spread, {a.floor * 100:g}%) and throttle share B <= A) and at least {a.min_cells} cells counted.\nVERDICT: {'E-cores may take untimed work beside timed cells' if out['pass'] else 'E-cores stay idle during timed passes'}\n"
    )
    open(os.path.join(a.out, "verdict.md"), "w").write(text)
    print(text)
    return 0 if out["pass"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="sub", required=True)
    s = sub.add_parser("sets")
    s.add_argument("--limit", type=int, default=0)
    s = sub.add_parser("run")
    for k in ("arm", "cell", "out", "samples", "pcpus", "ecpus", "rows", "backend", "workload"):
        s.add_argument("--" + k, required=True)
    s.add_argument("--block", type=int, default=1)
    s.add_argument("--pos", type=int, default=1)
    s.add_argument("--attempt", type=int, default=1)
    s.add_argument("--load-cmd", default="")
    s.add_argument("--load-nice", type=int, default=10)
    s.add_argument("--load-warm-s", type=float, default=45)
    s.add_argument("--cool-max-c", type=float, default=55)
    s.add_argument("--cool-timeout-s", type=float, default=900)
    s.add_argument("command", nargs=argparse.REMAINDER)
    s = sub.add_parser("blockok")
    s.add_argument("--records", action="append", required=True)
    s.add_argument("--cell", required=True)
    s.add_argument("--block", type=int, required=True)
    s.add_argument("--attempt", type=int, required=True)
    s.add_argument("--start-tol-c", type=float, default=5)
    s.add_argument("--e-busy-min", type=float, default=0.5)
    s = sub.add_parser("analyze")
    s.add_argument("--records", action="append", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--start-tol-c", type=float, default=5)
    s.add_argument("--e-busy-min", type=float, default=0.5)
    s.add_argument("--floor", type=float, default=0.02)
    s.add_argument("--min-cells", type=int, default=6)
    a = ap.parse_args(argv)
    if a.sub == "sets":
        p, e = core_sets(a.limit)
        print(f"P={fmt(p)} E={fmt(e)}")
        return 0
    if a.sub == "run":
        if a.command and a.command[0] == "--":
            a.command = a.command[1:]
        if not a.command:
            print("no command after --", file=sys.stderr)
            return 2
        if a.arm == "B" and not a.load_cmd:
            print("arm B needs --load-cmd", file=sys.stderr)
            return 2
        return cmd_run(a)
    if a.sub == "blockok":
        return cmd_blockok(a)
    return cmd_analyze(a)


if __name__ == "__main__":
    sys.exit(main())
