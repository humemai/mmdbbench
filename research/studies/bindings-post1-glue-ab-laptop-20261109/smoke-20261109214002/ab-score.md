# ab.py score: the released 26.11.1 wheels (A, Z) against the post1 candidate (B), the glue-fix figures

Kept runs: 60 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 3 and 4.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | confounded | #319 #335 | 0.240 | 0.152 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_e2_cv | control | control (#318 #330 on g1) | 0.201 | 0.254 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_g1_cv | control | control (#318 #330 on g1) | 0.223 | 0.301 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_g1_df | confounded | #319 #335 | 0.310 | 0.280 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_l3d_ar | confounded | #319 #335 | 0.190 | 0.212 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_l3d_cv | control | control (#318 #330 on g1) | 0.168 | 0.190 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_li_impar | info | #318 #330 | 0.300 | 0.292 | - | - | - | INFO |  |
| j_li_num | control | control | 0.097 | 0.144 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_li_par | gating | #324 #334 | 0.158 | 0.160 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_to_arrow_100k | info | control of #331 | 0.024 | 0.024 | - | - | - | INFO |  |
| j_to_arrow_1M | info | control of #331 | 0.072 | 0.052 | - | - | - | INFO |  |
| j_to_columns_100k | info | control of #331 | 0.009 | 0.010 | - | - | - | INFO |  |
| j_to_columns_1M | info | control of #331 | 0.036 | 0.069 | - | - | - | INFO |  |
| j_to_dataframe_100k | info | control of #331 | 0.012 | 0.007 | - | - | - | INFO |  |
| j_to_dataframe_1M | info | control of #331 | 0.027 | 0.055 | - | - | - | INFO |  |
| n_create_batched | gating | #317 #329 | 0.008 | 0.008 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_create_tx | info | #317 #329 | 0.007 | 0.007 | - | - | - | INFO |  |
| n_e2_ar | confounded | #319 #335 | 0.436 | 0.433 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_e2_cv | control | control (#318 #330 on g1) | 0.081 | 0.085 | - | - | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')] |
| n_edge_batched | gating | #317 #329 | 0.013 | 0.013 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_g1_cv | control | control (#318 #330 on g1) | 0.108 | 0.085 | - | - | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')] |
| n_g1_df | confounded | #319 #335 | 0.098 | 0.096 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_l3d_ar | confounded | #319 #335 | 0.626 | 0.627 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_l3d_cv | control | control (#318 #330 on g1) | 0.121 | 0.131 | - | - | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=2500', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=2500', 'unknown')] |
| n_li_date | gating | #316 #333 | 0.165 | 0.164 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| n_li_par | gating | #325 | 0.090 | 0.116 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_li_seq | control | control | 0.075 | 0.067 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_to_arrow_100k | info | #331 | 0.015 | 0.015 | - | - | - | INFO |  |
| n_to_arrow_1M | info | #331 | 0.050 | 0.050 | - | - | - | INFO |  |
| n_to_columns_100k | info | #331 | 0.013 | 0.013 | - | - | - | INFO |  |
| n_to_columns_1M | info | #331 | 0.051 | 0.052 | - | - | - | INFO |  |
| n_to_dataframe_100k | info | #331 | 0.012 | 0.012 | - | - | - | INFO |  |
| n_to_dataframe_1M | info | #331 | 0.047 | 0.048 | - | - | - | INFO |  |
| n_update_batched | gating | #317 #329 | 0.016 | 0.017 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |

## WAL records of the vertex figures (read in an untimed probe before the measured calls; route, commit, database WAL flag)

