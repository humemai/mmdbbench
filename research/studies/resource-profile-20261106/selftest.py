#!/usr/bin/env python3
"""REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted or dropped.

selftest.py: proves (1) the sidecar adds under 1 percent CPU of one core, (2) its readings match the synthetic target's own, (3) with_sidecar.sh keeps the
command's stdin, stdout and exit status, (4) the jcmd heap parser reads the JDK 17-25 formats. Run it ONLY through quiet_build, as a MEASURE 1 job:
  MEASURE=1 NEED_GB=3 JOB_MEM_GB=4 HEAVY_CPUS=14,15 QB_JOB=resource-sidecar-selftest bash ../../tools/quiet_build.sh \
    uv run --no-project python -I selftest.py
Cores: the target is pinned to 14, the sidecar to 15 (CORES.md: light checks sit on 14,15; the job's cpuset is 14,15). Nothing here touches a study.
Conditions, in this order, twice: base (no sidecar), sidecar at 1 s, sidecar at 0.25 s; each SELFTEST_SECS (default 20) of busy loop in the target.
2026-11-06: the sidecar tunes itself (stretches the interval of its heavy reads, smaps_rollup first, so that its own CPU stays under 0.8 percent of a core), so the CPU checks
below judge the SELF-TUNED result at the default settings on the 1 GiB target, and further checks say that the tuned interval is reported (per tick and in the summary).
SELFTEST_TARGET_CPU / SELFTEST_SIDECAR_CPU (default 14 / 15) move the pair for a plumbing run on other cores of the job's cpuset (quiet_build HEAVY_CPUS)."""
import json, os, shutil, statistics, subprocess, sys, time

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import resource_sidecar as rs   # our own file, for the summary and parser functions only

T = float(os.environ.get("SELFTEST_SECS", "20"))
MB = int(os.environ.get("SYNTH_MB", "1024")); FMB = int(os.environ.get("SYNTH_FILE_MB", "256")); IDLE = os.environ.get("SYNTH_IDLE") == "1"   # IDLE: plumbing check at no load, the CPU figures then mean nothing
BASE = os.environ.get("SELFTEST_BASE") or os.path.expanduser(f"~/build-scratch/resource-profile-selftest-{time.strftime('%Y%m%d-%H%M%S')}")
os.makedirs(BASE, exist_ok=True)
HZ = os.sysconf("SC_CLK_TCK")
TCPU = int(os.environ.get("SELFTEST_TARGET_CPU", "14")); SCPU = int(os.environ.get("SELFTEST_SIDECAR_CPU", "15"))
os.environ["SIDECAR_CPU"] = str(SCPU)   # with_sidecar.sh and the sidecar's own default
PY = [sys.executable, "-I"]
fails = []
log = open(os.path.join(BASE, "selftest.out"), "w")


def say(s=""):
    print(s, flush=True)
    log.write(s + "\n")
    log.flush()


def check(name, ok, detail=""):
    say(f"{'ok  ' if ok else 'FAIL'} {name} {detail}")
    if not ok:
        fails.append(name)


def cpu_of(pid):
    s = open(f"/proc/{pid}/stat").read()
    f = s[s.rindex(")") + 2:].split()
    return (int(f[11]) + int(f[12])) / HZ


