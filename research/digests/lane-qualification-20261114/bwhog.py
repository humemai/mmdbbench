#!/usr/bin/env python3
"""bwhog.py: the synthetic memory-bandwidth (and disk) hog that stands for a bw_heavy (or io_heavy) job in the lane qualification. Python stdlib only.

  bwhog.py run --mode bw --procs 6 --mib 512 --cpus 12-17 --log hog.jsonl [--secs 3600] [--stop FILE] [--forbid 0-3]
  bwhog.py run --mode io --procs 1 --mib 256 --cpus 12 --dir DIR --log hog.jsonl [--secs 3600] [--stop FILE]
  bwhog.py describe --mode bw --procs 6 --mib 512                 print the defined size (no side effect)
  bwhog.py --selftest                                              plain-function tests: no process is started, no big buffer is made

DEFINED SIZE. mode bw: every process owns two buffers of --mib MiB (source and destination, far above the 24 MiB L3 of the mini and the
laptop's L3), touches every page once, then copies source to destination in a loop with one memoryview slice assignment (a memcpy: it reads
--mib MiB and writes --mib MiB per copy). One process per CPU in --cpus (affinity set with os.sched_setaffinity, so no taskset is needed and the
laptop's queue guard is not involved). The size of a hog is its (procs, mib) pair: 'hog-1' = 1 x 512 MiB on one E core, 'hog-6' = 6 x 512 MiB on
E cores 12-17 (the whole bulk lane: the largest bandwidth load the bw_heavy resource lock allows one holder to put on the mini). mode io: every process
rewrites a file of --mib MiB in --dir with 1 MiB writes and an fsync per pass (a disk hog for the io_heavy resource lock).
EVIDENCE. Once a second every process appends one JSON line {t, pid, cpu, mode, mib_s, passes} to --log; the log proves the hog ran at its defined
size during the whole cell (a hog that stalled is a hog that did not stand for a bw_heavy job). The process name is set to 'bwhog' (prctl PR_SET_NAME,
ctypes) so a sampler can tell it from a benchmark. STOP: the stop file, --secs, SIGTERM or SIGINT; children also exit when the parent dies.
"""
import argparse
import ctypes
import json
import multiprocessing
import os
import signal
import sys
import time

PAGE = 4096
MAX_MIB = 4096


def parse_cpus(s):
    out = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if int(a) > int(b):
                raise ValueError(f"bad range {part}")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    if not out or len(set(out)) != len(out) or min(out) < 0:
        raise ValueError(f"empty, negative or repeated cpu list {s!r}")
    return out


def check_plan(mode, procs, mib, cpus, forbid=()):
    if mode not in ("bw", "io"):
        raise ValueError("mode must be bw or io")
    if procs < 1 or mib < 1 or mib > MAX_MIB:
        raise ValueError(f"procs >= 1 and 1 <= mib <= {MAX_MIB}")
    if len(cpus) < procs:
        raise ValueError(f"{procs} processes need {procs} cpus, got {len(cpus)}: a hog never shares a core with itself")
    bad = sorted(set(cpus) & set(forbid))
    if bad:
        raise ValueError(f"cpus {bad} are forbidden on this host")


def describe(mode, procs, mib):
    mib_total = procs * 2 * mib if mode == "bw" else procs * mib
    what = "resident" if mode == "bw" else "of file data rewritten per pass"
    return f"hog mode={mode} procs={procs} mib={mib}: {mib_total} MiB {what} in total; name 'bwhog'"


def copy_kernel(src, dst):
    """One pass of the bw hog: a single memcpy of the whole buffer. Returns the bytes moved (read + written)."""
    dst[:] = src
    return 2 * len(src)


