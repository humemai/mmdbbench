"""Use synthetic inputs so CI does not need to distribute the TPC-H kit."""

from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tpch_streams as streams  # noqa: E402
import table_engine_arangodb as ar  # noqa: E402
import table_engine_surrealdb as sr  # noqa: E402
import table_stream_queries as native  # noqa: E402


def test_reference_files_fail_together(tmp_path):
    answers = tmp_path / "answers"
    draws = tmp_path / "draws"
    with pytest.raises(FileNotFoundError):
        streams.write_references(answers, {}, tmp_path / "missing" / "draws", [])
    assert not answers.exists()
    with pytest.raises(ValueError):
        streams.write_references(answers, {}, draws, [float("nan")])
    assert not answers.exists() and not draws.exists()
    draws.write_text("existing")
    with pytest.raises(FileExistsError):
        streams.write_references(answers, {}, draws, [])
    assert not answers.exists() and draws.read_text() == "existing"
    streams.write_references(answers, {}, None, None)
    assert answers.read_text() == "{}"


def test_draws_are_logged_with_the_sql(tmp_path, monkeypatch):
    def generate(cmd, **kwargs):
        assert cmd[:4] == ["./qgen", "-s", "0.01", "-l"]
        log = Path(cmd[4])
        assert not log.exists()
        log.write_text(f"{cmd[-1]}\t{cmd[5]}\t{cmd[6]}\n")
        return ("select '" + " ".join(cmd[5:]) + "';").encode()

    monkeypatch.setattr(streams.subprocess, "check_output", generate)
    draws = []
    queries = streams.statements(tmp_path, tmp_path, draws=draws)
    assert len(draws) == 88
    assert queries[0][17] == ["select '-d 18'"] and draws[17] == ["-d", "18"]
    assert queries[3][16] == ["select '-r 5 17'"] and draws[3 * 22 + 16] == ["-r", "5"]


def cases(monkeypatch, language):
    # Synthetic streams include distinct Q18 requests with the same empty reply.
    queries = [[[f"select {i},{n}"] for n in range(1, 23)] for i in range(2)]
    draws = []
    requests = []
    translate = getattr(native, language)
    for i in range(2):
        parameters = [
            ["65"],
            ["27", "NICKEL", "AFRICA"],
            ["AUTO", f"1995-03-1{i}"],
            ["1994-12-01"],
            ["EUROPE", "1994-01-01"],
            ["1993-01-01", "0.04", "25"],
            ["GERMANY", "FRANCE"],
            ["JAPAN", "ASIA", "SMALL BRUSHED TIN"],
            ["red"],
            ["1994-03-01"],
            ["JAPAN", "0.0100000000"],
            ["SHIP", "MAIL", "1997-01-01"],
            ["two", "words"],
            ["1995-12-01"],
            ["1994-04-01"],
            ["Brand#11", "SMALL BRUSHED", "2", "3", "4", "5", "6", "7", "8", "9"],
            ["Brand#25", "SM BOX"],
            [str(310 + i)],
            ["Brand#23", "Brand#34", "Brand#12", "8", "15", "26"],
            ["purple", "1993-01-01", "INDIA"],
            ["PERU"],
            ["11", "19", "12", "28", "13", "22", "17"],
        ]
        draws.extend(parameters)
        requests.extend(translate(n, v) for n, v in enumerate(parameters, 1))
    key = streams.digest(queries)
    monkeypatch.setitem(streams.NativeBindings.PARAMS, key, streams.digest(draws))
    monkeypatch.setitem(streams.NativeBindings.REQUESTS, key, {language: streams.digest(requests)})
    return queries, draws


@pytest.mark.parametrize("language", ["aql", "surrealql"])
def test_stream_guard(monkeypatch, language):
    queries, draws = cases(monkeypatch, language)
    bound = streams.NativeBindings(queries, draws, language)
    engine = ar.ArangoEngine() if language == "aql" else sr.SurrealEngine()
    send = Mock(return_value=[])
    monkeypatch.setattr(engine, "aql" if language == "aql" else "_run_surrealql", send)
    for i, stream in enumerate(queries):
        for n, stmts in enumerate(stream, 1):
            for other, invalid in [(1 - i, stmts), (i, [*stmts, "select 1"]), (i, stream[n % 22])]:
                with pytest.raises(ValueError, match="unexpected statements"):
                    engine.run_stream_query(bound, other, n, invalid)
            send.assert_not_called()
            assert engine.run_stream_query(bound, i, n, stmts) == []
            send.assert_called_once()
            if n == 18:
                if language == "aql":
                    assert send.call_args.kwargs == {"quantity": 310 + i}
                else:
                    assert f"sum_qty > {310 + i}" in send.call_args.args[1]
            send.reset_mock()
    with pytest.raises(ValueError, match="parameters"):
        engine.run_query(3, queries[0][2])
    send.assert_not_called()
    with pytest.raises(ValueError, match="unrecognized"):
        streams.NativeBindings(queries[::-1], draws, language)
    with pytest.raises(ValueError, match="parameters"):
        streams.NativeBindings(queries, draws[::-1], language)
    monkeypatch.setattr(native, language, lambda n, values: "constant")
    with pytest.raises(ValueError, match="requests differ"):
        streams.NativeBindings(queries, draws, language)


def test_native_parameters(monkeypatch):
    queries, draws = cases(monkeypatch, "aql")
    bound = streams.NativeBindings(queries, draws, "aql")

    def params(n):
        return bound.request("aql", 0, n, queries[0][n - 1])[1]

    assert params(1)["cutoff"] == "1998-09-27"
    assert params(4)["end"] == "1995-03-01"
    assert (params(6)["low"], params(6)["high"]) == (0.03, 0.05)
    assert params(11)["threshold"] == 0.01
    assert params(19)["high2"] == 36
    params(22)["codes"].clear()
    assert params(22)["codes"] == draws[21]
    with pytest.raises(ValueError):
        bound.request("surrealql", 0, 3, queries[0][2])
    assert native.aql(11, ["JAPAN", "0.0001000000"])[1]["threshold"] == 0.0001
    assert "0.0100000000dec" in native.surrealql(11, draws[10])
    assert "1996-01-01" in native.surrealql(14, draws[13])
    assert native.surrealql(7, ["GERMANY", "FRANCE"]).count("GERMANY") > 0
    assert "FRANCE" in native.surrealql(7, ["GERMANY", "FRANCE"])
    sql = native.surrealql(19, draws[18])
    for lower in (8, 15, 26):
        assert f"q >= {lower} AND q <= {lower + 10}" in sql
