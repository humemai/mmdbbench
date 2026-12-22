"""The engine classes of the lifecycle, key-value and time series lanes (humemai/mmdbbench#879), offline.

Each test names a fault of the audit of 2026-12-22 and fails on the code before it: the reply wait of the lifecycle SurrealDB server, an operation past the cap, the probes of
ArangoDB, ArcadeDB and Neo4j at a reopen, the memory of the lifecycle PostgreSQL, SurrealDB's pages, Redis's persistence wait and memory, the read endpoint of the ArcadeDB server,
the wall throughput, and TimescaleDB's own statements. The kill path of the served engines (the moment of the fault, the label, the recovery time) is in test_lifecycle_served.py.
"""

import os
import re
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("lifecycle_lane", "key_value_lane", "time_series_lane", "table_lanes", "graph_lanes"):
    sys.path.insert(0, os.path.join(HERE, sub))
sys.path.insert(0, HERE)

import key_value_engines as ke  # noqa: E402
import lifecycle_engines as le  # noqa: E402
import lifecycle_kill as kill  # noqa: E402
import surreal_common  # noqa: E402
import table_cells  # noqa: E402
import table_core  # noqa: E402
import table_engines as tl  # noqa: E402
import time_series_data as tsdata  # noqa: E402
import time_series_engines as te  # noqa: E402


# ---------------------------------------------------------------- one client wait, an operation past the cap is over cap


class _FakeSurreal:
    made = []

    def __init__(self, url, **kw):
        self.url, self.kw = url, kw
        _FakeSurreal.made.append(self)

    def signin(self, *_):
        pass

    def use(self, *_):
        pass

    def subscribe(self, *_):
        return lambda: None


def test_the_lifecycle_surrealdb_server_opens_with_the_long_reply_wait(monkeypatch, tmp_path):
    _FakeSurreal.made = []
    mod = types.ModuleType("surrealdb")
    mod.Surreal = _FakeSurreal
    monkeypatch.setitem(sys.modules, "surrealdb", mod)
    monkeypatch.setenv("LIFELANE_ENDPOINT", "127.0.0.1:9")
    life = le.SurrealServedLife(str(tmp_path / "store"), "bounded", 1, 8)
    life._connect()
    assert _FakeSurreal.made[-1].kw == {"timeout": surreal_common.REPLY_TIMEOUT_S}


def test_one_wait_above_the_cap_and_its_grace_for_every_served_client():
    import graph_cells

    assert le.CLIENT_WAIT_S == surreal_common.REPLY_TIMEOUT_S
    assert le.CLIENT_WAIT_S >= table_core.CAP_S + graph_cells.CAP_GRACE_S + 10 and kill.OP_TIMEOUT_S > le.CLIENT_WAIT_S
    src = open(os.path.join(HERE, "lifecycle_lane", "lifecycle_engines.py"), encoding="utf-8").read()
    # no client keeps a finite wait of its own: the 120 s of ArangoDB, the 300 s of the ArcadeDB and ArangoDB HTTP calls, the 600 s of Qdrant
    for stale in (
        "request_timeout=120",
        'auth=("root", ARANGO_PASSWORD), timeout=300',
        "timeout=600",
        "def _http(self, path, body=None, method=None, session=None, timeout=300)",
    ):
        assert stale not in src, stale
    assert 'Surreal(f"ws://' not in src


class _Clock:
    def __init__(self, monkeypatch):
        self.t = 0.0
        monkeypatch.setattr(time, "perf_counter", lambda: self.t)


class _Worker:
    """Answers after `seconds` of a hand-moved clock."""

    def __init__(self, clock, seconds, rep):
        self.clock, self.seconds, self.rep = clock, seconds, rep

    def recv(self, timeout=None):
        self.clock.t += self.seconds
        return self.rep

    def call(self, msg, timeout=None):
        self.clock.t += self.seconds
        if self.rep is None:
            raise TimeoutError("no answer")
        return self.rep


@pytest.mark.parametrize(
    "seconds,rep,expected",
    [
        (310, {"ok": True, "s": 310}, "OpOverCap"),  # a success past the cap
        (
            310,
            {"ok": False, "error": "TransportTimeoutError: no reply within 330s"},
            "OpOverCap",
        ),  # the client gave up after the cap
        (600, None, "OpOverCap"),  # no answer within the harness's own wait
        (10, {"ok": False, "error": "OperationalError: x"}, "OpFailed"),  # an ordinary failure stays an error
        (10, {"ok": True, "s": 10}, None),
    ],
)
def test_an_operation_past_the_cap_is_over_cap_never_an_error(monkeypatch, seconds, rep, expected):
    for call in (kill.timed_reply, lambda w, what: kill.timed_call(w, {"cmd": "op"}, what)):
        clock = _Clock(monkeypatch)
        w = _Worker(clock, seconds, rep)
        if expected is None:
            assert call(w, "operation 1") == rep
            continue
        with pytest.raises(Exception) as e:
            call(w, "operation 1")
        assert type(e.value).__name__ == expected


