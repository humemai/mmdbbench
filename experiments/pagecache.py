"""Evict a database's pages from the page cache, and prove they left.

Cold open -- the first open after a boot, with nothing cached -- was the one
lifecycle question DECISIONS #50 recorded as untestable, because the
obvious instrument is `echo 3 > /proc/sys/vm/drop_caches` and mini has no
passwordless sudo.

`posix_fadvise(POSIX_FADV_DONTNEED)` needs no privileges and is a BETTER
instrument than drop_caches for this question, not merely an available one:

  - It evicts exactly the files named, leaving the rest of the host warm, so the
    measurement is "this database is cold" rather than "the machine is cold".
    drop_caches would also evict the JVM's own mapped jars and the driver's
    Python bytecode, charging their re-read to the engine's open time.
  - It perturbs nothing else on a shared bench host, so a cold-open cell can run
    between other cells without cooling them.

The catch, and the reason `verify=True` is the default: DONTNEED silently
declines to drop DIRTY pages. Eviction is therefore not a thing to assume -- so
`mincore(2)` reports how many pages are actually resident, and `evict()` raises
if they did not go. A cold-open number measured on a database that was still
cached is indistinguishable from a fast open, which is exactly the failure this
module exists to make impossible.
"""

import ctypes
import ctypes.util
import json
import os
import re
import subprocess
import sys
import time

_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
# ctypes defaults to a 32-bit int return, which TRUNCATES the 64-bit pointer
# mmap hands back; mincore then fails with ENOMEM against an address that was
# never mapped, and the obvious reading of that errno ("the file is too big")
# is wrong. Declare the types.
_libc.mmap.restype = ctypes.c_void_p
_libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
_libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
_libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_ubyte)]

_PROT_READ = 1
_MAP_SHARED = 1

# WHERE THIS WORKS, verified 2026-08-21 on both hosts.
#
# The database being measured must sit on a real filesystem. Two placements
# silently defeat eviction and would fabricate a cold number rather than fail:
#
#   - a container's own writable layer. Both hosts run docker's `overlayfs`
#     storage driver, and fadvise against an overlay upper layer does not
#     evict what a read will fault back in.
#   - tmpfs. /tmp is tmpfs on BOTH the laptop and mini, and tmpfs pages ARE
#     memory: there is nothing to evict and nothing to re-read.
#
# So a lifecycle cell bind-mounts a host directory on ext4 (/var/tmp is ext4
# on both) and the driver asserts the filesystem type before building. Verified
# end to end inside python:3.12-slim on mini with -v /var/tmp/...:/lcdb:
# 8192/8192 pages resident, then 0/8192 after evict().
#
# A caller that cannot make that assertion should not report a cold column.
#
# `evict()` refuses both placements itself (`fs_type`, read from /proc/self/mountinfo),
# so a drop that proves nothing is an error and never a cold figure.


def resident_pages(path):
    """(resident, total) pages of `path` currently in the page cache."""
    fd = os.open(path, os.O_RDONLY)
    try:
        size = os.fstat(fd).st_size
        if size == 0:
            return 0, 0
        mm = _libc.mmap(None, size, _PROT_READ, _MAP_SHARED, fd, 0)
        if mm is None:
            raise OSError(ctypes.get_errno(), f"mmap {path}")
        try:
            npages = (size + os.sysconf("SC_PAGESIZE") - 1) // os.sysconf("SC_PAGESIZE")
            vec = (ctypes.c_ubyte * npages)()
            if _libc.mincore(ctypes.c_void_p(mm), size, vec) != 0:
                raise OSError(ctypes.get_errno(), f"mincore {path}")
            return sum(1 for b in vec if b & 1), npages
        finally:
            _libc.munmap(ctypes.c_void_p(mm), size)
    finally:
        os.close(fd)


# Rule T6 (docs/preregistration-draft.md, decided 2026-12-18): after the load and the
# settle step an engine is stopped, ITS OWN files are dropped from the page cache, and
# it is started again before its first query. Never the whole host: cells run side by
# side on one host, and a host-wide drop would empty their caches in the middle of
# their measurements. So this module never calls os.sync() (that flushes every file
# system of the host): each file it drops is fsynced by its own descriptor.
#
#   evict(path)                 files the caller can read (embedded stores, bind mounts)
#   evict_volumes(volumes, ...) files in a Docker volume, from a helper container
#   cold_fields(info)           the row fields of one drop, outcome included
#
# Order: the drop goes between stop and start, with nothing holding the files. DONTNEED
# does not drop a page a process has mapped (the kernel skips mapped pages), and a server
# that has started has read its catalogue and indexes back in, so a drop after the start
# either fails its own check (mapped files) or measures a cache the engine just refilled
# (test_pagecache.py shows the first on a real mapping).

