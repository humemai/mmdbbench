#!/usr/bin/env python3
"""REMOVE WHEN: the mini lane studies (native-ab-20261022, jvm-aot-ab-20261022) are finished and fetched. Standard library only; run as `python3 -I lane_check.py ...` on mini.
lane_check.py is the decision part of the mini lane drivers (one copy per study folder, identical bytes). Subcommands, exit code 0 = "yes":
  verdict --lane N [--require-lane1]   reads $AB/out/mini-lanes-aa-20261022/score-on-mini.txt (+ score.json as a cross-check). Exit 0 = start. Exit 3 = lane N failed the pass rule,
                                       4 = lane N passed but lane 1 (the main stage queue) failed, 5 = no verdict (file missing, lane missing, text and json disagree). Prints the reason.
  pending                              exit 0 (prints the stage id) when a live stage script qMAnn.sh has its predecessor done but has not logged START/SKIP/ABORT: the stage waits for its alone gate
                                       (no foreign container, load1 < 1.0), so a lane must not start a new run now (its load would hold the stage back). Exit 1 otherwise.
  conflict --cpus 6,8 [--sibs 7,9] [--self PID] [--pinned-only] [--window 3]
                                       exit 0 (prints why) when something this driver does not own is on the lane: (1) a process pinned (Cpus_allowed_list a proper subset of the online CPUs) to a set that
                                       overlaps the lane CPUs or their SMT siblings, kernel threads and PID's own process tree excluded; (2) unless --pinned-only: any lane CPU or sibling more than 10 percent busy
                                       over the window. Flag file ~/ab-2610/conf/lanes-allow-pinned-overlap switches check (1) off (check (2) stays). Exit 1 = lane free."""
import glob, json, os, re, sys, time

HOME = os.path.expanduser("~")
AB = os.environ.get("AB", HOME + "/ab-2610")
STATUS = os.environ.get("S", HOME + "/STATUS.txt")
CAL = os.environ.get("LANE_CAL", AB + "/out/mini-lanes-aa-20261022")
PROC = os.environ.get("LANE_PROC", "/proc")
ALLOW_FLAG = AB + "/conf/lanes-allow-pinned-overlap"


def cpuset(s):
    out = set()
    for part in (s or "").replace("\n", "").split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default


def verdict():
    lane = int(arg("--lane"))
    me, l1 = f"t3-l{lane}", "t3-l1"
    try:
        txt = open(CAL + "/score-on-mini.txt", errors="replace").read()
    except OSError:
        print("no verdict: score-on-mini.txt is missing (the calibration was skipped or failed before scoring)"); return 5
    lines = txt.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^\s*figure total\b", l)), None)
    if start is None:
        print("no verdict: score-on-mini.txt has no 'figure total' block (C1 had no result?)"); return 5
    v = {}
    for l in lines[start + 1:]:
        if re.match(r"^\s*figure \w+", l):
            break
        m = re.match(r"^\s+(t3-l[123]): (PASS|FAIL)\b", l)
        if m:
            v[m.group(1)] = m.group(2)
    try:  # cross-check with score.json (written by score.py next to the text)
        js = json.load(open(CAL + "/score.json"))["pass"]["per_lane"]
        for k, ok in js.items():
            if k in v and (v[k] == "PASS") != bool(ok):
                print(f"no verdict: score-on-mini.txt says {k} {v[k]} but score.json says {ok}"); return 5
    except (OSError, KeyError, ValueError):
        pass
    if me not in v:
        print(f"no verdict: no {me} line in the 'figure total' block"); return 5
    if v[me] != "PASS":
        print(f"lane {lane} ({me}) FAILED the calibration pass rule: {v[me]}"); return 3
    if "--require-lane1" in sys.argv and me != l1 and v.get(l1) != "PASS":
        print(f"lane {lane} passed, but lane 1 (the main stage queue's lane) is {v.get(l1, 'missing')}: not started next to the main queue"); return 4
    print(f"lane {lane} passed" + (f"; lane 1 {v.get(l1)}" if me != l1 else "")); return 0


