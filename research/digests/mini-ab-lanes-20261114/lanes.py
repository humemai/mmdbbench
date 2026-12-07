#!/usr/bin/env python3
"""lanes.py: the engine of the mini A/B lanes kit (README.md here). One file on purpose: it runs as `python3 -I lanes.py SUBCOMMAND`, and -I does not put the script folder on sys.path.
REMOVE WHEN: the mini lanes are retired or the campaign ends (December 2026). Written 2026-11-14, PREPARED, NEVER RUN ON THE MINI.

Subcommands (lanes.sh calls them; the parent never needs to):
  topology [--lanes N]       read /sys, print the lane layout as JSON (one logical CPU per physical P core, two such cores per lane, SMT siblings left idle, two E cores for the harness)
  plan --seed S --lanes N    the seeded start offsets and the layout, no side effect
  guard                      REFUSAL GUARD: exit 1 and print every reason while a campaign stage, runner.py, post3 or cratedb driver, a waited-on go file or a docker container is alive
  plan-write                 write RUN/plan.json (layout, offsets, per-lane unit sets, deadline) for a start
  run                        one lane: the generic study runner (ABBA rounds of a study folder, pinned, gated, resumable)
  watch                      the supervisor loop: guard, kill switch, dead-man deadline, memory floor; kills the lanes' process groups
  noise                      the per-lane noise log in tools/laptop_noise.py's format, so tools/ab.py --noise works unchanged
  status / kill-run          print a run's state / stop its processes
  profile-check              validate the HOST PROFILE (profiles/<host>.toml or LANE_PROFILE) against this host's real topology (K4)
  solo-admit / solo-release  a solo job asks to start beside lanes: refused when lanes, co-runners or another solo lease are alive (G14); takes a lease
  calibration-open / -close  calibration mode (K1): name the victim processes and containers the guard must not count as campaign work, for one run, one pid, one deadline
  plan-lanes                 the lane numbers of a run's plan (lanes.sh start uses it)
  job-cpus --class bulk [--cores 14,15]   the cpus a job of that class gets; a core request must lie inside the class's lane, else ADMIT REFUSED and exit 4 (DECISIONS #353)
Environment overrides exist only for the laptop dry run (LANE_ROOT, LANE_SYSROOT, LANE_PROC_ROOT, LANE_HOME, LANE_FAKE, LANE_DOCKER_PS and the gate numbers)."""
import argparse
import fcntl
import glob
import hashlib
import json
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time

ROOT = os.environ.get("LANE_ROOT") or os.path.expanduser("~/ab-lanes")
SYSROOT = os.environ.get("LANE_SYSROOT", "/sys")
PROCROOT = os.environ.get("LANE_PROC_ROOT", "/proc")
GUARD_PROCROOT = os.environ.get("LANE_GUARD_PROC_ROOT") or PROCROOT   # the dry run points only the guard at a fake process tree
HOME = os.environ.get("LANE_HOME") or os.path.expanduser("~")
CPUS_PER_LANE = 2                       # same two-core shape as the laptop lane (ab.py normalises its throttle rule per 2 cores)
HARNESS_N = 2                           # E cores kept for the supervisor, the sampler and the orchestrators
GATE_MAX_C = float(os.environ.get("LANE_GATE_MAX_C", "70"))      # the campaign's make_2611_stages.py temp_gate numbers
GATE_POLL_S = float(os.environ.get("LANE_GATE_POLL_S", "10"))
GATE_CAP_S = float(os.environ.get("LANE_GATE_CAP_S", "900"))
COOL_TOL_C, COOL_CAP_S = 2.0, float(os.environ.get("LANE_COOL_CAP_S", "120"))   # night_cool_to of the laptop night_lib.sh
START_GAP_S = float(os.environ.get("LANE_START_GAP_S", "5"))
JITTER_MAX_S = float(os.environ.get("LANE_JITTER_MAX_S", "20"))
OFFSET_MAX_S = float(os.environ.get("LANE_OFFSET_MAX_S", "900"))
GRACE_S = float(os.environ.get("LANE_GRACE_S", "1800"))          # a unit round started before the deadline may finish; the watcher kills at deadline + grace
WATCH_POLL_S = float(os.environ.get("LANE_WATCH_POLL_S", "5"))
MEM_FLOOR_KB = 4 * 1024 * 1024
FAKE = bool(os.environ.get("LANE_FAKE"))
HZ = os.sysconf("SC_CLK_TCK")


def rd(path, default=None):
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return default


def jwrite(path, obj):
    tmp = path + ".new"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# ---------------------------------------------------------------- topology and plan
def parse_list(s):
    out = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


# ---------------------------------------------------------------- host profile (TOML, DECISIONS #338 item 6) and topology
PROFILE_ENV = os.environ.get("LANE_PROFILE")
_PROFILE = {}
LANE_CLASSES = ("solo", "compare", "bulk", "sys")           # DECISIONS #352 and #353; sys is the harness cores, not a class a job asks for


def profile_path():
    if PROFILE_ENV:
        return PROFILE_ENV
    here = os.path.dirname(os.path.abspath(globals().get("__file__") or "lanes.py"))     # no __file__ when piped through ssh (remote.sh guard): the guard needs no profile
    return f"{here}/profiles/{socket.gethostname().split('.')[0]}.toml"


def load_profile(path=None):
    path = path or profile_path()
    if path in _PROFILE:
        return _PROFILE[path]
    try:
        import tomllib
        with open(path, "rb") as fh:
            prof = tomllib.load(fh)
    except OSError as e:
        sys.exit(f"lanes.py: no host profile ({e}): set LANE_PROFILE or put profiles/<hostname>.toml next to lanes.py; the topology is no longer guessed")
    except Exception as e:                       # a TOML syntax error, or python < 3.11 without tomllib
        sys.exit(f"lanes.py: host profile {path} cannot be read: {e}")
    prof["_path"] = path
    _PROFILE[path] = prof
    return prof


def lane_list(prof):
    out = []
    for lane in prof.get("lane", []):
        out.append({"id": lane["id"], "class": lane["class"], "core_type": lane.get("core_type", "P"), "cpus": parse_list(str(lane["cpus"])),
                    "idle": parse_list(str(lane.get("idle", ""))), "borrow": parse_list(str(lane.get("borrow", ""))), "shares": lane.get("shares")})
    return out


def job_cpus(prof, cls, cores=None):
    """The cpus a job of class `cls` gets (DECISIONS #353). A job asks for a CLASS, never a lane id: `solo` gets the solo lane's cpus, `bulk` the bulk lane's cpus; `compare` lanes are placed by the lane
    plan (`lanes.py plan`) and `sys` is the harness's, not a class a job asks for. `cores` is the optional CORE REQUEST, bulk only: a subset of the bulk lane's cpus (the laptop's dry runs and checks
    ask for 14,15: CORES.md; the queue's HEAVY_CPUS field is the same thing). A request outside the lane, on a class that takes none, or an empty or unreadable one is refused. Returns (ok, cpus or reason)."""
    if cls not in ("solo", "compare", "bulk"):
        return False, "class-not-requestable"
    if cls == "compare":
        return False, "class-placed-by-the-lane-plan"
    lanes = [x for x in lane_list(prof) if x["class"] == cls]
    if not lanes:
        return False, "class-absent"
    lane_cpus = sorted({c for x in lanes for c in x["cpus"]})
    if cores is None:
        return True, lane_cpus
    if cls != "bulk":
        return False, "cores-not-requestable"
    try:
        want = sorted(set(parse_list(str(cores))))
    except ValueError:
        return False, "cores-unreadable"
    if not want:
        return False, "cores-empty"
    if not set(want) <= set(lane_cpus):
        return False, "cores-outside-lane"
    return True, want