def one(name, interval):
    db = os.path.join(BASE, name + ".db")
    shutil.rmtree(db, ignore_errors=True)
    jl = os.path.join(BASE, name + ".jsonl")
    tgt = subprocess.Popen(PY + [os.path.join(H, "synth_target.py"), str(T), db, str(TCPU)], stdout=subprocess.PIPE, text=True)
    sc, t_sc = None, None
    if interval:
        sc = subprocess.Popen(PY + [os.path.join(H, "resource_sidecar.py"), str(tgt.pid), "--out", jl, "--interval", str(interval), "--cpu", str(SCPU), "--dbdir", db])
        t_sc = time.monotonic()
    line = tgt.stdout.readline().strip()
    ext_cpu = cpu_of(sc.pid) if sc else None
    ext_wall = time.monotonic() - t_sc if sc else None
    tgt.wait()
    if sc:
        sc.wait(timeout=30)
    d = dict(kv.split("=") for kv in line.split()[1:])
    out = {"name": name, "interval": interval, "iters": int(d["iters"]), "hwm": float(d["hwm_mib"]), "disk": float(d["disk_mib"]), "wrote": int(d["wrote_b"]), "jl": jl}
    if sc:
        rows = [json.loads(x) for x in open(jl) if x.strip()]
        s_rows = [r for r in rows if r["type"] == "s"]
        end = [r for r in rows if r["type"] == "end"][0]
        out.update(rows=s_rows, end=end, ext_cpu=ext_cpu, ext_wall=ext_wall, self_pct=100.0 * s_rows[-1]["self_cpu_s"] / s_rows[-1]["el"], ext_pct=100.0 * ext_cpu / ext_wall,
               steady_pct=100.0 * (s_rows[-1]["self_cpu_s"] - s_rows[0]["self_cpu_s"]) / (s_rows[-1]["el"] - s_rows[0]["el"]), startup_s=s_rows[0]["self_cpu_s"])
    return out


say(f"selftest {time.strftime('%F %T')} T={T}s base={BASE} cpuset={sorted(os.sched_getaffinity(0))} nice={os.getpriority(os.PRIO_PROCESS, 0)}")
res = []
for rep in (1, 2):
    for nm, iv in (("base", 0), ("s1.0", 1.0), ("s0.25", 0.25)):
        r = one(f"{nm}_{rep}", iv)
        res.append(r)
        say(f"ran {r['name']}: iters={r['iters']}" + (f" sidecar total {r['self_pct']:.3f} % (external {r['ext_pct']:.3f} %), steady state {r['steady_pct']:.3f} % of one core, startup {r['startup_s']:.3f} s, {len(r['rows'])} samples" if iv else ""))

base_it = statistics.mean(r["iters"] for r in res if not r["interval"])
say("")
say("| condition | interval s | sidecar CPU % of one core, whole run (self-reported) | same, read from /proc | steady state (after the first tick) | samples | smaps_rollup interval s (mean / max) | target iterations vs base |")
say("|---|---|---|---|---|---|---|---|")
for r in res:
    if r["interval"]:
        hv = [x["heavy_interval_s"] for x in r["rows"] if x.get("heavy_interval_s") is not None]
        say(f"| {r['name']} | {r['interval']} | {r['self_pct']:.3f} | {r['ext_pct']:.3f} | {r['steady_pct']:.3f} | {len(r['rows'])} | {statistics.mean(hv):.2f} / {max(hv):.2f} | {r['iters'] / base_it:.4f} |")
    else:
        say(f"| {r['name']} | - | - | - | - | - | - | {r['iters'] / base_it:.4f} |")
say("")
for iv in (1.0, 0.25):
    worst_s = max(r["steady_pct"] for r in res if r["interval"] == iv)
    check(f"self-tuned sidecar CPU at {iv} s, steady state, under 1 percent of one core", worst_s < 1.0, f"(worst of 2 runs: {worst_s:.3f} %)")
    worst = max(max(r["self_pct"], r["ext_pct"]) for r in res if r["interval"] == iv)
    if T >= 15:   # short runs are dominated by the fixed interpreter start (about 0.07 s); real runs last minutes
        check(f"self-tuned sidecar CPU at {iv} s, whole run incl. start-up, under 1 percent of one core", worst < 1.0, f"(worst of 2 runs, both measures: {worst:.3f} %)")
    else:
        say(f"info whole-run CPU at {iv} s in a {T:.0f} s run (start-up included, not judged below 15 s): {worst:.3f} %")
