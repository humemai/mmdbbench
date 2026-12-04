"""vector_lane: the two-slot driver, with fake cells that only sleep (humemai/mmdbbench#265). No engine and nothing timed."""
import json
import sys

import pytest

from vector_lane import containers, pair


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    """The cell and the pair driver sweep containers (containers.py); these tests touch no docker."""
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])


def entry():
    return {"round": 1, "pair": "r1p0", "standin": False,
            "a": {"cell": "x/d1", "slot": "A", "data": True}, "b": {"cell": "y/d2", "slot": "B", "data": True}}


def test_the_faster_cell_repeats_until_the_slower_ends(tmp_path):
    log = str(tmp_path / "pairs.jsonl")

    def argv_for(side, role):
        secs = {"a": 0.2, "b": 1.5}[side] if role == "data" else 0.4
        return [sys.executable, "-c", f"import time; time.sleep({secs})"]

    recs = pair.run_pair(entry(), argv_for, log_path=log, gate=lambda: (True, 50.0), taskset=False, poll_s=0.05,
                         read_stat=lambda: "cpu0 1 0 0 1\n")
    data = {r["side"]: r for r in recs if r["role"] == "data"}
    reps = [r for r in recs if r["role"] == "repeat"]
    assert set(data) == {"a", "b"} and all(r["side"] == "a" for r in reps) and len(reps) >= 2
    last_end = max(r["end"] for r in reps)
    assert last_end <= data["b"]["end"] + 0.5                      # the last repeat is stopped when the other ends
    assert abs(data["a"]["start"] - data["b"]["start"]) < 1.0 and recs[0]["start_skew_s"] < 1.0
    assert all(r["gate_passed"] for r in recs)
    logged = [json.loads(x) for x in open(log)]
    assert len(logged) == len(recs) and {"pair", "cell", "slot", "role", "start", "end", "rc"} <= set(logged[0])


def test_each_cell_gets_its_slot_environment_and_cpus(tmp_path):
    out = tmp_path / "env.txt"
    code = ("import os; open(%r, 'a').write(os.environ['VECLANE_SLOT'] + ' ' + os.environ['VECLANE_CPUS'] + ' ' + os.environ['VECLANE_NEIGHBOUR'] + ' ' + os.environ['VECLANE_ROLE'] + chr(10))" % str(out))
    pair.run_pair(entry(), lambda side, role: [sys.executable, "-c", code], gate=lambda: (True, None), taskset=False, poll_s=0.05,
                  read_stat=lambda: "")
    lines = sorted(set(out.read_text().split("\n")) - {""})
    assert "A 0-5 y/d2 data" in lines and "B 6-11 x/d1 data" in lines


def test_verdict_command_reads_rows_and_pair_log_and_skips_stand_in_and_repeat_rows(tmp_path, capsys):
    from vector_lane import __main__ as cli

    def row(mode, rep, role="data", pair=None, f=1.0, cell="pgvector/wiki768", start=100.0):
        arm, ds = cell.split("/")
        return {"backend": arm, "dataset": ds, "mode": mode, "rep": rep, "role": role, "pair": pair, "outcome": "reached",
                "p50_ms": 2.0 * f, "qps": 500.0 / f, "ingest_s": 10.0 * f, "index_s": 20.0 * f, "started_at": start,
                "ended_at": start + 10, "cpus_ok": True, "error": None}
    rows = [row("solo", i, f=1.0 + 0.001 * i) for i in (1, 2, 3)]
    rows += [row("parallel", i, pair=f"r{i}p0", f=1.0 + 0.001 * i) for i in range(1, 6)]
    rows += [row("parallel", 1, role="standin", pair="r9p0", f=9.0), row("parallel", 2, role="repeat", pair="r9p1", f=9.0)]
    plog = []
    for i in range(1, 6):
        p = f"r{i}p0"
        plog += [{"pair": p, "side": "a", "cell": "pgvector/wiki768", "role": "data", "start": 100.0, "end": 110.0,
                  "start_skew_s": 0.1, "foreign_busy_cores": 0.0},
                 {"pair": p, "side": "b", "cell": "duckdb_vss/wiki768", "role": "data", "start": 100.0, "end": 111.0,
                  "start_skew_s": 0.1, "foreign_busy_cores": 0.0}]
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "pairs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plog))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    cell = out["cells"]["pgvector/wiki768"]
    assert cell["n_solo"] == 3 and cell["n_parallel"] == 5 and cell["verdict"] == "PASS"
    assert out["arms"]["pgvector"] == "PASS"


def test_study_script_parses_and_names_every_phase():
    import os
    import subprocess
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vector_lane", "study", "run_ab.sh")
    assert subprocess.run(["bash", "-n", path]).returncode == 0
    text = open(path, encoding="utf-8").read()
    for phase in ("plan)", "smoke)", "solo|anchors)", "pairs-r[1-5])", "verdict)"):
        assert phase in text
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        copy = shutil.copy(path, d)
        res = subprocess.run(["bash", copy], env={"PATH": os.environ["PATH"], "MMDB_DATA": "/nonexistent", "OUT": "bogus",
                                                   "HOME": "/nonexistent-home"}, capture_output=True)
    assert res.returncode == 2 and b"unknown phase" in res.stderr
