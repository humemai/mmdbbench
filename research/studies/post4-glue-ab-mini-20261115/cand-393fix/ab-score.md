# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 78 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:b77f887d4452

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | control | control of #393 | 16.311 | 17.279 | 16.219 | 1.059 [1.049, 1.086] | 12 | 0.998 [0.982, 1.005] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_1 | control | #393 | 133.7 | 121.9 | 135.3 | 0.908 [0.840, 0.942] | 12 | 1.005 [0.960, 1.024] | WEAK | CI [0.840, 0.942] wider than 0.10 x median 0.908 |
| n_async_nar_100 | target | #393 | 16.610 | 17.455 | 16.461 | 1.045 [1.033, 1.071] | 12 | 0.992 [0.973, 1.005] | REGRESSION |  |
| n_async_nar_100k | target | #393 | 16.336 | 2.512 | 16.304 | 0.154 [0.151, 0.156] | 12 | 0.999 [0.992, 1.005] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 16.641 | 5.392 | 16.585 | 0.323 [0.319, 0.327] | 12 | 0.996 [0.988, 1.002] | IMPROVED |  |
| n_async_nar_cb_100k | target | #393 | 46.004 | 27.415 | 45.953 | 0.594 [0.591, 0.599] | 12 | 1.001 [0.993, 1.010] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 39.176 | 22.217 | 39.229 | 0.567 [0.563, 0.571] | 12 | 1.005 [0.995, 1.017] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 21.470 | 4.531 | 21.516 | 0.209 [0.208, 0.213] | 12 | 0.998 [0.990, 1.009] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 186.6 | 186.3 | 186.7 | 1.001 [0.980, 1.018] | 12 | 1.003 [0.997, 1.006] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 94.965 | 78.830 | 93.424 | 0.833 [0.822, 0.841] | 12 | 0.984 [0.967, 1.007] | FASTER | guard: no claim |
| n_l1_crud_read | guard | GUARD | 25.889 | 25.989 | 25.933 | 1.002 [0.997, 1.008] | 12 | 1.001 [0.987, 1.012] | SAME |  |
| n_l1_crud_update | guard | GUARD | 73.996 | 73.109 | 73.880 | 0.988 [0.982, 0.993] | 12 | 0.998 [0.995, 1.005] | SAME |  |
| n_l1_li_load | guard | GUARD | 6.091 | 6.132 | 6.094 | 1.009 [1.004, 1.016] | 12 | 0.993 [0.990, 1.017] | SAME |  |
| n_l1_new_order | guard | GUARD | 215.5 | 214.0 | 214.7 | 0.997 [0.987, 1.007] | 12 | 1.002 [0.988, 1.010] | SAME |  |
| n_l1_part_load | guard | GUARD | 9.310 | 9.207 | 9.306 | 0.989 [0.987, 0.993] | 12 | 1.000 [0.998, 1.001] | SAME |  |
| n_l1_payment | guard | GUARD | 170.9 | 172.0 | 170.7 | 1.003 [0.995, 1.013] | 12 | 1.001 [0.988, 1.006] | SAME |  |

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
| #393 | n_async_nar_1k, n_async_nar_100k, n_async_nar_cb_1k, n_async_nar_cb_100k, n_async_wide_100k | n_async_nar_100 (REGRESSION) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (FASTER), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | 233.4 | 321.6 | 1.383 [1.362, 1.405] | 135.4 | 225.1 | 1.674 [1.640, 1.716] | 0.0 | 20.5 |
| n_async_nar_1 | 177.9 | 175.9 | 0.988 [0.987, 0.989] | 81.4 | 82.0 | 1.007 [1.007, 1.007] | 74428.4 | 74432.5 |
| n_async_nar_100 | 178.1 | 176.5 | 0.991 [0.989, 0.991] | 81.5 | 82.0 | 1.007 [1.007, 1.007] | 0.8 | 0.8 |
| n_async_nar_100k | 245.6 | 237.6 | 0.968 [0.966, 0.969] | 148.0 | 142.0 | 0.960 [0.959, 0.960] | 655.4 | 584.0 |
| n_async_nar_1k | 182.5 | 177.5 | 0.971 [0.970, 0.973] | 85.5 | 82.9 | 0.970 [0.970, 0.970] | 414.1 | 54.9 |
| n_async_nar_cb_100k | 375.0 | 372.5 | 0.995 [0.988, 1.005] | 172.2 | 259.9 | 1.508 [1.481, 1.552] | 787.0 | 1709.4 |
| n_async_nar_cb_1k | 200.6 | 192.8 | 0.960 [0.959, 0.962] | 97.2 | 96.5 | 0.988 [0.983, 0.995] | -621.4 | 26.0 |
| n_async_wide_100k | 309.6 | 325.3 | 1.050 [1.039, 1.063] | 210.3 | 227.1 | 1.077 [1.062, 1.095] | 983.7 | 211.3 |
| n_l1_crud_delete | 228.4 | 228.3 | 1.001 [0.997, 1.003] | 122.4 | 122.5 | 1.000 [0.996, 1.017] | -2163.7 | -2814.0 |
| n_l1_crud_insert | 229.5 | 229.1 | 1.001 [0.996, 1.004] | 127.7 | 128.9 | 1.013 [1.006, 1.017] | -217.1 | -231.4 |
| n_l1_crud_read | 229.4 | 229.2 | 1.001 [0.997, 1.003] | 127.5 | 129.0 | 1.014 [1.008, 1.017] | -36.9 | 5.1 |
| n_l1_crud_update | 228.9 | 228.7 | 1.002 [0.997, 1.004] | 126.7 | 128.1 | 1.013 [1.008, 1.018] | -474.1 | -478.2 |
| n_l1_li_load | 282.3 | 281.2 | 0.996 [0.994, 0.999] | 180.2 | 180.6 | 1.003 [1.000, 1.009] | 355.3 | 354.1 |
| n_l1_new_order | 270.6 | 270.3 | 1.001 [0.998, 1.003] | 155.8 | 156.9 | 1.010 [1.007, 1.014] | -6207.5 | -6166.5 |
| n_l1_part_load | 230.3 | 228.4 | 0.991 [0.990, 0.992] | 130.8 | 131.0 | 1.001 [1.001, 1.001] | 451.2 | 449.3 |
| n_l1_payment | 257.1 | 256.8 | 1.001 [0.998, 1.003] | 127.6 | 128.9 | 1.012 [1.006, 1.016] | -14790.7 | -14783.5 |

## Summary

IMPROVED 5, FASTER 1, SAME 7, UNRESOLVED 0, REGRESSION 1, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 1, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_async_nar_100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_async_ctl_keys_1k (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating figure has a verdict that is not WEAK or INVALID).**
ok
