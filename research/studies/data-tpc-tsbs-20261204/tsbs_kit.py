"""TSBS devops data and queries (humemai/mmdbbench#339): the real generators at a pinned commit, built with a pinned Go, run with the registered seed, scale and period.

  python tsbs_kit.py --size smoke|small|large --root DATA_DIR --out RESULT_DIR --work WORK_DIR
Network: the Go tarball (go.dev, sha256 pinned), the TSBS repository (git, commit pinned) and its Go modules (proxy.golang.org, hashes by the repository's go.sum).
Data: tsbs_generate_data --use-case=devops --format=influx, streamed through gzip; the sha256 of the raw stream, of the .gz, the points per measurement are recorded.
Queries: tsbs_generate_queries for the 15 devops types and the 11 formats TSBS has, gob (as the TSBS runners read it) and JSON lines (decoded by zz_dump_queries).
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import tarfile
import time
import urllib.request
from datetime import datetime, timezone

import common as C
from common import say

HERE = os.path.dirname(os.path.abspath(__file__))
TSBS_URL = "https://github.com/timescale/tsbs.git"
TSBS_COMMIT = os.environ["TSBS_COMMIT"]
GO_VERSION = os.environ["GO_VERSION"]
GO_URL = os.environ["GO_URL"]
GO_SHA256 = os.environ["GO_SHA256"]
SEED = int(os.environ["TSBS_SEED"])
START, END, INTERVAL = os.environ["TSBS_START"], os.environ["TSBS_END"], os.environ["TSBS_INTERVAL"]
QUERIES = int(os.environ["TSBS_QUERIES"])
SIZES = {"smoke": int(os.environ["TSBS_SMOKE_SCALE"]), "small": int(os.environ["TSBS_SMALL_SCALE"]), "large": int(os.environ["TSBS_LARGE_SCALE"])}
MEASUREMENTS = ["cpu", "diskio", "disk", "kernel", "mem", "net", "nginx", "postgresl", "redis"]
QUERY_TYPES = ["single-groupby-1-1-1", "single-groupby-1-1-12", "single-groupby-1-8-1", "single-groupby-5-1-1", "single-groupby-5-1-12", "single-groupby-5-8-1", "cpu-max-all-1",
               "cpu-max-all-8", "double-groupby-1", "double-groupby-5", "double-groupby-all", "high-cpu-all", "high-cpu-1", "lastpoint", "groupby-orderby-limit"]
# variant -> (generator --format, extra flags, dumper kind)
VARIANTS = {
    "timescaledb": ("timescaledb", [], "timescaledb"),
    "timescaledb-notags": ("timescaledb", ["--timescale-use-tags=false"], "timescaledb"),
    "timescaledb-nobucket": ("timescaledb", ["--timescale-use-time-bucket=false"], "timescaledb"),
    "clickhouse": ("clickhouse", [], "clickhouse"),
    "cratedb": ("cratedb", [], "cratedb"),
    "influx": ("influx", [], "http"),
    "victoriametrics": ("victoriametrics", [], "http"),
    "questdb": ("questdb", [], "http"),
    "akumuli": ("akumuli", [], "http"),
    "mongo": ("mongo", [], "mongo"),
    "cassandra": ("cassandra", [], "cassandra"),
    "siridb": ("siridb", [], "siridb"),
    "timestream": ("timestream", ["--db-name=benchmark"], "timestream"),
}


def points_expected(scale):
    a = datetime.strptime(START, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    b = datetime.strptime(END, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    steps = int((b - a).total_seconds()) // int(INTERVAL.rstrip("s"))
    return scale * len(MEASUREMENTS) * steps, scale * steps


def ensure_go(work):
    goroot = os.path.join(work, "go")
    gobin = os.path.join(goroot, "bin", "go")
    if os.path.isfile(gobin) and f"go version go{GO_VERSION}" in C.tool_version([gobin, "version"]):
        return goroot
    C.rm_tree(goroot)
    tgz = os.path.join(work, os.path.basename(GO_URL))
    say(f"downloading {GO_URL}")
    urllib.request.urlretrieve(GO_URL, tgz)
    sha = C.sha256_file(tgz)
    if sha != GO_SHA256:
        C.final(False, f"precondition: the Go tarball sha256 is {sha}, pinned {GO_SHA256}", 4)
    with tarfile.open(tgz) as t:
        t.extractall(work, filter="data")
    os.remove(tgz)
    return goroot


def build(work, out):
    goroot = ensure_go(work)
    env = dict(os.environ, GOROOT=goroot, GOPATH=os.path.join(work, "gopath"), GOTOOLCHAIN="local", GOFLAGS="-mod=readonly", CGO_ENABLED="0",
               PATH=os.path.join(goroot, "bin") + os.pathsep + os.environ["PATH"])
    src = os.path.join(work, "tsbs-src")
    if not os.path.isdir(os.path.join(src, ".git")):
        C.rm_tree(src)
        C.run(["git", "clone", "-q", TSBS_URL, src])
    C.run(["git", "-C", src, "checkout", "-q", "--detach", TSBS_COMMIT])
    head = subprocess.run(["git", "-C", src, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    if head != TSBS_COMMIT:
        C.final(False, f"precondition: TSBS HEAD {head} is not the pinned {TSBS_COMMIT}", 4)
    dirty = subprocess.run(["git", "-C", src, "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        C.final(False, f"precondition: the TSBS checkout is modified: {dirty[:200]}", 4)
    dump_dir = os.path.join(src, "cmd", "zz_dump_queries")
    os.makedirs(dump_dir, exist_ok=True)
    shutil.copy(os.path.join(HERE, "zz_dump_queries.go"), os.path.join(dump_dir, "main.go"))
    bindir = os.path.join(work, "bin")
    os.makedirs(bindir, exist_ok=True)
    t0 = time.time()
    C.run([os.path.join(goroot, "bin", "go"), "build", "-trimpath", "-o", bindir + "/", "./cmd/tsbs_generate_data", "./cmd/tsbs_generate_queries", "./cmd/zz_dump_queries"], cwd=src, env=env)
    rec = {"tsbs_url": TSBS_URL, "tsbs_commit": head, "tsbs_licence": "MIT", "go_version": GO_VERSION, "go_url": GO_URL, "go_tarball_sha256": GO_SHA256,
           "go_build_flags": "GOFLAGS=-mod=readonly GOTOOLCHAIN=local CGO_ENABLED=0 go build -trimpath", "go_sum_sha256": C.sha256_file(os.path.join(src, "go.sum")),
           "go_mod_sha256": C.sha256_file(os.path.join(src, "go.mod")), "zz_dump_queries_go_sha256": C.sha256_file(os.path.join(HERE, "zz_dump_queries.go")),
           "build_seconds": round(time.time() - t0, 1), "binaries": {n: C.sha256_file(os.path.join(bindir, n)) for n in ("tsbs_generate_data", "tsbs_generate_queries", "zz_dump_queries")},
           "git_status_untracked": subprocess.run(["git", "-C", src, "status", "--porcelain"], capture_output=True, text=True).stdout.strip()}
    return bindir, rec


def gen_data(bindir, scale, root, name, start=START, end=END, to_file=True):
    """Stream the generator into gzip. Returns the record."""
    cmd = [os.path.join(bindir, "tsbs_generate_data"), "--use-case=devops", f"--seed={SEED}", f"--scale={scale}", f"--timestamp-start={start}", f"--timestamp-end={end}",
           f"--log-interval={INTERVAL}", "--format=influx"]
    gz_path = os.path.join(root, name + ".gz") if to_file else None
    gzp = None
    if to_file:
        os.makedirs(root, exist_ok=True)
        fh = open(gz_path + ".part", "wb")
        gzp = subprocess.Popen(["gzip", "-n", "-6"], stdin=subprocess.PIPE, stdout=fh)
    say("$", " ".join(cmd), "|", "gzip -n -6 >", gz_path)
    t0 = time.time()
    gen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    h = hashlib.sha256()
    raw = lines = 0
    counts = {m: 0 for m in MEASUREMENTS}
    tail = b"\n"
    while True:
        b = gen.stdout.read(1 << 22)
        if not b:
            break
        h.update(b)
        raw += len(b)
        buf = tail + b
        lines += b.count(b"\n")
        for m in MEASUREMENTS:
            pat = b"\n" + m.encode() + b","
            # a match wholly inside the 10 byte tail was already counted in the last chunk (it double counted disk, net, nginx, redis in tsbs-small: 864002 etc.)
            counts[m] += buf.count(pat) - tail.count(pat)
        tail = buf[-10:]  # one byte less than the longest pattern ("\npostgresl,"); shorter patterns can sit wholly in the tail, hence the subtraction above
        if gzp:
            gzp.stdin.write(b)
    err = gen.stderr.read().decode(errors="replace")
    rc = gen.wait()
    if gzp:
        gzp.stdin.close()
        grc = gzp.wait()
        fh.close()
        if grc != 0:
            C.final(False, f"gzip exited {grc}", 4)
    if rc != 0:
        C.final(False, f"tsbs_generate_data exited {rc}: {err[-300:]}", 4)
    rec = {"command": " ".join([os.path.basename(cmd[0])] + cmd[1:]) + " | gzip -n -6", "raw_bytes": raw, "raw_sha256": h.hexdigest(), "points": lines,
           "points_by_measurement": counts, "generator_stderr_tail": err[-300:], "seconds": round(time.time() - t0, 1)}
    if to_file:
        os.replace(gz_path + ".part", gz_path)
        sha, n = C.sha256_file(gz_path, True)
        rec.update({"file": name + ".gz", "gz_bytes": n, "gz_sha256": sha, "gzip": C.tool_version(["gzip", "--version"])})
    return rec


def gen_queries(bindir, scale, qroot, nq):
    res = {}
    for var, (fmt, extra, kind) in VARIANTS.items():
        d = os.path.join(qroot, var)
        os.makedirs(d, exist_ok=True)
        for qt in QUERY_TYPES:
            base = os.path.join(d, qt)
            cmd = [os.path.join(bindir, "tsbs_generate_queries"), "--use-case=devops", f"--seed={SEED}", f"--scale={scale}", f"--timestamp-start={START}", f"--timestamp-end={END}",
                   f"--queries={nq}", f"--query-type={qt}", f"--format={fmt}", f"--file={base}.gob"] + extra
            r = subprocess.run(cmd, capture_output=True, text=True)
            rec = {"rc": r.returncode, "command": " ".join([os.path.basename(cmd[0])] + cmd[1:])}
            if r.returncode != 0 or not os.path.isfile(base + ".gob") or os.path.getsize(base + ".gob") == 0:
                rec["outcome"] = "generator has no query text for this type"
                rec["stderr_tail"] = r.stderr.strip().splitlines()[-3:] if r.stderr.strip() else []
                if os.path.exists(base + ".gob"):
                    os.remove(base + ".gob")
            else:
                rec["outcome"] = "ok"
                rec["gob_sha256"] = C.sha256_file(base + ".gob")
                d2 = subprocess.run([os.path.join(bindir, "zz_dump_queries"), kind], stdin=open(base + ".gob", "rb"), capture_output=True)
                if d2.returncode == 0:
                    with open(base + ".jsonl", "wb") as f:
                        f.write(d2.stdout)
                    rec["jsonl_sha256"] = C.sha256_file(base + ".jsonl")
                    rec["queries"] = d2.stdout.count(b"\n")
                else:
                    rec["jsonl_error"] = d2.stderr.decode(errors="replace")[-200:]
            res[f"{var}/{qt}"] = rec
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", required=True, choices=list(SIZES))
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--est-bytes", type=int, required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.work, exist_ok=True)
    C.need_free(a.root if os.path.isdir(a.root) else os.path.dirname(a.root.rstrip("/")) or ".", a.est_bytes, 2.0)
    scale = SIZES[a.size]
    res = {"stage": "tsbs", "size": a.size, "scale": scale, "seed": SEED, "start": START, "end_exclusive": END, "interval": INTERVAL, "env": C.env_record()}
    bindir, brec = build(a.work, a.out)
    res["build"] = brec
    # determinism on a tiny run: the same command twice gives the same bytes
    d1 = gen_data(bindir, 10, a.root, "determinism", end="2026-01-01T01:00:00Z", to_file=False)
    d2 = gen_data(bindir, 10, a.root, "determinism", end="2026-01-01T01:00:00Z", to_file=False)
    res["determinism"] = {"sha256_run1": d1["raw_sha256"], "sha256_run2": d2["raw_sha256"], "equal": d1["raw_sha256"] == d2["raw_sha256"], "points": d1["points"]}
    if not res["determinism"]["equal"]:
        C.jdump(res, os.path.join(a.out, "tsbs_result.json"))
        C.final(False, "the generator is not deterministic with a fixed seed", 4)
    name = f"devops_s{scale}.lp"
    data = gen_data(bindir, scale, os.path.join(a.root, "load"), name)
    res["data"] = data
    tot, cpu = points_expected(scale)
    res["expected_points"] = {"total": tot, "cpu": cpu}
    ok = data["points"] == tot and data["points_by_measurement"]["cpu"] == cpu and sum(data["points_by_measurement"].values()) == tot
    qroot = os.path.join(a.root, "queries")
    C.rm_tree(qroot)
    res["queries_per_type"] = QUERIES
    res["queries"] = gen_queries(bindir, scale, qroot, QUERIES)
    fails = sorted(k for k, v in res["queries"].items() if v["outcome"] != "ok")
    res["query_types_without_text"] = fails
    res["queries_note"] = ("TSBS has no query text for these (format, type) pairs: its generator panics with 'does not implement query'. The design expects it for cratedb "
                           "(cpu-max-all-1, cpu-max-all-8, high-cpu-all); the others are new findings. Only the reference variants must be complete.")
    required = ("timescaledb", "timescaledb-notags", "timescaledb-nobucket", "influx", "clickhouse")
    unexpected = [k for k in fails if k.split("/")[0] in required]
    res["query_failures_unexpected"] = unexpected
    # determinism of the query stream and its prefix property: 10 queries equal the first 10 of the stream
    t = os.path.join(a.work, "qprefix")
    C.rm_tree(t)
    qp = gen_queries(bindir, scale, t, 10)
    pre_ok = True
    for k, v in qp.items():
        a_p, b_p = os.path.join(t, k + ".jsonl"), os.path.join(qroot, k + ".jsonl")
        if v["outcome"] == "ok" and os.path.exists(a_p) and os.path.exists(b_p):
            pre_ok = pre_ok and open(a_p, "rb").read() == b"".join(open(b_p, "rb").readlines()[:10])
    res["query_prefix_property"] = pre_ok
    C.rm_tree(t)
    res["pass"] = bool(ok and not unexpected and pre_ok)
    res["files_sha256"] = {os.path.relpath(os.path.join(r, f), a.root): C.sha256_file(os.path.join(r, f)) for r, _d, fs in os.walk(a.root) for f in sorted(fs)}
    C.jdump(res, os.path.join(a.out, "tsbs_result.json"))
    C.final(res["pass"], f"tsbs {a.size}: {data['points']:,} points (expected {tot:,}), {data['gz_bytes']:,} bytes gz, queries ok {len(res['queries']) - len(fails)}/{len(res['queries'])}, unexpected failures {len(unexpected)}")


if __name__ == "__main__":
    main()
