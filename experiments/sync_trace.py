"""Parse `strace -f -ttt -y` output and count the durability system calls in a time window.

The calls counted are fsync, fdatasync, sync_file_range, msync, syncfs, sync, and every write() to a file
that was opened with O_DSYNC or O_SYNC. `bounded_class.count_sync_calls` runs an embedded engine under
strace and counts with these functions. It is a count and never a timing: strace slows every system call.
"""

from __future__ import annotations

import collections
import re

DUR = ("fsync", "fdatasync", "sync_file_range", "msync", "syncfs", "sync")
OPENS = ("open", "openat", "openat2")
WRITES = ("write", "pwrite64", "writev", "pwritev", "pwritev2")
TRACE = ",".join(DUR + OPENS + WRITES)

_LINE = re.compile(r"^(?P<pid>\d+)\s+(?P<ts>\d+\.\d+)\s+(?P<body>.*)$")
_CALL = re.compile(r"^(?P<name>[a-z_0-9]+)\((?P<args>.*)$")
_RESUMED = re.compile(r"^<\.\.\. (?P<name>[a-z_0-9]+) resumed>")
_FD = re.compile(r"^(\d+)<([^>]*)>")
_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
_DSYNC = re.compile(r"\bO_(?:D)?SYNC\b")
_RET = re.compile(r"\)\s+=\s+(-?\d+|\?)(?:<([^>]*)>)?")


def parse_line(line: str):
    """One `strace -f -ttt -y` line to a dict, or None for a line that is not a call.

    Keys: kind ("call" or "resumed"), pid, ts, name, path (the -y path of the first fd argument, or
    the path of an open), dsync (an open with O_DSYNC or O_SYNC), ret (int, or None while the call
    is unfinished).
    """
    m = _LINE.match(line.rstrip("\n"))
    if not m:
        return None
    pid, ts, body = int(m["pid"]), float(m["ts"]), m["body"]
    r = _RESUMED.match(body)
    if r:
        rm = _RET.search(body)
        ret = None if not rm or rm[1] == "?" else int(rm[1])
        return {"kind": "resumed", "pid": pid, "ts": ts, "name": r["name"], "ret": ret, "path": None, "dsync": False}
    c = _CALL.match(body)
    if not c:
        return None
    name, args = c["name"], c["args"]
    unfinished = "<unfinished ...>" in args
    rm = None if unfinished else _RET.search(args)
    ret = int(rm[1]) if rm and rm[1] != "?" else None
    path = None
    dsync = False
    if name in OPENS:
        q = _QUOTED.search(args)
        path = q[1] if q else None
        if rm and rm[2]:
            path = rm[2]
        elif path and not path.startswith("/") and name != "open":
            d = _FD.match(args.split(",")[0].strip())
            if d:
                path = d[2].rstrip("/") + "/" + path
        dsync = bool(_DSYNC.search(args))
    else:
        f = _FD.match(args.strip())
        path = f[2] if f else None
    return {"kind": "call", "pid": pid, "ts": ts, "name": name, "path": path, "dsync": dsync, "ret": ret}


def norm_path(p):
    """Collapse digit runs so log segments group: pg_wal/000000010000000000000003 -> pg_wal/N."""
    if not p:
        return "?"
    return re.sub(r"\d+", "N", p)


def summarize(lines, windows):
    """Count durability calls per window.

    `windows` is a list of (name, t0, t1) in epoch seconds. Returns {name: {...}} with per-syscall
    counts, the per-file histogram of synced files (digits collapsed), the number of opens with
    O_DSYNC or O_SYNC and the number of writes to files so opened (every such write is a sync).
    A call split into `<unfinished ...>` and `resumed` is counted once, at its start.
    """
    dsync_paths: set = set()
    out = {
        w[0]: {
            "counts": collections.Counter(),
            "paths": collections.defaultdict(collections.Counter),
            "dsync_opens": 0,
            "dsync_writes": 0,
            "dsync_paths": collections.Counter(),
        }
        for w in windows
    }
    for line in lines:
        ev = parse_line(line)
        if ev is None or ev["kind"] != "call":
            continue
        name, ts, path = ev["name"], ev["ts"], ev["path"]
        if name in OPENS and ev["dsync"] and path:
            dsync_paths.add(path)
        for wname, t0, t1 in windows:
            if not (t0 <= ts <= t1):
                continue
            w = out[wname]
            if name in DUR:
                w["counts"][name] += 1
                w["paths"][norm_path(path)][name] += 1
            elif name in OPENS and ev["dsync"]:
                w["dsync_opens"] += 1
            elif name in WRITES and path in dsync_paths:
                w["dsync_writes"] += 1
                w["dsync_paths"][norm_path(path)] += 1
    res = {}
    for wname, w in out.items():
        res[wname] = {
            "counts": dict(w["counts"]),
            "total_sync_calls": sum(w["counts"].values()) + w["dsync_writes"],
            "dsync_opens": w["dsync_opens"],
            "dsync_writes": w["dsync_writes"],
            "synced_files": {
                p: dict(c) for p, c in sorted(w["paths"].items(), key=lambda kv: -sum(kv[1].values()))[:12]
            },
            "dsync_files": dict(w["dsync_paths"].most_common(6)),
        }
    return res
