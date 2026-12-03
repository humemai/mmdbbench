#!/usr/bin/env bash
# Study folder of the table lanes, third parallel pass (humemai/mmdbbench#302, #118, registration PREREG-parallel-v3.md). The Worker starts it as
# `bash ./run_ab.sh` with OUT=<claim>. Claims, in this order, one after the other (each reads what the earlier ones wrote under $TL_WORK):
#   check        hash check of the SF1 data of the first pass, and the workset            (untimed)
#   load         one load per engine into the new $TL_WORK                                 (untimed)
#   qualify      the answers again, with the specification's q17 answer (#281)             (untimed)
#   reuse        import the first pass's solo rows (SHA-256 checked), then solo runs of q17 on three engines   (timed, solo)
#   plan         classes, rounds with their anchors, the A/A cells                          (seconds)
#   par-r1       round 1 and the start A/A checks; the filler gap gate stops the pass if it fails
#   par-r2-5, par-r6-10, par-r11-15, par-r16-20   the other rounds; the last one ends with the end A/A checks
#   analyze      verdicts.json and verdicts.md                                              (seconds)
# Every phase is the harness's repo/experiments/tablelanes/run_ab.sh, byte for byte from the commit in README.txt, with the environment of config.env.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${OUT:?OUT names the claim}"
ROUNDS=""; ONLY=""
case "$OUT" in
  check|load|qualify|plan|analyze) PHASE=$OUT ;;
  reuse) PHASE=reuse; ONLY=q17 ;;
  par-r1) PHASE=parallel; ROUNDS=1-1 ;;
  par-r2-5) PHASE=parallel; ROUNDS=2-5 ;;
  par-r6-10) PHASE=parallel; ROUNDS=6-10 ;;
  par-r11-15) PHASE=parallel; ROUNDS=11-15 ;;
  par-r16-20) PHASE=parallel; ROUNDS=16-20 ;;
  *) echo "unknown claim OUT=$OUT" >&2; exit 2 ;;
esac
export PATH="$HOME/.local/bin:$PATH"
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: rebuild the folder, never edit it" >&2; exit 2; }
set -a; . ./config.env; set +a
mkdir -p "$OUT" "$TL_WORK"
rc=0
OUT=$PHASE TL_ROUNDS=$ROUNDS TL_ONLY=$ONLY bash ./repo/experiments/tablelanes/run_ab.sh || rc=$?
# the small results (rows, forms, schedule, verdicts) next to the Worker's claim folder; the stores and run folders stay in TL_WORK
rsync -a --exclude=/store --exclude=/run "$TL_WORK"/ "$OUT"/work/ || true
exit "$rc"
