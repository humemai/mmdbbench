# Mini compatibility matrix, final read at 10 of 10 rounds, 2026-11-19 23:50 KST

Plan 002ff543713b (pre-registered in mini-matrix-20261119-preregistration.md before the first run). Run 14:20 to 23:47 KST in two starts (rounds 1-3, then 4-10), 320 of 320 runs ok, 0 failed. Output of `humemops worker lanes qualify analyze plan.json rows.jsonl` (main cf4e17235a):

VERDICT NOT QUALIFIED: host mini, plan 002ff543713b, 320 rows, 10 of 10 rounds have every row
Next: all 10 rounds of the plan are done and the result is INCONCLUSIVE: it is the result of this plan, and a longer plan is a new pilot with a new plan_sha.

Compatibility matrix (a victim probe beside a neighbor class)
| victim (cell class) | none (A/A) | `compute` | `memory` | `compute-all` | `memory-all` | `bulk-stream` | `bulk-disk` |
|---|---|---|---|---|---|---|---|
| `cpu` (compute, ops/s) | 0.999 [0.987, 1.021] n=10 clean | 1.005 [0.990, 1.017] n=10 QUALIFIED | 0.999 [0.990, 1.013] n=10 QUALIFIED | 1.003 [0.996, 1.012] n=10 QUALIFIED | 0.998 [0.984, 1.020] n=10 QUALIFIED | 0.995 [0.986, 1.013] n=10 QUALIFIED | 1.010 [0.992, 1.017] n=10 QUALIFIED |
| `membw` (bw_heavy, MB/s) | 0.991 [0.978, 1.005] n=10 clean | 0.997 [0.989, 1.015] n=10 QUALIFIED | 0.663 [0.657, 0.700] n=10 NOT QUALIFIED | 1.000 [0.981, 1.017] n=10 QUALIFIED | 0.460 [0.447, 0.463] n=10 NOT QUALIFIED | 0.880 [0.851, 0.899] n=10 NOT QUALIFIED | 0.972 [0.938, 0.990] n=10 INCONCLUSIVE |
| `io` (io_heavy, MB/s) | 1.003 [0.996, 1.018] n=10 clean | 1.008 [1.004, 1.026] n=10 QUALIFIED | 0.993 [0.986, 1.012] n=10 QUALIFIED | 1.004 [0.998, 1.026] n=10 QUALIFIED | 0.911 [0.908, 0.932] n=10 NOT QUALIFIED | 0.986 [0.972, 0.998] n=10 QUALIFIED | 0.956 [0.952, 0.979] n=10 INCONCLUSIVE |
| `ab` (paired_ab, ratio) | 0.999 [0.998, 1.005] n=10 clean | 0.999 [0.996, 0.999] n=10 QUALIFIED | 1.061 [1.056, 1.089] n=10 NOT QUALIFIED | 0.997 [0.994, 1.003] n=10 QUALIFIED | 1.184 [1.155, 1.202] n=10 NOT QUALIFIED | 1.232 [1.230, 1.241] n=10 NOT QUALIFIED | 1.077 [1.075, 1.084] n=10 NOT QUALIFIED |

Victim lane `compare1`. Ratio of the victim's figure beside the neighbor over its figure alone in the same round, median [95% interval of the median], n valid rounds. Neighbors:
- `compute`: compare2 runs `cpu` (one other compare lane runs the cpu probe: a compute-bound compare cell beside the victim)
- `memory`: compare2 runs `membw` (one other compare lane runs the membw probe: a memory-bound compare cell beside the victim)
- `compute-all`: compare2, compare3 runs `cpu` (every other compare lane runs the cpu probe: the compute-bound compare cells of the whole host)
- `memory-all`: compare2, compare3 runs `membw` (every other compare lane runs the membw probe: the memory-bound compare cells of the whole host)
- `bulk-stream`: bulk runs `membw` under lock `bw_heavy` (the bulk lane runs the membw probe under the bw_heavy lock: bulk streaming and ingest)
- `bulk-disk`: bulk runs `io` under lock `io_heavy` (the bulk lane runs the io probe under the io_heavy lock: disk-heavy bulk work)

    cpu    valid beside: compute, memory, compute-all, memory-all, bulk-stream, bulk-disk; not valid beside: none; open: none
    membw  valid beside: compute, compute-all; not valid beside: memory, memory-all, bulk-stream; open: bulk-disk
    io     valid beside: compute, memory, compute-all, bulk-stream; not valid beside: memory-all; open: bulk-disk
    ab     valid beside: compute, compute-all; not valid beside: memory, memory-all, bulk-stream, bulk-disk; open: none

    memory       membw  NOT QUALIFIED: the whole interval [0.657, 0.700] is beyond 1 +- 0.03
    memory       ab     NOT QUALIFIED: the whole interval [1.056, 1.089] is beyond 1 +- 0.03
    memory-all   membw  NOT QUALIFIED: the whole interval [0.447, 0.463] is beyond 1 +- 0.03
    memory-all   io     NOT QUALIFIED: the whole interval [0.908, 0.932] is beyond 1 +- 0.03
    memory-all   ab     NOT QUALIFIED: the whole interval [1.155, 1.202] is beyond 1 +- 0.03
    bulk-stream  membw  NOT QUALIFIED: the whole interval [0.851, 0.899] is beyond 1 +- 0.03
    bulk-stream  ab     NOT QUALIFIED: the whole interval [1.230, 1.241] is beyond 1 +- 0.03
    bulk-disk    membw  INCONCLUSIVE: median 0.972 and interval [0.938, 0.990] are not inside the band
    bulk-disk    io     INCONCLUSIVE: median 0.956 and interval [0.952, 0.979] are not inside the band
    bulk-disk    ab     NOT QUALIFIED: the whole interval [1.075, 1.084] is beyond 1 +- 0.03