def sys_facts(sysroot, procroot):
    """What the host really is, from /sys and /proc (or a captured fixture root): cpus, SMT siblings, core types, L2 groups, L3 coverage, turbo, SMT, model."""
    cdir = sysroot + "/devices/system/cpu"
    cpus = sorted(int(m.group(1)) for m in (re.fullmatch(r"cpu(\d+)", d) for d in os.listdir(cdir)) if m)
    sib = {c: parse_list(rd(f"{cdir}/cpu{c}/topology/thread_siblings_list", str(c))) for c in cpus}
    typ = {}
    for name, t in (("cpu_core", "P"), ("cpu_atom", "E"), ("cpu_lowpower", "LPE")):
        v = rd(f"{sysroot}/devices/{name}/cpus")
        for c in (parse_list(v) if v else []):
            typ[c] = t
    l2, l3 = {}, set()
    for c in cpus:
        for idx in glob.glob(f"{cdir}/cpu{c}/cache/index*"):
            shared = parse_list(rd(idx + "/shared_cpu_list", ""))
            if rd(idx + "/level") == "2":
                l2[c] = shared
            elif rd(idx + "/level") == "3":
                l3 |= set(shared)
    if l3:
        for c in cpus:
            if typ.get(c) == "E" and c not in l3:
                typ[c] = "LPE"                  # an atom core outside the L3: the laptop's low-power cluster
    m = re.search(r"^model name\s*:\s*(.*)$", rd(procroot + "/cpuinfo", "") or "", re.M)
    smt = rd(cdir + "/smt/active")
    return {"cpus": cpus, "sib": sib, "type": typ, "l2": l2, "l3": l3, "no_turbo": rd(cdir + "/intel_pstate/no_turbo"), "smt": smt == "1", "model": m.group(1) if m else "",
            "governor": rd(f"{cdir}/cpu{cpus[0]}/cpufreq/scaling_governor") if cpus else None}


def may_overlap(a, b):
    return {a["class"], b["class"]} == {"solo", "compare"} or a["shares"] == b["id"] or b["shares"] == a["id"] or bool(a["shares"] and a["shares"] == b["shares"])


def validate_profile(prof, sysroot=None, procroot=None, fake=None):
    """(problems, warnings) of a host profile against the real topology. A problem stops every start; a warning is printed."""
    sysroot, procroot = sysroot or SYSROOT, procroot or PROCROOT
    fake = FAKE if fake is None else fake
    f = sys_facts(sysroot, procroot)
    bad, warn = [], []
    host, lanes = prof.get("host", {}), lane_list(prof)
    ids = [x["id"] for x in lanes]
    if len(set(ids)) != len(ids):
        bad.append("lane ids are not unique")
    forb = set(parse_list(str(host.get("forbidden_cpus", ""))))
    for x in lanes:
        if x["class"] not in LANE_CLASSES:
            bad.append(f"lane {x['id']}: class {x['class']!r} is not one of {LANE_CLASSES}")
        for c in x["cpus"] + x["idle"] + x["borrow"]:
            if c not in f["cpus"]:
                bad.append(f"lane {x['id']}: cpu {c} does not exist on this host")
        for c in x["cpus"]:
            if c in f["type"] and f["type"][c] != x["core_type"]:
                bad.append(f"lane {x['id']}: cpu {c} is a {f['type'][c]} core, the profile says {x['core_type']}")
            if c in forb:
                bad.append(f"lane {x['id']}: cpu {c} is in forbidden_cpus (the owner's cores)")
    for i, a in enumerate(lanes):
        for b in lanes[i + 1:]:
            both = sorted(set(a["cpus"]) & set(b["cpus"]))
            if both and not may_overlap(a, b):
                bad.append(f"lanes {a['id']} and {b['id']} share cpus {both} (only solo/compare alternatives and declared `shares` may overlap)")
    cmp_ = [x for x in lanes if x["class"] == "compare"]
    if not cmp_:
        bad.append("no compare lane in the profile")
    if len([x for x in lanes if x["class"] == "sys"]) != 1:
        bad.append("exactly one sys (harness) lane is needed")
    for x in cmp_:
        if len(x["cpus"]) != CPUS_PER_LANE:
            warn.append(f"lane {x['id']} has {len(x['cpus'])} cpus; ab.py normalises its throttle rule per {CPUS_PER_LANE} cores")
        for c in x["cpus"]:
            twins = [t for t in f["sib"].get(c, [c]) if t != c]
            if set(twins) & set(x["cpus"]):
                bad.append(f"lane {x['id']}: cpus {c} and {sorted(set(twins) & set(x['cpus']))} are SMT siblings of one physical core")
            for t in twins:
                if t not in x["idle"]:
                    bad.append(f"lane {x['id']}: SMT sibling {t} of cpu {c} must be listed idle")
        for i in x["idle"]:
            near = any(i in f["l2"].get(c, []) for c in x["cpus"]) or any(i in f["sib"].get(c, []) for c in x["cpus"])
            if not near:
                bad.append(f"lane {x['id']}: idle cpu {i} shares neither a core nor an L2 cluster with the lane")
            for y in lanes:
                if y is not x and y["class"] != "solo" and i in y["cpus"] and not may_overlap(x, y):
                    bad.append(f"lane {x['id']}: idle cpu {i} is in lane {y['id']}")
    idle_all = {c for x in cmp_ for c in x["idle"]}
    for x in lanes:
        extra = sorted(set(x["borrow"]) - idle_all)
        if extra:
            bad.append(f"lane {x['id']}: borrows cpus {extra} that no compare lane declares idle")
    solo = [x for x in lanes if x["class"] == "solo"]
    for x in solo:
        want = sorted(c for c, t in f["type"].items() if t == "P")
        if sorted(x["cpus"]) != want:
            warn.append(f"solo lane cpus {x['cpus']} are not all P-core threads {want}")
        for y in cmp_:
            if not set(y["cpus"]) <= set(x["cpus"]):
                bad.append(f"compare lane {y['id']} is not inside the solo lane's cpus: solo and compare are alternatives on the same cores")
    # host facts
    want_model = host.get("cpu_model")
    if want_model and not fake and want_model not in f["model"]:
        bad.append(f"cpu model {f['model']!r} does not contain the profile's {want_model!r}: this profile is for another machine")
    turbo = host.get("turbo")
    if turbo == "off" and f["no_turbo"] != "1":
        bad.append(f"profile says turbo off but intel_pstate/no_turbo is {f['no_turbo']!r}")
    if turbo == "on" and f["no_turbo"] == "1":
        bad.append("profile says turbo on but intel_pstate/no_turbo is 1")
    if "smt" in host and bool(host["smt"]) != f["smt"]:
        bad.append(f"profile says smt {host['smt']} but the host says {f['smt']}")
    if host.get("governor") and f["governor"] and host["governor"] != f["governor"]:
        warn.append(f"governor is {f['governor']!r}, the profile expects {host['governor']!r}")
    return bad, warn


def expected_turbo():
    try:
        return load_profile().get("host", {}).get("turbo", "off")
    except SystemExit:
        return "off"


def gate_max_c():
    """the package gate: LANE_GATE_MAX_C wins, else the profile's [gate] package_max_c (0 = no gate, the laptop), else 70"""
    if "LANE_GATE_MAX_C" in os.environ:
        return GATE_MAX_C
    try:
        return float(load_profile().get("gate", {}).get("package_max_c", GATE_MAX_C))
    except SystemExit:
        return GATE_MAX_C


