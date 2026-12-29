"""Regression cases for the matched 1M result check, independent of the legacy studies."""

import json
from pathlib import Path

import pytest

from check_paired_vector import check_inputs, check_outcome, check_result


def write_file(path, magic, fields, checkpoints):
    head = json.dumps(fields).encode()
    path.write_bytes(magic + len(head).to_bytes(4, "little") + head + bytes(40_000 * checkpoints))


def inputs(tmp_path, mix="window", *, large=False, dataset="sift", pool=None, **changes):
    path = tmp_path / "answers"
    metric, dim = ("l2", 128) if dataset == "sift" else ("cosine", 768)
    common = dict(n=1_000_000, k=10, dim=dim, metric=metric, first_tune_query=500, tune_queries=1000)
    if large:
        common["n"] = 10_000_000
    if large and mix == "window":
        first, ops, rows, settle, checkpoints = 0, 33_334_980, 33_339_391, 2_335_309, 13
    elif large:
        first, ops, rows, settle, checkpoints = 0, 9_999_290, 16_000_848, None, 11
    elif mix == "window":
        first, ops, rows, settle, checkpoints = 0, 3_333_280, 3_333_871, 233_934, 13
    else:
        first, ops, rows, settle, checkpoints = 5_000_000, 999_380, 1_600_010, None, 11
    mark = "0123456789abcdef"
    truth = dict(
        **common,
        first_row=first,
        mix=mix,
        version=2,
        seed=3,
        rows=rows,
        settle_ops=settle,
        ops=ops,
        checkpoints=checkpoints,
        first_scored_query=3000,
        scored_queries=1000,
        pool=mark,
        queries=mark,
    )
    truth.update(changes)
    write_file(path, b"BKT2", truth, checkpoints)
    pool_rows = rows if mix == "window" else (26_669_696 if large else 10_000_000)
    tune = dict(
        **common, first_row=first, version=1, pool_mark=mark, queries_mark=mark, pool_bytes=8 + dim * 4 * pool_rows
    )
    if pool is not None:
        tune.update(pool=str(pool.resolve()), pool_bytes=pool.stat().st_size)
    write_file(Path(f"{path}.tune"), b"BKTU", tune, 1)
    return path


@pytest.mark.parametrize("mix", ["window", "growth"])
def test_large_extension_needs_explicit_size_and_cannot_validate_a_matched_run(tmp_path, mix):
    path = inputs(tmp_path, mix, large=True)
    truth = check_inputs(path, "sift", mix, size="10m")
    with pytest.raises(ValueError, match="n: expected"):
        check_inputs(path, "sift", mix)
    with pytest.raises(ValueError, match="n: expected"):
        check_result(result(truth), truth)


def test_large_rejects_the_partial_window_and_wrong_source_size(tmp_path):
    path = inputs(tmp_path, large=True, ops=15_000_000, settle_ops=650_000)
    with pytest.raises(ValueError, match="ops"):
        check_inputs(path, "sift", "window", size="10m")
    path = inputs(tmp_path, "growth", large=True)
    tune = Path(f"{path}.tune")
    data = tune.read_bytes()
    old = str(8 + 512 * 26_669_696).encode()
    assert data.count(old) == 1
    tune.write_bytes(data.replace(old, str(8 + 512 * 26_669_695).encode()))
    with pytest.raises(ValueError, match="pool_bytes"):
        check_inputs(path, "sift", "growth", size="10m")


def growth_file(tmp_path, rows, dim, declared):
    pool = tmp_path / "vectors.bin"
    with pool.open("wb") as file:
        file.write(declared.to_bytes(4, "little") + dim.to_bytes(4, "little"))
        file.truncate(8 + rows * dim * 4)  # sparse fixture, no vector payload
    return pool


@pytest.mark.parametrize(
    "dataset,rows,dim,declared",
    [
        ("sift", 26_669_696, 128, 26_669_696),
        ("sift", 30_000_000, 128, 30_000_000),
        ("cohere", 30_000_000, 768, 35_000_000),
        ("cohere", 35_000_000, 768, 35_000_000),
    ],
)
def test_large_growth_physical_pool(tmp_path, dataset, rows, dim, declared):
    pool = growth_file(tmp_path, rows, dim, declared)
    alias = tmp_path / "alias"
    alias.symlink_to(pool)
    path = inputs(tmp_path, "growth", large=True, dataset=dataset, pool=pool)
    truth = check_inputs(path, dataset, "growth", size="10m", growth_pool=alias)
    assert truth["n"] == 10_000_000 and truth["rows"] == 16_000_848
    if rows == 26_669_696:
        check_inputs(path, dataset, "growth", size="10m")
    else:
        with pytest.raises(ValueError, match="pool_bytes"):
            check_inputs(path, dataset, "growth", size="10m")
    other = pool.rename(tmp_path / "other.bin")
    with pytest.raises(ValueError, match="pool: expected"):
        check_inputs(path, dataset, "growth", size="10m", growth_pool=other)


