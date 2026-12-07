#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. dry-gate-x.sh DIR ARMS (DIR = dry-x-vec/ab, ARMS e.g. ACROQZ; 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x'): exit 0 only when, for every arm, every run file of the dry run has `CHECK ok` and `lib_ok=True`, and every arm has at least one file.
# On failure prints the arms with bad files ("BAD: Q") and exits 1. At least 2 runs per arm.
H=$(cd "$(dirname "$0")" && pwd); D=${1:?dir}; AR=${2:?arms}; cd "$H/$D" 2> /dev/null || { echo "no $D"; exit 1; }
bad=""; for a in $(echo "$AR" | grep -o .); do
  n=$(ls ./*.$a.*.txt 2> /dev/null | wc -l); [ "$n" -ge 2 ] || { bad="$bad$a"; continue; }
  nok=$(grep -a -l '^CHECK ok' ./*.$a.*.txt | wc -l); nlib=$(grep -a -l 'lib_ok=True' ./*.$a.*.txt | wc -l)
  [ "$nok" = "$n" ] && [ "$nlib" = "$n" ] || bad="$bad$a"
done
[ -z "$bad" ] && { echo "dry gate ok: arms $AR"; exit 0; }
echo "BAD: $bad"; exit 1
