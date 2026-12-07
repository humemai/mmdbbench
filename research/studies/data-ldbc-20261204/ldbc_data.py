#!/usr/bin/env python3
"""Data kit for the LDBC SNB and LSQB graph lanes (humemai/mmdbbench#340): fetch the pinned files, verify them, unpack them once and record everything.

Stages (one run): plan (disk check) -> fetch (curl, resumable, per-host limits) -> verify (size, publisher md5, sha256 against pins.tsv, one read pass)
-> scan (one streaming pass per archive: unpack to <data root>/data/<id>, md5 + sha256 + line count of every member, publisher md5 lists compared)
-> report (manifest.json, analysis.txt, pins_found.tsv, members/<id>.tsv.gz). Standard library only. Never run by hand: run_ab.sh starts it on the bulk lane.
The last line printed is `FINAL PASS ...` or `FINAL FAIL ...`. Exit: 0 PASS, 4 a precondition or an integrity check failed.
"""
import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

CHUNK = 1 << 20
LOCK = threading.Lock()
T0 = time.time()
FAILS = []  # integrity failures: one is FINAL FAIL
FINDINGS = []  # figures and notes, never a FAIL


def log(msg):
    with LOCK:
        print(f"[{time.time() - T0:8.1f}s] {msg}", flush=True)


def fail(msg):
    with LOCK:
        FAILS.append(msg)
    log(f"FAIL {msg}")


def finding(msg):
    with LOCK:
        FINDINGS.append(msg)
    log(f"FINDING {msg}")


def env(name, default=None):
    v = os.environ.get(name, default)
    if v is None:
        sys.exit(f"missing setting {name} (config.env)")
    return v


def sha256_file(path, want_md5=True):
    s, m = hashlib.sha256(), hashlib.md5()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            n += len(b)
            s.update(b)
            if want_md5:
                m.update(b)
    return n, m.hexdigest(), s.hexdigest()


def load_pins(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    for r in rows:
        r["bytes"] = int(r["bytes"])
    return rows


def select(pins, label):
    only = [x for x in os.environ.get("LDBC_ONLY", "").split(",") if x]
    groups = set(env("LDBC_GROUPS").split(","))
    out = []
    for p in pins:
        if p["group"] not in groups:
            continue
        if only:
            if p["id"] not in only:
                continue
        elif label == "smoke":
            if p["smoke"] != "1":
                continue
        elif label == "small":
            if p["sf"] != "1":
                continue
        elif label == "large":
            if p["sf"] != "10" and p["group"] != "common":
                continue
        elif label in ("main",):
            pass
        else:
            sys.exit(f"label {label}: a local test label needs LDBC_ONLY")
        out.append(p)
    return out


def fname(p):
    u = p["url"]
    if "/content" in u:
        u = u[: -len("/content")]
    ext = ".zip" if u.endswith(".zip") else ".csv" if u.endswith(".csv") else ".tar.zst"
    return p["id"] + ext


def host_of(url):
    return url.split("/")[2]


HOST_LIMIT = {"datasets.ldbcouncil.org": 3, "repository.surf.nl": 2}
SEMS = {}


def sem_for(host):
    with LOCK:
        if host not in SEMS:
            SEMS[host] = threading.Semaphore(HOST_LIMIT.get(host, 1))
        return SEMS[host]


# ---------------------------------------------------------------- fetch and verify
def curl_get(url, dest, expect):
    part = dest + ".part"
    for attempt in range(1, 7):
        if os.path.exists(part) and attempt > 3:
            os.remove(part)  # three resumes failed: start over (our own .part file)
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have > expect:
            os.remove(part)
        cmd = ["curl", "-fL", "--silent", "--show-error", "--retry", "5", "--retry-all-errors", "--retry-delay", "10",
               "--connect-timeout", "60", "--speed-limit", "2000", "--speed-time", "300", "-C", "-", "-o", part, url]
        t = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True)
        got = os.path.getsize(part) if os.path.exists(part) else 0
        log(f"curl attempt {attempt} rc={r.returncode} {got}/{expect} bytes in {time.time() - t:.0f}s {os.path.basename(dest)} {r.stderr.strip()[:200]}")
        if r.returncode == 0 and got == expect:
            os.replace(part, dest)
            return True
        if got == expect:  # complete although curl complained (416 on resume of a finished part)
            os.replace(part, dest)
            return True
    return False


