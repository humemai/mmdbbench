#!/usr/bin/env bash
# run_ab.sh: the Worker runs `bash ./run_ab.sh` here with OUT=smoke (tiny scale, 2 rounds, never a result) or OUT=main (full scale, rounds
# 0..12, round 0 dropped). Arms A, B and Z (A again, the A/A control) in the order of the notes' drivers: the arm string rotated by half the
# round number, reversed on odd rounds. One run per call of run_one.sh; rows go to OUT/rows.jsonl (resumable: a done run is not repeated);
# OUT/analysis.txt is score.py's text. Exit 0 done, 2 refused, 3 a run failed, 75 not used here.
# Env: NROUNDS (override), STUDY_DRY=1 (no lane check: a rehearsal on a laptop), STUDY_WORK (scratch, default work/ here).
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
cd "$H"
OUT="${OUT:?OUT must be smoke or main}"
case "$OUT" in
smoke) export STUDY_SCALE=smoke; N="${NROUNDS:-2}" ;;
main) export STUDY_SCALE=full; N="${NROUNDS:-12}" ;;
*) echo "run_ab.sh: OUT must be smoke or main (got '$OUT')" >&2; exit 2 ;;
esac
(sha256sum --quiet -c SHA256SUMS) || { echo "run_ab.sh: the kit differs from SHA256SUMS" >&2; exit 2; }
if [ "${STUDY_DRY:-0}" != 1 ]; then
    case "${HUMEM_HOST_LANE:-}" in compare* | timed | solo) ;; *) echo "run_ab.sh: needs a Worker lane (HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-}); STUDY_DRY=1 for a rehearsal" >&2; exit 2 ;; esac
fi
if [ "$OUT" = main ] && ! [ -f smoke/PASS ]; then echo "run_ab.sh: run OUT=smoke first (it writes smoke/PASS)" >&2; exit 2; fi
mkdir -p "$OUT"
touch "$OUT/rows.jsonl"
{
    printf 'started %s\nhost %s\nkernel %s\nout %s\nkit %s\nlane %s cpus %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)" "${HUMEM_HOST_LANE:-}" "${HUMEM_HOST_CPUS:-}"
    printf 'Cpus_allowed_list %s\n' "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    grep -m1 'model name' /proc/cpuinfo
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
} >> "$OUT/env.txt"
perm() { local a=$1 k=$2 s r; s=$(((k / 2) % ${#a})); r="${a:s}${a:0:s}"; if [ $((k % 2)) = 1 ]; then r=$(printf '%s' "$r" | rev); fi; echo "$r"; }
fail=0
for ((k = 0; k <= N; k++)); do
    order="$(perm ABZ "$k")"
    for ((j = 0; j < 3; j++)); do
        arm="${order:j:1}"
        if grep -q "\"round\": $k, \"arm\": \"$arm\"," "$OUT/rows.jsonl"; then continue; fi
        t0=$(date +%s.%N)
        set +e
        line="$(bash "$H/run_one.sh" "$arm" 2> "$OUT/last.err" | tail -n 1)"
        rc=${PIPESTATUS[0]}
        set -e
        t1=$(date +%s.%N)
        python3 -I - "$OUT/rows.jsonl" "$k" "$arm" "$rc" "$t0" "$t1" "$line" << 'PY'
import json, sys
path, k, arm, rc, t0, t1, line = sys.argv[1:8]
try:
    d = json.loads(line)
    value, extra = float(d["value"]), d
except Exception:
    value, extra, rc = 0.0, {"raw": line[:200]}, rc if rc != "0" else "1"
with open(path, "a") as f:
    f.write(json.dumps({"round": int(k), "arm": arm, "rc": int(rc), "value": value, "t0": float(t0), "t1": float(t1), "extra": extra}) + "\n")
PY
        if [ "$rc" != 0 ]; then fail=$((fail + 1)); cp "$OUT/last.err" "$OUT/fail-r$k-$arm.err"; fi
        [ "$fail" -lt 3 ] || { echo "run_ab.sh: three failed runs: stop" >&2; exit 3; }
    done
done
python3 -I "$H/score.py" "$OUT" > "$OUT/analysis.txt"
[ "$OUT" != smoke ] || { [ "$fail" = 0 ] && sha256sum SHA256SUMS | cut -d' ' -f1 > smoke/PASS; }
cat "$OUT/analysis.txt"
exit $((fail > 0 ? 3 : 0))
