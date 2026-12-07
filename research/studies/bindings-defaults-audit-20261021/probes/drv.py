import subprocess, signal, sys, os, time
R = sys.argv[1]; sig = getattr(signal, "SIG"+sys.argv[2]); interrupt = sys.argv[3] if len(sys.argv)>3 else "0"
p = R+"/s_drv"+sys.argv[2]+interrupt
import shutil; shutil.rmtree(p, ignore_errors=True);
if os.path.exists(p+".ready"): os.remove(p+".ready")
env = dict(os.environ, AUD=R)
code = open("p5.py").read()
if interrupt == "1": code = code.replace("import arcadedb_embedded as adb", "import arcadedb_embedded as adb\nadb.start_jvm(interrupt=True)")
open("p5_tmp.py","w").write(code)
c = subprocess.Popen([".venv/bin/python","-u","p5_tmp.py","sigint",p], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
t0=time.time()
while not os.path.exists(p+".ready") and time.time()-t0<60: time.sleep(0.5)
time.sleep(3); c.send_signal(sig)
try: out,_ = c.communicate(timeout=60)
except subprocess.TimeoutExpired: c.kill(); out,_ = c.communicate(); print("TIMEOUT_KILLED")
print("RC", c.returncode)
print("\n".join(l for l in out.decode().splitlines() if "GOT_KEY" in l or "Traceback" in l or "SEVER" in l or "Error" in l)[:600])