def head_info(url):
    r = subprocess.run(["curl", "-sIL", "--max-time", "40", url], capture_output=True, text=True)
    info = {}
    for line in r.stdout.splitlines():
        k, _, v = line.partition(":")
        if k.lower() in ("last-modified", "etag", "content-length"):
            info[k.lower()] = v.strip().strip('"')
    return info


def fetch_one(p, dl_dir):
    dest = os.path.join(dl_dir, fname(p))
    p["dest"] = dest
    p["source"] = "download"
    have = os.path.exists(dest) and os.path.getsize(dest) == p["bytes"]
    if not have and p["reuse"]:
        src = os.path.expandvars(p["reuse"])
        if os.path.exists(src) and os.path.getsize(src) == p["bytes"]:
            if os.path.exists(dest):
                os.remove(dest)  # a wrong-size copy of ours
            try:
                os.link(src, dest)
            except OSError:
                shutil.copyfile(src, dest)
            p["source"] = "reused " + src
            have = True
            log(f"reuse {src} -> {dest}")
    if not have:
        if os.path.exists(dest):
            os.remove(dest)
        with sem_for(host_of(p["url"])):
            log(f"get {p['id']} {p['bytes']} bytes from {host_of(p['url'])}")
            ok = curl_get(p["url"], dest, p["bytes"])
        if not ok:
            fail(f"{p['id']}: download failed or wrong size (url {p['url']})")
            return
    else:
        if p["source"] == "download":
            p["source"] = "already in the data root"
    # verify: one read pass for md5 and sha256
    t = time.time()
    n, md5, sha = sha256_file(dest)
    p["obs_bytes"], p["obs_md5"], p["obs_sha256"] = n, md5, sha
    log(f"verify {p['id']}: {n} bytes md5 {md5} sha256 {sha} ({time.time() - t:.0f}s)")
    if n != p["bytes"]:
        fail(f"{p['id']}: {n} bytes, pinned {p['bytes']}")
    if p["md5"] and md5 != p["md5"]:
        fail(f"{p['id']}: md5 {md5}, publisher/pinned {p['md5']}")
    if p["sha256"] and sha != p["sha256"]:
        fail(f"{p['id']}: sha256 {sha}, pinned {p['sha256']}")
    p["status"] = "pinned" if p["sha256"] else "NEW"
    if not p["md5"]:
        finding(f"{p['id']}: the publisher gives no md5 of this file (members are checked against the publisher md5 lists where they exist)")
    try:
        p["headers"] = head_info(p["url"])
    except Exception as e:  # headers are a note, not a check
        p["headers"] = {"error": str(e)[:100]}


# ---------------------------------------------------------------- scan: unpack, hash, count
class LineCounter:
    def __init__(self, gz):
        self.gz = gz
        self.d = zlib.decompressobj(16 + zlib.MAX_WBITS) if gz else None
        self.lines = 0
        self.last = b""
        self.first = b""
        self.size = 0

    def _count(self, b):
        if not b:
            return
        if not self.first or b"\n" not in self.first:
            if len(self.first) < 4096:
                self.first += b[: 4096 - len(self.first)]
        self.size += len(b)
        self.lines += b.count(b"\n")
        self.last = b[-1:]

    def feed(self, chunk):
        if not self.gz:
            self._count(chunk)
            return
        data = chunk
        while data:
            self._count(self.d.decompress(data))
            if self.d.eof:
                data = self.d.unused_data
                self.d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            else:
                data = b""

    def result(self):
        lines = self.lines + (1 if self.size and self.last != b"\n" else 0)
        first = self.first.split(b"\n", 1)[0].decode("utf-8", "replace").rstrip("\r")
        return lines, first


FIELD = re.compile(r"^[:A-Za-z_][A-Za-z0-9_.:()\[\]-]*$")


def looks_like_header(line):
    if not line:
        return False
    fields = [f.strip('"') for f in line.split("|")] if "|" in line else [f.strip('"') for f in line.split(",")]
    return all(FIELD.match(f) for f in fields)


TEXT_EXT = (".csv", ".tsv", ".txt", ".ini", ".properties", ".json", ".md5", ".sql")


def count_kind(name):
    if name.endswith(".gz"):
        return "gz"
    if name.endswith(TEXT_EXT):
        return "text"
    return None


def safe_name(name):
    name = name.lstrip("./") if name.startswith("./") else name
    if name.startswith("/") or ".." in name.split("/"):
        raise ValueError(f"unsafe member name {name!r}")
    return name