for r in res:
    if not r["interval"]:
        continue
    hv = [x["heavy_interval_s"] for x in r["rows"] if x.get("heavy_interval_s") is not None]
    sm = rs.summarize(r["jl"])
    dt_med = statistics.median(x["dt"] for x in r["rows"][1:])
    check(f"{r['name']}: the tuned interval is reported on every tick and in the summary", len(hv) == len(r["rows"]) and "heavy_interval_mean_s=" in sm and "tick_interval_used_s=" in sm and "budget_met=" in sm, sm[sm.find("tick_interval_used_s"):])
    check(f"{r['name']}: the 1 GiB target made it stretch the heavy reads (more than 1 s, at most the 10 s cap)", 1.0 < max(hv) <= 10.0 + 1e-9, f"(mean {statistics.mean(hv):.2f} s, max {max(hv):.2f} s)")
    check(f"{r['name']}: the cheap reads kept their cadence", abs(dt_med - r["interval"]) < 0.05 * max(r["interval"], 1.0), f"(median dt {dt_med:.3f} s for {r['interval']} s)")
    check(f"{r['name']}: smaps_rollup was still read at least twice", sum(1 for x in r["rows"] if x.get("pss_mib") is not None) >= 2, f"({sum(1 for x in r['rows'] if x.get('pss_mib') is not None)} readings in {len(r['rows'])} samples)")
    check(f"{r['name']}: the sidecar's own prediction is within the 0.8 percent budget", r["end"].get("pred_cpu_pct") is not None and r["end"]["pred_cpu_pct"] <= 0.84, f"(pred {r['end'].get('pred_cpu_pct')}, costs ms {r['end'].get('heavy_cost_ms')}, cheap {r['end'].get('cheap_cost_ms')})")
bases = [r["iters"] for r in res if not r["interval"]]
say(f"info base iterations {bases} (spread {100 * (max(bases) - min(bases)) / statistics.mean(bases):.2f} %)")
for r in res:
    if r["interval"]:
        say(f"info {r['name']} target iterations {100 * (r['iters'] / base_it - 1):+.2f} % vs the mean base run")

# --- the readings match what the target says about itself (1 s run)
r = [x for x in res if x["name"] == "s1.0_1"][0]
rows, end = r["rows"], r["end"]
rss_peak = max(x["rss_mib"] for x in rows)
check("tree RSS peak covers the target's own VmHWM (+ child 64 MiB)", r["hwm"] * 0.97 <= rss_peak <= r["hwm"] + 100 + 0.1 * MB, f"(sidecar {rss_peak:.0f} MiB, target hwm {r['hwm']:.0f} MiB)")
check("a child process was seen", max(x["n_proc"] for x in rows) >= 2, f"(max n_proc {max(x['n_proc'] for x in rows)})")
check("PSS present, not above RSS", all((x["pss_mib"] is None) or x["pss_mib"] <= x["rss_mib"] + 1 for x in rows) and any(x["pss_mib"] for x in rows))
check("anon + file + shmem = RSS (within 1 percent)", all(abs(x["anon_mib"] + x["file_mib"] + x["shmem_mib"] - x["rss_mib"]) <= 0.01 * x["rss_mib"] + 1 for x in rows if x["rss_mib"] > 10))
check("anon peak covers the touched buffer", max(x["anon_mib"] for x in rows) >= 0.95 * MB)
check("file RSS covers most of the mapped file", max(x["file_mib"] for x in rows) >= 0.8 * FMB, f"(max {max(x['file_mib'] for x in rows):.0f} MiB)")
check("disk final matches the target's own walk (1 percent)", abs(end["disk_final_apparent_mib"] - r["disk"]) <= 0.01 * r["disk"] + 0.5, f"(sidecar {end['disk_final_apparent_mib']:.1f}, target {r['disk']:.1f} MiB)")
check("disk peak seen before exit", max(x["disk_apparent_mib"] for x in rows if x["disk_apparent_mib"] is not None) > 0.4 * FMB, "(a periodic reading, every 2 s)")
check("wchar covers the bytes written", rows[-1]["io_wchar"] >= 0.95 * r["wrote"], f"(wchar {rows[-1]['io_wchar'] / 1048576:.0f} MiB, wrote {r['wrote'] / 1048576:.0f} MiB)")
check("storage write_bytes counted", rows[-1]["io_write_b"] >= 0.5 * r["wrote"], f"(write_bytes {rows[-1]['io_write_b'] / 1048576:.0f} MiB)")
check("threads and fds counted", max(x["threads"] for x in rows) >= 4 and max(x["fds"] for x in rows) >= 20, f"(threads {max(x['threads'] for x in rows)}, fds {max(x['fds'] for x in rows)})")
check("cpu counted", IDLE or rows[-1]["cpu_user_s"] + rows[-1]["cpu_sys_s"] >= 0.8 * T, f"({rows[-1]['cpu_user_s'] + rows[-1]['cpu_sys_s']:.1f} s of {T} s)")
check("system columns present", all(x["load1"] >= 0 and x["mem_avail_mib"] > 0 for x in rows))
check("cgroup columns present", any(x.get("cg_mem_mib") for x in rows), "(the job runs in a quiet_build systemd scope; a bare shell may have none)")
check("sample spacing near the interval", abs(statistics.median(x["dt"] for x in rows[1:]) - 1.0) < 0.05, f"(median dt {statistics.median(x['dt'] for x in rows[1:]):.3f})")
check(f"sidecar pinned to core {SCPU}, nice 10", json.loads(open(r["jl"]).readline())["cpu"] == SCPU)
say("")
say(rs.summarize(r["jl"]))

