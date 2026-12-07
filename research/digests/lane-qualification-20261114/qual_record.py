#!/usr/bin/env python3
"""qual_record.py: E5, the host QUALIFICATION RECORD. One page of `key: value` lines that a host gets after it repeats the lane qualification (E1 to E4).
A new host (the owner's new mini of February 2027) repeats the experiments and writes its own record; this script gives the template, reads the host facts and validates the record.

  qual_record.py template              print the empty record (every value FILL_ME: the validator refuses it)
  qual_record.py facts [--root /]      print the host facts lines (kernel, cpu_model, turbo, governor, epp, ram_gib, smt) read from /proc and /sys, read-only
  qual_record.py check FILE            validate a record: exit 0 = valid, 1 = problems printed
  qual_record.py --selftest            plain-function tests on synthetic records and a fake /proc and /sys tree

A record is valid when: every key is present once, every value is in its set, the date is YYYY-MM-DD, the two hashes are 64 hex digits, the lane layout parses and
its lanes are disjoint, `beside_allowed` is EXACTLY the set of class:arm calibrations that are ACCEPTED, the verdict follows from the parts, no value is
FILL_ME or TODO, and the file has at most 100 lines (one page).
"""
import os
import re
import sys

CLASSES = ("cpu_short", "mid", "memory_heavy")
ARMS = ("h6", "l1", "l2")
CAL = {"ACCEPTED", "REJECTED", "NOT-ACCEPTED", "INVALID", "NOT-RUN", "N/A"}
E4_IDS = ("M1", "M2", "M2W", "M3", "M4", "M5", "M6", "M7", "L1", "L2", "L3", "L4", "L5", "L6", "B1", "B2")
E4_WORKER = {"M2W", "M3", "B1", "B2"}      # cases that need the Worker's admission control: GAP is allowed until it exists
SCALARS = {"record_version": {"1"}, "host": None, "date": None, "ran_by": None, "kernel": None, "cpu_model": None, "turbo": {"on", "off"}, "governor": None,
           "epp": None, "ram_gib": None, "smt": {"on", "off", "none"}, "lane_layout": None, "prereg_sha256": None, "scripts_sha256": None,
           "e1_pilot": {"PASS-N3", "PASS-N2", "PASS-N1", "FAIL", "NOT-RUN"}, "e1_run_ids": None,
           "lock.bw_heavy": {"TOLERATED", "MOVES", "REPEAT", "NOT-RUN", "N/A"}, "lock.io_heavy": {"TOLERATED", "MOVES", "REPEAT", "NOT-RUN", "N/A"},
           "beside_allowed": None, "absolute_rows_allowed": {"yes", "no"}, "verdict": {"QUALIFIED", "PARTIAL", "NOT-QUALIFIED"}, "notes": None}
KEYS = list(SCALARS)[:-4] + [f"cal.{c}.{a}" for c in CLASSES for a in ARMS] + [f"shape.{c}" for c in CLASSES] + [f"e4.{i}" for i in E4_IDS] + ["beside_allowed", "absolute_rows_allowed", "verdict", "notes"]
KEYS = [k for k in KEYS if k not in ("lock.bw_heavy", "lock.io_heavy")]
KEYS.insert(KEYS.index("e4.M1"), "lock.io_heavy")
KEYS.insert(KEYS.index("lock.io_heavy"), "lock.bw_heavy")


def template():
    return "\n".join([f"{k}: FILL_ME" for k in KEYS]) + "\n"


def rd(path, default=None):
    try:
        return open(path).read().strip()
    except OSError:
        return default


def facts(root="/"):
    j = lambda *p: os.path.join(root, *p)
    model = next((ln.split(":", 1)[1].strip() for ln in (rd(j("proc/cpuinfo"), "") or "").splitlines() if ln.startswith("model name")), "unknown")
    nt = rd(j("sys/devices/system/cpu/intel_pstate/no_turbo"))
    boost = rd(j("sys/devices/system/cpu/cpufreq/boost"))
    turbo = "off" if nt == "1" else "on" if nt == "0" else "on" if boost == "1" else "off" if boost == "0" else "unknown"
    mem = next((int(ln.split()[1]) for ln in (rd(j("proc/meminfo"), "") or "").splitlines() if ln.startswith("MemTotal")), 0)
    smt = rd(j("sys/devices/system/cpu/smt/active"))
    return {"kernel": os.uname().release if root == "/" else (rd(j("proc/sys/kernel/osrelease"), "unknown")), "cpu_model": model, "turbo": turbo,
            "governor": rd(j("sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"), "unknown"),
            "epp": rd(j("sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"), "unknown"),
            "ram_gib": str(round(mem / 1048576)), "smt": "on" if smt == "1" else "off" if smt == "0" else "none"}


