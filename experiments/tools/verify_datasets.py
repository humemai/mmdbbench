"""Verify the public data manifest (datasets/manifest.json) against the sources it names (humemai/mmdbbench#337 to #342).

`datasets/manifest.json` says where every dataset file of the small size comes from, how big it is and what its SHA-256 is. The tests of the
repository read only the files of the repository. This tool reads the network, so a file that was replaced at its source, a link that
rotted, or a generator that stopped being deterministic is seen before a run uses it. Every failure names the file. It needs the standard
library only and no key: every source it reads is public (the Hugging Face dataset is not private and not gated).

    uv run --no-project python experiments/tools/verify_datasets.py [--network-errors warn] urls
        (--network-errors warn: a host that does not answer at all is a warning and the retry is shorter; an HTTP error below 500 and a name that does not resolve are always failures)
        every file with a URL: the server answers, the size it announces is the size in the manifest (a Range request of one byte, so a
        prefix of a 107 GB file is checked without reading it; the last byte of a prefix is asked for as well), the Content-MD5 of the
        host when it sends one equals the host MD5 of the manifest, and the 8-byte header of every vector file says the count and the
        dimension of the manifest (a prefix keeps the header of the whole file)
    uv run --no-project python experiments/tools/verify_datasets.py layout
        no network: the size of every vector file is its header plus count x dimension x width (4 bytes for vectors, 8 for answers)
    uv run --no-project python experiments/tools/verify_datasets.py hash --max-bytes 100000000 [--min-bytes N]
        downloads every whole file in that size range (with --ranges, the two prefix files too, by byte range), reads it once, and compares
        its size, SHA-256 and, where the manifest holds one, its MD5 (the host MD5 of a prefix is of the whole file, so it is not compared)
    uv run --no-project python experiments/tools/verify_datasets.py hf [--hash ids|small|all]
        the Hugging Face dataset humemai/mmdbbench-openalex against datasets/hf-openalex.json: SHA256SUMS has the pinned hash, every
        line equals the hash the Hub itself records for that file (LFS object id) and its size, no file is missing or extra, the folder
        counts and bytes are the pinned ones, and the two id lists have the pinned number of lines. `--hash` also downloads and hashes
        the files of those folders (ids about 104 MB, small 1.5 GB, all 7.7 GB) and counts the works of the small and large files
    uv run --no-project python experiments/tools/verify_datasets.py tsbs --bin DIR --commit-dir TSBSDIR
        regenerates the TSBS data file and the 42 query files with the pinned commit built into DIR, streams every output through a
        hash, and compares bytes, lines and SHA-256 with the manifest. The 10 GB data file is never written to disk
    uv run --no-project python experiments/tools/verify_datasets.py hf-pin
        prints the pin of the live Hugging Face dataset (for the owner, after a deliberate change of that dataset)

TPC-H is not regenerated here: the official kit is behind a registration form with a single-use link and may not be re-hosted (TPC EULA),
so a runner cannot fetch the pinned tool. Its files are checked by the repository tests only (`test_dataset_manifest.py`).

Exit status 0 when every check passed, 1 when any failed (each failure is one line `FAIL <file>: <what>` and a GitHub annotation), 2 on a usage error.
"""

import argparse
import base64
import concurrent.futures as cf
import gzip
import hashlib
import http.client
import io
import json
import os
import re
import shlex
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MANIFEST = os.path.join(REPO, "datasets", "manifest.json")
HF_PIN = os.path.join(REPO, "datasets", "hf-openalex.json")
UA = "mmdbbench-datasets-verify (+https://github.com/humemai/mmdbbench)"
CHUNK = 1 << 20
WORKERS = 4
HF_API = "https://huggingface.co/api/datasets"
HF_PLAIN = {"README.md", ".gitattributes", "SHA256SUMS"}  # files of the repository that SHA256SUMS does not list
WIDTH = {
    "query": 4,
    "base": 4,
    "gt": 8,
}  # bytes per value of a vector file: float32; an answer file holds uint32 ids and float32 scores


