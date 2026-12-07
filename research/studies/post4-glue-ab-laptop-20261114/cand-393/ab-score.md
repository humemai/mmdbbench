# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 126 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:f15a1f9dba57

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | control | control of #393 | 12.705 | 12.765 | 12.829 | 0.988 [0.960, 1.061] | 17 | 0.991 [0.952, 1.060] | WEAK | CI [0.960, 1.061] wider than 0.10 x median 0.988 |
| n_async_nar_1 | control | #393 | 92.926 | 145.4 | 93.309 | 1.571 [1.498, 1.611] | 17 | 1.023 [0.967, 1.066] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_100 | target | #393 | 11.316 | 4.579 | 11.337 | 0.404 [0.390, 0.421] | 17 | 1.000 [0.998, 1.003] | IMPROVED |  |
| n_async_nar_100k | target | #393 | 11.291 | 1.892 | 11.295 | 0.167 [0.166, 0.169] | 17 | 1.002 [0.999, 1.005] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 11.465 | 2.952 | 11.499 | 0.260 [0.242, 0.281] | 17 | 1.004 [0.998, 1.008] | WEAK | CI [0.242, 0.281] wider than 0.10 x median 0.260 |
| n_async_nar_cb_100k | target | #393 | 35.254 | 25.697 | 35.421 | 0.727 [0.726, 0.732] | 17 | 1.001 [0.995, 1.008] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 27.222 | 18.013 | 27.306 | 0.656 [0.649, 0.665] | 17 | 1.002 [1.001, 1.005] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 15.278 | 3.321 | 15.293 | 0.219 [0.213, 0.223] | 17 | 1.002 [0.999, 1.007] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 139.2 | 139.2 | 139.1 | 0.999 [0.997, 1.002] | 19 | 0.999 [0.995, 1.001] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.496 | 67.786 | 66.398 | 1.018 [1.010, 1.022] | 19 | 1.000 [0.992, 1.003] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.975 | 22.004 | 21.843 | 1.008 [0.994, 1.016] | 19 | 0.996 [0.990, 1.001] | SAME |  |
| n_l1_crud_update | guard | GUARD | 63.656 | 63.976 | 63.587 | 1.004 [0.999, 1.015] | 19 | 1.003 [0.994, 1.006] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.136 | 4.132 | 4.129 | 1.001 [0.996, 1.007] | 19 | 0.998 [0.995, 1.001] | SAME |  |
| n_l1_new_order | guard | GUARD | 166.9 | 170.2 | 166.5 | 1.017 [1.015, 1.021] | 19 | 0.997 [0.996, 1.002] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.343 | 7.435 | 7.286 | 1.017 [1.002, 1.027] | 19 | 0.990 [0.984, 1.000] | SAME |  |
| n_l1_payment | guard | GUARD | 136.1 | 138.6 | 136.3 | 1.018 [1.014, 1.021] | 19 | 1.001 [0.999, 1.003] | SAME |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| n_async_ctl_keys_1k | ok b9182b6f5e395984 | ok b9182b6f5e395984 |
| n_async_nar_1 | ok 0c2795b2a8833e8e | ok 0c2795b2a8833e8e |
| n_async_nar_100 | ok c90877be73ceca13 | ok c90877be73ceca13 |
| n_async_nar_100k | ok b5e3c68156ba672c | ok b5e3c68156ba672c |
| n_async_nar_1k | ok 536d79285bf03582 | ok 536d79285bf03582 |
| n_async_nar_cb_100k | ok acdc45e6bcea0bed | ok acdc45e6bcea0bed |
| n_async_nar_cb_1k | ok d8fc6d9bacba4484 | ok d8fc6d9bacba4484 |
| n_async_wide_100k | ok b5e3c68156ba672c | ok b5e3c68156ba672c |
| n_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| n_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| n_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| n_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| n_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| n_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| n_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| n_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #393 | n_async_nar_100, n_async_nar_100k, n_async_nar_cb_1k, n_async_nar_cb_100k, n_async_wide_100k | n_async_nar_1k (WEAK) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | 202.0 | 314.1 | 1.546 [1.521, 1.566] | 133.9 | 246.0 | 1.820 [1.779, 1.842] | 0.0 | 16.4 |
| n_async_nar_1 | 147.0 | 157.7 | 1.074 [1.072, 1.074] | 81.8 | 92.5 | 1.132 [1.131, 1.132] | 74326.0 | 93732.9 |
| n_async_nar_100 | 147.9 | 160.0 | 1.082 [1.081, 1.083] | 81.8 | 93.8 | 1.147 [1.146, 1.147] | 0.8 | 225.3 |
| n_async_nar_100k | 215.5 | 219.9 | 1.021 [1.019, 1.022] | 148.4 | 152.5 | 1.027 [1.027, 1.029] | 657.4 | 603.3 |
| n_async_nar_1k | 152.1 | 161.2 | 1.060 [1.059, 1.062] | 85.8 | 94.9 | 1.106 [1.106, 1.108] | 417.0 | 51.2 |
| n_async_nar_cb_100k | 337.8 | 360.3 | 1.066 [1.040, 1.069] | 166.3 | 275.3 | 1.644 [1.574, 1.661] | 717.4 | 1745.4 |
| n_async_nar_cb_1k | 170.9 | 176.6 | 1.033 [1.031, 1.034] | 97.7 | 109.0 | 1.116 [1.112, 1.118] | -641.8 | 152.8 |
| n_async_wide_100k | 277.1 | 314.5 | 1.130 [1.112, 1.143] | 208.3 | 246.5 | 1.180 [1.156, 1.195] | 989.3 | 225.0 |
| n_l1_crud_delete | 201.8 | 203.7 | 1.009 [1.008, 1.012] | 122.9 | 124.7 | 1.016 [1.003, 1.029] | -2518.0 | -2636.8 |
| n_l1_crud_insert | 202.9 | 204.7 | 1.010 [1.008, 1.013] | 128.9 | 130.5 | 1.013 [1.011, 1.019] | -201.7 | -139.3 |
| n_l1_crud_read | 202.8 | 204.6 | 1.009 [1.008, 1.013] | 128.9 | 130.5 | 1.014 [1.009, 1.017] | -18.4 | -36.9 |
| n_l1_crud_update | 202.4 | 204.4 | 1.010 [1.009, 1.013] | 127.8 | 129.6 | 1.015 [1.010, 1.018] | -585.7 | -514.0 |
| n_l1_li_load | 253.4 | 254.8 | 1.005 [1.004, 1.006] | 180.5 | 181.6 | 1.006 [1.004, 1.007] | 353.9 | 354.4 |
| n_l1_new_order | 243.7 | 245.4 | 1.007 [1.006, 1.008] | 157.0 | 158.2 | 1.008 [1.007, 1.009] | -6210.6 | -6284.3 |
| n_l1_part_load | 199.9 | 200.6 | 1.003 [1.003, 1.006] | 131.0 | 131.4 | 1.003 [1.003, 1.006] | 450.2 | 449.7 |
| n_l1_payment | 230.3 | 231.9 | 1.007 [1.006, 1.008] | 128.6 | 130.1 | 1.012 [1.011, 1.015] | -14895.1 | -14773.2 |

## Summary

IMPROVED 5, FASTER 0, SAME 8, UNRESOLVED 0, REGRESSION 0, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 2, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_async_nar_1k) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_async_nar_1 (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_async_nar_1k: WEAK CI [0.242, 0.281] wider than 0.10 x median 0.260), not reportable until rerun.**
WEAK 1
