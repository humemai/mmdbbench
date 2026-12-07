#!/usr/bin/env python3
"""verify_gz.py MANIFEST OUT.jsonl [--keep-going]: read every file of a manifest with the readers of the study, one JSON row per file (2026-11-12).

Run it as `uv run --no-project --python 3.12 python -I verify_gz.py ...` (stdlib only). MANIFEST is the TSV the Java tools write:
  id  path  engine  arm  kind  expect  exp_len  exp_crc  exp_sha  exp_body        (exp_* are "-" when unknown; expect is ok or fail)
Readers (README.md, section 3): the SYSTEM gzip (`gzip -t`, `gzip -lv`, `gzip -dc` streamed through Python for the length, CRC-32, sha256 and, for export files, the sha256 of the
records = the bytes after the third line), the Python `gzip` module (the same figures), and a member scan with `zlib` (header, deflate end, trailer CRC-32 and size against the
decompressed bytes, trailing bytes, member count). A reader that fails on a file records the error and goes on: whether a failure is the expected result is decided by
summarize.py from the `expect` column, never here. Nothing is decompressed into memory beyond one 4 MiB window.
"""
import gzip
import hashlib
import json
import os
import struct
import subprocess
import sys
import zlib

BLOCK = 1 << 20
WINDOW = 1 << 22
HEADER_LINES = 3


class Records:
    """sha256 of everything after the third newline, plus totals."""

    def __init__(self):
        self.lines = 0
        self.md = hashlib.sha256()
        self.full = hashlib.sha256()
        self.crc = 0
        self.len = 0

    def feed(self, chunk):
        self.len += len(chunk)
        self.crc = zlib.crc32(chunk, self.crc)
        self.full.update(chunk)
        pos = 0
        if self.lines < HEADER_LINES:
            while pos < len(chunk) and self.lines < HEADER_LINES:
                i = chunk.find(b"\n", pos)
                if i < 0:
                    return
                self.lines += 1
                pos = i + 1
        if pos < len(chunk):
            self.md.update(chunk[pos:] if pos else chunk)
            self.lines += chunk.count(b"\n", pos)

    def result(self):
        return {
            "len": self.len,
            "crc32": "%08x" % (self.crc & 0xFFFFFFFF),
            "sha256": self.full.hexdigest(),
            "records_sha256": self.md.hexdigest(),
            "lines": self.lines,
        }


def sys_gzip(path):
    out = {}
    t = subprocess.run(["gzip", "-t", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out["gzip_t_rc"] = t.returncode
    out["gzip_t_err"] = t.stderr.decode("utf-8", "replace").strip()[:300]
    lv = subprocess.run(["gzip", "-lv", path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out["gzip_lv"] = " ".join(lv.stdout.decode("utf-8", "replace").split())[:300]
    rec = Records()
    p = subprocess.Popen(["gzip", "-dc", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    while True:
        chunk = p.stdout.read(BLOCK)
        if not chunk:
            break
        rec.feed(chunk)
    err = p.stderr.read().decode("utf-8", "replace").strip()[:300]
    out["gzip_dc_rc"] = p.wait()
    out["gzip_dc_err"] = err
    out["sys"] = rec.result()
    return out


def py_gzip(path):
    rec = Records()
    err = ""
    try:
        with gzip.open(path, "rb") as f:
            while True:
                chunk = f.read(BLOCK)
                if not chunk:
                    break
                rec.feed(chunk)
    except Exception as e:  # BadGzipFile, EOFError, zlib.error, OSError
        err = "%s: %s" % (type(e).__name__, str(e)[:200])
    r = rec.result()
    r["error"] = err
    return r


def scan(path):
    """Walks the file member by member with zlib: how many members, whether each deflate stream ends and its trailer matches the bytes."""
    res = {"members": 0, "valid": False, "error": "", "trailing": 0, "header_hex": "", "trailer_hex": "", "flg": None, "crc_ok": [], "isize_ok": [], "len": 0, "crc32": ""}
    size = os.path.getsize(path)
    crc_all = 0
    n_all = 0
    with open(path, "rb") as f:
        res["header_hex"] = f.read(10).hex()
        if size >= 8:
            f.seek(-8, 2)
            res["trailer_hex"] = f.read(8).hex()
        f.seek(0)
        rest = b""
        try:
            while True:
                while len(rest) < 10:
                    more = f.read(BLOCK)
                    if not more:
                        break
                    rest += more
                if not rest:
                    break
                if len(rest) < 10 or rest[0] != 0x1F or rest[1] != 0x8B or rest[2] != 8:
                    if res["members"] == 0:
                        raise ValueError("no gzip header")
                    res["trailing"] = len(rest) + (size - f.tell())
                    break
                flg = rest[3]
                if res["flg"] is None:
                    res["flg"] = flg
                if flg != 0:
                    raise ValueError("header flags %d: optional header fields are not parsed by this scan" % flg)
                data = rest[10:]
                d = zlib.decompressobj(-15)
                crc = 0
                n = 0
                while True:
                    out = d.decompress(data, WINDOW)
                    crc = zlib.crc32(out, crc)
                    crc_all = zlib.crc32(out, crc_all)
                    n += len(out)
                    if d.eof:
                        rest = d.unused_data
                        break
                    data = d.unconsumed_tail
                    if data or len(out) == WINDOW:
                        continue
                    data = f.read(BLOCK)
                    if not data:
                        raise EOFError("the deflate stream is not terminated (the file ends inside it)")
                while len(rest) < 8:
                    more = f.read(BLOCK)
                    if not more:
                        raise EOFError("the file ends inside the trailer")
                    rest += more
                tcrc, tisize = struct.unpack("<II", rest[:8])
                rest = rest[8:]
                res["members"] += 1
                res["crc_ok"].append(tcrc == (crc & 0xFFFFFFFF))
                res["isize_ok"].append(tisize == (n & 0xFFFFFFFF))
                n_all += n
        except Exception as e:
            res["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    res["len"] = n_all
    res["crc32"] = "%08x" % (crc_all & 0xFFFFFFFF)
    res["valid"] = (not res["error"]) and res["members"] >= 1 and all(res["crc_ok"]) and all(res["isize_ok"]) and res["trailing"] == 0
    return res


def file_sha(path):
    md = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(BLOCK)
            if not b:
                break
            md.update(b)
    return md.hexdigest()


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    manifest, out = argv[1], argv[2]
    n = 0
    with open(manifest) as m, open(out, "a") as o:
        for line in m:
            line = line.rstrip("\n")
            if not line:
                continue
            c = line.split("\t")
            if len(c) != 10:
                print("bad manifest line (%d columns): %s" % (len(c), line[:120]), file=sys.stderr)
                return 3
            rid, path, engine, arm, kind, expect, exp_len, exp_crc, exp_sha, exp_body = c
            row = {"id": rid, "path": path, "engine": engine, "arm": arm, "kind": kind, "expect": expect, "exp_len": exp_len, "exp_crc": exp_crc, "exp_sha": exp_sha, "exp_body": exp_body}
            if not os.path.exists(path):
                row["missing"] = True
            else:
                row["missing"] = False
                row["bytes"] = os.path.getsize(path)
                row["file_sha256"] = file_sha(path)
                row.update(sys_gzip(path))
                row["py"] = py_gzip(path)
                row["scan"] = scan(path)
            o.write(json.dumps(row, sort_keys=True) + "\n")
            o.flush()
            n += 1
            print("verified %s" % rid, flush=True)
    print("verify_gz: %d files" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
