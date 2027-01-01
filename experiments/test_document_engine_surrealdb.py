"""The SurrealDB class of the document lanes (experiments/document_lanes/document_engine_surrealdb.py), without a container and without the client package.

A fake client records the SurrealQL of every form and answers in the shapes the pinned server gave in the smoke; the container steps run against a fake `docker`. The class runs
for real in `document_cli.py smoke --backends surrealdb` (a container and `surrealdb[embedded]==3.0.0`), which CI does not do.
"""

import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
TL = os.path.join(HERE, "table_lanes")
for p_ in (HERE, DL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import document_cells as dc  # noqa: E402
import document_cli  # noqa: E402
import document_data as data  # noqa: E402
import document_engine_surrealdb as ds  # noqa: E402
import document_engines as de  # noqa: E402
import table_engines as tl  # noqa: E402


def R(e, wl, *a):
    """One operation as the cell runs it: prepared arguments, the form, the answer normalised (document_cells.prepared, invoke, answer_of)."""
    return e.normalize(wl, getattr(e, wl.lower())(*e.prepare(wl, a)))


SRC = open(os.path.join(DL, "document_engine_surrealdb.py"), encoding="utf-8").read()
COMPARATORS = open(os.path.join(HERE, "COMPARATORS.md"), encoding="utf-8").read()

# the startup log of the pinned server at 4 GB (lines as the server printed them in the smoke)
LOG_BOUNDED = """2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Memory manager: total memory limit: 1342177280
2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Memory manager: block cache size: 1073741824B
2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Memory manager: write buffer size: 67108864B
2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Sync mode: background syncing on interval
2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Background write-ahead-log flushing: enabled (interval=1000ms)
"""
LOG_STRICT = LOG_BOUNDED.replace("background syncing on interval", "every transaction commit").replace(
    "2026-12-04T22:49:08.000Z  INFO surrealdb::core::kvs::rocksdb: Background write-ahead-log flushing: enabled (interval=1000ms)\n",
    "",
)


class RecordID:
    """The shape of the client's record id for the class's conversion (`id` is the key)."""

    def __init__(self, table, id_):
        self.table_name, self.id = table, id_


class Builder:
    """The 3.x client's builder: `.execute()` returns one result per statement (a one-statement list here)."""

    def __init__(self, answer, raw=False):
        self.answer, self.raw = answer, raw

    def execute(self):
        return (
            self.answer if self.raw else [self.answer]
        )  # a record select answers the record, a query one result per statement


class Fake:
    """A client that records (sql, vars) and answers from a queue or a function."""

    def __init__(self, answer=None):
        self.calls, self.answer = [], answer

    def query(self, sql, vars=None):
        self.calls.append((sql, vars))
        return Builder(self.answer(sql, vars) if callable(self.answer) else self.answer)

    def select(self, rid):
        self.calls.append(("select", rid))
        return Builder(self.answer, raw=True)


@pytest.fixture
def eng(monkeypatch):
    e = ds.DocSurreal(cpus="12-15", mem_gb=4)
    monkeypatch.setattr(ds.DocSurreal, "_rid", lambda self, key: RecordID("works", key))
    return e


def test_registered_as_a_real_engine_and_not_a_stub():
    assert de.ENGINES["surrealdb"] is ds.DocSurreal and "surrealdb" not in de.STUBS
    assert document_cli.BACKENDS.count("surrealdb") == 1 and not getattr(ds.DocSurreal, "STUB", False)
    assert ds.DocSurreal.klass == "served" and ds.DocSurreal.name == "surrealdb"


def test_every_workload_has_a_form_and_the_capabilities_a_probe():
    e = ds.DocSurreal()
    for w in dc.OLTP_READ + dc.OLAP + dc.OLTP_WRITE:
        for form in dc.forms_of(e, w):
            assert callable(getattr(e, form)), (w, form)
    for cap in dc.CAPABILITIES:
        assert callable(getattr(e, "cap_" + cap)), cap


def test_durability_is_bounded_by_default_with_the_row_of_6_6_and_has_the_check_cell():
    e = ds.DocSurreal()
    row = bc.ROWS["surrealdb_served"]
    assert (
        e.durability == "bounded"
        and e.DESIGN_ROW == "surrealdb_served"
        and e.durability_flag() is None
        and ds.DocSurreal.has_check_cell()
    )
    assert (
        f"sync={ds.DocSurreal.SYNC_OPTION['bounded']}" in row["bounded"]
        and f"sync={ds.DocSurreal.SYNC_OPTION['strict']}" in row["strict"]
    )
    assert e.expected_settings() == {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000}
    assert ds.DocSurreal(durability="strict").expected_settings() == {"sync_mode": "every transaction commit"}
    classes = {c["durability_class"] for c in dc.cell_list(["surrealdb"], "openalex_small")}
    assert classes == {"-", "bounded", "strict"}
    assert "strict" not in {c["durability_class"] for c in dc.cell_list(["surrealdb"], "openalex_large")}
    assert [
        c["workload"] for c in dc.cell_list(["surrealdb"], "openalex_small") if c["durability_class"] == "strict"
    ] == ["D02"]


@pytest.mark.parametrize(
    "cls,log,ok",
    [
        ("bounded", LOG_BOUNDED, True),
        ("strict", LOG_STRICT, True),
        ("bounded", LOG_STRICT, False),
        ("strict", LOG_BOUNDED, False),
    ],
)
def test_settings_are_read_back_from_the_startup_log_and_a_mismatch_is_caught(monkeypatch, cls, log, ok):
    e = ds.DocSurreal(durability=cls, mem_gb=4)
    monkeypatch.setattr(ds.DocSurreal, "_log", lambda self: log)
    got = e.settings()
    assert (
        got["memory_limit_bytes"] == 1342177280
        and got["block_cache_bytes"] == 1073741824
        and got["write_buffer_bytes"] == 67108864
        and got["container_memory_gb"] == 4
    )
    assert e.settings_ok()[0] is ok
    if ok:
        f = e.durability_fields()
        assert (
            f["durability_class"] == cls
            and f["durability_flag"] is None
            and f["durability_readback"] == {k: got[k] for k in e.CLASS_SETTINGS[cls]}
        )


def test_the_image_is_the_digest_of_every_served_surrealdb_arm():
    digest = ds.IMAGE.split("@")[-1]
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    assert digest in COMPARATORS


def _fake_docker(monkeypatch, calls):
    class R:
        returncode, stdout, stderr = 0, "127.0.0.1:32768\n", ""

    def run(args, **kw):
        calls.append(list(args))
        return R()

    monkeypatch.setattr(tl.subprocess, "run", run)
    monkeypatch.setattr(tl, "_sh", lambda *a, **kw: (calls.append(list(a)), R())[1])
    import surreal_common

    monkeypatch.setattr(
        surreal_common, "served_client", lambda url=None, **kw: calls.append(["connect", url, kw]) or Fake()
    )


@pytest.mark.parametrize("cls,sync", [("bounded", "sync=1s"), ("strict", "sync=every")])
def test_the_container_is_pinned_capped_pinned_to_cpus_and_started_with_the_class_setting(monkeypatch, cls, sync):
    calls = []
    _fake_docker(monkeypatch, calls)
    import surreal_common

    e = ds.DocSurreal(cpus="12-15", mem_gb=4, durability=cls)
    e._start("vol1")
    run = next(c for c in calls if c[:2] == ["docker", "run"])
    assert ds.IMAGE in run and run[run.index("--memory") + 1] == "4g" and run[run.index("--cpuset-cpus") + 1] == "12-15"
    assert (
        run[-1] == f"rocksdb:/store/db?{sync}"
        and "-v" in run
        and "vol1:/store" in run
        and "127.0.0.1::8000" in run
        and tl.LABEL in run
        and tl.RUN_LABEL in run
    )
    assert run[run.index(ds.IMAGE) + 1] == "start" and "--no-banner" in run
    assert any(
        c[0] == "connect"
        and c[1] == "ws://127.0.0.1:32768/rpc"
        and c[2] == {"ns": ds.NS, "db": ds.DBNAME, "reply_timeout_s": surreal_common.REPLY_TIMEOUT_S}
        for c in calls
    )


def test_the_volume_is_given_to_the_nonroot_user_and_the_run_copy_keeps_ownership(monkeypatch, tmp_path):
    calls = []
    _fake_docker(monkeypatch, calls)
    e = ds.DocSurreal(mem_gb=4)
    e._prepare_volume("vol1")
    assert any("chown" in c and ds.NONROOT in c and "vol1:/d" in c for c in calls)
    (tmp_path / "store.json").write_text('{"volume": "golden1", "image": "x"}')
    e.open(str(tmp_path), str(tmp_path / "run"), True)
    cp = next(c for c in calls if "cp" in c)
    assert "-a" in cp and "golden1:/from:ro" in cp and e.run_vol in " ".join(cp)
    e.cx = Fake()
    e.close()
    assert any(c[:3] == ["docker", "volume", "rm"] and e.run_vol in c for c in calls) and any(
        c[:3] == ["docker", "rm", "-f"] for c in calls
    )


def test_reads_and_writes_send_the_documented_forms(eng):
    f = eng.cx = eng.db = Fake([])
    R(eng, "D02", {"id": "W1"})
    R(eng, "D03", [{"id": "W2"}, {"id": "W3"}])
    R(eng, "D04a", "W1", "gold", 7)
    R(eng, "D04b", "W1", 1, True)
    R(eng, "D05", "W1", {"id": "k"})
    R(eng, "D06", "W1", 3, "article")
    eng.replace_doc("W1", {"id": "W1", "title": "t"})
    sqls = [c[0] for c in f.calls]
    assert (
        sqls[0] == "INSERT INTO works $doc RETURN NONE"
        and sqls[1] == "INSERT INTO works $docs RETURN NONE"
        and f.calls[1][1]["docs"][1]["id"] == "W3"
    )
    assert all(s.endswith("RETURN NONE") for s in sqls)
    assert (
        f.calls[3][0] == "UPDATE $rid SET authorships[$i].is_corresponding = $v RETURN NONE" and f.calls[3][1]["i"] == 1
    )
    assert (
        "keywords += $kw" in sqls[4]
        and "(cited_by_count ?? 0) + 1" in sqls[4]
        and sqls[5].startswith("UPSERT $rid SET cited_by_count = $c, type = $t")
    )
    assert sqls[6] == "UPDATE $rid CONTENT $doc RETURN NONE" and f.calls[6][1]["rid"].id == "W1"
    # every value is a bound variable: no key or value is spliced into the statement text
    assert not any("W1" in s or "gold" in s for s in sqls)


def test_deletes_count_the_returned_records(eng):
    eng.cx = Fake([{"id": 1}, {"id": 2}, {"id": 3}])
    assert R(eng, "D07a", 2016, "article", 5) == 3 and R(eng, "D07b", "W1") == 3
    assert eng.cx.calls[0][0].endswith("RETURN BEFORE") and eng.cx.calls[0][1] == {"y": 2016, "t": "article", "c": 5}
    eng.cx = Fake([])
    assert R(eng, "D07b", "W1") == 0


def test_d01_converts_the_record_id_to_the_key_and_an_absent_work_is_none(eng):
    doc = {"id": RecordID("works", "https://openalex.org/W1"), "type": "article", "topics": [{"id": "T1"}]}
    for answer in ([doc], doc):  # the client answers a list for a record id; a single record is handled too
        eng.cx = Fake(answer)
        got = R(eng, "D01", "https://openalex.org/W1")
        assert got == {"id": "https://openalex.org/W1", "type": "article", "topics": [{"id": "T1"}]}
        assert data.equal(
            got, {"id": "https://openalex.org/W1", "type": "article", "topics": [{"id": "T1"}], "doi": None}
        )
    eng.cx = Fake([])
    assert R(eng, "D01", "nope") is None


def test_count_and_present_ids(eng):
    eng.cx = Fake([])
    assert eng.count() == 0  # `GROUP ALL` over an empty table answers no row
    eng.cx = Fake([{"n": 20001}])
    assert eng.count() == 20001
    seen = []
    eng.cx = Fake(lambda sql, v: seen.append(len(v["r"])) or [r.id for r in v["r"][:1]])
    assert eng.present_ids([f"W{i}" for i in range(1100)]) == ["W0", "W500", "W1000"] and seen == [500, 500, 100]


def test_read_forms_shape_their_answers(eng):
    eng.cx = Fake([{"id": "W1", "cited_by_count": 9}, {"id": "W2", "cited_by_count": 8}])
    assert R(eng, "D08", "article", 2016) == ["W1", "W2"]
    sql, v = eng.cx.calls[0]
    assert (
        "ORDER BY cited_by_count DESC, id LIMIT 20" in sql
        and "cited_by_count FROM" in sql
        and v == {"t": "article", "y": 2016}
    )  # the ordered field is selected
    eng.cx = Fake([{"id": "W1", "oa_status": "gold"}])
    assert R(eng, "D10", "gold", 2016) == [{"id": "W1", "oa_status": "gold", "cited_by_count": None}]
    assert data.equal(R(eng, "D10", "gold", 2016), [{"id": "W1", "oa_status": "gold"}])
    eng.cx = Fake([{"type": "book", "c": 2, "s": 10, "a": 5.0}])
    assert R(
        eng,
        "D12",
    ) == [{"type": "book", "count": 2, "sum": 10, "avg": 5.0}]
    eng.cx = Fake([{"id": "W1"}])
    assert (
        R(eng, "D11", "T") == ["W1"]
        and "topics.id CONTAINS $t" in eng.cx.calls[0][0]
        and "ORDER BY id LIMIT 100" in eng.cx.calls[0][0]
    )


def test_d13_is_a_half_open_range_on_the_prefix(eng):
    eng.cx = Fake([{"id": "W1"}])
    assert R(eng, "D13", "https://doi.org/10.1016/") == ["W1"]
    sql, v = eng.cx.calls[0]
    assert "ids.doi >= $lo AND ids.doi < $hi" in sql and "starts_with" not in sql
    assert v == {"lo": "https://doi.org/10.1016/", "hi": "https://doi.org/10.10160"}
    assert v["lo"] <= "https://doi.org/10.1016/syn.1" < v["hi"]
    assert not (v["lo"] <= "https://doi.org/10.1017/x" < v["hi"]) and not (
        v["lo"] <= "https://doi.org/10.1015/x" < v["hi"]
    )


def test_count_waits_longer_than_the_clients_30_s_and_the_measured_queries_do_not(eng):
    # 2026-12-12 mini: the load's count of 1M works got no reply within the SDK's 30 s and threw the load away.
    # The count is a verification, so it runs under the SDK's scoped `timeout()`; a measured read must not.
    import contextlib
    import surreal_common

    waits = []

    class Timed(Fake):
        @contextlib.contextmanager
        def timeout(self, seconds):
            waits.append(("enter", seconds))
            yield
            waits.append(("exit", seconds))

        def query(self, sql, vars=None):
            waits.append(("query", sql.split()[0]))
            return super().query(sql, vars)

    eng.cx = Timed([{"n": 1000000}])
    assert eng.count() == 1000000
    assert waits == [
        ("enter", surreal_common.VERIFY_TIMEOUT_S),
        ("query", "SELECT"),
        ("exit", surreal_common.VERIFY_TIMEOUT_S),
    ]
    assert surreal_common.VERIFY_TIMEOUT_S > 30
    waits.clear()
    eng.cx = Timed([])
    R(eng, "D07b", "W1")  # a measured statement: no scoped wait
    assert [w[0] for w in waits] == ["query"]
    # a client with no `timeout()` (the embedded one) is left alone
    eng.cx = Fake([{"n": 3}])
    assert eng.count() == 3


def test_a_reconnect_inside_the_verification_wait_keeps_the_wait_on_the_new_connection():
    import contextlib
    import surreal_common

    log = []

    class Conn:
        def __init__(self, tag, fail):
            self.tag, self.fail = tag, fail

        @contextlib.contextmanager
        def timeout(self, seconds):
            log.append((self.tag, "enter", seconds))
            yield
            log.append((self.tag, "exit", seconds))

        def close(self):
            pass

        def query(self, sql):
            conn = self

            class B:
                def execute(self):
                    if conn.fail:
                        raise ConnectionResetError("no close frame received or sent")
                    log.append((conn.tag, "query"))
                    return [[{"n": 1}]]

            return B()

    conns = iter([Conn(0, True), Conn(1, False)])
    cx = surreal_common.ReconnectingClient(lambda: next(conns))
    with surreal_common.verify_timeout(cx, 900):
        with pytest.raises(ConnectionResetError):  # the call that met the dead socket is not sent again
            cx.query("SELECT count() AS n FROM works GROUP ALL").execute()
        cx.query("SELECT count() AS n FROM works GROUP ALL").execute()
    assert log == [(0, "enter", 900), (1, "enter", 900), (1, "query"), (1, "exit", 900), (0, "exit", 900)]
    assert cx._verify_s is None and cx._verify_cms == []
    # two reconnects: the scopes end in reverse order of entry and none is left behind
    log.clear()
    conns = iter([Conn(0, False), Conn(1, False), Conn(2, False)])
    cx = surreal_common.ReconnectingClient(lambda: next(conns))
    with surreal_common.verify_timeout(cx, 900):
        cx.reconnect()
        cx.reconnect()
    assert log == [
        (0, "enter", 900),
        (1, "enter", 900),
        (2, "enter", 900),
        (2, "exit", 900),
        (1, "exit", 900),
        (0, "exit", 900),
    ]
    assert cx._verify_s is None and cx._verify_cms == []


def test_index_plan_names_the_indexes_of_the_registered_predicates():
    plan = " ".join(ds.DocSurreal().index_plan())
    for needle in (
        "type, publication_year, cited_by_count",
        "FIELDS cited_by_count",
        "open_access.oa_status, publication_year",
        "ids.doi",
        "topics[*].id",
        "starts_with",
    ):
        assert needle in plan, needle
    assert ds.DocSurreal.SCAN_CELLS == {"D15"}  # two conditions on one array element have no index


def test_capability_probes_run_the_statement_and_say_what_it_was(eng):
    # rollback: the count and the work are checked after the cancelled transaction
    state = {"n": 5}
    eng.cx = Fake(lambda sql, v: [{"n": state["n"]}] if "count()" in sql else None)
    eng.d01 = lambda key: {"id": key}
    assert eng.cap_txn_rollback({"id": "W1"}).startswith("BEGIN TRANSACTION; DELETE $rid; CANCEL TRANSACTION;")
    eng.d01 = lambda key: None
    with pytest.raises(RuntimeError, match="survived"):
        eng.cap_txn_rollback({"id": "W1"})
    # join-like: a record link followed with FETCH, the linked record must come back whole
    eng.cx = Fake([{"id": "works:W1", "linked": {"id": "works:W1"}}])
    assert eng.cap_join_like({}).endswith("FETCH linked")
    eng.cx = Fake([{"id": "works:W1", "linked": "works:W1"}])
    with pytest.raises(RuntimeError):
        eng.cap_join_like({})

    # time to live: a parse error is `cannot` (NotImplementedError carries the error text), an accepted statement is not claimed as working
    def parse_error(sql, v):
        raise ValueError("Parse error: Unexpected token `an identifier`, expected Eof\n --> [1:42]")

    eng.cx = Fake(parse_error)
    with pytest.raises(NotImplementedError, match="Parse error"):
        eng.cap_time_to_live({})
    eng.cx = Fake([])
    with pytest.raises(RuntimeError, match="not verified"):
        eng.cap_time_to_live({})
    assert eng.is_syntax_error(ValueError("Parse error: x")) and not eng.is_syntax_error(
        ValueError("connection closed")
    )


CONFLICT = (
    "There was a problem with the key-value store: Transaction conflict: Operation failed. Try again.: Transaction could not check for conflicts for operation "
    "at SequenceNumber 5049342 as the MemTable only contains changes newer than 5049349"
)


def _loadable(monkeypatch, tmp_path, fail_times, exc=None, n=2500):
    """A class whose load runs on a fake client that raises `exc` for the first `fail_times` INSERT statements (no sleep, no container)."""
    calls = []
    _fake_docker(monkeypatch, calls)
    monkeypatch.setattr(ds.time, "sleep", lambda s: calls.append(["sleep", s]))
    sh = tl._sh

    class NoDu:
        stdout = ""

    monkeypatch.setattr(
        tl, "_sh", lambda *a, **kw: NoDu() if "du" in a else sh(*a, **kw)
    )  # the size of the volume is not read here
    monkeypatch.setattr(ds.DocSurreal, "load_files", lambda self, d: ["f"])
    monkeypatch.setattr(ds.data, "iter_docs", lambda files: ((f"W{i}", {"id": f"W{i}"}, "") for i in range(n)))
    e = ds.DocSurreal(cpus="12-15", mem_gb=4)
    state = {"left": fail_times, "stored": 0}

    def answer(sql, vars):
        if sql.startswith("INSERT"):
            if state["left"]:
                state["left"] -= 1
                raise (exc or RuntimeError(CONFLICT))
            state["stored"] += len(vars["docs"])
            return None
        if sql.startswith("SELECT count()"):
            return [{"n": state["stored"]}]
        if sql.startswith("INFO FOR INDEX"):
            return {"building": {"status": "ready"}}
        return None

    import surreal_common

    monkeypatch.setattr(surreal_common, "served_client", lambda url=None, **kw: Fake(answer))
    return e, calls, state


def test_the_conflict_check_matches_only_the_servers_retryable_conflict():
    assert ds.is_transient_conflict(RuntimeError(CONFLICT))
    assert not ds.is_transient_conflict(RuntimeError("Database record `works:W1` already exists"))
    assert not ds.is_transient_conflict(RuntimeError("Parse error: Try again"))
    assert not ds.is_transient_conflict(ConnectionError("no close frame received or sent"))


def test_a_transient_conflict_is_retried_and_counted_on_the_row(monkeypatch, tmp_path):
    e, calls, state = _loadable(monkeypatch, tmp_path, fail_times=3)
    info = e.load("data", str(tmp_path / "store"))
    assert (
        info["load_conflict_retries"] == 3 and info["rows"] == {"works": 2500} and state["stored"] == 2500
    )  # every work stored once
    assert [c[1] for c in calls if c[0] == "sleep"] == [0.5, 1.0, 1.5]


def test_a_clean_load_reports_zero_retries(monkeypatch, tmp_path):
    e, calls, state = _loadable(monkeypatch, tmp_path, fail_times=0)
    assert e.load("data", str(tmp_path / "store"))["load_conflict_retries"] == 0 and not [
        c for c in calls if c[0] == "sleep"
    ]


def test_a_conflict_that_does_not_go_away_fails_the_load_after_the_bound(monkeypatch, tmp_path):
    e, calls, state = _loadable(monkeypatch, tmp_path, fail_times=10**6)
    with pytest.raises(RuntimeError, match="Transaction conflict"):
        e.load("data", str(tmp_path / "store"))
    assert (
        len([c for c in calls if c[0] == "sleep"]) == ds.LOAD_CONFLICT_TRIES - 1
        and state["left"] == 10**6 - ds.LOAD_CONFLICT_TRIES
    )


def test_the_wait_between_conflict_retries_stops_growing(monkeypatch, tmp_path):
    e, calls, state = _loadable(monkeypatch, tmp_path, fail_times=10)
    e.load("data", str(tmp_path / "store"))
    assert [c[1] for c in calls if c[0] == "sleep"] == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 3.5, 3.5, 3.5]


