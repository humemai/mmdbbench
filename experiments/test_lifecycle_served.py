"""The served-engine path of the lifecycle lane (humemai/mmdbbench#336): the harness starts the container of a served engine, kills it with
`docker kill --signal KILL`, starts the same container again and checks recovery against the oracle (design 3.11).

Offline: a fake `docker` first on the PATH records every call and keeps a running flag per container, and the served test double holds SQLite in the worker on the data
directory the container would have mounted. The real engine (PostgreSQL) runs in the adapter smoke job of CI, on the pinned image.
"""

import json
import os
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LL = os.path.join(HERE, "lifecycle_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (LL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import lifecycle_cells as lc  # noqa: E402
import lifecycle_data as data  # noqa: E402
import lifecycle_engines as le  # noqa: E402
import lifecycle_kill as kill  # noqa: E402
import lifecycle_served as served  # noqa: E402
import table_engines as tl  # noqa: E402

sys.path.insert(0, HERE)
import adapter_ci as ci  # noqa: E402

FAKE = """#!{python}
import json, os, sys
d = os.environ["FAKE_DOCKER_DIR"]
a = sys.argv[1:]
with open(os.path.join(d, "calls.jsonl"), "a") as fh:
    fh.write(json.dumps(a) + "\\n")
def state(n): return os.path.join(d, n + ".state")
def put(n, v): open(state(n), "w").write(v)
def get(n): return open(state(n)).read() if os.path.exists(state(n)) else None
if os.environ.get("FAKE_DOCKER_FAIL") == a[0]:
    sys.stderr.write("Error response from daemon: injected failure\\n"); sys.exit(1)
if a[0] == "run":
    put(a[a.index("--name") + 1], "running"); print("deadbeef")
elif a[0] == "start":
    if get(a[1]) is None: sys.stderr.write("no such container\\n"); sys.exit(1)
    put(a[1], "running")
elif a[0] == "kill":
    put(a[-1], "exited")
elif a[0] == "stop":
    put(a[-1], "exited")
elif a[0] == "rm":
    if get(a[-1]) is not None: os.remove(state(a[-1]))
elif a[0] == "inspect":
    v = get(a[-1])
    if v is None: sys.stderr.write("no such container\\n"); sys.exit(1)
    print("true" if v == "running" else "false")
"""


@pytest.fixture
def fake_docker(tmp_path, monkeypatch):
    d = tmp_path / "fake"
    d.mkdir()
    exe = d / "docker"
    exe.write_text(FAKE.format(python=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("FAKE_DOCKER_DIR", str(d))
    monkeypatch.setenv("PATH", str(d) + os.pathsep + os.environ["PATH"])
    monkeypatch.delenv("FAKE_DOCKER_FAIL", raising=False)

    def calls():
        p = d / "calls.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    calls.dir = d
    return calls


def points(s, kinds_at):
    out = []
    for kind, nth, frac in kinds_at:
        ops = [o["n"] for o in s.ops if o["k"] == kind]
        out.append(kill.KillPoint(data.WINDOW_OF[kind], ops[nth], frac))
    return sorted(out, key=lambda k: k.op_no)


def life(tmp_path, pts, s, klass="strict"):
    return kill.run_life(
        s, "double-served", klass, str(tmp_path / "life"), pts, dim=8, delay_floor_s=0.02, cpus="0-1", mem_gb=2
    )


# ---------------------------------------------------------------- the kill and restart path


def test_a_served_engine_is_killed_with_docker_kill_signal_kill_and_started_again(tmp_path, fake_docker):
    s = data.generate(data.kill_life(data.params_of("smoke")))
    pts, _ = kill.plan_kills(s, 5)
    r = life(tmp_path, pts, s)
    ks = r["kills"]
    assert (
        r["completed"]
        and len(ks) == 5
        and r["final"]["state_equal"]
        and all(k["failures"] == [] and k["invariants"]["INV2"]["lost_writes"] == 0 for k in ks)
    )
    calls = fake_docker()
    run = [c for c in calls if c[0] == "run"]
    assert len(run) == 1
    name = run[0][run[0].index("--name") + 1]
    assert name.startswith("mmdb-life-double-served-")
    # every kill is exactly `docker kill --signal KILL <name>`, followed by `docker start <name>` of the same container: nothing else signals or restarts it
    assert [c for c in calls if c[0] in ("kill", "stop", "restart", "pause")] == [
        ["kill", "--signal", "KILL", name]
    ] * 5
    verbs = [c[0] for c in calls if c[0] in ("run", "kill", "start")]
    assert verbs == ["run"] + ["kill", "start"] * 5
    assert all(c[-1] == name for c in calls if c[0] in ("kill", "start", "rm")) and calls[-1][:3] == ["rm", "-f", "-v"]
    assert not (fake_docker.dir / (name + ".state")).exists(), "the container is removed at the end of the life"
    assert all(k["recovery_s"] is not None and k["reopen_s"] is not None for k in ks)


def test_the_run_command_carries_the_mount_the_port_the_caps_and_the_labels(tmp_path, fake_docker):
    s = data.generate(data.kill_life(data.params_of("smoke")))
    life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    run = [c for c in fake_docker() if c[0] == "run"][0]
    store = str(tmp_path / "life" / "store")
    assert (
        run[run.index("-v") + 1] == f"{store}:/data"
    )  # a bind mount of the lane's own directory, never a named volume
    port = run[run.index("-p") + 1]
    assert port.startswith("127.0.0.1:") and port.endswith(":5555")
    assert run[run.index("--cpuset-cpus") + 1] == "0-1" and run[run.index("--memory") + 1] == "2g"
    assert served.LABEL in run and any(x.startswith(served.RUN_LABEL_KEY + "=") for x in run)
    assert run[-2:] == ["fake/served-double:1", "serve"] and "DOUBLE=1" in run


def test_the_worker_that_holds_the_client_gets_the_endpoint_and_a_dead_client_is_ended(
    tmp_path, fake_docker, monkeypatch
):
    seen, killed = [], []
    orig_init, orig_kill = kill.WorkerProc.__init__, kill.WorkerProc.kill9

    def init(self, *a, **kw):
        seen.append((kw.get("env") or {}).get(served.ENDPOINT_ENV))
        return orig_init(self, *a, **kw)

    def rec(self):
        killed.append(self.pid)
        return orig_kill(self)

    monkeypatch.setattr(kill.WorkerProc, "__init__", init)
    monkeypatch.setattr(kill.WorkerProc, "kill9", rec)
    s = data.generate(data.kill_life(data.params_of("smoke")))
    life(tmp_path, points(s, [("insert", 2, 0.5), ("delete", 4, 0.5)]), s)
    assert (
        len(seen) == 3 and len(set(seen)) == 1 and seen[0].startswith("127.0.0.1:")
    )  # the same published port for the first start and each restart
    assert len(killed) >= 2 and all(
        not os.path.exists(f"/proc/{p_}") or open(f"/proc/{p_}/stat").read().split()[2] == "Z" for p_ in killed
    )


def test_a_failed_docker_kill_is_an_error_and_the_container_is_still_removed(tmp_path, fake_docker, monkeypatch):
    monkeypatch.setenv("FAKE_DOCKER_FAIL", "kill")
    s = data.generate(data.kill_life(data.params_of("smoke")))
    with pytest.raises(served.DockerError, match="injected failure"):
        life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    assert fake_docker()[-1][:3] == ["rm", "-f", "-v"]


def test_a_first_open_that_fails_still_removes_the_container(tmp_path, fake_docker, monkeypatch):
    s = data.generate(data.kill_life(data.params_of("smoke")))
    real = kill.WorkerProc.call
    monkeypatch.setattr(
        kill.WorkerProc,
        "call",
        lambda self, msg, timeout=kill.OP_TIMEOUT_S: (
            {"ok": False, "error": "boom"} if msg["cmd"] == "open" else real(self, msg, timeout)
        ),
    )
    r = life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    assert not r["completed"] and r["error"] == "boom"
    calls = fake_docker()
    run = [c for c in calls if c[0] == "run"][0]
    name = run[run.index("--name") + 1]
    assert calls[-1] == ["rm", "-f", "-v", name] and not (fake_docker.dir / (name + ".state")).exists()


def test_a_failed_docker_run_still_removes_the_container(tmp_path, fake_docker, monkeypatch):
    s = data.generate(data.kill_life(data.params_of("smoke")))
    monkeypatch.setenv("FAKE_DOCKER_FAIL", "run")
    with pytest.raises(served.DockerError, match="injected failure"):
        life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    assert fake_docker()[-1][:3] == ["rm", "-f", "-v"]


def test_an_engine_that_does_not_open_after_a_kill_fails_inv1_instead_of_crashing_the_harness(
    tmp_path, fake_docker, monkeypatch
):
    s = data.generate(data.kill_life(data.params_of("smoke")))
    real = kill.WorkerProc.call
    state = {"opens": 0}

    def call(self, msg, timeout=kill.OP_TIMEOUT_S):
        if msg["cmd"] == "open" and not msg.get("create"):
            state["opens"] += 1
            return {"ok": False, "error": "OperationalError: the database system is in recovery mode"}
        return real(self, msg, timeout)

    monkeypatch.setattr(kill.WorkerProc, "call", call)
    r = life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    assert (
        not r["completed"]
        and r["kills"][0]["invariants"]["INV1"]["status"] == "fail"
        and "recovery mode" in r["kills"][0]["invariants"]["INV1"]["note"]
    )


# ---------------------------------------------------------------- the handle of a clean restart


def test_a_clean_restart_stops_and_starts_the_same_container(tmp_path, fake_docker):
    h = lc.LifeHandle("double-served", cpus="0-1", mem_gb=2, dim=8)
    h.open(None, str(tmp_path / "run"), True)
    assert h.klass == "served" and h.box is not None
    name = h.box.name
    assert h.stop() >= 0
    assert not h.box.running()
    h.spawn(False)
    assert h.box.running()
    h.close()
    verbs = [(c[0], c[-1]) for c in fake_docker() if c[0] != "inspect"]
    assert verbs == [("run", "serve"), ("stop", name), ("start", name), ("rm", name)]
    assert h.box is None


def test_the_restart_row_says_whose_memory_it_is(tmp_path, fake_docker):
    h = lc.LifeHandle("double-served", cpus="0-1", mem_gb=2, dim=8)
    h.open(None, str(tmp_path / "run"), True)
    try:
        out = lc.measure_restart(h, [], lc.Cfg(idle_s=0.0, drop_cache=False))
    finally:
        h.close()
    assert "client process" in out["mem_of"] and out["warm"]["answer_equal"] and out["cold"]["answer_equal"]


# ---------------------------------------------------------------- the PostgreSQL class


def test_postgresql_is_a_served_class_at_the_pinned_image():
    cls = le.ENGINES["postgresql"]
    assert cls.served and cls.klass == "served" and "postgresql" not in le.STUBS and cls.IMAGE == le.PG_IMAGE
    assert le.PG_IMAGE == tl.PG_IMAGE and "@sha256:" in le.PG_IMAGE and "latest" not in le.PG_IMAGE
    assert le.classes_of("postgresql") == ("bounded", "strict")


@pytest.mark.parametrize(
    "klass,flags",
    [
        ("bounded", ["synchronous_commit=off", "fsync=on", "wal_writer_delay=200ms"]),
        ("strict", ["synchronous_commit=on", "fsync=on"]),
    ],
)
def test_postgresql_class_is_a_server_flag_and_is_read_back(tmp_path, klass, flags):
    cls = le.ENGINES["postgresql"]
    spec = cls.container(klass, 4)
    args = spec["args"]
    assert args[0] == "postgres" and [args[i + 1] for i, a in enumerate(args) if a == "-c"] == flags
    assert cls.expected_settings(klass) == dict(f.split("=") for f in flags)
    box = served.ServedContainer("postgresql", spec, str(tmp_path / "store"), "0-3", 4)
    run = box.run_args()
    assert run[run.index("--user") + 1] == f"{os.getuid()}:{os.getgid()}" and run[run.index("--memory") + 1] == "4g"
    assert run[run.index("-v") + 1] == f"{tmp_path / 'store'}:/var/lib/postgresql"
    assert le.PG_IMAGE in run and run.index(le.PG_IMAGE) < run.index("postgres")


def test_the_settings_of_the_class_agree_with_the_table_of_design_66():
    assert le.BOUNDED_BY_KEY["postgresql"]["setting"] == "synchronous_commit=off, fsync=on"
    assert le.WINDOWS["postgresql"] == ("time", 600)
    assert "synchronous_commit=on" in le.BY_KEY["postgresql"]["strict"]


# ---------------------------------------------------------------- the Redis class


def test_redis_is_a_served_class_at_the_pin_of_the_other_lanes():
    cls = le.ENGINES["redis"]
    assert cls.served and "redis" not in le.STUBS and cls.IMAGE == le.REDIS_IMAGE == ci.REDIS_IMAGE
    assert le.classes_of("redis") == ("bounded", "strict") and le.WINDOWS["redis"] == ("time", 1000)


@pytest.mark.parametrize("klass,fsync", [("bounded", "everysec"), ("strict", "always")])
def test_redis_class_is_the_append_only_file_flags_and_is_read_back(tmp_path, klass, fsync):
    cls = le.ENGINES["redis"]
    spec = cls.container(klass, 2)
    args = spec["args"]
    assert (
        args[0] == "redis-server"
        and args[args.index("--appendonly") + 1] == "yes"
        and args[args.index("--appendfsync") + 1] == fsync
    )
    assert cls.expected_settings(klass) == {"appendonly": "yes", "appendfsync": fsync}
    assert spec["mount"] == "/data" and "--dir" in args and args[args.index("--dir") + 1] == "/data"


def test_redis_score_orders_dates_as_the_text_does():
    sc = le.RedisLife.score
    assert sc("2001-02-03") == 20010203 and sc("1999-12-31") < sc("2000-01-01")


# ---------------------------------------------------------------- the MongoDB class


def test_mongodb_is_a_served_class_at_the_pin_of_the_document_lanes():
    cls = le.ENGINES["mongodb"]
    assert cls.served and "mongodb" not in le.STUBS and cls.IMAGE == le.MONGO_IMAGE
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_mongodb.py"), encoding="utf-8").read()
    assert le.MONGO_IMAGE.split("@")[-1] in doc and "latest" not in le.MONGO_IMAGE
    assert le.classes_of("mongodb") == ("bounded", "strict") and le.WINDOWS["mongodb"] == ("time", 100)


@pytest.mark.parametrize("klass,j", [("bounded", False), ("strict", True)])
def test_mongodb_class_is_a_write_concern_and_a_journal_interval_that_are_read_back(klass, j):
    cls = le.ENGINES["mongodb"]
    spec = cls.container(klass, 3)
    args = spec["args"]
    assert (
        args[0] == "mongod"
        and args[args.index("--replSet") + 1] == "rs0"
        and args[args.index("--journalCommitInterval") + 1] == "100"
    )
    assert cls.expected_settings(klass) == {"write_concern_w": 1, "write_concern_j": j, "journalCommitInterval": 100}
    assert spec["mount"] == "/data/db" and spec["extra"] == ["--tmpfs", "/data/configdb"]
    assert le.BOUNDED_BY_KEY["mongodb"]["setting"].startswith("write concern {w: 1, j: false}")


# ---------------------------------------------------------------- the Neo4j class


def test_neo4j_is_a_served_class_at_the_pin_of_the_graph_lanes_and_is_flagged_stricter():
    cls = le.ENGINES["neo4j"]
    gl = open(os.path.join(HERE, "graph_lanes", "graph_engine_bolt.py"), encoding="utf-8").read()
    assert (
        cls.served
        and "neo4j" not in le.STUBS
        and cls.IMAGE == le.NEO4J_IMAGE
        and le.NEO4J_IMAGE.split("@")[-1] in gl
        and "latest" not in le.NEO4J_IMAGE
    )
    assert (
        le.BOUNDED_BY_KEY["neo4j"]["flag"] == "stricter than the class"
        and le.classes_of("neo4j") == ("bounded",)
        and le.window_spec("neo4j") == ("none", None)
    )


@pytest.mark.parametrize("klass", ["bounded"])
def test_neo4j_container_sets_no_durability_option_and_reads_the_settings_back(klass):
    cls = le.ENGINES["neo4j"]
    spec = cls.container(klass, 4)
    assert (
        spec["mount"] == "/data"
        and spec["port"] == 7687
        and spec["args"] == []
        and not any("sync" in k.lower() or "tx_log" in k.lower() for k in spec["env"])
    )
    assert cls.expected_settings(klass) == {"settings_read": True} and "tx_log" in cls.SHOW


def test_neo4j_a_form_that_the_server_refuses_is_cannot_express_with_the_engine_text():
    eng = le.ENGINES["neo4j"].__new__(le.ENGINES["neo4j"])
    eng.FORMS, eng.formok = dict(le.ENGINES["neo4j"].FORMS), {}

    def refuse():
        raise RuntimeError("Procedure not found:\n  db.checkpoint")

    eng._probe("checkpoint", refuse, "ok", le.NEO4J_DOCS)
    assert eng.formok["checkpoint"] is False and eng.FORMS["checkpoint"].startswith(
        "cannot express: RuntimeError: Procedure not found: db.checkpoint (https://neo4j.com/docs/operations-manual/2026.10/)"
    )
    eng._no_such("maintain", lambda: [("db.labels",), ("dbms.components",)], ("compact", "defrag"), le.NEO4J_DOCS)
    assert eng.FORMS["maintain"].startswith(
        "cannot express: no procedure name on the pinned server contains compact/defrag"
    )
    eng._no_such("maintain", lambda: [("db.compactStore",)], ("compact",), le.NEO4J_DOCS)
    assert eng.FORMS["maintain"].startswith("candidates found by name")


class _FakeTx:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.log.append("close")

    def run(self, text, **p):
        self.log.append(text.split()[0] + " " + str(sorted(p)))
        return type("R", (), {"consume": lambda s: None})()

    def commit(self):
        self.log.append("commit")


def test_neo4j_one_write_transaction_is_the_record_statement_and_the_two_ledger_moves():
    log = []
    sess = type(
        "S", (), {"__enter__": lambda s: s, "__exit__": lambda s, *a: None, "begin_transaction": lambda s: _FakeTx(log)}
    )()
    eng = le.ENGINES["neo4j"].__new__(le.ENGINES["neo4j"])
    eng.drv = type("D", (), {"session": lambda s: sess})()
    eng.apply({"k": "delete", "id": 7}, None)
    assert log == ["MATCH ['id']", "MATCH []", "commit", "close"]
    text, p = eng._write("insert", {}, [(1, 0, "c", "j", "t", "2001-01-01", None)])
    assert text.startswith("UNWIND $rows") and p == {"rows": [[1, 0, "c", "j", "t", "2001-01-01"]]}


# ---------------------------------------------------------------- the Memgraph class


def test_memgraph_is_a_served_class_at_the_pin_of_the_graph_lanes_with_a_count_window():
    cls = le.ENGINES["memgraph"]
    gl = open(os.path.join(HERE, "graph_lanes", "graph_engine_bolt.py"), encoding="utf-8").read()
    assert (
        cls.served
        and "memgraph" not in le.STUBS
        and cls.IMAGE == le.MEMGRAPH_IMAGE
        and le.MEMGRAPH_IMAGE.split("@")[-1] in gl
        and "latest" not in le.MEMGRAPH_IMAGE
    )
    assert le.classes_of("memgraph") == ("bounded", "strict") and le.WINDOWS["memgraph"] == ("count", 100000)


@pytest.mark.parametrize("klass,n", [("bounded", 100000), ("strict", 1)])
def test_memgraph_class_is_the_wal_flush_count_set_explicitly_and_read_back(klass, n):
    cls = le.ENGINES["memgraph"]
    spec = cls.container(klass, 4)
    assert (
        f"--storage-wal-file-flush-every-n-tx={n}" in spec["args"]
        and "--storage-wal-enabled=true" in spec["args"]
        and "--data-recovery-on-startup=true" in spec["args"]
    )
    assert cls.expected_settings(klass) == {
        "storage_wal_enabled": "true",
        "storage_wal_file_flush_every_n_tx": str(n),
        "data_recovery_on_startup": "true",
    }
    assert spec["mount"] == "/var/lib/memgraph" and spec["port"] == 7687
    assert le.BOUNDED_BY_KEY["memgraph"]["setting"].startswith("WAL on, --storage-wal-file-flush-every-n-tx=100000")


def test_memgraph_indexes_and_the_forms_that_the_server_refuses():
    eng = le.ENGINES["memgraph"].__new__(le.ENGINES["memgraph"])
    assert eng.index_ddl()[0] == "CREATE INDEX ON :Case(id)" and len(eng.index_ddl()) == 4
    eng.FORMS, eng.formok = dict(le.ENGINES["memgraph"].FORMS), {}
    eng._no_such(
        "integrity", lambda: [("mg.procedures",), ("mg.load_all",)], ("integrity", "consistency"), le.MEMGRAPH_DOCS
    )
    assert eng.FORMS["integrity"].startswith(
        "cannot express: no procedure name on the pinned server contains integrity/consistency (https://memgraph.com/docs)"
    )


# ---------------------------------------------------------------- the ArangoDB class


def test_arangodb_is_a_served_class_at_the_pin_of_the_document_lanes():
    cls = le.ENGINES["arangodb"]
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_arangodb.py"), encoding="utf-8").read()
    assert (
        cls.served
        and "arangodb" not in le.STUBS
        and cls.IMAGE == le.ARANGO_IMAGE
        and le.ARANGO_IMAGE.split("@")[-1] in doc
        and "latest" not in le.ARANGO_IMAGE
    )
    assert le.classes_of("arangodb") == ("bounded", "strict") and le.WINDOWS["arangodb"] == ("time", 100)


@pytest.mark.parametrize("klass,sync", [("bounded", False), ("strict", True)])
def test_arangodb_class_is_wait_for_sync_of_the_collections_with_the_default_interval_and_is_read_back(klass, sync):
    cls = le.ENGINES["arangodb"]
    spec = cls.container(klass, 3)
    assert (
        spec["mount"] == "/var/lib/arangodb3"
        and spec["args"][0] == "arangod"
        and "--rocksdb.sync-interval" not in " ".join(spec["args"])
    )
    assert (
        cls.expected_settings(klass) == {"waitForSync": sync, "rocksdb.sync-interval": 100} and cls.SYNC[klass] is sync
    )
    assert le.BOUNDED_BY_KEY["arangodb"]["setting"].startswith(
        "waitForSync=false (collection), rocksdb.sync-interval at its default"
    )


def test_arangodb_one_write_transaction_is_the_statement_and_the_two_ledger_moves():
    calls = []

    class Txn:
        def __init__(self):
            self.aql = type(
                "A",
                (),
                {
                    "execute": lambda s, text, bind_vars=None, batch_size=None: (
                        calls.append((text.split()[0], sorted(bind_vars))) or iter(())
                    )
                },
            )()

        def commit_transaction(self):
            calls.append("commit")

    seen = {}
    eng = le.ENGINES["arangodb"].__new__(le.ENGINES["arangodb"])
    eng.durability, eng.formok = "strict", {}
    eng.db = type("D", (), {"begin_transaction": lambda s, write, sync: seen.update(write=write, sync=sync) or Txn()})()
    eng.apply({"k": "delete", "id": 7}, None)
    assert seen == {"write": ["cases", "ledger"], "sync": True}
    assert calls == [("REMOVE", ["key"]), ("LET", []), ("LET", []), "commit"]


def test_arangodb_a_form_that_the_server_refuses_is_cannot_express_with_the_engine_text():
    eng = le.ENGINES["arangodb"].__new__(le.ENGINES["arangodb"])
    eng.FORMS, eng.formok = dict(le.ENGINES["arangodb"].FORMS), {}

    def refuse():
        raise RuntimeError("HTTP 501 not implemented")

    eng._probe("checkpoint", refuse, "ok")
    assert eng.formok["checkpoint"] is False and eng.FORMS["checkpoint"].startswith(
        "cannot express: RuntimeError: HTTP 501 not implemented (https://docs.arangodb.com/3.12/)"
    )


def test_a_wait_for_a_server_whose_container_has_exited_ends_at_once_with_the_log(monkeypatch):
    cls = le.ENGINES["arangodb"]
    eng = cls.__new__(cls)
    eng.name = "arangodb"
    monkeypatch.setenv(le.ENDPOINT_ENV, "127.0.0.1:9")
    monkeypatch.setattr(
        cls, "server_failed", lambda self: "abc Exited (1) 2 seconds ago; arangod: cannot write the lock file"
    )

    def refuse():
        raise ConnectionError("refused")

    with pytest.raises(RuntimeError, match="container is not running: abc Exited .*cannot write the lock file"):
        eng.wait_connect(refuse)


# ---------------------------------------------------------------- the CrateDB class (no multi-statement transaction, #336 option A)


def test_cratedb_is_a_served_class_at_the_pin_of_the_table_lanes_and_is_no_stub():
    cls = le.ENGINES["cratedb"]
    tbl = open(os.path.join(HERE, "table_lanes", "table_engine_cratedb.py"), encoding="utf-8").read()
    assert (
        cls.served
        and cls.NO_TXN
        and "cratedb" not in le.STUBS
        and cls.IMAGE == le.CRATE_IMAGE
        and le.CRATE_IMAGE.split("@")[-1] in tbl
        and "latest" not in le.CRATE_IMAGE
    )
    assert le.classes_of("cratedb") == ("bounded", "strict") and le.WINDOWS["cratedb"] == ("time", 1000)
    assert not any(c.NO_TXN for k, c in le.ENGINES.items() if k not in ("cratedb", "qdrant", "lancedb", "chroma"))


@pytest.mark.parametrize(
    "klass,want",
    [
        ("bounded", {"translog.durability": "ASYNC", "translog.sync_interval_ms": 1000}),
        ("strict", {"translog.durability": "REQUEST"}),
    ],
)
def test_cratedb_class_is_the_translog_of_the_two_tables_and_is_read_back(klass, want):
    cls = le.ENGINES["cratedb"]
    spec = cls.container(klass, 4)
    assert (
        cls.expected_settings(klass) == want
        and spec["mount"] == "/data"
        and spec["port"] == 4200
        and spec["env"]["CRATE_HEAP_SIZE"] == "1g"
    )
    assert le.BOUNDED_BY_KEY["cratedb"]["setting"] == "translog.durability='ASYNC', translog.sync_interval='1s'"


def test_cratedb_one_write_operation_is_two_statements_with_no_transaction_around_them():
    calls = []
    eng = le.ENGINES["cratedb"].__new__(le.ENGINES["cratedb"])
    eng.formok = {}
    eng.cur = type(
        "C",
        (),
        {
            "execute": lambda s, text, args=None: calls.append(text.split()[0]),
            "description": None,
            "executemany": lambda s, text, rows: calls.append(text.split()[0]) or [{"rowcount": 1}] * len(rows),
        },
    )()
    for op, payload in (
        ({"k": "delete", "id": 7}, None),
        ({"k": "expire", "cutoff": "2000-01-01"}, None),
        ({"k": "insert"}, [(1, 0, "a", "b", "c", "d", None)]),
    ):
        calls.clear()
        eng.apply(op, payload)
        assert (
            calls in (["DELETE", "UPDATE"], ["REFRESH", "DELETE", "UPDATE"], ["INSERT", "UPDATE"])
            and "BEGIN" not in calls
            and "COMMIT" not in calls
        )


def test_cratedb_a_rejected_row_of_an_insert_is_an_error_not_a_silent_loss():
    eng = le.ENGINES["cratedb"].__new__(le.ENGINES["cratedb"])
    eng.formok = {}
    eng.cur = type(
        "C",
        (),
        {
            "execute": lambda s, *a: None,
            "description": None,
            "executemany": lambda s, text, rows: [{"rowcount": 1}, {"rowcount": -2}],
        },
    )()
    with pytest.raises(RuntimeError, match="1 of 2 rows of the insert were rejected"):
        eng.apply({"k": "insert"}, [(1, 0, "a", "b", "c", "d", None), (2, 0, "a", "b", "c", "d", None)])


def test_cratedb_wait_green_waits_for_both_tables_to_be_listed_not_only_for_no_red_table(monkeypatch):
    """humemai/mmdbbench#657: after a restart `sys.health` is empty until the cluster state is recovered, and "no table is not green" held at once."""
    answers = iter([(0, 0), (1, 0), (2, 1), (2, 0)])
    eng = le.ENGINES["cratedb"].__new__(le.ENGINES["cratedb"])
    asked = []
    eng._q = lambda text, args=None: asked.append(text) or [next(answers)]
    monkeypatch.setattr(le.time, "sleep", lambda s: None)
    eng._wait_green(wait_s=60)
    assert len(asked) == 4 and "'cases', 'ledger'" in asked[0]


# ---------------------------------------------------------------- the ArcadeDB class


def test_arcadedb_is_a_served_class_at_the_pin_of_the_other_served_lanes_and_is_no_stub():
    cls = le.ENGINES["arcadedb"]
    # the key-value lane takes its pin from the one definition of the four ArcadeDB versions (`arcadedb_build.IMAGES`), which holds the digest
    kv = open(os.path.join(HERE, "arcadedb_build.py"), encoding="utf-8").read()
    kv_engines = open(os.path.join(HERE, "key_value_lane", "key_value_engines.py"), encoding="utf-8").read()
    assert 'ab.image("jvm")' in kv_engines
    assert (
        cls.served
        and not cls.NO_TXN
        and "arcadedb" not in le.STUBS
        and cls.IMAGE == le.ARCADE_IMAGE
        and le.ARCADE_IMAGE.split("@")[-1] in kv
        and "latest" not in le.ARCADE_IMAGE
    )
    assert (
        le.classes_of("arcadedb") == ("bounded", "strict")
        and le.WINDOWS["arcadedb"] == ("unbounded", None)
        and not cls.has_vector
        and cls.vector_note.startswith("does not apply")
    )


@pytest.mark.parametrize("klass,flush", [("bounded", 0), ("strict", 1)])
def test_arcadedb_class_is_tx_wal_flush_in_java_opts_and_is_read_back(klass, flush):
    cls = le.ENGINES["arcadedb"]
    spec = cls.container(klass, 4)
    assert spec["mount"].endswith("/arcadedb/databases") and spec["port"] == 2480 and spec["world_writable"]
    assert (
        spec["env"]["JAVA_OPTS"].count("-Darcadedb.txWalFlush=") == 1
        and f"-Darcadedb.txWalFlush={flush} " in spec["env"]["JAVA_OPTS"] + " "
        and "-Xmx3g" in spec["env"]["JAVA_OPTS"]
    )
    assert cls.expected_settings(klass) == {"txWalFlush": flush}
    assert le.BOUNDED_BY_KEY["arcadedb"]["setting"].startswith("arcadedb.txWalFlush=0, set explicitly at process start")

    eng = cls.__new__(cls)
    eng.sql = lambda text, **kw: [
        {
            "settings": [
                {"key": "arcadedb.server.mode", "value": "development"},
                {"key": "arcadedb.txWalFlush", "value": flush},
            ]
        }
    ]
    assert eng.settings() == cls.expected_settings(klass)


def test_arcadedb_one_write_transaction_is_one_http_session_of_the_statement_and_the_two_ledger_moves():
    calls = []
    eng = le.ENGINES["arcadedb"].__new__(le.ENGINES["arcadedb"])
    eng.formok = {}

    def http(path, body=None, method=None, session=None, timeout=300):
        calls.append(("http", path.split("/")[3], session))
        return None, {"arcadedb-session-id": "S1"}

    eng._http = http
    eng.sql = lambda text, session=None, lang="sql", **p: calls.append(("sql", text.split()[0], session, sorted(p)))
    eng.apply({"k": "delete", "id": 7}, None)
    assert calls == [
        ("http", "begin", None),
        ("sql", "DELETE", "S1", ["id"]),
        ("sql", "UPDATE", "S1", []),
        ("sql", "UPDATE", "S1", []),
        ("http", "commit", "S1"),
    ]
    calls.clear()
    eng.sql = lambda text, session=None, lang="sql", **p: (
        (_ for _ in ()).throw(RuntimeError("HTTP 500")) if text.startswith("DELETE") else None
    )
    with pytest.raises(RuntimeError, match="HTTP 500"):
        eng.apply({"k": "expire", "cutoff": "2020-01-01"}, None)
    assert calls == [("http", "begin", None), ("http", "rollback", "S1")]


def test_arcadedb_the_checkpoint_the_server_refuses_is_cannot_express_with_the_engine_text():
    eng = le.ENGINES["arcadedb"].__new__(le.ENGINES["arcadedb"])
    eng.FORMS, eng.formok = dict(le.ENGINES["arcadedb"].FORMS), {}

    def refuse():
        raise RuntimeError("HTTP 400: CommandSQLParsingException: no viable alternative at input 'CHECKPOINT'")

    eng._probe("checkpoint", refuse, "CHECKPOINT")
    assert eng.formok["checkpoint"] is False and eng.FORMS["checkpoint"].startswith(
        "cannot express: RuntimeError: HTTP 400: CommandSQLParsingException: no viable alternative at input 'CHECKPOINT' (https://docs.arcadedb.com/)"
    )


# ---------------------------------------------------------------- the Qdrant class (a vector engine, no multi-statement transaction, flagged `stricter than the class`)


def test_qdrant_is_a_served_class_at_the_pin_of_the_vector_lane_and_is_no_stub():
    cls = le.ENGINES["qdrant"]
    assert (
        cls.served
        and cls.NO_TXN
        and cls.has_vector
        and "qdrant" not in le.STUBS
        and cls.IMAGE == le.QDRANT_IMAGE
        and "latest" not in le.QDRANT_IMAGE
    )
    assert (
        le.QDRANT_IMAGE.split("@")[-1] == ci.VECTOR_ARMS["qdrant"]["image"].split("@")[-1]
        and "qdrant-client==1.20.0" in ci.LANES["lifecycle"]["deps"]
    )
    assert (
        le.classes_of("qdrant") == ("bounded",) and le.class_flag("qdrant", "strict") == "stricter"
    )  # one cell: no relaxed setting, about one sync per upsert


@pytest.mark.parametrize("klass", ["bounded", "strict"])
def test_qdrant_settings_are_set_explicitly_read_back_and_the_same_in_both_classes(klass):
    cls = le.ENGINES["qdrant"]
    spec = cls.container(klass, 4)
    assert cls.expected_settings(klass) == {"wal_capacity_mb": 32, "wal_segments_ahead": 0, "flush_interval_sec": 5}
    assert (
        spec["mount"] == "/qdrant/storage"
        and spec["port"] == 6333
        and spec["host_user"]
        and spec["env"]["QDRANT__STORAGE__SNAPSHOTS_PATH"].startswith("/qdrant/storage/")
    )
    assert (
        "wal_config" in le.BY_KEY["qdrant"]["note"]
        and "flush_interval_sec" in le.BY_KEY["qdrant"]["note"]
        and le.BY_KEY["qdrant"]["flags"] == {"by_construction": True}
    )


class _FakeQdrant:
    def __init__(self):
        self.calls = []

    def upsert(self, coll, points, wait=False):
        self.calls.append(("upsert", coll, len(points), wait))

    def delete(self, coll, points_selector=None, wait=False):
        self.calls.append(("delete", coll, type(points_selector).__name__, wait))


@pytest.fixture
def fake_qdrant_client(monkeypatch):
    """The `qdrant_client` module is not installed in the unit-test job: a stand-in whose `models` keep their arguments is enough to see the calls the class makes."""
    import types

    models = types.ModuleType("qdrant_client.models")
    for n in (
        "PointStruct",
        "PointIdsList",
        "FilterSelector",
        "Filter",
        "FieldCondition",
        "DatetimeRange",
        "MatchValue",
    ):
        setattr(models, n, type(n, (), {"__init__": lambda self, **kw: self.__dict__.update(kw)}))
    mod = types.ModuleType("qdrant_client")
    mod.models = models
    monkeypatch.setitem(sys.modules, "qdrant_client", mod)
    monkeypatch.setitem(sys.modules, "qdrant_client.models", models)


def _qdrant_engine():
    eng = le.ENGINES["qdrant"].__new__(le.ENGINES["qdrant"])
    eng.cl, eng.formok, eng.vdim, eng._a, eng._b = _FakeQdrant(), {}, 16, 10, 20
    return eng


def test_qdrant_one_write_operation_is_two_calls_that_wait_and_the_ledger_moves_one_unit(fake_qdrant_client):
    row = data.derive(data.SEED, 1, 0, 16)
    for op, payload, first in (
        ({"k": "insert"}, [row, data.derive(data.SEED, 2, 0, 16)], ("upsert", "cases", 2, True)),
        ({"k": "update"}, row, ("upsert", "cases", 1, True)),
        ({"k": "delete", "id": 3}, None, ("delete", "cases", "PointIdsList", True)),
        ({"k": "expire", "cutoff": "1900-01-01"}, None, ("delete", "cases", "FilterSelector", True)),
    ):
        eng = _qdrant_engine()
        eng.apply(op, payload)
        assert eng.cl.calls == [first, ("upsert", "ledger", 2, True)] and (eng._a, eng._b) == (11, 19)


def test_qdrant_rows_carry_the_stored_vector_bytes_and_set_ledger_restores_the_model(fake_qdrant_client):
    from types import SimpleNamespace as NS

    eng = _qdrant_engine()
    row = data.derive(data.SEED, 5, 2, 16)
    vec = list(__import__("struct").unpack("<16f", row[6]))
    got = eng._row(
        NS(
            id=5,
            vector=vec,
            payload={
                "ver": 2,
                "court_full_name": row[2],
                "court_jurisdiction": row[3],
                "court_type": row[4],
                "date_filed": row[5],
            },
        )
    )
    assert got == row and data.check_row(data.SEED, got, 16) == []
    eng.set_ledger(7, 9)
    assert (eng._a, eng._b) == (7, 9) and eng.cl.calls == [("upsert", "ledger", 2, True)]


# ---------------------------------------------------------------- the Chroma class (embedded, no multi-statement transaction, vector part present)


class _FakeCollection:
    def __init__(self, calls, name):
        self.calls, self.name = calls, name

    def __getattr__(self, call):
        if call in ("add", "update", "delete", "get", "count", "query"):
            return lambda *a, **kw: (
                self.calls.append((self.name, call)),
                {"ids": [], "metadatas": [{"v": 5}, {"v": 7}][:0]},
            )[1]
        raise AttributeError(call)


def test_chroma_is_an_embedded_class_with_a_vector_part_and_the_flags_of_6_6():
    cls = le.ENGINES["chroma"]
    assert not cls.served and cls.NO_TXN and cls.has_vector and cls.OWN_JOB and "chroma" not in le.STUBS
    assert cls.EXTRA_DEPS == ["chromadb==1.5.9"] and le.CHROMA_PIN in cls.expected_settings("strict")["chromadb"]
    assert le.classes_of("chroma") == ("bounded",) and le.class_flag("chroma", "bounded") == "stricter"
    assert (
        cls.expected_settings("bounded")
        == cls.expected_settings("strict")
        == {"chromadb": "1.5.9", "journal_mode": "delete"}
    )


def test_chroma_one_write_operation_is_a_record_call_and_a_ledger_call_in_two_collections():
    cls = le.ENGINES["chroma"]
    eng = cls.__new__(cls)
    calls = []
    eng.cases, eng.led, eng.maxb = _FakeCollection(calls, "cases"), None, 5461
    moves = []
    eng._move = lambda: moves.append(len(calls))
    row = (1, 0, "a", "b", "c", "2020-01-02", __import__("struct").pack("<2f", 0.5, 1.5))
    for op, payload, want in (
        ({"k": "insert"}, [row], "add"),
        ({"k": "update"}, row, "update"),
        ({"k": "delete", "id": 3}, None, "delete"),
        ({"k": "expire", "cutoff": "2020-01-01"}, None, "delete"),
    ):
        calls.clear()
        moves.clear()
        eng.apply(op, payload)
        assert calls == [("cases", want)] and moves == [
            1
        ]  # the record call first, the ledger call after it, nothing around the two
    assert cls._meta(row)["date_num"] == 20200102 and list(cls._vec(row[6])) == [0.5, 1.5]


def test_chroma_forms_that_the_pinned_client_has_no_call_for_are_cannot_express_with_the_reason():
    cls = le.ENGINES["chroma"]
    eng = cls.__new__(cls)
    eng.FORMS, eng.formok = dict(cls.FORMS), {}
    eng.cl, eng.cases = object(), _FakeCollection([], "cases")
    eng._probe("maintain", ("vacuum", "optimize", "compact", "defrag"), "the only vacuum is the offline command")
    assert (
        eng.formok["maintain"] is False
        and eng.FORMS["maintain"].startswith("cannot express: no call named vacuum/optimize/compact/defrag")
        and "docs.trychroma.com" in eng.FORMS["maintain"]
    )
    assert "cannot express" in cls.FORMS["checkpoint"] and "update" in cls.FORMS and "expire" in cls.FORMS
    eng.cl = type("C", (), {"vacuum": lambda s: None})()
    eng._probe("maintain", ("vacuum",), "x")
    assert eng.FORMS["maintain"].startswith("candidates found by name: client.vacuum")


def test_a_served_container_carries_the_driver_run_owner_label_that_cleanup_run_matches(
    tmp_path, fake_docker, monkeypatch
):
    import table_driver
    import table_engines as tl

    s = data.generate(data.kill_life(data.params_of("smoke")))
    life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    run = [c for c in fake_docker() if c[0] == "run"][0]
    labels = [run[i + 1] for i, x in enumerate(run) if x == "--label"]
    assert (
        tl.RUN_LABEL in labels and served.LABEL in labels
    )  # the run owner (what the driver sweeps by) and the study label
    seen = []
    monkeypatch.setattr(table_driver, "_docker", lambda *a: seen.append(a) or [])
    table_driver.cleanup_run(tl.RUN_LABEL.split("=", 1)[1])
    assert any("label=" + tl.RUN_LABEL in a for a in seen)  # the filter of `cleanup_run` is the label of the container


def test_a_served_containers_oom_flag_and_peak_reach_the_row_before_it_is_removed(tmp_path, monkeypatch):
    """A served lifecycle engine killed by the kernel at a calibration's first cap is a breach: `server_stats` reads the flag and the peak (#676)."""
    from types import SimpleNamespace

    import table_driver as driver

    box = served.ServedContainer("pg", {"image": "i", "port": 1, "mount": "/d"}, str(tmp_path))
    assert box.server_stats() == {}  # never created: nothing to read
    box.created = True
    monkeypatch.setattr(
        box, "sh", lambda *a, check=True: SimpleNamespace(returncode=0, stdout="cid1 true\n", stderr="")
    )
    monkeypatch.setattr(tl.memory_peak, "container_peak_mib", lambda cid: 512.0 if cid == "cid1" else None)
    stats = box.server_stats()
    assert stats == {"server_oom_killed": True, "server_mem_peak_mib": 512.0}
    assert driver.breached_cap({"valid": False, "invalid_reason": "errored", **stats})
    monkeypatch.setattr(
        box, "sh", lambda *a, check=True: SimpleNamespace(returncode=1, stdout="", stderr="No such container")
    )
    assert box.server_stats() == {"server_stats_error": "No such container"}
