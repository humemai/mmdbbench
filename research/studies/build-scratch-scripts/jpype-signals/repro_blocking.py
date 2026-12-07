"""SIGINT during blocking Java calls of several kinds, startJVM(interrupt=False).

usage: python repro_blocking.py <kind> [N=20]
kinds: sleep wait cfget park queuetake latch compute
Each trial is a fresh child process; the parent sends SIGINT 0.3 to 0.6 s after READY and
classifies how the Python caller saw it.  'compute' is a Java call that never blocks in an
interruptible wait (a long LongStream sum), a documented limit: the call is not interrupted.
"""
import random, signal, subprocess, sys, time
from collections import Counter

if sys.argv[1:2] == ["child"]:
    import jpype
    jpype.startJVM(interrupt=False)
    J = jpype.JClass
    kind = sys.argv[2]
    print("READY", flush=True)
    try:
        if kind == "sleep":
            J("java.lang.Thread").sleep(30000)
        elif kind == "wait":
            lock = J("java.lang.Object")()
            with jpype.synchronized(lock):
                lock.wait()
        elif kind == "cfget":
            J("java.util.concurrent.CompletableFuture")().get()
        elif kind == "park":
            J("java.util.concurrent.locks.LockSupport").park()
        elif kind == "queuetake":
            J("java.util.concurrent.LinkedBlockingQueue")().take()
        elif kind == "latch":
            J("java.util.concurrent.CountDownLatch")(1).await_()
        elif kind == "compute":
            J("java.util.stream.LongStream").range(0, 1 << 42).sum()
    except KeyboardInterrupt:
        print("KeyboardInterrupt")
    except BaseException as e:
        print(type(e).__name__, e)
    sys.exit()

kind = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
count = Counter()
for _ in range(n):
    p = subprocess.Popen([sys.executable, __file__, "child", kind], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    p.stdout.readline()
    time.sleep(random.uniform(0.3, 0.6))
    t0 = time.monotonic()
    p.send_signal(signal.SIGINT)
    try:
        out, err = p.communicate(timeout=10)
        res = out.strip().splitlines()[-1] if out.strip() else "no output (stderr: %s)" % (err.strip().splitlines() or ["-"])[-1][:50]
        res += " rc=%s" % p.returncode
    except subprocess.TimeoutExpired:
        p.kill(); p.communicate()
        res = "not interrupted within 10 s"
    count[res] += 1
for k, v in count.most_common():
    print("%4d/%d  %s: %s" % (v, n, kind, k))
