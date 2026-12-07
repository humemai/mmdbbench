# ab.py score: the agent-memory workload through the bindings (package jvm (arcadedb-jvm), wheel 26.11.1.dev0, engine e353330c5c; re-pinned 2026-10-29), arm B against A = default

ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).

| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| n10000 | par1 | q_p50_ms | 12 | 1.001 | [0.996, 1.009] | no detectable difference |
| n10000 | par1 | q_p99_ms | 12 | 0.984 | [0.927, 1.031] | no detectable difference |
| n10000 | par1 | q_p95_ms | 12 | 1.01 | [0.979, 1.018] | no detectable difference |
| n10000 | par1 | out_q_p99_ms | 12 | 1.008 | [0.913, 1.037] | no detectable difference |
| n10000 | par1 | rb_q_p99_ms | 12 | 0.988 | [0.934, 1.025] | no detectable difference |
| n10000 | par1 | turn_p99_ms | 12 | 1.007 | [0.978, 1.049] | no detectable difference |
| n10000 | par1 | ins_p99_ms | 12 | 1.044 | [0.882, 1.12] | no detectable difference |
| n10000 | par1 | loop_wall_s | 12 | 1.003 | [0.972, 1.024] | no detectable difference |
| n10000 | par1 | cpu_s | 12 | 1.009 | [0.966, 1.02] | no detectable difference |
| n10000 | par2 | q_p50_ms | 12 | 0.861 | [0.842, 0.889] | B lower |
| n10000 | par2 | q_p99_ms | 12 | 1.12 | [1.077, 1.227] | B higher |
| n10000 | par2 | q_p95_ms | 12 | 2.154 | [2.105, 2.201] | B higher |
| n10000 | par2 | out_q_p99_ms | 12 | 0.995 | [0.923, 1.068] | no detectable difference |
| n10000 | par2 | rb_q_p99_ms | 12 | 1.312 | [1.256, 1.411] | B higher |
| n10000 | par2 | turn_p99_ms | 12 | 1.169 | [1.082, 1.21] | B higher |
| n10000 | par2 | ins_p99_ms | 12 | 1.136 | [1.114, 1.236] | B higher |
| n10000 | par2 | loop_wall_s | 12 | 1.503 | [1.468, 1.526] | B higher |
| n10000 | par2 | cpu_s | 12 | 1.486 | [1.458, 1.518] | B higher |
| n10000 | mbr-low | q_p50_ms | 12 | 1.011 | [0.986, 1.017] | no detectable difference |
| n10000 | mbr-low | q_p99_ms | 12 | 1.004 | [0.968, 1.059] | no detectable difference |
| n10000 | mbr-low | q_p95_ms | 12 | 1.01 | [0.992, 1.031] | no detectable difference |
| n10000 | mbr-low | out_q_p99_ms | 12 | 1.023 | [0.925, 1.081] | no detectable difference |
| n10000 | mbr-low | rb_q_p99_ms | 12 | 1.002 | [0.977, 1.059] | no detectable difference |
| n10000 | mbr-low | turn_p99_ms | 12 | 1.027 | [0.998, 1.101] | no detectable difference |
| n10000 | mbr-low | ins_p99_ms | 12 | 1.005 | [0.979, 1.09] | no detectable difference |
| n10000 | mbr-low | loop_wall_s | 12 | 0.996 | [0.979, 1.009] | no detectable difference |
| n10000 | mbr-low | cpu_s | 12 | 0.993 | [0.977, 1.006] | no detectable difference |
| n10000 | mbr-high | q_p50_ms | 12 | 0.891 | [0.88, 0.902] | B lower |
| n10000 | mbr-high | q_p99_ms | 12 | 0.393 | [0.382, 0.411] | B lower |
| n10000 | mbr-high | q_p95_ms | 12 | 0.782 | [0.763, 0.791] | B lower |
| n10000 | mbr-high | out_q_p99_ms | 12 | 1.052 | [1.013, 1.066] | B higher |
| n10000 | mbr-high | turn_p99_ms | 12 | 0.531 | [0.519, 0.553] | B lower |
| n10000 | mbr-high | ins_p99_ms | 12 | 0.422 | [0.374, 0.455] | B lower |
| n10000 | mbr-high | loop_wall_s | 12 | 0.801 | [0.792, 0.811] | B lower |
| n10000 | mbr-high | cpu_s | 12 | 0.558 | [0.544, 0.565] | B lower |
| n10000 | ratio-low | q_p50_ms | 11 | 1.069 | [1.052, 1.1] | B higher |
| n10000 | ratio-low | q_p99_ms | 11 | 0.972 | [0.964, 1.027] | no detectable difference |
| n10000 | ratio-low | q_p95_ms | 11 | 1.089 | [0.957, 1.199] | no detectable difference |
| n10000 | ratio-low | out_q_p99_ms | 11 | 1.414 | [1.3, 1.701] | B higher |
| n10000 | ratio-low | rb_q_p99_ms | 11 | 0.972 | [0.953, 0.992] | B lower |
| n10000 | ratio-low | turn_p99_ms | 11 | 0.972 | [0.955, 1.075] | no detectable difference |
| n10000 | ratio-low | ins_p99_ms | 11 | 1.108 | [1.029, 1.207] | B higher |
| n10000 | ratio-low | loop_wall_s | 11 | 3.677 | [3.654, 3.704] | B higher |
| n10000 | ratio-low | cpu_s | 11 | 4.156 | [4.094, 4.184] | B higher |
| n10000 | explicit | q_p50_ms | 11 | 0.741 | [0.738, 0.754] | B lower |
| n10000 | explicit | q_p99_ms | 11 | 0.361 | [0.339, 0.394] | B lower |
| n10000 | explicit | q_p95_ms | 11 | 0.625 | [0.598, 0.634] | B lower |
| n10000 | explicit | out_q_p99_ms | 11 | 0.973 | [0.949, 1.003] | no detectable difference |
| n10000 | explicit | turn_p99_ms | 11 | 0.623 | [0.573, 0.68] | B lower |
| n10000 | explicit | ins_p99_ms | 11 | 0.408 | [0.401, 0.478] | B lower |
| n10000 | explicit | loop_wall_s | 11 | 1.633 | [1.611, 1.662] | B higher |
| n10000 | explicit | cpu_s | 11 | 1.083 | [1.065, 1.106] | B higher |

## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)

| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n10000 | default | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 14.2 | 1.99 | 1.47 | 5.10 | 5.50 | 1.76 | 22 |
| n10000 | par1 | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 14.1 | 1.99 | 1.48 | 4.91 | 5.31 | 1.76 | 22 |
| n10000 | par2 | 12 | yes (0 / 0) | 0.9962..0.9964 | 2.0 | 21.8 | 1.99 | 1.27 | 5.60 | 7.06 | 1.75 | 34 |
| n10000 | mbr-low | 12 | yes (0 / 0) | 0.9972..0.9973 | 1.0 | 14.1 | 1.99 | 1.48 | 5.11 | 5.47 | 1.75 | 22 |
| n10000 | mbr-high | 12 | yes (0 / 0) | 0.9975..0.9975 | 0.0 | 0.0 | nan | 1.31 | 2.00 | nan | 1.22 | 18 |
| n10000 | ratio-low | 12 | yes (0 / 0) | 0.9964..0.9965 | 4.0 | 79.4 | 2.00 | 1.58 | 5.05 | 5.35 | 1.98 | 82 |
| n10000 | explicit | 12 | yes (0 / 0) | 0.9962..0.9962 | 2.0 | 0.0 | nan | 1.10 | 1.82 | nan | 1.16 | 37 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only gating figures with n >= 10; README.md "Claims")

- n10000, arm explicit against default, q_p50_ms: ratio 0.741 (95% CI [0.738, 0.754], 11 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.
- n10000, arm explicit against default, q_p99_ms: ratio 0.361 (95% CI [0.339, 0.394], 11 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.
- n10000, arm mbr-high against default, q_p50_ms: ratio 0.891 (95% CI [0.88, 0.902], 12 clean pairs): B lower. Reads complete in arm mbr-high: yes; in default: yes.
- n10000, arm mbr-high against default, q_p99_ms: ratio 0.393 (95% CI [0.382, 0.411], 12 clean pairs): B lower. Reads complete in arm mbr-high: yes; in default: yes.
- n10000, arm par2 against default, q_p50_ms: ratio 0.861 (95% CI [0.842, 0.889], 12 clean pairs): B lower. Reads complete in arm par2: yes; in default: yes.
- n10000, arm par2 against default, q_p99_ms: ratio 1.12 (95% CI [1.077, 1.227], 12 clean pairs): B higher. Reads complete in arm par2: yes; in default: yes.
- n10000, arm ratio-low against default, q_p50_ms: ratio 1.069 (95% CI [1.052, 1.1], 11 clean pairs): B higher. Reads complete in arm ratio-low: yes; in default: yes.
- n10000, arm ratio-low against default, q_p99_ms: ratio 0.972 (95% CI [0.964, 1.027], 11 clean pairs): no detectable difference. Reads complete in arm ratio-low: yes; in default: yes.

**Result: evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README "Rule".**
