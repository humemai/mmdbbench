"""vector_lane: build once, measure on a copy (humemai/mmdbbench#326). No docker, no server; the stand-in engine keeps its vectors in a real SQLite file, so the copy,
the two SHA-256 and the reopen are the real code paths, and `sqlite_vec` runs the same checks when it is installed."""

import dataclasses
import json
import os
import sqlite3
import struct
from argparse import Namespace

import numpy as np
import pytest

from vector_lane import cell, containers, datasets, engines, limits, scoring, store
from vector_lane import __main__ as cli


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])


class FileEngine(engines.Engine):
    """Exact search over vectors kept in one SQLite file: the whole of `Engine` an in-process engine needs for a store copy."""

    def read_index_metric(self):
        return self.cfg.metric

    arm = "fake_file"
    metrics = frozenset({"l2"})
    breadth_kind = "ef"
    COPY_KIND = "file"
    COPY_NOTE = "the database file"
    loads = 0

    def open(self, existing=False):
        self.version = "fake-file 1"
        self.path = self.cfg.path or os.path.join(self.cfg.workdir, f"fake-{self.cfg.run_id}.db")
        os.makedirs(os.path.dirname(os.path.abspath(self.path)) or ".", exist_ok=True)
        self.cx = sqlite3.connect(self.path)
        if existing:
            self.base = np.stack(
                [np.frombuffer(b, dtype="<f4") for (b,) in self.cx.execute("SELECT v FROM t ORDER BY id")]
            )

    def load(self, base):
        FileEngine.loads += 1
        self.cx.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v BLOB)")
        self.cx.executemany(
            "INSERT INTO t VALUES (?, ?)", [(i, np.asarray(r, dtype="<f4").tobytes()) for i, r in enumerate(base)]
        )
        self.cx.commit()
        self.base = np.asarray(base)
        self.ingest_s = 0.25

    def build_index(self):
        self.index_s = 0.5

    def row_count(self):
        return int(self.cx.execute("SELECT count(*) FROM t").fetchone()[0])

    def set_breadth(self, value):
        self.b = value

    def search(self, q, k):
        order = np.argsort(scoring.exact_scores_matrix("l2sq", self.base, q), kind="stable")
        if self.b < 40:
            order = order[3:]
        return list(order[:k])

    def close(self):
        self.cx.close()


class NoCopyEngine(FileEngine):
    arm = "fake_served"
    COPY_KIND = None
    COPY_NOTE = "served: no copy of the built state"


@pytest.fixture
def toy(tmp_path, monkeypatch):
    rng = np.random.default_rng(7)
    base, q = rng.normal(size=(300, 8)).astype("f4"), rng.normal(size=(20, 8)).astype("f4")
    for name, rows, hdr in (("b.bin", base, 99_999_999), ("q.bin", q, None)):
        with open(tmp_path / name, "wb") as f:
            f.write(struct.pack("<II", hdr or len(rows), 8))
            f.write(rows.tobytes())
    spec = dataclasses.replace(
        datasets.SPECS["caselaw1536"], id="toy5", engine_metric="l2", dim=8, queries="q.bin", n_base=300, n_queries=20
    )
    monkeypatch.setitem(datasets.SPECS, "toy5", spec)
    monkeypatch.setitem(engines.ENGINES, "fake_file", FileEngine)
    monkeypatch.setitem(engines.ENGINES, "fake_served", NoCopyEngine)
    monkeypatch.setattr(cell, "ENGINES", engines.ENGINES)
    FileEngine.loads = 0
    return tmp_path, str(tmp_path / "b.bin")


def args(toy, **kw):
    tmp, b = toy
    a = dict(data_root=str(tmp), workdir=str(tmp / "w"), cpus=None, smoke_base=b, n_base=300, n_queries=20)
    a.update(kw)
    return a


def build(toy, arm="fake_file", **kw):
    a = args(toy, **kw)
    return cell.build_cell(
        arm,
        "toy5",
        str(toy[0] / "stores"),
        a["data_root"],
        a["workdir"],
        None,
        smoke_base=a["smoke_base"],
        n_base=300,
        n_queries=20,
    )


