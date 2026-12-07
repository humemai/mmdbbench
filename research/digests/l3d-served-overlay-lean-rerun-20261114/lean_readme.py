"""lean_readme.py: writes generated/README.md of the lean rerun kit. Every number is read from the kit's stages and the pulled rows copies (stdlib only)."""
import glob, json, os, re, sys
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; G = HERE / "generated"
RAW = Path("$BUILD_SCRATCH/l3d-landing-rehearsal-20261114/raw/mp_rows")
sha = (G / "HARNESS_SHA").read_text().strip(); order = (G / "ORDER.txt").read_text().split()
def pin(stage, key):
    m = re.search(rf"(?:^|[;\s]){key}=([^\s;]+)", (G / stage).read_text(), re.M)
    return m.group(1) if m else f"(no {key} in {stage})"
jv, nv = "jvm/qLV00.sh", "native/qLN00.sh"
rows = {}
for f in sorted(glob.glob(str(RAW / "*"))):
    chain = "jvm" if "-jvm-" in os.path.basename(f) else "native"; size = "small" if "mp_rows_small" in f else "deep10m"; catch = "catchup" in f
    for l in open(f):
        r = json.loads(l)
        if r.get("backend") != "arcadedb_dense_server" or r.get("build_s") is None: continue
        rid = r["run_id"]; kind = "lean" if "_clientlean_" in rid else "pgwire" if "_clientpgwire_" in rid else "headline"
        rep = int(rid.rsplit("_r", 1)[1])
        rows[(chain, size, rep, kind, catch)] = (datetime.fromisoformat(str(r["ts_utc"])), float(r["build_s"]))
def est(chain, size, rep):
    for catch in (True, False):
        lean, head = rows.get((chain, size, rep, "lean", catch)), rows.get((chain, size, rep, "headline", catch))
        if lean and head: return (head[0] - lean[0]).total_seconds() / 60, lean[1]
    return None
cells = [("jvm", "small", 1, "qLV01"), ("jvm", "small", 2, "qLV02"), ("jvm", "small", 3, "qLV03"), ("jvm", "deep10m", 1, "qLV04"), ("jvm", "deep10m", 2, "qLV05"), ("jvm", "deep10m", 3, "qLV06"),
         ("native", "small", 1, "qLN01"), ("native", "small", 2, "qLN02"), ("native", "small", 3, "qLN03")]
lines = ["| stage | chain | size | rep | job duration, minutes (gap between the lean and the headline row of the same rep) | build_s of the lean row |", "|---|---|---|---|---|---|"]
tot = {}
for chain, size, rep, sid in cells:
    e = est(chain, size, rep)
    lines.append(f"| {sid} | {chain} | {size} | {rep} | {e[0]:.0f} | {e[1]:.0f} |" if e else f"| {sid} | {chain} | {size} | {rep} | n/a | n/a |")
    if e: tot[chain] = tot.get(chain, 0) + e[0]
hours = "; ".join(f"{c}: {m / 60:.1f} h" for c, m in sorted(tot.items())) + f"; together {sum(tot.values()) / 60:.1f} h"
src = {"qLV01": "qV04", "qLV02": "qV12", "qLV03": "qV20", "qLV04": "qV06", "qLV05": "qV14", "qLV06": "qV22", "qLN01": "qN04", "qLN02": "qN11", "qLN03": "qN18", "qLV00": "qV00", "qLN00": "qN00"}
stage = ["| order | stage | cut from (pgfix_gen output) | what it runs |", "|---|---|---|---|"]
for i, rel in enumerate(order, 1):
    sid = Path(rel).stem; chain = rel.split("/")[0]
    t = (G / rel).read_text()
    what = "the matched pair: image by digest, wheel by sha256" if sid.endswith("00") else f"l3d {re.search(r'run_overlay .l3d/(small|deep10m)', t).group(1)} overlay, served arm, lean twin only, pass {re.search(r'^PASS=(\d+)', t, re.M).group(1)}"
    stage.append(f"| {i} | {sid} | {src[sid]} ({chain}) | {what} |")
