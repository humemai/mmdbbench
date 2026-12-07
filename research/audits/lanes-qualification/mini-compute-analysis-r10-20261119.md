# Mini compute-only pilot, analysis at rung 10 (all 10 rounds), 2026-11-19

Plan 1b62305a8e21 (pre-registered in mini-compute-20261119-preregistration.md), run 2026-11-18 19:21Z to 2026-11-19 04:28Z on the mini, runner pinned to cores 18-19, nice 0. Rows: ~/lanes-qual/run-mini-compute-20261119/rows.jsonl on the mini (copy in the session scratchpad, minicompute/). The run went straight through all 10 rounds (no early stop at rung 3 or 5), so the verdict is read once, at rung 10.

Caveat found 2026-11-19 (launcher-load-length-note-20261119.md): the neighbor load beside the 120 s ab probe stops after 90 s, so the ab cells beside bulk loads under-state the effect.

Output of `humemops worker lanes qualify analyze plan.json rows.jsonl` (main at aee42adf42):

VERDICT QUALIFIED: host mini, plan 1b62305a8e21, 520 rows, 10 of 10 rounds have every row
Compare lanes proven: 3 of 3. Next: the verdict is decided for this plan.

Lane pairs (ratio of parallel over alone, median [95% interval of the median], per round)
QUALIFIED     pair-compare1-compare2: 4 pass, 0 fail, 0 undecided
    compare1  cpu    n=10  1.008 [1.000, 1.021]       PASS
    compare1  ab     n=10  1.003 [0.997, 1.006]       PASS
    compare2  cpu    n=10  1.002 [0.987, 1.019]       PASS
    compare2  ab     n=10  1.000 [0.994, 1.002]       PASS
QUALIFIED     pair-compare1-compare3: 4 pass, 0 fail, 0 undecided
    compare1  cpu    n=10  1.002 [0.995, 1.023]       PASS
    compare1  ab     n=10  1.001 [0.999, 1.003]       PASS
    compare3  cpu    n=10  0.996 [0.988, 1.006]       PASS
    compare3  ab     n=10  1.000 [0.999, 1.011]       PASS
QUALIFIED     pair-compare2-compare3: 4 pass, 0 fail, 0 undecided
    compare2  cpu    n=10  1.006 [0.996, 1.020]       PASS
    compare2  ab     n=10  1.000 [0.994, 1.006]       PASS
    compare3  cpu    n=10  0.999 [0.994, 1.010]       PASS
    compare3  ab     n=10  1.001 [0.998, 1.010]       PASS
QUALIFIED     all-compare: 6 pass, 0 fail, 0 undecided
    compare1  cpu    n=10  0.997 [0.984, 1.013]       PASS
    compare1  ab     n=10  1.003 [0.996, 1.007]       PASS
    compare2  cpu    n=10  1.006 [0.999, 1.025]       PASS
    compare2  ab     n=10  0.996 [0.994, 1.008]       PASS
    compare3  cpu    n=10  1.001 [0.991, 1.015]       PASS
    compare3  ab     n=10  1.004 [0.991, 1.010]       PASS
QUALIFIED     all-compare+bulk-cpu: 6 pass, 0 fail, 0 undecided
    compare1  cpu    n=10  1.002 [0.992, 1.023]       PASS
    compare1  ab     n=10  1.003 [1.001, 1.006]       PASS
    compare2  cpu    n=10  1.000 [0.985, 1.008]       PASS
    compare2  ab     n=10  1.000 [0.991, 1.004]       PASS
    compare3  cpu    n=10  0.999 [0.992, 1.005]       PASS
    compare3  ab     n=10  1.000 [0.995, 1.005]       PASS
