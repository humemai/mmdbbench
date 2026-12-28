"""Test of verify_datasets.py with a local HTTP server and a fake generator: a wrong size, a wrong hash, a wrong header and a dead link fail and name the file."""

import hashlib
import http.server
import json
import struct
import sys
import threading
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_datasets as V  # noqa: E402

VEC = struct.pack("<II", 3, 2) + b"\x00" * (3 * 2 * 4)  # a 3 x 2 float32 file of 32 bytes
BLOB = b"hello dataset\n" * 100


class Handler(http.server.BaseHTTPRequestHandler):
    files = {"/vec.bin": VEC, "/blob.txt": BLOB}

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = self.files.get(self.path)
        if body is None:
            self.send_error(404)
            return
        rng = self.headers.get("Range")
        if rng:
            a, b = rng.removeprefix("bytes=").split("-")
            a, b = int(a), min(int(b), len(body) - 1)
            part = body[a : b + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{b}/{len(body)}")
        else:
            part = body
            self.send_response(200)
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        self.wfile.write(part)

    def do_HEAD(self):
        self.send_error(403)


@pytest.fixture(scope="module")
def base():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def vec_entry(base, **kw):
    f = {
        "path": "ds/vec.bin",
        "kind": "download",
        "url": base + "/vec.bin",
        "bytes": len(VEC),
        "sha256": hashlib.sha256(VEC).hexdigest(),
        "role": "query",
        "count": 3,
        "dim": 2,
    }
    f.update(kw)
    return f


def blob_entry(base, **kw):
    f = {
        "path": "ds/blob.txt",
        "kind": "download",
        "url": base + "/blob.txt",
        "bytes": len(BLOB),
        "sha256": hashlib.sha256(BLOB).hexdigest(),
        "md5": hashlib.md5(BLOB).hexdigest(),
    }  # noqa: S324
    f.update(kw)
    return f


def run(check, f):
    rep = V.Report()
    check(rep, f)
    return rep


def test_a_correct_entry_passes_every_check(base):
    for check, f in ((V.check_url, vec_entry(base)), (V.check_hash, blob_entry(base)), (V.check_hash, vec_entry(base))):
        assert run(check, f).failures == []


def test_a_wrong_size_names_the_file(base):
    rep = run(V.check_url, vec_entry(base, bytes=33))
    assert [n for n, _ in rep.failures] == ["ds/vec.bin"] and "announces 32" in rep.failures[0][1]


def test_a_wrong_header_names_the_file(base):
    rep = run(V.check_url, vec_entry(base, count=4, bytes=8 + 4 * 2 * 4))
    assert len(rep.failures) >= 1 and all(n == "ds/vec.bin" for n, _ in rep.failures)
    rep = run(V.check_url, vec_entry(base, dim=3))
    assert any("header says 3 x 2" in w for _, w in rep.failures)


def test_a_replaced_file_fails_the_hash_and_names_it(base):
    rep = run(V.check_hash, blob_entry(base, sha256="0" * 64))
    assert [n for n, _ in rep.failures] == ["ds/blob.txt"] and "SHA-256" in rep.failures[0][1]
    rep = run(V.check_hash, blob_entry(base, md5="0" * 32))
    assert [n for n, _ in rep.failures] == ["ds/blob.txt"] and "MD5" in rep.failures[0][1]


def test_a_prefix_is_hashed_by_its_byte_range(base):
    f = blob_entry(
        base, kind="range", range="0-99", bytes=100, sha256=hashlib.sha256(BLOB[:100]).hexdigest(), host_md5="0" * 32
    )
    f.pop("md5")
    assert run(V.check_hash, f).failures == []  # the host MD5 of a prefix is of the whole file and is not compared
    rep = run(V.check_hash, {**f, "sha256": "0" * 64})
    assert [n for n, _ in rep.failures] == ["ds/blob.txt"] and "SHA-256" in rep.failures[0][1]


def test_a_dead_link_names_the_file(base):
    rep = run(V.check_url, blob_entry(base, url=base + "/gone.txt"))
    assert rep.failures == [("ds/blob.txt", f"{base}/gone.txt answers HTTP 404")]
    rep = run(V.check_hash, blob_entry(base, url=base + "/gone.txt"))
    assert "HTTP 404" in rep.failures[0][1]


def test_a_prefix_is_asked_for_its_last_byte(base):
    f = vec_entry(base, kind="range", range="0-31", whole_file_bytes=32, header_count_on_disk=3)
    assert run(V.check_url, f).failures == []
    f = vec_entry(base, kind="range", range="0-63", bytes=64, whole_file_bytes=32, header_count_on_disk=3, count=7)
    assert run(V.check_url, f).failures  # 64 bytes are asked for, the file has 32


def test_layout_is_header_plus_rows_times_width():
    f = {"path": "p", "role": "gt", "count": 5000, "dim": 100, "bytes": 4000008}
    assert V.layout_problems(f) == []
    assert V.layout_problems({**f, "bytes": 4000009})
    assert V.layout_problems({"path": "x", "kind": "download"}) == []


def test_every_vector_file_of_the_manifest_has_its_layout():
    rep = V.Report()
    for _, f in V.manifest_files(V.load_manifest(), ("download", "range")):
        for what in V.layout_problems(f):
            rep.fail(f["path"], what)
    assert rep.failures == []


def test_sha256sums_lines_parse_and_a_bad_line_is_refused():
    assert V.parse_sums(("a" * 64) + "  small/x.gz\n") == {"small/x.gz": "a" * 64}
    with pytest.raises(ValueError):
        V.parse_sums("not a line\n")


def test_the_hugging_face_pin_agrees_with_itself_and_holds_no_secret():
    raw = (HERE.parent.parent / "datasets" / "hf-openalex.json").read_text(encoding="utf-8")
    pin = json.loads(raw)
    assert sum(d["files"] for d in pin["folders"].values()) == pin["sha256sums_lines"]
    assert (
        pin["id_list_lines"]["ids/ids_small.txt.gz"] == 500000
        and pin["id_list_lines"]["ids/ids_large.txt.gz"] == 4000000
    )
    assert pin["folders"]["small"]["files"] == 10 and pin["folders"]["large"]["files"] == 1839
    assert "token" not in raw.lower() and "/home/" not in raw


def test_a_generated_file_is_hashed_as_it_streams_and_a_change_fails(tmp_path):
    gen = tmp_path / "gen"
    gen.write_text("#!/bin/sh\nprintf 'a\\nb\\nc\\n'\n")
    gen.chmod(0o755)
    text = b"a\nb\nc\n"
    f = {
        "path": "ds/out.txt",
        "kind": "generated",
        "command": "gen --x=1",
        "bytes": len(text),
        "sha256": hashlib.sha256(text).hexdigest(),
        "rows": 3,
    }
    assert run(lambda r, f: V.check_generated(r, f, str(tmp_path)), f).failures == []
    noeol = tmp_path / "noeol"
    noeol.write_text("#!/bin/sh\nprintf 'a\\nb'\n")
    noeol.chmod(0o755)
    g = {**f, "command": "noeol", "bytes": 3, "sha256": hashlib.sha256(b"a\nb").hexdigest(), "rows": 2}
    assert (
        run(lambda r, f: V.check_generated(r, f, str(tmp_path)), g).failures == []
    )  # the 42 query files end without a newline
    for change, word in (({"sha256": "0" * 64}, "SHA-256"), ({"bytes": 7}, "bytes"), ({"rows": 4}, "lines")):
        rep = run(lambda r, f: V.check_generated(r, f, str(tmp_path)), {**f, **change})
        assert [n for n, _ in rep.failures] == ["ds/out.txt"] and word in rep.failures[0][1]
    failing = tmp_path / "bad"
    failing.write_text("#!/bin/sh\nexit 3\n")
    failing.chmod(0o755)
    rep = run(lambda r, f: V.check_generated(r, f, str(tmp_path)), {**f, "command": "bad"})
    assert "exited 3" in rep.failures[0][1]


def test_a_host_that_does_not_answer_fails_a_run_and_only_warns_in_the_pull_request_mode(monkeypatch):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    f = {"path": "ds/x.bin", "kind": "download", "url": "http://127.0.0.1:9/x.bin", "bytes": 5, "sha256": "0" * 64}
    for check in (V.check_url, V.check_hash):
        monkeypatch.setitem(V.NET, "warn", False)
        rep = run(check, f)
        assert [n for n, _ in rep.failures] == ["ds/x.bin"] and rep.warnings == []
        monkeypatch.setitem(V.NET, "warn", True)
        rep = run(check, f)
        assert rep.failures == [] and [n for n, _ in rep.warnings] == ["ds/x.bin"]


def test_a_name_that_does_not_resolve_always_fails(monkeypatch):
    monkeypatch.setitem(V.NET, "warn", True)
    rep = V.Report()
    err = V.urllib.error.URLError(V.socket.gaierror(-2, "Name or service not known"))
    rep.unreachable("ds/x.bin", "gone", err)
    assert [n for n, _ in rep.failures] == ["ds/x.bin"] and rep.warnings == []


def test_a_rate_limit_is_waited_out_from_the_hosts_own_header():
    assert V.rate_limit_wait({"Retry-After": "7"}) == 8
    assert V.rate_limit_wait({"RateLimit": '"resolvers";r=0;t=43'}) == 45
    assert V.rate_limit_wait({}) == 30
    assert V.rate_limit_wait({"Retry-After": "99999"}) == 300


def test_an_http_429_is_retried_after_the_wait(base, monkeypatch):
    waits, calls = [], {"n": 0}
    monkeypatch.setattr(V.time, "sleep", waits.append)
    real = V.urllib.request.urlopen

    def flaky(req, timeout=None):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise V.urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "3"}, None)
        return real(req, timeout=timeout)

    monkeypatch.setattr(V.urllib.request, "urlopen", flaky)
    with V.opener(base + "/blob.txt") as r:
        assert r.status == 200
    assert calls["n"] == 3 and waits == [4, 4]