def touch(buf):
    for i in range(0, len(buf), PAGE):
        buf[i] = (i // PAGE) % 251 + 1


def make_line(t, pid, cpu, mode, mib_s, passes):
    return json.dumps({"t": round(t, 2), "pid": pid, "cpu": cpu, "mode": mode, "mib_s": round(mib_s, 1), "passes": passes}, sort_keys=True)


def set_comm(name):
    try:
        ctypes.CDLL(None).prctl(15, name.encode()[:15], 0, 0, 0)   # PR_SET_NAME
    except (OSError, AttributeError):
        pass


def child(mode, mib, cpu, log, directory, stop, parent):
    set_comm("bwhog")
    os.sched_setaffinity(0, {cpu})
    pid = os.getpid()
    n = mib * 1024 * 1024
    passes, moved, t_last = 0, 0, time.time()
    if mode == "bw":
        src, dst = bytearray(n), bytearray(n)
        touch(src)
        touch(dst)
        ms, md = memoryview(src), memoryview(dst)
    else:
        path = os.path.join(directory, f"bwhog.{pid}.dat")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        chunk = bytes(range(256)) * 4096
    try:
        while not stop.is_set() and os.getppid() == parent:
            if mode == "bw":
                moved += copy_kernel(ms, md)
            else:
                os.lseek(fd, 0, os.SEEK_SET)
                for _ in range(mib):
                    os.write(fd, chunk)
                os.fsync(fd)
                moved += n
            passes += 1
            now = time.time()
            if now - t_last >= 1.0:
                with open(log, "a") as fh:
                    fh.write(make_line(now, pid, cpu, mode, moved / 1048576 / (now - t_last), passes) + "\n")
                moved, t_last = 0, now
    finally:
        if mode == "io":
            os.close(fd)
            os.unlink(path)


def run(a):
    cpus = parse_cpus(a.cpus)
    check_plan(a.mode, a.procs, a.mib, cpus, parse_cpus(a.forbid) if a.forbid else ())
    if a.mode == "io" and not a.dir:
        raise ValueError("mode io needs --dir")
    print(describe(a.mode, a.procs, a.mib), flush=True)
    stop = multiprocessing.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    parent = os.getpid()
    kids = [multiprocessing.Process(target=child, args=(a.mode, a.mib, cpus[i], a.log, a.dir, stop, parent)) for i in range(a.procs)]
    for k in kids:
        k.start()
    t_end = time.time() + a.secs if a.secs else None
    while not stop.is_set():
        if (t_end and time.time() >= t_end) or (a.stop and os.path.exists(a.stop)) or not any(k.is_alive() for k in kids):
            stop.set()
        time.sleep(0.5)
    for k in kids:
        k.join(15)
        if k.is_alive():
            k.terminate()
    return 0


def selftest():
    assert parse_cpus("12-17") == [12, 13, 14, 15, 16, 17] and parse_cpus("0,2, 4") == [0, 2, 4]
    for bad in ("", "3-1", "1,1", "-2"):
        try:
            parse_cpus(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    check_plan("bw", 6, 512, parse_cpus("12-17"))
    for args in (("bw", 7, 512, [12, 13]), ("bw", 0, 512, [12]), ("xx", 1, 8, [1]), ("bw", 1, MAX_MIB + 1, [1])):
        try:
            check_plan(*args)
        except ValueError:
            continue
        raise AssertionError(args)
    try:
        check_plan("bw", 2, 8, [2, 3], forbid=[0, 1, 2, 3])
        raise AssertionError("forbidden cpus accepted")
    except ValueError:
        pass
    assert describe("bw", 6, 512).startswith("hog mode=bw procs=6 mib=512: 6144 MiB resident")
    assert "262144" not in describe("io", 1, 256) and "256 MiB of file data" in describe("io", 1, 256)
    src, dst = bytearray(64 * 1024), bytearray(64 * 1024)
    touch(src)
    assert src[0] == 1 and src[PAGE] == 2 and dst != src
    assert copy_kernel(memoryview(src), memoryview(dst)) == 2 * 64 * 1024 and dst == src
    d = json.loads(make_line(1.234, 7, 12, "bw", 5000.04, 3))
    assert d == {"cpu": 12, "mib_s": 5000.0, "mode": "bw", "passes": 3, "pid": 7, "t": 1.23}
    print("bwhog selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "describe"):
        p = sub.add_parser(name)
        p.add_argument("--mode", choices=("bw", "io"), default="bw")
        p.add_argument("--procs", type=int, default=1)
        p.add_argument("--mib", type=int, default=512)
        if name == "run":
            p.add_argument("--cpus", required=True)
            p.add_argument("--log", required=True)
            p.add_argument("--secs", type=float, default=0.0)
            p.add_argument("--stop", default="")
            p.add_argument("--dir", default="")
            p.add_argument("--forbid", default="")
    a = ap.parse_args(argv)
    if a.cmd == "describe":
        print(describe(a.mode, a.procs, a.mib))
        return 0
    return run(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
