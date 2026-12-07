#!/usr/bin/env bash
# gen.sh OUTDIR HARNESS_SHA : regenerate the 44 post2 stages (runbook step 3 flags, reconstructed; checked by diffing at the old sha)
set -eu
OUT=$1; SHA=$2
P=/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/post2.pins
pin() { grep -m1 "^$1=" "$P" | cut -d= -f2-; }
WT=$BUILD_SCRATCH/post2-rerun-wt/benchmarks/experiments
rm -rf -- "$OUT"; mkdir -p "$OUT"
cd "$WT"
nice -n 19 uv run --no-project --python 3.12 python -I make_post1_rerun_stages.py --out "$OUT" --chains jvm,native --reps 3 \
  --engine-commit "$(pin ENGINE_COMMIT)" --wheel-label "$(pin WHEEL_LABEL)" --after none \
  --jvm-wheel-name "$(pin JVM_WHEEL_NAME)" --jvm-wheel-sha256 "$(pin JVM_WHEEL_SHA256)" --jvm-wheel-url "$(pin JVM_WHEEL_URL)" \
  --native-wheel-name "$(pin NATIVE_WHEEL_NAME)" --native-wheel-sha256 "$(pin NATIVE_WHEEL_SHA256)" --native-wheel-url "$(pin NATIVE_WHEEL_URL)" \
  --native-image-digest "$(pin NATIVE_IMAGE_DIGEST)" --tree-root '$HOME/post2-wt' --harness-sha "$SHA"