def test_a_5xx_after_the_retries_is_the_host_being_down_and_a_4xx_is_a_failure(monkeypatch):
    err = lambda code: V.urllib.error.HTTPError("u", code, "x", {}, None)  # noqa: E731
    monkeypatch.setitem(V.NET, "warn", True)
    rep = V.Report()
    rep.http_error("a", "504", err(504))
    rep.http_error("b", "429", err(429))
    rep.http_error("c", "404", err(404))
    assert [n for n, _ in rep.warnings] == ["a", "b"] and [n for n, _ in rep.failures] == ["c"]
    monkeypatch.setitem(V.NET, "warn", False)
    rep = V.Report()
    rep.http_error("a", "504", err(504))
    assert [n for n, _ in rep.failures] == ["a"]


def test_short_hash_timeout_reports_a_stalled_file_and_preserves_the_large_job(monkeypatch, capsys):
    waits, timeouts = [], []
    monkeypatch.setattr(V, "NET", V.NET.copy())
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(V, "load_manifest", lambda: {"datasets": [{"id": "ds", "files": [blob_entry("http://x")]}]})
    monkeypatch.setattr(V.time, "sleep", waits.append)

    def stall(req, timeout):
        timeouts.append(timeout)
        raise TimeoutError

    monkeypatch.setattr(V.urllib.request, "urlopen", stall)
    args = ["--network-errors", "warn", "hash", "--max-bytes", "100000000"]
    assert V.main([*args, "--short-timeout"]) == 0
    assert len(timeouts) > 1 and sum(timeouts) + sum(waits) < 6 * 60
    assert "WARN ds/blob.txt" in capsys.readouterr().out
    timeouts.clear()
    assert V.main(args) == 0
    assert set(timeouts) == {300}


