# Mini compatibility matrix, rung 1 (rounds 1 to 3, n=3), read 2026-11-19 17:20 KST

Plan 002ff543713b (pre-registered in mini-matrix-20261119-preregistration.md). Run 14:20 to 17:16 KST, 96 of 96 runs ok. A PASS needs 10 rounds, so every cell but one reads INCONCLUSIVE at n=3; the list below is a reading, not a verdict. `humemops worker lanes qualify analyze plan.json rows.jsonl --markdown`:

| victim (cell class) | none (A/A) | `compute` | `memory` | `compute-all` | `memory-all` | `bulk-stream` | `bulk-disk` |
|---|---|---|---|---|---|---|---|
| `cpu` (compute, ops/s) | 0.997 [0.987, 1.024] n=3 clean | 0.996 [0.986, 1.007] n=3 INCONCLUSIVE | 0.999 [0.963, 1.033] n=3 INCONCLUSIVE | 1.011 [0.993, 1.020] n=3 INCONCLUSIVE | 0.987 [0.967, 0.995] n=3 INCONCLUSIVE | 0.996 [0.994, 1.004] n=3 INCONCLUSIVE | 1.000 [0.983, 1.017] n=3 INCONCLUSIVE |
| `membw` (bw_heavy, MB/s) | 0.996 [0.984, 1.027] n=3 clean | 1.000 [0.990, 1.023] n=3 INCONCLUSIVE | 0.657 [0.653, 0.700] n=3 INCONCLUSIVE | 1.006 [0.997, 1.016] n=3 INCONCLUSIVE | 0.457 [0.445, 0.463] n=3 NOT QUALIFIED | 0.877 [0.856, 0.907] n=3 INCONCLUSIVE | 0.954 [0.932, 1.019] n=3 INCONCLUSIVE |
| `io` (io_heavy, MB/s) | 1.004 [0.993, 1.006] n=3 clean | 1.007 [1.004, 1.019] n=3 INCONCLUSIVE | 0.995 [0.988, 1.000] n=3 INCONCLUSIVE | 1.005 [0.997, 1.016] n=3 INCONCLUSIVE | 0.905 [0.896, 0.926] n=3 INCONCLUSIVE | 0.988 [0.960, 1.007] n=3 INCONCLUSIVE | 0.954 [0.952, 0.969] n=3 INCONCLUSIVE |
| `ab` (paired_ab, ratio) | 0.999 [0.997, 1.000] n=3 clean | 0.999 [0.998, 0.999] n=3 INCONCLUSIVE | 1.056 [1.055, 1.066] n=3 INCONCLUSIVE | 0.996 [0.993, 0.998] n=3 INCONCLUSIVE | 1.182 [1.179, 1.217] n=3 INCONCLUSIVE | 1.232 [1.228, 1.239] n=3 INCONCLUSIVE | 1.077 [1.074, 1.090] n=3 INCONCLUSIVE |

Victim lane `compare1`. Ratio of the victim's figure beside the neighbor over its figure alone in the same round, median [95% interval of the median], n valid rounds. Neighbors:
- `compute`: compare2 runs `cpu` (one other compare lane runs the cpu probe: a compute-bound compare cell beside the victim)
- `memory`: compare2 runs `membw` (one other compare lane runs the membw probe: a memory-bound compare cell beside the victim)
- `compute-all`: compare2, compare3 runs `cpu` (every other compare lane runs the cpu probe: the compute-bound compare cells of the whole host)
- `memory-all`: compare2, compare3 runs `membw` (every other compare lane runs the membw probe: the memory-bound compare cells of the whole host)
- `bulk-stream`: bulk runs `membw` under lock `bw_heavy` (the bulk lane runs the membw probe under the bw_heavy lock: bulk streaming and ingest)
- `bulk-disk`: bulk runs `io` under lock `io_heavy` (the bulk lane runs the io probe under the io_heavy lock: disk-heavy bulk work)

Reading against the pre-registered expectations: cpu is unmoved by every neighbor (0.987 to 1.011), as expected. membw is unmoved by compute neighbors, falls to 0.657 beside one memory neighbor and 0.457 beside two (NOT QUALIFIED), and to 0.877 beside the bulk stream. io is unmoved by compute and memory-one, 0.905 beside memory-all, 0.954 beside bulk-disk. ab is unmoved by compute neighbors and moves 1.056 to 1.232 beside memory, memory-all, bulk-stream and bulk-disk. Rounds 4 to 10 run next, straight through; the plan, thresholds and expectations are unchanged.
