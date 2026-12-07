#!/usr/bin/env bash
# mini_deploy.sh [increment] (2026-11-14; REMOVE WHEN: the native-update-bisect study is finished). Runs on the LAPTOP, started by the owner. Copies the study, the mini scripts, the helper tools, the lane kit's guard (lanes.py) and the sha256-pinned wheels
# (the four of the registered study and, since amendment 5, the CI-built post3 wheel of the variant "rebuild") into the directory ~/studies/native-update-bisect-20261114 on the mini, and verifies every sha256 on the mini after the copy (DEPLOY.sha256, rewritten
# as the full list every time). It writes nothing outside that directory and starts nothing there. Same convention as cand_remote.sh (deploy needs no guard: it starts no job); under nice 19 and ionice idle on the mini.
#   (no argument)  the first deploy: refused when the mini already holds a finished deploy (.deployed) unless MINI_REDEPLOY=1. About 330 MB of wheels: at the 3.8 MB/s measured on 2026-11-04 about 90 minutes, resumable (rsync --partial).
#   increment      a later deploy over a finished one: the small files are re-synced by checksum, every wheel that is already on the mini is skipped (rsync --ignore-existing), so only the new wheel (about 62 MB) and the changed files travel.
# MINI_BWLIMIT=KB/s caps the transfer; MINI_HOST (default mini).
# Needs: SSH_AUTH_SOCK (set below to the laptop's agent socket), the wheels in the laptop's study copy (env.sh: ~/build-scratch/native-update-bisect-20261114/src; fetch.sh and fetch-rebuild.sh).
set -euo pipefail
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
H=$(cd "$(dirname "$0")" && pwd); S=$(cd "$H/.." && pwd); NB=$(cd "$S/../.." && pwd)
M=${MINI_HOST:-mini}; R=studies/native-update-bisect-20261114; ST=$R/repros/native-update-bisect-20261114
INC=0; case ${1:-} in increment) INC=1;; "") ;; *) echo "usage: mini_deploy.sh [increment]" >&2; exit 2;; esac
# README amendment 6: NUB_SPREAD_FAKE (fake wheels, dry_spread.sh) goes to the fake host fake-mini only, and fake-mini takes nothing else
if [ -n "${NUB_SPREAD_FAKE:-}" ]; then [ "$M" = fake-mini ] || { echo "mini_deploy.sh: NUB_SPREAD_FAKE (fake wheels) may only go to the fake host fake-mini, not to $M" >&2; exit 1; }; EXPECT_HOST=fake-mini
else [ "$M" != fake-mini ] || { echo "mini_deploy.sh: the fake host fake-mini takes fake wheels only (NUB_SPREAD_FAKE)" >&2; exit 1; }; EXPECT_HOST=mini; fi
unset NUB_ENV_VARIANT   # the registered arms of env.sh give the four wheel paths; the CI wheel has its own constants there
. "$S/env.sh"   # the laptop's wheel paths and pins: BASE, nub_whl, nub_sha, SRC_DIR_P3CI, FILE_P3CI, SHA_P3CI
[ -z "${NUB_SPREAD_FAKE:-}" ] || . "$NUB_SPREAD_FAKE/fake-pins.sh"   # dry runs only: the fake pins
die() { echo "mini_deploy.sh: $*" >&2; exit 1; }
WHEELS=(); WSHAS=()
for a in A B C D; do WHEELS+=("$(nub_whl "$a")"); WSHAS+=("$(nub_sha "$a")"); done
WHEELS+=("$SRC_DIR_P3CI/$FILE_P3CI"); WSHAS+=("$SHA_P3CI")
# README amendment 6: the four CI builds of the variant spread (arms E F G H, our own artifacts): fetch-spread.sh copies them into $SRC and checks sha256, tsv, library and commit by script; their path and pin come from env-spread.sh
[ -n "${NUB_SPREAD_FAKE:-}" ] || bash "$S/fetch-spread.sh" || die "fetch-spread.sh failed: the four spread wheels are not ready"
while read -r w s; do WHEELS+=("$w"); WSHAS+=("$s"); done < <(export NUB_ENV_VARIANT=env-spread.sh; . "$S/env.sh"; nub_spread_new_wheels)
echo "== local checks"
for i in "${!WHEELS[@]}"; do w=${WHEELS[$i]}; [ -f "$w" ] || die "no wheel $w (fetch.sh or fetch-rebuild.sh first)"; [ "$(sha256sum "$w" | cut -d' ' -f1)" = "${WSHAS[$i]}" ] || die "wheel $w has another sha256 than the pin"; done
( cd "$S" && sha256sum -c --quiet SHA256SUMS ) || die "a study file differs from SHA256SUMS"
( cd "$H" && sha256sum -c --quiet SHA256SUMS.mini ) || die "a mini script differs from SHA256SUMS.mini (refresh it after an edit)"
[ "$(ssh -o BatchMode=yes -o ConnectTimeout=30 "$M" hostname)" = "$EXPECT_HOST" ] || die "ssh $M did not reach the host '$EXPECT_HOST'"
if ssh "$M" "test -e $R/.deployed"; then
  [ "$INC" = 1 ] || [ "${MINI_REDEPLOY:-0}" = 1 ] || die "$R on the mini already holds a finished deploy (.deployed); use 'increment', or MINI_REDEPLOY=1 for a full deploy again"
