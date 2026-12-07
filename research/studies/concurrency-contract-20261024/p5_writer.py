"""Child of probe 5: a write burst (ACK after every commit) or a transaction that is open when the signal arrives."""
import json, os, random, signal, sys, time
_ign = signal.getsignal(signal.SIGINT) == signal.SIG_IGN   # nohup/background-job shells hand children SIGINT=ignored: Ctrl-C then never arrives
if _ign: signal.signal(signal.SIGINT, signal.default_int_handler)
from common import *
import faulthandler
faulthandler.register(signal.SIGUSR1, all_threads=True)   # the parent asks for a stack dump (stderr) before it kills a hung child
path, mode = sys.argv[1], sys.argv[2]   # mode: burst | midtx-sleep-nocatch | midtx-busy-nocatch | midtx-busy-catch | midtx-sleep-catch
db = open_db(path) if os.path.exists(path + "/configuration.json") or os.path.isdir(path) and os.listdir(path) else create(path)
if not db.schema.exists_type("Item") if hasattr(db.schema, "exists_type") else False: schema_item(db)
try: start = scalar(db, "SELECT count(*) AS c FROM Item WHERE k < 1000000000")
except Exception: schema_item(db); start = 0
L("READY", runtime_name(), "(sigint_was_ignored)" if _ign else "")
if mode == "burst":
    rnd = random.Random(os.getpid()); k = start
    while True:
        size = rnd.choice([5, 5, 5, 200]); base = k
        with db.transaction():
            for j in range(size): insert_item(db, base + j, f"payload-{base + j}", base, size)
        k += size; L(f"ACK {k}", flush=True)
else:
    sleepy = "sleep" in mode; catch = mode.endswith("-catch"); j = 0
    def body():
        global j
        with db.transaction():
            for _ in range(50): insert_item(db, 2 * 10**9 + j, "uncommitted", 2 * 10**9, 0); j += 1
            L("INTX", flush=True)
            if sleepy: time.sleep(120)
            t0 = time.time()
            while not sleepy and time.time() - t0 < 60: insert_item(db, 2 * 10**9 + j, "uncommitted", 2 * 10**9, 0); j += 1; time.sleep(0.002)   # bounded: an endless transaction is a heap test, not a signal test
    if not catch: body()
    try: body()
    except KeyboardInterrupt:
        st = dict(caught="KeyboardInterrupt", tx_active_after=db.is_transaction_active())
        try:
            st["uncommitted_visible_after"] = scalar(db, "SELECT count(*) AS c FROM Item WHERE k >= 2000000000")
            with db.transaction(): insert_item(db, 3 * 10**9, "after-interrupt", 3 * 10**9, 1)   # the database is still usable in this process
            st["write_after_interrupt"] = True
        except BaseException as e: st["error_after"] = exc_summary(e)
        db.close(); L("KI_CAUGHT " + json.dumps(st), flush=True); sys.exit(0)
