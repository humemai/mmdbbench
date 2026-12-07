import hashlib, os, sys, ladybug
d = ladybug.Database(":memory:"); c = ladybug.Connection(d)
def sha():
    p = os.path.expanduser("~/.lbdb/extension/0.22.0/linux_amd64/vector/libvector.lbug_extension")
    return (hashlib.sha256(open(p, "rb").read()).hexdigest(), os.path.getmtime(p)) if os.path.exists(p) else None
mode = sys.argv[1]
print("before", sha())
try:
    c.execute("INSTALL vector"); print("INSTALL ok")
except Exception as e:
    print("INSTALL error:", str(e)[:200])
print("after ", sha())
try:
    c.execute("LOAD vector"); print("LOAD ok")
except Exception as e:
    print("LOAD error:", str(e)[:200])