| figure | A | B |
|---|---|---|
| j_e2_ar | graph_batch;use_wal=unset commit_every=unset True | graph_batch;use_wal=unset commit_every=unset True |
| j_e2_cv | graph_batch;use_wal=True commit_every=5000 True | graph_batch;use_wal=True commit_every=5000 True |
| j_g1_cv | graph_batch;use_wal=True commit_every=unset True | graph_batch;use_wal=True commit_every=unset True |
| j_g1_df | graph_batch;use_wal=unset commit_every=unset True | graph_batch;use_wal=unset commit_every=unset True |
| j_l3d_ar | graph_batch;use_wal=unset commit_every=unset True | graph_batch;use_wal=unset commit_every=unset True |
| j_l3d_cv | graph_batch;use_wal=True commit_every=2500 True | graph_batch;use_wal=True commit_every=2500 True |
| n_e2_ar | graph_batch;use_wal=unset commit_every=unset unknown | graph_batch;use_wal=unset commit_every=unset unknown |
| n_e2_cv | graph_batch;use_wal=True commit_every=5000 unknown | graph_batch;use_wal=True commit_every=5000 unknown |
| n_g1_cv | graph_batch;use_wal=True commit_every=unset unknown | graph_batch;use_wal=True commit_every=unset unknown |
| n_g1_df | graph_batch;use_wal=unset commit_every=unset unknown | graph_batch;use_wal=unset commit_every=unset unknown |
| n_l3d_ar | graph_batch;use_wal=unset commit_every=unset unknown | graph_batch;use_wal=unset commit_every=unset unknown |
| n_l3d_cv | graph_batch;use_wal=True commit_every=2500 unknown | graph_batch;use_wal=True commit_every=2500 unknown |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A cgroup anon growth MiB | B cgroup anon growth MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | 332.7 | 359.3 | - | 242.4 | 243.4 | - | 247.0 | -2587.9 | 2.4 | -24.7 |
| j_e2_cv | 267.9 | 214.1 | - | 221.1 | 167.3 | - | 2762.3 | 1974.3 | 26.3 | 18.8 |
| j_g1_cv | 221.8 | 205.3 | - | 175.6 | 149.2 | - | 5421.9 | 2258.1 | 51.7 | 21.5 |
| j_g1_df | 298.7 | 297.5 | - | 217.6 | 216.5 | - | 2807.4 | 3834.7 | 26.8 | 36.6 |
| j_l3d_ar | 402.0 | 346.5 | - | 320.2 | 264.0 | - | 4668.6 | 2311.8 | 44.5 | 22.0 |
| j_l3d_cv | 218.6 | 232.1 | - | 171.7 | 171.4 | - | 66.4 | -1486.4 | 0.6 | -14.2 |
| j_li_impar | 203.9 | 206.9 | - | 157.8 | 160.7 | - | 3105.2 | 3616.4 | 29.6 | 34.5 |
| j_li_num | 161.8 | 164.4 | - | 115.5 | 118.1 | - | 874.1 | 411.6 | 8.3 | 3.9 |
| j_li_par | 180.1 | 179.6 | - | 133.8 | 133.3 | - | 1867.4 | 2190.1 | 17.8 | 20.9 |
| j_to_arrow_100k | 259.4 | 258.8 | - | 179.8 | 179.1 | - | 38.5 | 56.5 | 0.0 | 0.0 |
| j_to_arrow_1M | 302.4 | 285.5 | - | 197.5 | 200.7 | - | 650.6 | 320.9 | 12.4 | 6.1 |
| j_to_columns_100k | 277.1 | 280.3 | - | 197.6 | 188.6 | - | 0.8 | -2560.0 | 0.0 | -12.1 |
| j_to_columns_1M | 320.0 | 292.2 | - | 240.4 | 212.5 | - | 2237.2 | 1119.6 | 42.9 | 21.4 |
| j_to_dataframe_100k | 349.3 | 289.1 | - | 268.5 | 208.2 | - | 3740.5 | 887.2 | 17.8 | 4.2 |
| j_to_dataframe_1M | 372.9 | 320.5 | - | 292.1 | 239.6 | - | 6.6 | 1289.4 | 0.0 | 24.6 |
| n_create_batched | 110.3 | 110.4 | - | 44.4 | 44.4 | - | 11243.5 | 11243.5 | 2.1 | 2.1 |
| n_create_tx | 123.9 | 124.0 | - | 57.9 | 57.9 | - | 97730.6 | 97730.6 | 4.7 | 4.7 |
| n_e2_ar | 275.3 | 275.3 | - | 144.1 | 144.1 | - | 672.2 | 664.0 | 6.4 | 6.3 |
| n_e2_cv | 171.8 | 171.5 | - | 100.4 | 100.4 | - | 611.1 | 609.1 | 5.8 | 5.8 |
| n_edge_batched | 119.2 | 119.4 | - | 53.3 | 53.3 | - | 21749.8 | 21729.3 | 4.1 | 4.1 |
| n_g1_cv | 145.4 | 145.4 | - | 70.2 | 70.2 | - | 2086.1 | 2086.1 | 19.9 | 19.9 |
| n_g1_df | 233.4 | 233.4 | - | 129.8 | 129.8 | - | 2550.6 | 2548.1 | 24.3 | 24.3 |
| n_l3d_ar | 285.4 | 285.5 | - | 162.7 | 162.8 | - | 1747.4 | 1752.3 | 16.7 | 16.7 |
| n_l3d_cv | 194.1 | 193.9 | - | 116.9 | 116.9 | - | 1493.0 | 1493.0 | 14.2 | 14.2 |
| n_li_date | 232.9 | 232.8 | - | 129.2 | 129.2 | - | 1814.5 | 1810.8 | 17.3 | 17.3 |
| n_li_par | 140.9 | 140.0 | - | 77.4 | 76.7 | - | 2976.6 | 2905.3 | 28.4 | 27.7 |
| n_li_seq | 124.1 | 123.9 | - | 61.3 | 61.3 | - | 1973.0 | 1973.0 | 18.8 | 18.8 |
| n_to_arrow_100k | 220.5 | 220.6 | - | 120.2 | 120.2 | - | 2037.4 | 2037.4 | 9.7 | 9.7 |
| n_to_arrow_1M | 234.6 | 234.6 | - | 132.7 | 132.7 | - | 151.3 | 154.6 | 2.9 | 2.9 |
| n_to_columns_100k | 233.5 | 233.6 | - | 133.8 | 133.8 | - | 172.0 | 172.0 | 0.0 | 0.0 |
| n_to_columns_1M | 235.1 | 235.1 | - | 133.9 | 133.9 | - | 77.8 | 77.8 | 1.5 | 1.5 |
| n_to_dataframe_100k | 235.9 | 235.9 | - | 132.8 | 132.8 | - | -290.0 | -290.0 | -1.1 | -1.1 |
| n_to_dataframe_1M | 236.6 | 236.6 | - | 129.4 | 129.5 | - | -265.8 | -265.8 | -5.1 | -5.1 |
| n_update_batched | 115.0 | 115.1 | - | 49.1 | 49.1 | - | 24821.8 | 24821.8 | 4.7 | 4.7 |

## Summary

WIN 0, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 14, INVALID 3, CONFOUNDED 3, ERR 0, INFO 14.

NO-REGRESSION: FAIL (j_e2_cv, j_g1_cv, j_l3d_cv, j_li_num, j_li_par, n_create_batched, n_e2_cv, n_edge_batched, n_g1_cv, n_l3d_cv, n_li_date, n_li_par, n_li_seq, n_update_batched) (gating and control figures only; not a speed claim)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (14 item(s); first: j_e2_cv: WEAK 1 clean pairs (< 10); j_g1_cv: WEAK 1 clean pairs (< 10); j_l3d_cv: WEAK 1 clean pairs (< 10); j_li_num: WEAK 1 clean pairs (< 10); j_li_par: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 14
