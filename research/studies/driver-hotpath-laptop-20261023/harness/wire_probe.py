# usage: wire_probe.py ROUTE ; one call of each single-statement operation and one transaction, run under `strace -f -s 8192 -e trace=sendto`; wire_compare.py reads the traces
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
r = R.make_route(sys.argv[1]); o = r.ops()
for op in ("sql.read1", "cy.read1", "sql.read100", "sql.update1", "cy.update1", "sql.tx1", "sql.noop"):
    o[op](3)
r.close()
