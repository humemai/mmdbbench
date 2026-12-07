# usage: run1.py TEMPLATE ARM BATCH  -> prints one json line
import sys, os, json, time, shutil, numpy as np, arcadedb_embedded as arcadedb
tpl, arm, B = sys.argv[1], sys.argv[2], int(sys.argv[3])
work = f"$BUILD_SCRATCH/perf-dense-delete/work_{os.getpid()}"
shutil.copytree(tpl, work)
v = np.load(tpl + ".npy"); n = len(v)
vic = sorted(np.random.default_rng(3).choice(n, 1000, replace=False).tolist())
db = arcadedb.open_database(work, jvm_kwargs={"heap_size":"4g"})
for q in range(20):
    db.query("sql","SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance","Article[embedding]",arcadedb.to_java_float_array(v[q]),10,100).to_list()
rids = None
if arm == "rid":
    rids = [r["r"] for r in db.query("sql","SELECT @rid AS r FROM Article WHERE vid IN :ids",{"ids":vic}).to_list()]
    rids = [str(x) for x in rids]; assert len(rids)==1000
def rd(p):
    try: return int(open(p).read())
    except Exception: return -1
tz="/sys/class/thermal/thermal_zone7/temp"
ct=[f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count" for c in (12,13,14,15)]
t0=[rd(p) for p in ct]; temp0=rd(tz)
c0=time.process_time(); w0=time.perf_counter()
for lo in range(0,1000,B):
    db.begin()
    if arm=="rid":
        db.command("sql","DELETE FROM ["+",".join(rids[lo:lo+B])+"]")
    else:
        db.command("sql","DELETE FROM Article WHERE vid IN :ids",{"ids":vic[lo:lo+B]})
    db.commit()
w=time.perf_counter()-w0; c=time.process_time()-c0
t1=[rd(p) for p in ct]; temp1=rd(tz)
left = db.query("sql","SELECT count(*) AS c FROM Article").to_list()[0]["c"]
db.close(); shutil.rmtree(work)
print(json.dumps({"arm":arm,"batch":B,"tpl":os.path.basename(tpl),"wall_s":w,"cpu_s":c,"left":int(left),
 "temp0":temp0,"temp1":temp1,"throttle_delta":sum(b-a for a,b in zip(t0,t1))}))
