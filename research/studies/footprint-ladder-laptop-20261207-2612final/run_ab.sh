#!/usr/bin/env bash
# run_ab.sh: the Worker runs `bash ./run_ab.sh` here on the laptop lane solo or bulk with OUT=smoke or OUT=main.
# One fresh process per (rep, engine) with ladder.py, pinned to the lane's cores, at nice 19; rows go to OUT/rows.jsonl (resumable: a done run is not repeated);
# OUT/analysis.txt is score.py's text. Exit 0 done, 2 refused (kit, lane, label), 3 a run without its rows or a wrong row count, 4 a pin differs.
# Env: STUDY_DRY=1 (no lane check: a rehearsal; needs HUMEM_HOST_CPUS), STUDY_WORK (scratch dir on disk), OUT_ROOT (default: this folder).
set -u
H="$(cd "$(dirname "$0")" && pwd)"
cd "$H"
. "$H/config.env"
OUT="${OUT:?OUT must be smoke or main}"
case "$OUT" in
smoke) REPS="$REPS_SMOKE"; N1="$ROWS_FIRST_SMOKE"; N2="$ROWS_MORE_SMOKE"; NP="$POINT_SMOKE" ;;
main) REPS="$REPS_MAIN"; N1="$ROWS_FIRST"; N2="$ROWS_MORE"; NP="$POINT_QUERIES" ;;
*) echo "run_ab.sh: OUT must be smoke or main (got '$OUT')" >&2; exit 2 ;;
esac
[ "$NATIVE_WHEEL" != PENDING ] || { echo "run_ab.sh: the wheel pins are PENDING: run fill_pins.py VERSION first" >&2; exit 2; }
(sha256sum --quiet -c SHA256SUMS) || { echo "run_ab.sh: the kit differs from SHA256SUMS" >&2; exit 2; }
cpus="${HUMEM_HOST_CPUS:-}"
if [ "${STUDY_DRY:-0}" != 1 ]; then
    lane="${HUMEM_HOST_LANE:-}"
    allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    if [ -z "$cpus" ] || [ "$allowed" != "$cpus" ] || [[ "$lane" != solo && "$lane" != bulk ]]; then
        echo "run_ab.sh: refused: Cpus_allowed_list=$allowed HUMEM_HOST_CPUS=$cpus HUMEM_HOST_LANE=$lane; this study needs the laptop lane solo or bulk (its own cores)" >&2
        exit 2
    fi
fi
[ -n "$cpus" ] || { echo "run_ab.sh: HUMEM_HOST_CPUS must name the cores (STUDY_DRY=1 needs it too)" >&2; exit 2; }
if [ "$OUT" = main ] && ! [ -f smoke/PASS ]; then echo "run_ab.sh: run OUT=smoke first (it writes smoke/PASS)" >&2; exit 2; fi
O="${OUT_ROOT:-$H}/$OUT"; mkdir -p "$O" "$STUDY_WORK"
NF="$WHEELS_DIR/$NATIVE_WHEEL"; JF="$WHEELS_DIR/$JVM_WHEEL"
mkdir -p "$WHEELS_DIR"
for k in NATIVE JVM; do
    w="${k}_WHEEL"; s="${k}_SHA"; u="${k}_URL"; f="$WHEELS_DIR/${!w}"
    [ -f "$f" ] || { curl -fsSL -o "$f.part" "${!u}" && mv "$f.part" "$f"; }
    [ "$(sha256sum "$f" | cut -d' ' -f1)" = "${!s}" ] || { echo "run_ab.sh: $f has another sha256 than config.env" >&2; exit 4; }
done
touch "$O/rows.jsonl"
{
    printf 'started %s\nhost %s\nkernel %s\nout %s\nkit %s\nlane %s cpus %s\nreps %s rows %s+%s points %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)" "${HUMEM_HOST_LANE:-}" "$cpus" "$REPS" "$N1" "$N2" "$NP"
    printf 'Cpus_allowed_list %s\n' "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    grep -m1 'model name' /proc/cpuinfo
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    printf 'governor %s\n' "$(cat /sys/devices/system/cpu/cpu${cpus%%[,-]*}/cpufreq/scaling_governor 2> /dev/null || echo unknown)"
    df -h "$STUDY_WORK" | tail -1
} >> "$O/env.txt"
read -r -a ENG <<< "$ENGINES"
ne="${#ENG[@]}"
fails=0
for ((rep = 1; rep <= REPS; rep++)); do
    for ((i = 0; i < ne; i++)); do
        e="${ENG[$(((i + rep - 1) % ne))]}"
        grep -q " rep $rep $e ok\$" "$O/progress.txt" 2> /dev/null && continue
        W="$STUDY_WORK/$OUT-$rep-$e"; rm -rf "$W"; mkdir -p "$W"
        case "$e" in
        arcadedb-native) WITH=(--with "$NF") ;;
        arcadedb-jvm) WITH=(--with "$JF") ;;
        duckdb) WITH=(--with "duckdb==$DUCKDB") ;;
        *) WITH=() ;;
        esac
        sync
        line="$(env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH \
            nice -n 19 taskset -c "$cpus" uv run --no-project --python "$PYV" "${WITH[@]}" python -I "$H/ladder.py" "$e" "$W" "$N1" "$N2" "$NP" 2> "$O/last.err" < /dev/null | tail -n 1)"
        rc=$?
        rm -rf "$W"
        if [ -z "$line" ] || ! printf '%s' "$line" | python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); sys.exit(0 if d["rows"]==d["expect_rows"] and d["found"]==d["expect_found"] else 1)'; then
            printf 'rep %s engine %s: no row or a wrong count (rc %s), see %s/last.err\n' "$rep" "$e" "$rc" "$O" >&2
            fails=$((fails + 1))
            [ "$fails" -ge 3 ] && { echo "run_ab.sh: three failed runs, stopping" >&2; exit 3; }
            continue
        fi
        printf '%s\n' "$line" | python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); d["rep"]='"$rep"'; d["run"]="'"$e"'"; print(json.dumps(d, sort_keys=True))' >> "$O/rows.jsonl"
        printf '%s rep %s %s ok\n' "$(date -Is)" "$rep" "$e" >> "$O/progress.txt"
    done
done
python3 "$H/score.py" "$O" > "$O/analysis.txt" 2>&1 || { echo "run_ab.sh: score.py failed, see $O/analysis.txt" >&2; exit 3; }
n_ok="$(wc -l < "$O/rows.jsonl")"
if [ "$n_ok" -eq $((REPS * ne)) ] && [ "$fails" -eq 0 ]; then
    [ "$OUT" = smoke ] && touch "$O/PASS"
    exit 0
fi
echo "run_ab.sh: $n_ok of $((REPS * ne)) runs have rows" >&2
exit 3
