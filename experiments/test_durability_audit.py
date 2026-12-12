"""Offline tests of the durability audit's parsing and verdict (experiments/durability_audit/audit.py).

No engine runs here: the strace lines are copied in the shape that `strace -f -ttt -y -qq` prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "durability_audit"))
import audit  # noqa: E402
import report  # noqa: E402,F401


def test_parse_fdatasync_with_path():
    ev = audit.parse_line("2383455 1796382432.302731 fdatasync(7</data/db/pg_wal/000000010000000000000001>) = 0\n")
    assert ev["kind"] == "call" and ev["name"] == "fdatasync" and ev["pid"] == 2383455
    assert (
        ev["path"] == "/data/db/pg_wal/000000010000000000000001"
        and ev["ret"] == 0
        and abs(ev["ts"] - 1796382432.302731) < 1e-6
    )


def test_parse_unfinished_and_resumed_count_once():
    lines = [
        "10 100.000001 fsync(5</d/wal> <unfinished ...>",
        '11 100.000002 write(2</dev/null>, "x", 1) = 1',
        "10 100.000900 <... fsync resumed>) = 0",
    ]
    out = audit.summarize(lines, [("w", 99.0, 101.0)])["w"]
    assert out["counts"] == {"fsync": 1} and out["total_sync_calls"] == 1
    assert audit.parse_line(lines[2])["kind"] == "resumed"
    assert audit.parse_line(lines[0])["ret"] is None


def test_open_with_o_dsync_then_writes_count_as_syncs():
    lines = [
        '5 50.0 openat(AT_FDCWD, "/d/wal.log", O_WRONLY|O_CREAT|O_DSYNC, 0644) = 8</d/wal.log>',
        '5 51.0 write(8</d/wal.log>, "abc"..., 3) = 3',
        '5 51.1 pwrite64(8</d/wal.log>, "abc"..., 3, 0) = 3',
        '5 51.2 write(9</d/other>, "abc"..., 3) = 3',
    ]
    out = audit.summarize(lines, [("a", 40.0, 50.5), ("b", 50.5, 60.0)])
    assert out["a"]["dsync_opens"] == 1 and out["a"]["dsync_writes"] == 0
    assert out["b"]["dsync_writes"] == 2 and out["b"]["total_sync_calls"] == 2
    assert out["b"]["dsync_files"] == {"/d/wal.log": 2}


def test_o_sync_is_recognised_and_plain_open_is_not():
    assert audit.parse_line('1 1.0 openat(AT_FDCWD, "/x", O_RDWR|O_SYNC) = 3</x>')["dsync"] is True
    assert audit.parse_line('1 1.0 openat(AT_FDCWD, "/x", O_RDWR|O_CLOEXEC) = 3</x>')["dsync"] is False


def test_relative_open_uses_the_dirfd_path():
    ev = audit.parse_line('1 1.0 openat(4</data/db>, "wal", O_WRONLY|O_DSYNC <unfinished ...>')
    assert ev["dsync"] is True and ev["path"] == "/data/db/wal"


def test_windows_split_by_timestamp_and_group_paths():
    lines = [
        "1 10.0 fdatasync(3</pg_wal/000000010000000000000003>) = 0",
        "1 20.0 fdatasync(3</pg_wal/000000010000000000000003>) = 0",
        "1 20.5 fsync(4</base/16384/2619>) = 0",
        "1 30.0 msync(0x7f0000, 4096, MS_SYNC) = 0",
    ]
    out = audit.summarize(lines, [("idle", 0, 15), ("commits", 15, 25), ("post", 25, 35)])
    assert out["idle"]["total_sync_calls"] == 1
    assert out["commits"]["counts"] == {"fdatasync": 1, "fsync": 1}
    assert list(out["commits"]["synced_files"])[0] == "/pg_wal/N" or "/base/N/N/N" in out["commits"]["synced_files"]
    assert out["post"]["counts"] == {"msync": 1}


def test_non_call_lines_are_ignored():
    for line in ["", "garbage", "1 2.0 +++ exited with 0 +++", "1 2.0 --- SIGCHLD {si_signo=SIGCHLD} ---"]:
        assert audit.parse_line(line) is None


def test_verdict_thresholds():
    assert audit.verdict(1.0)["reading"] == "at least one per commit"
    assert audit.verdict(4.0)["reading"] == "at least one per commit"
    assert audit.verdict(0.001)["reading"].startswith("none")
    assert audit.verdict(0.3)["reading"].startswith("fewer than one")
    # a background rate of 10 calls a second over a 100 second window is 1 call per 1000 commits
    v = audit.verdict(1.0, idle_per_s=10.0, duration_s=100.0, n=1000)
    assert v["background_per_commit"] == 1.0 and v["net_per_commit"] == 0.0 and v["reading"].startswith("fewer")


def test_norm_path():
    assert audit.norm_path("/a/0001/b2") == "/a/N/bN"
    assert audit.norm_path(None) == "?"


def test_registry_is_consistent():
    import engines
    import probes

    for name, spec in {**engines.SERVERS, **engines.EMBEDDED}.items():
        assert name in probes.PROBES, name
        assert spec["variants"], name
        for v in spec["variants"]:
            assert v["cls"] in ("strict", "bounded", "default"), (name, v)
            assert v["how"] and v["name"], (name, v)
    for name, spec in engines.SERVERS.items():
        assert "@sha256:" in spec["image"], name  # every served engine is pinned by digest


def test_report_table_and_summary_cover_a_result_file():
    import report

    rows = [
        {
            "engine": "postgresql",
            "version_pinned": "18.7",
            "variant": "strict",
            "class": "strict",
            "deployment": "server, native under bwrap",
            "calls_per_commit": 1.0,
            "windows": {
                "commits": {
                    "counts": {"fdatasync": 1000},
                    "dsync_writes": 0,
                    "synced_files": {"/data/db/pg_wal/N": {"fdatasync": 1000}},
                    "dsync_files": {},
                }
            },
            "verdict": {
                "reading": "at least one per commit",
                "background_per_commit": 0.0,
                "calls_in_the_2s_after_the_last_commit": 0,
            },
        },
        {
            "engine": "redis",
            "version_pinned": "8.12.0",
            "variant": "default",
            "class": "default",
            "deployment": "server",
            "error": "boom | pipe",
        },
    ]
    t = report.table(rows)
    assert "fdatasync 1000" in t and "`/data/db/pg_wal/N` 1000" in t and "not measured" in t and "boom / pipe" in t
    s = report.summary(rows)
    assert "1.000 (strict)" in s and "| redis |" in s


def test_bounded_tables_of_the_design_are_the_generated_ones():
    """Section 6.6 of the design holds the `bounded` tables that report.py generates from results/ and kill_tests/ (#353): a stale block fails."""
    design = (Path(__file__).resolve().parent.parent / "docs" / "next-design.md").read_text(encoding="utf-8")
    assert design.count(report.BBEGIN) == 1 and design.count(report.BEND) == 1
    block = design.split(report.BBEGIN)[1].split(report.BEND)[0].strip()
    assert block == report.bounded_tables(report.load(), report.load_kills())
    # every engine row names a window and a source, and no window is left empty
    for name, key, setting, rb, window, fits, kill, flag, src in report.BOUNDED:
        assert (
            name
            and setting
            and rb
            and window
            and fits in ("yes", "no", "not verified", "not applicable")
            and kill
            and src
        ), name


def test_result_files_use_the_engine_labels_and_the_registry_names():
    """Every result file is named `<engine>__<variant>.json` after its own keys, the engines are the registry's labels (`arcadedb-jvm`, not the
    name of the deprecated wheel), the classes are `strict`, `bounded` or `default`, and every row of the two report tables finds its result."""
    import json
    import engines

    here = Path(__file__).resolve().parent / "durability_audit"
    registry = set(engines.SERVERS) | set(engines.EMBEDDED)
    assert "arcadedb-jvm" in registry and "arcadedb_embedded" not in registry
    seen = set()
    for f in sorted((here / "results").glob("*__*.json")):
        d = json.loads(f.read_text())
        assert f.name == f"{d['engine']}__{d['variant']}.json", f.name
        assert d["engine"] in registry and d["class"] in ("strict", "bounded", "default"), f.name
        assert "arcadedb_embedded" not in f.read_text(), f.name
        seen.add((d["engine"], d["variant"]))
    for e, sv, dv, *_ in report.DOC:
        assert (e, sv) in seen and (dv is None or (e, dv) in seen), (e, sv, dv)
    for name, key, *_ in report.BOUNDED:
        assert key is None or key == report.NOT_COUNTED or key in seen, (name, key)


def test_the_cratedb_pin_names_the_right_digest():
    import engines

    spec = engines.SERVERS["cratedb"]
    assert "978bd9be" in spec["image"] and spec["version"].startswith("6.4.7") and "e7bded34" not in spec["version"]
    audit_doc = (Path(__file__).resolve().parent.parent / "docs" / "durability-audit.md").read_text(encoding="utf-8")
    assert "lists e7bded34 as 6.4.7" not in audit_doc and "e7bded34...` has the label `6.4.6`" in audit_doc


def test_the_measured_table_of_the_audit_page_is_the_generated_one():
    page = (Path(__file__).resolve().parent.parent / "docs" / "durability-audit.md").read_text(encoding="utf-8")
    assert page.count(report.BEGIN) == 1 and page.count(report.END) == 1
    block = page.split(report.BEGIN)[1].split(report.END)[0].strip()
    rows = report.load()
    assert block == "### Strict setting per engine\n\n" + report.summary(
        rows
    ) + "\n\n### Every measured variant\n\n" + report.table(rows)
