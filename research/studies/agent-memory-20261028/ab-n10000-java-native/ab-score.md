# ab.py score: the agent-memory workload through the bindings (package native (arcadedb), wheel 26.11.1.dev0, engine e353330c5c; re-pinned 2026-10-29), arm B against A = default

ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).

| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| n10000 | java-default | q_p99_ms | 12 | 1.948 | [1.873, 2.002] | B higher |
| n10000 | java-default | q_p95_ms | 12 | 0.907 | [0.888, 0.943] | B lower |
| n10000 | java-default | out_q_p99_ms | 12 | 1.022 | [0.964, 1.133] | no detectable difference |
| n10000 | java-default | rb_q_p99_ms | 12 | 1.989 | [1.921, 2.038] | B higher |
| n10000 | java-default | turn_p99_ms | 12 | 1.388 | [1.33, 1.451] | B higher |
| n10000 | java-default | ins_p99_ms | 12 | 1.662 | [1.579, 1.716] | B higher |
| n10000 | java-default | loop_wall_s | 12 | 0.856 | [0.83, 0.869] | B lower |
| n10000 | java-default | cpu_s | 12 | 0.921 | [0.897, 0.94] | B lower |

## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)

| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n10000 | default | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 16.7 | 1.98 | 1.60 | 2.52 | 2.65 | 1.66 | 25 |
| n10000 | java-default | 12 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 14.3 | 1.99 | nan | 4.91 | 5.26 | 1.79 | 22 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only gating figures with n >= 10; README.md "Claims")

- n10000, engine-API arm java-default against the Python arm default in the same package run, q_p99_ms: ratio java/python 1.948 (95% CI [1.873, 2.002], 12 clean pairs): Java higher. Reads complete in java-default: yes; in default: yes.

**Result: evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README "Rule".**
