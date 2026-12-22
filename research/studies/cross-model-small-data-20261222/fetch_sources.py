"""Downloads the public source files of the cross-model small set that are missing, and checks every one against its pin in datasets/manifest.json (size and SHA-256).

    python -I fetch_sources.py MANIFEST VECTORS_DIR GRAPH_DIR          fetch what is missing or wrong, then verify all (exit 0 only when every file is the pinned one)
    python -I fetch_sources.py --self-test                             the check rejects a wrong file (no network)

A file is never replaced by a download that fails its checksum: the download goes to NAME.part, is renamed when size and SHA-256 match, and is removed when they do not. A partial NAME.part is resumed by range.
The prefix file is the first bytes of a 45 GB file (HTTP range 0-6144000007), as the manifest says.
"""

import hashlib
import json
import os
import sys
import tempfile
import urllib.request

WANT = (  # (manifest entry id, path in the entry, folder key)
    ("caselaw-aux", "caselaw-aux/caselaw_base_metadata.jsonl", "v"),
    ("caselaw-1536", "caselaw-1536/caselaw_base_prefix1M.bin", "v"),
    ("caselaw-1536", "caselaw-1536/caselaw_query_embeddings.bin", "v"),
    ("caselaw-1536", "caselaw-1536/caselaw_gt_1M.bin", "v"),
    ("courtlistener", "courtlistener/citation-map-2026-09-30.csv.bz2", "g"),
)
UA = {"User-Agent": "mmdbbench-datasets-fetch"}


def sha256_of(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                return h.hexdigest()
            h.update(b)


def is_pinned(path, pin):
    return os.path.isfile(path) and os.path.getsize(path) == pin["bytes"] and sha256_of(path) == pin["sha256"]


def download(pin, dest):
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    headers = dict(UA)
    if pin.get("kind") == "range":
        lo, hi = pin["range"].split("-")
        headers["Range"] = f"bytes={int(lo) + have}-{hi}"
    elif have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(pin["url"], headers=headers)
    with urllib.request.urlopen(req, timeout=120) as r, open(part, "ab") as fh:
        if have and r.status != 206:
            fh.truncate(0)  # the server sent the whole file again
        while True:
            b = r.read(1 << 22)
            if not b:
                break
            fh.write(b)
    if not is_pinned(part, pin):
        os.remove(part)
        raise SystemExit(f"{dest}: the download does not match its pin ({pin['bytes']} bytes, {pin['sha256']}); removed")
    os.replace(part, dest)


def main(argv):
    if argv[:1] == ["--self-test"]:
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "x")
            open(f, "wb").write(b"abc")
            ok = hashlib.sha256(b"abc").hexdigest()
            assert is_pinned(f, {"bytes": 3, "sha256": ok})
            assert not is_pinned(f, {"bytes": 3, "sha256": "0" * 64}) and not is_pinned(f, {"bytes": 4, "sha256": ok})
        print("self-test ok")
        return 0
    manifest, vec, gra = argv
    entries = {d["id"]: d for d in json.load(open(manifest, encoding="utf-8"))["datasets"]}
    bad = 0
    for eid, path, where in WANT:
        pin = [f for f in entries[eid]["files"] if f["path"] == path][0]
        dest = os.path.join(vec if where == "v" else gra, os.path.basename(path))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if is_pinned(dest, pin):
            print(f"present, pinned: {dest} ({pin['bytes']:,} bytes)")
            continue
        if os.path.exists(dest):
            print(f"WRONG FILE (size or SHA-256 differs from the pin), not replaced: {dest}")
            bad = 1
            continue
        print(f"download {pin['url']} -> {dest} ({pin['bytes']:,} bytes)", flush=True)
        download(pin, dest)
        print(f"downloaded, pinned: {dest}")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