def topology(sysroot=None, prof=None):
    """The layout the rest of lanes.py uses, read from the HOST PROFILE (not guessed from /sys): compare lanes in profile order are lanes 1..n."""
    sysroot = sysroot or SYSROOT
    prof = prof or load_profile()
    lanes = lane_list(prof)
    cmp_ = [x for x in lanes if x["class"] == "compare"]
    solo = [x for x in lanes if x["class"] == "solo"]
    sysl = [x for x in lanes if x["class"] == "sys"]
    cdir = sysroot + "/devices/system/cpu"
    sib = {str(c): parse_list(rd(f"{cdir}/cpu{c}/topology/thread_siblings_list", str(c))) for x in lanes for c in x["cpus"]}
    timed = sorted({c for x in cmp_ + solo for c in x["cpus"]})
    return {"profile": prof.get("host", {}).get("name", "?"), "p_logical": timed, "e_logical": sorted({c for x in lanes if x["class"] in ("bulk", "sys") for c in x["cpus"]}),
            "idle_siblings": sorted({c for x in cmp_ for c in x["idle"]}), "n_max": len(cmp_), "lanes": {str(k + 1): x["cpus"] for k, x in enumerate(cmp_)},
            "lane_ids": {str(k + 1): x["id"] for k, x in enumerate(cmp_)}, "harness_cpus": sysl[0]["cpus"] if sysl else [], "siblings": sib}


def check_layout(top, n, only=None):
    """Problems of the chosen lanes (the first n, or the numbers in `only`); empty list = fine: disjoint, all timed cpus, no two lanes on SMT siblings, none on the harness cores."""
    bad, seen = [], {}
    ks = [str(k) for k in (only or range(1, n + 1))]
    if not only and (n < 1 or n > top["n_max"]):
        bad.append(f"{n} lanes asked, the topology allows 1..{top['n_max']}")
        return bad
    for k in ks:
        if k not in top["lanes"]:
            bad.append(f"lane {k} is not in the profile (lanes {sorted(top['lanes'])})")
            return bad
    for k in ks:
        cp = top["lanes"][k]
        for c in cp:
            if c not in top["p_logical"]:
                bad.append(f"lane {k} cpu {c} is not a timed cpu of the profile")
            if c in top["harness_cpus"]:
                bad.append(f"lane {k} cpu {c} is a harness core")
            for sc in top["siblings"].get(str(c), [c]):
                if sc != c and sc in seen:
                    bad.append(f"lane {k} cpu {c} shares a physical core with cpu {sc} of lane {seen[sc]}")
            if c in seen:
                bad.append(f"cpu {c} is in lanes {seen[c]} and {k}")
            seen[c] = k
    return bad