NET = {
    "warn": False,
    "tries": 4,
}  # --network-errors warn: a host that does not answer (timeout, reset) is a warning, an HTTP error is still a failure


class Report:
    """Collects the failures and what was checked; one line per failure, one annotation per failure."""

    def __init__(self):
        self.failures = []
        self.warnings = []
        self.checked = {}

    def unreachable(self, name, what, exc=None):
        """A host that did not answer at all (a timeout, a reset). A failure, unless --network-errors warn: one flaky host must not turn a run red.
        A name that no longer resolves is always a failure."""
        if not NET["warn"] or isinstance(getattr(exc, "reason", exc), socket.gaierror):
            return self.fail(name, what)
        self.warnings.append((name, what))
        print(f"WARN {name}: {what}", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::warning title=dataset check::{name}: {what}".replace("\n", " "), flush=True)

    def http_error(self, name, what, exc):
        """An HTTP error is a failure (404, 410, 403: the file is gone or closed). A 429 or a 5xx, after the retries, is the host being down, so it
        is handled as a host that does not answer."""
        if exc.code == 429 or exc.code >= 500:
            return self.unreachable(name, what)
        return self.fail(name, what)

    def fail(self, name, what):
        self.failures.append((name, what))
        print(f"FAIL {name}: {what}", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title=dataset check::{name}: {what}".replace("\n", " "), flush=True)

    def ok(self, kind, n=1):
        self.checked[kind] = self.checked.get(kind, 0) + n

    def finish(self, title):
        rows = "\n".join(f"| {k} | {v} |" for k, v in sorted(self.checked.items()))
        text = f"### {title}\n\n| check | passed |\n|---|---:|\n{rows}\n\nFailures: {len(self.failures)}, warnings (host did not answer): {len(self.warnings)}\n"
        for name, what in self.failures:
            text += f"- `{name}`: {what}\n"
        for name, what in self.warnings:
            text += f"- warning `{name}`: {what}\n"
        print(text)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        return 1 if self.failures else 0


def load_manifest(path=MANIFEST):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def manifest_files(manifest, kinds, hashing=False):
    """Files of the entries that the generic checks read; an entry with `"checked_by": "hf"` (the OpenAlex files) is checked by `hf` against its own listing,
    and one with `"checked_by": "lfs"` (the 32 GB of COLD Cases, whose SHA-256 is the Hub's LFS object id) has its URLs and sizes checked but is never hashed."""
    return [
        (d["id"], f)
        for d in manifest["datasets"]
        if d.get("checked_by") != "hf" and not (hashing and d.get("checked_by") == "lfs")
        for f in d["files"]
        if f["kind"] in kinds
    ]


# ---------------------------------------------------------------------------------------------------------------------- network


def rate_limit_wait(headers):
    """Seconds to wait after an HTTP 429: the `Retry-After` of the host, or the `t=` (seconds until the window resets) of its `RateLimit` header,
    as Hugging Face sends (`"resolvers";r=0;t=43`); 30 s when it says nothing; at most 300 s."""
    ra = headers.get("Retry-After", "")
    if ra.isdigit():
        return min(300, int(ra) + 1)
    m = re.search(r"\bt=(\d+)", headers.get("RateLimit", ""))
    return min(300, int(m.group(1)) + 2) if m else 30


class ErrorReply(OSError):
    """The host answered, but with an error page and not with the file (a status outside 2xx, or a few hundred bytes of JSON or HTML for a
    file of megabytes, as repository.surf.nl does to GitHub's runners). A host that is not serving, so a network error; the message shows what came."""


NETWORK_ERRORS = (
    ErrorReply,
    urllib.error.URLError,
    TimeoutError,
    ConnectionError,
    http.client.IncompleteRead,
)  # RemoteDisconnected is a ConnectionError; BadStatusLine (a malformed answer) is not here and fails


def is_network_error(exc):
    """A host that did not answer or dropped the connection (a refusal, a reset, a timeout, a cut body). A bad answer or a bad body
    (a 200 to a range request, a corrupt gzip stream) is not one: it is a content failure and fails in every mode."""
    if isinstance(
        exc, urllib.error.HTTPError
    ):  # a 5xx or a 429 left after the retries of `opener` is a host that is not serving, not a bad answer
        return exc.code >= 500 or exc.code == 429
    return isinstance(exc, NETWORK_ERRORS)


def opener(url, method="GET", headers=None, tries=None, timeout=30):
    """Open a URL with a retry on a timeout, a reset, a 429 or a 5xx; any other HTTP error is the answer and is raised at once.
    The timeout is per socket operation, so a slow download is fine and a host that stops answering costs at most 4 x 30 s plus the waits."""
    last = None
    tries = tries or NET["tries"]
    limited = 0  # waits for a rate limit do not use up the tries: a limit that resets in 5 minutes is not a dead host
    attempt = 0
    while attempt < tries:
        req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **(headers or {})})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
            last = e
            if e.code == 429 and limited < 6:
                limited += 1
                time.sleep(rate_limit_wait(e.headers))
                continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(min(60, 3 * 2**attempt))
        attempt += 1
    raise last


