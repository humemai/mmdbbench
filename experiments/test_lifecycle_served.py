"""The served-engine path of the lifecycle lane (humemai/mmdbbench#336): the harness starts the container of a served engine, kills it with
`docker kill --signal KILL`, starts the same container again and checks recovery against the oracle (design 3.11).

Offline: a fake `docker` first on the PATH records every call and keeps a running flag per container, and the served test double holds SQLite in the worker on the data
directory the container would have mounted. The real engine (PostgreSQL) runs in the adapter smoke job of CI, on the pinned image.
"""

import datetime
import json
import os
import stat
import subprocess
import sys
import tempfile
import time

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
import redis_server  # noqa: E402
import table_engines as tl  # noqa: E402

sys.path.insert(0, HERE)
import adapter_ci as ci  # noqa: E402

FAKE = """#!{python}
import datetime, json, os, sys, time
d = os.environ["FAKE_DOCKER_DIR"]
a = sys.argv[1:]
with open(os.path.join(d, "calls.jsonl"), "a") as fh:
    fh.write(json.dumps(a) + "\\n")
def state(n): return os.path.join(d, n + ".state")
def put(n, v): open(state(n), "w").write(v)
def get(n): return open(state(n)).read() if os.path.exists(state(n)) else None
if os.environ.get("FAKE_DOCKER_FAIL") == a[0]:
    sys.stderr.write("Error response from daemon: injected failure\\n"); sys.exit(1)
def stamp(n):
    open(os.path.join(d, n + ".started"), "w").write(repr(time.time()))
    time.sleep(float(os.environ.get("FAKE_DOCKER_RETURN_SLEEP", "0")))  # the server runs already; the command returns later
if a[0] == "run":
    put(a[a.index("--name") + 1], "running"); stamp(a[a.index("--name") + 1]); print("deadbeef")
elif a[0] == "start":
    if get(a[1]) is None: sys.stderr.write("no such container\\n"); sys.exit(1)
    time.sleep(float(os.environ.get("FAKE_DOCKER_START_SLEEP", "0")))
    put(a[1], "running"); stamp(a[1])
elif a[0] == "kill":
    time.sleep(float(os.environ.get("FAKE_DOCKER_KILL_SLEEP", "0")))
    put(a[-1], "exited")
    open(os.path.join(d, a[-1] + ".fin"), "w").write(repr(time.time()))
elif a[0] == "stop":
    put(a[-1], "exited")
elif a[0] == "rm":
    if get(a[-1]) is not None: os.remove(state(a[-1]))
elif a[0] == "inspect":
    v = get(a[-1])
    if v is None: sys.stderr.write("no such container\\n"); sys.exit(1)
    if "State.StartedAt" in " ".join(a):
        st = os.path.join(d, a[-1] + ".started")
        print(datetime.datetime.fromtimestamp(float(open(st).read()), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))
    elif "State.FinishedAt" in " ".join(a):
        fin = os.path.join(d, a[-1] + ".fin")
        t = float(open(fin).read()) if os.path.exists(fin) else None
        print("0001-01-01T00:00:00Z" if t is None else datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))
    else:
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


def _ended(pid):
    """True when the process is gone or a zombie. It may go between the open and the read, which is a ProcessLookupError."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rsplit(")", 1)[-1].split()[0] == "Z"
    except (FileNotFoundError, ProcessLookupError):
        return True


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
    assert len(killed) >= 2 and all(_ended(p_) for p_ in killed)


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
    seen = []
    with pytest.MonkeyPatch.context() as m:
        m.setattr(
            tl.PostgresEngine,
            "_launch",
            lambda self, data, data_dir=None, flags=(): seen.append((self.mem_gb, data, flags)),
        )
        server, launch, port = cls.child(klass, 4)
        launch(str(tmp_path / "store"))
    ((mem_gb, data, args),) = seen
    given = [args[i + 1] for i, a in enumerate(args) if a == "-c"]
    assert given == flags and data == str(tmp_path / "store") and port == tl.PG_PORT
    # the memory rule of every PostgreSQL class: 25 and 75 percent of 4 GB (#879)
    memory = server.memory_flags()
    assert mem_gb == 4 and list(memory[1::2]) == ["shared_buffers=1GB", "effective_cache_size=3GB"]
    assert cls.expected_settings(klass) == dict(f.split("=") for f in flags)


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
    seen = []
    with pytest.MonkeyPatch.context() as m:
        m.setattr(redis_server.RedisServer, "_launch", lambda self, data, flags=(): seen.append(list(flags)))
        server, launch, port = cls.child(klass, 2)
        launch(str(tmp_path / "store"))
    (args,) = seen
    assert args[args.index("--appendonly") + 1] == "yes" and args[args.index("--appendfsync") + 1] == fsync
    assert cls.expected_settings(klass) == {"appendonly": "yes", "appendfsync": fsync} and port == 6379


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
    server, launch, port = cls.child(klass, 3)
    seen = []
    server._launch = lambda data, args: seen.append(args)
    launch("/data")
    args = seen[0]
    assert (
        port == 27017
        and server.mem_gb == 3
        and args[args.index("--replSet") + 1] == "rs0"
        and args[args.index("--journalCommitInterval") + 1] == "100"
    )
    assert cls.expected_settings(klass) == {"write_concern_w": 1, "write_concern_j": j, "journalCommitInterval": 100}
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