def measure(toy, rep=1, **kw):
    tmp = toy[0]
    a = args(toy, oppoints_path=str(tmp / "op.json"), calibrate=(rep == 1), **kw)
    return cell.run_cell("fake_file", "toy5", rep, "solo", **a)


def test_a_measure_run_on_a_copy_gives_the_answers_of_a_monolithic_run(toy):
    mono = measure(toy)
    assert mono["store_phase"] == "single" and FileEngine.loads == 1
    meta = build(toy)
    assert FileEngine.loads == 2
    row = measure(toy, store_root=str(toy[0] / "stores"))
    assert FileEngine.loads == 2, "a measure run loads nothing"
    assert row["store_phase"] == "measure" and row["outcome"] == mono["outcome"] == "reached"
    assert row["answers_sha256"] == mono["answers_sha256"] and row["recall10"] == mono["recall10"] == 1.0
    assert row["operating_breadth"] == mono["operating_breadth"] == 40
    assert row["n"] == mono["n"] == meta["n"] == 300 and row["error"] is None


def test_surreal_build_checks_follow_the_copy(toy, monkeypatch):
    class CheckedStore(FileEngine):
        def build_index(self):
            super().build_index()
            self.extra["surrealdb_settle_index_checks"] = 2

    monkeypatch.setitem(engines.ENGINES, "surrealdb", CheckedStore)
    meta = build(toy, arm="surrealdb")
    assert meta["surrealdb_settle_index_checks"] == 2
    row = cell.run_cell("surrealdb", "toy5", 1, "solo", store_root=str(toy[0] / "stores"), **args(toy))
    assert row["surrealdb_settle_index_checks"] == 2
    root = store.store_dir(str(toy[0] / "stores"), "surrealdb", "toy5")
    del meta["surrealdb_settle_index_checks"]
    store.write_meta(root, meta)
    with pytest.raises(store.StoreError, match="readiness"):
        store.read_meta(root, arm="surrealdb")
    schedule = toy[0] / "schedule.json"
    schedule.write_text(json.dumps({"cells": ["sqlite_vec1/toy5", "surrealdb/toy5"]}))
    command = Namespace(one=False, schedule=str(schedule), arcadedb="", store_root=str(toy[0] / "stores"))
    with pytest.raises(SystemExit, match="readiness"):
        cli.cmd_build(command)


def test_the_row_records_the_build_apart_from_the_measured_time(toy):
    meta = build(toy)
    row = measure(toy, store_root=str(toy[0] / "stores"))
    assert (row["store_build"]["ingest_s"], row["store_build"]["index_s"]) == (0.25, 0.5)
    assert row["store_build"]["build_s"] == meta["build_s"] > 0
    assert not {"ingest_s", "index_s", "build_s", "load_mem_owned_mib", "load_stages"} & set(
        row
    )  # no figure it did not measure
    assert (
        row["store_sha256"] == meta["store_sha256"]
        and row["store_logical_sha256"] == meta["logical_sha256"]
        and row["store_copy_kind"] == "file"
    )
    assert row["store_copy_s"] >= 0 and row["p50_ms"] > 0 and row["store_built_at"] == meta["built_at"]
    assert row["store_engine_version"] == "fake-file 1"


def test_store_json_names_what_was_built_and_both_hashes(toy):
    meta = build(toy)
    rec = json.load(open(os.path.join(toy[0], "stores", "fake_file", "toy5", store.META)))
    assert rec == json.loads(json.dumps(meta)) and rec["format"] == store.STORE_FORMAT
    assert (
        rec["arm"] == "fake_file"
        and rec["dataset"] == "toy5"
        and rec["metric"] == "l2"
        and rec["dim"] == 8
        and rec["copy_kind"] == "file"
    )
    assert len(rec["logical_sha256"]) == len(rec["store_sha256"]) == 64 and rec["logical_sha256"] != rec["store_sha256"]
    base = np.fromfile(toy[1], dtype="<f4", offset=8).reshape(-1, 8)
    assert rec["logical_sha256"] == store.logical_sha256(base, "l2")
    assert (
        store.logical_sha256(base[:-1], "l2") != rec["logical_sha256"]
        and store.logical_sha256(base, "ip") != rec["logical_sha256"]
    )