def entity_of(path):
    parts = path.split("/")
    base = parts[-1]
    for st in ("initial_snapshot", "inserts", "deletes"):
        if st in parts[:-1]:
            rest = parts[parts.index(st) + 1 : -1]
            if rest and rest[0] in ("dynamic", "static"):
                rest = rest[1:]
            if rest:
                return rest[0]
    if base.startswith("part-") and len(parts) > 1:
        return parts[-2]
    return re.sub(r"(_\d+_\d+)?\.(csv\.gz|csv|tsv|txt)$", "", base)


def stage_of(path):
    for s in ("initial_snapshot", "inserts", "deletes"):
        if f"/{s}/" in "/" + path:
            return s
    return "all"


def scan_tar(p, archive, tmp, md5ref):
    members = []
    proc = subprocess.Popen(["zstd", "-dc", "--long=31", archive], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        tf = tarfile.open(fileobj=proc.stdout, mode="r|")
        for m in tf:
            name = safe_name(m.name)
            if name in ("", "."):
                continue
            dest = os.path.join(tmp, name)
            if m.isdir():
                os.makedirs(dest, exist_ok=True)
                continue
            if not m.isreg():
                raise ValueError(f"member {name!r} is not a regular file or directory (type {m.type!r})")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            members.append(scan_member(tf.extractfile(m), name, dest))
        while proc.stdout.read(CHUNK):
            pass
    finally:
        proc.stdout.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"zstd exited {rc}: {err[:300]}")
    return members


def scan_member(src, name, dest):
    ck = count_kind(name)
    lc = LineCounter(ck == "gz") if ck else None
    s, md = hashlib.sha256(), hashlib.md5()
    n = 0
    with open(dest, "wb") as out:
        while True:
            b = src.read(CHUNK)
            if not b:
                break
            n += len(b)
            out.write(b)
            s.update(b)
            md.update(b)
            if lc:
                lc.feed(b)
    rec = {"path": name, "bytes": n, "md5": md.hexdigest(), "sha256": s.hexdigest(), "lines": "", "header": ""}
    if lc:
        lines, first = lc.result()
        hdr = looks_like_header(first) if lines else False
        rec["lines"] = lines
        rec["header"] = 1 if hdr else 0
    return rec


def scan_zip(p, archive, tmp):
    members = []
    with zipfile.ZipFile(archive) as z:
        for zi in z.infolist():
            name = safe_name(zi.filename)
            if zi.is_dir():
                os.makedirs(os.path.join(tmp, name), exist_ok=True)
                continue
            dest = os.path.join(tmp, name)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(zi) as src:
                members.append(scan_member(src, name, dest))
    return members


def parse_md5_list(text, top):
    ref = {}
    for line in text.splitlines():
        m = re.match(r"^([0-9a-f]{32})\s+\*?(.+)$", line.strip())
        if m:
            ref[m.group(2)] = m.group(1)
    return ref


def read_md5_lists(data_root, pins_by_id):
    """The publisher md5 lists (one text file per scale factor) live in the unpacked md5sums archives."""
    lists = {}
    for pid in ("bi-composite-merged-fk-md5sums", "bi-composite-projected-fk-md5sums", "bi-raw-md5sums"):
        d = os.path.join(data_root, "data", pid)
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if fn.endswith("-md5sum.txt"):
                with open(os.path.join(d, fn), encoding="utf-8", errors="replace") as f:
                    lists[fn[: -len("-md5sum.txt")]] = parse_md5_list(f.read(), fn)
    return lists


def md5_key(pid):
    """bi-sf10-composite-merged-fk -> the list name bi-sf10-composite-merged-fk; bi-sf10-raw -> bi-sf10-raw."""
    return pid if pid.startswith("bi-sf") else None


def rollup(pid, members):
    """Rows per entity and stage; node tables have no underscore in their name, edge tables have one (explicit edge rows only)."""
    out = {}
    for m in members:
        if m["lines"] == "":
            continue
        ent, st = entity_of(m["path"]), stage_of(m["path"])
        rows = m["lines"] - (m["header"] or 0)
        e = out.setdefault((st, ent), {"files": 0, "bytes": 0, "rows": 0})
        e["files"] += 1
        e["bytes"] += m["bytes"]
        e["rows"] += rows
    return out


def kind_of(ent):
    if ent.lower().startswith("updatestream"):
        return "stream"
    return "edge" if "_" in ent.strip("_") else "node"


def totals(roll):
    t = {}
    for (st, ent), e in roll.items():
        k = (st, kind_of(ent))
        t[k] = t.get(k, 0) + e["rows"]
    return t


