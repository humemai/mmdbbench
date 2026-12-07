import os, signal, sys, threading, time
def h(*a): print("handler ran"); sys.exit(0)
signal.signal(signal.SIGTERM, h)
threading.Timer(0.5, os.kill, (os.getpid(), signal.SIGTERM)).start()
t0=time.time()
while True:
    if time.time()-t0>5: print("NOT handled in 5 s"); break