def test_a_growth_operation_past_the_cap_ends_the_cell_as_over_cap(monkeypatch):
    import lifecycle_cells as lc
    import lifecycle_data as data

    clock = _Clock(monkeypatch)
    sched = data.generate(data.params_of("smoke"))
    h = types.SimpleNamespace(worker=_Worker(clock, 310, {"ok": True, "s": 310}), store="/nonexistent", info={})
    with pytest.raises(table_cells.OpOverCap):
        lc.run_growth(h, sched, data.Model(sched), lc.Cfg(), {})


# ---------------------------------------------------------------- the probes are asked once, when the life is created


class _Coll:
    def __init__(self, log):
        self.log = log

    def compact(self):
        self.log.append("compact")

    def checksum(self):
        self.log.append("checksum")
        return "0"

    def count(self):
        self.log.append("count")
        return 0

    def properties(self):
        return {"sync": False}

    def add_persistent_index(self, **kw):
        pass

    def insert(self, *a, **kw):
        pass


class _ArangoDb:
    def __init__(self, log):
        self.log = log

    def create_collection(self, name, sync=False):
        return _Coll(self.log)

    def collection(self, name):
        return _Coll(self.log)


def _arango(tmp_path, log, monkeypatch):
    life = le.ArangoLife(str(tmp_path / "store"), "bounded", 1, 8)
    sysdb = types.SimpleNamespace(create_database=lambda n: None, version=lambda: "3.12")
    client = types.SimpleNamespace(db=lambda *a, **k: _ArangoDb(log), close=lambda: None)
    monkeypatch.setattr(life, "wait_connect", lambda f: (client, sysdb))
    monkeypatch.setattr(life, "_req", lambda m, p, **k: log.append(f"{m} {p}") or {"options": {}})
    return life


def test_arangodb_probes_run_at_the_creation_of_the_life_and_not_at_a_reopen(tmp_path, monkeypatch):
    (tmp_path / "store").mkdir()
    log = []
    first = _arango(tmp_path, log, monkeypatch)
    info = first.open(create=True)
    assert "compact" in log and "checksum" in log and "PUT /_admin/wal/flush" in log
    assert info["version"].startswith("arangodb")
    log.clear()
    again = _arango(tmp_path, log, monkeypatch)  # the worker that replaces a killed one
    again.open(create=False)
    assert "compact" not in log and "checksum" not in log and not [x for x in log if x.startswith("PUT")]
    # what the first learned is what the second applies
    assert again.formok == first.formok and again.FORMS["checkpoint"] == first.FORMS["checkpoint"]


def test_arcadedb_probes_run_at_the_creation_of_the_life_and_not_at_a_reopen(tmp_path, monkeypatch):
    (tmp_path / "store").mkdir()
    log = []

    def make():
        life = le.ArcadeLife(str(tmp_path / "store"), "bounded", 1, 8)
        life.FORMS, life.formok = dict(le.ArcadeLife.FORMS), {}
        monkeypatch.setattr(life, "sql", lambda text, *a, **k: log.append(text) or [])
        return life

    first = make()
    first._after_open(True)
    assert "CHECKPOINT" in log and any(x.startswith("COMPACT INDEX") for x in log)
    log.clear()
    again = make()
    again._after_open(False)
    assert log == ["SELECT count(*) AS n FROM cases"]
    assert again.formok == first.formok


def test_neo4j_checkpoint_is_asked_at_the_creation_of_the_life_and_not_at_a_reopen(tmp_path, monkeypatch):
    (tmp_path / "store").mkdir()
    log = []

    def make():
        life = le.Neo4jLife(str(tmp_path / "store"), "bounded", 1, 8)
        life.FORMS, life.formok = dict(le.Neo4jLife.FORMS), {}
        monkeypatch.setattr(life, "_q", lambda text, **k: log.append(text) or [("compactable",)])
        monkeypatch.setattr(life, "_native", lambda: log.append("native"))
        return life

    first = make()
    first._probes(True)
    assert "CALL db.checkpoint()" in log and "native" in log
    log.clear()
    again = make()
    again._probes(False)
    assert log == [] and again.formok["checkpoint"] == first.formok["checkpoint"]


