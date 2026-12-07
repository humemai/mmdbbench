#!/usr/bin/env bash
# rehearsal landing 3: comparators (pin e85469273) on top of the four-arm store, NO --apply
source /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_env.sh
export BENCH_ENGINE_COMMIT=e85469273 BENCH_LAND_PULLED_FILE=$BUILD_SCRATCH/landing-rehearsal-20261114/merged/comparators_concat_e85469273_2611.jsonl
cd $BUILD_SCRATCH/landing-rehearsal-20261114/harness/benchmarks/experiments
nice -n 19 uv run --no-project --python 3.12 python -I land_stage.py --pin e85469273 --message "rehearsal comparators" > /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_run3.out 2>&1
echo "exit $?" >> /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_run3.out