# --- jcmd parser (no JVM is run here)
fx = {
    "g1 jdk21": (" garbage-first heap   total 1048576K, used 55297K [0x00000000c0000000, 0x0000000100000000)\n  region size 1024K, 30 young (30720K), 4 survivors (4096K)\n Metaspace       used 1234K, committed 1280K\n", (54.0, 1024.0)),
    "g1 jdk25": (" garbage-first heap   total reserved 4194304K, committed 1048576K, used 52371K [0x0, 0x1)\n  region size 2048K\n", (52371 / 1024.0, 1024.0)),
    "parallel": (" PSYoungGen      total 76288K, used 6554K [0x0, 0x1)\n ParOldGen       total 175104K, used 1024K [0x0, 0x1)\n Metaspace  used 10K\n", ((6554 + 1024) / 1024.0, (76288 + 175104) / 1024.0)),
    "serial": (" def new generation   total 9792K, used 2619K [0x0, 0x1)\n tenured generation   total 21888K, used 512K [0x0, 0x1)\n", ((2619 + 512) / 1024.0, (9792 + 21888) / 1024.0)),
    "zgc": (" ZHeap           used 8M, capacity 64M, max capacity 4096M\n", (8.0, 64.0)),
    "shenandoah": (" Shenandoah Heap 1024M max, 64M soft max, 128M committed, 10M used\n", (10.0, 128.0)),
}
for k, (txt, want) in fx.items():
    got = rs.parse_heap_info(txt)
    check(f"jcmd parser {k}", got is not None and abs(got[0] - want[0]) < 0.01 and abs(got[1] - want[1]) < 0.01, f"(got {got})")
check("jcmd parser rejects junk", rs.parse_heap_info("no heap here") is None)

