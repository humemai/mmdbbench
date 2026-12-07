#!/usr/bin/env bash
# mini_gate_deploy.sh [--refresh-kit] [--integration VERSION] [--cand TAG ...] (2026-11-15; REMOVE WHEN: the post4 mini study is finished). ON THE LAPTOP (not in SHA256SUMS.mini, it never runs on the mini): puts the wheels and
# selector files of the integration gate and of fix candidates on the mini (README amendments 6 and 7). Every part is safe beside a running study except --refresh-kit.
# --integration VERSION: cand/integration-VERSION.pair and .env of the laptop kit (written by its make_integration_env.sh, amendment 10) are copied BYTE FOR BYTE, so both hosts source the same pair; the B pair wheels of the .pair
#   file and the PUBLISHED native post3 wheel are sent; integration-VERSION-pub.env (native units only, same B pair, written here and kept in this kit's gate/) is installed; mini_run.sh exports GLUE_A_NATIVE=published for a
#   selector ending in -pub, so A and Z are the PyPI native post3 wheel (the kit's own switch; the registered scripts only know the arms A, B, Z).
# --cand TAG: cand/TAG.env of the laptop kit (390fix, 393fix, 395fix, ...) and the wheels it names are copied.
# Wheels go by rsync --partial with the receiver at nice 19, idle I/O class, on the harness cores 18,19 (never the timed pair 4,6); sha256 compared on the mini; DEPLOY.sha256 on the mini gets the env, pair and wheel lines (new
# file + mv; a running study keeps its copy) and is verified there.
# --refresh-kit (ONLY while no run_ab.sh, mini_run.sh or mini_queue.sh is alive on the mini; refused otherwise): replaces the mini's copy of post4_ab.py, SHA256SUMS, README.md and make_integration_env.sh with the laptop kit's
#   current bytes (only these differ from the first deploy; every other kit file has the same sha256 on both hosts) and refreshes their DEPLOY lines; the caller then runs `sha256sum -c SHA256SUMS` on the mini.
set -euo pipefail
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
REFRESH=0; INTEG=""; CANDS=()
while [ $# -gt 0 ]; do
  case $1 in
    --refresh-kit) REFRESH=1;;
    --integration) shift; INTEG=${1:?VERSION};;
    --cand) shift; CANDS+=("${1:?TAG}"); while [ $# -gt 1 ] && [ "${2#--}" = "$2" ]; do CANDS+=("$2"); shift; done;;
    *) echo "usage: mini_gate_deploy.sh [--refresh-kit] [--integration VERSION] [--cand TAG ...]" >&2; exit 2;;
  esac
  shift
done
case $INTEG in *[!0-9a-z.]*) echo "VERSION must be [0-9a-z.]+" >&2; exit 2;; esac
M=${MINI_HOST:-mini}
LK=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/post4-glue-ab-laptop-20261114
KIT=$(cd "$(dirname "$0")/.." && pwd)
R=studies/post4-glue-ab-20261115; ST=$R/repros/post4-glue-ab-laptop-20261114
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
ADD=$T/deploy.add; : > "$ADD"; WH=$T/wheels.sha; : > "$WH"
LOG=$BUILD_SCRATCH/post4-integration-wheels/mini-transfer.log

if [ "$REFRESH" = 1 ]; then
  busy=$(ssh -n -o BatchMode=yes "$M" "bash -c \"pgrep -f '[r]un_ab.sh|[m]ini_run.sh|[m]ini_queue.sh' | wc -l\"") || true
  [ "${busy:-1}" = 0 ] || { echo "a run_ab.sh, mini_run.sh or mini_queue.sh is alive on the mini ($busy): --refresh-kit refused" >&2; exit 3; }
fi