def test_the_measure_run_works_on_its_own_copy_and_leaves_the_store_as_built(toy):
    meta = build(toy)
    root = toy[0] / "stores"
    measure(toy, store_root=str(root))
    measure(toy, rep=2, store_root=str(root))
    assert store.tree_sha256(str(root / "fake_file" / "toy5" / store.DB)) == meta["store_sha256"]
    assert not [d for d in os.listdir(toy[0] / "w") if d.startswith("measure-")], (
        "the copy of a run is removed with the run"
    )


def test_a_store_changed_after_the_build_is_an_error_row_not_a_measurement(toy):
    build(toy)
    root = toy[0] / "stores"
    db = root / "fake_file" / "toy5" / store.DB
    with open(db, "r+b") as f:
        f.seek(-1, os.SEEK_END)
        f.write(b"\xff")
    row = measure(toy, store_root=str(root))
    assert row["outcome"] == "error" and "stored bytes changed since the build" in row["error"] and "p50_ms" not in row


def test_a_store_built_from_other_data_is_refused(toy):
    build(toy)
    tmp, b = toy
    rng = np.random.default_rng(99)
    other = rng.normal(size=(300, 8)).astype("f4")
    with open(b, "wb") as f:
        f.write(struct.pack("<II", 300, 8))
        f.write(other.tobytes())
    row = measure(toy, store_root=str(tmp / "stores"))
    assert row["outcome"] == "error" and "logical state differs from the data in hand" in row["error"]


def test_a_missing_store_is_an_error_row_that_names_the_build_phase_and_never_a_silent_build(toy):
    row = measure(toy, store_root=str(toy[0] / "stores"))
    assert row["outcome"] == "error" and "run the build phase" in row["error"] and FileEngine.loads == 0


def test_a_store_is_not_rebuilt_in_place_and_a_half_built_one_is_replaced(toy):
    build(toy)
    with pytest.raises(FileExistsError, match="not rebuilt in place"):
        build(toy)
    sdir = toy[0] / "stores" / "fake_file" / "toy5"
    os.remove(sdir / store.META)  # a build that stopped before its record
    assert build(toy)["n"] == 300


@pytest.mark.parametrize("payload", ["null", "[]", "{"])
def test_damaged_metadata_does_not_authorize_rebuilding(tmp_path, payload):
    (tmp_path / store.META).write_text(payload)
    with pytest.raises(store.StoreError, match="fresh --store-root"):
        store.read_meta(tmp_path, arm="humemdb")
    assert (tmp_path / store.META).read_text() == payload


@pytest.mark.parametrize("version", ["matching", "different", "missing"])
def test_humemdb_store_version_checked_before_skipping_build_or_measuring(toy, monkeypatch, version):
    tmp = toy[0]
    root = tmp / "stores"
    sdir = root / "humemdb" / "toy5"
    schedule = tmp / "schedule.json"
    schedule.write_text(json.dumps({"cells": ["humemdb/toy5"]}))
    command = Namespace(one=False, schedule=str(schedule), arcadedb="", store_root=str(root))
    monkeypatch.setitem(engines.ENGINES, "humemdb", FileEngine)
    meta = build(toy, arm="humemdb")
    pin = cli.humemdb_pin.VERSION
    if version == "missing":
        del meta["engine_version"]
    else:
        recorded = pin if version == "matching" else pin + "0"
        meta["engine_version"] = f"humemdb {recorded} (bundled SQLite, its own vector index)"
    store.write_meta(sdir, meta)
    kwargs = args(toy, oppoints_path=str(tmp / "op.json"), calibrate=True, store_root=str(root))
    if version == "matching":
        assert cli.cmd_build(command) == 0
        row = cell.run_cell("humemdb", "toy5", 1, "solo", **kwargs)
        assert row["outcome"] == "reached" and row["store_engine_version"] == meta["engine_version"]
    else:
        schedule.write_text(json.dumps({"cells": ["sqlite_vec1/toy5", "humemdb/toy5"]}))
        with pytest.raises(SystemExit, match="fresh --store-root"):
            cli.cmd_build(command)
        with pytest.raises(store.StoreError, match="fresh --store-root"):
            build(toy, arm="humemdb")
        row = cell.run_cell("humemdb", "toy5", 1, "solo", **kwargs)
        assert row["outcome"] == "error" and "fresh --store-root" in row["error"] and pin in row["error"]
        assert "store_copy_s" not in row and "p50_ms" not in row
    assert FileEngine.loads == 1
    assert json.loads((sdir / store.META).read_text()) == meta
    assert store.tree_sha256(sdir / store.DB) == meta["store_sha256"]


