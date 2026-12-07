#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# dry_spread.sh (README amendment 6): the untimed wiring test of the variant "spread", on the LAPTOP ONLY, with FAKE wheels, a FAKE worker and a FAKE host. Nothing here is a timing claim; no docker, no mini, no ssh to a real host, no timed lane, no engine.
# Everything lives in a new sandbox $SB under ~/build-scratch/ (disk, never /tmp). Steps: (1) static checks of every shell and Python file of the variant, (2) the registered round order against its independent implementation, (3) score.py --selftest,
# (4) seven fake wheels (A, P, B, E, F, G, H; random bytes for the library, arcadedb/VERSION names the arm) at the paths of env.sh, fake pins, prep_spread.sh record and all, (5) run_spread.sh on the fake wheels (15 rounds, NIGHT_DRY, a throwaway lock, no pinning, nice 19, SCORE_NOISE=none): the order each round
# really ran in (from the .meta start times) must equal spread_perm, Z must have used the tree of A and every other arm its own, every run printed CHECK ok, score.py must print the SPREAD READING of the planted factors, (6) a FAKE host: mini_deploy.sh (first deploy, then increment) through a fake ssh into a directory, the files and
# the nine wheels with their sha256 on the fake host, then prep_spread.sh and a short run_spread.sh run from the DEPLOYED copy (the file set the mini would run), (7) refusals: fake wheels on the timed threads, fake wheels to the real host name.
# Run: bash dry_spread.sh (about 3 minutes). Exit 0 = all passed; the sandbox is kept for reading.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
SB=${SPREAD_DRY_SB:-$HOME/build-scratch/spread-dry-$(date +%Y%m%d%H%M%S)}; mkdir -p "$SB"
UVPY="uv run --no-project --python 3.12"
step() { echo; echo "== $*"; }
die() { echo "dry_spread.sh: $*" >&2; exit 1; }
step "1. static: bash -n, compile(), pyflakes"
for f in env-spread.sh fetch-spread.sh prep_spread.sh run_spread.sh run_one_spread.sh dry_spread.sh mini/mini_env.sh mini/mini_run.sh mini/mini_dry.sh mini/mini_deploy.sh; do bash -n "$f"; done; echo "bash -n ok"
$UVPY python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' score.py estimate_spread.py spread_order_check.py spread_fake_worker.py
$UVPY --with pyflakes python -m pyflakes score.py estimate_spread.py spread_order_check.py spread_fake_worker.py; echo "pyflakes ok"
step "2. the registered round order"
$UVPY python -I spread_order_check.py
step "3. score.py --selftest (the old cases and the four spread cases)"
SCORE_NOISE=none $UVPY python -I score.py --selftest
step "4. fake wheels, fake pins, prep_spread.sh"
export NUB_BASE=$SB/base
paths=$(NUB_ENV_VARIANT= bash -c '. ./env.sh; for a in A B C D; do echo "$a $(nub_whl "$a")"; done; echo "P3CI $SRC_DIR_P3CI/$FILE_P3CI"'; NUB_ENV_VARIANT=env-spread.sh bash -c '. ./env.sh; for a in E F G H; do echo "$a $(nub_whl "$a")"; done')
export FAKE=$SB/fake; mkdir -p "$FAKE"
printf '%s\n' "$paths" | $UVPY python -I -c 'import hashlib, io, os, random, sys, zipfile
names = {"A": "SHA_A", "B": "SHA_P1", "C": "SHA_P2", "D": "SHA_P3", "P3CI": "SHA_P3CI", "E": "SPREAD_SHA_E", "F": "SPREAD_SHA_F", "G": "SPREAD_SHA_G", "H": "SPREAD_SHA_H"}
pins = []
for ln in sys.stdin.read().split("\n"):
    if not ln.strip():
        continue
    arm, path = ln.split(" ", 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("arcadedb/__init__.py", "")
        z.writestr("arcadedb/VERSION", "fake-" + arm + "\n")
        z.writestr("arcadedb/_native/libarcadedb.so", random.Random(arm).randbytes(4096))
    pins.append(names[arm] + "=" + hashlib.sha256(open(path, "rb").read()).hexdigest())
open(os.path.join(os.environ["FAKE"], "fake-pins.sh"), "w").write("\n".join(pins) + "\nPROG=$H_ENV/spread_fake_worker.py\nNUB_FAKE_MULT=${NUB_FAKE_MULT:-P=1.32,B=0.98,E=1.0,F=1.02,G=1.28,H=1.0}\nexport NUB_FAKE_MULT\n")
print("fake wheels:", len(pins))'
export NUB_SPREAD_FAKE=$FAKE
trees=$(bash prep_spread.sh record | sed 's/^/  /'); echo "$trees"
printf '%s\n' "$trees" | sed 's/^ *//' >> "$FAKE/fake-pins.sh"
bash prep_spread.sh all
step "5. run_spread.sh on the fake wheels (rounds 0..14, a full period)"
OUT5=$SB/out5
NIGHT_DRY=1 NIGHT_LOCK=$SB/dry.lock CPUS=14,15 NUB_SCALE=smoke NROUNDS=14 MAXR=14 OUT=$OUT5 STUDY_UNITS="n_crudcell:AZPBEFGH" SCORE_NOISE=none bash run_spread.sh > "$SB/run5.out" 2>&1 || { tail -n 30 "$SB/run5.out"; die "run_spread.sh failed"; }
tail -n 4 "$SB/run5.out" | cut -c1-200
$UVPY python -I - "$OUT5" "$H" <<'PYEOF'
import glob, json, os, re, subprocess, sys
out, h = sys.argv[1], sys.argv[2]
d = out + "/ab"
tw = {"A": "A", "Z": "A", "P": "D", "B": "P3CI", "E": "E", "F": "F", "G": "G", "H": "H"}   # the fake VERSION of the file each arm must have used (P = the registered post3 file D, B = the CI-built file P3CI)
files = sorted(glob.glob(d + "/*.txt"))
assert len(files) == 15 * 8, len(files)
for f in files:
    t = open(f).read()
    u, arm, k = os.path.basename(f)[:-4].split(".")
    assert re.search(r"^CHECK ok n_crudcell$", t, re.M), f
    assert f"version=fake-{tw[arm]} " in t, (f, "wrong tree for the arm")
env = dict(os.environ, NUB_ENV_VARIANT="env-spread.sh")
for k in range(15):
    want = subprocess.run(["bash", "-c", f'. "{h}/env.sh"; spread_perm {k}'], capture_output=True, text=True, env=env, check=True).stdout.strip()
    ran = "".join(a for _t, a in sorted((json.load(open(f"{d}/n_crudcell.{a}.{k}.meta"))["t0"], a) for a in "AZPBEFGH"))
    assert ran == want, (k, ran, want)
print("order really run in rounds 0..14 equals spread_perm; every arm used its own tree (Z the tree of A); 120 runs, every one CHECK ok")
s = open(out + "/ab-score.md").read()
assert "SPREAD READING 2: BUILD EFFECT" in s and "VARIANT spread" in s.split("\n")[0], s[:500]
i = s.index("## SPREAD READING")
print(s[i:i + 6000])
PYEOF
cat "$OUT5/arms.txt" | sed -n '1,9p' | cut -c1-170
step "6. a FAKE host: mini_deploy.sh through a fake ssh (first deploy, then increment), then prep and a short run from the deployed copy"
mkdir -p "$SB/bin" "$SB/host"
cat > "$SB/bin/ssh" <<'EOF'
#!/usr/bin/env bash
# fake ssh of dry_spread.sh: host fake-mini is the directory $FAKE_HOME; nothing leaves this machine
args=("$@"); i=0
while [ "$i" -lt "${#args[@]}" ] && [[ "${args[$i]}" == -* ]]; do case ${args[$i]} in -o|-l|-p|-i|-e) i=$((i + 2));; *) i=$((i + 1));; esac; done
host=${args[$i]}; cmd="${args[*]:$((i + 1))}"
[ "$host" = fake-mini ] || { echo "fake ssh: unknown host $host" >&2; exit 255; }
case $cmd in hostname) echo fake-mini; exit 0;; "python3 -I - guard") cat > /dev/null; echo "guard: fake"; exit 0;; esac
cd "$FAKE_HOME" && exec bash -c "$cmd"
EOF
chmod +x "$SB/bin/ssh"
export FAKE_HOME=$SB/host MINI_HOST=fake-mini
PATH=$SB/bin:$PATH bash mini/mini_deploy.sh > "$SB/deploy1.out" 2>&1 || { tail -n 20 "$SB/deploy1.out"; die "fake deploy failed"; }
tail -n 3 "$SB/deploy1.out" | cut -c1-200
PATH=$SB/bin:$PATH bash mini/mini_deploy.sh increment > "$SB/deploy2.out" 2>&1 || { tail -n 20 "$SB/deploy2.out"; die "fake increment deploy failed"; }
tail -n 2 "$SB/deploy2.out" | cut -c1-200
R=$FAKE_HOME/studies/native-update-bisect-20261114
for f in repros/native-update-bisect-20261114/{env-spread.sh,run_spread.sh,run_one_spread.sh,prep_spread.sh,score.py,spread-builds.tsv,estimate_spread.py,spread_order_check.py,spread_fake_worker.py,mini/mini_run.sh} tools/ab.py kit/lanes.py; do [ -s "$R/$f" ] || die "missing on the fake host: $f"; done
nw=$(find "$R/base/src" -name '*.whl' | wc -l); [ "$nw" = 9 ] || die "$nw wheels on the fake host, expected 9"
( cd "$R" && sha256sum -c --quiet DEPLOY.sha256 ) && echo "fake host: 9 wheels and every file match DEPLOY.sha256 ($(wc -l < "$R/DEPLOY.sha256") lines); .deployed has $(wc -l < "$R/.deployed") lines"
S2=$R/repros/native-update-bisect-20261114
( cd "$S2" && NUB_BASE=$R/base bash prep_spread.sh all > "$SB/prep-host.out" 2>&1 && MINI_ROOT=$R LANE_ROOT=$SB/lane MINI_KIT=$R/kit MINI_JOB=native-update-bisect NIGHT_DRY=1 NIGHT_LOCK=$SB/dry2.lock CPUS=14,15 NUB_SCALE=smoke NROUNDS=2 MAXR=2 OUT=$SB/out6 STUDY_UNITS="n_crudcell:AZPBEFGH" SCORE_NOISE=none bash run_spread.sh > "$SB/run6.out" 2>&1 ) || { tail -n 20 "$SB/prep-host.out" "$SB/run6.out"; die "prep or run from the deployed copy failed"; }
[ "$(ls "$SB"/out6/ab/*.txt | wc -l)" = 24 ] && echo "deployed copy: prep ok, rounds 0..2 ran (24 runs)"
step "7. refusals"
( export CPUS=4,6; NUB_SCALE=full bash run_spread.sh > "$SB/ref1.out" 2>&1 ) && die "run_spread.sh did not refuse fake wheels on the timed threads" || grep -a -q 'NUB_SPREAD_FAKE' "$SB/ref1.out" && echo "refused: fake wheels on the timed threads 4,6"
( MINI_HOST=mini PATH=$SB/bin:$PATH bash mini/mini_deploy.sh > "$SB/ref2.out" 2>&1 ) && die "mini_deploy.sh did not refuse fake wheels for the real host name" || grep -a -q 'fake-mini' "$SB/ref2.out" && echo "refused: fake wheels to the host name mini"
( unset NUB_SPREAD_FAKE; MINI_HOST=fake-mini PATH=$SB/bin:$PATH bash mini/mini_deploy.sh > "$SB/ref3.out" 2>&1 ) && die "mini_deploy.sh did not refuse the fake host without fake wheels" || grep -a -q 'fake-mini' "$SB/ref3.out" && echo "refused: the fake host with real wheels"
echo; echo "dry_spread.sh ok: sandbox $SB"