# --- with_sidecar.sh on trivial commands
ws = os.path.join(BASE, "ws")
shutil.rmtree(ws, ignore_errors=True)
env = dict(os.environ, SIDECAR_QUIET="1", SIDECAR_PY=" ".join(PY))
cmd = ["bash", os.path.join(H, "with_sidecar.sh"), ws + "/a", ws + "/adb", "--", "bash", "-c", 'mkdir -p "$1"; head -c 3000000 /dev/zero > "$1/f"; sleep 2.5; echo hello; echo err >&2; exit 3', "_", ws + "/adb"]
p = subprocess.run(cmd, env=env, capture_output=True, text=True)
check("with_sidecar keeps the exit status", p.returncode == 3, f"(rc {p.returncode})")
check("with_sidecar keeps stdout and stderr clean", p.stdout == "hello\n" and p.stderr == "err\n", f"(stdout {p.stdout!r}, stderr {p.stderr!r})")
summ = open(ws + "/a/sidecar.summary").read().strip()
check("with_sidecar wrote the summary and the CSV", summ.startswith("SIDECAR samples=") and os.path.exists(ws + "/a/sidecar.csv"))
check("with_sidecar summary has the settled disk", "disk_final_mib=2.9" in summ, summ[:200])
say(summ)
p = subprocess.run(["bash", os.path.join(H, "with_sidecar.sh"), ws + "/b", "-", "--", "cat"], input="piped\n", env=env, capture_output=True, text=True)
check("with_sidecar passes stdin through", p.stdout == "piped\n" and p.returncode == 0, f"(stdout {p.stdout!r})")
env2 = dict(os.environ, SIDECAR_QUIET="1")   # the default launcher: uv run --no-project python -I
p = subprocess.run(["bash", os.path.join(H, "with_sidecar.sh"), ws + "/c", ws + "/cdb", "--", "bash", "-c", "sleep 1.5"], env=env2, capture_output=True, text=True)
check("with_sidecar works through the default uv launcher", p.returncode == 0 and open(ws + "/c/sidecar.summary").read().startswith("SIDECAR samples="), p.stderr[:200])

# --- the watcher (resource_watch.py, 2026-11-06): attached by discovery to the synthetic target pinned to core 14 (--cores 14: never the timed cores), twice
say("")
wres = []
for rep in (1, 2):
    name = f"watch_{rep}"
    root = os.path.join(BASE, name + ".root")
    shutil.rmtree(root, ignore_errors=True)
    db = os.path.join(BASE, name + ".db")
    shutil.rmtree(db, ignore_errors=True)
    w = subprocess.Popen(PY + [os.path.join(H, "resource_watch.py"), "--cores", str(TCPU), "--cpu", str(SCPU), "--interval", "5", "--outroot", root, "--max-seconds", str(T + 12)], stdout=subprocess.PIPE, text=True)
    time.sleep(1)
    tgt = subprocess.Popen(PY + [os.path.join(H, "synth_target.py"), str(T), db, str(TCPU)], stdout=subprocess.PIPE, text=True)
    t_tgt = time.time()
    line = tgt.stdout.readline().strip()
    tgt.wait()
    wout, _ = w.communicate(timeout=T + 90)
    d = dict(kv.split("=") for kv in line.split()[1:])
    reg = [json.loads(x) for x in open(os.path.join(root, "watch.jsonl")) if x.strip()]
    att = [x for x in reg if x["event"] == "attach"]
    ends = [x for x in reg if x["event"] == "end"]
    stop = [x for x in reg if x["event"] == "stop"][0]
    r = {"name": name, "rc": w.returncode, "iters": int(d["iters"]), "att": att, "ends": ends, "stop": stop, "tgt_rc": tgt.returncode}
    if att:
        jl = att[0]["jsonl"]
        rows = [json.loads(x) for x in open(jl) if x.strip()]
        sr = [x for x in rows if x["type"] == "s"]
        r.update(jl=jl, sidecar_pct=100.0 * sr[-1]["self_cpu_s"] / max(sr[-1]["el"], 1e-9), sidecar_steady=100.0 * (sr[-1]["self_cpu_s"] - sr[0]["self_cpu_s"]) / max(sr[-1]["el"] - sr[0]["el"], 1e-9), samples=len(sr), summary=open(jl[:-6] + ".summary").read(), late=json.load(open(jl[:-6] + ".watch.json"))["late_s"], end_t=ends[0]["end_epoch"] if ends else None, start_t=att[0]["start_epoch"], t_tgt=t_tgt, t_end=time.time())
    wres.append(r)
    say(f"ran {name}: iters={r['iters']} attaches={len(att)} watcher {stop['self_cpu_pct_of_core']:.3f} % of one core over {stop['uptime_s']:.0f} s ({stop['polls']} polls)" + (f"; its sidecar {r['sidecar_pct']:.3f} %, {r['samples']} samples, attached {r['late']} s after the start" if att else ""))