else
  [ "$INC" = 0 ] || die "increment needs a finished first deploy on the mini (.deployed): run mini_deploy.sh without an argument"
fi
echo "note: the lane kit's guard on the mini right now (informational, a deploy starts no job): $(ssh "$M" 'python3 -I - guard' < "$NB/research/mini-ab-lanes-20261114/lanes.py" 2> /dev/null | tail -n 1)"
RS() { rsync -a --checksum --partial --rsync-path='nice -n 19 ionice -c3 rsync' ${MINI_BWLIMIT:+--bwlimit="$MINI_BWLIMIT"} "$@"; }
echo "== copy (small files first)"
ssh "$M" "mkdir -p $ST/mini/bin $R/repros/laptop-night-queue-20261022 $R/tools $R/kit $R/base/src $R/work $R/dry"
STUDY_FILES="README.md PINS SHA256SUMS env.sh env-rebuild.sh env-spread.sh bisect_ab.py dry.sh dry_spread.sh estimate.py estimate_spread.py fetch.sh fetch-rebuild.sh fetch-spread.sh prep.sh prep_spread.sh prs-between.txt prs_between.sh run_ab.sh run_one.sh run_spread.sh run_one_spread.sh score.py spread-builds.tsv spread_fake_worker.py spread_order_check.py"
MINI_FILES="mini_env.sh night_lib_mini.sh mini_watch.py mini_run.sh mini_dry.sh mini_deploy.sh after_oltp_then_study.sh estimate_mini.py README.md SHA256SUMS.mini"
( cd "$S" && RS $STUDY_FILES "$M:$ST/" )
( cd "$H" && RS $MINI_FILES "$M:$ST/mini/" && RS bin/unzip "$M:$ST/mini/bin/" )
RS "$H/night_lib_mini.sh" "$M:$R/repros/laptop-night-queue-20261022/night_lib.sh"
RS "$NB/tools/ab.py" "$NB/tools/post1_identity_check.py" "$M:$R/tools/"
RS "$NB/research/mini-ab-lanes-20261114/lanes.py" "$M:$R/kit/"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
line() { printf '%s  %s\n' "$(sha256sum "$1" | cut -d' ' -f1)" "$2"; }
{ for f in $STUDY_FILES; do line "$S/$f" "$ST/$f"; done
  for f in $MINI_FILES bin/unzip; do line "$H/$f" "$ST/mini/$f"; done
  line "$H/night_lib_mini.sh" "$R/repros/laptop-night-queue-20261022/night_lib.sh"
  line "$NB/tools/ab.py" "$R/tools/ab.py"; line "$NB/tools/post1_identity_check.py" "$R/tools/post1_identity_check.py"
  line "$NB/research/mini-ab-lanes-20261114/lanes.py" "$R/kit/lanes.py"
  for i in "${!WHEELS[@]}"; do w=${WHEELS[$i]}; printf '%s  %s\n' "${WSHAS[$i]}" "$R/base/${w#"$BASE"/}"; done
} | sed "s|  $R/|  |" > "$T/DEPLOY.sha256"
RS "$T/DEPLOY.sha256" "$M:$R/"
echo "== wheels (${#WHEELS[@]}, about 66 MB each, resumable$([ "$INC" = 1 ] && echo '; increment: wheels already on the mini are skipped'))"
for w in "${WHEELS[@]}"; do ( cd "$BASE" && RS ${INC:+$([ "$INC" = 1 ] && echo --ignore-existing)} -R "${w#"$BASE"/}" "$M:$R/base/" ); done
echo "== verify every sha256 on the mini"
ssh "$M" "cd $R && chmod +x ${ST#"$R"/}/*.sh ${ST#"$R"/}/mini/*.sh ${ST#"$R"/}/mini/*.py ${ST#"$R"/}/mini/bin/unzip && nice -n 19 ionice -c3 sha256sum -c --quiet DEPLOY.sha256 && echo 'DEPLOY.sha256: every file matches' && echo \"\$(date -Is) $([ "$INC" = 1 ] && echo increment || echo full)\" >> .deployed" || die "a file on the mini differs from DEPLOY.sha256 after the copy"
echo "deployed to mini:$R. Next (the mini must be idle): ssh $M 'bash ~/$ST/mini/mini_dry.sh'   (variant rebuild or spread: prefix the command with MINI_VARIANT=rebuild or MINI_VARIANT=spread; mini/README.md sections 9, 12 and 13; the spread variant needs 'increment')"
