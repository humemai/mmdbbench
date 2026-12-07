#!/usr/bin/env bash
# rehearsal landing 1: four-arm + post2, NO --apply (merges into the worktree's results/runs.jsonl, gates, diff, restore)
source /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_env.sh
export BENCH_LAND_PULLED_FILE=$BUILD_SCRATCH/landing-rehearsal-20261114/merged/fourarm_a3a5d1245_2611.jsonl
cd $BUILD_SCRATCH/landing-rehearsal-20261114/harness/benchmarks/experiments
nice -n 19 uv run --no-project --python 3.12 python -I land_stage.py --pin a3a5d1245 --post1-reps 3 --post-tag post2 --overlay fp32 --overlay arcsrv --overlay fp32_native --overlay arcsrv_native --message "rehearsal four-arm plus post2" > /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_run1.out 2>&1
echo "exit $?" >> /tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/landing-rehearsal/land_run1.out