def test_large_growth_rejects_mismatched_pool(tmp_path):
    pool = growth_file(tmp_path, 35_000_000, 768, 35_000_000)
    path = inputs(tmp_path, "growth", large=True, dataset="cohere", pool=pool)
    for rows, declared, error in [
        (30_000_000, 35_000_000, "pool_bytes"),
        (35_000_000, 30_000_000, "header"),
        (29_999_999, 35_000_000, "length"),
    ]:
        growth_file(tmp_path, rows, 768, declared)
        with pytest.raises(ValueError, match=error):
            check_inputs(path, "cohere", "growth", size="10m", growth_pool=pool)


@pytest.mark.parametrize("size,mix", [("1m", "growth"), ("10m", "window")])
def test_growth_pool_cannot_change_other_workloads(tmp_path, size, mix):
    path = inputs(tmp_path, mix, large=size == "10m")
    with pytest.raises(ValueError, match="10M growth"):
        check_inputs(path, "sift", mix, size=size, growth_pool=path)


def result(truth):
    return dict(
        kind="core",
        result_version=3,
        truth=truth,
        mix=truth["mix"],
        metric="l2",
        seed=3,
        n=1_000_000,
        ops=truth["ops"],
        planned_searches=666_343 if truth["mix"] == "window" else 198_973,
        rate=500.0,
        threads=2,
        search_p99_limit_us=100_000,
        max_lag_s=None,
        target=0.97,
        tune_queries=1000,
        tune_truth_from_file=True,
        checkpoints=[dict(ckpt=0, op=0, live=1_000_000, idle_timed_queries=1000, idle_p99_us=7)],
        search=dict(p99_us=11, sched_p99_us=100_001),
        meets_limits=False,
    )


@pytest.mark.parametrize("mix", ["window", "growth"])
def test_accept_settings_even_when_the_scheduled_latency_fails(tmp_path, mix):
    truth = check_inputs(inputs(tmp_path, mix), "sift", mix)
    check_result(result(truth), truth)


@pytest.mark.parametrize(
    "change",
    [
        {"rate": 300},
        {"max_lag_s": 30},
        {"threads": 3},
        {"search_p99_limit_us": 0},
        {"planned_searches": 1},
        {"tune_truth_from_file": False},
        {"n": 10_000_000},
    ],
)
def test_reject_other_protocols(tmp_path, change):
    truth = check_inputs(inputs(tmp_path), "sift", "window")
    with pytest.raises(ValueError, match=next(iter(change))):
        check_result(result(truth) | change, truth)


@pytest.mark.parametrize("change", [{"ops": 1_500_000}, {"settle_ops": 163_873}, {"first_scored_query": 500}])
def test_wrong_trace_or_query_split(tmp_path, change):
    with pytest.raises(ValueError, match=next(iter(change))):
        check_inputs(inputs(tmp_path, **change), "sift", "window")


def test_evidence_must_be_present(tmp_path):
    truth = check_inputs(inputs(tmp_path), "sift", "window")
    row = result(truth)
    del row["max_lag_s"]
    with pytest.raises(ValueError, match="max_lag_s"):
        check_result(row, truth)
    row = result(truth)
    row["checkpoints"][0]["idle_timed_queries"] = 999
    with pytest.raises(ValueError, match="idle_timed_queries"):
        check_result(row, truth)
    row = result(truth)
    del row["search"]["sched_p99_us"]
    with pytest.raises(ValueError, match="sched_p99_us"):
        check_result(row, truth)


def test_wrong_answer_file(tmp_path):
    path = inputs(tmp_path)
    with pytest.raises(ValueError, match="metric"):
        check_inputs(path, "cohere", "window")
    Path(f"{path}.tune").write_bytes(b"BKTU")
    with pytest.raises(ValueError, match="length"):
        check_inputs(path, "sift", "window")


def outcome_record(truth, prefix, slow):
    counts, _, steps = prefix
    done = sum(counts)
    row = result(truth)
    stopped = done < row["ops"]
    burst = 100_000 if truth["mix"] == "window" and done > row["ops"] // 2 else 0
    row.update(
        ops_done=done,
        aborted_at_op=done if stopped else 0,
        p99_stopped=stopped,
        live_end=1_000_000 + counts[1] - counts[3],
        aging={"burst": {"deletes": burst}},
        add={"n": counts[1]},
        update={"n": counts[2]},
        delete={"n": counts[3] - burst},
        recall_min=0.8,
        maintain={"error": None},
        violations_deleted_returned=0,
        meets_limits=not stopped,
    )
    row["search"].update(n=counts[0], over_100ms=slow, over_2ms_with_major_fault=0, sched_max_us=100_001)
    if not stopped:
        row["search"]["sched_p99_us"] = 100_000
    row["checkpoints"][0].update(recall=0.8)
    row["checkpoints"].extend(dict(ckpt=i, op=op, live=live, recall=0.9) for i, (op, live) in enumerate(steps[1:], 1))
    return row