text = f"""# Lean-twin-only rerun of the served ArcadeDB overlay: the kit (generated 2026-11-14, NOTHING RUN OR QUEUED)

Why: the overlay files `mp_arcsrv_b*.json` of the served arm were overwritten by the headline and wire jobs of the same name, so no lean file survives (research note `../README.md`, humemai/mmdbbench#62). It was our fault (a file-name collision), so by the owner's rule it is rerun, and the page never mentions it. Only the overlay is rerun, only the lean twin, only the served ArcadeDB arm (the embedded arm has no lean twin, the lane cells' lean rows exist). The native served deep10m cell has no clean rep (out of memory at CREATE INDEX, DECISIONS #315), so there is nothing to rerun there.

## Pins (read from the stages by script)
- Harness commit `{sha}` = the catch-up harness `defe8f18ac` plus the lean change of humemai/mmdbbench#67 (`--clients lean`, `FOURARM_CLIENTS=lean` with its own rep-state file). It is a LOCAL branch `bench/lean-overlay-rerun-harness` of the laptop's clone of humemai/arcadedb-embedded-python, not pushed; the generator was run at it with `mini-ab-prep/fourarm-2611/pgfix_gen.sh <tree> {sha} 1-3 <out>`.
- ArcadeDB engine pin `{pin(jv, 'SHA')}` (26.11.1); JVM wheel `{pin(jv, 'WN')}` sha256 `{pin(jv, 'WSHA')}`, image `{pin(jv, 'DIG')}`; native wheel `{pin(nv, 'WN')}` sha256 `{pin(nv, 'WSHA')}`.
- New worktrees on the mini (never `~/post3-wt`, `~/fourarm-wt`, `~/fourarm-catchup-wt`, `~/comprerun-wt`, `~/crateoltp-wt`): `~/leanov-wt/jvm` and `~/leanov-wt/native`, detached at the harness commit. Own rep-state files `~/rep-state-2026-11-a3a5d1245-<chain>-lean.tsv`, own results directories (so no overlay file name can collide with the live ones), own stage ids `qLV..`/`qLN..` (no live stage has them), own install directory `~/stages-2611c/leanov/`.

## Stages (ORDER.txt; one after the other; each runs with FOURARM_CLIENTS=lean)
{chr(10).join(stage)}

Each stage is the generator's text for the cell with counted edits only (`lean_rerun.py gen`): new id, worktree path, predecessor of the kit's own chain, `BACKENDS` the served arm only, the lane-cell line removed, a `FOURARM_CLIENTS=lean` guard. `lean_rerun.py static` (offline) checks all of it; `generated/SHA256SUMS` pins the files.

## Hours (by script from the pulled mp_rows files)
{chr(10).join(lines)}

Total of the job durations: {hours}. The job duration of a rep is read as the gap between its lean row and its headline row (the headline job ran right after the lean job and wrote its row at its end), so it is the headline job's duration taken for the lean job, which does the same work. Not included, because unmeasured: the two matched-pair stages, the stages' static checks and the temperature gates.

## Install, on the laptop (commands as the parent runs them; I ran none)
```
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/l3d-served-overlay-lean-rerun-20261114
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
uv run --no-project python -I lean_rerun.py static                       # offline: must end 'static: OK'
bash laptop-tests/driver_test.sh                                          # offline: must end 'driver_test: ALL PASS'
ssh mini 'bash -s' < generated/mini_check.sh                              # before: every line ABSENT, nothing alive of the kit
git -C ~/repos/humemai/arcadedb-embedded-python push origin bench/lean-overlay-rerun-harness     # the harness commit must be fetchable (the owner's go)
ssh mini 'cd ~/repos/humemai/arcadedb-embedded-python && git fetch -q origin bench/lean-overlay-rerun-harness && mkdir -p ~/leanov-wt && git worktree add -q --detach ~/leanov-wt/jvm {sha} && git worktree add -q --detach ~/leanov-wt/native {sha}'
ssh mini 'test ! -e ~/stages-2611c/leanov' && rsync -a --ignore-existing generated/ mini:~/stages-2611c/leanov/   # a NEW directory; --ignore-existing never overwrites
ssh mini 'cd ~/stages-2611c/leanov && sha256sum -c SHA256SUMS && bash mini_check.sh'     # every file HELD, worktrees at {sha[:10]}
```
## Run
```
ssh mini 'touch ~/LEANOV.go'                                              # the owner's word; rm it to stop at the next stage boundary
ssh mini 'cd ~/stages-2611c/leanov && setsid nohup bash after_bisect_study_leanov.sh > waiter.out 2>&1 < /dev/null & echo $! > waiter.pid'
ssh mini 'touch ~/stages-2611c/leanov/AFTER.cancel'                       # cancel: nothing starts
```
The waiter starts after the native-update-bisect study's `VERDICT:` line (`~/studies/native-update-bisect-20261114/waiter.out`), when nothing runs and the study kit's guard prints `guard: clean`, with a 12 h dead-man deadline; it then runs `leanov_driver.sh` in the foreground. The study waiter also hands over to the candidate-build kit on the same event: only the guard keeps the two apart, so read the guard's output (or cancel the candidate waiter) before arming. `STATUS.txt` lines: `LEANOV WAITER ...`, `LEANOV driver: <stage> starts|done`, `<stage> ALL-DONE`.

## After, read-only on the mini
```
ls ~/leanov-wt/jvm/benchmarks/experiments/results/dense_mp5_a3a5d1245_2611 ~/leanov-wt/jvm/benchmarks/experiments/results/dense_mp5_small_a3a5d1245_2611 ~/leanov-wt/native/benchmarks/experiments/results/dense_mp5_small_a3a5d1245_2611
grep -L lean_http ~/leanov-wt/*/benchmarks/experiments/results/dense_mp5*_a3a5d1245_2611/mp_arcsrv*_b*.json     # files NOT naming the lean client: expected none
```
Landing: scp the three directories to a local scratch directory and add `--overlay-merge lean-jvm:a3a5d1245:<dir> --overlay-merge lean-native:a3a5d1245:<dir>` after the live and catch-up sources and drop `--overlay-exclude arcsrv` (a lean file replaces a vendor-driver or wire file of the same name; humemai/mmdbbench#61), and add `arcsrv` back to `--mp-arms`.

## Limits
Nothing here was run: the stages, the driver on the mini, the waiter (`bash -n` only; the driver has the offline test), the pair stages (they rebuild `arcadedb-c25:a3a5d1245` and the native image from the new worktrees: check that no timed job runs on the mini first, the guard does). The harness commit is not pushed. The candidate-kit overlap above is a limit of the existing kits.
"""
(G / "README.md").write_text(text)
print("README written;", hours)