# ---------------------------------------------------------------- memory, pages


def test_the_lifecycle_postgresql_container_has_the_memory_rule_of_every_postgresql_class():
    for mem_gb in (2, 4, 6):
        args = le.PostgresLife.container("bounded", mem_gb)["args"]
        assert tuple(args[-4:]) == tl.PostgresEngine(cpus="0", mem_gb=mem_gb).memory_flags()
    assert "shared_buffers=1536MB" in le.PostgresLife.container("strict", 6)["args"]


def test_surrealdb_pages_by_record_range_not_by_start_offset():
    queries = []

    class Rid:
        def __init__(self, n):
            self.id = n

    class Db:
        def query(self, text, *a):
            queries.append(text)
            lo = int(re.search(r"cases:(\d*)", text).group(1) or 0) if "cases:.." not in text else 0
            n = 5 if lo == 0 else 2
            first = lo + 1
            rows = [{"id": Rid(first + i), "ver": 0, **{c: "x" for c in le._SurrealOps.ATTRS}} for i in range(n)]
            return types.SimpleNamespace(execute=lambda: [rows])

    class Ops(le._SurrealOps):
        PAGE = 5

    ops = Ops()
    ops.db = Db()
    got = list(ops.rows())
    assert [g[0] for g in got] == [1, 2, 3, 4, 5, 6, 7]
    assert (
        not any("START" in q for q in queries)
        and queries[1].startswith("SELECT id, ver")
        and "cases:5>.." in queries[1]
    )


# ---------------------------------------------------------------- key-value


class _R:
    def __init__(self, states):
        self.states = list(states)
        self.calls = 0

    def info(self, section):
        self.calls += 1
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]


IDLE = {
    "aof_rewrite_in_progress": 0,
    "aof_rewrite_scheduled": 0,
    "rdb_bgsave_in_progress": 0,
    "aof_last_bgrewrite_status": "ok",
}


def test_redis_waits_until_no_rewrite_and_no_snapshot_is_running():
    r = _R(
        [
            {**IDLE, "aof_rewrite_in_progress": 1},
            {**IDLE, "aof_rewrite_scheduled": 1, "rdb_bgsave_in_progress": 1},
            {**IDLE, "rdb_bgsave_in_progress": 1},
            IDLE,
        ]
    )
    waited = ke.wait_persistence_idle(r, sleep=lambda s: None)
    assert r.calls == 4 and waited >= 0


def test_redis_refuses_a_failed_rewrite_and_a_wait_that_does_not_end():
    with pytest.raises(RuntimeError, match="aof_last_bgrewrite_status=err"):
        ke.wait_persistence_idle(_R([{**IDLE, "aof_last_bgrewrite_status": "err"}]), sleep=lambda s: None)
    t = [0.0]

    def clock():
        t[0] += 100
        return t[0]

    with pytest.raises(RuntimeError, match="aof_rewrite_in_progress still set"):
        ke.wait_persistence_idle(
            _R([{**IDLE, "aof_rewrite_in_progress": 1}]), wait_s=300, sleep=lambda s: None, clock=clock
        )


def test_redis_open_waits_before_the_timed_phase_and_the_row_has_the_server_memory(tmp_path, monkeypatch):
    log = []

    class Client:
        def config_set(self, k, v):
            log.append(("set", k))

        def config_get(self, k):
            return {k: "3600 1 300 100 60 10000"} if k == "save" else {k: "x"}

        def info(self, section):
            log.append(("info", section))
            return IDLE

    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "redis_spec.json").write_text('{"recordcount": 1}')
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")
    monkeypatch.setattr(ke.KVRedis, "_connect", lambda self: Client())
    monkeypatch.setattr(ke.KVRedis, "_fill", lambda self, r, n: None)
    e = ke.KVRedis()
    e.open(str(tmp_path / "s"), str(tmp_path / "r"), True)
    assert log[-1] == ("info", "persistence") and e.persistence_wait_s is not None
    out = e.run_stats()
    assert out["redis_save_points"] == "3600 1 300 100 60 10000" and out["redis_persistence_wait_s"] is not None


def test_redis_run_stats_report_the_server_memory_like_the_other_served_engines(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        tl.PostgresEngine,
        "run_stats",
        lambda self: seen.setdefault("cname", self.cname) and {"server_mem_peak_mib": 12.0, "server_oom_killed": False},
    )
    e = ke.KVRedis()
    e.cname = "kv-redis-x"
    e.client = types.SimpleNamespace(config_get=lambda k: {k: "3600 1"})
    out = e.run_stats()
    assert seen["cname"] == "kv-redis-x" and out["server_mem_peak_mib"] == 12.0 and out["server_oom_killed"] is False