def scan_one(p, data_root, res_dir, md5lists):
    pid = p["id"]
    final = os.path.join(data_root, "data", pid)
    tmp = final + ".part"
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)  # an earlier failed unpack of ours
    os.makedirs(tmp)
    t = time.time()
    try:
        if p["dest"].endswith(".tar.zst"):
            members = scan_tar(p, p["dest"], tmp, None)
        elif p["dest"].endswith(".zip"):
            members = scan_zip(p, p["dest"], tmp)
        else:
            dest = os.path.join(tmp, os.path.basename(p["url"]))
            with open(p["dest"], "rb") as src:
                members = [scan_member(src, os.path.basename(p["url"]), dest)]
    except Exception as e:
        fail(f"{pid}: unpack failed: {e}")
        return
    p["members"] = members
    nb = sum(m["bytes"] for m in members)
    p["unpacked_bytes"], p["unpacked_files"] = nb, len(members)
    # publisher md5 list of every member
    key = md5_key(pid) if pid.startswith("bi-sf") else None
    if key:
        ref = md5lists.get(key)
        if ref is None:
            fail(f"{pid}: no publisher md5 list found (needs the md5sums archive in the same run)")
        else:
            got = {m["path"]: m["md5"] for m in members}
            bad = [k for k in got if k in ref and ref[k] != got[k]]
            missing = [k for k in ref if k not in got]
            extra = [k for k in got if k not in ref]
            p["md5list"] = {"listed": len(ref), "match": len(got) - len(bad) - len(extra), "differ": len(bad), "listed_not_in_archive": len(missing), "in_archive_not_listed": len(extra)}
            log(f"{pid}: publisher md5 list {p['md5list']}")
            if bad or missing or extra:
                fail(f"{pid}: publisher md5 list: {len(bad)} differ, {len(missing)} missing, {len(extra)} not listed (first: {(bad + missing + extra)[:2]})")
    # sha256 list of the unpacked tree, sha256sum -c format, next to the tree
    with open(final + ".sha256.new", "w") as f:
        for m in sorted(members, key=lambda x: x["path"]):
            f.write(f"{m['sha256']}  {m['path']}\n")
    with gzip.open(os.path.join(res_dir, "members", pid + ".tsv.gz"), "wt") as f:
        f.write("path\tbytes\tmd5\tsha256\tlines\theader\n")
        for m in sorted(members, key=lambda x: x["path"]):
            f.write(f"{m['path']}\t{m['bytes']}\t{m['md5']}\t{m['sha256']}\t{m['lines']}\t{m['header']}\n")
    if pid.startswith(("bi-sf", "lsqb-sf", "v1-sf")) and not pid.endswith("-raw"):
        p["rollup"] = {f"{k[0]}|{k[1]}": v for k, v in rollup(pid, members).items()}
        p["totals"] = {f"{k[0]}|{k[1]}": v for k, v in totals(rollup(pid, members)).items()}
    log(f"scan {pid}: {len(members)} files {nb} bytes in {time.time() - t:.0f}s")
    p["scan_s"] = round(time.time() - t, 1)
    return tmp, final


def commit_tree(p, data_root):
    """Move the finished unpack into place. Only after every check of this id passed."""
    final = os.path.join(data_root, "data", p["id"])
    tmp = final + ".part"
    old = final + ".old"
    if os.path.isdir(old):
        shutil.rmtree(old)
    if os.path.isdir(final):
        os.rename(final, old)
    os.rename(tmp, final)
    os.replace(final + ".sha256.new", final + ".sha256")
    if os.path.isdir(old):
        shutil.rmtree(old)


