"""Extra gold checks for the after cells (the standard check is `pyapi.sh gold --cells arcadedb-after,arcadedb-jvm-after`, unchanged).
The reference solutions of pyapi_refs.py use `with db.transaction():` and `os.path.exists` + `create_database`, which keep working on the after build;
the model sees only the documentation, so two more variants show that the new behaviour of the build is real and that it is what the pages describe:
  new_api  S1 uses `arcadedb.open_or_create_database(path)` (the call of the quickstart)
  bare     every write task runs with its `with db.transaction():` block removed (auto-transaction default): on the before build this must FAIL
  pyapi_gold_after.py --cells arcadedb-after,arcadedb-jvm-after --variants new_api,bare --out gold_results_after_variants.json
"""
import argparse
import collections
import concurrent.futures
import json
import os
import sys

sys.dont_write_bytecode = True
import pyapi_arms as A  # noqa: E402
import pyapi_refs as R  # noqa: E402
import pyapi_sandbox as X  # noqa: E402
import pyapi_tasks as T  # noqa: E402

S1_NEW = ('import arcadedb\n\ndb = arcadedb.open_or_create_database("memory")\n'
          'if not db.query("sql", "SELECT FROM schema:types WHERE name = \'Topic\'").to_list():\n'
          '    db.command("sql", "CREATE VERTEX TYPE Topic")\n    db.command("sql", "CREATE PROPERTY Topic.id LONG")\n'
          '    db.command("sql", "CREATE PROPERTY Topic.name STRING")\n    db.command("sql", "CREATE INDEX ON Topic (id) UNIQUE")\n'
          'if not db.query("sql", "SELECT FROM Topic WHERE id = 1").to_list():\n'
          '    db.command("sql", "CREATE VERTEX Topic SET id = 1, name = \'inbox\'")\n'
          'db.close()\n')


def build_variant(cell, task, variant):
    src = R.build_ref(cell, task)
    if variant == "new_api":
        return S1_NEW if task["id"] == "S1" else src
    if variant == "bare":
        return src.replace("with db.transaction():\n", "if True:\n")
    raise SystemExit(f"unknown variant {variant}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="arcadedb-after,arcadedb-jvm-after")
    ap.add_argument("--variants", default="new_api,bare")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--cpus", default="12-15")
    ap.add_argument("--out", default="gold_results_after_variants.json")
    a = ap.parse_args()
    lo, hi = a.cpus.split("-")
    os.sched_setaffinity(0, set(range(int(lo), int(hi) + 1)))
    os.nice(19 - os.nice(0))
    seed, tasks = T.build_all()
    cells = [c for c in a.cells.split(",") if A.available(c)]
    jobs = [(c, v, t) for c in cells for v in a.variants.split(",") for t in tasks if not (v == "new_api" and t["id"] != "S1") and not (v == "bare" and t["id"] in ("S1", "S2"))]

    def work(job):
        c, v, t = job
        r = X.score_script(c, t, build_variant(c, t, v), seed)
        return job, r

    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(work, jobs))
    out, tab = {}, collections.defaultdict(lambda: collections.Counter())
    for (c, v, t), r in res:
        out[f"{c}|{v}|{t['id']}"] = {"result": r["result"], "error_sig": r["error_sig"]}
        tab[(c, v)][r["result"]] += 1
    for (c, v), cnt in tab.items():
        print(f"{c} {v}: {sum(cnt.values())} scripts, {dict(cnt)}")
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), a.out), "w"), indent=1)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
