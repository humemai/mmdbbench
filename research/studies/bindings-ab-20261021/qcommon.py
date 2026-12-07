# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# Helpers for the untimed probes q1_*, q2_*, q3_* (FINDINGS-2.md). Same CHECK DATABASE rule as ../bindings-robust-20261021/common.py.
import os, shutil, signal, json, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
SCRATCH = os.path.expanduser("~/build-scratch/bindings-robust2")
HERE = os.path.dirname(os.path.abspath(__file__))

def fresh(name):
    p = os.path.join(SCRATCH, name); shutil.rmtree(p, ignore_errors=True); os.makedirs(SCRATCH, exist_ok=True); return p

def count(db, t): return db.query("sql", f"SELECT count(*) AS c FROM {t}").first().get("c")

def check(db):
    """CHECK DATABASE -> (ok, text); bad when any violation/corruption field is non-empty."""
    bad = []
    for row in [x.to_dict() for x in db.command("sql", "CHECK DATABASE")]:
        for k, v in row.items():
            if k in ("constraintViolatingRecords", "undecodableRecords", "corruptedTimeSeries", "reclaimedUnreferencedFiles", "timeSeriesRepairs", "unreadableStripeDirectories") and str(v) not in ("set()", "[]", "0", "None", ""):
                bad.append((k, str(v)[:80]))
            if k in ("totalConstraintViolations", "corruptedRecords", "totalErrors") and str(v) not in ("0", "None", "set()", "[]"):
                bad.append((k, v))
    return (not bad), (str(bad) if bad else "clean")

def vm(key):
    for line in open("/proc/self/status"):
        if line.startswith(key): return int(line.split()[1]) / 1024