def test_an_engine_with_no_copy_stays_one_claim_and_says_why(toy):
    rec = build(toy, arm="fake_served")
    assert rec == {"arm": "fake_served", "dataset": "toy5", "skipped": "served: no copy of the built state"}
    assert not os.path.exists(toy[0] / "stores" / "fake_served")
    a = args(toy, oppoints_path=str(toy[0] / "op.json"), calibrate=True, store_root=str(toy[0] / "stores"))
    row = cell.run_cell("fake_served", "toy5", 1, "solo", **a)
    assert row["outcome"] == "error" and "one claim: served: no copy" in row["error"]


def test_only_a_test_with_a_client_count_gets_the_store():
    ns = type("A", (), {"store_root": "/s"})()
    for arm in engines.SCHEDULED:  # served arms too
        assert cli.store_args(ns, arm, 1) == cli.store_args(ns, arm, 4) == ["--store-root", "/s"], arm
        assert cli.store_args(ns, arm, None) == [], arm  # it builds in each run
    assert cli.store_args(ns, "tiervec", 4) == []  # no copy
    assert cli.store_args(type("A", (), {"store_root": None})(), "sqlite_vec1", 4) == []


def test_the_state_a_copy_does_not_hold_goes_through_the_record():
    cfg = engines.Config(8, "cosine", 2)
    arango = engines.ArangoDB(cfg)
    arango.restore_state({"n": 100, "nlists": 40})
    assert (arango.fn, arango.order, arango.nlists) == ("APPROX_NEAR_COSINE", "DESC", 40)
    built = engines.Qdrant(cfg)
    built.settled_state = (100, 100, 2)
    fresh = engines.Qdrant(cfg)
    fresh.restore_state(json.loads(json.dumps(built.built_state())))
    assert fresh.settled_state == (100, 100, 2)


def test_a_served_arm_runs_its_server_on_the_store_directory(tmp_path):
    engine = engines.PgVector(engines.Config(8, "cosine", 2, path=str(tmp_path / "db")))
    assert engine.data_dir() == str(tmp_path / "db")


def test_a_build_over_its_limit_is_not_built_again_by_any_client_count(toy, monkeypatch):
    schedule = toy[0] / "schedule.json"
    cells = ["fake_file/toy5", "fake_file/toy5.1clients", "fake_file/toy5.2clients", "fake_file/toy5.4clients"]
    schedule.write_text(json.dumps({"cells": cells}))
    work = str(toy[0] / "work")
    record = limits.core.load_over_cap_path(work, "fake_file.toy5")
    os.makedirs(work, exist_ok=True)
    limits.core.write_json_atomic(record, {"name": "fake_file.toy5", "outcome": "over cap", "cap_s": 1, "error": "x"})
    built = []
    monkeypatch.setattr(limits, "build_supervised", lambda *a: built.append(a[1]) or 0)
    command = Namespace(
        one=False, schedule=str(schedule), arcadedb="", store_root=str(toy[0] / "stores"),
        workdir=work, data_root=str(toy[0]), mem_gib=4, heap=None, cpus=None,
    )  # fmt: skip
    assert cli.cmd_build(command) == 0 and not built


