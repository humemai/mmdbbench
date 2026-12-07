"""Served point read, Python client layers, one process per invocation. usage: py_probe.py ROUTE OP [N] [PORT]
routes: lean (lane's lean_http Session.post(json=).json()), raw (prebuilt bytes on a socket, no parse), rawjson (raw + json.loads)
ops: ping, cy.noop, cy.read1 (bound $id), cy.lit (literal id), sql.read1 (bound :id), sql.lit
Prints p50/p90 in us over N timed calls after 1000 warm-up calls; ids cycle over 20000 persons."""
import sys, time, json, socket, base64, statistics as st, random
route, op = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
PORT = int(sys.argv[4]) if len(sys.argv) > 4 else 2680
import os
HOST = os.environ.get("PSP_HOST","127.0.0.1")
AUTH = "Basic " + base64.b64encode(b"root:dbbenchpass").decode()
rnd = random.Random(7); IDS = [rnd.randrange(20000) for _ in range(N + 1000)]
CYR = "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age"
def body(i):
    pid = IDS[i]
    if op == "cy.noop": return "query", {"language": "opencypher", "command": "RETURN 1 AS x", "limit": -1}
    if op == "cy.read1": return "query", {"language": "opencypher", "command": CYR, "params": {"id": pid}, "limit": -1}
    if op == "cy.lit": return "query", {"language": "opencypher", "command": CYR.replace("$id", str(pid)), "limit": -1}
    if op == "sql.read1": return "query", {"language": "sql", "command": "SELECT name, age FROM Person WHERE id = :id", "params": {"id": pid}}
    if op == "sql.lit": return "query", {"language": "sql", "command": "SELECT name, age FROM Person WHERE id = %d" % pid}
    raise SystemExit(op)
lat = []
CPU0 = [0.0]
if route == "lean":
    import lean_http
    s = lean_http.Session(); s.auth = ("root", "dbbenchpass")
    base = "http://%s:%d/api/v1" % (HOST, PORT)
    for i in range(N + 1000):
        if op == "ping":
            t0 = time.perf_counter_ns(); s.get(base + "/ready", timeout=30); t1 = time.perf_counter_ns()
        else:
            ep, b = body(i)
            t0 = time.perf_counter_ns(); r = s.post(base + "/%s/bench" % ep, json=b, timeout=30); r.raise_for_status(); r.json(); t1 = time.perf_counter_ns()
        if i == 999: CPU0[0] = time.process_time()
        if i >= 1000: lat.append((t1 - t0) / 1e3)
else:
    sock = socket.create_connection((HOST, PORT)); sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    def req(i):
        if op == "ping":
            return ("GET /api/v1/ready HTTP/1.1\r\nHost: %s:%d\r\n\r\n" % (HOST, PORT)).encode()
        ep, b = body(i); d = json.dumps(b, allow_nan=False).encode()
        return ("POST /api/v1/%s/bench HTTP/1.1\r\nHost: %s:%d\r\nAuthorization: %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % (ep, HOST, PORT, AUTH, len(d))).encode() + d
    def read():
        buf = b""
        while b"\r\n\r\n" not in buf: buf += sock.recv(65536)
        h, _, rest = buf.partition(b"\r\n\r\n")
        hl = h.lower(); k = hl.find(b"content-length:")
        n = int(hl[k + 15:hl.find(b"\r\n", k) if hl.find(b"\r\n", k) > 0 else None]) if k >= 0 else 0
        while len(rest) < n: rest += sock.recv(65536)
        return rest
    pre = [req(i) for i in range(N + 1000)] if route != "rawbuild" else None
    for i in range(N + 1000):
        t0 = time.perf_counter_ns()
        sock.sendall(pre[i]); rest = read()
        if route == "rawjson" and rest: json.loads(rest)
        t1 = time.perf_counter_ns()
        if i == 999: CPU0[0] = time.process_time()
        if i >= 1000: lat.append((t1 - t0) / 1e3)
lat.sort()
CPU = (time.process_time() - CPU0[0]) / len(lat) * 1e6
print("%-8s %-10s cpu=%5.1f p50=%6.1f p10=%6.1f p90=%6.1f p99=%6.1f us n=%d" % (route, op, CPU, lat[len(lat)//2], lat[len(lat)//10], lat[len(lat)*9//10], lat[len(lat)*99//100], len(lat)))
