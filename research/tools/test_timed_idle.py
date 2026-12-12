#!/usr/bin/env python3
"""Synthetic tests for timed_idle.foreign (no load, no /proc writes): python3 tools/test_timed_idle.py"""

import importlib.machinery
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_loader(
        name, importlib.machinery.SourceFileLoader(name, os.path.join(HERE, name + ".py"))
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ln, ti = load("laptop_noise"), load("timed_idle")
HZ, DT, T, ALL = ln.HZ, 1.5, {6, 7}, set(range(16))
fails = []


def world(procs, allowed):
    cur = {p: (c, int(b * HZ * DT) + 1000, 0, pp, 0) for p, (c, pp, b) in procs.items()}
    prev = {p: (c, 1000, 0, pp, 0) for p, (c, pp, b) in procs.items()}
    return cur, prev, (lambda pid: allowed.get(pid, ALL))


def run(procs, allowed, own=None, declared=()):
    cur, prev, al = world(procs, allowed)
    return ti.foreign(ln, cur, prev, DT, T, own, declared, allowed=al)


def check(name, got, want):
    ok = got == want
    print(("PASS " if ok else "FAIL ") + f"{name}: {got}")
    if not ok:
        fails.append(name)


base = {1: ("systemd", 0, 0), 50: ("systemd", 1, 0)}
# the study: driver bash 100 (the caller, --own 100) -> run_one bash 101 -> pinned python 102
study = {100: ("bash", 50, 0), 101: ("bash", 100, 0), 102: ("python3", 101, 1.0)}
check("only the caller's own tree: idle", run({**base, **study}, {102: {6, 7}}, own=101), [])
check("nothing pinned and busy: idle", run({**base, 100: ("bash", 50, 0)}, {}, own=100), [])
# a container of the previous study still busy: its shim is the root
shim = {300: ("containerd-shim", 1, 0), 301: ("java", 300, 0.8)}
check(
    "foreign busy container: reported",
    run({**base, **study, **shim}, {102: {6, 7}, 301: {6, 7}}, own=101),
    ["containerd-shim(300)"],
)
check(
    "the same container declared own (NIGHT_OWN_PIDS): idle",
    run({**base, **study, **shim}, {102: {6, 7}, 301: {6, 7}}, own=101, declared={300}),
    [],
)
check(
    "a foreign container that is idle: not reported",
    run({**base, **study, 300: ("containerd-shim", 1, 0), 301: ("java", 300, 0.01)}, {301: {6, 7}}, own=101),
    [],
)
check(
    "a busy process NOT pinned in the timed cores: not this check's business",
    run({**base, **study, **shim}, {102: {6, 7}}, own=101),
    [],
)
# a second study started by hand (setsid, re-parented to systemd --user): its pinned top is the root
check(
    "second study by hand: reported",
    run({**base, **study, 400: ("busy", 50, 1.0)}, {102: {6, 7}, 400: {6, 7}}, own=101),
    ["busy(400)"],
)
# the caller's own leftover from the previous arm (a descendant of the caller) is own
check(
    "own descendant still busy: idle",
    run({**base, **study, 103: ("java", 101, 1.0)}, {102: {6, 7}, 103: {6, 7}}, own=101),
    [],
)
print("ALL PASS" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
