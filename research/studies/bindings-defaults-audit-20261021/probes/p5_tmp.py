import os, sys, time, signal
import arcadedb_embedded as adb
mode, path = sys.argv[1], sys.argv[2]
db = adb.create_database(path)
db.command("sql","CREATE DOCUMENT TYPE T")
with db.transaction():
    for i in range(1000): db.command("sql","INSERT INTO T SET i=?", i)
print("COMMITTED", flush=True)
if mode == "exit": sys.exit(0)
if mode == "nodrop": os._exit(0)       # no atexit at all
if mode in ("sigint","sigterm","sigkill"):
    # start an uncommitted writer loop, parent signals us
    open(path+".ready","w").write("1")
    try:
        with db.transaction():
            for i in range(10**7): db.command("sql","INSERT INTO T SET i=?", 100000+i)
    except KeyboardInterrupt:
        print("GOT_KEYBOARDINTERRUPT", flush=True); sys.exit(3)