def test_another_error_is_not_retried(monkeypatch, tmp_path):
    e, calls, state = _loadable(
        monkeypatch, tmp_path, fail_times=1, exc=RuntimeError("Database record `works:W1` already exists")
    )
    with pytest.raises(RuntimeError, match="already exists"):
        e.load("data", str(tmp_path / "store"))
    assert not [c for c in calls if c[0] == "sleep"]


def test_an_index_is_built_concurrently_and_polled_until_ready(monkeypatch, eng):
    monkeypatch.setattr(ds.time, "sleep", lambda s: None)
    states = iter(["indexing", "indexing", "ready"])

    def answer(sql, vars):
        if sql.startswith("INFO FOR INDEX"):
            return {"building": {"status": next(states), "initial": 7, "pending": 0}}

    f = eng.cx = Fake(answer)
    assert eng._define_index("ix_cbc", "cited_by_count")["status"] == "ready"
    assert f.calls[0][0] == "DEFINE INDEX ix_cbc ON works FIELDS cited_by_count CONCURRENTLY" and len(f.calls) == 4


def test_a_conflict_on_an_index_statement_is_retried_too(monkeypatch, eng):
    monkeypatch.setattr(ds.time, "sleep", lambda s: None)
    left = {"n": 2}

    def answer(sql, vars):
        if sql.startswith("INFO") and left["n"]:
            left["n"] -= 1
            raise RuntimeError(CONFLICT)
        return {"building": {"status": "ready"}} if sql.startswith("INFO") else None

    eng.cx = Fake(answer)
    eng.load_conflict_retries = 0
    eng._define_index("ix_doi", "ids.doi")
    assert eng.load_conflict_retries == 2


