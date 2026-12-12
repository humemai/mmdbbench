"""The three probes behind the CrateDB lifecycle class (humemai/mmdbbench#336, option A), run against the pinned image of the table lanes (6.4.7).

The class writes a record and moves the ledger as two statements and has no transaction around them, because the engine has none. The probes show that on the pinned image, so
that a pin that changes the answer fails the job and the class is looked at again:

  1. BEGIN ... ROLLBACK       `BEGIN` is accepted, the insert is visible and stays after `ROLLBACK` (or `ROLLBACK` is refused): no rollback exists.
  2. multi-row INSERT         one statement with a row that fails: which of its other rows are stored (the statement is not atomic).
  3. kill -9 between          the record statement is acknowledged, the container is killed with SIGKILL before the ledger statement, the same container is started again:
                              the record is there and the ledger move is not (a torn state, at the strict translog class, so nothing is lost to the translog window).

Run:  uv run --no-project --with crate==2.4.0 python -I experiments/lifecycle_lane/cratedb_probes.py   (needs docker; prints a table, exits 1 when a probe answers other than expected)
"""

import os
import socket
import subprocess
import sys
import tempfile
import time
import uuid

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)  # experiments/, for hostjob (the probes run under python -I)
from hostjob import JOB_LABEL  # noqa: E402  the label of a host job's containers (humem-ops#971)

IMAGE = os.environ.get(
    "TABLELANES_CRATE_IMAGE", "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"
)


def lifecycle_pin():
    """The image the lifecycle class runs (`CRATE_IMAGE` of lifecycle_engines.py), read from the source: the probes must run against the same one."""
    import re

    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lifecycle_engines.py")).read()
    return re.search(
        r'^CRATE_IMAGE = os\.environ\.get\(\s*"LIFELANE_CRATEDB_IMAGE",\s*"([^"]+)",?\s*\)', src, re.M
    ).group(1)


def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(a[:3])} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def connect(port, wait=240):
    from crate import client

    end, err = time.time() + wait, None
    while time.time() < end:
        try:
            cx = client.connect(f"http://127.0.0.1:{port}", timeout=60)
            cx.cursor().execute("SELECT 1")
            return cx
        except Exception as e:
            err = e
            time.sleep(1)
    raise RuntimeError(f"no connection: {err}")


def q(cur, text, args=None):
    """(rows or None, error text or None)."""
    try:
        cur.execute(text, args)
        return (cur.fetchall() if cur.description else None), None
    except Exception as e:
        return None, f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"


