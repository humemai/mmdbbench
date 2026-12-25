"""Offline tests of the strace parser (sync_trace.py). The lines are in the shape that `strace -f -ttt -y -qq` prints."""

import sync_trace


def test_parse_fdatasync_with_path():
    ev = sync_trace.parse_line("2383455 1796382432.302731 fdatasync(7</data/db/pg_wal/000000010000000000000001>) = 0\n")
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
    out = sync_trace.summarize(lines, [("w", 99.0, 101.0)])["w"]
    assert out["counts"] == {"fsync": 1} and out["total_sync_calls"] == 1
    assert sync_trace.parse_line(lines[2])["kind"] == "resumed"
    assert sync_trace.parse_line(lines[0])["ret"] is None


def test_open_with_o_dsync_then_writes_count_as_syncs():
    lines = [
        '5 50.0 openat(AT_FDCWD, "/d/wal.log", O_WRONLY|O_CREAT|O_DSYNC, 0644) = 8</d/wal.log>',
        '5 51.0 write(8</d/wal.log>, "abc"..., 3) = 3',
        '5 51.1 pwrite64(8</d/wal.log>, "abc"..., 3, 0) = 3',
        '5 51.2 write(9</d/other>, "abc"..., 3) = 3',
    ]
    out = sync_trace.summarize(lines, [("a", 40.0, 50.5), ("b", 50.5, 60.0)])
    assert out["a"]["dsync_opens"] == 1 and out["a"]["dsync_writes"] == 0
    assert out["b"]["dsync_writes"] == 2 and out["b"]["total_sync_calls"] == 2
    assert out["b"]["dsync_files"] == {"/d/wal.log": 2}


def test_o_sync_is_recognised_and_plain_open_is_not():
    assert sync_trace.parse_line('1 1.0 openat(AT_FDCWD, "/x", O_RDWR|O_SYNC) = 3</x>')["dsync"] is True
    assert sync_trace.parse_line('1 1.0 openat(AT_FDCWD, "/x", O_RDWR|O_CLOEXEC) = 3</x>')["dsync"] is False


def test_relative_open_uses_the_dirfd_path():
    ev = sync_trace.parse_line('1 1.0 openat(4</data/db>, "wal", O_WRONLY|O_DSYNC <unfinished ...>')
    assert ev["dsync"] is True and ev["path"] == "/data/db/wal"


def test_windows_split_by_timestamp_and_group_paths():
    lines = [
        "1 10.0 fdatasync(3</pg_wal/000000010000000000000003>) = 0",
        "1 20.0 fdatasync(3</pg_wal/000000010000000000000003>) = 0",
        "1 20.5 fsync(4</base/16384/2619>) = 0",
        "1 30.0 msync(0x7f0000, 4096, MS_SYNC) = 0",
    ]
    out = sync_trace.summarize(lines, [("idle", 0, 15), ("commits", 15, 25), ("post", 25, 35)])
    assert out["idle"]["total_sync_calls"] == 1
    assert out["commits"]["counts"] == {"fdatasync": 1, "fsync": 1}
    assert list(out["commits"]["synced_files"])[0] == "/pg_wal/N" or "/base/N/N/N" in out["commits"]["synced_files"]
    assert out["post"]["counts"] == {"msync": 1}


def test_non_call_lines_are_ignored():
    for line in ["", "garbage", "1 2.0 +++ exited with 0 +++", "1 2.0 --- SIGCHLD {si_signo=SIGCHLD} ---"]:
        assert sync_trace.parse_line(line) is None


def test_norm_path():
    assert sync_trace.norm_path("/a/0001/b2") == "/a/N/bN"
    assert sync_trace.norm_path(None) == "?"