# file system types where a drop proves nothing: the pages are memory (tmpfs, ramfs), or
# belong to another file's page cache entry (overlay: the container's own layer).
NO_DROP_FS = frozenset({"tmpfs", "ramfs", "overlay", "overlayfs", "devtmpfs", "squashfs", "proc", "sysfs"})

# the image the helper container runs from: the repo's own client image (python, built by
# build_images.sh from Dockerfile.bench)
HELPER_IMAGE = os.environ.get("MMDB_DROP_HELPER_IMAGE", "dbbench:client")


def helper_problem(registry, names, image=None, run=subprocess.run):
    """The message of a missing drop helper image, or None. A served engine (`klass == "served"`: its store is a Docker volume, so every cell drops its cache
    through the helper container) needs `HELPER_IMAGE` on the host (an engine this host cannot run, `unavailable_reason()`, and one that sets `NO_DROP_HELPER`, such as Redis, which has no volume to drop, need nothing); without it every cell of that engine ends `cache drop failed` after its load. Call it once
    before a study or a smoke. `docker image inspect` pulls nothing, and an embedded-only run never runs docker."""
    image = image or HELPER_IMAGE
    served = [
        n
        for n in names
        if getattr(registry.get(n), "klass", None) == "served"
        and not getattr(registry.get(n), "STUB", False)
        and not getattr(registry.get(n), "NO_DROP_HELPER", False)
        and not (hasattr(registry.get(n), "unavailable_reason") and registry[n].unavailable_reason())
    ]
    if not served:
        return None
    try:
        r = run(["docker", "image", "inspect", image], capture_output=True, text=True)
        found = r.returncode == 0
    except OSError as e:
        return f"cache drop helper: docker is not usable ({e}), needed by {', '.join(served)}"
    if found:
        return None
    return (
        f"cache drop helper image '{image}' is not on this host (needed by {', '.join(served)}): build it (experiments/build_images.sh) "
        "or set MMDB_DROP_HELPER_IMAGE to an image that has python3"
    )


def _unescape(s):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), s)


def fs_type(path, mountinfo="/proc/self/mountinfo"):
    """The file system type of the mount that holds `path` (the longest mount point that is a prefix of its real path)."""
    real = os.path.realpath(path)
    best, kind = "", None
    with open(mountinfo) as fh:
        for ln in fh:
            left, _, right = ln.partition(" - ")
            f = left.split()
            if len(f) < 5:
                continue
            mp = _unescape(f[4])
            if (real == mp or real.startswith(mp.rstrip("/") + "/")) and len(mp) >= len(best):
                best, kind = mp, right.split()[0]
    return kind


def check_placement(path):
    """Raise RuntimeError where a drop of `path` would prove nothing (tmpfs, a container's own layer)."""
    kind = fs_type(path)
    if kind is None or kind in NO_DROP_FS:
        raise RuntimeError(
            f"{path} is on {kind or 'an unknown file system'}: a page-cache drop proves nothing there "
            "(tmpfs pages are memory; an overlay layer does not evict what a read faults back in). "
            "Put the store on a real file system or in a named volume."
        )
    return kind


def _files(root):
    if os.path.isfile(root):
        return [root]
    if not os.path.isdir(root):
        raise RuntimeError(f"{root} does not exist: there is nothing to drop")

    def _walk_error(e):
        raise RuntimeError(f"cannot list {e.filename} to drop it: {e}") from e

    out = []
    for dirpath, _, names in os.walk(root, onerror=_walk_error):
        out.extend(os.path.join(dirpath, n) for n in names)
    return sorted(out)


# The kernel can hold a page for a moment itself (writeback that just ended, reclaim or compaction on a busy host), also when no process uses the file, and then it does not drop it:
# 2 of 16,133 pages of a stopped PostgreSQL stayed on 2026-12-27. So the files with pages left are dropped again, a few times; what is still there after that is refused as before.
DROP_RETRIES = 5
DROP_RETRY_S = 0.1


