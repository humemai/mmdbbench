#!/usr/bin/env python3
"""The loopback floor: a Python echo server in its own process (pinned by the caller) and a client that sends 64 bytes and reads them back,
the cheapest request/response a client can make on this machine with the same pinning as the audit. usage: tcp_floor.py CLIENT_CPU SERVER_CPU [calls] [runs]. ASCII only."""
import os, socket, subprocess, sys, time, statistics, json
ccpu, scpu = int(sys.argv[1]), int(sys.argv[2])
calls = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
runs = int(sys.argv[4]) if len(sys.argv) > 4 else 10
SERVER = r'''
import os, socket, sys
os.sched_setaffinity(0, {int(sys.argv[1])})
s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", 0)); s.listen(1)
print(s.getsockname()[1], flush=True)
while True:
    c, _ = s.accept(); c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    while True:
        d = c.recv(64)
        if not d: break
        c.sendall(d)
    c.close()
'''
p = subprocess.Popen([sys.executable, "-c", SERVER, str(scpu)], stdout=subprocess.PIPE, text=True)
port = int(p.stdout.readline())
os.sched_setaffinity(0, {ccpu})
res = []
for r in range(runs):
    c = socket.create_connection(("127.0.0.1", port)); c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    msg = b"x" * 64
    for _ in range(500):
        c.sendall(msg); c.recv(64)
    ts = []
    c0 = time.process_time()
    for _ in range(calls):
        a = time.perf_counter(); c.sendall(msg); c.recv(64); ts.append(time.perf_counter() - a)
    cpu = (time.process_time() - c0) / calls * 1e6
    ts.sort(); res.append({"p50_us": ts[calls // 2] * 1e6, "p99_us": ts[int(calls * .99)] * 1e6, "client_cpu_us": cpu})
    c.close()
p.kill()
print(json.dumps({"tcp_floor": res}))
print("p50 per run (us):", " ".join("%.0f" % r["p50_us"] for r in res), "| median %.0f us, client cpu %.0f us" % (statistics.median(r["p50_us"] for r in res), statistics.median(r["client_cpu_us"] for r in res)))
