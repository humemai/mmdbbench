"""check_row.py <results.jsonl> <version> <run> <seconds>: print one LANE line for the OLTP row of a cell, or nothing when the cell gave no usable row.

The delete leaves nothing behind when the empty scan after it has no person and no edge: `res_graph_delete_n` and `res_graph_delete_edges_n` are 0. The result digests are printed too (the
digests of an empty scan, 1c61013c3df4605c and 675d5fdb5291e4e4, were taken from a clean row of the 3.3.4 study), but the verdict is the two counts."""

import json
import re
import sys

EMPTY = ("1c61013c3df4605c", "675d5fdb5291e4e4")
f, v, r, secs = sys.argv[1:5]
try:
    rows = [json.loads(line) for line in open(f)]
except OSError:
    sys.exit(0)
rows = [x for x in rows if x.get("workload") == "oltp"]
if len(rows) != 1 or rows[0].get("error") or rows[0].get("res_graph_delete_n") is None:
    sys.exit(0)
x = rows[0]
ev = str(x.get("engine_version"))
if v not in ev:
    print(f"engine_version {ev!r} does not name {v!r}", file=sys.stderr)
    sys.exit(0)
n, ne = x["res_graph_delete_n"], x.get("res_graph_delete_edges_n")
ids = re.findall(r"\((\d+),", x.get("res_graph_delete_sample") or "")
clean = n == 0 and ne == 0
digests = x.get("res_graph_delete_digest") == EMPTY[0] and x.get("res_graph_delete_edges_digest") == EMPTY[1]
print(
    f"LANE version={v} run={r} delete_n={n} edges_n={ne} leftover_ids={','.join(ids) if ids else ('none' if clean else 'unknown')} "
    f"clean={'yes' if clean else 'NO'} empty_digests={'yes' if digests else 'no'} delete_ops={x.get('delete_ops')} engine_version={ev} secs={secs}"
)
