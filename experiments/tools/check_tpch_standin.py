"""Regenerate the DuckDB stand-in for TPC-H SF10 and compare it with datasets/manifest.json (humemai/mmdbbench#341).

The official TPC-H kit (dbgen 3.0.1) is behind a registration form with a single-use link and may not be re-hosted (TPC EULA), so SF10 of the official generator
cannot be fetched or pinned by a stranger or a runner. This tool is the stand-in and is labelled as one wherever it appears: the `tpch` extension of DuckDB
(the version in the manifest entry `tpch-sf10-standin`) generates the eight tables with `CALL dbgen(sf=N)`, each table is written with `COPY ... (DELIMITER '|',
HEADER false)` and a `|` is appended to every line (the official `.tbl` form), and the rows, bytes and SHA-256 of every table are compared with the manifest.
At SF1 the same output is compared with the official SF1 files of the entry `tpch-sf1` and the result is printed per table (a finding, never a failure): it is
what says how far the stand-in is from the official output.

    uv run --no-project --with duckdb==2.0.1 python -I experiments/tools/check_tpch_standin.py --out DIR [--sf 10] [--no-sf1]

Writes nothing but temporary files under DIR (removed after hashing). Exit status 0 when SF10 equals the manifest, 1 otherwise.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys

import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(os.path.dirname(os.path.dirname(HERE)), "datasets", "manifest.json")
TABLES = ["region", "nation", "supplier", "customer", "part", "partsupp", "orders", "lineitem"]
FAILURES = []


def fail(msg):
    FAILURES.append(msg)
    print("FAIL " + msg, flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error::" + msg)


def generate(sf, out, threads):
    os.makedirs(out, exist_ok=True)
    c = duckdb.connect()
    c.execute(f"SET threads={threads}")
    c.execute("INSTALL tpch; LOAD tpch")
    c.execute(f"CALL dbgen(sf={sf})")
    res = {}
    for t in TABLES:
        n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        p = os.path.join(out, t + ".raw")
        c.execute(f"COPY {t} TO '{p}' (DELIMITER '|', HEADER false)")
        h, b = hashlib.sha256(), 0
        with subprocess.Popen(["sed", "s/$/|/", p], stdout=subprocess.PIPE) as q:
            for chunk in iter(lambda: q.stdout.read(1 << 22), b""):
                h.update(chunk)
                b += len(chunk)
        os.remove(p)
        res[t] = {"rows": n, "bytes": b, "sha256": h.hexdigest()}
        print(f"SF{sf} {t} rows={n} bytes={b} sha256={h.hexdigest()}", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sf", default="10")
    ap.add_argument("--no-sf1", action="store_true")
    ap.add_argument("--threads", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    ds = {d["id"]: d for d in json.load(open(MANIFEST, encoding="utf-8"))["datasets"]}
    print("duckdb", duckdb.__version__, flush=True)
    if not a.no_sf1:
        sf1 = generate("1", os.path.join(a.out, "sf1"), a.threads)
        off = {f["path"].split("/")[-1][:-4]: f for f in ds["tpch-sf1"]["files"] if f["kind"] == "generated"}
        for t in TABLES:
            same = sf1[t]["sha256"] == off[t]["sha256"]
            print(
                f"official SF1 vs stand-in, {t}: rows {sf1[t]['rows']} vs {off[t].get('rows')}, bytes {sf1[t]['bytes']} vs {off[t]['bytes']}, "
                f"{'byte for byte equal' if same else 'different'}",
                flush=True,
            )
    res = generate(a.sf, os.path.join(a.out, "sf" + a.sf), a.threads)
    pin = {f["path"].split("/")[-1][:-4]: f for f in ds["tpch-sf10-standin"]["files"]}
    for t in TABLES:
        for k in ("rows", "bytes", "sha256"):
            if res[t][k] != pin[t][k]:
                fail(f"SF{a.sf} {t}: {k} {res[t][k]} is not the pinned {pin[t][k]}")
    print("FAIL: %d" % len(FAILURES) if FAILURES else "OK", flush=True)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
