"""Check 1M or 10M stream inputs and optionally one matched 1M driver record (#895).

Adapted from kit/paired.py at bc4ca891. Combining --result and --replay
checks the outcome of one attempt. Deployment and study admission are separate.
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

DATASETS = {"cohere": ("cosine", 768), "sift": ("l2", 128)}
# Driver 9dae2df1, seed 3. Growth takes a slice of the original 10M prefix.
STREAMS = {
    "growth": dict(ops=999_380, rows=1_600_010, first_row=5_000_000, checkpoints=11, settle_ops=None),
    "window": dict(ops=3_333_280, rows=3_333_871, first_row=0, checkpoints=13, settle_ops=233_934),
}
SEARCHES = {"growth": 198_973, "window": 666_343}
# Separate 10M extension. From trace-counts, including the first refill after the burst.
LARGE = {
    "growth": dict(ops=9_999_290, rows=16_000_848, first_row=0, checkpoints=11, settle_ops=None),
    "window": dict(ops=33_334_980, rows=33_339_391, first_row=0, checkpoints=13, settle_ops=2_335_309),
}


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
    return json.loads(data[8 : 8 + size]), data[8 + size :]


def growth_rows(pool, dataset, dim, tune):
    """Check the containing float32 file, including the path recorded by the paired driver."""
    physical = pool.resolve(strict=True)
    match(tune, pool=str(physical))
    size = physical.stat().st_size
    rows, remainder = divmod(size - 8, 4 * dim)
    # The original conversion stopped at the last source row the window needs.
    allowed = {26_669_696, 30_000_000}
    if dataset == "cohere":
        allowed.add(35_000_000)
    if remainder or rows not in allowed:
        raise ValueError(f"unexpected growth pool length: {size}")
    with physical.open("rb") as f:
        header = f.read(8)
    # A range of the original file can still carry its original row count.
    original = 35_000_000 if dataset == "cohere" else 1_000_000_000
    if int.from_bytes(header[:4], "little") not in (rows, original) or int.from_bytes(header[4:], "little") != dim:
        raise ValueError("unexpected growth pool header")
    return rows


def check_inputs(path, dataset, mix, *, size="1m", replay=None, growth_pool=None, result=None):
    metric, dim = DATASETS[dataset]
    n, streams, source_rows = {"1m": (1_000_000, STREAMS, 10_000_000), "10m": (10_000_000, LARGE, 26_669_696)}[size]
    common = dict(n=n, k=10, metric=metric, dim=dim, first_tune_query=500, tune_queries=1000)
    stream = streams[mix]
    truth, scores = header(path, b"BKT2", stream["checkpoints"])
    match(truth, **common, **stream, version=2, mix=mix, seed=3, first_scored_query=3000, scored_queries=1000)
    tune, tuning = header(Path(f"{path}.tune"), b"BKTU", 1)
    pool_rows = source_rows if mix == "growth" else stream["rows"]
    if growth_pool is not None:
        if size != "10m" or mix != "growth":
            raise ValueError("--growth-pool applies only to 10M growth")
        pool_rows = growth_rows(growth_pool, dataset, dim, tune)
    match(tune, **common, version=1, first_row=stream["first_row"], pool_bytes=8 + pool_rows * dim * 4)
    for obj, keys in [(truth, ("pool", "queries")), (tune, ("pool_mark", "queries_mark"))]:
        for key in keys:
            if not isinstance(obj.get(key), str) or not re.fullmatch("[0-9a-f]{16}", obj[key]):
                raise ValueError(f"invalid {key} fingerprint")
    if result is not None:
        check_result(result, truth)
    if replay is not None:
        cmd = [str(replay.resolve(strict=True)), mix, str(n), str(stream["ops"]), str(stream["settle_ops"] or 0)]
        if result is not None:
            cmd.append(str(count(result, "ops_done")))
        lines = subprocess.check_output(cmd, input=tuning + scores).splitlines()
        if (
            len(lines) != 1 + int(result is not None)
            or lines[0] != f"verified {(len(tuning) + len(scores)) // 4} IDs".encode()
        ):
            raise ValueError("ID replay did not confirm every answer")
        if result is not None:
            failures = check_outcome(result, json.loads(lines[1]))
            print(json.dumps({"passed": not failures, "failures": failures}))
    return truth


def check_result(row, truth):
    match(truth, n=1_000_000)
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


def count(obj, key):
    value = obj.get(key) if isinstance(obj, dict) else None
    if type(value) is not int or value < 0:
        raise ValueError(f"invalid {key}")
    return value


def slow_limit(searches):
    """First count above budget that reaches the rounded, zero-based p99 rank."""
    return searches - (99 * (searches - 1) + 50) // 100


def check_outcome(row, prefix):
    """Compare a settings-checked record with the seeded replay through ops_done."""
    counts, last_search, checkpoints = prefix
    done = count(row, "ops_done")
    ops = row["ops"]
    if not 0 < done <= ops or sum(counts) != done:
        raise ValueError("invalid operation prefix")
    searches, adds, updates, deletes = counts
    burst = 0
    if row["mix"] == "window":
        burst = row["n"] // 10 if done > ops // 2 else 0
        aging = row.get("aging")
        if not isinstance(aging, dict) or count(aging.get("burst"), "deletes") != burst:
            raise ValueError("inconsistent unpaced burst")
    for name, expected in zip(("search", "add", "update", "delete"), (searches, adds, updates, deletes - burst)):
        if count(row.get(name), "n") != expected:
            raise ValueError(f"wrong {name} count")
    if count(row, "live_end") != row["n"] + adds - deletes:
        raise ValueError("inconsistent live_end")

    search = row["search"]
    slow = count(search, "over_100ms")
    planned = row["planned_searches"]
    if not 0 < searches <= planned or slow > searches or count(search, "over_2ms_with_major_fault") > searches:
        raise ValueError("invalid search counts")
    maximum = count(search, "sched_max_us")
    budget = row["search_p99_limit_us"]
    if maximum < search["sched_p99_us"] or (maximum > budget) != bool(slow):
        raise ValueError("inconsistent scheduled maximum")
    if (search["sched_p99_us"] > budget) != (slow >= slow_limit(searches)):
        raise ValueError("inconsistent scheduled p99")

    # A short prefix can already have a bad p99 but still recover by the end.
    missed = slow == slow_limit(planned)
    stopped = done < ops
    if slow > slow_limit(planned) or (stopped and not missed) or (missed and not last_search):
        raise ValueError("inconsistent irreversible miss")
    match(row, p99_stopped=stopped)
    if count(row, "aborted_at_op") != (done if stopped else 0):
        raise ValueError("inconsistent aborted_at_op")

    if len(row["checkpoints"]) != len(checkpoints):
        raise ValueError("wrong checkpoint count")
    recalls = []
    for i, (entry, (op, live)) in enumerate(zip(row["checkpoints"], checkpoints)):
        if [count(entry, field) for field in ("ckpt", "op", "live")] != [i, op, live]:
            raise ValueError("unexpected checkpoint order, position, or live count")
        recall = entry.get("recall")
        if type(recall) not in (int, float) or not 0 <= recall <= 1:
            raise ValueError("invalid checkpoint recall")
        recalls.append(recall)
    match(row, recall_min=min(recalls))
    failures = []
    if missed:
        failures.append("scheduled search p99 over 100 ms")
    if count(row, "violations_deleted_returned"):
        failures.append("invalid, duplicate, or deleted ID returned")
    maintenance = row.get("maintain")
    if not isinstance(maintenance, dict) or "error" not in maintenance:
        raise ValueError("missing maintenance status")
    if maintenance["error"] is not None:
        failures.append("maintenance error")
    match(row, meets_limits=not failures)
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("mix", choices=STREAMS)
    parser.add_argument("truth", type=Path)
    parser.add_argument("--size", choices=("1m", "10m"), default="1m")
    parser.add_argument("--growth-pool", type=Path, help="physical float32 input for 10M growth")
    parser.add_argument("--replay", type=Path, help="path to the check-live-ids binary built with the generator")
    parser.add_argument("--result", type=Path, help="check settings of one driver record, add --replay for its outcome")
    args = parser.parse_args()
    try:
        if args.result and args.size != "1m":
            parser.error("--result applies only to matched 1M runs")
        result = json.loads(args.result.read_bytes()) if args.result else None
        if args.result and not isinstance(result, dict):
            parser.error("expected a result object")
        check_inputs(
            args.truth,
            args.dataset,
            args.mix,
            size=args.size,
            replay=args.replay,
            growth_pool=args.growth_pool,
            result=result,
        )
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
