# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
import os, shutil, sys, tempfile, time, json, signal
# a background shell leaves SIGINT ignored in its children; the probes send real SIGINTs, so restore Python's handler
signal.signal(signal.SIGINT, signal.default_int_handler)
SCRATCH = os.path.expanduser("~/build-scratch/bindings-robust")
HERE = os.path.dirname(os.path.abspath(__file__))
OV = os.environ.get("OV", "pr390")

def fresh(name):
    p = os.path.join(SCRATCH, name)
    shutil.rmtree(p, ignore_errors=True)
    os.makedirs(SCRATCH, exist_ok=True)
    return p

def rss_hwm_mb():
    for line in open("/proc/self/status"):
        if line.startswith("VmHWM"):
            return int(line.split()[1]) / 1024
def rss_mb():
    for line in open("/proc/self/status"):
        if line.startswith("VmRSS"):
            return int(line.split()[1]) / 1024

def res(probe, status, detail=""):
    """status: PASS | FAIL | OBSERVED"""
    line = f"RESULT\t{probe}\t{status}\t{detail}"
    print("\n" + line, flush=True)
    with open(os.path.join(HERE, "results.tsv"), "a") as f:
        f.write(f"{OV}\t{probe}\t{status}\t{detail}\n")

def count(db, t):
    return db.query("sql", f"SELECT count(*) AS c FROM {t}").first().get("c")

def check(db):
    """CHECK DATABASE: returns (ok, text); bad when any violation/corruption field is non-empty"""
    rows = [x.to_dict() for x in db.command("sql", "CHECK DATABASE")]
    bad = []
    for row in rows:
        for k, v in row.items():
            if k in ("constraintViolatingRecords", "undecodableRecords", "corruptedTimeSeries", "reclaimedUnreferencedFiles", "timeSeriesRepairs", "unreadableStripeDirectories") and str(v) not in ("set()", "[]", "0", "None", ""):
                bad.append((k, str(v)[:80]))
            if k in ("totalConstraintViolations", "corruptedRecords", "totalErrors") and str(v) not in ("0", "None", "set()", "[]"):
                bad.append((k, v))
    return (not bad), (str(bad) if bad else "clean")