def test_neo4j_learned_limit_cannot_cut_into_the_heap_and_page_cache():
    import lifecycle_cli

    floor = lifecycle_cli.vendor_memory.neo4j_admission_mb("neo4j", 24, lifecycle=True)
    assert floor == (12 + 6 + 1) * 1024


@pytest.mark.parametrize("klass", ["bounded"])
def test_neo4j_server_sets_no_durability_option_and_reads_the_settings_back(klass, monkeypatch):
    cls, seen = le.ENGINES["neo4j"], []
    server, launch, port = cls.child(klass, 4)
    monkeypatch.setattr(server, "_launch", lambda data, env: seen.append((data, env)))
    launch("/d")
    ((data, env),) = seen
    assert (data, port) == ("/d", 7687)
    assert env["NEO4J_server_memory_heap_max__size"] == "2g"
    assert "NEO4J_server_memory_heap_initial__size" not in env
    assert not any("sync" in k.lower() or "tx_log" in k.lower() for k in env)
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
    server, _, port = cls.child(klass, 3)
    assert (
        port == 8529 and server.mem_gb == 3 and server.ROOT_PASSWORD is None
    )  # no authentication, as `ARANGO_NO_AUTH=1`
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
    server, _, port = cls.child(klass, 4)
    opts = server.java_opts()
    assert port == 2480
    assert (
        opts.count("-Darcadedb.txWalFlush=") == 1
        and f"-Darcadedb.txWalFlush={flush} " in opts + " "
        and "-Xmx2g" in opts
        and "-Xms" not in opts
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


# ---------------------------------------------------------------- the four versions of ArcadeDB (humemai/mmdbbench#788)


def test_the_four_arcadedb_versions_share_one_text_and_each_says_its_build():
    import arcadedb_build as ab

    names = {k: le.ENGINES[k] for k in ab.names("lifecycle", "four")}
    assert sorted(names) == ["arcadedb", "arcadedb_embedded", "arcadedb_embedded_native", "arcadedb_server_native"]
    for k, cls in names.items():
        assert cls.key == cls.name == k and issubclass(cls, le._ArcadeOps) and not cls.has_vector
        # the statements, the schema, the reads and the write transaction are the shared ones, never a copy
        for m in ("apply", "_statement", "_schema", "integrity", "point_get", "settings", "rows"):
            assert getattr(cls, m) is getattr(le._ArcadeOps, m), (k, m)
        assert le.classes_of(k) == ("bounded", "strict") and le.WINDOWS[k] == ("unbounded", None)
        assert le.BOUNDED_BY_KEY[k] is le.BOUNDED_BY_KEY["arcadedb"] and le.BY_KEY[k] is le.BY_KEY["arcadedb"]
        assert cls.expected_settings("strict") == {"txWalFlush": 1} and k not in le.STUBS
    assert (le.ENGINES["arcadedb_embedded"].ARCADEDB_BUILD, le.ENGINES["arcadedb_embedded_native"].ARCADEDB_BUILD) == (
        "jvm",
        "native",
    )
    assert le.ENGINES["arcadedb_embedded"].EXTRA_DEPS[0] == ab.wheel_dep("jvm")
    assert le.ENGINES["arcadedb_embedded_native"].EXTRA_DEPS[0] == ab.wheel_dep("native")
    assert not le.ENGINES["arcadedb_embedded"].served and le.ENGINES["arcadedb_embedded"].OWN_JOB


def test_the_native_server_runs_the_native_image_and_takes_the_class_as_command_tokens():
    import arcadedb_build as ab

    cls = le.ENGINES["arcadedb_server_native"]
    import arcadedb_process

    server, _, _ = cls.child("strict", 4)
    argv, env = arcadedb_process.launch_line(server.ARCADEDB_BUILD, server.java_opts(), "/w/data", "/tmp/root")
    assert cls.IMAGE == ab.image("native") and server.ARCADEDB_BUILD == "native" and "JAVA_OPTS" not in env
    assert "-Darcadedb.txWalFlush=1" in argv and "-Xmx2g" in argv and not any(t.startswith("-XX:") for t in argv)
    jvm, _, _ = le.ENGINES["arcadedb"].child("bounded", 4)
    argv, env = arcadedb_process.launch_line("jvm", jvm.java_opts(), "/w/data", "/tmp/root")
    assert len(argv) == 1 and "-Darcadedb.txWalFlush=0" in env["JAVA_OPTS"]


def test_the_embedded_arcadedb_runs_a_write_a_ledger_move_and_a_reopen_where_the_wheel_is_installed(
    tmp_path, monkeypatch
):
    pytest.importorskip("arcadedb")
    import arcadedb_build as ab

    monkeypatch.setenv("LIFELANE_MEM_GB", "2")
    for key in ("arcadedb_embedded", "arcadedb_embedded_native"):
        cls = le.ENGINES[key]
        if cls.unavailable_reason():
            continue
        try:
            ab.check_loaded(cls.ARCADEDB_BUILD)
        except RuntimeError:
            continue  # the other wheel is the one installed
        eng = cls(str(tmp_path / key), "bounded", 7, 8)
        info = eng.open(create=True)
        assert info["settings"] == {"txWalFlush": 0} and info["arcadedb_form"] == "embedded"
        base = eng.ledger()
        op = {"k": "insert", "lo": 0, "hi": 3}
        eng.apply(op, eng.prepare(op))
        assert eng.count() == 3 and eng.ledger() == (base[0] + 1, base[1] - 1) and eng.integrity()["status"] == "ok"
        eng.close()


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
        and "qdrant-client==1.21.0" in ci.LANES["lifecycle"]["deps"]
    )
    assert (
        le.classes_of("qdrant") == ("bounded",) and le.class_flag("qdrant", "strict") == "stricter"
    )  # one cell: no relaxed setting, about one sync per upsert