# Replay of seed 3 through the final operation and the earliest possible stop.
GROWTH = [
    [198973, 400402, 199608, 200397],
    False,
    [
        [0, 1000000],
        [99938, 1020083],
        [199876, 1040114],
        [299814, 1059810],
        [399752, 1080203],
        [499690, 1100096],
        [599628, 1120168],
        [699566, 1139964],
        [799504, 1160129],
        [899442, 1180278],
        [999380, 1200005],
    ],
]
WINDOW = [
    [666343, 1000001, 666935, 1000001],
    False,
    [
        [0, 1000000],
        [333328, 1000000],
        [666656, 1000001],
        [999984, 1000001],
        [1333312, 1000000],
        [1666640, 1000000],
        [1766640, 900000],
        [1999968, 999748],
        [2000574, 1000000],
        [2333296, 1000000],
        [2666624, 1000000],
        [2999952, 1000000],
        [3333280, 1000000],
    ],
]
EARLY = [[1991, 4117, 2070, 2067], True, [[0, 1000000]]]


@pytest.mark.parametrize("mix,prefix,allowed", [("growth", GROWTH, 1990), ("window", WINDOW, 6663)])
def test_last_recoverable_count_and_final_operation(tmp_path, mix, prefix, allowed):
    truth = check_inputs(inputs(tmp_path, mix), "sift", mix)
    row = outcome_record(truth, prefix, allowed)
    check_result(row, truth)
    assert check_outcome(row, prefix) == []
    row.update(meets_limits=False, violations_deleted_returned=1)
    assert "duplicate" in check_outcome(row, prefix)[0]
    row["search"].update(over_100ms=allowed + 1, sched_p99_us=100_001)
    # Both frozen streams actually end on writes. Only a final search could cause a new p99 miss.
    with pytest.raises(ValueError, match="irreversible"):
        check_outcome(row, prefix)
    assert len(check_outcome(row, [prefix[0], True, prefix[2]])) == 2


def test_first_irreversible_miss_is_retained(tmp_path):
    truth = check_inputs(inputs(tmp_path, "growth"), "sift", "growth")
    row = outcome_record(truth, EARLY, 1991)
    assert check_outcome(row, EARLY) == ["scheduled search p99 over 100 ms"]
    for field, value in [("aborted_at_op", 0), ("p99_stopped", False), ("meets_limits", True)]:
        with pytest.raises(ValueError, match=field):
            check_outcome(row | {field: value}, EARLY)
    row["search"]["over_100ms"] -= 1
    with pytest.raises(ValueError, match="irreversible"):
        check_outcome(row, EARLY)


@pytest.mark.parametrize(
    "field,key,value",
    [
        ("delete", "n", 1_000_001),
        ("add", "n", 1_000_000),
        ("update", "n", True),
        ("search", "over_100ms", 6665),
        ("search", "sched_max_us", 100_000),
        ("search", "over_2ms_with_major_fault", 666_344),
        ("search", "sched_p99_us", 100_001),
        ("burst", "deletes", 0),
        ("refill", "op", 2000575),
        ("refill", "live", 0),
        ("refill", "ckpt", 7),
        ("refill", "recall", 1.01),
        ("row", "live_end", 999999),
        ("row", "recall_min", 0.9),
        ("row", "ops_done", False),
        ("row", "checkpoints", []),
    ],
)
def test_bad_stream_evidence(tmp_path, field, key, value):
    truth = check_inputs(inputs(tmp_path), "sift", "window")
    row = outcome_record(truth, WINDOW, 6663)
    targets = {"row": row, "burst": row["aging"]["burst"], "refill": row["checkpoints"][8]}
    targets.get(field, row.get(field))[key] = value
    with pytest.raises(ValueError):
        check_outcome(row, WINDOW)


def test_combined_check_reports_a_valid_failure(tmp_path, monkeypatch, capsys):
    path = inputs(tmp_path, "growth")
    truth = check_inputs(path, "sift", "growth")
    row = outcome_record(truth, EARLY, 1991)

    def fake(cmd, input):
        assert cmd[1:] == ["growth", "1000000", "999380", "0", "10245"]
        assert len(input) == 480000
        return b"verified 120000 IDs\n" + json.dumps(EARLY).encode() + b"\n"

    monkeypatch.setattr("check_paired_vector.subprocess.check_output", fake)
    check_inputs(path, "sift", "growth", result=row, replay=path)
    assert json.loads(capsys.readouterr().out)["passed"] is False
