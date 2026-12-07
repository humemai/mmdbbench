#!/usr/bin/env python3
"""fetch_rc_wheel.py REF [--engine 26.11.1] [--out-root ~/build-scratch] [--dry-run]

Download the linux-x86_64 native `arcadedb` wheel that GitHub CI built from one commit of ArcadeData/arcadedb-python main, check that
it is what the soak needs, and record its identity BEFORE any run uses it. Nothing is built here and nothing is dispatched.

Where the wheel comes from: .github/workflows/test-native.yml (workflow "Test native (arcadedb)"), job "Image and wheel (linux-x86_64)"
uploads the artifact `native-wheel-linux-x86_64` (retention 30 days) about 10 to 25 minutes after the run starts, before the parity
tests run, so the artifact exists even when a newer push later cancels the run. The engine a dev wheel links is the workflow's
DEV_ENGINE (26.10.2 on 2026-11-05) unless a manual run passes `engine`: a wheel with engine 26.11.1 comes from a workflow_dispatch
of the workflow on main (inputs version=26.11.1.dev0, engine=26.11.1) or from a main that has moved DEV_ENGINE (scripts/bump_engine.py).
This script therefore looks at EVERY run of the workflow for the commit and takes the newest one whose wheel names the wanted engine.

Refuses (exit 2) a commit that is not on main (not main itself and not an ancestor of main). Exit codes:
  0 identity written (IDENTITY.json), or already there and the wheel still matches it
  2 refused: the commit is not on main, or the arguments are wrong
  3 not ready: no run of the commit has a live linux-x86_64 wheel artifact with the wanted engine yet (re-run later; nothing was written)
  4 the downloaded wheel does not match (engine, commit, name, version); the wheel was moved to <dir>/rejected/ and no IDENTITY.json exists

Output directory: <out-root>/soak-rc-<sha10>/ with wheel/<file>.whl, IDENTITY.json, WHEEL_HEAD, WHEEL_SHA256 (IDENTITY.ok is written by
01-fetch.sh after the environment is ready, not here).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

REPO = "ArcadeData/arcadedb-python"
WORKFLOW = "test-native.yml"
ARTIFACT = "native-wheel-linux-x86_64"
WHEEL_RE = re.compile(r"^arcadedb-(?P<ver>[0-9]+\.[0-9]+\.[0-9]+(?:\.(?:dev|post)[0-9]+)?)-py3-none-manylinux_[0-9_]+_x86_64\.whl$")


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"gh {' '.join(args)} failed ({r.returncode}): {r.stderr.strip()[:400]}")
    return r


def gh_json(path):
    return json.loads(gh("api", path).stdout)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def plan_engine(repo, run_id):
    """Engine the run's plan job resolved ('wheel version V, engine E, final=F' in its log); None when it cannot be read."""
    jobs = gh_json(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]
    ids = [j["id"] for j in jobs if j["name"] == "Plan the legs" and j.get("conclusion") == "success"]
    if not ids:
        return None
    r = gh("api", f"repos/{repo}/actions/jobs/{ids[0]}/logs", check=False)
    m = re.search(r"wheel version ([0-9][^\s,]*), engine ([0-9][^\s,]*), final=", r.stdout) if r.returncode == 0 else None
    return m.group(2) if m else None