@pytest.mark.parametrize("klass", ["bounded", "strict"])
def test_qdrant_settings_are_set_explicitly_read_back_and_the_same_in_both_classes(klass, tmp_path, monkeypatch):
    cls = le.ENGINES["qdrant"]
    server, launch, port = cls.child(klass, 4)
    assert cls.expected_settings(klass) == {"wal_capacity_mb": 32, "wal_segments_ahead": 0, "flush_interval_sec": 5}
    import one_container

    started = {}
    monkeypatch.setattr(one_container, "inside", lambda: True)
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))  # the server's log
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kw: started.update(kw, argv=argv))
    launch(str(tmp_path))
    assert port == 6333 and started["argv"] == ["/qdrant/qdrant"] and started["cwd"] == "/qdrant"
    assert started["env"]["QDRANT__STORAGE__STORAGE_PATH"] == str(tmp_path)
    assert all(started["env"][f"QDRANT__STORAGE__{k}_PATH"].startswith(str(tmp_path)) for k in ("SNAPSHOTS", "TEMP"))
    assert started["env"]["QDRANT__TELEMETRY_DISABLED"] == "true"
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
    monkeypatch.setattr(
        table_driver, "ENDED", set()
    )  # a later `sweep_ended` of this process must not remove what carries the label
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


