"""Shared helpers of the data kit (stdlib only). Imported by tpch_kit.py, tpcc_gen.py, tpcc_check.py, tsbs_kit.py; never run by itself."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time

CHUNK = 1 << 22


def sha256_file(path, want_size=False):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    return (h.hexdigest(), n) if want_size else h.hexdigest()


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def free_bytes(path):
    os.makedirs(path, exist_ok=True)
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize


def need_free(path, need_bytes, factor=2.0):
    """Refuse (exit 4) with less than factor x the bytes the stage writes free at path."""
    free = free_bytes(path)
    want = int(need_bytes * factor)
    say(f"disk: {path} free {free / 1e9:.1f} GB, stage writes about {need_bytes / 1e9:.1f} GB, refuse below {want / 1e9:.1f} GB")
    if free < want:
        final(False, f"precondition: {free / 1e9:.1f} GB free at {path}, need {want / 1e9:.1f} GB (2x the {need_bytes / 1e9:.1f} GB written)", 4)


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def final(ok, msg, code=None):
    print(("FINAL PASS " if ok else "FINAL FAIL ") + msg, flush=True)
    sys.exit(0 if ok else (code if code is not None else 4))


def jdump(obj, path):
    tmp = path + ".new"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def env_record():
    rec = {
        "host": platform.node(),
        "kernel": platform.platform(),
        "python": sys.version.split()[0],
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "cpus_allowed": [ln.split(":", 1)[1].strip() for ln in open("/proc/self/status") if ln.startswith("Cpus_allowed_list")][0],
        "HUMEM_HOST_LANE": os.environ.get("HUMEM_HOST_LANE", ""),
        "HUMEM_HOST_CPUS": os.environ.get("HUMEM_HOST_CPUS", ""),
        "HUMEM_HOST_MEMORY_GB": os.environ.get("HUMEM_HOST_MEMORY_GB", ""),
    }
    return rec


def run(cmd, **kw):
    """subprocess.run with check and a log line; cmd is a list."""
    say("$", " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, check=True, **kw)


def cpu_count_allowed():
    return len(os.sched_getaffinity(0))


def tool_version(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[0]
    except Exception as e:  # noqa: BLE001
        return f"unavailable: {e}"


def rm_tree(path):
    if os.path.isdir(path):
        shutil.rmtree(path)
