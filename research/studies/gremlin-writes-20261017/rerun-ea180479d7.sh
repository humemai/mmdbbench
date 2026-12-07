#!/usr/bin/env bash
# Regression net on main ea180479d7: the SAME case files as the 2026-10-17 baseline (out/main25, out/set2-25, out/min-cases.jsonl), JDK 25, all modes.
# Outputs out/ea180479d7, out/set2-ea180479d7, out/min-ea180479d7, out/dur-ea180479d7. Baselines out/main25, out/set2-25, out/min-25, out/dur-main25 are not touched.
set -u
cd "$(dirname "$0")"
CASES_IN=out/main25/cases.jsonl ./rerun.sh jars-ea180479d7 25 ea180479d7; echo "main-set rc=$?"
CASES_IN=out/set2-25/cases.jsonl ./rerun.sh jars-ea180479d7 25 set2-ea180479d7; echo "set2 rc=$?"
CASES_IN=out/min-cases.jsonl ./rerun.sh jars-ea180479d7 25 min-ea180479d7; echo "min rc=$?"
./dur.sh jars-ea180479d7 25 dur-ea180479d7 >/dev/null 2>&1; echo "dur rc=$?"
