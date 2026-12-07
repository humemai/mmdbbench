#!/usr/bin/env bash
# mini_deploy.sh [PR ...] (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). Runs on the LAPTOP. Copies the REGISTERED laptop study folder (repros/post4-glue-ab-laptop-20261114: scripts, SHA256SUMS, figures.tsv, cand/*.env)
# byte for byte, this kit's mini/ folder, the mini night_lib (installed at repros/laptop-night-queue-20261022/night_lib.sh, the path run_ab.sh sources), tools/ab.py and tools/post1_identity_check.py, and the lane kit's lanes.py into
# ~/studies/post4-glue-ab-20261115 on the mini, and the WHEELS at the SAME ABSOLUTE PATHS under ~/build-scratch as on the laptop (both hosts are user tk with home ~, so env.sh and cand/*.env work unchanged): the baseline first
# (the CI-built post3 native wheel and the PyPI post3 JVM wheel), then the candidate wheels in the order given (default: 390 391 then the rest of the laptop's order). Every sha256 is verified on the mini afterwards (DEPLOY.sha256).
# Starts no job; the rsync runs at nice 19, ionice idle; resumable (rsync --partial); files already on the mini with the right checksum are skipped. MINI_BWLIMIT=KB/s caps it; MINI_HOST (default mini).
set -euo pipefail
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
H=$(cd "$(dirname "$0")" && pwd); K=$(cd "$H/.." && pwd); NB=$(cd "$K/../.." && pwd); S=$NB/repros/post4-glue-ab-laptop-20261114
M=${MINI_HOST:-mini}; R=studies/post4-glue-ab-20261115; ST=$R/repros/post4-glue-ab-laptop-20261114
PRS=${*:-390 391 389 392 393 394 395 396 397 398}
die() { echo "mini_deploy.sh: $*" >&2; exit 1; }
[ "$(ssh -o BatchMode=yes -o ConnectTimeout=30 "$M" hostname)" = mini ] || die "ssh $M did not reach the host 'mini'"
( cd "$S" && sha256sum -c --quiet SHA256SUMS ) || die "a laptop study file differs from its SHA256SUMS"
( cd "$H" && sha256sum -c --quiet SHA256SUMS.mini ) || die "a mini script differs from SHA256SUMS.mini (refresh it after an edit)"
. "$S/env.sh"   # WHL_A_native, WHL_A_jvm, SHA_A_*: the baseline wheels of the laptop
RS() { rsync -a --checksum --partial --rsync-path='nice -n 19 ionice -c3 rsync' ${MINI_BWLIMIT:+--bwlimit="$MINI_BWLIMIT"} "$@"; }
STUDY_FILES="README.md SHA256SUMS env.sh post4_ab.py run_ab.sh run_one.sh prep.sh score.py estimate.py dry.sh get_candidate.sh get_published.sh figures.tsv"
MINI_FILES="mini_env.sh night_lib_mini.sh mini_watch.py mini_run.sh mini_dry.sh mini_deploy.sh mini_queue.sh SHA256SUMS.mini"
echo "== small files"
ssh "$M" "mkdir -p $ST/mini/bin $ST/cand $R/repros/laptop-night-queue-20261022 $R/tools $R/kit $R/base $R/work $R/dry \$HOME/build-scratch"
( cd "$S" && RS $STUDY_FILES "$M:$ST/" && RS cand/*.env "$M:$ST/cand/" )
( cd "$H" && RS $MINI_FILES "$M:$ST/mini/" && RS bin/unzip "$M:$ST/mini/bin/" )
RS "$H/night_lib_mini.sh" "$M:$R/repros/laptop-night-queue-20261022/night_lib.sh"
RS "$NB/tools/ab.py" "$NB/tools/post1_identity_check.py" "$M:$R/tools/"
# estimate.py (run by dry.sh) reads the post3 gate's per-run timings: ../post3-glue-ab-laptop-20261114/gate2/ab/*.meta (504 small files, 6.5 MB with their txt, but only the .meta files are read)
ssh "$M" "mkdir -p $R/repros/post3-glue-ab-laptop-20261114/gate2/ab"
( cd "$NB/repros/post3-glue-ab-laptop-20261114/gate2/ab" && RS ./*.meta "$M:$R/repros/post3-glue-ab-laptop-20261114/gate2/ab/" )
RS "$NB/research/mini-ab-lanes-20261114/lanes.py" "$M:$R/kit/"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
line() { printf '%s  %s\n' "$(sha256sum "$1" | cut -d' ' -f1)" "$2"; }
WHEELS=("$WHL_A_native" "$WHL_A_jvm")
for pr in $PRS; do
  for be in native jvm; do w=$(. "$S/cand/$pr.env"; v=GLUE_B_${be^^}_WHL; echo "${!v:-}"); [ -z "$w" ] || [ ! -f "$w" ] || WHEELS+=("$w"); done
done
{ for f in $STUDY_FILES; do line "$S/$f" "$ST/$f"; done
  for f in "$S"/cand/*.env; do line "$f" "$ST/cand/$(basename "$f")"; done
  for f in $MINI_FILES; do line "$H/$f" "$ST/mini/$f"; done
  line "$H/bin/unzip" "$ST/mini/bin/unzip"
  line "$H/night_lib_mini.sh" "$R/repros/laptop-night-queue-20261022/night_lib.sh"
  line "$NB/tools/ab.py" "$R/tools/ab.py"; line "$NB/tools/post1_identity_check.py" "$R/tools/post1_identity_check.py"
  line "$NB/research/mini-ab-lanes-20261114/lanes.py" "$R/kit/lanes.py"
  for w in "${WHEELS[@]}"; do line "$w" "$w"; done
} | sed "s|  $R/|  |" > "$T/DEPLOY.sha256"
RS "$T/DEPLOY.sha256" "$M:$R/"
echo "== wheels (${#WHEELS[@]}, about 62 to 68 MB each; the baseline first, then the candidates in the order $PRS)"
for w in "${WHEELS[@]}"; do ssh "$M" "mkdir -p '$(dirname "$w")'" && RS "$w" "$M:$w"; echo "  copied $(basename "$(dirname "$(dirname "$w")")")/$(basename "$(dirname "$w")")/$(basename "$w")"; done
echo "== verify every sha256 on the mini"
ST_REL=${ST#"$R"/}   # relative to the study root on the mini; the remote login shell is zsh (an unmatched glob is an error), so the commands run in bash -c
ssh "$M" "bash -c 'cd \$HOME/$R && chmod +x $ST_REL/*.sh $ST_REL/mini/*.sh $ST_REL/mini/*.py $ST_REL/mini/bin/unzip && nice -n 19 ionice -c3 sha256sum -c --quiet DEPLOY.sha256 && echo DEPLOY.sha256: every file matches && date -Is >> .deployed'"
echo "deployed to mini:$R. Next on the mini: bash ~/$ST/mini/mini_dry.sh native   (then jvm: the JVM wheel ships its own JRE)"
