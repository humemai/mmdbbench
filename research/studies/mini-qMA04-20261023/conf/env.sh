# REMOVE WHEN: the mini A/B window (Oct 22-26) is over and results are collected (mini-ab-prep/DIFF.md "Undo").
# ~/ab-2610/conf/env.sh on mini: the one place that defines the A/B box. Sourced by every qMA stage and job. Writes nothing.
AB=${AB:-$HOME/ab-2610}
export AB
# Timed cores: two PHYSICAL P cores of the i9-12900HK (cpu2 and cpu4; SMT siblings 3 and 5 are NOT used: idle, nothing pinned there), the same
# type as the paper's cells (cpu0-11) and the same shape as the laptop's two cores 6-7 (two hardware cores, one thread each). The laptop's A/B
# results came from its E cores 6-7, so a laptop/mini difference can be core type. Cores 0-1 are avoided (IRQs). Both arms use the same cores,
# for every job including ab_jv402 (jvector 4.0.2). Helpers (harness shell, docker client, noise sampler, stage shell) sit on E cores 12-15.
export AB_CPUS="2,4" AB_CPUSET_ALL="2-5" AB_HELPERS="16-19"   # 2026-10-22: off lane 3 (E-cores 12,13)
# Memory: every job keeps its laptop heap/cap (2g heap in a 3g container; the jv402 high-dimension set 3g in 4g; the 1M set 5g in 7g). Mini has 61 GiB,
# so the caps are never the binding constraint, and both arms always get the same.
export NOISE=$AB/scratch/mini_noise.jsonl
# Thermal gate: the laptop waits for <= 65 C. Mini sits at 88-90 C under one busy core, so qMA00 measures the cool-down and writes out/calib/gate_c.
export GATE_C=${GATE_C:-$(cat "$AB/out/calib/gate_c" 2>/dev/null || echo 70)}
export GATE_CAP_S=${GATE_CAP_S:-600}          # the laptop's cap is 300 s
export GATE_WAIT=7200 GATE_MIN=720            # ab_run.sh memory gate; not binding on mini
export AB_DEADLINE=${AB_DEADLINE:-$(cat "$AB/conf/deadline" 2>/dev/null || echo 0)}   # epoch s; no new pair starts after it; 0 = none
export UV_CACHE_DIR=$AB/scratch/uv-cache UV_PYTHON_INSTALL_DIR=$AB/scratch/uv-python
export PATH=$AB/bin:$PATH