def test_a_content_or_protocol_failure_is_fatal_even_with_network_errors_warn(monkeypatch):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    monkeypatch.setitem(V.NET, "warn", True)
    f = {"path": "ds/x.bin", "kind": "range", "range": "0-9", "url": "http://x/x.bin", "bytes": 10, "sha256": "0" * 64}

    def not_206(url, rng=None, timeout=300):
        raise RuntimeError("the host answered 200 to a range request, not 206")

    monkeypatch.setattr(V, "stream_hash", not_206)
    rep = run(V.check_hash, f)
    assert [n for n, _ in rep.failures] == ["ds/x.bin"] and rep.warnings == []

    def corrupt(url):
        raise V.zlib.error("incorrect header check")

    monkeypatch.setattr(V, "count_lines_gz", corrupt)
    monkeypatch.setattr(V, "hf_resolve", lambda repo, p: "http://x/" + p)
    rep = V.Report()
    V.hf_hash_one(rep, "o/r", "ids/a.txt.gz", "0" * 64)
    assert [n for n, _ in rep.failures] == ["hf:ids/a.txt.gz"] and rep.warnings == []


@pytest.mark.parametrize(
    "exc",
    [
        ConnectionResetError("reset"),
        TimeoutError("t"),
        V.http.client.IncompleteRead(b"x"),
        V.urllib.error.URLError(ConnectionRefusedError()),
    ],
)
def test_a_network_failure_is_a_warning_with_network_errors_warn(monkeypatch, exc):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    monkeypatch.setitem(V.NET, "warn", True)
    f = {"path": "ds/x.bin", "kind": "download", "url": "http://x/x.bin", "bytes": 10, "sha256": "0" * 64}

    def boom(url, rng=None, timeout=300):
        raise exc

    monkeypatch.setattr(V, "stream_hash", boom)
    rep = run(V.check_hash, f)
    assert rep.failures == [] and [n for n, _ in rep.warnings] == ["ds/x.bin"]
    assert V.is_network_error(exc)
    assert not V.is_network_error(RuntimeError("x")) and not V.is_network_error(V.zlib.error("x"))
    assert not V.is_network_error(V.http.client.BadStatusLine("NOT-HTTP"))  # a malformed answer fails in every mode
    assert V.is_network_error(V.http.client.RemoteDisconnected("x"))