def probe(url):
    """(total size the server announces for the whole file, or None; status; the Content-MD5 as hex, or None; the first 8 bytes)."""
    with opener(url, headers={"Range": "bytes=0-7"}) as r:
        status = r.status
        head = r.read(8)
        cr = r.headers.get("Content-Range", "")
        m = re.fullmatch(r"bytes 0-\d+/(\d+)", cr)
        if m:
            total = int(m.group(1))
        elif status == 200 and r.headers.get("Content-Length"):
            total = int(r.headers["Content-Length"])
        else:
            total = None
    md5 = None
    try:
        with opener(url, method="HEAD", tries=2) as r:
            raw = r.headers.get("Content-MD5")
            if raw:
                md5 = base64.b64decode(raw).hex()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError):
        pass  # some hosts refuse HEAD (403); the size above came from the range request, and the MD5 is then only the manifest's
    return total, status, md5, head


def last_byte(url, size):
    with opener(url, headers={"Range": f"bytes={size - 1}-{size - 1}"}) as r:
        return r.status, len(r.read(2))


def layout_problems(f):
    """The size of a vector file is 8 + rows x columns x width; a prefix holds `count` rows and its header says more."""
    if "dim" not in f:
        return []
    width = WIDTH[f["role"]]
    want = 8 + f["count"] * f["dim"] * width
    if f["bytes"] != want:
        return [f"manifest says {f['bytes']} bytes, 8 + {f['count']} x {f['dim']} x {width} is {want}"]
    return []


def check_url(rep, f):
    name, url = f["path"], f["url"]
    t = time.time()
    try:
        total, status, md5, head = probe(url)
    except urllib.error.HTTPError as e:
        return rep.http_error(name, f"{url} answers HTTP {e.code}", e)
    except Exception as e:  # noqa: BLE001 - any network failure is a finding for this file, not a crash of the run
        return rep.unreachable(name, f"{url} could not be read ({type(e).__name__}: {e})", e)
    rep.ok("url answers")
    print(f"answered in {time.time() - t:.1f} s: {name}", flush=True)
    whole = f.get("whole_file_bytes") or f["bytes"]
    if total is None:
        rep.ok("size not announced (hash instead)")
    elif total != whole:
        rep.fail(name, f"the host announces {total} bytes for the whole file, the manifest says {whole}")
    else:
        rep.ok("size equals the manifest")
    if f["kind"] == "range":
        try:
            st, n = last_byte(url, f["bytes"])
            if st != 206 or n != 1:
                rep.fail(
                    name,
                    f"a range request for byte {f['bytes'] - 1} (the last byte of the prefix) answered HTTP {st} with {n} bytes",
                )
            else:
                rep.ok("prefix range is satisfiable")
        except Exception as e:  # noqa: BLE001
            rep.fail(name, f"a range request for the last byte of the prefix failed ({type(e).__name__}: {e})")
    host_md5 = f.get("host_md5")
    if md5 is not None and host_md5:
        if md5 != host_md5:
            rep.fail(name, f"the host sends Content-MD5 {md5}, the manifest has host_md5 {host_md5}")
        else:
            rep.ok("host MD5 equals the manifest")
    if "dim" in f:
        if len(head) < 8:
            return rep.fail(name, f"the first 8 bytes could not be read ({len(head)} bytes came)")
        count, dim = struct.unpack("<II", head)
        want = f.get("header_count_on_disk") or f["count"]
        if (count, dim) != (want, f["dim"]):
            rep.fail(name, f"the header says {count} x {dim}, the manifest says {want} x {f['dim']}")
        else:
            rep.ok("vector header equals the manifest")