# ---------------------------------------------------------------- the moment of the fault and the recovery time (#879)


def test_parse_docker_time_reads_the_nanosecond_form_and_the_zero_time():
    want = datetime.datetime(2026, 12, 22, 10, 11, 12, tzinfo=datetime.timezone.utc).timestamp()
    assert served.parse_docker_time("2026-12-22T10:11:12.123456789Z") == pytest.approx(want + 0.123456789, abs=1e-5)
    assert served.parse_docker_time("2026-12-22T10:11:12Z") == want
    assert served.parse_docker_time("0001-01-01T00:00:00Z") is None and served.parse_docker_time("") is None


def test_a_kill_is_dated_by_the_end_time_of_the_container_not_by_the_docker_command(tmp_path, fake_docker, monkeypatch):
    monkeypatch.setenv("FAKE_DOCKER_KILL_SLEEP", "0.4")
    box = served.ServedContainer("pg", {"image": "i", "port": 1, "mount": "/d"}, str(tmp_path / "store"))
    box.start()
    before = time.time()
    box.kill()
    # the end of the container is after the 0.4 s that the command slept first; how much later depends on how busy the host is
    assert before + 0.39 <= box.last_kill["finished_at"] <= time.time()
    assert box.last_kill["docker_s"] >= 0.4
    box.remove()


def test_a_reply_that_arrived_before_the_server_died_is_an_acknowledgement_not_in_flight(
    tmp_path, fake_docker, monkeypatch
):
    """The harness waits `delay` for the reply, finds none and sends `docker kill`; the operation finishes while the command runs. It is acknowledged: the label is `after acknowledgement`."""
    s = data.generate(data.kill_life(data.params_of("smoke")))
    real, state = kill.WorkerProc.recv, {"first": True}

    def recv(self, timeout=None):
        if (
            timeout is not None and timeout < 1 and state["first"]
        ):  # the wait for the reply of the kill point: nothing seen yet
            state["first"] = False
            time.sleep(timeout)
            return None
        return real(self, timeout)

    monkeypatch.setattr(kill.WorkerProc, "recv", recv)
    r = life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    k = r["kills"][0]
    assert k["landed"] == "after acknowledgement" and k["failures"] == [] and r["completed"]
    assert k["kill_clock"].startswith("container end time")


def test_the_recovery_time_holds_the_database_work_and_the_docker_commands_are_a_field_of_their_own(
    tmp_path, fake_docker, monkeypatch
):
    monkeypatch.setenv("FAKE_DOCKER_START_SLEEP", "2.0")
    monkeypatch.setenv("FAKE_DOCKER_KILL_SLEEP", "0.5")
    s = data.generate(data.kill_life(data.params_of("smoke")))
    r = life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    k = r["kills"][0]
    assert k["docker_start_s"] >= 2.0 and k["docker_kill_s"] >= 0.5 and k["docker_s"] >= 2.5
    assert k["recovery_s"] < 1.5, "`docker start` (2 s) is not the database's recovery"
    assert k["reopen_s"] is not None


def test_the_age_of_a_lost_write_is_set_against_the_end_time_of_the_container(tmp_path, fake_docker, monkeypatch):
    """With a slow `docker kill` (0.5 s) the acknowledgements before it are 0.5 s older than the harness's own clock at the command says."""
    monkeypatch.setenv("FAKE_DOCKER_KILL_SLEEP", "0.5")
    s = data.generate(data.kill_life(data.params_of("smoke")))
    seen = {}
    real = kill.oracle.check_invariants

    def spy(*a, **kw):
        seen["ages"] = kw["ack_ages_ms"]
        return real(*a, **kw)

    monkeypatch.setattr(kill.oracle, "check_invariants", spy)
    life(tmp_path, points(s, [("update", 3, 0.5)]), s)
    assert min(seen["ages"].values()) >= 450, (
        "the last acknowledgement before the fault is half a second older than the command"
    )