def live_stage_ids():
    ids = set()
    for d in glob.glob(PROC + "/[0-9]*"):
        try:
            args = open(d + "/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        for a in args[:3]:
            m = re.search(rb"(?:^|/)qMA(\d+)\.sh$", a)
            if m:
                ids.add(int(m.group(1)))
    return ids


def pending():
    try:
        lines = [l.rstrip("\n") for l in open(STATUS, errors="replace")]
    except OSError:
        return 1
    live = live_stage_ids()
    done = lambda n: f"qMA{n:02d} ALL-DONE" in lines or any(f"] STOPPED qMA{n:02d} by hand" in l for l in lines)
    started = lambda n: any(re.search(rf"qMA{n:02d} (START|SKIP|ABORT)", l) for l in lines)
    for n in sorted(live):
        if not started(n) and not done(n) and (done(n - 1) or (n - 1) not in live):
            print(f"qMA{n:02d}"); return 0
    return 1


def tree(root):
    kids, pid_of = {}, {}
    for d in glob.glob(PROC + "/[0-9]*"):
        try:
            s = open(d + "/stat").read(); rest = s[s.rindex(")") + 2:].split()
            kids.setdefault(int(rest[1]), []).append(int(d.rsplit("/", 1)[1]))
        except (OSError, ValueError, IndexError):
            pass
    out, todo = set(), [root]
    while todo:
        p = todo.pop()
        if p not in out:
            out.add(p); todo += kids.get(p, [])
    return out


def ancestors(pid):
    out = set()
    while pid > 1:
        out.add(pid)
        try:
            s = open(f"{PROC}/{pid}/stat").read(); pid = int(s[s.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def cpu_times():
    out = {}
    for l in open(PROC + "/stat"):
        m = re.match(r"cpu(\d+) (.*)", l)
        if m:
            f = [int(x) for x in m.group(2).split()[:8]]
            out[int(m.group(1))] = (sum(f), f[3] + f[4])
    return out


def conflict():
    lane = cpuset(arg("--cpus")) | cpuset(arg("--sibs", ""))
    mine = ancestors(os.getpid())
    if arg("--self"):
        mine |= tree(int(arg("--self")))
    if not os.path.exists(ALLOW_FLAG):
        online = cpuset(open("/sys/devices/system/cpu/online").read())
        for d in glob.glob(PROC + "/[0-9]*"):
            pid = int(d.rsplit("/", 1)[1])
            if pid in mine:
                continue
            try:
                if not open(d + "/cmdline", "rb").read().strip(b"\0"):
                    continue  # kernel thread or zombie
                st = open(d + "/status").read()
                m = re.search(r"^Cpus_allowed_list:\s*(\S+)", st, re.M)
                name = re.search(r"^Name:\s*(\S+)", st, re.M).group(1)
                mask = cpuset(m.group(1))
            except (OSError, AttributeError, ValueError):
                continue
            if mask and not mask >= online and mask & lane:
                cmd = open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")[:100]
                print(f"pid {pid} ({name}) is pinned to CPUs {m.group(1)}, overlapping the lane {sorted(lane)}: {cmd}"); return 0
    if "--pinned-only" not in sys.argv:
        a = cpu_times(); time.sleep(float(arg("--window", "3"))); b = cpu_times()
        for c in sorted(lane):
            if c in a and c in b and b[c][0] > a[c][0]:
                busy = 1.0 - (b[c][1] - a[c][1]) / (b[c][0] - a[c][0])
                if busy > float(os.environ.get("LANE_BUSY_MAX", "0.10")):
                    print(f"CPU {c} of the lane is {busy * 100:.0f} percent busy with work this driver does not own"); return 0
    return 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"verdict": verdict, "pending": pending, "conflict": conflict}[cmd]())