def u01(seed, *parts):
    h = hashlib.sha256("|".join([str(seed)] + [str(p) for p in parts]).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2.0 ** 64


def offsets(seed, n, maxs=None):
    maxs = OFFSET_MAX_S if maxs is None else maxs
    return {str(k): round(u01(seed, "offset", k) * maxs, 1) for k in range(1, n + 1)}


def jitter(seed, lane, rnd, maxs=None):
    return round(u01(seed, "jitter", lane, rnd) * (JITTER_MAX_S if maxs is None else maxs), 1)


def unit_order(seed, lane, rnd, units):
    return sorted(units, key=lambda u: u01(seed, "order", lane, rnd, u))


def arm_perm(arms, k):                   # the template's rotation by k // 2, reversed on odd rounds (ABBA over two rounds)
    s = (k // 2) % len(arms)
    r = arms[s:] + arms[:s]
    return r[::-1] if k % 2 else r


# ---------------------------------------------------------------- machine readings
def pkg_temp_c():
    for h in sorted(glob.glob(SYSROOT + "/class/hwmon/hwmon*")):
        if rd(h + "/name") == "coretemp":
            v = rd(h + "/temp1_input")
            if v and v.isdigit():
                return int(v) / 1000.0
    return None


def lane_freq_khz(cpus):
    v = [int(x) for x in (rd(f"{SYSROOT}/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq", "") for c in cpus) if x and x.isdigit()]
    return round(sum(v) / len(v)) if v else None


def throttle_ms(cpus):
    return sum(int(x) for x in (rd(f"{SYSROOT}/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms", "") for c in cpus) if x and x.isdigit())


def no_turbo_ok():
    """the mini asserts turbo OFF before every arm (paper rows); a profile with turbo = "on" (the laptop: relative numbers only) asserts nothing"""
    return expected_turbo() == "on" or rd(SYSROOT + "/devices/system/cpu/intel_pstate/no_turbo") == "1"


def mem_available_kb():
    for line in (rd(PROCROOT + "/meminfo", "") or "").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return None


# ---------------------------------------------------------------- the refusal guard
INTERP = re.compile(r"^(bash|sh|dash|zsh|python[0-9.]*|uv|uvx|env|nohup|setsid|timeout|nice|flock|stdbuf|taskset|sudo|systemd-run)$")
CAMPAIGN = [  # (regex searched in the joined argv of an interpreter process, what it is). Explicit names: our own worker is called post3_ab.py and must not match.
    (r"(?<![\w.-])q[A-Za-z]+[0-9]+\.sh(?![\w])", "campaign stage script (bash q<letters><digits>.sh)"),
    (r"(?<![\w.-])runner\.py(?![\w])", "runner.py"),
    (r"(?<![\w.-])(post3_(rerun|after_idle|after_stage|hold|driver)[A-Za-z0-9_]*\.(py|sh)|run_post3\.sh)(?![\w])", "post3 driver, waiter or hold script"),
    (r"(crateoltp|cratedb)[A-Za-z0-9_.-]*\.(py|sh)(?![\w])|/crateoltp/|crateoltp-wt", "cratedb OLTP driver"),
    (r"(?<![\w.-])(fallback_chain|fallback_stage|lane_queue|stage_mode|final_marker)\.sh(?![\w])", "campaign chain script"),
    (r"(?<![\w.-])mini_(relaunch|reorder|rerun|seq|gate|restore|seed)[A-Za-z0-9_]*\.sh(?![\w])", "campaign relaunch script"),
    (r"/stages-2611c/|/post3-wt/|/comprerun-wt/|/fourarm-wt/|/fourarm-catchup-wt/|/post2-wt/", "a script under a campaign stage or worktree folder"),
]


def proc_table(procroot=None):
    out = {}
    for d in os.listdir(procroot or PROCROOT):
        if not d.isdigit():
            continue
        base = f"{procroot or PROCROOT}/{d}"
        raw = rd(base + "/cmdline", "")
        stat = rd(base + "/stat", "")
        if not raw or not stat:
            continue
        try:
            rest = stat[stat.rindex(")") + 2:].split()
        except ValueError:
            continue
        out[int(d)] = {"argv": [a for a in raw.split("\0") if a], "state": rest[0], "ppid": int(rest[1])}
    return out


def ancestors(tab, pid):
    seen = set()
    while pid in tab and pid not in seen:
        seen.add(pid)
        pid = tab[pid]["ppid"]
    return seen | {pid}


def jread(path):
    try:
        return json.loads(rd(path) or "")
    except ValueError:
        return None


def pid_alive(pid):
    try:
        return int(pid) > 0 and os.path.exists(f"{PROCROOT}/{int(pid)}")
    except (TypeError, ValueError):
        return False


def calibration_active():
    """K1: ROOT/conf/calibration.json is honoured only while its pid is alive and its deadline has not passed: a stale file never switches the guard off."""
    c = jread(ROOT + "/conf/calibration.json")
    if isinstance(c, dict) and pid_alive(c.get("pid")) and float(c.get("expires", 0)) > time.time():
        return c
    return None


def solo_leases():
    """G14: a solo job holds ROOT/solo/<job>.lease while its pid is alive and its ttl has not passed."""
    out = []
    for f in sorted(glob.glob(ROOT + "/solo/*.lease")):
        lease = jread(f)
        if isinstance(lease, dict) and pid_alive(lease.get("pid")) and float(lease.get("expires", 0)) > time.time():
            out.append(lease)
    return out


def corunner_names():
    return {"bwhog"} | set((rd(ROOT + "/conf/co_runners.txt", "") or "").split())


def lane_set_now():
    """The neighbours right now, as sorted names: every alive lane run of this root (kind study or corunner) and the registered co-runner processes (name x count). The owner's rule: a number counts only if
    the lane set (real lanes plus fillers) was constant over the whole study; a change between two noise samples is a changed neighbour (laneset.py cuts the study at such a change)."""
    out = []
    for pf in sorted(glob.glob(ROOT + "/runs/*/plan.json")):
        run_dir, plan = os.path.dirname(pf), (jread(pf) or {})
        for k in plan.get("lane_units", {}):
            if pid_ok(rd(f"{run_dir}/lane{k}/orch.pid", "0"), "lanes.py"):
                out.append(f"lane:{os.path.basename(run_dir)}/{k}:{'corunner' if plan.get('corunner') else 'study'}")
    names, cnt = corunner_names(), {}
    for _p, v in snap().items():
        if v[0] in names:
            cnt[v[0]] = cnt.get(v[0], 0) + 1
    return sorted(out + [f"proc:{n}x{c}" for n, c in sorted(cnt.items())])


def guard():
    """Return the list of reasons why no lane may run now; [] = the machine is free of campaign work.
    Calibration mode (K1): while conf/calibration.json is valid, processes matching its victim_regexes and the containers it names are the VICTIM of a calibration, not campaign work.
    Solo leases (G14): an active lease of a solo job is a reason too, except the calibration's own victim."""
    tab = proc_table(GUARD_PROCROOT)
    skip = ancestors(tab, os.getpid()) | {os.getpid()}
    why = []
    sshd = {q for q, v in tab.items() if v["argv"][0].startswith("sshd")}
    cal = calibration_active()
    vic = [re.compile(x) for x in (cal or {}).get("victim_regexes", [])]
    gos = [os.path.basename(g) for g in glob.glob(HOME + "/*.go")]
    for pid, p in sorted(tab.items()):
        if pid in skip or p["state"] in ("Z", "X"):
            continue
        joined = " ".join(p["argv"])
        if "lanes.py" in joined or "lanes.sh" in joined:
            continue
        if vic and any(v.search(joined) for v in vic):
            continue
        if any(re.fullmatch(r"-[a-zA-Z]*c", a) for a in p["argv"][1:3]) and ancestors(tab, pid) & sshd:
            continue        # `bash -c "<text>"` run by a live ssh session (a read-only diagnostic that only MENTIONS ~/stages-2611c/ or a stage name must not stop the lanes). A detached waiter (setsid nohup, parent init) is not a child of sshd and still counts
        stopped = " (STOPPED: a held stage still counts)" if p["state"] == "T" else ""
        if INTERP.match(os.path.basename(p["argv"][0])):
            for rx, what in CAMPAIGN:
                if re.search(rx, joined):
                    why.append(f"pid {pid}: {what}{stopped}: {joined[:140]}")
                    break
        for g in gos:
            if g in joined:
                why.append(f"pid {pid}: waits on the go file ~/{g}: {joined[:140]}")
    for lease in solo_leases():
        if cal and lease.get("calibration") == cal.get("run"):
            continue
        why.append(f"solo-running: lease held by job {lease.get('job')} (pid {lease.get('pid')})")
    cmd = shlex.split(os.environ.get("LANE_DOCKER_PS", "docker ps --format {{.Names}}"))
    allowed = set((rd(ROOT + "/conf/docker_ok.txt", "") or "").split()) | set((cal or {}).get("victim_containers", []))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        names = [x for x in r.stdout.split() if x not in allowed]
        if r.returncode != 0:
            why.append(f"{' '.join(cmd)} failed (rc {r.returncode}): the guard fails closed")
        elif names:
            why.append("docker container(s) running (a campaign cell runs in one): " + " ".join(names))
    except (OSError, subprocess.TimeoutExpired) as e:
        why.append(f"{' '.join(cmd)} could not run ({e}): the guard fails closed")
    return why


def solo_admit(job, pid, ttl, calibration=None):
    """G14, the refusal the other way round: a solo job asks to start. Refused while lane runs, co-runner processes or another solo lease are alive, unless it is the victim of the
    calibration named by `calibration` (conf/calibration.json valid for that run) and every alive lane run is a co-runner run of that same calibration. Returns (ok, line)."""
    cal = calibration_active()
    mine = bool(calibration and cal and cal.get("run") == calibration)
    holder = None
    for lease in solo_leases():
        if lease.get("job") != job:
            holder = holder or f"lease:{lease.get('job')}"
    for pf in sorted(glob.glob(ROOT + "/runs/*/plan.json")):
        run_dir, plan = os.path.dirname(pf), (jread(pf) or {})
        alive = [k for k in plan.get("lane_units", {}) if pid_ok(rd(f"{run_dir}/lane{k}/orch.pid", "0"), "lanes.py")]
        if alive and not (mine and plan.get("corunner") and plan.get("calibration") == calibration):
            holder = holder or f"{os.path.basename(run_dir)}:lane{alive[0]}"
    if not mine:
        names = corunner_names()
        for p, v in sorted(snap().items()):
            if v[0] in names and v[2] >= 0:
                holder = holder or f"corunner:{v[0]}({p})"
    if holder:
        return False, f"ADMIT REFUSED job={job} class=solo lane=solo reason=solo-needs-empty-host holder={holder}"
    os.makedirs(ROOT + "/solo", exist_ok=True)
    jwrite(f"{ROOT}/solo/{job}.lease", {"job": job, "pid": pid, "expires": time.time() + ttl, "calibration": calibration if mine else None, "t": time.time()})
    return True, f"ADMIT OK job={job} class=solo lane=solo locks=-"


# ---------------------------------------------------------------- study format
def load_study(d):
    s = json.load(open(os.path.join(d, "study.json")))
    sums = os.path.join(d, "SHA256SUMS")
    if os.path.exists(sums):
        for line in open(sums):
            if line.strip():
                want, name = line.split(None, 1)
                name = name.strip().lstrip("*")
                if sha256_file(os.path.join(d, name)) != want:
                    sys.exit(f"lanes.py: {name} changed since SHA256SUMS was written: a rule or harness change after registration is a new study (DECISIONS #240 point 8)")
    return s


def cmd_plan_write(a):
    study = load_study(a.study)
    prof = load_profile()
    problems, _warn = validate_profile(prof)
    if problems:
        sys.exit("lanes.py: host profile refused: " + "; ".join(problems))
    top = topology(prof=prof)
    only = [int(x) for x in a.only.split(",")] if a.only else None
    lane_map = {int(k): int(v) for k, v in (x.split("=") for x in a.lane_map.split(","))} if a.lane_map else {}
    bad = check_layout(top, a.lanes, only)
    if bad:
        sys.exit("lanes.py: layout refused: " + "; ".join(bad))
    sets = study["lane_sets"][a.set or str(a.lanes)]
    chosen = only or list(range(1, a.lanes + 1))
    lane_units = {}
    for k in chosen:                         # lane k = the k-th compare lane's cpus; its units are those of lane_map[k] (K3: a small unit set can run on any pair)
        src = str(lane_map.get(k, k))
        if src in sets:
            lane_units[str(k)] = {u: study["units"][u] for u in sets[src]}
    if not lane_units:
        sys.exit(f"lanes.py: no unit set for lanes {chosen} in set {a.set or a.lanes}")
    if os.path.exists(a.run_dir + "/plan.json"):
        sys.exit(f"lanes.py: {a.run_dir}/plan.json exists: a run id is used once (use a new --run)")
    os.makedirs(a.run_dir, exist_ok=True)
    offs = {k: 0.0 for k in lane_units} if a.corunner else {k: v for k, v in offsets(a.seed, max(chosen)).items() if k in lane_units}
    plan = {"study": os.path.abspath(a.study), "study_id": study["id"], "run_dir": a.run_dir, "seed": a.seed, "lanes": {k: top["lanes"][k] for k in lane_units},
            "idle_siblings": top["idle_siblings"], "harness_cpus": top["harness_cpus"], "offsets": offs, "lane_units": lane_units, "set": a.set or str(a.lanes),
            "until": a.until, "mem_gb": a.mem_gb, "written": time.time(), "siblings": top["siblings"], "corunner": bool(a.corunner), "calibration": a.calibration,
            "rounds_override": a.rounds, "profile": top["profile"], "lane_ids": {k: top["lane_ids"][k] for k in lane_units}}
    jwrite(a.run_dir + "/plan.json", plan)
    print(json.dumps({k: plan[k] for k in ("lanes", "offsets", "lane_units", "until", "mem_gb", "harness_cpus", "corunner", "calibration")}, indent=1, sort_keys=True))


# ---------------------------------------------------------------- the lane runner
class Halt(Exception):
    pass


def kill_group(pid, sig=signal.SIGTERM):
    """signal pid and every descendant of it (snapshot first): `timeout` puts the worker in its own process group, so killpg alone would leave it running; then the lane's systemd scope"""
    tab = proc_table(PROCROOT)
    kids = {pid}
    grew = True
    while grew:
        grew = False
        for q, p in tab.items():
            if p["ppid"] in kids and q not in kids:
                kids.add(q)
                grew = True
    for q in kids:
        try:
            os.kill(q, sig)
        except (ProcessLookupError, PermissionError):
            pass


def scope_name(run_dir, lane):
    return "abl-%s-l%s" % (re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(run_dir.rstrip("/"))), lane)


def kill_scope(run_dir, lane):
    """every process of the lane's memory-capped scope (nothing to do in the fake dry run)"""
    if not FAKE:
        subprocess.run(["systemctl", "--user", "kill", "--signal=SIGKILL", scope_name(run_dir, lane) + ".scope"], capture_output=True, timeout=20)


def cmd_run(a):
    plan = json.load(open(a.run_dir + "/plan.json"))
    study = load_study(plan["study"])
    lane, cpus = a.lane, ",".join(str(c) for c in plan["lanes"][str(a.lane)])
    units = plan["lane_units"][str(lane)]
    ldir = f"{a.run_dir}/lane{lane}"
    out = ldir + "/out"
    D = out + "/ab"
    for p in (D, ldir + "/work", ldir + "/tmp"):
        os.makedirs(p, exist_ok=True)
    logf = open(ldir + "/log", "a", buffering=1)
    seed, until = plan["seed"], plan["until"]
    st = {"lane": lane, "cpus": cpus, "round": None, "unit": None, "arm": None, "gate_wait_s": 0.0, "gate_arms": 0, "gate_ok": 0, "halt": None, "state": "start"}

    def log(msg):
        logf.write(time.strftime("%F %T ") + msg + "\n")

    def save():
        st["t"] = time.time()
        jwrite(ldir + "/state.json", st)

    last_guard = [0.0]

    def check(guard_every=5.0):
        for p in (ROOT + "/STOP", a.run_dir + "/STOP"):
            if os.path.exists(p):
                raise Halt("kill switch " + p)
        if time.time() >= until + GRACE_S:
            raise Halt("dead-man deadline + grace")
        if not no_turbo_ok():
            raise Halt("intel_pstate/no_turbo is not 1: turbo is on, no timed arm may start")
        if time.time() - last_guard[0] >= guard_every:
            last_guard[0] = time.time()
            why = guard()
            if why:
                raise Halt("campaign work is alive: " + "; ".join(why)[:400])

    def pause(secs):
        end = time.time() + secs
        while time.time() < end:
            check()
            time.sleep(min(1.0, max(0.0, end - time.time())))

    def temp_gate():
        """the campaign's temp_gate: wait until the package is at most GATE_MAX_C, poll GATE_POLL_S, at most GATE_CAP_S, then go on and say so"""
        t0, ok, tc = time.time(), False, None
        gmax = gate_max_c()
        while True:
            tc = pkg_temp_c()
            if gmax <= 0 or tc is None or tc <= gmax:
                ok = tc is not None
                break
            if time.time() - t0 >= GATE_CAP_S:
                break
            pause(GATE_POLL_S)
        w = round(time.time() - t0, 1)
        st["gate_wait_s"] += w
        st["gate_arms"] += 1
        st["gate_ok"] += 1 if ok else 0
        return {"gate_temp_c": tc, "gate_wait_s": w, "gate_ok": ok, "gate_max_c": gmax}

    def cool_to(ref):
        t0 = time.time()
        while ref is not None and (pkg_temp_c() or 0) > ref + COOL_TOL_C and time.time() - t0 < COOL_CAP_S:
            pause(1.0)

    def start_ticket():
        with open(a.run_dir + "/start.lock", "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                last = float(rd(a.run_dir + "/start.stamp", "0"))
            except ValueError:
                last = 0.0
            wait = last + START_GAP_S - time.time()
            if wait > 0:
                time.sleep(wait)
            with open(a.run_dir + "/start.stamp", "w") as sf:
                sf.write(str(time.time()))
            fcntl.flock(fh, fcntl.LOCK_UN)

    def done(u, k):
        return all(os.path.exists(f"{D}/{u}.{x}.{k}.meta") and os.path.exists(f"{D}/{u}.{x}.{k}.txt") and os.path.getsize(f"{D}/{u}.{x}.{k}.txt") > 0 for x in units[u])

    def drop(u, k):
        for x in units[u]:
            if os.path.exists(f"{D}/{u}.{x}.{k}.txt"):
                os.replace(f"{D}/{u}.{x}.{k}.txt", f"{D}/{u}.{x}.{k}.dropped")
            if os.path.exists(f"{D}/{u}.{x}.{k}.meta"):
                os.remove(f"{D}/{u}.{x}.{k}.meta")

    def sweep():
        seen = set()
        for f in glob.glob(D + "/*.txt") + glob.glob(D + "/*.meta"):
            u, _x, k = os.path.basename(f).rsplit(".", 3)[:3]
            if (u, k) not in seen and u in units:
                seen.add((u, k))
                if not done(u, int(k)):
                    log(f"unit {u} round {k} incomplete from an earlier start: dropped")
                    drop(u, int(k))

    mem_mb = int(plan["mem_gb"] * 1024)
    scope = [] if FAKE else ["systemd-run", "--user", "--scope", "--quiet", "--collect", f"--unit={scope_name(a.run_dir, lane)}", "-p", f"MemoryMax={mem_mb}M", "-p", "MemorySwapMax=0", "--"]
    fails = [0]

    def run_arm(u, arm, k, ref):
        f = f"{D}/{u}.{arm}.{k}"
        if os.path.exists(f + ".meta") and os.path.exists(f + ".txt") and os.path.getsize(f + ".txt") > 0:
            return ref
        check()
        gate = temp_gate()
        if ref is not None:
            cool_to(ref)
        start_ticket()
        check()
        p0, f0, th0 = pkg_temp_c(), lane_freq_khz(plan["lanes"][str(lane)]), throttle_ms(plan["lanes"][str(lane)])
        env = dict(os.environ, CPUS=cpus, LANE=str(lane), LANE_MEM_MB=str(mem_mb), LANE_WORK=ldir + "/work", TMPDIR=ldir + "/tmp", CS_FROM_RUN_AB="1", **{k2: str(v) for k2, v in study.get("env", {}).items()})
        cmd = scope + ["bash", os.path.join(plan["study"], study["run_one"]), u, arm]
        st.update(unit=u, arm=arm, round=k, state="arm")
        save()
        t0 = time.time()
        with open(f + ".txt", "w") as fo, open(f + ".err", "w") as fe:
            proc = subprocess.Popen(cmd, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
            with open(ldir + "/arm.pid", "w") as pf:
                pf.write(str(proc.pid))
            while True:
                try:
                    rc = proc.wait(timeout=1.0)
                    break
                except subprocess.TimeoutExpired:
                    try:
                        check()
                    except Halt:
                        kill_group(proc.pid)
                        time.sleep(3)
                        kill_group(proc.pid, signal.SIGKILL)
                        kill_scope(a.run_dir, lane)
                        raise
        t1 = time.time()
        p1, f1 = pkg_temp_c(), lane_freq_khz(plan["lanes"][str(lane)])
        meta = {"t0": t0, "t1": t1, "pkg_c": int(p0) if p0 is not None else 0, "throttle_ms": throttle_ms(plan["lanes"][str(lane)]) - th0, "ncores": len(plan["lanes"][str(lane)]), "lane": lane, "cpus": cpus, "rc": rc,
                "pkg_c_start": p0, "pkg_c_end": p1, "freq_khz_start": f0, "freq_khz_end": f1, "no_turbo": rd(SYSROOT + "/devices/system/cpu/intel_pstate/no_turbo")}
        meta.update(gate)
        with open(f + ".meta", "w") as fm:
            fm.write(json.dumps(meta))
        if re.search("^" + re.escape(study["check_line"].format(unit=u)) + "$", open(f + ".txt").read(), re.M):
            fails[0] = 0
        else:
            fails[0] += 1
            log(f"{u} {arm} round {k}: no check line ({fails[0]} in a row; see {f}.txt and {f}.err)")
        log(f"{u} {arm} round {k} done rc {rc} pkg {p0}->{p1} C freq {f0}->{f1} kHz gate_ok {gate['gate_ok']} wait {gate['gate_wait_s']} s")
        if fails[0] >= 3:
            raise Halt("3 runs in a row without the check line")
        return ref if ref is not None else p0

    def unit_round(u, k):
        if done(u, k):
            return
        j = jitter(seed, lane, k)
        log(f"round {k} unit {u}: seeded jitter {j} s")
        pause(j)
        ref = None
        try:
            for arm in arm_perm(units[u], k):
                ref = run_arm(u, arm, k, ref)
        except Halt:
            drop(u, k)
            raise

    def round_all(k):
        for u in unit_order(seed, lane, k, list(units)):
            if time.time() >= until:
                raise Halt("deadline: round %d unit %s not started" % (k, u))
            unit_round(u, k)

    def analyse():
        noise = f"{a.run_dir}/noise/lane{lane}.jsonl"
        env = dict(os.environ, SCORE_NOISE=("none" if FAKE and not os.path.exists(noise) else noise))
        cmd = [x.format(py=sys.executable, study=plan["study"], out=out) for x in study["score"]]
        with open(out + "/score.out", "w") as fo:
            return subprocess.run(cmd, stdout=fo, stderr=subprocess.STDOUT, env=env).returncode

    def last_round():
        m = -1
        for f in glob.glob(D + "/*.meta"):
            m = max(m, int(os.path.basename(f).rsplit(".", 2)[1]))
        return m

    with open(ldir + "/orch.pid", "w") as pf:
        pf.write(str(os.getpid()))
    arms_txt = [f"study {plan['study_id']} lane {lane} cpus {cpus} idle siblings {plan['idle_siblings']} harness {plan['harness_cpus']} seed {seed} offset {plan['offsets'][str(lane)]} s",
                f"units {json.dumps(units)}", f"mem cap {mem_mb} MiB (MemoryMax, MemorySwapMax=0), until {time.strftime('%F %T', time.localtime(until))}, grace {GRACE_S} s",
                f"gate {gate_max_c()} C poll {GATE_POLL_S} s cap {GATE_CAP_S} s; cool tol {COOL_TOL_C} C cap {COOL_CAP_S} s; start gap {START_GAP_S} s; jitter max {JITTER_MAX_S} s",
                f"kernel {rd(PROCROOT + '/version', '?')[:80]}", f"no_turbo {rd(SYSROOT + '/devices/system/cpu/intel_pstate/no_turbo')}",
                f"lanes.py sha256 {sha256_file(os.path.abspath(__file__))}"]
    arms_txt += [f"study file {n} sha256 {sha256_file(os.path.join(plan['study'], n))}" for n in study.get("files", []) if os.path.exists(os.path.join(plan['study'], n))]
    with open(out + "/arms.txt", "w") as fh:
        fh.write("\n".join(arms_txt) + "\n")
    rc = 0
    try:
        off = plan["offsets"][str(lane)]
        log(f"seeded start offset {off} s")
        st["state"] = "offset"
        save()
        pause(off)
        sweep()
        n, mx, step = plan.get("rounds_override") or study.get("rounds", 12), study.get("max_round", 20), study.get("topup_step", 2)
        for k in range(0, n + 1):
            round_all(k)
        while not plan.get("corunner"):          # a co-runner lane is load, not a measurement: no scoring
            st["state"] = "score"
            save()
            src = analyse()
            if src in (0, 5):
                break
            if src != 3:
                raise Halt(f"score failed (rc {src}): see {out}/score.out")
            a0 = last_round()
            if a0 >= mx:
                break
            for k in (a0 + 1, a0 + 2):
                if k <= mx and k <= a0 + step:
                    round_all(k)
        st["state"] = "ALLDONE"
        log("ALLDONE rounds 0..%d" % last_round())
    except Halt as h:
        st["state"], st["halt"], rc = "HALTED", str(h), 75
        log("HALT: " + str(h))
    save()
    return rc


# ---------------------------------------------------------------- the supervisor
def pid_ok(pid, needle):
    try:
        return needle in open(f"{PROCROOT}/{pid}/cmdline").read()
    except OSError:
        return False


def run_pids(run_dir):
    out = []
    for f in glob.glob(run_dir + "/lane*/orch.pid") + glob.glob(run_dir + "/lane*/arm.pid") + [run_dir + "/watch.pid", run_dir + "/noise.pid"]:
        v = rd(f)
        if v and v.isdigit() and os.path.exists(f"{PROCROOT}/{v}") and (pid_ok(int(v), "lanes.py") or pid_ok(int(v), "run_one")):
            out.append(int(v))
    return out


def cmd_kill_run(run_dir, why, keep=()):
    pids = [p for p in run_pids(run_dir) if p not in keep]
    for p in pids:
        kill_group(p)
    end = time.time() + 10
    while time.time() < end and any(os.path.exists(f"{PROCROOT}/{p}") for p in pids):
        time.sleep(0.5)
    for p in pids:
        if os.path.exists(f"{PROCROOT}/{p}"):
            kill_group(p, signal.SIGKILL)
    for f in glob.glob(run_dir + "/lane*/orch.pid"):
        kill_scope(run_dir, os.path.basename(os.path.dirname(f))[4:])
    time.sleep(1)
    left = [p for p in pids if os.path.exists(f"{PROCROOT}/{p}") and (rd(f"{PROCROOT}/{p}/stat", "x) Z").rsplit(")", 1)[-1].split() or ["?"])[0] != "Z"]
    with open(run_dir + "/STOPPED", "w") as fh:
        fh.write(f"{time.strftime('%F %T')} {why}\nsurvivors: {left}\n")
    return left


def lane_orphans(run_dir, plan):
    """G11: lanes whose orchestrator died without ALLDONE or HALTED (a crash, kill -9) and whose arm process or scope still runs: [(lane, arm_pid or None)]."""
    out = []
    for k in plan["lane_units"]:
        orch = rd(f"{run_dir}/lane{k}/orch.pid")
        if not orch or pid_ok(orch, "lanes.py"):
            continue
        state = (jread(f"{run_dir}/lane{k}/state.json") or {}).get("state")
        if state in ("ALLDONE", "HALTED"):
            continue
        arm = rd(f"{run_dir}/lane{k}/arm.pid")
        out.append((k, int(arm) if arm and arm.isdigit() and pid_ok(int(arm), "run_one") else None, state))
    return out


def reap_orphans(run_dir, plan, wl):
    for k, arm, state in lane_orphans(run_dir, plan):
        marker = f"{run_dir}/lane{k}/CRASHED"
        if not os.path.exists(marker):
            wl.write(f"{time.strftime('%F %T')} LANE DEAD: lane {k} orchestrator is gone in state {state}; arm pid {arm}; killing its arm and scope\n")
            with open(marker, "w") as fh:
                fh.write(f"{time.strftime('%F %T')} state {state}\n")
            kill_scope(run_dir, k)
        if arm:
            kill_group(arm)
            time.sleep(2)
            kill_group(arm, signal.SIGKILL)
            kill_scope(run_dir, k)
            wl.write(f"{time.strftime('%F %T')} ORPHAN killed: lane {k} arm pid {arm}\n")


def cmd_watch(a):
    plan = json.load(open(a.run_dir + "/plan.json"))
    with open(a.run_dir + "/watch.pid", "w") as fh:
        fh.write(str(os.getpid()))
    wl = open(a.run_dir + "/watch.log", "a", buffering=1)
    n = len(plan["lane_units"])
    t_start = time.time()
    reason = None
    while True:
        reap_orphans(a.run_dir, plan, wl)
        alive = {k: pid_ok(rd(f"{a.run_dir}/lane{k}/orch.pid", "0"), "lanes.py") for k in plan["lane_units"]}
        why = guard()
        if why:
            reason = "campaign work is alive: " + "; ".join(why)[:500]
        elif os.path.exists(ROOT + "/STOP") or os.path.exists(a.run_dir + "/STOP"):
            reason = "kill switch file"
        elif time.time() > plan["until"] + GRACE_S:
            reason = "dead-man deadline + grace"
        elif (mem_available_kb() or MEM_FLOOR_KB + 1) < MEM_FLOOR_KB:
            reason = "MemAvailable below 4 GiB"
        jwrite(a.run_dir + "/STATE.json", {"t": time.time(), "alive": alive, "n": n, "reason": reason, "pkg_c": pkg_temp_c(), "mem_available_kb": mem_available_kb()})
        if reason:
            wl.write(f"{time.strftime('%F %T')} STOP: {reason}\n")
            left = cmd_kill_run(a.run_dir, reason, keep=(os.getpid(),))
            wl.write(f"{time.strftime('%F %T')} killed; survivors {left}\n")
            return 20
        if t_start + 15 < time.time() and not any(alive.values()):
            wl.write(f"{time.strftime('%F %T')} every lane has exited\n")
            return 0
        time.sleep(WATCH_POLL_S)


# ---------------------------------------------------------------- the noise log (tools/laptop_noise.py's format, one file per lane)
BENCH = {"java", "python", "python3", "pytest", "docker", "dockerd", "containerd", "containerd-shim", "containerd-shim-runc-v2", "runc", "mvn", "javac", "uv", "ninja", "cc1plus", "gcc", "g++", "ld",
         "make", "cmake", "taskset", "nice", "arcadedb", "postgres", "milvus", "etcd", "minio", "qdrant", "mongod", "memgraph", "arangod", "surreal", "redis-server", "falkordb", "influxd", "duckdb",
         "elasticsearch", "crate"}


def snap():
    out = {}
    for d in os.listdir(PROCROOT):
        if not d.isdigit():
            continue
        s = rd(f"{PROCROOT}/{d}/stat")
        if not s:
            continue
        try:
            comm = s[s.index("(") + 1:s.rindex(")")]
            rest = s[s.rindex(")") + 2:].split()
            out[int(d)] = (comm, int(rest[11]) + int(rest[12]), int(rest[36]), int(rest[1]), rest[0])
        except (ValueError, IndexError):
            continue
    return out


def allowed(pid):
    for line in (rd(f"{PROCROOT}/{pid}/status", "") or "").splitlines():
        if line.startswith("Cpus_allowed_list:"):
            return set(parse_list(line.split(":", 1)[1]))
    return None


def cmd_noise(a):
    plan = json.load(open(a.run_dir + "/plan.json"))
    os.makedirs(a.run_dir + "/noise", exist_ok=True)
    with open(a.run_dir + "/noise.pid", "w") as fh:
        fh.write(str(os.getpid()))
    files = {k: open(f"{a.run_dir}/noise/lane{k}.jsonl", "a", buffering=1) for k in plan["lane_units"]}
    prev, t_prev = snap(), time.time()
    boot_prev = time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)
    thr_prev = {k: throttle_ms(plan["lanes"][k]) for k in files}
    n = 0
    seen_watch, gone = False, 0
    while True:
        time.sleep(a.every)
        cur, now = snap(), time.time()
        dt = max(now - t_prev, 0.001)
        boot = time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)
        slept = round(boot - boot_prev, 2)
        use = {p: (c[1] - prev[p][1]) / HZ / dt for p, c in cur.items() if p in prev and c[0] == prev[p][0]}
        ours_roots = [int(v) for v in (rd(f) for f in glob.glob(a.run_dir + "/lane*/orch.pid") + [a.run_dir + "/watch.pid", a.run_dir + "/noise.pid"]) if v and v.isdigit()]
        for pf in glob.glob(ROOT + "/runs/*/plan.json"):          # K2: the co-runner runs of the same root are ours, never OTHER-BENCH
            if os.path.dirname(pf) != a.run_dir and (jread(pf) or {}).get("corunner"):
                rdir = os.path.dirname(pf)
                ours_roots += [int(v) for v in (rd(f) for f in glob.glob(rdir + "/lane*/orch.pid") + [rdir + "/watch.pid", rdir + "/noise.pid"]) if v and v.isdigit()]
        ours = set(ours_roots)
        co_names = corunner_names()
        lset = lane_set_now()
        lset_hash = hashlib.sha256("|".join(lset).encode()).hexdigest()[:12]
        for p in cur:
            if p in ours:
                continue
            q, hops = cur[p][3], 0
            while q in cur and hops < 64:
                if q in ours:
                    ours.add(p)
                    break
                q, hops = cur[q][3], hops + 1
        cache = {}

        def al(p):
            if p not in cache:
                cache[p] = allowed(p)
            return cache[p]
        for k, fh in files.items():
            S, T = set(plan["lanes"][k]), set()
            for c in S:
                T |= set(plan["siblings"].get(str(c), [c]))
            T -= S
            busy = [p for p, u in use.items() if u > 0.05]
            roots, other, ob_roots, foreign, sibling_busy, lane_cores, co_cores = {}, 0.0, [], 0.0, 0.0, 0.0, 0.0
            for p in busy:
                comm, _t, cpu, _pp, _st = cur[p]
                A = al(p)
                if A and A <= S:
                    r, hops = p, 0
                    while hops < 64:
                        pp = cur[r][3]
                        if pp in cur and (al(pp) or set()) <= S and al(pp):
                            r, hops = pp, hops + 1
                        else:
                            break
                    roots[r] = cur[r][0]
                    lane_cores += use[p]
                    continue
                if cpu in T:
                    sibling_busy += use[p]
                if p in ours:
                    continue
                if comm in co_names:                          # K2: a registered co-runner (bwhog by default) is recorded, not OTHER-BENCH
                    co_cores += use[p]
                    continue
                if (comm in BENCH or comm.startswith("python")) and not (A and A <= set(plan["harness_cpus"])):   # python3.12 is a python
                    other += use[p]
                    ob_roots.append((use[p], f"{comm}({p})"))
                elif cpu in S | T:
                    foreign += use[p]
            thr = throttle_ms(plan["lanes"][k])
            noisy = foreign > 0.5 or sibling_busy > 0.25 or slept > 1.0
            rec = {"ts": round(now, 1), "foreign": {"lane+siblings": round(foreign, 2)}, "sibling_cores": round(sibling_busy, 2), "pkg_c": pkg_temp_c(), "freq_khz": lane_freq_khz(plan["lanes"][k]),
                   "throttle": thr - thr_prev[k], "slept_s": slept, "noisy": noisy, "timed_trees": len(roots), "timed_roots": [f"{c}({r})" for r, c in sorted(roots.items())],
                   "other_bench_cores": round(other, 2), "other_bench_roots": [f"{c}={u:.2f}" for u, c in sorted(ob_roots, reverse=True)[:5]], "lane_cores": round(lane_cores, 2), "co_runner_cores": round(co_cores, 2), "lane_set": lset, "lane_set_hash": lset_hash}
            thr_prev[k] = thr
            fh.write(json.dumps(rec) + "\n")
        prev, t_prev, boot_prev = cur, now, boot
        n += 1
        if a.once:
            return 0
        if os.path.exists(a.run_dir + "/STOPPED") or os.path.exists(ROOT + "/STOP") or os.path.exists(a.run_dir + "/STOP"):
            return 0
        # orphan guard (2026-11-15: 40 samplers of aborted dry runs were found 17 to 24 hours old): the run is over when its supervisor (watch.pid) was seen and is gone for 3 samples, or past its deadline plus grace
        wp = rd(a.run_dir + "/watch.pid")
        if wp and wp.isdigit():
            seen_watch = True
            gone = 0 if os.path.exists("/proc/" + wp) else gone + 1
        if (seen_watch and gone >= 3) or now > plan["until"] + GRACE_S + 600:
            return 0


def cmd_status(a):
    plan = json.load(open(a.run_dir + "/plan.json"))
    state = json.load(open(a.run_dir + "/STATE.json")) if os.path.exists(a.run_dir + "/STATE.json") else {}
    print(f"run {a.run_dir} study {plan['study_id']} seed {plan['seed']} set {plan['set']} until {time.strftime('%F %T', time.localtime(plan['until']))}; supervisor reason: {state.get('reason')}; pkg {state.get('pkg_c')} C")
    for k in sorted(plan["lane_units"], key=int):
        s = json.load(open(f"{a.run_dir}/lane{k}/state.json")) if os.path.exists(f"{a.run_dir}/lane{k}/state.json") else {}
        n = len(glob.glob(f"{a.run_dir}/lane{k}/out/ab/*.meta"))
        print(f"lane {k} cpus {plan['lanes'][k]} units {list(plan['lane_units'][k])}: {s.get('state')} round {s.get('round')} unit {s.get('unit')} arm {s.get('arm')}; {n} runs on disk; gate ok {s.get('gate_ok')}/{s.get('gate_arms')} waited {round(s.get('gate_wait_s', 0))} s; halt {s.get('halt')}")
    if os.path.exists(a.run_dir + "/STOPPED"):
        print(rd(a.run_dir + "/STOPPED"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("topology", "plan", "guard", "plan-write", "run", "watch", "noise", "status", "kill-run", "profile-check", "solo-admit", "solo-release", "calibration-open",
                 "calibration-close", "plan-lanes", "job-cpus"):
        sp = sub.add_parser(name)
        sp.add_argument("--lanes", type=int, default=3)
        sp.add_argument("--seed", default="0")
        sp.add_argument("--study")
        sp.add_argument("--set")
        sp.add_argument("--run-dir")
        sp.add_argument("--lane", type=int)
        sp.add_argument("--until", type=float, default=0.0)
        sp.add_argument("--mem-gb", type=float, default=12.0)
        sp.add_argument("--every", type=float, default=2.0)
        sp.add_argument("--once", action="store_true")
        sp.add_argument("--corunner", action="store_true")
        sp.add_argument("--only")
        sp.add_argument("--lane-map")
        sp.add_argument("--rounds", type=int)
        sp.add_argument("--calibration")
        sp.add_argument("--profile")
        sp.add_argument("--job")
        sp.add_argument("--class", dest="cls")
        sp.add_argument("--cores")
        sp.add_argument("--pid", type=int)
        sp.add_argument("--ttl", type=float, default=3600.0)
        sp.add_argument("--run")
        sp.add_argument("--regex", action="append", default=[])
        sp.add_argument("--container", action="append", default=[])
    a = ap.parse_args()
    global PROFILE_ENV
    if a.profile:
        PROFILE_ENV = a.profile
    if a.cmd == "profile-check":
        prof = load_profile()
        bad, warn = validate_profile(prof)
        for w in warn:
            print("WARN  " + w)
        for b in bad:
            print("FAIL  " + b)
        print(("PASS  " if not bad else "FAIL  ") + f"host profile {prof.get('host', {}).get('name', '?')} ({prof['_path']}) against this host's topology: {len(bad)} problem(s), {len(warn)} warning(s)")
        return 1 if bad else 0
    if a.cmd == "job-cpus":
        ok, res = job_cpus(load_profile(), a.cls or "bulk", a.cores)
        if ok:
            print(",".join(str(c) for c in res))
            return 0
        print(f"ADMIT REFUSED class={a.cls or 'bulk'} reason={res} cores={a.cores or '-'}")
        return 4
    if a.cmd == "plan-lanes":
        print(" ".join(sorted(json.load(open(a.run_dir + "/plan.json"))["lane_units"], key=int)))
        return 0
    if a.cmd == "solo-admit":
        ok, line = solo_admit(a.job, a.pid or os.getppid(), a.ttl, a.calibration)
        print(line)
        return 0 if ok else 4
    if a.cmd == "solo-release":
        try:
            os.remove(f"{ROOT}/solo/{a.job}.lease")
        except OSError:
            pass
        print(f"solo lease of {a.job} released")
        return 0
    if a.cmd == "calibration-open":
        cur = calibration_active()
        if cur and cur.get("run") != a.run:
            print(f"REFUSED: calibration {cur.get('run')} is active (pid {cur.get('pid')})")
            return 4
        if not a.run or not a.pid or not (a.regex or a.container):
            print("calibration-open needs --run --pid and at least one --regex or --container")
            return 2
        os.makedirs(ROOT + "/conf", exist_ok=True)
        jwrite(ROOT + "/conf/calibration.json", {"run": a.run, "pid": a.pid, "expires": time.time() + a.ttl, "victim_regexes": a.regex, "victim_containers": a.container, "t": time.time()})
        print(f"calibration {a.run} open for {a.ttl:.0f} s while pid {a.pid} lives: victim regexes {a.regex}, containers {a.container}")
        return 0
    if a.cmd == "calibration-close":
        try:
            os.remove(ROOT + "/conf/calibration.json")
        except OSError:
            pass
        print("calibration closed")
        return 0
    if a.cmd == "topology":
        top = topology()
        print(json.dumps(dict(top, layout_problems=check_layout(top, min(a.lanes, max(top["n_max"], 1))) + validate_profile(load_profile())[0]), indent=1, sort_keys=True))
        return 0
    if a.cmd == "plan":
        top = topology()
        print(json.dumps({"seed": a.seed, "lanes": {k: top["lanes"][k] for k in top["lanes"] if int(k) <= a.lanes}, "offsets_s": offsets(a.seed, a.lanes),
                          "phase_order": ["solo", "parallel"] if u01(a.seed, "phase") < 0.5 else ["parallel", "solo"], "harness_cpus": top["harness_cpus"], "idle_siblings": top["idle_siblings"]}, indent=1, sort_keys=True))
        return 0
    if a.cmd == "guard":
        why = guard()
        for w in why:
            print("REFUSED: " + w)
        print("guard: " + ("clean" if not why else f"{len(why)} reason(s)"))
        return 1 if why else 0
    if a.cmd == "plan-write":
        cmd_plan_write(a)
        return 0
    if a.cmd == "run":
        return cmd_run(a)
    if a.cmd == "watch":
        return cmd_watch(a)
    if a.cmd == "noise":
        return cmd_noise(a)
    if a.cmd == "status":
        cmd_status(a)
        return 0
    if a.cmd == "kill-run":
        left = cmd_kill_run(a.run_dir, "kill-run by hand")
        print("survivors:", left)
        return 1 if left else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
