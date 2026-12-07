# ab.py score: the agent-memory workload through the bindings (package jvm (arcadedb-jvm), wheel 26.11.1.dev0, engine e353330c5c; re-pinned 2026-10-29), arm B against A = default

ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).

| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| n10000 | java-default | q_p99_ms | 14 | 0.942 | [0.884, 0.989] | B lower |
| n10000 | java-default | q_p95_ms | 14 | 0.925 | [0.903, 0.942] | B lower |
| n10000 | java-default | out_q_p99_ms | 14 | 0.927 | [0.864, 0.959] | B lower |
| n10000 | java-default | rb_q_p99_ms | 14 | 0.965 | [0.937, 0.996] | B lower |
| n10000 | java-default | turn_p99_ms | 14 | 0.896 | [0.86, 0.924] | B lower |
| n10000 | java-default | ins_p99_ms | 14 | 0.953 | [0.904, 1.025] | no detectable difference |
| n10000 | java-default | loop_wall_s | 14 | 0.969 | [0.93, 0.981] | B lower |
| n10000 | java-default | cpu_s | 14 | 0.982 | [0.943, 0.998] | B lower |

## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)

| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n10000 | default | 14 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 14.3 | 2.00 | 1.44 | 4.91 | 5.46 | 1.77 | 22 |
| n10000 | java-default | 14 | yes (0 / 0) | 0.9965..0.9965 | 1.0 | 14.1 | 2.00 | nan | 4.71 | 5.26 | 1.79 | 21 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only gating figures with n >= 10; README.md "Claims")

- n10000, engine-API arm java-default against the Python arm default in the same package run, q_p99_ms: ratio java/python 0.942 (95% CI [0.884, 0.989], 14 clean pairs): Java lower: the bindings cost this much. Reads complete in java-default: yes; in default: yes.

**Result: evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README "Rule".**
