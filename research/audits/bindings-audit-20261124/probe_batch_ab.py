"""insert_many and graph_batch with the engine flag autoTransaction off (today's default) against on (the proposed default).

Usage: PYTHONPATH=<wheel dir> uv run ... python probe_batch_ab.py <label> <outfile.jsonl> [pairs]
Interleaved pairs (the order alternates: off,on then on,off, ...), a fresh database for each run, 5 pairs, median of the pair
ratios (on / off, below 1 = faster with the flag on). A control pair (off against off) shows the noise. Laptop, noisy, not a claim.
"""

import json
import os
import shutil
import statistics
import sys
import time

import arcadedb

label = sys.argv[1]
outfile = sys.argv[2]
pairs = int(sys.argv[3]) if len(sys.argv) > 3 else 5
work = f"$BUILD_SCRATCH/audit-20261124-wheels/ab-{label}"
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)
N_DOCS = 50_000
N_V = 20_000
N_E = 40_000


def run_insert_many(flag, tag):
    db = arcadedb.create_database(os.path.join(work, tag))
    db.command("sql", "CREATE DOCUMENT TYPE d")
    db.set_auto_transaction(flag)
    rows = [{"id": i, "name": f"n{i}", "score": i * 0.5} for i in range(N_DOCS)]
    t = time.perf_counter()
    n = db.insert_many("d", rows)
    dt = time.perf_counter() - t
    assert n == N_DOCS
    got = db.query("sql", "SELECT count(*) AS c FROM d").first().get("c")
    assert got == N_DOCS and not db.is_transaction_active()
    db.close()
    shutil.rmtree(os.path.join(work, tag), ignore_errors=True)
    return dt


def run_graph_batch(flag, tag):
    db = arcadedb.create_database(os.path.join(work, tag))
    db.command("sql", "CREATE VERTEX TYPE v")
    db.command("sql", "CREATE EDGE TYPE e")
    db.set_auto_transaction(flag)
    t = time.perf_counter()
    with db.graph_batch(parallel_flush=False) as batch:
        batch.create_vertices("v", N_V)
    dt_v = time.perf_counter() - t
    rids = [r.get_rid() for r in db.query("sql", "SELECT FROM v LIMIT 20000")]
    t = time.perf_counter()
    with db.graph_batch(parallel_flush=False) as batch:
        src = [rids[i % N_V] for i in range(N_E)]
        dst = [rids[(i * 7 + 1) % N_V] for i in range(N_E)]
        batch.new_edges(src, "e", dst)
    dt_e = time.perf_counter() - t
    ne = db.query("sql", "SELECT count(*) AS c FROM e").first().get("c")
    assert ne == N_E, ne
    assert not db.is_transaction_active()
    db.close()
    shutil.rmtree(os.path.join(work, tag), ignore_errors=True)
    return dt_v + dt_e


def ab(fn, name):
    ratios, control = [], []
    off_t, on_t = [], []
    for i in range(pairs):
        order = (False, True) if i % 2 == 0 else (True, False)
        res = {}
        for flag in order:
            res[flag] = fn(flag, f"{name}{i}{int(flag)}")
        off_t.append(res[False])
        on_t.append(res[True])
        ratios.append(res[True] / res[False])
        # control: off against off
        a = fn(False, f"{name}c{i}a")
        b = fn(False, f"{name}c{i}b")
        control.append(b / a)
    rec = {
        "what": name,
        "label": label,
        "off_median_s": round(statistics.median(off_t), 4),
        "on_median_s": round(statistics.median(on_t), 4),
        "ratio_on_over_off_median": round(statistics.median(ratios), 3),
        "ratio_range": [round(min(ratios), 3), round(max(ratios), 3)],
        "control_off_over_off_median": round(statistics.median(control), 3),
        "control_range": [round(min(control), 3), round(max(control), 3)],
    }
    with open(outfile, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(rec, flush=True)


ab(run_insert_many, "insert_many_50000")
ab(run_graph_batch, "graph_batch_20000v_40000e")
shutil.rmtree(work, ignore_errors=True)