sendw() { # sendw PATH SHA: verify on the laptop, copy at low priority, remember for the check and the DEPLOY lines
  [ -f "$1" ] && [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$2" ] || { echo "laptop: $1 is missing or has another sha256 than $2" >&2; exit 2; }
  grep -q -F -- "  $1" "$WH" && return 0
  ssh -n -o BatchMode=yes "$M" "mkdir -p $(dirname "$1")"
  nice -n 19 ionice -c3 rsync -t --partial --inplace --bwlimit=8000 --rsync-path="nice -n 19 ionice -c3 taskset -c 18,19 rsync" "$1" "$M:$(dirname "$1")/"
  printf '%s  %s\n' "$2" "$1" >> "$WH"
}
put() { # put SRC DESTREL: new file + mv on the mini, and a DEPLOY line for it
  scp -q "$1" "$M:$ST/$2.new"
  ssh -n -o BatchMode=yes "$M" "mv \$HOME/$ST/$2.new \$HOME/$ST/$2"
  printf '%s  repros/post4-glue-ab-laptop-20261114/%s\n' "$(sha256sum "$1" | cut -d' ' -f1)" "$2" >> "$ADD"
}
pairvar() { ( . "$1"; eval "echo \"\${$2:-}\"" ); }

date -u +"%Y-%m-%dT%H:%M:%SZ mini_gate_deploy start (integration=${INTEG:--} cands=${CANDS[*]:--} refresh=$REFRESH)" >> "$LOG"
if [ -n "$INTEG" ]; then
  PAIR=$LK/cand/integration-$INTEG.pair; ENVF=$LK/cand/integration-$INTEG.env
  [ -f "$PAIR" ] && [ -f "$ENVF" ] || { echo "no $PAIR / $ENVF: the laptop kit's make_integration_env.sh writes them" >&2; exit 2; }
  sendw "$(pairvar "$PAIR" GLUE_B_NATIVE_WHL)" "$(pairvar "$PAIR" GLUE_B_NATIVE_SHA256)"
  sendw "$(pairvar "$PAIR" GLUE_B_JVM_WHL)" "$(pairvar "$PAIR" GLUE_B_JVM_SHA256)"
  read -r PW PS < <(bash -c '. "$1"; echo "$WHL_A_native_published $SHA_A_native_published"' _ "$LK/env.sh")
  sendw "$PW" "$PS"
  mkdir -p "$KIT/gate"
  cat > "$KIT/gate/integration-$INTEG-pub.env" << EOT
# the PUBLISHED-NATIVE study of the integration gate $INTEG (mini README amendments 6 and 7): the native units of UNITS_ALL, the B pair of integration-$INTEG.pair, A and Z = the PyPI native post3 wheel (mini_run.sh exports GLUE_A_NATIVE=published for this selector). NOT interleaved with the gate's A and B.
. "\$H_ENV/cand/integration-$INTEG.pair"
BACKENDS="native"
GLUE_CAND_PRS=""
UNITS=\$(for e in \$UNITS_ALL; do case \$e in n_*) printf '%s ' "\$e";; esac; done)
EOT
  bash -n "$KIT/gate/integration-$INTEG-pub.env"
  put "$PAIR" "cand/integration-$INTEG.pair"
  put "$ENVF" "cand/integration-$INTEG.env"
  put "$KIT/gate/integration-$INTEG-pub.env" "cand/integration-$INTEG-pub.env"
fi
for tag in ${CANDS[@]+"${CANDS[@]}"}; do
  F=$LK/cand/$tag.env; [ -f "$F" ] || { echo "no $F" >&2; exit 2; }
  for be in NATIVE JVM; do
    w=$(pairvar "$F" "GLUE_B_${be}_WHL"); s=$(pairvar "$F" "GLUE_B_${be}_SHA256")
    [ -z "$w" ] || sendw "$w" "$s"
  done
  put "$F" "cand/$tag.env"
done
if [ "$REFRESH" = 1 ]; then
  for f in post4_ab.py SHA256SUMS README.md make_integration_env.sh; do put "$LK/$f" "$f"; done
  ssh -n -o BatchMode=yes "$M" "chmod a+x \$HOME/$ST/make_integration_env.sh"
fi
if [ -s "$WH" ]; then
  scp -q "$WH" "$M:$R/gate-wheels.sha"
  ssh -n -o BatchMode=yes "$M" "bash -c 'cd \$HOME/$R && nice -n 19 sha256sum -c gate-wheels.sha && rm -f gate-wheels.sha'" || { echo "a wheel differs on the mini" >&2; exit 4; }
  cat "$WH" >> "$ADD"
fi
scp -q "$ADD" "$M:$R/DEPLOY.add"
cat > "$T/apply.sh" << 'EOT'
set -e
cd "$HOME/$1"
cp -p DEPLOY.sha256 "DEPLOY.sha256.bak-$2"
awk 'NR==FNR{p[$2]=1; next} !($2 in p)' DEPLOY.add DEPLOY.sha256 > DEPLOY.sha256.new
cat DEPLOY.add >> DEPLOY.sha256.new
mv DEPLOY.sha256.new DEPLOY.sha256
rm -f DEPLOY.add
nice -n 19 sha256sum -c --quiet DEPLOY.sha256 && echo DEPLOY.sha256-ok
EOT
scp -q "$T/apply.sh" "$M:$R/gate-apply.sh"
ssh -n -o BatchMode=yes "$M" "bash \$HOME/$R/gate-apply.sh $R deploy-$(date -u +%H%M%S); rm -f \$HOME/$R/gate-apply.sh"
date -u +"%Y-%m-%dT%H:%M:%SZ mini_gate_deploy end" >> "$LOG"
echo "mini_gate_deploy done (integration=${INTEG:--} cands=${CANDS[*]:--} refresh=$REFRESH)"