def _drop_file(p):
    """Flush and drop one file. (pages before, pages after, pages in all, bytes)"""
    try:
        fd = os.open(p, os.O_RDONLY)
    except OSError as e:
        raise RuntimeError(f"cannot open {p} to drop it: {e}") from e
    try:
        os.fsync(fd)  # the dirty pages of THIS file; DONTNEED declines to drop them
        before, total = resident_pages(p)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        after, _ = resident_pages(p)
        return before, after, total, os.fstat(fd).st_size
    except OSError as e:
        raise RuntimeError(f"cannot read the residency of {p}: {e}") from e
    finally:
        os.close(fd)


def evict(root, verify=True, tolerance_pages=0):
    """Drop `root` (a file or a directory tree) from the page cache, and prove it.

    Flushes only the files it drops (fsync on each descriptor, which works on one opened read-only), never the host. Returns
    {"files", "pages_before", "pages_after", "pages_total", "bytes", "fs"}. Raises RuntimeError when `root` is on tmpfs or an overlay layer,
    when a file cannot be opened or mapped (a file the caller may not read has no honest residency), and, with `verify`, when more than
    `tolerance_pages` survive: an un-evicted database reports a warm open under a cold label, which is worse than no measurement.
    """
    kind = check_placement(root)
    paths = _files(root)
    before = total = total_bytes = 0
    left = {}  # file: its pages that stayed
    for p in paths:
        b, a, n, size = _drop_file(p)
        before, total, total_bytes = before + b, total + n, total_bytes + size
        if a:
            left[p] = a
    for _ in range(DROP_RETRIES if verify else 0):
        if sum(left.values()) <= tolerance_pages:
            break
        time.sleep(DROP_RETRY_S)
        left = {p: a for p in left if (a := _drop_file(p)[1])}
    after = sum(left.values())
    if verify and after > tolerance_pages:
        raise RuntimeError(
            f"{after} pages of {root} survived eviction (was {before}). "
            "POSIX_FADV_DONTNEED does not drop dirty pages or pages a process holds mapped; something is still "
            "writing, or a process holds the file mapped. Refusing to report a "
            "cold measurement on a warm database."
        )
    return {
        "files": len(paths),
        "pages_before": before,
        "pages_after": after,
        "pages_total": total,
        "bytes": total_bytes,
        "fs": kind,
    }


def resident_fraction(root):
    """The share of the pages of the files under `root` that are in the page cache, or None where it cannot be read."""
    try:
        r = t = 0
        for p in _files(root):
            a, b = resident_pages(p)
            r, t = r + a, t + b
    except OSError:
        return None
    return r / t if t else None


def _hostjob():
    """hostjob: its JOB_LABEL tells the host Worker that a container belongs to the running job (empty outside a job), so the helper is not read as foreign load."""
    import hostjob

    return hostjob


def evict_volumes(volumes, image=None, binds=(), verify=True, tolerance_pages=0, run=subprocess.run):
    """`evict` for files that sit in named Docker volumes (or host directories the caller cannot read), from a short-lived helper container.

    The helper runs as root with each volume mounted read-only at /v/<n>, so it can read what the engine's user owns, and it drops through
    the same inodes the engine reads (the page cache belongs to the file, not to the mount). Run it after the engine's container is
    stopped; `binds` are host directories to add the same way. Returns the summed `evict` figures, `per` having one entry per mount.
    """
    image = image or HELPER_IMAGE
    mounts = [f"{v}:/v/{i}:ro" for i, v in enumerate(list(volumes) + list(binds))]
    args = [
        "docker",
        "run",
        "--rm",
        "--label",
        "mmdb.table_lanes=1",
        *_hostjob().JOB_LABEL,
        *_hostjob().memory_flags("256m"),
        "--entrypoint",
        "python3",
    ]
    for m in mounts:
        args += ["-v", m]
    args += ["-v", f"{os.path.abspath(__file__)}:/pc/pagecache.py:ro", image, "/pc/pagecache.py", "--json"]
    if not verify:
        args.append("--no-verify")
    args += ["--tolerance", str(tolerance_pages)] + [f"/v/{i}" for i in range(len(mounts))]
    r = run(args, capture_output=True, text=True)
    out = (r.stdout or "").strip().splitlines()
    if r.returncode or not out:
        raise RuntimeError(f"the drop helper failed (exit {r.returncode}): {(r.stderr or r.stdout or '')[-400:]}")
    per = json.loads(out[-1])
    tot = {k: sum(x[k] for x in per) for k in ("files", "pages_before", "pages_after", "pages_total", "bytes")}
    tot.update({"fs": ",".join(sorted({x["fs"] for x in per})), "per": per})
    return tot


