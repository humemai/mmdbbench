# ab.py score: the agent-memory workload through the bindings (package native (arcadedb), wheel 26.11.1.dev0, engine e353330c5c; re-pinned 2026-10-29), arm B against A = default

ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).

| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| n10000 | explicit | q_p50_ms | 12 | 0.77 | [0.763, 0.774] | B lower |
| n10000 | explicit | q_p99_ms | 12 | 0.643 | [0.639, 0.646] | B lower |
| n10000 | explicit | q_p95_ms | 12 | 0.637 | [0.635, 0.638] | B lower |
| n10000 | explicit | out_q_p99_ms | 12 | 0.943 | [0.928, 0.962] | B lower |
| n10000 | explicit | turn_p99_ms | 12 | 0.642 | [0.629, 0.661] | B lower |
| n10000 | explicit | ins_p99_ms | 12 | 2.998 | [2.811, 3.32] | B higher |
| n10000 | explicit | loop_wall_s | 12 | 1.782 | [1.775, 1.784] | B higher |
| n10000 | explicit | cpu_s | 12 | 1.08 | [1.075, 1.082] | B higher |

## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)

| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n10000 | default | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 16.0 | 1.98 | 1.51 | 2.41 | 2.53 | 1.66 | 24 |
| n10000 | explicit | 12 | yes (0 / 0) | 0.9962..0.9962 | 2.0 | 0.0 | nan | 1.16 | 1.54 | nan | 1.01 | 43 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only gating figures with n >= 10; README.md "Claims")

- n10000, arm explicit against default, q_p50_ms: ratio 0.77 (95% CI [0.763, 0.774], 12 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.
- n10000, arm explicit against default, q_p99_ms: ratio 0.643 (95% CI [0.639, 0.646], 12 clean pairs): B lower. Reads complete in arm explicit: yes; in default: yes.

**Result: evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README "Rule".**
