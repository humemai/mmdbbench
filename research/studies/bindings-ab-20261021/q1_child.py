# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# q1_child.py run DB MODE VIA SYNC WAL | verify DB   (driven by q1_async_kill.py). Untimed durability probe of the async executor, one worker, commit_every 100.
# MODE: kill_on_ok (SIGKILL inside the first on_ok callback), kill_applied (SIGKILL inside the per-record callback of record 150),
#       nowait_kill (SIGKILL right after submitting 1000 records, no wait_completion), wait_kill (SIGKILL right after wait_completion, no close).
# VIA: create (create_record + per-record callback) | command (async SQL INSERT + result callback). SYNC: no|yes_nometadata. WAL: wal|nowal.
import sys, os, signal, json
import arcadedb_embedded as adb
from qcommon import *

def main():
    if sys.argv[1] == "verify":
        db = adb.open_database(sys.argv[2]); c = count(db, "T"); ok, txt = check(db)
        r = db.query("sql", "SELECT max(id) AS m, min(id) AS n FROM T").first()
        scan = db.query("sql", "SELECT count(*) AS c FROM T WHERE id + 0 >= 0").first().get("c")
        print("\nVERIFY " + json.dumps(dict(count=c, scan=scan, check=txt, contiguous=(c == 0 or (r.get("n") == 0 and r.get("m") == c - 1)))), flush=True); db.close(); return
    _, _, path, mode, via, sync, wal = sys.argv; log = open(path + ".log", "a")
    def say(s): log.write(s + "\n"); log.flush()
    db = adb.create_database(path); db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE PROPERTY T.id LONG")
    ex = db.async_executor(); ex.set_parallel_level(1).set_commit_every(100).set_transaction_use_wal(wal == "wal").set_transaction_sync(sync)
    applied, oks = [0], [0]
    def die(why): say(f"KILL {why} applied={applied[0]} on_ok={oks[0]}"); os.kill(os.getpid(), signal.SIGKILL)
    def on_ok():
        oks[0] += 1; say(f"on_ok #{oks[0]} applied={applied[0]}")
        if mode == "kill_on_ok" and oks[0] == 1: die("in on_ok")
    def per_record(_r=None):
        applied[0] += 1
        if mode == "kill_applied" and applied[0] == 150: die("in per-record callback 150")
    ex.on_ok(on_ok)
    for i in range(1000):
        if via == "create":
            d = db.new_document("T"); d.set("id", i); ex.create_record(d, callback=per_record)
        else:
            ex.command("sql", "INSERT INTO T SET id = ?", callback=per_record, args=[i])
    if mode == "nowait_kill": die("after submit, before wait_completion")
    ex.wait_completion(); say(f"waited applied={applied[0]} on_ok={oks[0]}")
    if mode == "wait_kill": die("after wait_completion, no close")
    db.close()

main()
