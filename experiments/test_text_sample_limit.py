"""The fixed scored sample of the text search lane and the limit of a whole query cell (mmdbbench#857).

T02 and T08 are timed and scored on one sample of judged questions, drawn once with the seed of the study; a whole query cell has a limit that the driver
enforces from outside the process that runs it. Offline: no docker, no server; the stand-in engine of the limit test is a child process that sleeps.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import textwrap
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "text_search_lane"), os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import text_search_cells as tc  # noqa: E402
import text_search_cli  # noqa: E402
import text_search_data as data  # noqa: E402
from test_text_search_lane import VecSQLite, lanes, run_cell  # noqa: E402,F401

pytestmark = pytest.mark.usefixtures("lanes")  # the fixture of the text lane's settings

N = 7  # the sample size of these tests; the registered one is data.SCORED_SAMPLE_N


def queries(n):
    return [(i, f"q{i:04d}", f"text {i}") for i in range(n)]


def test_the_registered_sample_is_200():
    src = open(os.path.join(HERE, "text_search_lane", "text_search_data.py"), encoding="utf-8").read()
    assert re.search(
        r"^SCORED_SAMPLE_N = 200 ", src, re.M
    )  # read from the source: the fixture below patches the module value


def test_the_sample_is_a_fixed_subset_in_file_order_and_small_sets_are_used_whole():
    qs = queries(1000)
    s = data.scored_sample(qs)
    assert len(s) == 200 and s == data.scored_sample(list(qs)) and [q[0] for q in s] == sorted(q[0] for q in s)
    assert set(s) <= set(qs)
    small = queries(37)
    assert data.scored_sample(small) == small and data.scored_sample(queries(200)) == queries(200)
    assert data.scored_sample(qs, seed=data.SEED + 1) != s  # the seed decides it


def test_the_sample_is_the_same_in_every_process_and_for_every_python_hash_seed():
    code = (
        "import sys; sys.path[:0] = [%r]; import text_search_data as d;"
        "q = [(i, 'q%%04d' %% i, 't') for i in range(1000)];"
        "print(d.sample_sha256([x[1] for x in d.scored_sample(q)]))" % os.path.join(HERE, "text_search_lane")
    )
    out = {
        subprocess.run(
            [sys.executable, "-c", code],
            env=dict(os.environ, PYTHONHASHSEED=h),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        for h in ("0", "1", "12345", "random")
    }
    here = data.sample_sha256([x[1] for x in data.scored_sample(queries(1000))])
    assert out == {here}


@pytest.fixture(scope="module")
def sampled(tmp_path_factory):
    """A synthetic root of 30 judged questions, prepared with a sample of N, and the SQLite stores."""
    mp = pytest.MonkeyPatch()
    mp.setattr(data, "SCORED_SAMPLE_N", N)
    base = str(tmp_path_factory.mktemp("smp"))
    root, work = os.path.join(base, "data"), os.path.join(base, "work")
    data.write_synthetic(root, "smoke", n_queries=30)
    a = argparse.Namespace(
        data_root=root,
        work=work,
        cpus="0",
        mem_gb=1,
        profile="smoke",
        backend="sqlite",
        config="aligned",
        dataset="nq",
        durability="bounded",
    )
    assert text_search_cli.cmd_prepare(a) == 0
    hybrid = json.load(open(os.path.join(work, "params.json")))["datasets"]["nq"]["hybrid"]
    for cfg in data.CONFIGS:
        assert text_search_cli.cmd_load(argparse.Namespace(**dict(vars(a), config=cfg))) == 0
        # the test-only adapter of T08 (`VecSQLite`) scans the matrix itself: the store only needs the state file that a load with vectors writes
        with open(
            os.path.join(text_search_cli.store_of(work, "nq", "sqlite", cfg), data.VECTORS_VERSION_FILE), "w"
        ) as fh:
            json.dump({"passage_set": {k: hybrid[k] for k in data.SET_FIELDS}}, fh)
    params = json.load(open(os.path.join(work, "params.json")))
    yield a, root, work, params
    mp.undo()


def test_both_classes_share_the_sample_and_prepare_records_its_identity(sampled):
    _, root, _, params = sampled
    nq = params["datasets"]["nq"]
    t02, t08 = ([b["qid"] for b in nq["bindings"][c]] for c in ("T02", "T08"))
    assert t02 == t08 and len(t02) == N
    assert nq["scored_sample"] == {"n": N, "judged_total": 30, "sha256": data.sample_sha256(t02)}
    assert nq["judged_queries"] == 30
    assert [b["qvec"] for b in nq["bindings"]["T08"]]  # the rows of the query vectors follow the sample


def test_scores_use_exactly_the_sample_and_the_row_carries_its_identity(sampled, tmp_path):
    _, _, _, params = sampled
    sha = params["datasets"]["nq"]["scored_sample"]["sha256"]
    runs = str(tmp_path / "runs")
    rows = [
        run_cell(sampled, tmp_path, "T02", key="nq", runs_dir=runs),
        run_cell(sampled, tmp_path, "T08", key="nq", eng=VecSQLite(cpus="0", mem_gb=1, config="aligned", dataset="nq")),
    ]
    for row in rows:
        assert row["judged_queries"] == row["queries_run"] == row["scored_sample_n"] == N
        assert row["scored_sample_sha256"] == sha and row["judged_queries_total"] == 30
    qids = {b["qid"] for b in params["datasets"]["nq"]["bindings"]["T02"]}
    [f] = os.listdir(runs)
    assert {
        ln.split()[0] for ln in open(os.path.join(runs, f)) if ln.strip()
    } == qids  # the run file holds the sample, no other question


def test_a_row_without_a_qualified_form_carries_the_identity_too(sampled, tmp_path):
    _, _, _, params = sampled
    for cls in ("T02", "T08"):
        row = run_cell(sampled, tmp_path, cls, key="nq", forms={cls: {}})
        assert row["outcome"] == "not run" and not row["metrics"]
        assert row["scored_sample_n"] == N and row["judged_queries_total"] == 30
        assert row["scored_sample_sha256"] == params["datasets"]["nq"]["scored_sample"]["sha256"]


def test_the_row_of_a_cell_ended_at_its_limit_names_the_form_and_the_sample(sampled, tmp_path, monkeypatch):
    slot = tmp_path / "slot"
    monkeypatch.setenv(core.CAP_SLOT_ENV, str(slot))
    row = run_cell(sampled, tmp_path, "T02", key="nq")
    partial = json.loads((tmp_path / "slot.partial").read_text())  # what the driver completes
    for field in (
        "form",
        "form_outcome",
        "load_mode",
        "scored_sample_n",
        "scored_sample_sha256",
        "judged_queries_total",
    ):
        assert partial[field] == row[field], field


def test_a_changed_sample_is_refused_and_never_compared_quietly(sampled):
    ds = dict(text_search_cli.ds_ctx(sampled[0], sampled[3], "nq"))
    binds = list(ds["bindings"]["T02"])
    with pytest.raises(RuntimeError, match="not the one recorded"):
        tc.sample_ids(binds[:-1], ds)


def test_a_dataset_with_fewer_judged_questions_than_the_sample_uses_all(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(data, "SCORED_SAMPLE_N", 200)
    base = str(tmp_path_factory.mktemp("small"))
    root, work = os.path.join(base, "d"), os.path.join(base, "w")
    data.write_synthetic(root, "smoke", n_queries=12)
    a = argparse.Namespace(data_root=root, work=work, cpus="0", mem_gb=1, profile="smoke")
    assert text_search_cli.cmd_prepare(a) == 0
    nq = json.load(open(os.path.join(work, "params.json")))["datasets"]["nq"]
    assert nq["scored_sample"]["n"] == nq["scored_sample"]["judged_total"] == 12 == len(nq["bindings"]["T02"])


def test_the_sample_check_compares_the_two_sets_of_scores():
    out = text_search_cli.sample_check(
        {"ndcg_cut_10": 0.5, "recall_100": 0.75}, {"ndcg_cut_10": 0.25, "recall_100": 0.75}, ["a", "b"], ["a", "b", "c"]
    )
    assert (
        out["ndcg_cut_10"]["difference"] == 0.25 and out["recall_100"]["difference"] == 0.0 and out["all_queries"] == 3
    )


# ---------------------------------------------------------------- the limit of a whole query cell


def test_the_limit_is_3600_s_at_the_small_size_and_none_where_no_figure_exists(monkeypatch):
    monkeypatch.delenv(core.CELL_LIMIT_ENV, raising=False)
    assert core.cell_limit_s("beir_nq_small") == 3600 and core.cell_limit_s("cohere_text") == 3600
    assert core.cell_limit_s("beir_hotpotqa_large") == 36000  # the small figure times 10 (#174)
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "2")
    assert core.cell_limit_s("beir_hotpotqa_large") == 2


def test_a_query_cell_arms_the_limit_and_a_write_cell_does_not(sampled, tmp_path, monkeypatch):
    seen = []

    class Spy(core.cell_limit):
        def __init__(self, limit_s):
            super().__init__(limit_s)
            seen.append(limit_s)

    monkeypatch.setattr(core, "cell_limit", Spy)
    monkeypatch.delenv(core.CELL_LIMIT_ENV, raising=False)
    run_cell(sampled, tmp_path, "T01", key="nq")
    assert seen == [3600]
    run_cell(sampled, tmp_path, "T09", key="nq")  # a write cell: no limit of a whole cell
    assert seen == [3600]


CHILD = textwrap.dedent(
    """
    import json, os, subprocess, sys, time
    sys.path[:0] = [{tl!r}, {here!r}]
    import table_cells as tcells
    import table_core as core

    class Eng:
        klass = "in-process"
        def open(self, *a):
            import pagecache
            pagecache.DROPS.not_applicable("a toy engine has no files")
        def version(self): return "fake 1"
        def settings(self): return {{}}
        def settings_ok(self): return True, {{}}
        def declares_durability(self): return False
        def run_stats(self): return {{}}
        def close(self): pass
        def is_syntax_error(self, e): return False

    def body(row, on_cap):
        row["exec_t0"] = 1.0
        if os.environ["CELLTEST_MODE"] == "hang":
            kid = subprocess.Popen(["sleep", "60"])  # an engine's own process
            open(os.environ["CELLTEST_PIDFILE"], "w").write(str(kid.pid))
            time.sleep(60)
        row["outcome"] = "answered"

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    cell = {{"backend": "fake", "lane": "l", "scale": "s", "workload": "w", "durability_class": "-"}}
    with core.cell_limit(core.cell_limit_s("beir_nq_small")):
        tcells.run_envelope(cell, Eng(), "store", os.environ["CELLTEST_DIR"], "0", emit, False, body)
    """
)


@pytest.fixture
def child_ctx(tmp_path, monkeypatch):
    script = tmp_path / "child.py"
    script.write_text(CHILD.format(tl=os.path.join(HERE, "table_lanes"), here=HERE))
    monkeypatch.setattr(driver, "CLI", str(script))
    monkeypatch.setattr(driver, "cleanup_run", lambda run_id: None)
    monkeypatch.setattr(core, "CAP_GRACE_S", 1.0)
    monkeypatch.setenv("CELLTEST_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("CELLTEST_PIDFILE", str(tmp_path / "kid.pid"))
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "1")
    return {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 1, "allow_foreign": True, "run_name": "t"}


def run_driver(ctx, mode, monkeypatch, wait_s=30):
    monkeypatch.setenv("CELLTEST_MODE", mode)
    cell = {"backend": "fake", "lane": "l", "scale": "s", "workload": "w", "durability_class": "-"}
    t0 = time.time()
    r = driver.Run(cell, "0", "0", ctx, "data", "solo")
    while not r.poll():
        assert time.time() - t0 < wait_s, "the driver did not end a cell that is past its limit"
        time.sleep(0.05)
    return r.finish(ctx), time.time() - t0


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # a zombie is gone as far as this test is concerned
        return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def test_a_cell_that_sleeps_past_its_limit_is_ended_from_outside_with_its_children(child_ctx, monkeypatch):
    row, took = run_driver(child_ctx, "hang", monkeypatch)
    assert row["outcome"] == "over cap" and row["valid"] is True and row["metrics"] == {}
    assert row["cap_s"] == 1 and row["cap_scope"] == "cell" and row["cap_enforced_by"] == "driver"
    assert "the cell passed its limit of 1 s" in row["error"]
    assert row["engine_version"] == "fake 1"  # the row as the child had it before the timed part
    assert took < 15  # limit 1 s + grace 1 s + the start of the child, not the 60 s of the sleep
    kid = int(open(child_ctx["work"] + "/kid.pid").read())
    deadline = time.time() + 5
    while alive(kid):
        assert time.time() < deadline, "a child process of the cell is still running"
        time.sleep(0.05)


def test_a_cell_inside_its_limit_is_not_touched(child_ctx, monkeypatch):
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "30")
    row, _ = run_driver(child_ctx, "fast", monkeypatch)
    assert row["outcome"] == "answered" and "cap_scope" not in row and "cap_enforced_by" not in row


def test_the_whole_cell_entry_does_not_collide_with_the_entries_of_clients_or_queries(tmp_path):
    sl = core.CapSlot(str(tmp_path / "s.cap"), create=True)
    sl.arm(0, 0.0)
    sl.arm(core.CAP_CLIENTS, 0.0)  # the last key-value client
    time.sleep(0.01)
    assert sl.overdue_entry(0.0)[0] in (0, core.CAP_CLIENTS) and core.CELL_SLOT > core.CAP_CLIENTS + 0
    sl.disarm(0)
    sl.disarm(core.CAP_CLIENTS)
    sl.arm(core.CELL_SLOT, 0.0)
    time.sleep(0.01)
    assert sl.overdue_entry(0.0) == (core.CELL_SLOT, 0.0)
    sl.close()
