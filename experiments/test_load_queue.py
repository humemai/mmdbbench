"""Every load 3 times through the shared queue (`load_queue`, humemai/mmdbbench#1352), with a fake load command."""

import json
import os
import sys

import load_queue as lq
import run_payload
import shared_queue as sq
import table_core as core

# MODE of a load, by name: what it leaves behind
FAKE = """
import json, os, sys
work, name = os.environ["FAKE_WORK"], os.environ["LOAD_NAME"]
mb = int(os.environ["MMDB_STEP_SCOPE_MB"])
with open(os.path.join(work, "booked_" + name), "a") as f:
    f.write(f"{mb}\\n")
n = len(open(os.path.join(work, "booked_" + name)).read().split())
store = os.path.join(work, "store", name)
os.makedirs(store)
def over(outcome):
    with open(os.path.join(work, f"load_over_cap_{name}.json"), "w") as f:
        json.dump({"name": name, "outcome": outcome, "cap_s": 3600, "error": outcome}, f)
    os.rmdir(store)
    sys.exit(0)
if name == "slow" and n == 2:
    over("over cap")
if name == "hungry" or (name == "tight" and mb < 24576):
    over("out of memory")
if name == "none":
    os.rmdir(store)
    sys.exit(0)
if name == "broken":
    sys.exit(1)
if name == "shot":  # killed below the full limit: no record of the lane, only the step's
    with open(os.environ["MMDB_STEP_RECORD_COPY"], "w") as f:
        json.dump({"outcome": "out of memory"}, f)
    sys.exit(1)
with open(os.path.join(store, "load.json"), "w") as f:
    json.dump({"build_s": 10 * n, "index_s": 1, "store_bytes": 1048576, "load_mem_peak_mib": 1000,
               "load_mem_owned_mib": 500 + n, "load_stages": [{"stage": "data", "mem_owned_mib": 400 + n, "s": 1}]}, f)
"""


def run(tmp_path, monkeypatch, names, seeds=None):
    monkeypatch.setenv("FAKE_WORK", str(tmp_path))
    monkeypatch.setenv("MMDB_HARNESS_COMMIT", "c1")
    cpus = sorted(os.sched_getaffinity(0))[:4]
    cfg = sq.QueueConfig(len(cpus), 1, sq.format_cpus(cpus), 56 * 1024, 1024)
    units = {("table", n): str(tmp_path) for n in names}
    return lq.run(units, [sys.executable, "-c", FAKE], cfg, 24576, str(tmp_path / "logs"), seeds, poll_s=0.01)


def booked(tmp_path, name):
    return [int(x) for x in (tmp_path / f"booked_{name}").read_text().split()]


def test_three_loads_give_the_median_and_keep_one_store(tmp_path, monkeypatch):
    assert run(tmp_path, monkeypatch, ["a"]) == {"table|a": None}
    assert booked(tmp_path, "a") == [24576, 2224, 2224]  # the full limit, then 1.2 times the peak plus the margin
    assert (tmp_path / "store" / "a" / "load.json").exists()
    rec = core.load_records(str(tmp_path))["a"]
    assert rec["build_s"] == {"median": 20, "min": 10, "max": 30, "n": 3}
    assert rec["load_memory"]["data"] == {"median": 402, "min": 401, "max": 403, "n": 3}
    assert run_payload.recorded(rec["store_bytes"], 1048576) == {"median": 1, "min": 1, "max": 1, "n": 3}
    assert run_payload.load_memory_of(rec)["load"]["median"] == 502
    assert run(tmp_path, monkeypatch, ["a"]) == {"table|a": None} and len(booked(tmp_path, "a")) == 3  # a restart


def test_the_first_limit_ends_the_loads_and_memory_only_at_the_full_limit(tmp_path, monkeypatch):
    names = ["slow", "hungry", "tight", "none", "broken"]
    seeds = {"table|tight": 1000, "table|hungry": 1000}
    ends = run(tmp_path, monkeypatch, names, seeds)
    assert ends == {
        "table|slow": "over cap",
        "table|hungry": "out of memory",
        "table|tight": None,
        "table|none": "nothing to load",
        "table|broken": "failed",
    }
    assert len(booked(tmp_path, "slow")) == 2 and not (tmp_path / "store" / "slow").exists()
    assert core.load_over_cap(str(tmp_path), "slow")["outcome"] == "over cap"
    assert booked(tmp_path, "hungry") == [2224, 24576]
    assert booked(tmp_path, "tight") == [2224, 24576, 24576, 24576]  # the low one does not count
    assert not core.load_over_cap(str(tmp_path), "tight")
    assert len(booked(tmp_path, "broken")) == sq.MAX_OWN_INVALID
    assert len(json.load(open(core.load_samples_path(str(tmp_path), "tight")))["loads"]) == 3


def test_a_killed_step_ends_out_of_memory_at_the_full_limit(tmp_path, monkeypatch):
    assert run(tmp_path, monkeypatch, ["shot"]) == {"table|shot": "out of memory"}
    assert booked(tmp_path, "shot") == [24576]
    assert core.load_over_cap(str(tmp_path), "shot")["scale"] is None


def test_a_later_load_outside_the_queue_drops_the_samples(tmp_path, monkeypatch):
    run(tmp_path, monkeypatch, ["a"])
    (tmp_path / "store" / "a" / "load.json").write_text(json.dumps({"build_s": 99}))
    assert core.load_records(str(tmp_path))["a"]["build_s"] == 99


def test_a_booked_load_limits_its_scope_and_keeps_the_settings(monkeypatch):
    import argparse

    a = argparse.Namespace(mem_gb=24)
    monkeypatch.delenv(core.STEP_SCOPE_ENV, raising=False)
    assert core.step_scope_mb(a) == 24576
    monkeypatch.setenv(core.STEP_SCOPE_ENV, "3000")
    assert core.step_scope_mb(a) == 3000


def test_the_text_store_and_the_peaks_of_a_work_folder(tmp_path):
    assert lq.rel_of("text", "sqlite.aligned.nq.vec") == os.path.join("nq", "sqlite.aligned.vec")
    store = tmp_path / "text" / "work" / "store" / "nq" / "sqlite.aligned.vec"
    store.mkdir(parents=True)
    (store / "load.json").write_text(json.dumps({"load_mem_peak_mib": 10.2}))
    assert lq.peaks_of_root(str(tmp_path)) == {"text|sqlite.aligned.nq.vec": 11}
