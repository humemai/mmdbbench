"""#813 / #255: KeyboardInterrupt in a plain Python loop after startJVM.

usage: python repro_813.py [interrupt|nointerrupt] [N=5]
The child is the script from issue #813 (startJVM, then a loop of print + time.sleep(1) in a
try/except KeyboardInterrupt/finally).  The parent sends SIGINT 2.5 s after READY and reports,
per trial: the exit status, whether 'Interrupt requested' and the finally message were printed, and the
time from SIGINT to exit.
"""
import signal, subprocess, sys, time
from collections import Counter

if sys.argv[1:2] == ["child"]:
    import jpype
    jpype.startJVM(interrupt=(sys.argv[2] == "interrupt"))
    print("READY", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Interrupt requested", flush=True)
        raise
    finally:
        print("This should be always executed", flush=True)
    sys.exit()

mode = sys.argv[1] if len(sys.argv) > 1 else "nointerrupt"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
count = Counter()
times = []
for _ in range(n):
    p = subprocess.Popen([sys.executable, __file__, "child", mode], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    p.stdout.readline()
    time.sleep(2.5)
    t0 = time.monotonic()
    p.send_signal(signal.SIGINT)
    try:
        out, err = p.communicate(timeout=15)
        dt = time.monotonic() - t0
        times.append(dt)
        key = "rc=%s interrupt_msg=%s finally_msg=%s" % (p.returncode, "Interrupt requested" in out, "always executed" in out)
    except subprocess.TimeoutExpired:
        p.kill(); p.communicate()
        key = "still running 15 s after SIGINT"
    count[key] += 1
for k, v in count.most_common():
    print("%3d/%d  %s: %s" % (v, n, mode, k))
if times:
    print("seconds from SIGINT to exit: min %.2f max %.2f" % (min(times), max(times)))