def test_the_arcadedb_server_reads_through_the_read_endpoint_and_writes_through_command(monkeypatch):
    sent = []

    class Resp:
        status_code = 200

        def json(self):
            return {"result": [{"n": 3, "ycsb_key": "k", **{f: "v" for f in ke.data.FIELDS}}]}

    class Http:
        auth = None

        def post(self, url, json=None):
            sent.append((url, json["command"].split()[0]))
            return Resp()

        def close(self):
            pass

    import importlib.machinery

    monkeypatch.setitem(
        sys.modules,
        "requests",
        types.SimpleNamespace(Session=Http, __spec__=importlib.machinery.ModuleSpec("requests", None)),
    )
    s = ke.ArcadeServerSession("http://x", "db", ("u", "p"))
    s.read("k")
    s.scan("a", 3)
    s.count()
    list(s.all_rows())
    s.update("k", {"field0": "v"})
    s.insert("k", {f: "v" for f in ke.data.FIELDS})
    reads = [u for u, c in sent if c == "SELECT"]
    writes = [u for u, c in sent if c != "SELECT"]
    assert reads and all(u.endswith("/api/v1/query/db") for u in reads)
    assert writes and all(u.endswith("/api/v1/command/db") for u in writes)


def test_a_run_records_the_wall_throughput_beside_the_active_one_and_says_what_latency_is():
    import key_value_cells as kv

    src = open(kv.__file__, encoding="utf-8").read()
    assert '"ops_per_s_wall"' in src and '"timed_wall_s"' in src and "closed loop" in kv.LATENCY_NOTE
    assert "service time" in kv.LATENCY_NOTE and "queueing" in kv.LATENCY_NOTE


def test_the_wall_clock_of_the_timed_phase_spans_every_client(monkeypatch):
    import key_value_cells as kv
    import key_value_data as data

    class Eng:
        def session(self):
            class S:
                def read(self, key):
                    time.sleep(0.01)
                    return {f: "x" for f in data.FIELDS}

                def close(self):
                    pass

            return S()

    ops = [(i, data.READ, "k", 0, 0, -1) for i in range(5)]
    plans = [{"warm": [], "timed": ops}, {"warm": [], "timed": ops}]
    wall, lat, held, extra = kv.run_clients(Eng(), plans, 5, {"read": "read"}, 1, False, "threads")
    assert extra["wall_s"] >= wall > 0 and extra["wall_s"] < 5


# ---------------------------------------------------------------- time series: TimescaleDB's own statements


def _binding(qid):
    fields = [f"usage_f{i}" for i in range(10)]
    return tsdata.draw_bindings(qid, 1, 8, 0, 2 * 86400, 10, fields)[0], fields


def test_timescaledb_has_the_statements_tsbs_generates_as_its_first_form():
    e = te.TsTimescale()
    for q, spec in tsdata.QUERIES.items():
        forms = e.FORMS.get(q, ["sql"])
        if spec["kind"] == "high":
            assert forms == ["sql"], q
        else:
            assert forms == ["tsbs", "sql"], q  # the first is TSBS's, the present text the second
    b, fields = _binding("single-groupby-1-1-1")
    assert re.search(r'time_bucket\(60::bigint, "time"\)', te.timescale_text("single-groupby-1-1-1", b, fields))
    b, fields = _binding("lastpoint")
    assert te.timescale_text("lastpoint", b, fields).startswith("SELECT DISTINCT ON (hostname) hostname")
    b, fields = _binding("double-groupby-5")
    assert te.timescale_text("double-groupby-5", b, fields).startswith(
        "WITH cpu_avg AS (SELECT time_bucket(3600::bigint"
    )
    b, fields = _binding("groupby-orderby-limit")
    t = te.timescale_text("groupby-orderby-limit", b, fields)
    assert "ORDER BY bucket DESC LIMIT 5" in t and "time_bucket(60::bigint" in t


def test_the_plain_sql_engines_keep_the_common_text():
    for q in ("single-groupby-1-1-1", "lastpoint"):
        b, fields = _binding(q)
        assert "time_bucket" not in te.sql_text(q, b, fields) and "DISTINCT ON" not in te.sql_text(q, b, fields)
    assert te.timescale_text("high-cpu-all", *_binding("high-cpu-all")) is None