def cmd_urls(args):
    rep = Report()
    files = manifest_files(load_manifest(), ("download", "range"))
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(lambda f: check_url(rep, f[1]), files))
    return rep.finish(f"Manifest URLs ({len(files)} files)")


def cmd_layout(args):
    rep = Report()
    for _, f in manifest_files(load_manifest(), ("download", "range")):
        for what in layout_problems(f):
            rep.fail(f["path"], what)
        if "dim" in f:
            rep.ok("vector layout")
    return rep.finish("Vector layout")


def stream_hash(url, rng=None, timeout=300):
    """Download once (the byte range `rng` of the file, as `0-N`, when given); return (bytes, sha256 hex, md5 hex, reply), where `reply` is
    (status, content type, the first 200 bytes of the body) for `error_reply`."""
    sha, md5, n = hashlib.sha256(), hashlib.md5(), 0  # noqa: S324 - md5 only compares with the host's own checksum
    with opener(url, headers={"Range": f"bytes={rng}"} if rng else None, timeout=timeout) as r:
        status, ctype, head = r.status, r.headers.get("Content-Type", ""), b""
        if not 200 <= status < 300:
            head = r.read(200)
            raise ErrorReply(reply_text(status, ctype, head, f"HTTP {status} is not a 2xx answer"))
        if rng and status != 206:
            raise RuntimeError(f"the host answered {status} to a range request, not 206")
        while True:
            b = r.read(CHUNK)
            if not b:
                break
            if len(head) < 200:
                head += b[: 200 - len(head)]
            sha.update(b)
            md5.update(b)
            n += len(b)
    return n, sha.hexdigest(), md5.hexdigest(), (status, ctype, head)


ERROR_TYPES = ("text/", "application/json", "application/xml", "application/problem")


def reply_text(status, ctype, head, why):
    return f"{why} (status {status}, content type {ctype or 'none'}, first 200 bytes {head[:200]!r})"


def error_reply(f, n, reply):
    """The message when a download of `n` bytes is an error page and not the file: far smaller than the manifest size (under half) and neither of
    the file's own type (by the extension of its path) nor binary. A full-size download with a wrong size or hash is not one: it is a mismatch."""
    status, ctype, head = reply
    if n * 2 >= f["bytes"]:
        return None
    own_text = f["path"].lower().endswith((".json", ".csv", ".txt", ".html", ".xml", ".md", ".tsv", ".sql"))
    is_text = not any(
        c < 32 and c not in (9, 10, 13) for c in head
    )  # a control byte (NUL first) means binary, whatever the first character is
    looks_text = is_text and (ctype.lower().startswith(ERROR_TYPES) or head.lstrip()[:1] in (b"{", b"<", b"["))
    if own_text or not looks_text:
        return None
    return reply_text(
        status, ctype, head, f"{n} bytes came for a file of {f['bytes']}, an error reply and not the file"
    )


