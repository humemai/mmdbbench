"""Drive the #149 re-take: every arm once per rep, the order rotated each rep (arms
interleaved run by run), one fresh process per run on cores 0-3 inside a systemd
user scope (MemoryMax 3G, no swap; heap 1.5 GiB), records from harness.py appended to out/runs.jsonl.
Run this driver itself on cores 12-15.
Usage: python p1_drive.py <reps> [arm ...]
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from harness import GiB, run_measured  # noqa: E402

PY = "$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python"
DB = os.path.expanduser("~/hunt-work/p-slot-20261004/p1/db")
OUT = os.path.join(HERE, "out")
LIMIT = 3 * GiB
ARMS = ["seq-b1", "par-b1", "seq-b3", "par-b3", "seq-b4", "par-b4", "seq-b8", "par-b8",
        "kseq-default", "kpar-default", "kseq-partitioned", "kpar-partitioned"]

reps = int(sys.argv[1])
arms = sys.argv[2:] or ARMS
os.makedirs(os.path.join(OUT, "logs"), exist_ok=True)
os.makedirs(DB, exist_ok=True)
os.chdir(os.path.dirname(DB))  # the engine writes ./log under the scratch dir, not the notes
env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xms1536m -Xmx1536m")
logf = open(os.path.join(OUT, "drive.log"), "a")


def log(msg):
    print(msg, flush=True)
    logf.write(msg + "\n")
    logf.flush()


log(f"=== start {time.strftime('%Y-%m-%dT%H:%M:%S')} reps={reps} arms={arms}")
for rep in range(reps):
    order = arms[rep % len(arms):] + arms[:rep % len(arms)]
    if rep % 2:
        order = order[::-1]
    for arm in order:
        n = 400_000 if arm.startswith("k") else 1_000_000
        cmd = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=3G", "-p", "MemorySwapMax=0",
               "taskset", "-c", "0-3", PY, os.path.join(HERE, "p1_bench.py"), arm, str(n), DB]
        stamp = time.strftime("%Y%m%dT%H%M%S")
        attempts = run_measured(cmd, LIMIT, f"rep{rep} {arm}", os.path.join(OUT, "logs", f"{stamp}-rep{rep}-{arm}.log"),
                                log=log, env=env,
                                own_stall=lambda r: r["results"][-1].get("own_psi_some_us") if r["results"] else None)
        with open(os.path.join(OUT, "runs.jsonl"), "a") as f:
            for a in attempts:
                f.write(json.dumps({"rep": rep, "arm": arm, **a}) + "\n")
log(f"=== done {time.strftime('%Y-%m-%dT%H:%M:%S')}")
