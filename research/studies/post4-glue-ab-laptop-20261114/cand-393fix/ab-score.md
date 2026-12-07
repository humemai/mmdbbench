# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 102 (rounds 0..16); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:b77f887d4452

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | control | control of #393 | 12.427 | 12.971 | 13.034 | 1.061 [0.913, 1.113] | 10 | 0.988 [0.919, 1.088] | WEAK | CI [0.913, 1.113] wider than 0.10 x median 1.061 |
| n_async_nar_1 | control | #393 | 92.834 | 93.116 | 95.178 | 0.991 [0.870, 1.074] | 10 | 1.005 [0.928, 1.062] | WEAK | CI [0.870, 1.074] wider than 0.10 x median 0.991 |
| n_async_nar_100 | target | #393 | 11.369 | 12.028 | 11.413 | 1.062 [1.045, 1.069] | 10 | 1.001 [0.991, 1.010] | REGRESSION |  |
| n_async_nar_100k | target | #393 | 11.354 | 1.820 | 11.319 | 0.161 [0.160, 0.164] | 10 | 0.997 [0.990, 1.003] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 11.501 | 3.892 | 11.561 | 0.337 [0.334, 0.343] | 10 | 1.000 [0.992, 1.011] | IMPROVED |  |
| n_async_nar_cb_100k | target | #393 | 35.475 | 25.044 | 35.389 | 0.709 [0.699, 0.715] | 10 | 0.993 [0.990, 1.004] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 27.409 | 18.532 | 27.586 | 0.676 [0.668, 0.684] | 10 | 0.997 [0.993, 1.009] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 15.303 | 3.168 | 15.238 | 0.207 [0.207, 0.210] | 10 | 0.996 [0.994, 0.998] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 139.3 | 138.9 | 139.1 | 0.999 [0.993, 1.004] | 12 | 1.004 [0.998, 1.007] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.914 | 66.463 | 66.799 | 0.996 [0.991, 0.998] | 12 | 0.998 [0.994, 1.002] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.972 | 21.637 | 21.893 | 0.983 [0.970, 0.988] | 12 | 0.997 [0.993, 1.001] | SAME |  |
| n_l1_crud_update | guard | GUARD | 63.668 | 64.182 | 63.617 | 1.013 [1.004, 1.017] | 12 | 0.999 [0.993, 1.001] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.142 | 4.143 | 4.138 | 1.000 [0.998, 1.003] | 12 | 1.000 [0.998, 1.001] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.3 | 168.4 | 167.0 | 1.006 [1.000, 1.009] | 12 | 0.998 [0.994, 1.001] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.449 | 7.371 | 7.507 | 1.003 [0.976, 1.012] | 12 | 1.003 [0.998, 1.022] | SAME |  |
| n_l1_payment | guard | GUARD | 137.1 | 137.6 | 137.2 | 1.005 [1.001, 1.009] | 12 | 1.001 [0.999, 1.005] | SAME |  |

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
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_async_ctl_keys_1k | 214.8 | 305.8 | 1.430 [1.400, 1.450] | 133.8 | 226.7 | 1.702 [1.640, 1.736] | 0.0 | 20.5 |
| n_async_nar_1 | 159.3 | 159.3 | 1.000 [0.998, 1.001] | 81.8 | 82.3 | 1.006 [1.005, 1.006] | 74313.7 | 74305.5 |
| n_async_nar_100 | 160.2 | 159.8 | 0.996 [0.996, 0.998] | 81.8 | 82.3 | 1.006 [1.005, 1.006] | 0.8 | 0.8 |
| n_async_nar_100k | 227.8 | 220.9 | 0.969 [0.967, 0.970] | 148.5 | 142.3 | 0.958 [0.958, 0.960] | 656.4 | 582.9 |
| n_async_nar_1k | 164.6 | 160.8 | 0.976 [0.975, 0.978] | 85.9 | 83.2 | 0.969 [0.968, 0.971] | 419.4 | 55.3 |
| n_async_nar_cb_100k | 350.6 | 356.0 | 1.013 [0.993, 1.019] | 166.7 | 261.7 | 1.568 [1.470, 1.589] | 722.5 | 1725.4 |
| n_async_nar_cb_1k | 183.4 | 176.3 | 0.960 [0.958, 0.963] | 97.7 | 97.3 | 0.990 [0.983, 0.995] | -638.8 | 61.2 |
| n_async_wide_100k | 290.0 | 309.9 | 1.069 [1.042, 1.074] | 208.7 | 228.6 | 1.098 [1.065, 1.105] | 989.7 | 208.1 |
| n_l1_crud_delete | 214.3 | 212.7 | 0.992 [0.987, 0.995] | 123.5 | 124.3 | 1.005 [0.997, 1.015] | -2559.0 | -2493.4 |
| n_l1_crud_insert | 215.2 | 213.6 | 0.991 [0.986, 0.996] | 129.3 | 130.2 | 1.008 [0.996, 1.011] | -198.7 | -225.3 |
| n_l1_crud_read | 215.3 | 213.6 | 0.991 [0.986, 0.996] | 129.5 | 130.2 | 1.007 [0.997, 1.010] | 3.1 | -29.7 |
| n_l1_crud_update | 214.8 | 213.2 | 0.991 [0.986, 0.996] | 128.4 | 129.2 | 1.008 [0.997, 1.011] | -564.2 | -547.8 |
| n_l1_li_load | 265.6 | 264.2 | 0.992 [0.991, 0.998] | 180.5 | 181.3 | 1.004 [0.995, 1.006] | 353.4 | 354.4 |
| n_l1_new_order | 256.1 | 254.3 | 0.993 [0.988, 0.995] | 157.1 | 157.9 | 1.005 [0.998, 1.007] | -6245.4 | -6303.7 |
| n_l1_part_load | 212.0 | 211.2 | 0.996 [0.993, 0.997] | 131.1 | 131.3 | 1.001 [1.001, 1.002] | 450.6 | 449.0 |
| n_l1_payment | 242.5 | 241.1 | 0.994 [0.991, 0.996] | 129.0 | 130.0 | 1.008 [0.997, 1.010] | -14723.1 | -14693.4 |

## Summary

IMPROVED 5, FASTER 0, SAME 8, UNRESOLVED 0, REGRESSION 1, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 2, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_async_nar_100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating figure has a verdict that is not WEAK or INVALID).**
ok
