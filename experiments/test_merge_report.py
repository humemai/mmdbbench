"""The report merge_campaign.py prints: every lane and size with the ArcadeDB engine commit before and after the merge (humemai/mmdbbench#227).

Run with `python -m pytest test_merge_report.py -q` from this directory. Temporary files only: the store is a file in tmp_path.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("BENCH_ENGINE_COMMIT", "abc123def")

import merge_campaign as MC  # noqa: E402

OLD, NEW = "a3a5d12457aa", "c0ffee261bbb"


def _row(lane, scale, backend, commit, ts, rep=1, **kw):
    r = {
        "lane": lane,
        "scale": scale,
        "n_docs": None,
        "workload": "search",
        "backend": backend,
        "rep": rep,
        "ts_utc": ts,
        "run_id": f"{lane}-{scale}-{backend}-{rep}-{ts}",
        "instrument": "2026-11",
    }
    if commit:
        r["engine_commit"] = commit
    r.update(kw)
    return r


def _store(arm_commit, ts):
    """ArcadeDB cells of four lanes (l3s and l3d are rows of the store like any other), and a comparator alone on a fifth."""
    return [
        _row("l3s", "small", "arcadedb_sparse_embedded", arm_commit, ts),
        _row("l3d", "small", "arcadedb_dense_server", arm_commit, ts),
        _row("l3d", "deep10m", "arcadedb_dense_embedded", OLD, "2026-11-01T00:00:00+00:00"),
        _row("lifecycle", "lc10k", "arcadedb_embedded", arm_commit, ts),
        _row("l4", "ts100", "questdb", "", ts),
    ]


def _lines(text):
    """{(lane, size): the rest of its line} of the report."""
    got = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 3 and line.startswith("  ") and parts[0] != "lane":
            got[(parts[0], parts[1])] = " ".join(parts[2:])
    return got


def test_every_lane_and_size_with_arcadedb_rows_shows_the_commit_before_and_after(capsys):
    before = MC.canonicalise(_store(OLD, "2026-11-01T00:00:00+00:00"))
    after = MC.canonicalise(
        _store(OLD, "2026-11-01T00:00:00+00:00")
        + _store(NEW, "2026-12-03T00:00:00+00:00")
        + [_row("restart", "sf1", "arcadedb_graph_server", NEW, "2026-12-03T00:00:00+00:00")]
    )
    MC.report(before, after)
    out = capsys.readouterr().out
    assert "commit BEFORE" in out and "AFTER" in out
    assert _lines(out) == {
        ("l3d", "deep10m"): "a3a5d1245 a3a5d1245",
        ("l3d", "small"): "a3a5d1245 c0ffee261 <-- moved",
        ("l3s", "small"): "a3a5d1245 c0ffee261 <-- moved",
        ("lifecycle", "lc10k"): "a3a5d1245 c0ffee261 <-- moved",
        ("restart", "sf1"): "- c0ffee261 <-- moved",
    }, out
    assert (
        "not in this store" not in out and "2681" not in out and "published tiers" not in out
    )  # the retired layout is gone


def test_a_size_that_holds_two_commits_after_the_merge_names_both(capsys):
    rows = [
        _row("l2", "sf1", "arcadedb_graph_embedded", OLD, "2026-11-01T00:00:00+00:00", rep=1),
        _row("l2", "sf1", "arcadedb_graph_embedded", OLD, "2026-11-01T00:00:00+00:00", rep=2),
    ]
    new = [
        _row("l2", "sf1", "arcadedb_graph_embedded", NEW, "2026-12-03T00:00:00+00:00", rep=1),
        _row("l2", "sf1", "arcadedb_graph_server", "", "2026-12-03T00:00:00+00:00", rep=1),
    ]  # a row with no commit is said, not hidden
    MC.report(MC.canonicalise(rows), MC.canonicalise(rows + new))
    assert _lines(capsys.readouterr().out) == {("l2", "sf1"): "a3a5d1245 a3a5d1245, c0ffee261, no commit <-- moved"}


def test_a_store_with_no_arcadedb_cell_says_so(capsys):
    only = MC.canonicalise([_row("l4", "ts100", "questdb", "", "2026-11-01T00:00:00+00:00")])
    MC.report(only, only)
    assert "no ArcadeDB cell" in capsys.readouterr().out


def test_the_dry_run_prints_the_report_and_writes_nothing(tmp_path, monkeypatch, capsys):
    store, incoming = tmp_path / "runs.jsonl", tmp_path / "incoming.jsonl"
    store.write_text("".join(json.dumps(r) + "\n" for r in _store(OLD, "2026-11-01T00:00:00+00:00")), encoding="utf-8")
    incoming.write_text(
        "".join(json.dumps(r) + "\n" for r in _store(NEW, "2026-12-03T00:00:00+00:00")), encoding="utf-8"
    )
    was = store.read_bytes()
    monkeypatch.setattr(MC, "CANON", str(store))
    monkeypatch.setattr(sys, "argv", ["merge_campaign.py", "--from-file", str(incoming)])
    MC.main()
    out = capsys.readouterr().out
    assert _lines(out.split("new cells")[1])[("l3s", "small")] == "a3a5d1245 c0ffee261 <-- moved", out
    assert store.read_bytes() == was
