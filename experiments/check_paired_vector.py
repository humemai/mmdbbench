"""Check the frozen SVB 1M inputs and, optionally, one driver's reported settings (#895).

Adapted from kit/paired.py at bc4ca891. This checks the common stream, not
library admission, the database deployment, or whether the attempt passed.
"""

import argparse
import json
import re
from pathlib import Path

DATASETS = {"cohere": ("cosine", 768), "sift": ("l2", 128)}
# Driver 9dae2df1, seed 3. Growth takes a slice of the original 10M prefix.
STREAMS = {
    "growth": dict(ops=999_380, rows=1_600_010, first_row=5_000_000, checkpoints=11, settle_ops=None),
    "window": dict(ops=3_333_280, rows=3_333_871, first_row=0, checkpoints=13, settle_ops=233_934),
}
SEARCHES = {"growth": 198_973, "window": 666_343}


def match(obj, **expected):
    if not isinstance(obj, dict):
        raise ValueError("expected an object")
    for key, value in expected.items():
        if key not in obj or obj[key] != value or isinstance(obj[key], bool) != isinstance(value, bool):
            raise ValueError(f"{key}: expected {value!r}, got {obj.get(key, '<missing>')!r}")


def header(path, magic, checkpoints):
    data = path.read_bytes()
    size = int.from_bytes(data[4:8], "little")
    if data[:4] != magic or len(data) != 8 + size + checkpoints * 1000 * 10 * 4:
        raise ValueError(f"{path}: wrong answer format or length")
    return json.loads(data[8 : 8 + size])


def check_inputs(path, dataset, mix):
    metric, dim = DATASETS[dataset]
    common = dict(n=1_000_000, k=10, metric=metric, dim=dim, first_tune_query=500, tune_queries=1000)
    stream = STREAMS[mix]
    truth = header(path, b"BKT2", stream["checkpoints"])
    match(truth, **common, **stream, version=2, mix=mix, seed=3, first_scored_query=3000, scored_queries=1000)
    tune = header(Path(f"{path}.tune"), b"BKTU", 1)
    pool_rows = 10_000_000 if mix == "growth" else stream["rows"]
    match(tune, **common, version=1, first_row=stream["first_row"], pool_bytes=8 + pool_rows * dim * 4)
    for obj, keys in [(truth, ("pool", "queries")), (tune, ("pool_mark", "queries_mark"))]:
        for key in keys:
            if not isinstance(obj.get(key), str) or not re.fullmatch("[0-9a-f]{16}", obj[key]):
                raise ValueError(f"invalid {key} fingerprint")
    return truth


def check_result(row, truth):
    mix = truth["mix"]
    match(
        row,
        kind="core",
        result_version=3,
        truth=truth,
        mix=mix,
        metric=truth["metric"],
        seed=3,
        n=1_000_000,
        ops=STREAMS[mix]["ops"],
        planned_searches=SEARCHES[mix],
        rate=500,
        threads=2,
        search_p99_limit_us=100_000,
        max_lag_s=None,
        target=0.97,
        tune_queries=1000,
        tune_truth_from_file=True,
    )
    checkpoints = row.get("checkpoints")
    if not isinstance(checkpoints, list) or not checkpoints:
        raise ValueError("missing initial checkpoint")
    initial = checkpoints[0]
    match(initial, ckpt=0, op=0, live=1_000_000, idle_timed_queries=1000)
    search = row.get("search")
    for obj, field in [(initial, "idle_p99_us"), (search, "p99_us"), (search, "sched_p99_us")]:
        if not isinstance(obj, dict) or type(obj.get(field)) is not int or obj[field] < 0:
            raise ValueError(f"missing or invalid {field}")
    if search["sched_p99_us"] < search["p99_us"]:
        raise ValueError("scheduled p99 below call p99")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("mix", choices=STREAMS)
    parser.add_argument("truth", type=Path)
    parser.add_argument("--result", type=Path, help="one JSON record from the paired driver")
    args = parser.parse_args()
    try:
        truth = check_inputs(args.truth, args.dataset, args.mix)
        if args.result:
            check_result(json.loads(args.result.read_bytes()), truth)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
