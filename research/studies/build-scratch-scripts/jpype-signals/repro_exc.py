"""SIGINT arriving while JPype converts a Java exception to Python (startJVM(interrupt=False)).

usage: python repro_exc.py [seconds=20] [noraise|nosignal]
The main thread calls Integer.parseInt("x") in a loop (NumberFormatException, converted in
JPJavaError::toPython) while a timer thread sends SIGINT every 1-5 ms.  Each SIGINT is caught as
KeyboardInterrupt around the loop and the loop restarts.  Prints one RESULT line: counts of
KeyboardInterrupt and of any other exception class that escaped.  A process abort ("Fatal error in
exception handling", exit status -6) shows up as a missing RESULT line.
"""
import os, random, signal, sys, threading, time
import jpype

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
if len(sys.argv) > 2 and sys.argv[2] == "noraise":
    # control: a Python handler that returns normally instead of raising KeyboardInterrupt
    signal.signal(signal.SIGINT, lambda *a: None)
else:
    signal.signal(signal.SIGINT, signal.default_int_handler)
jpype.startJVM(interrupt=False)
Integer = jpype.JClass("java.lang.Integer")
NFE = jpype.JClass("java.lang.NumberFormatException")
stop = time.monotonic() + seconds
ki = 0
other = {}
stopflag = threading.Event()

def sender():
    while not stopflag.is_set():
        time.sleep(random.uniform(0.001, 0.005))
        os.kill(os.getpid(), signal.SIGINT)

t = threading.Thread(target=sender, daemon=True)
if not (len(sys.argv) > 2 and sys.argv[2] == "nosignal"):   # control: no SIGINT at all
    t.start()
while time.monotonic() < stop:
    try:
        for _ in range(2000):
            try:
                Integer.parseInt("x")
            except NFE:
                pass
    except KeyboardInterrupt:
        ki += 1
    except BaseException as e:
        other[type(e).__name__] = other.get(type(e).__name__, 0) + 1
stopflag.set()
if t.is_alive():
    t.join()
try:
    time.sleep(0.05)
except KeyboardInterrupt:
    ki += 1
print("RESULT keyboard_interrupts=%d other=%s" % (ki, other), flush=True)
os._exit(0)
