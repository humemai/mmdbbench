#!/usr/bin/env bash
# The study folder of the parallel pass (humemai/mmdbbench#195). The Worker starts it on the SOLO lane as `bash ./run_ab.sh` with OUT=<claim> in the
# environment: m1 (smoke), q01.. (the schedule's claims), t1 or t2 (top-ups of invalid runs), each with an optional -r2. pair_driver.py runs at most two
# cells at once on cpus 0-5 and 6-11; everything is written below ./$OUT and ./slot; the Worker adds ./$OUT/lane-evidence.json.
# Exit status: 0 every data run PASS, 2 usage or sums differ, 4 a precondition failed, 5 REFUSED, 6 a data run failed (a top-up repeats it), 7 only runs
# at their cap, 8 the throttle stop rule (queue nothing more), 124 the time limit.
# CMP_LOCAL=1 is the laptop rehearsal only (rehearse.sh): never a result.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
if ! [[ "$OUT" =~ ^(m1|q[0-9]{2}|t[12])(-r[0-9])?$ ]]; then
    echo "OUT must be m1, q01.., t1 or t2, with an optional -r2 (got '$OUT')" >&2
    exit 2
fi
export OUT
sha256sum --quiet -c SHA256SUMS || {
    echo "the files differ from SHA256SUMS: a partial copy or an edit; rebuild the folder, never edit it" >&2
    exit 2
}
mkdir -p "$HERE/$OUT"
# time limit: twice the claim's predicted seconds plus an hour (a top-up: PAR_TOPUP_MAX_SECONDS)
limit="$(python3 -c '
import json, os
s = json.load(open("schedule.json"))["claims"].get(os.environ["OUT"].split("-")[0])
print(int(2 * s["predicted_s"] + 3600) if s else int(os.environ["PAR_TOPUP_MAX_SECONDS"]))')"
rc=0
timeout -k 120 "$limit" python3 "$HERE/pair_driver.py" >>"$HERE/$OUT/stdout.txt" 2>&1 || rc=$?
cat "$HERE/$OUT/SUMMARY.txt" 2>/dev/null || tail -n 40 "$HERE/$OUT/stdout.txt"
exit "$rc"
