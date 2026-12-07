"""Gold check: the reference solution of every task on every arm (pyapi_refs.py), run through the SAME sandbox and scorer as a model's script.
  pyapi_gold.py [--cells A,B] [--tasks T1,T2] [--workers N] [--out gold_results.json] [--show-failures]
Exit code 0 when every (cell, task) reference reaches the gold state and answers.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells")
    ap.add_argument("--tasks")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--cpus", default="12-15")
    ap.add_argument("--out", default="gold_results.json")
    ap.add_argument("--show-failures", action="store_true")
    ap.add_argument("--strict-probe", action="store_true", help="also run R1 with its transaction block removed on the ArcadeDB cells: the strict default raises, the auto-transaction default does not")
    a = ap.parse_args()
    lo, hi = a.cpus.split("-")
    os.sched_setaffinity(0, set(range(int(lo), int(hi) + 1)))
    os.nice(19 - os.nice(0))
    seed, tasks = T.build_all()
    tasks = [t for t in tasks if not a.tasks or t["id"] in a.tasks.split(",")]
    cells = [c for c in (a.cells.split(",") if a.cells else A.ALL_CELLS) if A.available(c)]
    jobs = [(c, t) for c in cells for t in tasks]

    def work(job):
        cell, task = job
        v = X.score_script(cell, task, R.build_ref(cell, task), seed)
        return job, v

    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(work, jobs))
    table = collections.defaultdict(lambda: [0, 0])
    out = {}
    for (cell, task), v in res:
        table[cell][0] += v["result"] == "correct"
        table[cell][1] += 1
        out[f"{cell}|{task['id']}"] = {k: v[k] for k in ("result", "error_type", "error_sig", "state_ok", "answers_ok", "ms", "diff")}
        if v["result"] != "correct" and a.show_failures:
            print(f"--- {cell} {task['id']}: {v['result']} {v['error_sig'] or ''} diff={json.dumps(v['diff'])[:300]} answers={v['answers']}\n{v['stderr_tail'][-500:]}")
    for cell, (k, n) in table.items():
        print(f"{cell}: reference solution reaches the gold state and answers for {k} of {n} tasks")
    json.dump(out, open(a.out, "w"), indent=1, default=str)
    if a.strict_probe:
        probe = {}
        by = {t["id"]: t for t in tasks}
        for cell in [c for c in cells if A.SPEC[c]["family"] == "adb"]:
            src = R.build_ref(cell, by["R1"]).replace("with db.transaction():\n", "if True:\n")
            v = X.score_script(cell, by["R1"], src, seed)
            probe[cell] = {"result": v["result"], "error_sig": v["error_sig"], "transaction_not_begun": "Transaction not begun" in v["stderr_tail"]}
            print(f"strict probe {cell}: R1 without a transaction block -> {v['result']} {v['error_sig'] or ''}")
        json.dump(probe, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pyapi_strict_probe.json"), "w"), indent=1)
    sys.stdout.flush()
    os._exit(0 if all(k == n for k, n in table.values()) else 1)


if __name__ == "__main__":
    main()
