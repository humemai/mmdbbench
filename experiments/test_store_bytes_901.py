"""One disk figure in every lane (humemai/mmdbbench#901): `store_bytes` of a `load.json` comes from one writer (`table_core.write_load`) and one helper (`memory_peak.store_disk_bytes`), for every
engine of every lane's registry."""

import argparse
import ast
import importlib
import inspect
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LANES = {
    "document": ("document_lanes", "document_cli"),
    "key_value": ("key_value_lane", "key_value_cli"),
    "table": ("table_lanes", "table_cli"),
    "text_search": ("text_search_lane", "text_search_cli"),
    "time_series": ("time_series_lane", "time_series_cli"),
    "cross_model": ("cross_model_lane", "cross_model_cli"),
    "graph": ("graph_lanes", "graph_cli"),
}
for _d in (".", *(d for d, _ in LANES.values())):
    sys.path.append(os.path.join(HERE, _d))

import memory_peak as mp  # noqa: E402
import table_core as core  # noqa: E402

CLIS = {lane: importlib.import_module(cli) for lane, (_, cli) in LANES.items()}
REGISTRY = {"table": importlib.import_module("table_engines").ENGINES}
REGISTRY.update({lane: cli.ENGINES for lane, cli in CLIS.items() if lane != "table"})
ENGINES = [(lane, name) for lane, engines in REGISTRY.items() for name in sorted(engines)]


def writes_of(module, key):
    """The places of a module that put `key` into a record: a dict key, a `record[key] = ...`, or `key=` in a call."""
    found = []
    for node in ast.walk(ast.parse(inspect.getsource(module))):
        if isinstance(node, ast.Dict):
            found += [k.lineno for k in node.keys if isinstance(k, ast.Constant) and k.value == key]
        elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            found += [node.lineno] if isinstance(node.slice, ast.Constant) and node.slice.value == key else []
        elif isinstance(node, ast.keyword) and node.arg == key:
            found.append(node.value.lineno)
    return found


@pytest.mark.parametrize("lane,name", ENGINES)
def test_no_engine_sets_store_bytes_itself(lane, name):
    for cls in REGISTRY[lane][name].__mro__:
        module = sys.modules[cls.__module__]
        if (getattr(module, "__file__", "") or "").startswith(HERE) and module is not core:
            assert writes_of(module, "store_bytes") == [], (
                f"{module.__name__} sets store_bytes: only table_core.write_load does (#901)"
            )


class FakeEngine:
    """Stands for the engine of a lane's load: leaves a database file and its WAL in the store, and reports a length of its own."""

    def load(self, data_dir, store, **kw):
        os.makedirs(store, exist_ok=True)
        for name in ("db", "db-wal"):
            with open(os.path.join(store, name), "wb") as f:
                f.write(os.urandom(64 * 1024))
        return {
            "build_s": 1.0,
            "load_s": 1.0,
            "index_build_s": 0.0,
            "rows": {},
            "ingest_path": "x",
            "digest": "d",
            "digest_rows": 0,
            "store_apparent_bytes": 7,
        }

    def has_vectors(self):
        return False