def check_hash(rep, f, timeout=300):
    name = f["path"]
    if NET["warn"]:
        print(f"hashing {name}", flush=True)
    for attempt in range(3):
        try:
            n, sha, md5, reply = stream_hash(f["url"], f.get("range"), timeout=timeout)
            why = error_reply(f, n, reply)
            if why:
                raise ErrorReply(why)
            break
        except urllib.error.HTTPError as e:
            return rep.http_error(name, f"{f['url']} answers HTTP {e.code}", e)
        except Exception as e:  # noqa: BLE001
            if not is_network_error(e):
                return rep.fail(name, f"the download is not what was asked for ({type(e).__name__}: {e})")
            if attempt == 2:
                return rep.unreachable(name, f"the download failed ({type(e).__name__}: {e})", e)
            time.sleep(5)
    if n != f["bytes"]:
        rep.fail(name, f"downloaded {n} bytes, the manifest says {f['bytes']}")
    elif sha != f["sha256"]:
        rep.fail(name, f"SHA-256 is {sha}, the manifest says {f['sha256']}")
    else:
        rep.ok("whole file hashed, SHA-256 equals the manifest")
    for key in ("host_md5", "md5"):
        if key == "host_md5" and f["kind"] == "range":
            continue  # the MD5 the host sends is of the whole file
        if f.get(key) and md5 != f[key]:
            rep.fail(name, f"MD5 is {md5}, the manifest {key} says {f[key]}")
        elif f.get(key):
            rep.ok(f"{key} equals the manifest")


def cmd_hash(args):
    rep = Report()
    kinds = ("download", "range") if args.ranges else ("download",)
    files = [
        f
        for _, f in manifest_files(load_manifest(), kinds, hashing=True)
        if args.min_bytes <= f["bytes"] <= args.max_bytes
    ]
    total = sum(f["bytes"] for f in files)
    print(f"hashing {len(files)} files, {total / 1e6:.1f} MB", flush=True)
    t = time.time()
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(lambda f: check_hash(rep, f, args.timeout), files))
    print(f"took {time.time() - t:.0f} s", flush=True)
    return rep.finish(f"Whole files hashed ({len(files)} files, {total / 1e6:.0f} MB)")


# ---------------------------------------------------------------------------------------------------------------------- Hugging Face


def hf_get(url):
    with opener(url) as r:
        return r.read(), r.headers


def hf_tree(repo):
    """Every file of the dataset with the Hub's own size and LFS object id; the listing is paged by Link headers."""
    url = f"{HF_API}/{repo}/tree/main?recursive=true&limit=1000"
    out = []
    while url:
        body, headers = hf_get(url)
        out += json.loads(body)
        m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get("Link", ""))
        url = m.group(1) if m else None
    return [e for e in out if e["type"] == "file"]


def hf_resolve(repo, path):
    return f"https://huggingface.co/datasets/{repo}/resolve/main/{path}"


def parse_sums(text):
    sums = {}
    for line in text.splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if not m:
            raise ValueError(f"not a sha256sum line: {line!r}")
        sums[m.group(2)] = m.group(1)
    return sums


def hf_pin_of(repo):
    sums_raw, _ = hf_get(hf_resolve(repo, "SHA256SUMS"))
    sums = parse_sums(sums_raw.decode())
    tree = {e["path"]: e for e in hf_tree(repo)}
    folders = {}
    for p in sums:
        top = p.split("/")[0]
        d = folders.setdefault(top, {"files": 0, "bytes": 0})
        d["files"] += 1
        d["bytes"] += tree[p]["size"]
    lines = {}
    for p in ("ids/ids_small.txt.gz", "ids/ids_large.txt.gz"):
        body, _ = hf_get(hf_resolve(repo, p))
        lines[p] = sum(1 for _ in gzip.open(io.BytesIO(body), "rt"))
    return {
        "repo": repo,
        "sha256sums_sha256": hashlib.sha256(sums_raw).hexdigest(),
        "sha256sums_lines": len(sums),
        "folders": folders,
        "id_list_lines": lines,
    }


