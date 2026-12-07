"""The served arm's load path (INSERT INTO LineItem CONTENT :rows, 2,000 rows per request) over HTTP and embedded, then the lane's analytics, against DuckDB."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *
from docs_scn import gen, queries, point_lookups, LI_NAMES, LI_KINDS, LI_DUCK, q


def scenario(n, seed, flavor, tag, http=True):
    f = f"{W}/data-{tag}.tsv"
    gen(n, seed, flavor, f)
    ops = [{"op": "fresh"}, {"op": "sql", "id": "ddl.type", "cmd": True, "text": "CREATE DOCUMENT TYPE LineItem"}]
    for nm, k in zip(LI_NAMES, LI_KINDS):
        ops.append({"op": "sql", "id": "ddl." + nm, "cmd": True, "text": f"CREATE PROPERTY LineItem.{nm} " + {"S": "STRING", "L": "LONG", "D": "DOUBLE"}[k]})
    if http:
        ops.append({"op": "serve"})
    ops.append({"op": "load_content", "type": "LineItem", "file": f, "cols": LI_KINDS, "names": LI_NAMES, "batch": 2000})
    ops.append({"op": "load_twin", "twin_table": "lineitem", "file": f, "names": LI_NAMES, "twin_types": LI_DUCK, "create": True})
    ops += queries("A.content" + (".http" if http else ".emb"), full=True)
    ops += point_lookups("A.content", [1, 2, 3, n // 8 + 1])
    if http:
        ops.append({"op": "unserve"})
    ops.append({"op": "settle", "type": "LineItem", "maxs": 1})
    ops.append({"op": "reopen"})
    ops += queries("B.reopen", full=False)
    return ops


def run(n, seed, flavor, builds, jdks, http=True):
    import duckdb
    tag = f"content-{'http' if http else 'emb'}-{flavor}-{n}-s{seed}"
    ops = scenario(n, seed, flavor, tag, http)
    # the twin table must exist before load_twin appends: create it
    ops.insert(1, {"op": "twin", "text": "CREATE TABLE lineitem (" + ", ".join(f"{a} {b}" for a, b in zip(LI_NAMES, LI_DUCK)) + ")"})
    for b in builds:
        for j in jdks:
            recs, el = run_java(b, j, ops, tag)
            eng = [r for r in recs if r.get("op") == "engine"]
            print(f"== {tag} {b} jdk{j} {el:.0f}s engine {eng[0]['version'] if eng else None} build {eng[0]['build'][:10] if eng else None}")
            for r in recs:
                if r.get("op") == "load_content":
                    print("   ", r)
            duck = duckdb.connect()
            duck.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
            check(ops, recs, duck, f"{tag}-{b}-{j}")


if __name__ == "__main__":
    run(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4].split(","), sys.argv[5].split(","), http=(sys.argv[6] != "emb") if len(sys.argv) > 6 else True)