def test_every_scheduled_engine_declares_its_copy_or_why_it_has_none():
    for arm in engines.SCHEDULED:
        cls = engines.ENGINES[arm]
        assert cls.COPY_KIND in ("file", "directory", None) and cls.COPY_NOTE
    assert {a: engines.ENGINES[a].COPY_KIND for a in engines.SCHEDULED} == {
        "arcadedb_native": "directory",
        "arcadedb_jvm": "directory",
        "sqlite_vec1": "file",
        "pgvector": "directory",
        "qdrant": "directory",
        "arangodb": "directory",
        "arcadedb_server": "directory",
        "arcadedb_server_native": "directory",
        "surrealdb": "directory",
        "surrealdb_server": "directory",
        "humemdb": "file",
        "humemdb_server": "directory",
    }
    assert "data directory" in engines.SurrealDBServer.COPY_NOTE and "SurrealKV" in engines.SurrealDB.COPY_NOTE


def test_build_argv_is_the_cell_command_of_the_arm_with_the_build_verb():
    argv = cli.build_argv("sqlite_vec1", "caselaw1536", ["--one"])
    assert (
        argv[argv.index("-m") + 1] == "vector_lane"
        and argv[argv.index("-m") + 2] == "build"
        and "apsw==3.55.0.0" in argv
        and argv[-1] == "--one"
    )


@pytest.mark.parametrize("arm,module", (("sqlite_vec1", "apsw"),))
def test_real_sqlite_vec_builds_once_and_measures_on_a_copy(tmp_path, arm, module):
    """The same checks on the real engine, when `apsw` is installed (`uv run --with apsw==3.55.0.0 --with pytest --with numpy`; `vec1` is built from the pinned archives: needs network and a C compiler)."""
    pytest.importorskip(module)
    rng = np.random.default_rng(11)
    base, q = rng.normal(size=(400, 16)).astype("f4"), rng.normal(size=(25, 16)).astype("f4")
    for name, rows in (("b.bin", base), ("q.bin", q)):
        with open(tmp_path / name, "wb") as f:
            f.write(struct.pack("<II", len(rows), 16))
            f.write(rows.tobytes())
    spec = dataclasses.replace(
        datasets.SPECS["caselaw1536"], id="toy6", engine_metric="l2", dim=16, queries="q.bin", n_base=400, n_queries=25
    )
    datasets.SPECS["toy6"] = spec
    try:
        kw = dict(
            data_root=str(tmp_path),
            workdir=str(tmp_path / "w"),
            cpus=None,
            smoke_base=str(tmp_path / "b.bin"),
            n_base=400,
            n_queries=25,
        )
        try:
            mono = cell.run_cell(arm, "toy6", 1, "solo", calibrate=True, oppoints_path=str(tmp_path / "op.json"), **kw)
        except AttributeError:
            pytest.skip("this Python's sqlite3 has no load-extension support")
        assert mono["outcome"] == "reached", mono
        meta = cell.build_cell(
            arm,
            "toy6",
            str(tmp_path / "stores"),
            kw["data_root"],
            kw["workdir"],
            None,
            smoke_base=kw["smoke_base"],
            n_base=400,
            n_queries=25,
        )
        row = cell.run_cell(
            arm,
            "toy6",
            1,
            "solo",
            calibrate=True,
            oppoints_path=str(tmp_path / "op2.json"),
            store_root=str(tmp_path / "stores"),
            **kw,
        )
        assert (
            row["store_phase"] == "measure"
            and row["answers_sha256"] == mono["answers_sha256"]
            and row["recall10"] == mono["recall10"]
        )
        assert row["store_sha256"] == meta["store_sha256"] and row["store_build"]["index_s"] == meta["index_s"]
        assert meta["index_s"] > 0.0  # vec1 rebuilds into the flat index
    finally:
        datasets.SPECS.pop("toy6", None)
