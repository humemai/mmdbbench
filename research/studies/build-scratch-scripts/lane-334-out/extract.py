import json, re, sys
f, v, r, secs = sys.argv[1:5]
EMPTY = ("1c61013c3df4605c", "675d5fdb5291e4e4")
try:
    rows = [json.loads(l) for l in open(f)]
except OSError:
    sys.exit(0)
rows = [x for x in rows if x.get("workload") == "oltp"]
if len(rows) != 1 or rows[0].get("error") or rows[0].get("res_graph_delete_n") is None:
    sys.exit(0)
x = rows[0]
want = f"surrealdb-server:{v}"   # the server reports e.g. 3.2.4+20260803.93ab219
if not str(x.get("engine_version")).startswith(want + "+") and x.get("engine_version") != want:
    print(f"engine_version {x.get('engine_version')!r} != {want!r}", file=sys.stderr); sys.exit(0)
n = x["res_graph_delete_n"]; ne = x.get("res_graph_delete_edges_n")
ids = re.findall(r"\((\d+),", x.get("res_graph_delete_sample") or "")
clean = n == 0 and ne == 0 and x.get("res_graph_delete_digest") == EMPTY[0] and x.get("res_graph_delete_edges_digest") == EMPTY[1]
print(f"LANE version={v} run={r} delete_n={n} edges_n={ne} leftover_ids={','.join(ids) if ids else ('none' if clean else 'unknown')} "
      f"clean={'yes' if clean else 'NO'} delete_ops={x.get('delete_ops')} secs={secs}")