@pytest.mark.parametrize(
    ("code", "network"), [(503, True), (502, True), (429, True), (404, False), (416, False), (403, False)]
)
def test_an_http_error_is_a_network_error_only_when_the_host_is_not_serving(code, network):
    exc = V.urllib.error.HTTPError("https://example.invalid/x", code, "x", {}, None)
    assert V.is_network_error(exc) is network


def test_a_folder_total_is_compared_only_when_every_shard_has_a_count():
    pin = {"id_list_lines": {"ids/ids_small.txt.gz": 10, "ids/ids_large.txt.gz": 5}}
    rep = V.Report()
    V.check_work_totals(rep, {"small/a": 4, "small/b": None, "large/a": 5}, ["small/a", "small/b", "large/a"], pin)
    assert rep.failures == [] and [n for n, _ in rep.warnings] == ["hf:small/"]
    rep = V.Report()
    V.check_work_totals(rep, {"small/a": 4, "small/b": 5}, ["small/a", "small/b"], pin)
    assert [n for n, _ in rep.failures] == ["hf:small/"]


class ErrorHandler(http.server.BaseHTTPRequestHandler):
    """Answers like repository.surf.nl to a GitHub runner: a short error body in place of the file."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        body, ctype, code = {
            "/json.zst": (b'{"error":"rate limited","retry":"later"}', "application/json", 200),
            "/html.zst": (b"<html><body>Access denied</body></html>", "text/html", 200),
            "/short.zst": (b"\x00" * 20, "application/octet-stream", 200),
            "/full.zst": (b"x" * 400, "application/octet-stream", 200),
        }[self.path]
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def err_base():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ErrorHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def err_entry(base, name, size=1000):
    return {"path": f"ds/{name}", "kind": "download", "url": f"{base}/{name}", "bytes": size, "sha256": "0" * 64}


@pytest.mark.parametrize("name", ["json.zst", "html.zst"])
def test_a_short_error_body_is_a_warning_with_the_reply_shown_and_a_failure_otherwise(err_base, monkeypatch, name):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    f = err_entry(err_base, name)
    monkeypatch.setitem(V.NET, "warn", True)
    rep = run(V.check_hash, f)
    assert rep.failures == [] and [n for n, _ in rep.warnings] == [f["path"]]
    text = rep.warnings[0][1]
    assert "status 200" in text and "first 200 bytes" in text and ("error" in text or "denied" in text)
    assert "content type " + ("application/json" if name == "json.zst" else "text/html") in text
    monkeypatch.setitem(V.NET, "warn", False)
    rep = run(V.check_hash, f)
    assert [n for n, _ in rep.failures] == [f["path"]] and rep.warnings == []


def test_a_non_2xx_reply_that_urllib_does_not_raise_is_a_network_error(monkeypatch):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    monkeypatch.setitem(V.NET, "warn", True)

    class Reply:
        status, headers = 305, {"Content-Type": "text/html"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"<html>proxy page</html>"

    monkeypatch.setattr(V, "opener", lambda *a, **k: Reply())
    f = {"path": "ds/x.zst", "kind": "download", "url": "http://x/x.zst", "bytes": 1000, "sha256": "0" * 64}
    rep = run(V.check_hash, f)
    assert rep.failures == [] and "status 305" in rep.warnings[0][1] and "proxy page" in rep.warnings[0][1]


def test_a_full_size_or_binary_download_with_a_wrong_hash_stays_a_failure(err_base, monkeypatch):
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    monkeypatch.setitem(V.NET, "warn", True)
    full = run(V.check_hash, err_entry(err_base, "full.zst", size=400))  # right size, wrong SHA-256
    assert [n for n, _ in full.failures] == ["ds/full.zst"] and "SHA-256" in full.failures[0][1] and full.warnings == []
    short = run(V.check_hash, err_entry(err_base, "short.zst"))  # short but binary: a truncated file, a mismatch
    assert [n for n, _ in short.failures] == ["ds/short.zst"] and short.warnings == []
    nearly = run(
        V.check_hash, err_entry(err_base, "json.zst", size=60)
    )  # a JSON body of more than half the size is a mismatch
    assert [n for n, _ in nearly.failures] == ["ds/json.zst"] and nearly.warnings == []


def test_a_file_that_is_json_itself_is_not_taken_for_an_error_page():
    f = {"path": "ds/x.json", "bytes": 1000}
    assert V.error_reply(f, 10, (200, "application/json", b"{}")) is None
    assert V.error_reply({"path": "ds/x.zst", "bytes": 1000}, 10, (200, "application/json", b"{}")) is not None


def test_a_binary_body_that_starts_like_json_or_html_is_not_an_error_page():
    f = {"path": "ds/x.zst", "bytes": 1000}
    assert V.error_reply(f, 10, (200, "application/octet-stream", b"{\x00\x01\x02")) is None
    assert V.error_reply(f, 10, (200, "application/octet-stream", b"<\x00\xff")) is None
