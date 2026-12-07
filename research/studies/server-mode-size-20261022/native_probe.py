#!/usr/bin/env python3
"""native_probe.py LIB MODE (db|http|plugins): load libarcadedb.so with ctypes, create an isolate, open a database, optionally start the server through the
bridge's arcadedb_n_server_start (http: HTTP + Studio; plugins: + Postgres, Redis, Bolt), probe the ports, print one JSON line (RSS after 3 s idle)."""
import ctypes, json, os, socket, sys, tempfile, time, urllib.request, base64
lib = ctypes.CDLL(os.path.abspath(sys.argv[1])); mode = sys.argv[2]; res = {"mode": mode, "lib": sys.argv[1]}
def rss():
    return int([l for l in open("/proc/self/status") if l.startswith("VmRSS")][0].split()[1])
iso, th = ctypes.c_void_p(), ctypes.c_void_p()
assert lib.graal_create_isolate(None, ctypes.byref(iso), ctypes.byref(th)) == 0
lib.arcadedb_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p]; lib.arcadedb_open.restype = ctypes.c_long
tmp = tempfile.mkdtemp(prefix="nat-"); h = lib.arcadedb_open(th, (tmp + "/db").encode()); res["open_handle"] = h
if mode != "db":
    res["has_n_server_start"] = hasattr(lib, "arcadedb_n_server_start")
    f = lib.arcadedb_n_server_start; f.argtypes = [ctypes.c_void_p, ctypes.c_char_p]; f.restype = ctypes.c_void_p
    s = {"arcadedb.server.rootPath": tmp + "/srv", "arcadedb.server.rootPassword": "PlayWithData123!", "arcadedb.server.mode": "development",
         "arcadedb.server.httpIncomingPort": 22481}
    if mode == "plugins":
        s.update({"arcadedb.server.plugins": "Postgres:com.arcadedb.postgres.PostgresProtocolPlugin,Redis:com.arcadedb.redis.RedisProtocolPlugin,Bolt:com.arcadedb.bolt.BoltProtocolPlugin",
                  "arcadedb.postgres.port": 25433, "arcadedb.redis.port": 26380, "arcadedb.bolt.port": 27688})
    t0 = time.time(); p = f(th, json.dumps({"settings": s, "host": "127.0.0.1"}).encode())
    res["server_start_reply"] = ctypes.string_at(p).decode()[:300] if p else None; res["server_start_s"] = round(time.time() - t0, 2)
    time.sleep(1)
    def get(path, auth=False):
        rq = urllib.request.Request("http://127.0.0.1:22481" + path)
        if auth: rq.add_header("Authorization", "Basic " + base64.b64encode(b"root:PlayWithData123!").decode())
        try:
            with urllib.request.urlopen(rq, timeout=10) as r: return r.status, r.read(120).decode("utf-8", "replace")
        except Exception as e: return None, repr(e)[:160]
    res["http_ready"] = get("/api/v1/ready"); res["studio_root"] = get("/"); res["http_server_info"] = get("/api/v1/server", True)
    def tcp(port, payload, n):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
                c.sendall(payload); c.settimeout(5); return c.recv(n).hex()
        except Exception as e: return "ERR " + repr(e)[:100]
    if mode == "plugins":
        res["postgres_sslrequest_reply_hex"] = tcp(25433, bytes.fromhex("0000000804d2162f"), 1)
        res["redis_ping_reply_hex"] = tcp(26380, b"*1\r\n$4\r\nPING\r\n", 32)
        res["bolt_handshake_reply_hex"] = tcp(27688, bytes.fromhex("6060b017") + bytes.fromhex("00000405000004040000000400000003"), 4)
time.sleep(3); res["rss_kb"] = rss()
print(json.dumps(res), flush=True); os._exit(0)