def test_a_start_is_dated_by_the_start_time_of_the_container_not_by_the_return_of_the_command(
    tmp_path, fake_docker, monkeypatch
):
    """The server runs when `docker start` returns: the clock of a recovery starts at `State.StartedAt`, and the lead of that moment over the return is reported (#879)."""
    monkeypatch.setenv("FAKE_DOCKER_RETURN_SLEEP", "0.6")
    box = served.ServedContainer("pg", {"image": "i", "port": 1, "mount": "/d"}, str(tmp_path / "store"))
    box.start()
    assert box.start_lead_s == pytest.approx(0.6, abs=0.25)
    assert time.perf_counter() - box.started_at >= 0.6 and box.last_start_s >= 0.6
    box.kill()
    box.restart()
    assert box.start_lead_s == pytest.approx(0.6, abs=0.25)
    box.remove()


def test_the_recovery_of_a_served_engine_starts_at_the_start_time_of_the_container(tmp_path, fake_docker, monkeypatch):
    monkeypatch.setenv("FAKE_DOCKER_RETURN_SLEEP", "1.5")
    s = data.generate(data.kill_life(data.params_of("smoke")))
    k = life(tmp_path, points(s, [("update", 3, 0.5)]), s)["kills"][0]
    assert k["start_lead_s"] == pytest.approx(1.5, abs=0.3)
    assert k["recovery_s"] >= 1.5, (
        "the 1.5 s between the start of the server and the return of the command are recovery time"
    )
    assert k["docker_start_s"] >= 1.5 and k["worker_start_s"] is None


def test_the_recovery_of_an_embedded_engine_starts_when_the_worker_begins_open(tmp_path, monkeypatch):
    """The start of the new Python process and its harness imports are the harness's work: `recovery_s` starts at `open`, and the time from the kill to it is `worker_start_s`."""
    real = kill.WorkerProc.__init__

    def slow(self, *a, **kw):
        time.sleep(1.0)  # a slow interpreter start, before the worker can open anything
        real(self, *a, **kw)

    monkeypatch.setattr(kill.WorkerProc, "__init__", slow)
    s = data.generate(data.kill_life(data.params_of("smoke")))
    r = kill.run_life(
        s,
        "double-buffered",
        "strict",
        str(tmp_path / "life"),
        points(s, [("update", 3, 0.5)]),
        dim=8,
        delay_floor_s=0.02,
    )
    k = r["kills"][0]
    assert k["worker_start_s"] >= 1.0, "the start of the process is in its own field"
    assert k["recovery_s"] < k["worker_start_s"] + 0.5 and k["recovery_s"] < 0.9


def test_the_restart_of_an_embedded_engine_starts_at_open_and_reports_the_worker_start(tmp_path):
    h = lc.LifeHandle("double-buffered", dim=8)
    h.open(None, str(tmp_path / "run"), True)
    try:
        assert h.db_t0 is not None and h.worker_start_s is not None and h.worker_start_s >= 0.0
        assert h.db_t0 <= time.perf_counter()
    finally:
        h.close()


@pytest.mark.parametrize("name,in_scope", [("redis", True), ("postgresql", True), ("sqlite", False)])
def test_a_life_of_a_server_in_the_test_s_container_says_where_its_server_is(name, in_scope):
    """The shared executor checks the budget of the driver and the server, and reads the scope's CPU and disk, from these two."""
    handle = lc.LifeHandle(name)
    assert handle.server_in_scope is in_scope and handle.server_member is None
    handle.box = type("Box", (), {"member": {"pid": 11}})()
    assert handle.server_member == {"pid": 11}


def test_every_start_of_a_child_server_is_checked_against_the_budget(tmp_path, monkeypatch):
    pids = iter([11, 12])

    class Engine:
        server, server_log = None, "log"

        def child(durability, mem_gb):
            engine = Engine()
            return engine, lambda data: setattr(engine, "server", type("P", (), {"pid": next(pids)})()), 1

    monkeypatch.setattr(served.cell_budget, "scoped_pair", lambda pid: {"server": {"pid": pid}})
    monkeypatch.setenv(served.hostjob.DRIVER_SCOPE_ENV, "x.scope")
    box = served.ChildBox(Engine, "strict", str(tmp_path / "data"))
    box.start()
    assert box.member == {"pid": 11}
    box.restart()
    assert box.member == {"pid": 12}