def cold_fields(info=None, error=None, restart_done=None):
    """The row fields of one T6 drop. `outcome` is `dropped`, or `drop failed` when the files did not leave (or could not be dropped at
    all): a repetition with `drop failed` never reports a cold figure."""
    ok = info is not None and error is None
    return {
        "cache_drop_outcome": "dropped" if ok else "drop failed",
        "cache_drop_restart_done": restart_done,
        "cache_drop_pages_before": info["pages_before"] if info else None,
        "cache_drop_pages_after": info["pages_after"] if info else None,
        "cache_drop_bytes": info["bytes"] if info else None,
        "cache_drop_scope": "own files",
        **({"cache_drop_error": str(error)[:300]} if error else {}),
    }


class Drops:
    """The drops one cell (one process) made, and the row fields they add up to.

    The lanes' engines copy their store (a file, a directory or a Docker volume) in `open`, before they start the engine; each copy goes
    through `copyfile`, `copytree` or `clone_volume` below, which drops the copy right after it is written and records the outcome here. The
    run envelope (`table_cells.run_envelope`) reads `fields()` into the row and refuses to run the queries of a cell whose drop failed.
    A failure is recorded, not raised, so the engine's own `open` and `close` run as they always do.
    """

    def __init__(self):
        self.events = []

    def reset(self):
        self.events = []

    def note(self, what, info=None, error=None):
        self.events.append({"what": what, "info": info, "error": None if error is None else str(error)})

    def not_applicable(self, why):
        """An engine with no store file to drop (it fills a fresh server in memory): recorded, so the cell is not a silent `none`."""
        self.note(f"not applicable: {why}", {"pages_before": 0, "pages_after": 0, "bytes": 0})

    def failed(self):
        return [e for e in self.events if e["error"] is not None]

    def fields(self, restart_done=None):
        """`cache_drop_*` fields: the sum over every drop of the cell, `outcome` `dropped` only when there was at least one and none failed;
        `none` when nothing was dropped (an engine whose store the harness could not reach), which is not a cold figure either."""
        if not self.events:
            return {**cold_fields(None, restart_done=restart_done), "cache_drop_outcome": "none", "cache_drop_what": []}
        bad = self.failed()
        infos = [e["info"] for e in self.events if e["info"]]
        tot = {k: sum(i[k] for i in infos) for k in ("pages_before", "pages_after", "bytes")} if infos else None
        out = cold_fields(tot, error="; ".join(e["error"] for e in bad) if bad else None, restart_done=restart_done)
        out["cache_drop_what"] = [e["what"] for e in self.events]
        return out

    def ok(self):
        return bool(self.events) and not self.failed()

    def evict(self, what, path):
        try:
            self.note(what, evict(path))
        except Exception as e:  # a drop that did not happen is a result, not a crash of the engine's open
            self.note(what, error=e)

    def evict_volume(self, what, volume, image=None):
        try:
            self.note(what, evict_volumes([volume], image=image))
        except Exception as e:
            self.note(what, error=e)


DROPS = Drops()


def copyfile(src, dst, **kw):
    """`shutil.copyfile`, then the copy leaves the page cache (T6): an engine that opens `dst` next starts from the disk."""
    import shutil

    out = shutil.copyfile(src, dst, **kw)
    DROPS.evict(f"copy {os.path.basename(dst)}", dst)
    return out


def copytree(src, dst, **kw):
    """`shutil.copytree`, then the copy leaves the page cache (T6)."""
    import shutil

    out = shutil.copytree(src, dst, **kw)
    DROPS.evict(f"copy {os.path.basename(dst)}", dst)
    return out


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(
        description="drop paths from the page cache and print the pages before and after as JSON"
    )
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--tolerance", type=int, default=0)
    a = ap.parse_args(argv)
    res = [evict(p, verify=not a.no_verify, tolerance_pages=a.tolerance) for p in a.paths]
    print(json.dumps(res) if a.json else res)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(2)
