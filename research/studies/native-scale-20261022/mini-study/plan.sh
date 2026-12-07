#!/usr/bin/env bash
# plan.sh [list|estimate|run [TIER]]: the cells of the native-vs-JVM scale study in priority order (tier 1 first). `list` prints "tier | cell | A | B | args".
# A = jvm (G1), B = native (Serial GC); ab.py says ">1 = B worse". Needs WHEEL_JVM and WHEEL_NATIVE (see README). Starts TIMED runs on all 20 threads: only in mini's alone slot.
# Tier 1: medium scale (2M docs, 0.5M vertices + 1.5M edges, 100k vectors), 8 GB heap, T = 8, 4, 1.   Tier 2: big (6M docs, 1.5M + 4.5M, 300k vectors), 24 GB heap, T = 8 and 1.
# Tier 3 (optional): native -Xmn6g against the JVM at big/T=8 (-Xmn2g did not help at 8 GB in the laptop probe). The Adaptive arm is dropped: it is the deprecated former CE default (Adaptive2).
H=$(cd "$(dirname "$0")" && pwd); ROUNDS=${ROUNDS:-12}; MAX=${MAX:-20}; MINC=${MINC:-10}
cells() {
cat <<'L'
1|mid-t8|jvm|native|--threads 8 --scale medium --heap 8g
1|mid-t4|jvm|native|--threads 4 --scale medium --heap 8g
1|mid-t1|jvm|native|--threads 1 --scale medium --heap 8g
2|big-t8|jvm|native|--threads 8 --scale big --heap 24g
2|big-t1|jvm|native|--threads 1 --scale big --heap 24g
3|big-t8-xmn|jvm|native-xmn|--threads 8 --scale big --heap 24g --xmn 6g
L
}
case ${1:-list} in
  list) cells;;
  run) while IFS='|' read -r tier cell a b args; do
         [ -n "${2:-}" ] && [ "$tier" != "$2" ] && continue
         [ "${AB_DEADLINE:-0}" != 0 ] && [ "$(date +%s)" -ge "${AB_DEADLINE}" ] && { echo "deadline: not starting $cell"; continue; }
         echo "$(date +%T) $cell"; "$H/run_study.sh" "$cell" "$a" "$b" $args -n "$ROUNDS" -m "$MAX" -c "$MINC"
       done < <(cells);;
  *) echo "usage: plan.sh [list|run [TIER]]" >&2; exit 2;;
esac
