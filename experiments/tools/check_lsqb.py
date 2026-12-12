"""Check an LSQB data set against the expected answers of the benchmark (humemai/mmdbbench#340).

LSQB ships the answers of its nine queries for every scale factor (`expected-output/expected-output.csv` of the repository `ldbc/lsqb`). This tool loads a
data set that was downloaded from the source into DuckDB with the schema, the load script and the queries of that repository at the commit pinned in
`datasets/manifest.json`, counts the rows of every table (the node and edge counts of the data set), runs the nine queries, and compares every count with the
expected one. A difference is a failure naming the query.

    uv run --no-project --with duckdb==2.0.1 python -I experiments/tools/check_lsqb.py --archive FILE.tar.zst --lsqb DIR --sf 10 [--threads N] [--timeout S]

FILE is the `social-network-sfN-merged-fk.tar.zst` archive (relational form), DIR a checkout of `ldbc/lsqb` at the pinned commit. `zstd` and `tar` must exist.
Exit status 0 when every query equals its expected count, 1 otherwise.
"""

import argparse
import csv
import os
import subprocess
import sys
import tempfile
import threading
import time

import duckdb

NODES = [
    "Company",
    "University",
    "Continent",
    "Country",
    "City",
    "Forum",
    "Comment",
    "Post",
    "Person",
    "Tag",
    "TagClass",
]
FAILURES = []


def fail(msg):
    FAILURES.append(msg)
    print("FAIL " + msg, flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error::" + msg)


def expected(lsqb, sf):
    out = {}
    with open(os.path.join(lsqb, "expected-output", "expected-output.csv"), newline="", encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) >= 6 and row[2] == str(sf):
                out[int(row[3])] = int(row[5])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--lsqb", required=True)
    ap.add_argument("--sf", required=True)
    ap.add_argument("--threads", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    want = expected(a.lsqb, a.sf)
    if sorted(want) != list(range(1, 10)):
        fail(f"expected-output.csv has no answer for every query at SF{a.sf}: {sorted(want)}")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["tar", "--zstd", "-xf", a.archive, "-C", tmp], check=True)
        hits = [r for r, _, fs in os.walk(tmp) if "Person.csv" in fs]
        if len(hits) != 1:
            fail(f"expected one directory with Person.csv in the archive, found {hits}")
            return 1
        data = hits[0]
        con = duckdb.connect()
        con.execute(f"PRAGMA threads={a.threads}")
        t0 = time.time()
        con.execute(open(os.path.join(a.lsqb, "sql", "schema.sql"), encoding="utf-8").read())
        con.execute(open(os.path.join(a.lsqb, "sql", "snb-load.sql"), encoding="utf-8").read().replace("PATHVAR", data))
        con.execute(open(os.path.join(a.lsqb, "sql", "views.sql"), encoding="utf-8").read())
        print(f"loaded in {time.time() - t0:.0f} s", flush=True)
        tables = [
            r[0]
            for r in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE' ORDER BY 1"
            ).fetchall()
        ]
        counts = {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables}
        nodes = sum(n for t, n in counts.items() if t in NODES)
        edges = sum(n for t, n in counts.items() if t not in NODES)
        print(
            f"SF{a.sf}: {nodes} nodes in {len(NODES)} node tables, {edges} rows in {len(tables) - len(NODES)} edge tables",
            flush=True,
        )
        for t in tables:
            print(f"  rows {t} {counts[t]}", flush=True)
        for q in range(1, 10):
            sql = open(os.path.join(a.lsqb, "sql", f"q{q}.sql"), encoding="utf-8").read()
            timer = threading.Timer(a.timeout, con.interrupt)
            timer.start()
            t0 = time.time()
            try:
                got = con.execute(sql).fetchone()[0]
            except duckdb.InterruptException:
                fail(f"SF{a.sf} q{q}: no answer in {a.timeout} s")
                continue
            finally:
                timer.cancel()
            ok = got == want[q]
            print(
                f"q{q} got {got} expected {want[q]} {'equal' if ok else 'DIFFERENT'} {time.time() - t0:.1f} s",
                flush=True,
            )
            if not ok:
                fail(f"SF{a.sf} q{q}: {got} is not the expected {want[q]}")
    print("FAIL: %d" % len(FAILURES) if FAILURES else "OK", flush=True)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
