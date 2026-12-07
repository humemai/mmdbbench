"""Stale Java interrupt after a SIGINT that Python handled while running Python code.

usage: python repro_stale.py [trials=500] [pyloop|javaloop]
startJVM(interrupt=False), then TRIALS times: a timer thread sends SIGINT to the
process while the main thread runs a pure Python busy loop, the main thread catches
KeyboardInterrupt and immediately makes a blocking Java call (Thread.sleep(20)).
That call must not raise InterruptedException: the interrupt flag that the JVM
signal thread sets on the main thread belongs to the signal that was already
handled.  (JPype clears it in PyJPMethod_call: hasInterrupt() -> clearInterrupt.)
The busy loop is bounded (1 s): a SIGINT that Python does not notice is counted as lost.
Prints one RESULT line: lost = SIGINT not noticed by the loop within 1 s, late = a KeyboardInterrupt that arrived later, outside the loop, stale = InterruptedException or another exception from the Java call that follows.
"""
import os, random, signal, sys, threading, time
import jpype

trials = int(sys.argv[1]) if len(sys.argv) > 1 else 500
mode = sys.argv[2] if len(sys.argv) > 2 else 'pyloop'   # pyloop: pure Python busy loop; javaloop: loop of cheap Java calls
signal.signal(signal.SIGINT, signal.default_int_handler)
jpype.startJVM(interrupt=False)
Thread = jpype.JClass("java.lang.Thread")
bad = []
lost = []
late = []
for i in range(trials):
    try:
        timer = threading.Timer(random.uniform(0.005, 0.02), os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        got = False
        end = time.monotonic() + 1.0
        try:
            if mode == 'javaloop':
                Math = jpype.JClass("java.lang.Math")
                while time.monotonic() < end:
                    Math.abs(1)
            else:
                while time.monotonic() < end:
                    pass
        except KeyboardInterrupt:
            got = True
        timer.join()
        if not got:
            # the SIGINT was not noticed by the pure Python loop within 1 s
            lost.append(i)
            continue
        try:
            Thread.sleep(20)
        except KeyboardInterrupt:
            late.append(i)
        except BaseException as e:
            bad.append("trial %d: %s" % (i, type(e).__name__))
    except KeyboardInterrupt:
        # a KeyboardInterrupt that arrives outside the places that expect it: late
        late.append(i)
print("RESULT mode=%s trials=%d lost=%d late=%d stale=%d %s" % (mode, trials, len(lost), len(late), len(bad), "; ".join(bad[:5])), flush=True)
os._exit(0 if not bad and not lost and not late else 1)