def count_lines_gz(url):
    """Download once; return (bytes, sha256, lines of the decompressed text) of a gzip file."""
    sha, n, lines = hashlib.sha256(), 0, 0
    dec = zlib.decompressobj(16 + 15)
    with opener(url, timeout=300) as r:
        while True:
            b = r.read(CHUNK)
            if not b:
                break
            sha.update(b)
            n += len(b)
            lines += dec.decompress(b).count(b"\n")
    return n, sha.hexdigest(), lines


def hf_hash_one(rep, repo, path, want):
    for attempt in range(3):
        try:
            n, sha, lines = count_lines_gz(hf_resolve(repo, path))
            break
        except urllib.error.HTTPError as e:
            return rep.http_error(f"hf:{path}", f"download answers HTTP {e.code}", e)
        except Exception as e:  # noqa: BLE001
            if not is_network_error(e):
                return rep.fail(f"hf:{path}", f"the download is not what was asked for ({type(e).__name__}: {e})")
            if attempt == 2:
                return rep.unreachable(f"hf:{path}", f"the download failed ({type(e).__name__}: {e})", e)
            time.sleep(5)
    if sha != want:
        rep.fail(f"hf:{path}", f"downloaded SHA-256 is {sha}, SHA256SUMS says {want}")
    else:
        rep.ok("hf file hashed, equals SHA256SUMS")
    return lines


def check_manifest_against_sums(rep, sums):
    """The entries of datasets/manifest.json that name this dataset hold exactly the files of SHA256SUMS, with its hashes (humemai/mmdbbench#337)."""
    mine = {}
    for d in load_manifest()["datasets"]:
        if d.get("checked_by") == "hf":
            for f in d["files"]:
                mine[f["path"].split("/", 1)[1]] = f
    bad = 0
    for p, f in mine.items():
        if p != "SHA256SUMS" and sums.get(p) != f["sha256"]:
            bad += 1
            rep.fail(f"manifest:{p}", f"the manifest says SHA-256 {f['sha256']}, SHA256SUMS says {sums.get(p)}")
    for p in sums:
        if p not in mine:
            bad += 1
            rep.fail(f"manifest:{p}", "listed in SHA256SUMS but not in datasets/manifest.json")
    if not bad:
        rep.ok("every file of SHA256SUMS is in the manifest with the same SHA-256")


def check_work_totals(rep, lines, paths, pin):
    """The works in the shards of a folder equal the id list, when every selected shard has a count. A shard with none (it did not answer and
    was a warning, or it failed) leaves that folder's total unchecked, and says so."""
    for top, key in (("small/", "ids/ids_small.txt.gz"), ("large/", "ids/ids_large.txt.gz")):
        selected = [p for p in paths if p.startswith(top)]
        missing = [p for p in selected if lines.get(p) is None]
        if missing:
            msg = f"works total not checked: {len(missing)} of {len(selected)} files have no line count"
            rep.warnings.append((f"hf:{top}", msg))
            print(f"WARN hf:{top}: {msg}", flush=True)
        elif selected:
            got_works = sum(lines[p] for p in selected)
            if got_works != pin["id_list_lines"][key]:
                rep.fail(f"hf:{top}", f"the files hold {got_works} works, {key} lists {pin['id_list_lines'][key]}")
            else:
                rep.ok("works in the files equal the id list")