def parse(text):
    out, problems = {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        k, sep, v = line.partition(":")
        if not sep:
            problems.append(f"line {n}: not key: value")
            continue
        if k.strip() in out:
            problems.append(f"line {n}: {k.strip()} appears twice")
        out[k.strip()] = v.strip()
    return out, problems


def cpus(s):
    out = set()
    for part in s.split(","):
        lo, _, hi = part.strip().partition("-")
        out |= set(range(int(lo), int(hi or lo) + 1))
    return out


def check(text):
    rec, problems = parse(text)
    if len(text.splitlines()) > 100:
        problems.append("more than 100 lines: a record is one page")
    for k in KEYS:
        if k not in rec:
            problems.append(f"missing key {k}")
    for k in rec:
        if k not in KEYS:
            problems.append(f"unknown key {k}")
    for k, v in rec.items():
        if not v or "FILL_ME" in v or "TODO" in v:
            problems.append(f"{k}: empty, FILL_ME or TODO")
    if problems and any("missing key" in p for p in problems):
        return problems
    for k, allowed in SCALARS.items():
        if allowed and k in rec and rec[k] not in allowed:
            problems.append(f"{k}: {rec[k]!r} not in {sorted(allowed)}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", rec.get("date", "")):
        problems.append("date: not YYYY-MM-DD")
    for k in ("prereg_sha256", "scripts_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", rec.get(k, "")):
            problems.append(f"{k}: not 64 hex digits")
    lanes = {}
    try:
        for item in rec["lane_layout"].split(";"):
            name, _, c = item.strip().partition("=")
            lanes[name.strip()] = cpus(c)
    except ValueError:
        problems.append("lane_layout: cannot parse `name=cpus; name=cpus`")
    if lanes:
        names = sorted(lanes)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if lanes[a] & lanes[b] and {a, b} != {"solo", "solo"} and not ("solo" in (a, b) and (a.startswith("compare") or b.startswith("compare"))):
                    problems.append(f"lane_layout: {a} and {b} share cpus {sorted(lanes[a] & lanes[b])}")
        n_cmp = sum(1 for n in lanes if n.startswith("compare"))
        want = {"PASS-N3": 3, "PASS-N2": 2, "PASS-N1": 1}.get(rec.get("e1_pilot"), 0)
        if n_cmp < want:
            problems.append(f"e1_pilot {rec.get('e1_pilot')} needs {want} compare lanes in lane_layout, found {n_cmp}")
    accepted = {f"{c}:{a}" for c in CLASSES for a in ARMS if rec.get(f"cal.{c}.{a}") == "ACCEPTED"}
    listed = set() if rec.get("beside_allowed") == "none" else {x.strip() for x in rec.get("beside_allowed", "").split(",") if x.strip()}
    if listed != accepted:
        problems.append(f"beside_allowed {sorted(listed)} is not the set of ACCEPTED calibrations {sorted(accepted)}")
    if rec.get("turbo") == "on" and rec.get("absolute_rows_allowed") != "no":
        problems.append("turbo is on: absolute_rows_allowed must be no (relative numbers only)")
    if rec.get("lock.bw_heavy") == "MOVES" and any(x.endswith(":h6") for x in listed):
        problems.append("lock.bw_heavy MOVES but a hog-6 arm is listed as allowed beside a solo cell")
    for i in E4_IDS:
        v = rec.get(f"e4.{i}")
        ok = {"PASS", "FAIL", "NOT-RUN", "GAP"} if i in E4_WORKER else {"PASS", "FAIL", "NOT-RUN"}
        if v not in ok and v is not None:
            problems.append(f"e4.{i}: {v!r} not in {sorted(ok)}")
    for k in (f"cal.{c}.{a}" for c in CLASSES for a in ARMS):
        if rec.get(k) not in CAL and k in rec:
            problems.append(f"{k}: {rec[k]!r} not in {sorted(CAL)}")
    for c in CLASSES:
        if rec.get(f"shape.{c}") not in {"SAME", "SHIFTED", "NOT-RUN", "N/A"}:
            problems.append(f"shape.{c}: not SAME, SHIFTED, NOT-RUN or N/A")
    e4_bad = [i for i in E4_IDS if rec.get(f"e4.{i}") in ("FAIL", "NOT-RUN") or (rec.get(f"e4.{i}") == "GAP" and i not in E4_WORKER)]
    full = rec.get("e1_pilot", "").startswith("PASS") and not e4_bad
    if rec.get("verdict") == "QUALIFIED" and not full:
        problems.append(f"verdict QUALIFIED needs a passing pilot and no FAIL or NOT-RUN in E4 (found e1_pilot {rec.get('e1_pilot')}, e4 {e4_bad})")
    if rec.get("verdict") == "NOT-QUALIFIED" and rec.get("e1_pilot", "").startswith("PASS") and not e4_bad:
        problems.append("verdict NOT-QUALIFIED although the pilot passed and E4 has no failure")
    return problems


def selftest():
    import tempfile
    t = template()
    assert t.count("\n") == len(KEYS) == len(set(KEYS)) and "e4.B2: FILL_ME" in t and "cal.mid.l2: FILL_ME" in t
    assert any("FILL_ME" in p for p in check(t))
    rec = {k: "NOT-RUN" for k in KEYS}
    rec.update({"record_version": "1", "host": "mini", "date": "2026-12-01", "ran_by": "agent session", "kernel": "7.0.0-31-generic", "cpu_model": "12th Gen Intel(R) Core(TM) i9-12900HK",
                "turbo": "off", "governor": "powersave", "epp": "balance_performance", "ram_gib": "61", "smt": "on",
                "lane_layout": "solo=0-11; compare1=0,2; compare2=4,6; compare3=8,10; bulk=12-17; sys=18,19", "prereg_sha256": "a" * 64, "scripts_sha256": "b" * 64,
                "e1_pilot": "PASS-N3", "e1_run_ids": "p3-n3,p3-solo", "lock.bw_heavy": "TOLERATED", "lock.io_heavy": "TOLERATED", "absolute_rows_allowed": "yes",
                "verdict": "QUALIFIED", "notes": "synthetic"})
    for c in CLASSES:
        rec[f"shape.{c}"] = "SAME"
        for a in ARMS:
            rec[f"cal.{c}.{a}"] = "ACCEPTED"
    for i in E4_IDS:
        rec[f"e4.{i}"] = "PASS"
    rec["beside_allowed"] = ",".join(f"{c}:{a}" for c in CLASSES for a in ARMS)
    body = lambda r: "\n".join(f"{k}: {r[k]}" for k in KEYS) + "\n"
    assert check(body(rec)) == [], check(body(rec))
    bad = dict(rec, cal_x="1")
    assert any("unknown key" in p for p in check(body(bad) + "cal_x: 1\n"))
    assert any("beside_allowed" in p for p in check(body(dict(rec, **{"cal.mid.l2": "REJECTED"}))))                        # the list must follow the verdicts
    assert check(body(dict(rec, **{"cal.mid.l2": "REJECTED", "beside_allowed": ",".join(f"{c}:{a}" for c in CLASSES for a in ARMS if (c, a) != ("mid", "l2"))}))) == []
    assert any("turbo is on" in p for p in check(body(dict(rec, turbo="on"))))
    assert any("QUALIFIED needs" in p for p in check(body(dict(rec, **{"e4.M4": "FAIL"}))))
    assert check(body(dict(rec, **{"e4.M2W": "GAP"}))) == []                                                                # a Worker-only case may be a GAP
    assert any("e4.M4" in p for p in check(body(dict(rec, **{"e4.M4": "GAP"}))))
    assert any("share cpus" in p for p in check(body(dict(rec, lane_layout="solo=0-11; compare1=0,2; compare2=2,4; compare3=8,10"))))
    assert any("needs 3 compare lanes" in p for p in check(body(dict(rec, lane_layout="solo=0-11; compare1=0,2; compare2=4,6"))))
    assert any("not 64 hex" in p for p in check(body(dict(rec, prereg_sha256="abc"))))
    assert any("not YYYY-MM-DD" in p for p in check(body(dict(rec, date="14 Nov 2026"))))
    assert any("hog-6" in p for p in check(body(dict(rec, **{"lock.bw_heavy": "MOVES"}))))
    assert any("more than 100" in p for p in check(body(rec) + "\n".join("# x" for _ in range(100))))
    assert any("twice" in p for p in check(body(rec) + "host: mini\n"))
    with tempfile.TemporaryDirectory() as td:
        for rel, val in (("proc/cpuinfo", "processor : 0\nmodel name\t: Test CPU 1\n"), ("proc/meminfo", "MemTotal:       64000000 kB\n"), ("proc/sys/kernel/osrelease", "9.9.9\n"),
                         ("sys/devices/system/cpu/intel_pstate/no_turbo", "1\n"), ("sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", "powersave\n"),
                         ("sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference", "balance_performance\n"), ("sys/devices/system/cpu/smt/active", "1\n")):
            p = os.path.join(td, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(val)
        f = facts(td)
        assert f == {"kernel": "9.9.9", "cpu_model": "Test CPU 1", "turbo": "off", "governor": "powersave", "epp": "balance_performance", "ram_gib": "61", "smt": "on"}, f
        os.remove(os.path.join(td, "sys/devices/system/cpu/intel_pstate/no_turbo"))
        assert facts(td)["turbo"] == "unknown"
    print("qual_record selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["template"]:
        sys.stdout.write(template())
        return 0
    if argv[:1] == ["facts"]:
        for k, v in facts(argv[argv.index("--root") + 1] if "--root" in argv else "/").items():
            print(f"{k}: {v}")
        return 0
    if argv[:1] == ["check"] and len(argv) == 2:
        problems = check(open(argv[1]).read())
        print("record valid" if not problems else "\n".join(problems))
        return 1 if problems else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
