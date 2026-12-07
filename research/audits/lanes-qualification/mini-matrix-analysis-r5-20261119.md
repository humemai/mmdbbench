# Mini compatibility matrix, read at round 5 (n=5), 2026-11-19 21:10 KST

Plan 002ff543713b. Rows of rounds 1 to 5 only (160 rows; the run of rounds 4 to 10 was at 133 of 224 when read, rows of later rounds not used). A PASS needs 10 rounds, so cells stay INCONCLUSIVE unless a whole interval is beyond the bound. Same table format as the round 3 read:

| victim (cell class) | none (A/A) | `compute` | `memory` | `compute-all` | `memory-all` | `bulk-stream` | `bulk-disk` |
|---|---|---|---|---|---|---|---|
| `cpu` (compute, ops/s) | 0.997 [0.987, 1.029] n=5 clean | 0.996 [0.986, 1.011] n=5 INCONCLUSIVE | 0.999 [0.963, 1.033] n=5 INCONCLUSIVE | 1.011 [0.993, 1.020] n=5 INCONCLUSIVE | 0.987 [0.967, 1.039] n=5 INCONCLUSIVE | 0.996 [0.980, 1.027] n=5 INCONCLUSIVE | 1.000 [0.966, 1.017] n=5 INCONCLUSIVE |
| `membw` (bw_heavy, MB/s) | 0.996 [0.961, 1.027] n=5 clean | 1.015 [0.990, 1.023] n=5 INCONCLUSIVE | 0.660 [0.653, 0.700] n=5 NOT QUALIFIED | 1.000 [0.964, 1.016] n=5 INCONCLUSIVE | 0.457 [0.441, 0.463] n=5 NOT QUALIFIED | 0.899 [0.856, 0.907] n=5 INCONCLUSIVE | 0.954 [0.932, 1.019] n=5 INCONCLUSIVE |
| `io` (io_heavy, MB/s) | 1.003 [0.993, 1.006] n=5 clean | 1.007 [1.002, 1.019] n=5 INCONCLUSIVE | 0.991 [0.986, 1.000] n=5 INCONCLUSIVE | 1.004 [0.997, 1.016] n=5 INCONCLUSIVE | 0.909 [0.896, 0.926] n=5 INCONCLUSIVE | 0.988 [0.960, 1.007] n=5 INCONCLUSIVE | 0.954 [0.952, 0.969] n=5 INCONCLUSIVE |
| `ab` (paired_ab, ratio) | 0.999 [0.997, 1.002] n=5 clean | 0.998 [0.995, 0.999] n=5 INCONCLUSIVE | 1.056 [1.049, 1.066] n=5 INCONCLUSIVE | 0.996 [0.993, 0.998] n=5 INCONCLUSIVE | 1.182 [1.151, 1.217] n=5 INCONCLUSIVE | 1.232 [1.228, 1.241] n=5 INCONCLUSIVE | 1.077 [1.074, 1.090] n=5 INCONCLUSIVE |

Victim lane `compare1`. Ratio of the victim's figure beside the neighbor over its figure alone in the same round, median [95% interval of the median], n valid rounds. Neighbors:
- `compute`: compare2 runs `cpu` (one other compare lane runs the cpu probe: a compute-bound compare cell beside the victim)
- `memory`: compare2 runs `membw` (one other compare lane runs the membw probe: a memory-bound compare cell beside the victim)
- `compute-all`: compare2, compare3 runs `cpu` (every other compare lane runs the cpu probe: the compute-bound compare cells of the whole host)
- `memory-all`: compare2, compare3 runs `membw` (every other compare lane runs the membw probe: the memory-bound compare cells of the whole host)
- `bulk-stream`: bulk runs `membw` under lock `bw_heavy` (the bulk lane runs the membw probe under the bw_heavy lock: bulk streaming and ingest)
- `bulk-disk`: bulk runs `io` under lock `io_heavy` (the bulk lane runs the io probe under the io_heavy lock: disk-heavy bulk work)

Against round 3 the medians moved by at most 0.02 (membw beside the bulk stream 0.877 to 0.899); NOT QUALIFIED now for membw beside memory (0.660) and memory-all (0.457). Everything else is as at round 3. Final read at round 10.
