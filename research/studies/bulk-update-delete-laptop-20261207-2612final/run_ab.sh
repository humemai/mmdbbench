#!/usr/bin/env bash
# run_ab.sh: the Worker runs `bash ./run_ab.sh` here with OUT=smoke (tiny scale, 2 rounds, never a result) or OUT=main (full scale, rounds 0..NROUNDS, round 0 dropped).
# Per round, per unit (wheel, workload, N: config.env), every arm of the unit once, in the arm string rotated by half the round number and reversed on odd rounds (ABBA style).
# One run per call of run_one.sh; rows go to OUT/rows.jsonl (resumable: a done run is not repeated); OUT/analysis.txt is score.py's text.
# Exit 0 done, 2 refused, 3 three runs in a row without CHECK ok, 4 a pin differs.
# Env: NROUNDS (override), STUDY_DRY=1 (no lane check: a rehearsal elsewhere), STUDY_WORK (scratch, default work/ here), CPUS (pin override).
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
cd "$H"
. "$H/config.env"
OUT="${OUT:?OUT must be smoke or main}"
case "$OUT" in
smoke) UNITS="$SMOKE_UNITS"; N="${NROUNDS:-2}" ;;
main) UNITS="$FULL_UNITS"; N="${NROUNDS:-12}" ;;
*) echo "run_ab.sh: OUT must be smoke or main (got '$OUT')" >&2; exit 2 ;;
esac
(sha256sum --quiet -c SHA256SUMS) || { echo "run_ab.sh: the kit differs from SHA256SUMS" >&2; exit 2; }
if [ "${STUDY_DRY:-0}" != 1 ]; then
    case "${HUMEM_HOST_LANE:-}" in compare* | timed | solo) ;; *) echo "run_ab.sh: needs a Worker lane (HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-}); STUDY_DRY=1 for a rehearsal" >&2; exit 2 ;; esac
fi
if [ "$OUT" = main ] && ! [ -f smoke/PASS ]; then echo "run_ab.sh: run OUT=smoke first (it writes smoke/PASS)" >&2; exit 2; fi
export STUDY_WORK="${STUDY_WORK:-$H/work}"
mkdir -p "$OUT" "$STUDY_WORK"
bash fetch_wheels.sh > "$OUT/wheels.txt"
touch "$OUT/rows.jsonl"
{
    printf 'started %s\nhost %s\nkernel %s\nout %s\nkit %s\nlane %s cpus %s\nunits %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)" "${HUMEM_HOST_LANE:-}" "${HUMEM_HOST_CPUS:-}" "$UNITS"
    printf 'Cpus_allowed_list %s\n' "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    grep -m1 'model name' /proc/cpuinfo
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    printf 'cgroup memory.max %s\n' "$(cat /sys/fs/cgroup/"$(cut -d: -f3 /proc/self/cgroup)"/memory.max 2> /dev/null || echo unknown)"
    df -h "$STUDY_WORK" | tail -1
} >> "$OUT/env.txt"
# templates (untimed, once per wheel and N; resumable)
for u in $UNITS; do
    IFS=: read -r wh wl n arms <<< "$u"
    [ -s "$STUDY_WORK/tpl-$wh-$n/manifest.json" ] && continue
    echo "template $wh $n" >> "$OUT/env.txt"
    MAKE_TEMPLATE=1 bash run_one.sh "$wh" upd A "$n" > "$OUT/template-$wh-$n.txt" 2>&1 || { echo "run_ab.sh: template $wh $n failed, see $OUT/template-$wh-$n.txt" >&2; exit 3; }
    grep -q '^TEMPLATE ok' "$OUT/template-$wh-$n.txt" || { echo "run_ab.sh: template $wh $n has no TEMPLATE ok line" >&2; exit 3; }
done
perm() { local a=$1 k=$2 s r; s=$(((k / 2) % ${#a})); r="${a:s}${a:0:s}"; if [ $((k % 2)) = 1 ]; then r=$(printf '%s' "$r" | rev); fi; echo "$r"; }
fail=0
for ((k = 0; k <= N; k++)); do
    for u in $UNITS; do
        IFS=: read -r wh wl n arms <<< "$u"
        order="$(perm "$arms" "$k")"
        for ((j = 0; j < ${#order}; j++)); do
            arm="${order:j:1}"
            if grep -q "\"unit\": \"$wh-$wl-$n\", \"round\": $k, \"arm\": \"$arm\"," "$OUT/rows.jsonl"; then continue; fi
            t0=$(date +%s.%N)
            set +e
            bash "$H/run_one.sh" "$wh" "$wl" "$arm" "$n" > "$OUT/last.out" 2> "$OUT/last.err"
            rc=$?
            set -e
            t1=$(date +%s.%N)
            python3 -I - "$OUT/rows.jsonl" "$wh-$wl-$n" "$k" "$arm" "$rc" "$t0" "$t1" "$OUT/last.out" << 'PY'
import json, sys
path, unit, k, arm, rc, t0, t1, outp = sys.argv[1:9]
res, check, info = {}, False, ""
for line in open(outp, errors="replace"):
    p = line.split()
    if line.startswith("RESULT ") and len(p) >= 3:
        try:
            res[p[1]] = float(p[2])
        except ValueError:
            pass
    elif line.startswith("CHECK ok"):
        check = True
    elif line.startswith("INFO ") or line.startswith("CHECK FAILED") or line.startswith("Traceback") or "Error" in line or "Exception" in line:
        info = (info + " | " + line.strip())[:400]
rc = int(rc)
if not check and rc == 0:
    rc = 1
with open(path, "a") as f:
    f.write(json.dumps({"unit": unit, "round": int(k), "arm": arm, "rc": rc, "value": res.get("wall_s", 0.0), "t0": float(t0), "t1": float(t1), "res": res, "note": info if rc else ""}) + "\n")
PY
            if [ "$rc" != 0 ]; then
                fail=$((fail + 1)); cp "$OUT/last.out" "$OUT/fail-$wh-$wl-$n-r$k-$arm.out"; cp "$OUT/last.err" "$OUT/fail-$wh-$wl-$n-r$k-$arm.err"
            else fail=0; fi
            [ "$fail" -lt 3 ] || { echo "run_ab.sh: three failed runs in a row: stop" >&2; python3 -I "$H/score.py" "$OUT" > "$OUT/analysis.txt" || true; exit 3; }
        done
    done
done
python3 -I "$H/score.py" "$OUT" > "$OUT/analysis.txt"
nfail=$(python3 -I -c "import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l)['rc'] != 0))" "$OUT/rows.jsonl")
[ "$OUT" != smoke ] || { [ "$nfail" = 0 ] && sha256sum SHA256SUMS | cut -d' ' -f1 > smoke/PASS; }
cat "$OUT/analysis.txt"
exit 0
