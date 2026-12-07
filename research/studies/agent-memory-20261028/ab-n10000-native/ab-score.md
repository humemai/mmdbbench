# ab.py score: the agent-memory workload through the bindings (package native (arcadedb), wheel 26.11.1.dev0, engine e353330c5c; re-pinned 2026-10-29), arm B against A = default

ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).

| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| n10000 | par1 | q_p50_ms | 12 | 1.005 | [0.997, 1.008] | no detectable difference |
| n10000 | par1 | q_p99_ms | 12 | 1.004 | [0.994, 1.01] | no detectable difference |
| n10000 | par1 | q_p95_ms | 12 | 1.003 | [0.996, 1.009] | no detectable difference |
| n10000 | par1 | out_q_p99_ms | 12 | 1.004 | [0.998, 1.01] | no detectable difference |
| n10000 | par1 | rb_q_p99_ms | 12 | 0.999 | [0.992, 1.004] | no detectable difference |
| n10000 | par1 | turn_p99_ms | 12 | 0.996 | [0.985, 1.009] | no detectable difference |
| n10000 | par1 | ins_p99_ms | 12 | 0.987 | [0.961, 1.022] | no detectable difference |
| n10000 | par1 | loop_wall_s | 12 | 1.001 | [1.0, 1.003] | no detectable difference |
| n10000 | par1 | cpu_s | 12 | 1.0 | [0.999, 1.002] | no detectable difference |
| n10000 | par2 | q_p50_ms | 12 | 0.885 | [0.877, 0.892] | B lower |
| n10000 | par2 | q_p99_ms | 12 | 2.205 | [2.179, 2.243] | B higher |
| n10000 | par2 | q_p95_ms | 12 | 2.202 | [2.198, 2.208] | B higher |
| n10000 | par2 | out_q_p99_ms | 12 | 1.025 | [1.018, 1.041] | B higher |
| n10000 | par2 | rb_q_p99_ms | 12 | 2.656 | [2.189, 2.744] | B higher |
| n10000 | par2 | turn_p99_ms | 12 | 1.763 | [1.747, 1.79] | B higher |
| n10000 | par2 | ins_p99_ms | 12 | 1.943 | [1.882, 2.11] | B higher |
| n10000 | par2 | loop_wall_s | 12 | 1.488 | [1.467, 1.509] | B higher |
| n10000 | par2 | cpu_s | 12 | 1.473 | [1.446, 1.493] | B higher |
| n10000 | mbr-low | q_p50_ms | 12 | 1.0 | [0.996, 1.008] | no detectable difference |
| n10000 | mbr-low | q_p99_ms | 12 | 0.999 | [0.991, 1.005] | no detectable difference |
| n10000 | mbr-low | q_p95_ms | 12 | 1.002 | [0.994, 1.006] | no detectable difference |
| n10000 | mbr-low | out_q_p99_ms | 12 | 0.997 | [0.986, 1.008] | no detectable difference |
| n10000 | mbr-low | rb_q_p99_ms | 12 | 0.996 | [0.99, 1.003] | no detectable difference |
| n10000 | mbr-low | turn_p99_ms | 12 | 0.989 | [0.975, 1.008] | no detectable difference |
| n10000 | mbr-low | ins_p99_ms | 12 | 1.004 | [0.979, 1.08] | no detectable difference |
| n10000 | mbr-low | loop_wall_s | 12 | 1.005 | [1.002, 1.009] | B higher |
| n10000 | mbr-low | cpu_s | 12 | 1.007 | [1.004, 1.009] | B higher |
| n10000 | mbr-high | q_p50_ms | 12 | 0.947 | [0.941, 0.952] | B lower |
| n10000 | mbr-high | q_p99_ms | 12 | 0.86 | [0.848, 0.865] | B lower |
| n10000 | mbr-high | q_p95_ms | 12 | 0.857 | [0.848, 0.859] | B lower |
| n10000 | mbr-high | out_q_p99_ms | 12 | 1.261 | [1.253, 1.275] | B higher |
| n10000 | mbr-high | turn_p99_ms | 12 | 0.726 | [0.715, 0.731] | B lower |
| n10000 | mbr-high | ins_p99_ms | 12 | 1.043 | [1.003, 1.127] | B higher |
| n10000 | mbr-high | loop_wall_s | 12 | 0.79 | [0.786, 0.791] | B lower |
| n10000 | mbr-high | cpu_s | 12 | 0.483 | [0.481, 0.483] | B lower |
| n10000 | ratio-low | q_p50_ms | 12 | 1.095 | [1.089, 1.097] | B higher |
| n10000 | ratio-low | q_p99_ms | 12 | 0.933 | [0.929, 0.938] | B lower |
| n10000 | ratio-low | q_p95_ms | 12 | 0.932 | [0.928, 0.937] | B lower |
| n10000 | ratio-low | out_q_p99_ms | 12 | 0.892 | [0.887, 0.899] | B lower |
| n10000 | ratio-low | rb_q_p99_ms | 12 | 1.164 | [1.158, 1.169] | B higher |
| n10000 | ratio-low | turn_p99_ms | 12 | 1.058 | [1.039, 1.072] | B higher |
| n10000 | ratio-low | ins_p99_ms | 12 | 0.629 | [0.392, 0.897] | B lower |
| n10000 | ratio-low | loop_wall_s | 12 | 3.407 | [3.398, 3.411] | B higher |
| n10000 | ratio-low | cpu_s | 12 | 4.01 | [4.003, 4.014] | B higher |
| n10000 | explicit | q_p50_ms | 12 | 0.942 | [0.94, 0.951] | B lower |
| n10000 | explicit | q_p99_ms | 12 | 0.855 | [0.853, 0.861] | B lower |
| n10000 | explicit | q_p95_ms | 12 | 0.853 | [0.849, 0.854] | B lower |
| n10000 | explicit | out_q_p99_ms | 12 | 1.255 | [1.251, 1.275] | B higher |
| n10000 | explicit | turn_p99_ms | 12 | 0.732 | [0.708, 0.739] | B lower |
| n10000 | explicit | ins_p99_ms | 12 | 1.048 | [1.011, 1.113] | B higher |
| n10000 | explicit | loop_wall_s | 12 | 0.788 | [0.785, 0.791] | B lower |
| n10000 | explicit | cpu_s | 12 | 0.482 | [0.48, 0.483] | B lower |

## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)

| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n10000 | default | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 16.7 | 1.98 | 1.60 | 2.52 | 2.65 | 1.66 | 25 |
| n10000 | par1 | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 16.7 | 1.98 | 1.60 | 2.53 | 2.65 | 1.66 | 25 |
| n10000 | par2 | 12 | yes (0 / 0) | 0.9958..0.9960 | 2.0 | 24.0 | 1.98 | 1.41 | 5.54 | 7.08 | 1.64 | 37 |
| n10000 | mbr-low | 12 | yes (0 / 0) | 0.9973..0.9973 | 1.0 | 16.8 | 1.98 | 1.60 | 2.52 | 2.65 | 1.66 | 25 |
| n10000 | mbr-high | 12 | yes (0 / 0) | 0.9975..0.9975 | 0.0 | 0.0 | nan | 1.51 | 2.15 | nan | 1.01 | 20 |
| n10000 | ratio-low | 12 | yes (0 / 0) | 0.9965..0.9965 | 4.0 | 82.9 | 1.98 | 1.75 | 2.35 | 3.09 | 1.95 | 86 |
| n10000 | explicit | 12 | yes (0 / 0) | 0.9972..0.9972 | 0.0 | 0.0 | nan | 1.51 | 2.16 | nan | 1.01 | 20 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only gating figures with n >= 10; README.md "Claims")

- n10000, arm explicit against default, q_p50_ms: ratio 0.942 (95% CI [0.94, 0.951], 12 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.
- n10000, arm explicit against default, q_p99_ms: ratio 0.855 (95% CI [0.853, 0.861], 12 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.
- n10000, arm mbr-high against default, q_p50_ms: ratio 0.947 (95% CI [0.941, 0.952], 12 clean pairs): B lower. Reads complete in arm mbr-high: yes; in default: yes.
- n10000, arm mbr-high against default, q_p99_ms: ratio 0.86 (95% CI [0.848, 0.865], 12 clean pairs): B lower. Reads complete in arm mbr-high: yes; in default: yes.
- n10000, arm par2 against default, q_p50_ms: ratio 0.885 (95% CI [0.877, 0.892], 12 clean pairs): B lower. Reads complete in arm par2: yes; in default: yes.
- n10000, arm par2 against default, q_p99_ms: ratio 2.205 (95% CI [2.179, 2.243], 12 clean pairs): B higher. Reads complete in arm par2: yes; in default: yes.
- n10000, arm ratio-low against default, q_p50_ms: ratio 1.095 (95% CI [1.089, 1.097], 12 clean pairs): B higher. Reads complete in arm ratio-low: yes; in default: yes.
- n10000, arm ratio-low against default, q_p99_ms: ratio 0.933 (95% CI [0.929, 0.938], 12 clean pairs): B lower. Reads complete in arm ratio-low: yes; in default: yes.

**Result: evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README "Rule".**
