#!/usr/bin/env python3
"""Name every copy of the numbers by its input: sha256, size, row count, and the commit it derives from.

    uv run --no-project python -I numbers_manifest.py --out manifest.json \
        --harness-repo /path/to/harness/worktree --landing-branch landing/2611-... \
        --engine-pin a3a5d1245 --comparator-pin e85469273 \
        --file freeze=results/runs_paper.csv --file payload=src/data/dbbench-benchmarks.json \
        --file sigmod_draft=numbers/runs_paper_..._draft.csv --file rows=results/runs.jsonl \
        [--optional mmdbbench_rows=/path/rows.csv] \
        [--site-repo /path/humem.ai --site-ref origin/main --site-path src/data/dbbench-benchmarks.json]

Stdlib only. The manifest holds no wall-clock time, so the same inputs give the same manifest bytes.
A file given with --optional that does not exist is recorded as present=false (the mmdbbench rows asset
before it exists); a missing --file is an error (exit 2).
Exit 0 written, 2 bad input.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

csv.field_size_limit(1 << 24)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def git_blob_sha1(p):
    data = Path(p).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def describe(p):
    info = {}
    suffix = Path(p).suffix
    if suffix == ".csv":
        with open(p, newline="") as fh:
            rd = csv.DictReader(fh)
            rows = list(rd)
        info["kind"] = "csv"
        info["rows"] = len(rows)
        info["columns"] = len(rd.fieldnames or [])
        info["header_sha256"] = hashlib.sha256(",".join(rd.fieldnames or []).encode()).hexdigest()
        info["rows_by_lane"] = dict(sorted(Counter(r.get("lane", "") for r in rows).items()))
        info["cells"] = len({(r.get("lane"), r.get("backend"), r.get("scale"), r.get("workload"),
                              r.get("engine_backend") or "", r.get("gav") or "") for r in rows})
        info["engine_commits"] = dict(sorted(Counter(r.get("engine_commit", "") for r in rows).items()))
        info["reps"] = sorted({r.get("rep", "") for r in rows})
    elif suffix == ".jsonl":
        n = 0
        with open(p) as fh:
            for line in fh:
                if line.strip():
                    json.loads(line)
                    n += 1
        info["kind"] = "jsonl"
        info["rows"] = n
    elif suffix == ".json":
        d = json.loads(Path(p).read_text())
        info["kind"] = "json"
        if isinstance(d, dict) and "tables" in d:
            info["kind"] = "page-payload"
            info["tables"] = [t["id"] for t in d["tables"]]
            info["entries"] = sum(len(t.get("entries", [])) for t in d["tables"])
            info["median_cells"] = sum(1 for t in d["tables"] for e in t.get("entries", [])
                                       for v in e.get("metrics", {}).values() if isinstance(v, dict) and "median" in v)
            for k in ("source", "generator", "instrument", "arcadedb_commits", "arcadedb_engines"):
                if k in d:
                    info[k] = d[k]
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--harness-repo", required=True)
    ap.add_argument("--landing-branch")
    ap.add_argument("--engine-pin")
    ap.add_argument("--comparator-pin")
    ap.add_argument("--file", action="append", default=[], help="label=path (must exist)")
    ap.add_argument("--optional", action="append", default=[], help="label=path (recorded as absent when missing)")
    ap.add_argument("--site-repo")
    ap.add_argument("--site-ref", default="origin/main")
    ap.add_argument("--site-path", default="src/data/dbbench-benchmarks.json")
    a = ap.parse_args()
    out = {"schema": 1, "files": {}}
    head = git(a.harness_repo, "rev-parse", "HEAD")
    if head is None:
        print(f"{a.harness_repo} is not a git checkout", file=sys.stderr)
        return 2
    out["harness"] = {
        "commit": head,
        "branch_checked_out": git(a.harness_repo, "rev-parse", "--abbrev-ref", "HEAD"),
        "landing_branch": a.landing_branch,
        "tracked_files_modified": [ln for ln in (git(a.harness_repo, "status", "--porcelain", "--untracked-files=no") or "").splitlines()],
        "remote_branches_containing_commit": sorted((git(a.harness_repo, "branch", "-r", "--contains", head) or "").split()),
    }
    out["pins"] = {"engine_commit": a.engine_pin, "comparator_commit": a.comparator_pin}
    for kind, items, must in (("file", a.file, True), ("optional", a.optional, False)):
        for item in items:
            if "=" not in item:
                print(f"--{kind} needs label=path: {item}", file=sys.stderr)
                return 2
            label, path = item.split("=", 1)
            p = Path(path)
            if not p.is_file():
                if must:
                    print(f"missing file for {label}: {path}", file=sys.stderr)
                    return 2
                out["files"][label] = {"path": str(p), "present": False}
                continue
            ent = {"path": str(p), "present": True, "sha256": sha256_file(p), "size": p.stat().st_size}
            ent.update(describe(p))
            out["files"][label] = ent
    if a.site_repo:
        blob = git(a.site_repo, "rev-parse", f"{a.site_ref}:{a.site_path}")
        out["site"] = {"repo": a.site_repo, "ref": a.site_ref, "commit": git(a.site_repo, "rev-parse", a.site_ref),
                       "payload_path": a.site_path, "payload_blob_sha1_at_ref": blob,
                       # an INPUT of the exporter, not an output: export_web.py reads it (BENCH_SITE_DIR) for the order of the
                       # multimodel table's columns, so the payload bytes depend on it
                       "exporter_inputs_at_ref": {"src/lib/dbbench/lanes.ts": git(a.site_repo, "rev-parse", f"{a.site_ref}:src/lib/dbbench/lanes.ts")}}
        for label, ent in out["files"].items():
            if ent.get("kind") == "page-payload" and ent.get("present"):
                ent["is_site_ref_blob"] = (git_blob_sha1(ent["path"]) == blob)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {a.out}: {len(out['files'])} files, harness {head[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
