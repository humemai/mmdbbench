"""SIGTERM (or SIGINT) against a JPype child with startJVM(interrupt=False).

usage: termmatrix.py <label> <states,comma> <blocks,comma> <signame> <trials> <outfile>

For every (state, block) cell, TRIALS fresh child processes start the JVM with
interrupt=False, print READY and then block as BLOCK says.  The parent sends the
signal and waits up to CAP seconds.  One JSON line per trial goes to OUTFILE.

state: none          Python handler for the signal is the default
       before        Python handler (sys.exit(0)) registered before startJVM
       after         Python handler (sys.exit(0)) registered after startJVM
       ign_before    SIG_IGN set before startJVM
       ign_after     SIG_IGN set after startJVM
       dfl_before    SIG_DFL set explicitly before startJVM (matters for SIGINT)
block: pysleep       time.sleep(30)
       javasleep     java.lang.Thread.sleep(30000)
       busy          while True: pass
       gilhold       3 ** (10 ** 8): one C call of about 100 s that holds the GIL
"""
import glob, json, os, signal, subprocess, sys, tempfile, threading, time

CAP = 10.0
CHILD = r'''
import os, signal, sys, time, resource
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
state, block, signame = sys.argv[1:4]
sig = getattr(signal, signame)
def handler(*a):
    sys.exit(0)
if state == "before":
    signal.signal(sig, handler)
elif state == "ign_before":
    signal.signal(sig, signal.SIG_IGN)
elif state == "dfl_before":
    signal.signal(sig, signal.SIG_DFL)
import jpype
jpype.startJVM(interrupt=(os.environ.get('JP_INTERRUPT') == '1'))
if state == "after":
    signal.signal(sig, handler)
elif state == "ign_after":
    signal.signal(sig, signal.SIG_IGN)
print("READY", flush=True)
if block == "pysleep":
    time.sleep(30)
elif block == "javasleep":
    jpype.JClass("java.lang.Thread").sleep(30000)
elif block == "gilhold":
    x = 3 ** (10 ** 8)   # about 100 s inside one C call that holds the GIL
else:
    while True:
        pass
sys.exit(99)
'''

def trial(state, block, signame):
    with tempfile.TemporaryDirectory() as cwd:
        errfile = os.path.join(cwd, "stderr.txt")
        with open(errfile, "wb") as err:
            # a process started from a background shell can inherit SIGINT as ignored,
            # and then Python does not install default_int_handler: start from SIG_DFL
            p = subprocess.Popen([sys.executable, "-c", CHILD, state, block, signame], cwd=cwd,
                                 stdout=subprocess.PIPE, stderr=err,
                                 preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
            guard = threading.Timer(120, p.kill); guard.start()
            ready = p.stdout.readline().decode().strip()
            row = {"state": state, "block": block, "sig": signame, "ready": ready}
            if ready != "READY":
                p.kill(); p.wait(); guard.cancel(); p.stdout.close()
                row["outcome"] = "child did not start"
                row["stderr"] = open(errfile, errors="replace").read()[-300:]
                return row
            time.sleep(0.3)   # let the main thread reach its blocking call
            t0 = time.monotonic()
            p.send_signal(getattr(signal, signame))
            try:
                p.wait(timeout=CAP)
                row["elapsed_s"] = round(time.monotonic() - t0, 3)
                row["rc"] = p.returncode
            except subprocess.TimeoutExpired:
                row["rc"] = None
                row["elapsed_s"] = None
                p.kill(); p.wait()
            guard.cancel(); p.stdout.close()
        errtxt = open(errfile, errors="replace").read()
        reports = glob.glob(cwd + "/hs_err_pid*.log")
        row["hs_err"] = len(reports)
        keep = os.environ.get("KEEP_HS_ERR")
        if keep and reports:
            import shutil
            os.makedirs(keep, exist_ok=True)
            tag = "%s-%s-%s-%d" % (state, block, signame, int(time.time() * 1000))
            for r in reports:
                shutil.copy(r, os.path.join(keep, tag + "-" + os.path.basename(r)))
            shutil.copy(errfile, os.path.join(keep, tag + "-stderr.txt"))
        row["stderr_tail"] = errtxt.strip().splitlines()[-1][:120] if errtxt.strip() else ""
        row["interrupted_exc"] = "InterruptedException" in errtxt
        row["keyboard_interrupt"] = "KeyboardInterrupt" in errtxt
    return row

if __name__ == "__main__":
    label, states, blocks, signame, trials, outfile = sys.argv[1:7]
    with open(outfile, "a") as out:
        for state in states.split(","):
            for block in blocks.split(","):
                for i in range(int(trials)):
                    row = trial(state, block, signame)
                    row.update(label=label, trial=i)
                    out.write(json.dumps(row) + "\n"); out.flush()
