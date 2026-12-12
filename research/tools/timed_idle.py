#!/usr/bin/env python3
"""timed_idle.py [--own PID] [--wait S=1.5]: exit 0 when no busy process tree OTHER than the caller's own is pinned inside the laptop's timed cores, exit 1 and print the roots when one is (2026-10-25).

Why: night_lib.sh's night_gate runs it before every timed run, so a round does not start while another job (a container of the previous study still shutting down, a job
started by hand, a second study that skipped the lock) is busy on cores 6,7. tools/ab.py would drop that round as a COLLISION and mark the study weak; waiting avoids losing it.
It is a live reading, not the sampler's log: two /proc snapshots S seconds apart, then laptop_noise.timed_trees (the same definition of "busy pinned tree" the sampler and
ab.py use: a process not a kernel thread, Cpus_allowed_list inside the timed set, more than 0.05 core, grouped under its nearest unpinned ancestor).
Own = roots that are an ancestor, the process itself or a descendant of --own PID (the study's driver shell), or a pid listed in $NIGHT_OWN_PIDS (comma or space separated: a
server container's containerd-shim pid, which is not a descendant of the study). The study's own idle server is not busy at gate time; if it still is (just started, JIT),
the gate waits for it too, which is what a clean round wants.
Timed cores: $LAPTOP_TIMED_CPUS (default 6,7), as the sampler. Read-only. Exit 2 on an internal error (callers treat it as idle: the check must never stop a study).
"""

import importlib.machinery
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load_noise():
    spec = importlib.util.spec_from_loader(
        "laptop_noise", importlib.machinery.SourceFileLoader("laptop_noise", os.path.join(HERE, "laptop_noise.py"))
    )
    ln = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ln)
    return ln


def own_pids(cur, own_pid, declared=()):
    """pids that belong to the caller: itself, its ancestors, its descendants, and the declared extra pids."""
    own = set(declared)
    if own_pid is None:
        return own
    p = own_pid
    while p in cur and p > 1:
        own.add(p)
        p = cur[p][3]
    kids = {}
    for pid, rec in cur.items():
        kids.setdefault(rec[3], []).append(pid)
    todo = [own_pid]
    while todo:
        q = todo.pop()
        if q in own and q != own_pid:
            continue
        own.add(q)
        todo.extend(kids.get(q, []))
    return own


def foreign(ln, cur, prev, dt, timed, own_pid=None, declared=(), busy=0.05, allowed=None):
    """sorted ["comm(pid)", ...] of the busy pinned trees whose root is not the caller's. `allowed` is injectable for tests."""
    rp = set()
    kw = {"allowed": allowed} if allowed else {}
    ln.timed_trees(cur, prev, dt, timed, busy, root_pids=rp, **kw)
    own = own_pids(cur, own_pid, declared)
    return sorted(f"{cur[r][0]}({r})" for r in rp if r not in own)


def main():
    a = sys.argv[1:]
    own_pid = int(a[a.index("--own") + 1]) if "--own" in a else None
    wait = float(a[a.index("--wait") + 1]) if "--wait" in a else 1.5
    declared = {int(x) for x in os.environ.get("NIGHT_OWN_PIDS", "").replace(",", " ").split() if x.isdigit()}
    try:
        ln = load_noise()
        timed = ln.parse_cpus(os.environ.get("LAPTOP_TIMED_CPUS", "6,7"))
        prev, t0 = ln.procs(), time.time()
        time.sleep(wait)
        cur = ln.procs()
        roots = foreign(ln, cur, prev, time.time() - t0, timed, own_pid, declared)
    except Exception as e:  # never stop a study over the check itself
        print(f"timed_idle: error {e!r}", file=sys.stderr)
        sys.exit(2)
    if roots:
        print(" ".join(roots))
        sys.exit(1)


if __name__ == "__main__":
    main()