# ---------------------------------------------------------------- main
def tool_version(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0]
    except Exception as e:
        return f"unknown ({e})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--pins", required=True)
    ap.add_argument("--kit", required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    res = a.out
    os.makedirs(os.path.join(res, "members"), exist_ok=True)
    dl_dir = os.path.join(a.data_root, "dl")
    os.makedirs(dl_dir, exist_ok=True)
    os.makedirs(os.path.join(a.data_root, "data"), exist_ok=True)
    pins = select(load_pins(a.pins), a.label)
    if not pins:
        print("FINAL FAIL no pins selected (precondition)")
        return 4
    # ---- plan: disk
    need_dl = need_x = 0
    for p in pins:
        dest = os.path.join(dl_dir, fname(p))
        present = os.path.exists(dest) and os.path.getsize(dest) == p["bytes"]
        reuse = p["reuse"] and os.path.exists(os.path.expandvars(p["reuse"]))
        if not present and not reuse:
            need_dl += p["bytes"]
        need_x += int(p["bytes"] * float(p["extract_ratio"]))
    free = shutil.disk_usage(a.data_root).free
    need = need_dl + need_x
    min_free = int(float(env("MIN_FREE_GB")) * 1e9)
    log(f"plan label={a.label} files={len(pins)} download={need_dl / 1e9:.2f} GB unpacked(est)={need_x / 1e9:.2f} GB free={free / 1e9:.1f} GB (need 2x {need / 1e9:.1f} GB, at least {min_free / 1e9:.0f} GB)")
    if free < 2 * need or free < min_free:
        print(f"FINAL FAIL not enough free disk on {a.data_root}: {free / 1e9:.1f} GB free, need 2x {need / 1e9:.1f} GB and {min_free / 1e9:.0f} GB (precondition)")
        return 4
    # ---- fetch and verify
    t = time.time()
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(lambda p: fetch_one(p, dl_dir), pins))
    log(f"fetch and verify done in {time.time() - t:.0f}s")
    if FAILS:
        return finish(a, pins, 4)
    # ---- scan: md5sums archives first (the publisher lists), then the rest, largest first
    t = time.time()
    done = []
    first = [p for p in pins if p["id"].endswith("-md5sums")]
    rest = sorted([p for p in pins if not p["id"].endswith("-md5sums")], key=lambda p: -p["bytes"])
    for batch in (first, rest):
        lists = read_md5_lists(a.data_root, {p["id"]: p for p in pins})
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            results = list(ex.map(lambda p: scan_one(p, a.data_root, res, lists), batch))
        for p, r in zip(batch, results):
            if r and not any(f.startswith(p["id"] + ":") for f in FAILS):
                commit_tree(p, a.data_root)
                done.append(p["id"])
        if FAILS:
            break
    log(f"scan done in {time.time() - t:.0f}s; committed {len(done)} of {len(pins)}")
    checks(pins)
    return finish(a, pins, 4 if FAILS else 0)


def checks(pins):
    """Design statements (docs/next-design.md 3.5) that the counts must reproduce for LSQB SF1."""
    by = {p["id"]: p for p in pins}
    exp = {
        "lsqb-sf1-merged-fk": (int(env("EXPECT_LSQB_SF1_NODES")), int(env("EXPECT_LSQB_SF1_EDGES_MERGED"))),
        "lsqb-sf1-projected-fk": (int(env("EXPECT_LSQB_SF1_NODES")), int(env("EXPECT_LSQB_SF1_EDGES_PROJECTED"))),
    }
    for pid, (nodes, edges) in exp.items():
        p = by.get(pid)
        if not p or "totals" not in p:
            continue
        gn, ge = p["totals"].get("all|node", 0), p["totals"].get("all|edge", 0)
        if (gn, ge) != (nodes, edges):
            fail(f"{pid}: counted {gn} nodes and {ge} edge rows, the design page states {nodes} and {edges}")
        else:
            log(f"{pid}: {gn} nodes and {ge} explicit edge rows, as the design page states")