def main():
    if IMAGE != lifecycle_pin():
        sys.exit(f"the probes run {IMAGE} and the lifecycle class runs {lifecycle_pin()}: they must be the same image")
    name = f"mmdb-crate-probe-{uuid.uuid4().hex[:8]}"
    data = tempfile.mkdtemp(prefix="crate-probe-")
    os.chmod(data, 0o777)  # the image runs as its own user
    res = []
    try:
        with socket.socket() as sk:  # a fixed host port: a container that is started again keeps it
            sk.bind(("127.0.0.1", 0))
            port = sk.getsockname()[1]
        sh(
            "docker",
            "run",
            *JOB_LABEL,
            "-d",
            "--name",
            name,
            "-p",
            f"127.0.0.1:{port}:4200",
            "-v",
            f"{data}:/data",
            IMAGE,
            "-Cdiscovery.type=single-node",
        )
        cx = connect(port)
        cur = cx.cursor()
        print("version", q(cur, "SELECT version['number'] FROM sys.nodes")[0][0][0])
        for t in ("t1", "t2", "t3"):  # one table per probe
            q(
                cur,
                f"CREATE TABLE {t} (id INTEGER PRIMARY KEY, v INTEGER) WITH (number_of_replicas = 0, \"translog.durability\" = 'REQUEST')",
            )
        q(
            cur,
            "CREATE TABLE ledger (k TEXT PRIMARY KEY, v INTEGER) WITH (number_of_replicas = 0, \"translog.durability\" = 'REQUEST')",
        )
        q(cur, "INSERT INTO ledger VALUES ('a', 0), ('b', 0)")

        def count(table):
            q(cur, f"REFRESH TABLE {table}")
            return q(cur, f"SELECT count(*) FROM {table}")[0][0][0]

        # probe 1
        _, e_begin = q(cur, "BEGIN")
        _, e_ins = q(cur, "INSERT INTO t1 VALUES (1, 1)")
        _, e_roll = q(cur, "ROLLBACK")
        res.append(
            (
                "1 BEGIN ... ROLLBACK",
                f"BEGIN: {e_begin or 'accepted'}; INSERT: {e_ins or 'ok'}; ROLLBACK: {e_roll or 'accepted'}; rows after: {count('t1')}",
                e_begin is None and e_ins is None and count("t1") == 1,
            )
        )
        # probe 2: `1` is stored, so the third row of each statement fails on a duplicate key at run time
        q(cur, "INSERT INTO t2 VALUES (1, 0)")
        _, e_multi = q(cur, "INSERT INTO t2 VALUES (10, 1), (11, 2), (1, 3), (13, 4)")
        rc_multi = cur.rowcount
        n_multi = count("t2")
        try:
            cur.executemany(
                "INSERT INTO t2 VALUES (?, ?)", [(20, 1), (21, 2), (1, 3), (23, 4)]
            )  # the client's bulk operation, one row fails
            bulk = f"rowcount {cur.rowcount}"
        except Exception as e:
            bulk = f"{type(e).__name__}"
        ids = [r[0] for r in q(cur, "SELECT id FROM t2 ORDER BY id")[0]] if count("t2") else []
        res.append(
            (
                "2 multi-row INSERT with a failing row",
                f"one statement of 4 rows, the third a duplicate key: {e_multi or 'accepted, rowcount ' + str(rc_multi)}; rows stored by it: {n_multi - 1} of 3 others; client bulk of 4 with a duplicate key: {bulk}; ids after both: {ids}",
                e_multi is None and rc_multi == 3 and n_multi - 1 == 3 and bulk == "rowcount 3",
            )
        )  # the failing row is dropped, the three others stored, the rowcount says 3: what CrateLife counts on
        # probe 3
        _, e1 = q(cur, "INSERT INTO t3 VALUES (100, 1)")  # statement 1: the record write, acknowledged
        if e1 is not None:
            raise RuntimeError(f"the record statement of probe 3 was not acknowledged: {e1}")
        cx.close()
        sh("docker", "kill", "--signal", "KILL", name)  # the ledger statement never runs
        sh("docker", "start", name)
        cx = connect(port)
        cur = cx.cursor()
        end = time.time() + 120
        while time.time() < end and q(cur, "SELECT count(*) FROM sys.health WHERE health <> 'GREEN'")[0] != [[0]]:
            time.sleep(0.5)
        rec = count("t3")
        led = dict(q(cur, "SELECT k, v FROM ledger")[0])
        res.append(
            (
                "3 kill -9 between the two statements",
                f"record statement: {e1 or 'acknowledged'}; after kill -9 and start: records {rec}, ledger {led} (sum {sum(led.values())}, a record without its ledger move)",
                rec == 1 and led == {"a": 0, "b": 0},
            )
        )
        cx.close()
    finally:
        sh("docker", "rm", "-f", "-v", name, check=False)
        sh(
            "docker",
            "run",
            *JOB_LABEL,
            "--rm",
            "-v",
            f"{data}:/d",
            "--entrypoint",
            "rm",
            IMAGE,
            "-rf",
            "/d/data",
            check=False,
        )
        sh("rm", "-rf", data, check=False)
    print("\n| probe | observed | as expected |\n|---|---|---|")
    for p, o, ok in res:
        print(f"| {p} | {o} | {'yes' if ok else 'NO'} |")
    return 0 if all(ok for _, _, ok in res) else 1


if __name__ == "__main__":
    sys.exit(main())
