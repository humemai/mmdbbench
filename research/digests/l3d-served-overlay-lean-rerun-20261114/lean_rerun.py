#!/usr/bin/env python3
"""lean_rerun.py: the stage kit of the lean-twin-only rerun of the served ArcadeDB overlay (humemai/mmdbbench#62). Stdlib only, deterministic.

    lean_rerun.py gen    --gen-out DIR --harness-sha SHA [--out generated]   cut the kit out of a three-pass generation (pgfix_gen.sh output)
    lean_rerun.py static [--out generated]                                   static checks of the kit, offline; exit 1 on any problem

`gen` reads DIR/run/jvm and DIR/run/native (the run-ready stages of `mini-ab-prep/fourarm-2611/pgfix_gen.sh TREE SHA 1-3 OUT`, generated at the lean
harness commit) and writes, for each stage the kit keeps, a copy with COUNTED edits (every anchor must match exactly once, else it stops):
the new stage id, the worktree of the kit (`$HOME/leanov-wt/<chain>`, never a worktree of another study), the predecessor of the kit's own chain, the
served arm only (the embedded arm has no lean twin), no lane cell (its lean rows exist; only the overlay files were overwritten), and a guard that
the stage runs only with FOURARM_CLIENTS=lean. The stage text is otherwise the generator's, byte for byte.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAPTOP_TREE = "$BUILD_SCRATCH/lean-rerun-harness-20261114"
# new id -> (source id in the generation, chain, size, pass); the order is the order the driver runs them
KEEP = [
    ("qLV00", "qV00", "jvm", None, None),
    ("qLV01", "qV04", "jvm", "small", 1), ("qLV02", "qV12", "jvm", "small", 2), ("qLV03", "qV20", "jvm", "small", 3),
    ("qLV04", "qV06", "jvm", "deep10m", 1), ("qLV05", "qV14", "jvm", "deep10m", 2), ("qLV06", "qV22", "jvm", "deep10m", 3),
    ("qLN00", "qN00", "native", None, None),
    ("qLN01", "qN04", "native", "small", 1), ("qLN02", "qN11", "native", "small", 2), ("qLN03", "qN18", "native", "small", 3),
]
FORBIDDEN = ("post3-wt", "post2-wt", "fourarm-wt", "fourarm-catchup-wt", "comprerun-wt", "crateoltp", "stages-2611c/fourarm", "stages-2611c/post",
             "stages-2611c/catchup", "build-scratch", "$REPOS/humemai/arcadedb-embedded-python")


def one(text, old, new, what):
    if text.count(old) != 1:
        sys.exit(f"STOP: anchor {what!r} matches {text.count(old)} times, not once")
    return text.replace(old, new)


def regex_one(text, pat, new, what, flags=re.M):
    found = re.findall(pat, text, flags)
    if len(found) != 1:
        sys.exit(f"STOP: anchor {what!r} matches {len(found)} times, not once")
    return re.sub(pat, new, text, flags=flags)


def cut(src_text, new_id, src_id, chain, size, pas, prev, sha):
    t = src_text
    t = one(t, f"ID={src_id}", f"ID={new_id}", "ID") if pas else one(t, f"ID={src_id};", f"ID={new_id};", "ID (pair stage)")
    t = one(t, f"REPO={LAPTOP_TREE}", f"REPO=$HOME/leanov-wt/{chain}", "REPO")
    t = t.replace(f"# {src_id}.", f"# {new_id} (lean rerun kit, cut from {src_id}).", 1)
    if pas:
        pid = re.search(r'grep -qx "(q[A-Z]+\d+) ALL-DONE"', t).group(1)
        t = one(t, f'grep -qx "{pid} ALL-DONE"', f'grep -qx "{prev} ALL-DONE"', "predecessor wait")
        t = one(t, f"marker {pid} missing", f"marker {prev} missing", "predecessor abort text")
        t = one(t, f'say "$ID: {pid} finished, taking the machine"', f'say "$ID: {prev} finished, taking the machine"', "predecessor say")
        t = one(t, 'BACKENDS="arcadedb_dense_embedded arcadedb_dense_server"', 'BACKENDS="arcadedb_dense_server"', "BACKENDS")
        t = regex_one(t, r'^  run_cell "l3d/(small|deep10m)/\$BE/search" .*$',
                      '  # lean twin only (humemai/mmdbbench#62): the lane cell is not rerun, its lean rows exist; only the overlay files were overwritten', "run_cell")
        t = one(t, 'say() { echo "[$(date -Is)] $*" >> "$S"; }\n',
                'say() { echo "[$(date -Is)] $*" >> "$S"; }\n'
                '[ "${FOURARM_CLIENTS:-}" = lean ] || { say "$ID ABORT: FOURARM_CLIENTS must be lean for this kit (got \'${FOURARM_CLIENTS:-}\')"; exit 1; }\n', "say")
    assert sha in t, "the harness pin is not in the stage"
    return t


def gen(a):
    out = HERE / a.out
    src = Path(a.gen_out) / "run"
    prev = {}
    text = {}
    for new_id, src_id, chain, size, pas in KEEP:
        p = prev.get(chain)
        body = cut((src / chain / f"{src_id}.sh").read_text(), new_id, src_id, chain, size, pas, p, a.harness_sha)
        text[(chain, new_id)] = body
        prev[chain] = new_id
    for (chain, new_id), body in text.items():
        d = out / chain
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{new_id}.sh").write_text(body)
    order = [f"{chain}/{new_id}.sh" for new_id, _s, chain, _z, _p in KEEP]
    (out / "ORDER.txt").write_text("\n".join(order) + "\n")
    sums = []
    for rel in order + ["ORDER.txt"] + [x for x in ("leanov_driver.sh", "after_bisect_study_leanov.sh", "mini_check.sh") if (out / x).exists()]:
        sums.append(f"{hashlib.sha256((out / rel).read_bytes()).hexdigest()}  {rel}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    (out / "HARNESS_SHA").write_text(a.harness_sha + "\n")
    print(f"wrote {len(order)} stages to {out}; harness {a.harness_sha}")


def static(a):
    out = HERE / a.out
    bad = []
    sha = (out / "HARNESS_SHA").read_text().strip()
    order = (out / "ORDER.txt").read_text().split()
    for line in (out / "SHA256SUMS").read_text().splitlines():
        h, rel = line.split("  ", 1)
        if hashlib.sha256((out / rel).read_bytes()).hexdigest() != h:
            bad.append(f"SHA256SUMS: {rel} differs")
    seen = {}
    for rel in order:
        chain, name = rel.split("/")
        sid = name[:-3]
        t = (out / rel).read_text()
        if subprocess.run(["bash", "-n", str(out / rel)]).returncode:
            bad.append(f"{rel}: bash -n failed")
        if not re.search(rf"^ID={sid}(;|$)", t, re.M):
            bad.append(f"{rel}: ID does not match the file name")
        if f"REPO=$HOME/leanov-wt/{chain}" not in t:
            bad.append(f"{rel}: REPO is not $HOME/leanov-wt/{chain}")
        for f in FORBIDDEN:
            if f in t:
                bad.append(f"{rel}: names {f}")
        if f'= "{sha}" ]' not in t:
            bad.append(f"{rel}: the harness pin check is missing or not {sha[:10]}")
        if "git pull" in t:
            bad.append(f"{rel}: has a git pull")
        if sid[3:] != "00":
            m = re.search(r"^PASS=(\d+)", t, re.M)
            if 'BACKENDS="arcadedb_dense_server"' not in t:
                bad.append(f"{rel}: BACKENDS is not the served arm only")
            if re.search(r'^\s*run_cell "l3d', t, re.M):
                bad.append(f"{rel}: still runs the lane cell")
            ov = re.findall(r'^\s*run_overlay "l3d/(small|deep10m)/\$BE/search multipass".*$', t, re.M)
            if len(ov) != 1:
                bad.append(f"{rel}: {len(ov)} run_overlay lines, not one")
            if "$CLIENTS_ARG >> " not in t.split("run_overlay() {")[1].split("\n}\n")[0]:
                bad.append(f"{rel}: run_overlay does not hand $CLIENTS_ARG to the runner")
            if 'lean) CLIENTS_ARG="--clients lean"; REPSTATE=${REPSTATE%.tsv}-lean.tsv ;;' not in t:
                bad.append(f"{rel}: no lean case with a rep state of its own")
            if '[ "${FOURARM_CLIENTS:-}" = lean ]' not in t:
                bad.append(f"{rel}: no FOURARM_CLIENTS=lean guard")
            if m and ov:
                seen[(chain, ov[0], int(m.group(1)))] = seen.get((chain, ov[0], int(m.group(1))), 0) + 1
    want = {("jvm", s, p): 1 for s in ("small", "deep10m") for p in (1, 2, 3)}
    want.update({("native", "small", p): 1 for p in (1, 2, 3)})
    if seen != want:
        bad.append(f"cells (chain, size, pass) are {sorted(seen.items())}, wanted {sorted(want)}")
    ids = [Path(r).stem for r in order]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"qL[VN]\d\d", i) for i in ids):
        bad.append(f"stage ids are not unique qLV../qLN..: {ids}")
    print("\n".join(bad) if bad else f"static: OK ({len(order)} stages, nothing run; harness {sha[:10]})")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen"); g.add_argument("--gen-out", required=True); g.add_argument("--harness-sha", required=True); g.add_argument("--out", default="generated")
    s = sub.add_parser("static"); s.add_argument("--out", default="generated")
    a = ap.parse_args()
    return gen(a) if a.cmd == "gen" else static(a)


if __name__ == "__main__":
    sys.exit(main() or 0)
