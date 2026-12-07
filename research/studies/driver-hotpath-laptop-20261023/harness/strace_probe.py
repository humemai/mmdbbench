# usage: strace_probe.py ROUTE ; makes 200 one-row reads (after 20 warm-up) and prints; run under strace -f -c / -e trace=...
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
r = R.make_route(sys.argv[1]); fn = r.ops()["sql.read1"] if sys.argv[1] != "off_http_async" else None
if fn is None:
    fn = r.ops()["sql.read1"]
for i in range(20): fn(i)
os.write(2, b"MARK\n")
for i in range(200): fn(20 + i)
os.write(2, b"END\n")
r.close()