NOT QUALIFIED all-compare+bulk-bw_heavy: 3 pass, 3 fail, 0 undecided (the Worker would refuse this today, so it is run by the kit's start path)
    compare1  cpu    n=10  0.995 [0.982, 1.008]       PASS
    compare1  ab     n=10  1.223 [1.207, 1.226]       FAIL  (the whole interval [1.207, 1.226] is beyond 1 +- 0.03)
    compare2  cpu    n=10  0.997 [0.986, 1.007]       PASS
    compare2  ab     n=10  1.235 [1.205, 1.249]       FAIL  (the whole interval [1.205, 1.249] is beyond 1 +- 0.03)
    compare3  cpu    n=10  0.993 [0.981, 1.003]       PASS
    compare3  ab     n=10  1.237 [1.217, 1.248]       FAIL  (the whole interval [1.217, 1.248] is beyond 1 +- 0.03)
NOT QUALIFIED all-compare+bulk-io_heavy: 3 pass, 3 fail, 0 undecided (the Worker would refuse this today, so it is run by the kit's start path)
    compare1  cpu    n=10  1.005 [0.996, 1.015]       PASS
    compare1  ab     n=10  1.112 [1.109, 1.120]       FAIL  (the whole interval [1.109, 1.120] is beyond 1 +- 0.03)
    compare2  cpu    n=10  1.006 [0.997, 1.020]       PASS
    compare2  ab     n=10  1.113 [1.107, 1.123]       FAIL  (the whole interval [1.107, 1.123] is beyond 1 +- 0.03)
    compare3  cpu    n=10  0.993 [0.979, 1.016]       PASS
    compare3  ab     n=10  1.114 [1.108, 1.123]       FAIL  (the whole interval [1.108, 1.123] is beyond 1 +- 0.03)

A/A noise band (the same lane alone twice, second over first)
    compare1  ab     n=10  1.000 [0.992, 1.002]       clean
    compare1  cpu    n=10  1.005 [0.989, 1.018]       clean
    compare2  ab     n=10  0.999 [0.983, 1.004]       clean
    compare2  cpu    n=10  1.009 [0.993, 1.023]       clean
    compare3  ab     n=10  0.999 [0.993, 1.012]       clean
    compare3  cpu    n=10  0.999 [0.982, 1.010]       clean
    solo      ab     n=10  0.998 [0.990, 1.003]       clean
    solo      cpu    n=10  0.999 [0.986, 1.011]       clean

Calibration per cell class (may absolute rows be taken beside other jobs)
    compute    QUALIFIED     beside_allowed=true
    paired_ab  NOT QUALIFIED beside_allowed=false

Ratios outside the big-ratio limits, listed whatever the verdict (10):
    aa-compare3 compare3 ab role aa: median 0.999 (round), n=10: round 7 0.8955
    pair-compare1-compare3 compare3 ab role victim: median 1.000 (round), n=10: round 7 0.897
    all-compare compare3 ab role victim: median 1.004 (round), n=10: round 7 0.8934
    all-compare+bulk-cpu compare3 ab role victim: median 1.000 (round), n=10: round 7 0.8975
    all-compare+bulk-bw_heavy compare1 ab role victim: median 1.223 (median), n=10: round 1 1.2243, round 2 1.222, round 3 1.2065, round 4 1.2073, round 5 1.2265
    all-compare+bulk-bw_heavy compare2 ab role victim: median 1.235 (median), n=10: round 1 1.2345, round 2 1.2499, round 3 1.2316, round 4 1.1956, round 5 1.2365
    all-compare+bulk-bw_heavy compare3 ab role victim: median 1.237 (median), n=10: round 1 1.239, round 2 1.2479, round 3 1.2404, round 4 1.2511, round 5 1.2526
    all-compare+bulk-io_heavy compare1 ab role victim: median 1.112 (median), n=10: round 1 1.1166, round 2 1.1089, round 3 1.12, round 4 1.1126, round 5 1.1122
    all-compare+bulk-io_heavy compare2 ab role victim: median 1.113 (median), n=10: round 1 1.111, round 2 1.1263, round 3 1.1222, round 4 1.1043, round 5 1.1144
    all-compare+bulk-io_heavy compare3 ab role victim: median 1.114 (median), n=10: round 1 1.1241, round 2 1.1302, round 3 1.1074, round 4 1.1105, round 5 1.1227

Invalid rounds, listed and not counted (0):
