#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. dry-gate.sh: exit 0 only when the dry run (dry/ab, DRY_SHIPPED_ONLY, rounds 0..1) has every warm/ingest run file, every one with `CHECK ok` and `lib_ok=True`.
H=$(cd "$(dirname "$0")" && pwd); D=${1:-dry/ab}; cd "$H/$D" 2> /dev/null || { echo "no $D"; exit 1; }   # D: dry/ab (shipped only) or dry-real/ab (2026-10-31)
n=$(ls warm.*.txt ingest.*.txt 2> /dev/null | wc -l); [ "$n" -ge 10 ] || { echo "only $n run files"; exit 1; }
bad=$(grep -a -L '^CHECK ok' warm.*.txt ingest.*.txt | wc -l); nolib=$(grep -a -c 'lib_ok=True' warm.*.txt ingest.*.txt | grep -c ':0$' || true)
[ "$bad" = 0 ] && [ "$nolib" = 0 ] && echo "dry gate ok: $n runs" || { echo "dry gate FAILED: $bad files without CHECK ok, $nolib without lib_ok=True"; exit 1; }