def cmd_hf(args):
    rep = Report()
    with open(HF_PIN, encoding="utf-8") as f:
        pin = json.load(f)
    repo = pin["repo"]
    info = json.loads(hf_get(f"{HF_API}/{repo}")[0])
    if info.get("private") or info.get("gated"):
        rep.fail(
            f"hf:{repo}",
            f"the dataset is private={info.get('private')} gated={info.get('gated')}; it must be public and not gated",
        )
    else:
        rep.ok("hf dataset public and not gated")
    sums_raw, _ = hf_get(hf_resolve(repo, "SHA256SUMS"))
    got = hashlib.sha256(sums_raw).hexdigest()
    if got != pin["sha256sums_sha256"]:
        rep.fail(
            "hf:SHA256SUMS", f"SHA-256 of the file is {got}, datasets/hf-openalex.json pins {pin['sha256sums_sha256']}"
        )
    else:
        rep.ok("SHA256SUMS equals the pin")
    try:
        sums = parse_sums(sums_raw.decode())
    except ValueError as e:
        rep.fail("hf:SHA256SUMS", str(e))
        return rep.finish("Hugging Face dataset")
    if len(sums) != pin["sha256sums_lines"]:
        rep.fail("hf:SHA256SUMS", f"{len(sums)} lines, the pin says {pin['sha256sums_lines']}")
    check_manifest_against_sums(rep, sums)
    tree = {e["path"]: e for e in hf_tree(repo)}
    folders = {}
    for p, sha in sums.items():
        e = tree.get(p)
        if e is None:
            rep.fail(f"hf:{p}", "listed in SHA256SUMS but not in the dataset")
            continue
        lfs = e.get("lfs") or {}
        if lfs.get("oid") != sha:
            rep.fail(f"hf:{p}", f"the Hub records SHA-256 {lfs.get('oid')}, SHA256SUMS says {sha}")
        elif lfs.get("size", e["size"]) != e["size"]:
            rep.fail(f"hf:{p}", "the size of the file and of its LFS object differ")
        else:
            rep.ok("hf file equals SHA256SUMS (Hub record)")
        d = folders.setdefault(p.split("/")[0], {"files": 0, "bytes": 0})
        d["files"] += 1
        d["bytes"] += e["size"]
    for p in tree:
        if p not in sums and p not in HF_PLAIN:
            rep.fail(f"hf:{p}", "in the dataset but not in SHA256SUMS")
    if folders != pin["folders"]:
        for k in sorted(set(folders) | set(pin["folders"])):
            if folders.get(k) != pin["folders"].get(k):
                rep.fail(f"hf:{k}/", f"folder holds {folders.get(k)}, the pin says {pin['folders'].get(k)}")
    else:
        rep.ok("hf folder counts and bytes equal the pin")
    todo = {"ids": ["ids/"], "small": ["ids/", "small/"], "all": ["ids/", "small/", "large/"]}.get(args.hash, [])
    paths = [p for p in sums if any(p.startswith(t) for t in todo)]
    if paths:
        print(f"hashing {len(paths)} files of the dataset", flush=True)
        t = time.time()
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            lines = dict(zip(paths, ex.map(lambda p: hf_hash_one(rep, repo, p, sums[p]), paths)))
        print(f"took {time.time() - t:.0f} s", flush=True)
        for p, want in pin["id_list_lines"].items():
            if lines.get(p) is not None and lines[p] != want:
                rep.fail(f"hf:{p}", f"{lines[p]} ids, the pin says {want}")
            elif lines.get(p) is not None:
                rep.ok("id list line count equals the pin")
        check_work_totals(rep, lines, paths, pin)
    return rep.finish("Hugging Face dataset")


def cmd_hf_pin(args):
    pin = hf_pin_of(load_pin_repo())
    print(json.dumps(pin, indent=2))
    return 0


def load_pin_repo():
    try:
        with open(HF_PIN, encoding="utf-8") as f:
            return json.load(f)["repo"]
    except FileNotFoundError:
        return "humemai/mmdbbench-openalex"


# ---------------------------------------------------------------------------------------------------------------------- TSBS


def run_hashed(argv, cwd):
    """Run a generator and stream its standard output through SHA-256 and a line count; the output is never stored."""
    sha, n, lines, last = hashlib.sha256(), 0, 0, b"\n"
    p = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    while True:
        b = p.stdout.read(CHUNK)
        if not b:
            break
        sha.update(b)
        n += len(b)
        lines += b.count(b"\n")
        last = b[-1:]
    code = p.wait()
    return code, n, sha.hexdigest(), lines + (last != b"\n")  # a last line without a newline is a line


