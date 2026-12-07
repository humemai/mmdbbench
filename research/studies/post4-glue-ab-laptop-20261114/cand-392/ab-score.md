# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 126 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_im_ctl_decimal_10k | control | control of #392 | 2.987 | 3.841 | 2.813 | 1.386 [1.186, 1.501] | 10 | 0.914 [0.853, 1.033] | WEAK | CI [1.186, 1.501] wider than 0.10 x median 1.386 |
| j_im_narrow_1 | target | #392 | 250.8 | 253.8 | 252.7 | 0.987 [0.959, 1.044] | 10 | 0.984 [0.933, 1.033] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100 | target | #392 | 10.767 | 8.361 | 10.879 | 0.756 [0.692, 0.844] | 10 | 0.981 [0.901, 1.134] | WEAK | CI [0.692, 0.844] wider than 0.10 x median 0.756; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100k | target | #392 | 2.994 | 1.956 | 3.038 | 0.646 [0.575, 0.755] | 10 | 1.109 [0.926, 1.201] | WEAK | CI [0.575, 0.755] wider than 0.10 x median 0.646; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_10k | target | #392 | 5.619 | 3.350 | 5.663 | 0.593 [0.526, 0.646] | 10 | 1.002 [0.873, 1.083] | WEAK | CI [0.526, 0.646] wider than 0.10 x median 0.593; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_par_100k | target | #392 | 4.286 | 3.712 | 4.283 | 0.893 [0.862, 0.946] | 10 | 1.026 [0.973, 1.086] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100 | target | #392 | 18.049 | 7.677 | 18.576 | 0.430 [0.394, 0.446] | 10 | 1.113 [0.948, 1.147] | WEAK | CI [0.394, 0.446] wider than 0.10 x median 0.430; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100k | target | #392 | 9.249 | 3.338 | 9.352 | 0.372 [0.361, 0.393] | 10 | 1.024 [0.947, 1.123] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_10k | target | #392 | 10.984 | 3.787 | 10.107 | 0.368 [0.320, 0.384] | 10 | 0.932 [0.720, 1.258] | WEAK | CI [0.320, 0.384] wider than 0.10 x median 0.368; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_widenull_10k | target | #392 | 11.032 | 5.215 | 11.422 | 0.522 [0.456, 0.579] | 10 | 0.937 [0.794, 1.170] | WEAK | CI [0.456, 0.579] wider than 0.10 x median 0.522; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_delete | guard | GUARD | 202.7 | 206.2 | 209.4 | 1.156 [0.946, 1.215] | 13 | 1.133 [0.940, 1.176] | WEAK | CI [0.946, 1.215] wider than 0.10 x median 1.156; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 82.069 | 79.654 | 83.955 | 0.973 [0.839, 1.091] | 13 | 1.049 [0.914, 1.189] | WEAK | CI [0.839, 1.091] wider than 0.10 x median 0.973; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 31.542 | 29.692 | 29.383 | 0.950 [0.786, 1.026] | 13 | 1.080 [0.910, 1.253] | WEAK | CI [0.786, 1.026] wider than 0.10 x median 0.950; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 93.076 | 92.499 | 90.934 | 1.017 [0.842, 1.176] | 13 | 1.014 [0.894, 1.292] | WEAK | CI [0.842, 1.176] wider than 0.10 x median 1.017; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 6.092 | 6.122 | 6.154 | 1.007 [0.925, 1.038] | 13 | 1.009 [0.953, 1.114] | WEAK | CI [0.925, 1.038] wider than 0.10 x median 1.007; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 354.0 | 350.1 | 354.3 | 0.990 [0.949, 1.034] | 13 | 1.044 [0.979, 1.159] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 11.297 | 9.315 | 11.033 | 0.811 [0.798, 0.840] | 13 | 0.997 [0.938, 1.015] | FASTER | guard: no claim |
| j_l1_payment | guard | GUARD | 178.2 | 184.5 | 184.3 | 1.028 [1.016, 1.093] | 13 | 1.105 [1.030, 1.162] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_im_ctl_decimal_10k | ok e268413abe64bd02 | ok e268413abe64bd02 |
| j_im_narrow_1 | ok 9619fc3801582191 | ok 9619fc3801582191 |
| j_im_narrow_100 | ok b826295cf4118128 | ok b826295cf4118128 |
| j_im_narrow_100k | ok 948408c893b343db | ok 948408c893b343db |
| j_im_narrow_10k | ok 9db67d3a9739d468 | ok 9db67d3a9739d468 |
| j_im_narrow_par_100k | ok 1393b888ca41ba52 | ok 1393b888ca41ba52 |
| j_im_wide_100 | ok f6e6d6d972adee43 | ok f6e6d6d972adee43 |
| j_im_wide_100k | ok 58d0d3c7f878e1ac | ok 58d0d3c7f878e1ac |
| j_im_wide_10k | ok f5caa821bb5d338f | ok f5caa821bb5d338f |
| j_im_widenull_10k | ok 2e01e5b01d57734e | ok 2e01e5b01d57734e |
| j_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| j_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| j_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| j_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| j_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| j_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| j_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| j_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #392 | - | j_im_narrow_1 (WEAK), j_im_narrow_100 (WEAK), j_im_narrow_10k (WEAK), j_im_narrow_100k (WEAK), j_im_wide_100 (WEAK), j_im_wide_10k (WEAK), j_im_wide_100k (WEAK), j_im_widenull_10k (WEAK), j_im_narrow_par_100k (WEAK) |
| GUARD | - | j_l1_part_load (FASTER), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_im_ctl_decimal_10k | 561.7 | 412.1 | 0.657 [0.584, 0.770] | 501.1 | 342.8 | 0.626 [0.509, 0.803] | 1566.9 | 49.7 |
| j_im_narrow_1 | 191.2 | 190.9 | 1.000 [0.714, 1.096] | 144.2 | 141.2 | 0.999 [0.652, 1.067] | 27809.8 | 20033.5 |
| j_im_narrow_100 | 208.2 | 200.7 | 0.954 [0.758, 0.995] | 141.4 | 135.1 | 0.958 [0.918, 0.982] | -514.7 | 37.9 |
| j_im_narrow_100k | 409.0 | 357.6 | 0.837 [0.811, 0.870] | 338.1 | 287.0 | 0.762 [0.656, 0.857] | 666.3 | 480.1 |
| j_im_narrow_10k | 267.1 | 221.3 | 0.855 [0.841, 0.898] | 219.5 | 167.7 | 0.865 [0.822, 0.962] | 1108.3 | 430.9 |
| j_im_narrow_par_100k | 541.1 | 386.6 | 0.704 [0.478, 0.752] | 405.0 | 335.7 | 0.791 [0.570, 0.938] | -444.8 | 366.6 |
| j_im_wide_100 | 412.4 | 374.1 | 0.903 [0.751, 1.027] | 358.4 | 327.5 | 0.890 [0.722, 1.032] | 62.7 | 382.6 |
| j_im_wide_100k | 813.7 | 499.1 | 0.636 [0.529, 0.675] | 749.8 | 426.1 | 0.590 [0.486, 0.635] | 1929.0 | 848.9 |
| j_im_wide_10k | 472.8 | 302.6 | 0.596 [0.514, 0.661] | 410.5 | 230.2 | 0.573 [0.438, 0.641] | 1767.6 | 76.3 |
| j_im_widenull_10k | 508.7 | 373.6 | 0.639 [0.516, 0.782] | 459.3 | 302.5 | 0.611 [0.401, 0.687] | 2627.0 | -210.2 |
| j_l1_crud_delete | 388.9 | 544.8 | 1.214 [0.858, 1.657] | 340.3 | 380.7 | 1.028 [0.847, 1.749] | 1640.4 | 2027.5 |
| j_l1_crud_insert | 466.4 | 545.0 | 1.324 [0.932, 1.613] | 341.1 | 482.2 | 1.359 [0.997, 1.460] | 39.9 | 48.1 |
| j_l1_crud_read | 400.0 | 466.1 | 1.112 [0.981, 1.411] | 352.5 | 342.4 | 1.124 [0.978, 1.469] | 14.3 | 7.2 |
| j_l1_crud_update | 444.0 | 454.7 | 1.121 [0.981, 1.414] | 333.9 | 333.8 | 1.029 [0.978, 1.575] | 20.5 | 70.7 |
| j_l1_li_load | 488.8 | 464.7 | 0.962 [0.825, 1.042] | 424.3 | 413.1 | 1.005 [0.808, 1.047] | 299.0 | 579.2 |
| j_l1_new_order | 545.1 | 535.3 | 0.963 [0.739, 1.065] | 346.5 | 392.9 | 1.007 [1.000, 1.340] | -40258.6 | 2239.5 |
| j_l1_part_load | 400.3 | 380.4 | 0.917 [0.774, 1.022] | 334.4 | 325.2 | 0.934 [0.698, 1.025] | 1136.3 | 1056.4 |
| j_l1_payment | 504.2 | 549.1 | 1.276 [1.106, 1.404] | 457.3 | 501.5 | 1.311 [1.115, 1.451] | 11945.0 | 12802.0 |

## Summary

IMPROVED 0, FASTER 1, SAME 0, UNRESOLVED 0, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 17, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_im_narrow_1, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_payment) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (16 item(s); first: j_im_narrow_1: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_im_narrow_100: WEAK CI [0.692, 0.844] wider than 0.10 x median 0.756; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_im_narrow_100k: WEAK CI [0.575, 0.755] wider than 0.10 x median 0.646; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_im_narrow_10k: WEAK CI [0.526, 0.646] wider than 0.10 x median 0.593; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_im_narrow_par_100k: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 16
