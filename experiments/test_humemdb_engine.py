"""`read_engines` on a HumemDB row: which engine answered the timed reads of a cell (humemai/mmdbbench#1020)."""

import os
import re
import sys
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import humemdb_engine  # noqa: E402

GROUPS = "SELECT grp, count(*), max(amount) FROM big GROUP BY grp ORDER BY grp"


class Eng:
    def __init__(self, cx):
        self.cx = cx

    def script(self, stmts):
        return [self.cx.execute(s).fetchall() for s in stmts][-1]


@pytest.fixture
def eng(tmp_path):
    humemdb = pytest.importorskip("humemdb")
    cx = humemdb.connect(str(tmp_path / "e.db"))
    cx.execute("CREATE TABLE big (id INTEGER PRIMARY KEY, grp INTEGER, amount REAL)")
    cx.execute(
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 200000) "
        "INSERT INTO big (grp, amount) SELECT x % 7, x * 0.5 FROM c"
    )
    engine, why = cx._engine_on_copy("SELECT count(*) FROM big")  # builds the DuckDB copy now, not at some later read
    assert engine == "duckdb", why
    yield Eng(cx)
    cx.close()


@pytest.mark.parametrize("names", [[None], ["sqlite", None], [None, "duckdb"], ["duckdb", "missing"]])
def test_unattributed_reads_leave_the_whole_map_null(names):
    def answer(name):
        return SimpleNamespace() if name == "missing" else SimpleNamespace(engine=name)

    plain = SimpleNamespace(execute=answer, cypher=answer)
    eng = Eng(humemdb_engine.Watched(plain))
    for call, name in zip((eng.cx.execute, eng.cx.cypher), names, strict=False):
        assert call(name) == answer(name)
    row = {}
    humemdb_engine.stop(eng, row)
    assert row == {"read_engines": None}
    assert eng.cx is plain


def test_the_counts_are_what_humemdb_reports(eng):
    plain, row = eng.cx, {}
    humemdb_engine.watch(eng)
    assert len(eng.cx.execute(GROUPS).fetchall()) == 7
    assert eng.cx.execute("SELECT amount FROM big WHERE id = ?", (7,)).fetchall() == [(3.5,)]
    assert eng.cx.cypher("MATCH (b:big) WHERE b.id = $i RETURN b.grp AS g", i=8).data() == [{"g": 1}]
    assert eng.cx.cypher("MATCH (b:big) WHERE b.id = $i RETURN b.grp AS g", {"i": 9}).data() == [{"g": 2}]
    assert not eng.cx.in_transaction  # everything else is the connection's own
    humemdb_engine.stop(eng, row)
    assert row == {"read_engines": {"duckdb": 1, "sqlite": 3}}
    assert eng.cx is plain


def test_a_table_cell_counts_its_timed_executions_and_not_the_cold_one(eng):
    import table_cells as cells

    want, row = eng.cx.execute(GROUPS).fetchall(), {}
    cells.run_olap(eng, {"workload": "q1"}, "suite", {1: {"stmts": [GROUPS]}}, [[str(v) for v in r] for r in want], row)
    assert row["read_engines"] == {"duckdb": row["iters"]}


def test_another_database_gets_no_field():
    import sqlite3

    e, row = Eng(sqlite3.connect(":memory:")), {}
    plain = e.cx
    humemdb_engine.watch(e)
    assert e.cx is plain
    humemdb_engine.stop(e, row)
    humemdb_engine.stop(object(), row)
    assert row == {}


@pytest.mark.parametrize(
    "lane, loops",
    [
        ("table_lanes/table_cells.py", 1),
        ("document_lanes/document_cells.py", 1),
        ("graph_lanes/graph_cells.py", 2),
        ("text_search_lane/text_search_cells.py", 1),
        ("time_series_lane/time_series_cells.py", 1),
        ("cross_model_lane/cross_model_cells.py", 1),
        ("vector_lane/cell.py", 2),
    ],
)
def test_every_lane_watches_its_query_loops(lane, loops):
    src = open(os.path.join(HERE, lane)).read()
    calls = re.findall(r"humemdb_engine\.(watch|stop)\(", src)
    assert calls[: 2 * loops] == ["watch", "stop"] * loops
    # the one more `stop` is for a timed execution that raised: in the envelope the lanes share, and in the vector lane's own
    assert calls[2 * loops :] == (["stop"] if lane in ("table_lanes/table_cells.py", "vector_lane/cell.py") else [])


def test_a_later_stop_keeps_what_was_counted_before_an_error(eng):
    import table_cells as cells

    plain, row, n = eng.cx, {}, []
    script = eng.script

    def fails_third(stmts):
        n.append(1)
        if len(n) == 3:
            raise RuntimeError("stopped")
        return script(stmts)

    want, eng.script = eng.cx.execute(GROUPS).fetchall(), fails_third
    with pytest.raises(RuntimeError):
        cells.run_olap(
            eng, {"workload": "q1"}, "suite", {1: {"stmts": [GROUPS]}}, [[str(v) for v in r] for r in want], row
        )
    humemdb_engine.stop(eng, row)  # as `run_envelope` does
    assert row["read_engines"] == {"duckdb": 1}  # one cold, one timed, then the error
    humemdb_engine.stop(eng, row)
    assert row["read_engines"] == {"duckdb": 1} and eng.cx is plain