def check_generated(rep, f, bindir):
    argv = shlex.split(f["command"])
    argv[0] = os.path.join(bindir, argv[0])
    try:
        code, n, sha, lines = run_hashed(argv, bindir)
    except OSError as e:
        return rep.fail(f["path"], f"the generator could not be started ({e})")
    if code != 0:
        return rep.fail(f["path"], f"the generator exited {code}")
    if n != f["bytes"]:
        rep.fail(f["path"], f"generated {n} bytes, the manifest says {f['bytes']}")
    elif sha != f["sha256"]:
        rep.fail(f["path"], f"generated SHA-256 {sha}, the manifest says {f['sha256']}")
    elif f.get("rows") is not None and lines != f["rows"]:
        rep.fail(f["path"], f"generated {lines} lines, the manifest says {f['rows']}")
    else:
        rep.ok("regenerated file equals the manifest (bytes, lines, SHA-256)")


def cmd_tsbs(args):
    rep = Report()
    ds = [d for d in load_manifest()["datasets"] if d["id"] == args.id][0]
    pinned = re.search(r"git checkout ([0-9a-f]{40})", " ".join(ds["generate"])).group(1)
    head = subprocess.run(
        ["git", "-C", args.commit_dir, "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    if head != pinned:
        rep.fail("tsbs:commit", f"the tool is built from {head or 'an unknown commit'}, the manifest pins {pinned}")
    else:
        rep.ok("tool commit equals the pin")
    files = ds["files"]
    big = [f for f in files if f["path"].endswith(".lp")]
    small = [f for f in files if not f["path"].endswith(".lp")]
    t = time.time()
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(check_generated, rep, f, args.bin) for f in big + small]
        for fu in futs:
            fu.result()
    print(f"took {time.time() - t:.0f} s", flush=True)
    return rep.finish(f"TSBS regenerated ({len(files)} files)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--network-errors",
        choices=["fail", "warn"],
        default="fail",
        help="a host that does not answer at all (not an HTTP error): fail, or warn with a shorter retry (for pull requests)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("urls").set_defaults(fn=cmd_urls)
    sub.add_parser("layout").set_defaults(fn=cmd_layout)
    h = sub.add_parser("hash")
    h.add_argument("--max-bytes", type=int, required=True)
    h.add_argument(
        "--short-timeout",
        dest="timeout",
        action="store_const",
        const=30,
        default=300,
        help="allow 30 seconds per socket operation instead of 300 for the six-minute CI hash step",
    )
    h.add_argument("--min-bytes", type=int, default=0)
    h.add_argument(
        "--ranges",
        action="store_true",
        help="also the prefix files: only their byte range is downloaded (3 GB and 6 GB)",
    )
    h.set_defaults(fn=cmd_hash)
    g = sub.add_parser("hf")
    g.add_argument("--hash", choices=["none", "ids", "small", "all"], default="none")
    g.set_defaults(fn=cmd_hf)
    sub.add_parser("hf-pin").set_defaults(fn=cmd_hf_pin)
    t = sub.add_parser("tsbs")
    t.add_argument("--bin", required=True, help="directory with the built tsbs_generate_data and tsbs_generate_queries")
    t.add_argument("--commit-dir", required=True, help="the git checkout the tools were built from")
    t.add_argument(
        "--id",
        choices=["tsbs-devops-s100", "tsbs-devops-s1000"],
        default="tsbs-devops-s100",
        help="the manifest entry: the small size (100 hosts) or the large one (1,000 hosts)",
    )
    t.set_defaults(fn=cmd_tsbs)
    args = ap.parse_args(argv)
    NET["warn"] = args.network_errors == "warn"
    NET["tries"] = 2 if NET["warn"] else 4
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