def test_an_index_that_fails_or_never_finishes_stops_the_load(monkeypatch, eng):
    monkeypatch.setattr(ds.time, "sleep", lambda s: None)
    eng.cx = Fake(lambda sql, vars: {"building": {"status": "error", "error": "x"}} if sql.startswith("INFO") else None)
    with pytest.raises(SystemExit, match="ix_a is error"):
        eng._define_index("ix_a", "a")
    clock = iter(range(0, 10**7, ds.INDEX_BUILD_WAIT_S // 3 + 1))
    monkeypatch.setattr(ds.time, "time", lambda: next(clock))
    eng.cx = Fake(lambda sql, vars: {"building": {"status": "indexing"}} if sql.startswith("INFO") else None)
    with pytest.raises(SystemExit, match="ix_b is indexing"):
        eng._define_index("ix_b", "b")


def test_a_failed_load_removes_its_container_and_volume(monkeypatch, tmp_path):
    e, calls, state = _loadable(monkeypatch, tmp_path, fail_times=10**6)
    with pytest.raises(RuntimeError):
        e.load("data", str(tmp_path / "store"))
    assert (
        any(c[:3] == ["docker", "rm", "-f"] for c in calls)
        and any(c[:4] == ["docker", "volume", "rm", "-f"] for c in calls)
        and e.cname is None
    )


def test_the_source_is_neutral_and_has_no_em_dash():
    assert (
        chr(0x2014) not in SRC
        and chr(0x2014) not in COMPARATORS.split("## SurrealDB (served) in the document lanes")[1]
    )
    for word in ("faster than", "slower than", "better than", "worse than", "fastest", "slowest"):
        assert word not in SRC and word not in COMPARATORS.split("## SurrealDB (served) in the document lanes")[1], word