def finish(a, pins, rc):
    res = a.out
    kit = a.kit
    ksha = {}
    for fn in ("ldbc_data.py", "run_ab.sh", "pins.tsv", "config.env"):
        ksha[fn] = sha256_file(os.path.join(kit, fn), False)[2]
    manifest = {
        "kit": "data-ldbc-20261204",
        "issue": "humemai/mmdbbench#340",
        "label": a.label,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "elapsed_s": round(time.time() - T0, 1),
        "host": platform.node(),
        "kernel": platform.platform(),
        "python": sys.version.split()[0],
        "zstd": tool_version(["zstd", "--version"]),
        "curl": tool_version(["curl", "--version"]),
        "tar": tool_version(["tar", "--version"]),
        "kit_sha256": ksha,
        "seed": "none: every file is pre-generated by LDBC and used exactly as published; nothing is generated here, so there is no seed of ours",
        "datagen": {
            "interactive_v1": "SURF record emrpz-a2x43, Datagen 1.0.0",
            "bi_and_interactive_v2_snapshot": "SURF record jvcff-0fq32 (BI), Datagen Spark; version not stated on the record",
            "interactive_v2_update_streams": "SURF record dv8ar-apd97",
            "factor_tables": "SURF record bxcrd-mv733",
            "lsqb": "SURF record 0g90h-rvh36; Datagen Spark, attributes removed; queries and expected output: github.com/ldbc/lsqb commit 3e455f6255cbbf017f0bcb0144b50d3f1b582f58",
        },
        "licence": "LDBC Data set license (2022/03/15) for the data; code Apache-2.0; the licence does not license the words LDBC benchmark for results. Downloaded from the source, never re-hosted.",
        "fails": FAILS,
        "findings": FINDINGS,
        "files": [],
    }
    new = []
    for p in pins:
        e = {k: p.get(k) for k in ("id", "group", "sf", "url", "bytes", "md5", "sha256", "role", "source", "status", "obs_bytes", "obs_md5", "obs_sha256", "headers", "unpacked_bytes", "unpacked_files", "md5list", "totals", "scan_s")}
        e["archive"] = os.path.basename(p["dest"]) if p.get("dest") else None
        manifest["files"].append(e)
        if p.get("status") == "NEW" and p.get("obs_sha256"):
            new.append(p)
    with open(os.path.join(res, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    with open(os.path.join(res, "pins_found.tsv"), "w") as f:
        f.write("id\tbytes\tmd5\tsha256\n")
        for p in new:
            f.write(f"{p['id']}\t{p['obs_bytes']}\t{p['obs_md5']}\t{p['obs_sha256']}\n")
    write_analysis(res, pins, manifest)
    if rc == 0:
        print(f"FINAL PASS label={a.label} files={len(pins)} new_pins={len(new)} (see pins_found.tsv) elapsed={time.time() - T0:.0f}s")
        return 0
    print(f"FINAL FAIL label={a.label} {len(FAILS)} failure(s): {'; '.join(FAILS)[:600]}")
    return 4


def write_analysis(res, pins, manifest):
    L = []
    L.append(f"LDBC SNB and LSQB data kit, label {manifest['label']}, host {manifest['host']}, {manifest['finished']}")
    L.append("")
    L.append("1. Files: pinned size, md5 (publisher), sha256")
    L.append(f"{'id':34} {'bytes':>14} {'md5':5} {'sha256':7} source")
    for p in pins:
        L.append(f"{p['id']:34} {p.get('obs_bytes', 0):>14} {'ok' if p['md5'] else 'none':5} {p.get('status', '?'):7} {p.get('source', '')}")
    L.append("")
    L.append("2. Unpacked trees (rows = lines minus header lines; node tables have no underscore in their name, edge tables have one; explicit edge rows only)")
    L.append(f"{'id':34} {'files':>7} {'unpacked bytes':>15} {'nodes':>13} {'edges':>13}  stage")
    for p in pins:
        if "unpacked_files" not in p:
            continue
        tot = p.get("totals", {})
        stages = sorted({k.split("|")[0] for k in tot})
        if not stages:
            L.append(f"{p['id']:34} {p['unpacked_files']:>7} {p['unpacked_bytes']:>15}")
        for st in stages:
            L.append(f"{p['id']:34} {p['unpacked_files']:>7} {p['unpacked_bytes']:>15} {tot.get(st + '|node', 0):>13} {tot.get(st + '|edge', 0):>13}  {st}")
    L.append("")
    L.append("3. Publisher md5 lists (BI archives): members listed / match / differ / listed but absent / present but not listed")
    for p in pins:
        if "md5list" in p:
            m = p["md5list"]
            L.append(f"{p['id']:34} {m['listed']:>7} {m['match']:>7} {m['differ']:>5} {m['listed_not_in_archive']:>5} {m['in_archive_not_listed']:>5}")
    L.append("")
    L.append("4. Rows per entity (initial snapshot or whole archive), largest 12 per archive")
    for p in pins:
        r = p.get("rollup")
        if not r:
            continue
        L.append(f"-- {p['id']}")
        items = sorted(r.items(), key=lambda kv: -kv[1]["rows"])[:12]
        for k, v in items:
            st, ent = k.split("|", 1)
            L.append(f"   {st:17} {ent:34} {v['files']:>5} files {v['rows']:>14} rows {v['bytes']:>14} bytes")
    L.append("")
    L.append("5. Findings")
    L.extend(["   " + x for x in FINDINGS] or ["   none"])
    L.append("")
    L.append("6. Failures")
    L.extend(["   " + x for x in FAILS] or ["   none"])
    with open(os.path.join(res, "analysis.txt"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    try:
        rc = main()
    except SystemExit:
        raise
    except Exception as e:
        import traceback

        traceback.print_exc()
        print(f"FINAL FAIL {type(e).__name__}: {e}")
        rc = 1
    sys.exit(rc)