@pytest.mark.parametrize("lane", sorted(LANES))
def test_every_lane_load_writes_store_bytes_through_the_one_writer(lane, tmp_path, monkeypatch):
    cli = CLIS[lane]
    name = sorted(REGISTRY[lane])[0]
    inputs = {
        "tables": {},
        "profile": "small",
        "inputs_sha256": "x",
        "load_digest": {"digest": "d", "rows": 0},
        "datasets": {"nq": {"digest": {"digest": "d", "rows": 0}}},
    }
    monkeypatch.setattr(cli, "make_engine", lambda *a, **k: FakeEngine())
    monkeypatch.setattr(cli.core, "track_resources", lambda eng: None)
    monkeypatch.setattr(cli.core, "sha256_file", lambda path: "x")
    for attr, value in (
        ("check", lambda a: (None, [])),
        ("read_json", lambda path: inputs),
        ("manifest_for", lambda a: ({}, None)),
        ("scale_tag", lambda m: "small"),
        ("ds_ctx", lambda *a: {}),
    ):
        if hasattr(cli, attr):
            monkeypatch.setattr(cli, attr, value)
    if lane == "table":
        monkeypatch.setattr(cli.core, "verify_inputs", lambda root, m: [])
    if lane in ("key_value", "text_search"):
        monkeypatch.setattr(cli, "ENGINES", {name: argparse.Namespace(unavailable_reason=lambda: None)})
    calls = []
    real = mp.store_disk_bytes
    monkeypatch.setattr(mp, "store_disk_bytes", lambda *a, **k: calls.append(a) or real(*a, **k))
    a = argparse.Namespace(
        backend=name,
        work=str(tmp_path),
        data_root=str(tmp_path),
        profile="small",
        manifest=None,
        dataset="nq",
        config="aligned",
        vectors=False,
    )
    assert cli._load_body(a) == 0
    (record,) = tmp_path.glob("store/**/load.json")
    info = json.loads(record.read_text())
    assert len(calls) == 1
    assert info["store_bytes"] == sum(os.stat(record.parent / n).st_blocks * 512 for n in ("db", "db-wal"))
    assert info["store_apparent_bytes"] == 7


def test_disk_bytes_counts_blocks_and_each_inode_once(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(os.urandom(64 * 1024))
    one = mp.disk_bytes(str(tmp_path), count_root=False)
    assert one == os.stat(db).st_blocks * 512
    os.link(db, tmp_path / "again")  # a hard link adds nothing
    with open(tmp_path / "sparse", "wb") as f:
        f.truncate(1 << 30)  # a length with no blocks
    assert (
        mp.disk_bytes(str(tmp_path), count_root=False) == one + os.stat(tmp_path / "sparse").st_blocks * 512 < 1 << 20
    )
    (tmp_path / "db-wal").write_bytes(os.urandom(8192))  # beside the main file: counted
    total = mp.disk_bytes(str(tmp_path))
    du = int(
        subprocess.run(
            ["du", "-s", "--block-size=1", str(tmp_path)], capture_output=True, text=True, check=True
        ).stdout.split()[0]
    )
    assert total == du >= one + 8192
    assert mp.disk_bytes(str(tmp_path / "none")) is None


def test_harness_files_are_left_out_and_nothing_is_never_zero(tmp_path):
    assert mp.store_disk_bytes(str(tmp_path)) == mp.NOT_RECORDED
    (tmp_path / "load.json").write_text("{}" * 9000)
    (tmp_path / "csv").mkdir()
    (tmp_path / "csv" / "payload").write_bytes(os.urandom(8192))
    assert mp.store_disk_bytes(str(tmp_path)) == mp.NOT_RECORDED


def test_volumes_are_found_and_added_and_a_missing_one_is_not_recorded(tmp_path):
    (tmp_path / "store.json").write_text(json.dumps({"volume": "data", "state_volume": "state", "image": "i"}))
    (tmp_path / "volume.txt").write_text("data")
    assert mp.store_volumes(str(tmp_path), {"volume": ["data", "other"]}) == ["data", "other", "state"]

    def docker(argv, **kw):
        if argv[1] == "volume":
            return subprocess.CompletedProcess(argv, 1 if argv[3] == "gone" else 0, "", "")
        return subprocess.CompletedProcess(argv, 0, "8\t/v\n", "")

    assert mp.store_disk_bytes(str(tmp_path), ["data", "state"], ("i",), run=docker) == 2 * 8 * 1024
    assert mp.store_disk_bytes(str(tmp_path), ["data", "gone"], ("i",), run=docker) == mp.NOT_RECORDED


def test_without_a_docker_program_a_volume_is_not_recorded(tmp_path):
    def run(*a, **k):
        raise FileNotFoundError("docker")

    (tmp_path / "data").write_bytes(b"x" * 5000)
    assert mp.store_disk_bytes(str(tmp_path), ["v"], ["img"], run) == mp.NOT_RECORDED