def build_info(wheel):
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        info = z.read("arcadedb/_build_info.py").decode()
        meta = next((z.read(n).decode() for n in names if re.fullmatch(r"arcadedb-[^/]+\.dist-info/METADATA", n)), "")
    got = {}
    for key in ("ENGINE_VERSION", "SOURCE_COMMIT", "NATIVE_IMAGE", "NATIVE_MARCH"):
        m = re.search(rf'^{key} = "([^"]*)"', info, re.M)
        got[key] = m.group(1) if m else None
    got["meta_name"] = (re.search(r"^Name: (.+)$", meta, re.M) or [None, None])[1]
    got["meta_version"] = (re.search(r"^Version: (.+)$", meta, re.M) or [None, None])[1]
    got["has_libarcadedb"] = any(n.endswith("libarcadedb.so") for n in names)
    got["has_libjvector"] = any(re.search(r"libjvector-x86_64\.so$", n) for n in names)
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", help="commit SHA (any length) or 'main'; must be on main")
    ap.add_argument("--engine", default="26.11.1", help="engine release the wheel must link (default 26.11.1)")
    ap.add_argument("--version-prefix", default="26.11.1", help="the wheel version must start with this (default 26.11.1)")
    ap.add_argument("--out-root", default=os.path.expanduser("~/build-scratch"))
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--dry-run", action="store_true", help="list the candidate runs and artifacts, download and write nothing")
    a = ap.parse_args()

    if not re.fullmatch(r"main|[0-9a-f]{7,40}", a.ref):
        sys.exit("fetch_rc_wheel: REF must be 'main' or a hex commit SHA")
    sha = gh_json(f"repos/{a.repo}/commits/{a.ref}")["sha"]
    main_head = gh_json(f"repos/{a.repo}/commits/main")["sha"]
    # compare main...sha: 'identical' (it is main) or 'behind' (the commit is an ancestor of main) are on main; 'ahead' and 'diverged' are not
    status = gh_json(f"repos/{a.repo}/compare/main...{sha}")["status"]
    if status not in ("identical", "behind"):
        print(f"REFUSED: {sha} is not on {a.repo} main (compare main...{sha[:10]} says '{status}')", file=sys.stderr)
        return 2
    print(f"commit {sha} is on main (main head now {main_head[:10]}{', this is the head' if sha == main_head else ''}; compare: {status})")

    out = os.path.join(os.path.expanduser(a.out_root), f"soak-rc-{sha[:10]}")
    ident_path = os.path.join(out, "IDENTITY.json")
    if os.path.exists(ident_path):
        ident = json.load(open(ident_path))
        w = os.path.join(out, "wheel", ident["wheel"])
        if ident.get("commit") == sha and os.path.exists(w) and sha256_of(w) == ident["sha256"]:
            print(f"already fetched and intact: {w} sha256 {ident['sha256']}")
            return 0
        sys.exit(f"{ident_path} exists but does not match the wheel on disk; move {out} away and re-run")

    runs = gh_json(f"repos/{a.repo}/actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=50")["workflow_runs"]
    runs = [r for r in runs if r["head_branch"] == "main" and r["event"] != "pull_request"]
    runs.sort(key=lambda r: r["created_at"], reverse=True)
    print(f"{len(runs)} run(s) of {WORKFLOW} on main for this commit")
    pick = None
    for r in runs:
        arts = gh_json(f"repos/{a.repo}/actions/runs/{r['id']}/artifacts?per_page=100")["artifacts"]
        art = next((x for x in arts if x["name"] == ARTIFACT and not x["expired"]), None)
        eng = plan_engine(a.repo, r["id"]) if art else None
        verdict = "no linux-x86_64 wheel artifact (yet)" if not art else (
            f"wheel artifact {art['id']} {art['size_in_bytes']} bytes, plan engine {eng or 'unreadable'}")
        print(f"  run {r['id']} {r['event']} {r['status']}/{r['conclusion'] or '-'} {r['created_at']}: {verdict}")
        if art and eng in (None, a.engine) and pick is None:
            pick = (r, art, eng)
    if pick is None:
        print(f"NOT READY: no run of {sha[:10]} has a live {ARTIFACT} artifact with engine {a.engine}. "
              f"A push run links DEV_ENGINE of the workflow; for engine {a.engine} a workflow_dispatch of {WORKFLOW} on main "
              f"(version=26.11.1.dev0, engine={a.engine}) or a merged DEV_ENGINE bump is needed, and it must start on this commit.", file=sys.stderr)
        return 3
    run, art, eng = pick
    print(f"picked run {run['id']} ({run['event']}), artifact {art['id']}")
    if a.dry_run:
        print("dry run: nothing downloaded")
        return 0

    os.makedirs(os.path.join(out, "wheel"), exist_ok=True)
    tmp = os.path.join(out, "dl")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    gh("run", "download", str(run["id"]), "-R", a.repo, "-n", ARTIFACT, "-D", tmp)
    wheels = [f for f in os.listdir(tmp) if f.endswith(".whl")]
    if len(wheels) != 1:
        sys.exit(f"expected one .whl in the artifact, found {os.listdir(tmp)}")
    name = wheels[0]
    src = os.path.join(tmp, name)
    problems = []
    m = WHEEL_RE.match(name)
    if not m:
        problems.append(f"wheel file name {name!r} is not arcadedb-<version>-py3-none-manylinux_*_x86_64.whl")
    info = build_info(src)
    if info["ENGINE_VERSION"] != a.engine:
        problems.append(f"ENGINE_VERSION {info['ENGINE_VERSION']!r} != {a.engine!r}")
    if info["SOURCE_COMMIT"] != sha:
        problems.append(f"SOURCE_COMMIT {info['SOURCE_COMMIT']!r} != commit {sha}")
    if info["meta_name"] != "arcadedb":
        problems.append(f"METADATA Name {info['meta_name']!r} != 'arcadedb'")
    if not (info["meta_version"] or "").startswith(a.version_prefix) or (m and info["meta_version"] != m["ver"]):
        problems.append(f"METADATA Version {info['meta_version']!r} (file name version {m['ver'] if m else None!r}) does not start with {a.version_prefix}")
    if not info["has_libarcadedb"]:
        problems.append("no libarcadedb.so in the wheel")
    if problems:
        rej = os.path.join(out, "rejected")
        os.makedirs(rej, exist_ok=True)
        shutil.move(src, os.path.join(rej, name))
        print("REJECTED:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 4
    digest = sha256_of(src)
    dst = os.path.join(out, "wheel", name)
    shutil.move(src, dst)
    shutil.rmtree(tmp, ignore_errors=True)
    ident = {
        "commit": sha, "commit_is_main_head_at_fetch": sha == main_head, "main_head_at_fetch": main_head,
        "run_id": run["id"], "run_event": run["event"], "run_created_at": run["created_at"], "run_url": run["html_url"],
        "artifact_id": art["id"], "artifact_name": ARTIFACT, "wheel": name, "size_bytes": os.path.getsize(dst), "sha256": digest,
        "version": info["meta_version"], "engine_version": info["ENGINE_VERSION"], "source_commit": info["SOURCE_COMMIT"],
        "native_image": info["NATIVE_IMAGE"], "native_march": info["NATIVE_MARCH"], "has_libjvector": info["has_libjvector"],
        "plan_engine": eng, "fetched_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(ident_path, "w") as f:
        json.dump(ident, f, indent=1)
        f.write("\n")
    open(os.path.join(out, "WHEEL_HEAD"), "w").write(sha + "\n")
    open(os.path.join(out, "WHEEL_SHA256"), "w").write(f"{digest}  {name}\n")
    print(json.dumps(ident, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