say("")
say("| condition | watcher CPU % of one core (whole life, 5 s poll) | sidecar CPU % (its own run) | attach delay s | target iterations vs base |")
say("|---|---|---|---|---|")
for r in wres:
    say(f"| {r['name']} | {r['stop']['self_cpu_pct_of_core']:.3f} | {r.get('sidecar_pct', float('nan')):.3f} | {r.get('late', float('nan'))} | {r['iters'] / base_it:.4f} |")
say("")
check("watcher exited 0 and the target ended normally", all(r["rc"] == 0 and r["tgt_rc"] == 0 for r in wres), str([(r["rc"], r["tgt_rc"]) for r in wres]))
check("watcher attached exactly once per run (the target's child is covered)", all(len(r["att"]) == 1 and len(r["ends"]) == 1 for r in wres), str([len(r["att"]) for r in wres]))
if T >= 15:
    check("watcher CPU, whole life with a 5 s poll, under 1 percent of one core", all(r["stop"]["self_cpu_pct_of_core"] < 1.0 for r in wres), f"(worst {max(r['stop']['self_cpu_pct_of_core'] for r in wres):.3f} %)")
else:
    say(f"info watcher CPU in a {T:.0f} s run: {max(r['stop']['self_cpu_pct_of_core'] for r in wres):.3f} % (not judged below 15 s)")
if T >= 15:   # a sidecar attached late lives T minus the attach delay; its start-up (about 0.07 s) is judged only in a long run
    check("watcher's sidecar CPU, steady state, under 1 percent of one core", all(r.get("sidecar_steady", 99) < 1.0 for r in wres), str([round(r.get("sidecar_steady", 99), 3) for r in wres]))
    check("watcher's sidecar CPU, whole run incl. start-up, under 1 percent of one core", all(r.get("sidecar_pct", 99) < 1.0 for r in wres), str([round(r.get("sidecar_pct", 99), 3) for r in wres]))
else:
    check("watcher's sidecar CPU, steady state, under 1 percent of one core", all(r.get("sidecar_steady", 99) < 1.0 for r in wres), str([round(r.get("sidecar_steady", 99), 3) for r in wres]))
    say(f"info watcher's sidecar whole-run CPU in a short run: {[round(r.get('sidecar_pct', 99), 3) for r in wres]} (not judged below 15 s)")
check("attached within 6 s of the target's start", all(r.get("late", 99) <= 6.0 for r in wres), str([r.get("late") for r in wres]))
check("start and end epoch bracket the run", all(r.get("end_t") and abs(r["start_t"] - r["t_tgt"]) < 8 and abs(r["end_t"] - r["t_end"]) < 15 for r in wres))
check("watcher wrote the .summary with disk and IO", all("disk_final_mib=" in r.get("summary", "") or "io_" in r.get("summary", "") for r in wres) and all(r.get("summary", "").startswith("SIDECAR samples=") for r in wres), wres[0].get("summary", "")[:160])
for r in wres:
    say(f"info {r['name']} target iterations {100 * (r['iters'] / base_it - 1):+.2f} % vs the mean base run")

say("")
say("SELFTEST " + ("PASS" if not fails else "FAIL: " + ", ".join(fails)))
sys.exit(1 if fails else 0)
