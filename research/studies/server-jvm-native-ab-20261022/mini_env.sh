# REMOVE WHEN: the server-jvm-native-ab study (README.md in this folder) is finished. Sourced by mini_driver.sh and mini_run_one.sh ON MINI (folder ~/ab-2610/repros/<study>).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$H/version.conf"
STUDY=$(basename "$H"); RUN_ONE=$H/mini_run_one.sh
. "$H/lane_lib.sh"                                     # byte-identical copy of the other lane studies' lane_lib.sh (start rule, lane_one, lane_rounds); sets OUT, CPUS, SIBS, AB_HELPERS, ROUNDS (12), MAXR (24)
REF_JVM=$IMG_JVM; REF_NATIVE=$IMG_NATIVE
[ -n "${DIGEST_JVM:-}" ] && REF_JVM=${IMG_JVM%%:*}@$DIGEST_JVM
[ -n "${DIGEST_NATIVE:-}" ] && REF_NATIVE=${IMG_NATIVE%%:*}@$DIGEST_NATIVE
export VER IMG_JVM IMG_NATIVE REF_JVM REF_NATIVE MEM N_CHECKS WITH_C INSUB_CAP_S INSUB_ROUNDS CACHE=${CACHE:-$AB/scratch/srvab-cache}
lane_analyse() { # override of lane_lib.sh: to_jsonl.py + score.py (ab.py --noise per figure, throughput figures with --higher-is-better, summary.txt); helper cores, nice 19
  nice -n 19 taskset -c "$AB_HELPERS" python3 -I "$H/to_jsonl.py" "$OUT"
  nice -n 19 taskset -c "$AB_HELPERS" python3 -I "$H/score.py" "$OUT" --noise "$NOISE" --ab "$AB/tools/ab.py"
}
