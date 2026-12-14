"""The assertions of mixed_pass_smoke.sh (humemai/mmdbbench#648): after one mixed pass over the real graph, time series and vector lane CLIs, every modality has
scored rows that carry the pass id, its A/A copy ran, and the pass ended with no cell short or broken. usage: mixed_pass_smoke_check.py WORKDIR"""

import glob
import json
import os
import sys

LANES = {"graph": "graph/study", "time_series": "ts/study", "vector": "vector/run"}


def rows_of(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def main(w):
    (result,) = glob.glob(os.path.join(w, "mixed", "queue_mixed_result-*.json"))  # one pass in this folder
    res = json.load(open(result, encoding="utf-8"))
    queue = json.load(open(os.path.join(w, "mixed", "queue_mixed.json"), encoding="utf-8"))
    problems = []
    for what in ("short", "broken", "stopped"):  # `dropped` is the spare runs the queue did not need
        if res.get(what):
            problems.append(f"the pass ended with {what}: {res[what]}")
    if (queue.get("needed_spread"), queue.get("spread_limit")) != (
        5,
        0.05,
    ):  # the lanes' plans without flags carry the default rule (#689)
        problems.append(
            f"the queue has no default spread rule: {queue.get('needed_spread')}, {queue.get('spread_limit')}"
        )
    if queue["problems"]:
        problems.append(f"queue problems: {queue['problems'][:3]}")
    pass_ids = set()
    for lane, folder in LANES.items():
        keys = [k for k in queue["needed"] if k.split("|", 1)[0] == lane]
        aa = [k for k in queue["aa_cells"] if k.split("|", 1)[0] == lane]
        if not keys or not aa:
            problems.append(f"{lane}: {len(keys)} cells and {len(aa)} A/A copies in the queue")
        for k in keys:  # every cell and every A/A copy got its valid runs
            if (
                res["valid"].get(k, 0) < queue["needed"][k]
            ):  # a cell the spread rule raised is held to its 5 by `short` above
                problems.append(f"{k}: {res['valid'].get(k, 0)} valid runs of {queue['needed'][k]}")
        rows = [r for r in rows_of(os.path.join(w, folder, "rows.jsonl")) if r.get("mode") == "parallel"]
        mixed = [r for r in rows if r.get("mixed_pass")]
        scored = [r for r in mixed if r.get("modality") == lane and r.get("outcome") not in (None, "error")]
        print(
            f"{lane}: {len(rows)} parallel rows, {len(mixed)} of the mixed pass, {len(scored)} scored, {len(keys)} queue cells"
        )
        if not scored:
            problems.append(f"{lane}: no scored row of the mixed pass")
        pass_ids |= {r["mixed_pass"] for r in mixed}
    if len(pass_ids) != 1:
        problems.append(f"the rows carry {len(pass_ids)} pass ids: {sorted(pass_ids)}")
    first = [k.split("|", 1)[0] for k in (j["cell"] for j in queue["jobs"][:12])]
    if len(set(first)) < 2:
        problems.append(f"the first 12 runs of the queue are one modality: {sorted(set(first))}")
    for p in problems:
        print("PROBLEM " + p)
    print("mixed pass smoke:", "FAILED" if problems else "ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
