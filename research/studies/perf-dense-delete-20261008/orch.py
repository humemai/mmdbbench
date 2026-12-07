# usage: orch.py N ROUNDS OUTPREFIX SPEC_A SPEC_B ; spec = py:TPL:MODE:BATCH | java:JDK:TPL:MODE:BATCH   (TPL none|hash)
import sys, json, subprocess, shutil, os, time
N, R, out, sa, sb = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
H = "$BUILD_SCRATCH/perf-dense-delete"
LIB = os.environ.get("LIBDIR", "$BUILD_SCRATCH/repin-official-26101/lib-official") + "/*"
def rd(p):
    try: return int(open(p).read())
    except Exception: return -1
TZ = "/sys/class/thermal/thermal_zone7/temp"
CT = [f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count" for c in (12,13,14,15)]
def run(spec):
    p = spec.split(":")
    if p[0] == "py":
        o = subprocess.run(["taskset","-c","12-15","uv","run","python",f"{H}/scripts/run1.py",f"{H}/tpl_{p[1]}_{N}",p[2],p[3]],cwd=H,capture_output=True,text=True).stdout
        r = json.loads([l for l in o.splitlines() if l.startswith("{")][-1])
        return r["wall_s"], r["cpu_s"], r["temp0"]/1000, r["throttle_delta"], r["left"]
    jdk, tpl, mode, b = p[1:5]
    lib = ("$BUILD_SCRATCH/perf-dense-delete/lib-main" if len(p)>5 and p[5]=="main" else "$BUILD_SCRATCH/repin-official-26101/lib-official") + "/*"
    w = f"{H}/work_j{os.getpid()}"; shutil.copytree(f"{H}/tpl_{tpl}_{N}", w)
    t0 = [rd(x) for x in CT]; temp = rd(TZ)/1000
    o = subprocess.run(["taskset","-c","12-15",f"{H}/{jdk}/bin/java","-Xms4g","-Xmx4g","--add-modules","jdk.incubator.vector","--enable-native-access=ALL-UNNAMED"]
        + (["-XX:+UseCompactObjectHeaders"] if jdk=="jdk25" else []) + os.environ.get("EXTRA_JVM","").split()
        + ["-cp",lib,f"{H}/java/DeleteBench.java",w,f"{H}/tpl_{tpl}_{N}.npy",mode,b],capture_output=True,text=True)
    t1 = [rd(x) for x in CT]; shutil.rmtree(w)
    r = json.loads([l for l in o.stdout.splitlines() if l.startswith("{")][-1])
    return r["wall_s"], r["cpu_s"], temp, sum(y-x for x,y in zip(t0,t1)), r["left"]
fw = open(out+"_wall.jsonl","w"); fc = open(out+"_cpu.jsonl","w")
for k in range(R+1):
    for arm, spec in (("A",sa),("B",sb)):
        t_0=time.time(); w,c,t,th,left = run(spec); t_1=time.time(); assert left == (int(N.replace("k","000").replace("m","000000"))-1000), left
        for f,v in ((fw,w),(fc,c)):
            f.write(json.dumps({"round":k,"arm":arm,"value":v,"pkg_c":t,"throttle":th,"t0":t_0,"t1":t_1,"ts":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})+"\n"); f.flush()
