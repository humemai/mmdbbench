"""Reopen after a fault: recovery, CHECK DATABASE, committed-survives, atomicity, checksums. Prints VERIFY {json}."""
import json, sys, time
from common import *
path, acked = sys.argv[1], int(sys.argv[2]); out = {}
try:
    db = open_db(path)
    chk = check_database(db); out["check_raw"] = json.dumps(chk, default=str)[:400]
    flat = json.dumps(chk, default=str).lower()
    out["check_flags"] = [k for k in ("corrupt", "invalid", "error", "missing", "warning") if any(k in str(key).lower() and bool(val) for r in chk for key, val in r.items())]
    n = scalar(db, "SELECT count(*) AS c FROM Item WHERE k < 1000000000"); bad = 0; keys = []
    for lo in range(0, max(n, 1), 50000):
        for r in db.query("sql", "SELECT k, p, crc FROM Item WHERE k >= ? AND k < ? ORDER BY k", lo, lo + 50000).to_list():
            keys.append(r["k"])
            if r["crc"] != crc(r["k"], r["p"]): bad += 1
    out.update(count=n, acked=acked, acked_lost=max(0, acked - n), crc_bad=bad, contiguous=(keys == list(range(n))),
               uncommitted_visible=scalar(db, "SELECT count(*) AS c FROM Item WHERE k >= 2000000000 AND k < 3000000000"),
               partial_batches=sum(1 for r in db.query("sql", "SELECT b, n, count(*) AS c FROM Item WHERE k < 1000000000 GROUP BY b, n").to_list() if r["c"] != r["n"]))
    with db.transaction(): insert_item(db, 4 * 10**9 + time.time_ns() // 1000, "post-recovery-write", 4 * 10**9, 1)
    out["writable_after_recovery"] = True; db.close()
    out["ok"] = (not out["check_flags"] and out["acked_lost"] == 0 and bad == 0 and out["contiguous"] and out["uncommitted_visible"] == 0 and out["partial_batches"] == 0)
except BaseException as e:
    out.update(ok=False, error=exc_summary(e))
L("VERIFY " + json.dumps(out), flush=True)