A/A noise band (the same lane alone twice, second over first)
    compare1  ab     n=10  0.999 [0.998, 1.005]       clean
    compare1  cpu    n=10  0.999 [0.987, 1.021]       clean
    compare1  io     n=10  1.003 [0.996, 1.018]       clean
    compare1  membw  n=10  0.991 [0.978, 1.005]       clean

Calibration per cell class (may absolute rows be taken beside other jobs)
    bw_heavy   NOT QUALIFIED beside_allowed=false
    compute    QUALIFIED     beside_allowed=true
    io_heavy   NOT QUALIFIED beside_allowed=false
    paired_ab  NOT QUALIFIED beside_allowed=false

Ratios outside the big-ratio limits, listed whatever the verdict (7):
    with-memory compare1 membw role victim: median 0.663 (median), n=10: round 1 0.6996, round 2 0.6534, round 3 0.6565, round 4 0.6605, round 5 0.6658
    with-memory compare1 ab role victim: median 1.061 (round), n=10: round 7 1.1118, round 9 1.1539
    with-memory-all compare1 membw role victim: median 0.460 (median), n=10: round 1 0.4565, round 2 0.4628, round 3 0.4455, round 4 0.4406, round 5 0.4607
    with-memory-all compare1 io role victim: median 0.911 (round), n=10: round 2 0.8965
    with-memory-all compare1 ab role victim: median 1.184 (median), n=10: round 1 1.2169, round 2 1.182, round 3 1.1792, round 4 1.151, round 5 1.2109
    with-bulk-stream compare1 membw role victim: median 0.880 (median), n=10: round 2 0.877, round 3 0.8561, round 5 0.8991, round 6 0.8582, round 7 0.8443
    with-bulk-stream compare1 ab role victim: median 1.232 (median), n=10: round 1 1.232, round 2 1.2284, round 3 1.239, round 4 1.2318, round 5 1.2409

Invalid rounds, listed and not counted (0):

## Against the pre-registered expectations

- cpu beside compute and compute-all: QUALIFIED (expected QUALIFIED). cpu beside memory and bulk-stream: QUALIFIED (expected QUALIFIED or close). Also QUALIFIED beside memory-all and bulk-disk.
- membw beside memory, memory-all and bulk-stream: NOT QUALIFIED (expected NOT QUALIFIED). Beside compute and compute-all QUALIFIED. Beside bulk-disk INCONCLUSIVE.
- io beside bulk-disk: INCONCLUSIVE (expected NOT QUALIFIED; the interval reaches 0.979, so no verdict). Not expected: io beside memory-all is NOT QUALIFIED (0.911). io beside compute, memory, compute-all and bulk-stream QUALIFIED.
- ab beside compute: QUALIFIED (expected). ab beside bulk-stream and bulk-disk: NOT QUALIFIED (expected). Also NOT QUALIFIED beside memory and memory-all, and QUALIFIED beside compute-all.

The plan verdict "NOT QUALIFIED" is the worst cell and is not a host verdict: a matrix has one victim lane and no lane count. The matrix load covered the victim whole time box, so the caveat of launcher-load-length-note-20261119.md does not apply here.
