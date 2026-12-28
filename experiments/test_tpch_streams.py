"""Small SQL streams exercise the real driver without distributing TPC-H queries or data."""

from contextlib import nullcontext
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tpch_streams as streams  # noqa: E402


class Cell:
    def __init__(self):
        self.budgets = []

    def check(self, pid):
        self.budgets.append(pid)

    def cpu_window(self):
        return nullcontext({"usage_usec": 1})


def fixture(tmp_path, monkeypatch, wrong=False):
    counts = {name: 0 for name in streams.tc.tpch.LOAD_ORDER}
    for name in counts:
        (tmp_path / (name + ".tbl")).touch()
    queries, answers = [], []
    for i in range(4):
        sql, refs = [], []
        for n in streams.NUMBERS:
            value = i * 100 + n
            if n == 15:
                sql.append(
                    [f"create view revenue0 as select {value} as v", "select v from revenue0", "drop view revenue0"]
                )
            else:
                sql.append([f"select {value}"])
            refs.append([[str(value)]])
        queries.append(sql)
        answers.append(refs)
    if wrong:
        answers[1][16] = answers[0][16]
    bundle = dict(rows=counts, queries=queries, answers=answers)
    file = tmp_path / "refs.json"
    file.write_text(json.dumps(bundle))
    monkeypatch.setattr(streams, "DATA", streams.data_hash(tmp_path))
    monkeypatch.setattr(streams, "BUNDLE", streams.digest(bundle))
    return tmp_path, file


@pytest.mark.parametrize("wrong", [False, True])
def test_one_connection_and_correct_answers_per_stream(tmp_path, monkeypatch, wrong):
    cell = Cell()
    (row,) = streams.pilot("sqlite", 2, cell=cell, inputs=fixture(tmp_path, monkeypatch, wrong))
    assert cell.budgets == [None]
    assert row["connections"] == 2
    assert row["planned"] == 44
    assert len(row["queries"]) == 22
    assert row["ok"] is not wrong, row
    if wrong:
        assert row["successful"] == 38 and row["failed"] == 1 and row["unfinished"] == 5
        assert row["queries"][16]["clients"][1]["outcome"] == "error"
        assert row["queries"][17]["clients"][1]["outcome"] == "unfinished"
        assert "Q17 binding 1" in str(row["errors"])
    else:
        assert row["successful"] == 44 and row["final_snapshots_verified"] == 2
        assert all(q["reference_rows"] == [1, 1] for q in row["queries"])


def test_same_template_overlap_ignores_neighbors(tmp_path, monkeypatch):
    suite = streams.Suite(*fixture(tmp_path, monkeypatch), "sqlite")
    trace = [
        dict(key=key, start=start, end=end, late=False, outcome="success")
        for key, start, end in [((0, 1), 1, 3), ((1, 1), 2, 6), ((0, 2), 4, 5), ((1, 2), 7, 8)]
    ]
    report = streams.report(trace, 2, suite)
    assert [r["peak_in_flight"] for r in report[:3]] == [2, 1, 0]


def test_reject_different_inputs_before_loading(tmp_path, monkeypatch):
    data, file = fixture(tmp_path, monkeypatch)
    encoded = file.read_bytes()
    file.write_bytes(encoded.replace(b"select 1", b"select 2"))
    with pytest.raises(ValueError, match="unexpected"):
        streams.Suite(data, file, "sqlite")
    file.write_bytes(encoded)
    (data / "orders.tbl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="unexpected"):
        streams.Suite(data, file, "sqlite")


def test_no_identical_query_substitutions(tmp_path, monkeypatch):
    monkeypatch.setattr(streams.subprocess, "check_output", lambda *a, **k: b"select 1;")
    with pytest.raises(ValueError, match="duplicate Q1"):
        streams.statements(tmp_path, tmp_path)


def test_scale_and_q18_parameters(tmp_path, monkeypatch):
    def generate(cmd, **kwargs):
        assert cmd[:3] == ["./qgen", "-s", "0.01"]
        return ("select '" + " ".join(cmd[3:]) + "';").encode()

    monkeypatch.setattr(streams.subprocess, "check_output", generate)
    queries = streams.statements(tmp_path, tmp_path)
    assert queries[0][17] == ["select '-d 18'"]
    assert queries[3][16] == ["select '-r 5 17'"]
