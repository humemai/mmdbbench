#!/usr/bin/env python3
"""A kill -9 test of the `bounded` class: does an acknowledged commit survive the death of the database process?

One writer commits single rows (autocommit, about 200 bytes) for 3 seconds and prints nothing until the end; then the engine process is
killed with SIGKILL (the whole container for a served engine), restarted, and the surviving rows are counted. The host (operating system,
page cache) stays up, so this tests the process-crash clause of the class, never power loss. The result is one JSON file in kill_tests/.

    uv run --with 'psycopg[binary]' --with redis python kill9.py sqlite|postgresql|redis

Needs docker for the served engines. Scratch directories are under ~/build-scratch and are removed through the engine's own image.
"""

import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # experiments/, for hostjob
from hostjob import JOB_LABEL  # noqa: E402  the label of a host job's containers (humem-ops#971)

SECONDS = 3.0
SQLITE_CHILD = r"""
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1], isolation_level=None)
c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL")
c.execute("CREATE TABLE t(i INTEGER PRIMARY KEY, p BLOB)")
i = 0
t0 = time.time()
while time.time() - t0 < float(sys.argv[2]):
    i += 1
    c.execute("INSERT INTO t VALUES (?, zeroblob(200))", (i,))
    sys.stdout.write(str(i) + "\n"); sys.stdout.flush()
"""


def sh(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def sqlite_test(scratch):
    db = os.path.join(scratch, "t.db")
    p = subprocess.Popen([sys.executable, "-c", SQLITE_CHILD, db, str(SECONDS * 2)], stdout=subprocess.PIPE, text=True)
    last, t0 = 0, time.time()
    for line in p.stdout:
        last = int(line)
        if time.time() - t0 > SECONDS:
            break
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    con = sqlite3.connect(db)
    n, m = con.execute("select count(*), coalesce(max(i), 0) from t").fetchone()
    return {
        "engine": "sqlite",
        "version": sqlite3.sqlite_version,
        "setting": "journal_mode=WAL, synchronous=NORMAL",
        "acked": last,
        "survived_max_id": m,
        "survived_rows": n,
    }


def served(kind, scratch):
    name = f"kill9-{kind}-{os.getpid()}"
    if kind == "postgresql":
        img, port = "postgres:18.7", 55432
        args = ["-e", "POSTGRES_PASSWORD=x", "-v", f"{scratch}:/var/lib/postgresql", "-p", f"{port}:5432"]
        cmd = ["postgres", "-c", "synchronous_commit=off", "-c", "fsync=on"]
        setting = "synchronous_commit=off, fsync=on, wal_writer_delay at its default"
    else:
        img, port = "redis:7", 56379
        args = ["-v", f"{scratch}:/data", "-p", f"{port}:6379"]
        cmd = ["redis-server", "--appendonly", "yes", "--appendfsync", "everysec", "--save", ""]
        setting = "appendonly yes, appendfsync everysec, no RDB snapshots"

    def connect():
        for _ in range(120):
            try:
                if kind == "postgresql":
                    import psycopg

                    return psycopg.connect(
                        f"host=127.0.0.1 port={port} user=postgres password=x dbname=postgres", autocommit=True
                    )
                import redis

                r = redis.Redis(port=port)
                r.ping()
                return r
            except Exception:
                time.sleep(0.5)
        raise SystemExit("no connection")

    sh("docker", "run", *JOB_LABEL, "-d", "--name", name, *args, img, *cmd)
    try:
        c = connect()
        if kind == "postgresql":
            c.execute("create table t(i int primary key, p text)")
            version = c.execute("show server_version").fetchone()[0]
        else:
            version = c.info()["redis_version"]
        last, t0 = 0, time.time()
        while time.time() - t0 < SECONDS:
            last += 1
            if kind == "postgresql":
                c.execute("insert into t values (%s, repeat('x', 200))", (last,))
            else:
                c.set(f"k{last}", "x" * 200)
        sh("docker", "kill", "-s", "KILL", name)
        sh("docker", "start", name)
        c = connect()
        if kind == "postgresql":
            for _ in range(120):
                try:
                    n, m = c.execute("select count(*), coalesce(max(i), 0) from t").fetchone()
                    break
                except Exception:
                    time.sleep(0.5)
        else:
            time.sleep(1)
            n = c.dbsize()
            m = max((int(k[1:]) for k in c.scan_iter("k*")), default=0)
        return {
            "engine": kind,
            "version": version,
            "image": img,
            "setting": setting,
            "acked": last,
            "survived_max_id": m,
            "survived_rows": n,
        }
    finally:
        subprocess.run(["docker", "rm", "-f", "-v", name], capture_output=True)
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                *JOB_LABEL,
                "-v",
                f"{scratch}:/x",
                "--entrypoint",
                "sh",
                img if kind else "postgres:18.7",
                "-c",
                "rm -rf /x/* /x/.[!.]*",
            ],
            capture_output=True,
        )


def main():
    kind = sys.argv[1]
    scratch = tempfile.mkdtemp(dir=os.path.expanduser("~/build-scratch"))
    os.chmod(scratch, 0o777)
    try:
        r = sqlite_test(scratch) if kind == "sqlite" else served(kind, scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    # acked is the last id the writer reported before the kill; the sqlite child can commit a few rows more than the parent has read, so a negative count is 0
    r["lost"] = max(0, r["acked"] - r["survived_max_id"])
    r["seconds_of_writes"] = SECONDS
    r["what"] = (
        "kill -9 of the database process (the container for a served engine); the operating system stays up, so this is not a power-loss test"
    )
    out = HERE / "kill_tests" / f"{r['engine']}.json"
    out.write_text(json.dumps(r, indent=2, sort_keys=True) + "\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
