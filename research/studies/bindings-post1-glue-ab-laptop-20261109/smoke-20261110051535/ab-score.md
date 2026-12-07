# ab.py score: the released 26.11.1 wheels (A, Z) against the post1 candidate (B), the glue-fix figures

Kept runs: 60 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 3 and 4.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | confounded | #319 #335 | 0.234 | 0.216 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_e2_cv | control | control (#318 #330 on g1) | 0.195 | 0.223 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_g1_cv | control | control (#318 #330 on g1) | 0.263 | 0.270 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_g1_df | confounded | #319 #335 | 0.317 | 0.308 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_l3d_ar | confounded | #319 #335 | 0.275 | 0.231 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_l3d_cv | control | control (#318 #330 on g1) | 0.177 | 0.187 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_li_impar | info | #318 #330 | 0.245 | 0.305 | - | - | - | INFO |  |
| j_li_num | control | control | 0.104 | 0.110 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_li_par | gating | #324 #334 | 0.196 | 0.180 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_to_arrow_100k | info | control of #331 | 0.035 | 0.019 | - | - | - | INFO |  |
| j_to_arrow_1M | info | control of #331 | 0.042 | 0.079 | - | - | - | INFO |  |
| j_to_columns_100k | info | control of #331 | 0.006 | 0.012 | - | - | - | INFO |  |
| j_to_columns_1M | info | control of #331 | 0.077 | 0.057 | - | - | - | INFO |  |
| j_to_dataframe_100k | info | control of #331 | 0.008 | 0.006 | - | - | - | INFO |  |
| j_to_dataframe_1M | info | control of #331 | 0.050 | 0.031 | - | - | - | INFO |  |
| n_create_batched | gating | #317 #329 | 0.008 | 0.008 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_create_tx | info | #317 #329 | 0.007 | 0.007 | - | - | - | INFO |  |
| n_e2_ar | confounded | #319 #335 | 0.438 | 0.433 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_e2_cv | control | control (#318 #330 on g1) | 0.081 | 0.078 | - | - | - | WEAK | 0 clean pairs (< 10); WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_edge_batched | gating | #317 #329 | 0.013 | 0.013 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_g1_cv | control | control (#318 #330 on g1) | 0.109 | 0.091 | - | - | - | WEAK | 0 clean pairs (< 10); WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_g1_df | confounded | #319 #335 | 0.102 | 0.101 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_l3d_ar | confounded | #319 #335 | 0.623 | 0.628 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] |
| n_l3d_cv | control | control (#318 #330 on g1) | 0.126 | 0.115 | - | - | - | WEAK | 0 clean pairs (< 10); WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_li_date | gating | #316 #333 | 0.170 | 0.171 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_li_par | gating | #325 | 0.115 | 0.097 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| n_li_seq | control | control | 0.070 | 0.048 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_to_arrow_100k | info | #331 | 0.015 | 0.015 | - | - | - | INFO |  |
| n_to_arrow_1M | info | #331 | 0.048 | 0.049 | - | - | - | INFO |  |
| n_to_columns_100k | info | #331 | 0.012 | 0.013 | - | - | - | INFO |  |
| n_to_columns_1M | info | #331 | 0.051 | 0.050 | - | - | - | INFO |  |
| n_to_dataframe_100k | info | #331 | 0.012 | 0.012 | - | - | - | INFO |  |
| n_to_dataframe_1M | info | #331 | 0.048 | 0.048 | - | - | - | INFO |  |
| n_update_batched | gating | #317 #329 | 0.017 | 0.016 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |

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
| j_e2_ar | 330.1 | 376.0 | - | 241.4 | 287.3 | - | 2191.0 | 3137.5 | 20.9 | 29.9 |
| j_e2_cv | 251.7 | 222.1 | - | 204.7 | 161.1 | - | 2967.6 | -1087.9 | 28.3 | -10.4 |
| j_g1_cv | 202.6 | 208.8 | - | 146.1 | 151.3 | - | 2007.4 | 2514.5 | 19.1 | 24.0 |
| j_g1_df | 289.5 | 294.9 | - | 208.3 | 213.7 | - | 2369.9 | 3734.7 | 22.6 | 35.6 |
| j_l3d_ar | 341.4 | 344.5 | - | 258.6 | 262.6 | - | 392.4 | 668.5 | 3.7 | 6.4 |
| j_l3d_cv | 310.5 | 219.3 | - | 263.5 | 172.4 | - | 2992.5 | 451.8 | 28.5 | 4.3 |
| j_li_impar | 211.5 | 204.7 | - | 165.2 | 158.5 | - | 4118.5 | 3565.6 | 39.3 | 34.0 |
| j_li_num | 168.9 | 163.4 | - | 122.6 | 117.0 | - | 466.9 | 840.5 | 4.5 | 8.0 |
| j_li_par | 173.9 | 172.4 | - | 127.4 | 125.9 | - | 1112.5 | 984.3 | 10.6 | 9.4 |
| j_to_arrow_100k | 271.5 | 259.5 | - | 191.9 | 179.8 | - | 1719.5 | 43.4 | 8.2 | 0.0 |
| j_to_arrow_1M | 324.8 | 292.2 | - | 245.1 | 212.6 | - | 2767.9 | 1450.4 | 52.9 | 27.7 |
| j_to_columns_100k | 327.3 | 268.1 | - | 247.6 | 188.4 | - | 5.7 | 6.6 | 0.0 | 0.0 |
| j_to_columns_1M | 337.4 | 297.4 | - | 205.5 | 217.7 | - | -2208.6 | 1535.4 | -42.1 | 29.4 |
| j_to_dataframe_100k | 314.2 | 302.5 | - | 233.3 | 221.7 | - | 3739.6 | 0.0 | 17.8 | 0.0 |
| j_to_dataframe_1M | 353.3 | 356.2 | - | 272.4 | 275.4 | - | 691.4 | 2562.5 | 13.2 | 48.9 |
| n_create_batched | 110.3 | 110.4 | - | 44.4 | 44.4 | - | 11243.5 | 11243.5 | 2.1 | 2.1 |
| n_create_tx | 123.9 | 124.0 | - | 57.9 | 57.9 | - | 97730.6 | 97730.6 | 4.7 | 4.7 |
| n_e2_ar | 275.2 | 274.9 | - | 143.5 | 143.6 | - | 652.5 | 662.3 | 6.2 | 6.3 |
| n_e2_cv | 171.8 | 171.8 | - | 100.4 | 100.4 | - | 611.1 | 609.1 | 5.8 | 5.8 |
| n_edge_batched | 119.2 | 119.3 | - | 53.3 | 53.3 | - | 21729.3 | 21729.3 | 4.1 | 4.1 |
| n_g1_cv | 145.5 | 145.7 | - | 70.2 | 70.2 | - | 2086.1 | 2086.1 | 19.9 | 19.9 |
| n_g1_df | 232.5 | 232.2 | - | 128.5 | 128.6 | - | 2548.5 | 2551.0 | 24.3 | 24.3 |
| n_l3d_ar | 285.2 | 285.1 | - | 162.1 | 162.4 | - | 1718.7 | 1750.2 | 16.4 | 16.7 |
| n_l3d_cv | 194.0 | 194.4 | - | 116.9 | 116.4 | - | 1493.0 | 1439.7 | 14.2 | 13.7 |
| n_li_date | 232.7 | 232.7 | - | 130.1 | 129.1 | - | 1807.6 | 1809.6 | 17.2 | 17.3 |
| n_li_par | 140.4 | 140.0 | - | 76.7 | 76.7 | - | 2904.5 | 2903.7 | 27.7 | 27.7 |
| n_li_seq | 124.1 | 124.0 | - | 61.3 | 61.3 | - | 1973.0 | 1973.0 | 18.8 | 18.8 |
| n_to_arrow_100k | 220.5 | 220.5 | - | 120.2 | 120.2 | - | 2037.4 | 2037.4 | 9.7 | 9.7 |
| n_to_arrow_1M | 234.6 | 234.6 | - | 132.7 | 132.7 | - | 151.3 | 153.0 | 2.9 | 2.9 |
| n_to_columns_100k | 233.5 | 233.6 | - | 133.8 | 133.8 | - | 172.0 | 172.0 | 0.0 | 0.0 |
| n_to_columns_1M | 235.0 | 235.1 | - | 133.9 | 133.9 | - | 77.8 | 77.8 | 1.5 | 1.5 |
| n_to_dataframe_100k | 235.8 | 235.9 | - | 132.8 | 132.8 | - | -290.0 | -290.0 | -1.1 | -1.1 |
| n_to_dataframe_1M | 236.4 | 236.6 | - | 129.4 | 129.5 | - | -265.8 | -265.8 | -5.1 | -5.1 |
| n_update_batched | 115.0 | 115.1 | - | 49.1 | 49.1 | - | 24821.8 | 24821.8 | 4.7 | 4.7 |

## Summary

WIN 0, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 17, INVALID 0, CONFOUNDED 3, ERR 0, INFO 14.

NO-REGRESSION: FAIL (j_e2_cv, j_g1_cv, j_l3d_cv, j_li_num, j_li_par, n_create_batched, n_e2_cv, n_edge_batched, n_g1_cv, n_l3d_cv, n_li_date, n_li_par, n_li_seq, n_update_batched) (gating and control figures only; not a speed claim)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (14 item(s); first: j_e2_cv: WEAK 0 clean pairs (< 10); j_g1_cv: WEAK 0 clean pairs (< 10); j_l3d_cv: WEAK 0 clean pairs (< 10); j_li_num: WEAK 0 clean pairs (< 10); j_li_par: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 14
