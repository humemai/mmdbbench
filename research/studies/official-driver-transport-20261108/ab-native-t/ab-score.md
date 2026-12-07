# ab.py score: prototype driver with transport http.client (T) against lean http.client (L), released driver 0.4.0 (X) and its copy Z (A/A); unit ab-native-t

Ratio B / A, > 1 = B slower. Pair L -> T is T/L (gating), X -> Z is Z/X (control), L -> X is X/L (reference, the old study's gating pair), T -> X is X/T (improvement: > 1 = the released driver is slower than the prototype). Round 0 dropped by ab.py (--noise). Rule: README.md. Gating threshold 1.30 on ['sql.read1', 'cy.read1', 'sql.read100', 'sql.update1', 'sql.tx1'], A/A band [0.97, 1.03], >= 10 clean pairs.

RUNS: 52 client runs, 13 rounds. INVALID: none. WEAK: none.

VERDICT (T vs L): FAST ENOUGH: every gating CI upper end < 1.30 against lean

TRANSPORT per arm (from the clients' own live-object check): {"L": {"runs": 13, "transport_used": ["lean"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}, "T": {"runs": 13, "transport_used": ["http.client"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": 1}, "X": {"runs": 13, "transport_used": ["httpx"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}, "Z": {"runs": 13, "transport_used": ["httpx"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}}

ANSWERS T against X by digest: 7 ops digested by both, 7 equal (cy.read1, cy.read100, ndjson.read5000, sql.noop, sql.read1, sql.read100, sql.read5000)

| pair | role | metric | op | clean pairs | median B/A | 95% CI |
|---|---|---|---|---|---|---|
| L -> T | gating | cpu_us | cy.bulk | 12 | 1.315 | [1.308, 1.327] |
| L -> T | gating | cpu_us | cy.read1 | 12 | 0.904 | [0.890, 0.908] |
| L -> T | gating | cpu_us | cy.read100 | 12 | 0.947 | [0.940, 0.973] |
| L -> T | gating | cpu_us | ndjson.read5000 | 12 | 2.443 | [2.422, 2.456] |
| L -> T | gating | cpu_us | ping | 12 | 3.856 | [3.845, 3.928] |
| L -> T | gating | cpu_us | sql.bulk | 12 | 1.033 | [1.025, 1.039] |
| L -> T | gating | cpu_us | sql.ins200 | 12 | 0.956 | [0.928, 0.967] |
| L -> T | gating | cpu_us | sql.noop | 12 | 0.899 | [0.872, 0.911] |
| L -> T | gating | cpu_us | sql.read1 | 12 | 0.896 | [0.839, 0.908] |
| L -> T | gating | cpu_us | sql.read100 | 12 | 0.973 | [0.941, 0.977] |
| L -> T | gating | cpu_us | sql.read5000 | 12 | 1.047 | [1.037, 1.064] |
| L -> T | gating | cpu_us | sql.tx1 | 12 | 1.232 | [1.212, 1.254] |
| L -> T | gating | cpu_us | sql.update1 | 12 | 0.897 | [0.889, 0.907] |
| L -> T | gating | cpu_us | vec.sql | 12 | 0.915 | [0.900, 0.926] |
| L -> T | gating | p50_us | cy.bulk | 12 | 1.084 | [1.061, 1.119] |
| L -> T | gating | p50_us | cy.read1 | 12 | 0.949 | [0.929, 0.960] |
| L -> T | gating | p50_us | cy.read100 | 12 | 0.975 | [0.959, 0.982] |
| L -> T | gating | p50_us | ndjson.read5000 | 12 | 1.000 | [0.979, 1.028] |
| L -> T | gating | p50_us | ping | 12 | 2.805 | [2.793, 2.862] |
| L -> T | gating | p50_us | sql.bulk | 12 | 0.997 | [0.829, 1.261] |
| L -> T | gating | p50_us | sql.ins200 | 12 | 0.982 | [0.959, 1.000] |
| L -> T | gating | p50_us | sql.noop | 12 | 0.939 | [0.917, 0.960] |
| L -> T | gating | p50_us | sql.read1 | 12 | 0.937 | [0.923, 0.947] |
| L -> T | gating | p50_us | sql.read100 | 12 | 0.982 | [0.965, 0.996] |
| L -> T | gating | p50_us | sql.read5000 | 12 | 0.979 | [0.957, 1.007] |
| L -> T | gating | p50_us | sql.tx1 | 12 | 1.127 | [1.108, 1.145] |
| L -> T | gating | p50_us | sql.update1 | 12 | 0.955 | [0.948, 0.961] |
| L -> T | gating | p50_us | vec.sql | 12 | 0.987 | [0.960, 0.992] |
| L -> T | gating | p95_us | cy.bulk | 12 | 1.134 | [1.081, 1.191] |
| L -> T | gating | p95_us | cy.read1 | 12 | 0.932 | [0.871, 0.953] |
| L -> T | gating | p95_us | cy.read100 | 12 | 0.961 | [0.945, 0.985] |
| L -> T | gating | p95_us | ndjson.read5000 | 12 | 1.083 | [1.040, 1.104] |
| L -> T | gating | p95_us | ping | 12 | 3.516 | [3.189, 3.749] |
| L -> T | gating | p95_us | sql.bulk | 12 | 0.993 | [0.926, 1.087] |
| L -> T | gating | p95_us | sql.ins200 | 12 | 0.956 | [0.916, 0.994] |
| L -> T | gating | p95_us | sql.noop | 12 | 0.831 | [0.740, 1.030] |
| L -> T | gating | p95_us | sql.read1 | 12 | 0.902 | [0.862, 0.934] |
| L -> T | gating | p95_us | sql.read100 | 12 | 0.992 | [0.974, 1.015] |
| L -> T | gating | p95_us | sql.read5000 | 12 | 1.028 | [0.984, 1.064] |
| L -> T | gating | p95_us | sql.tx1 | 12 | 1.116 | [1.066, 1.146] |
| L -> T | gating | p95_us | sql.update1 | 12 | 0.976 | [0.954, 0.983] |
| L -> T | gating | p95_us | vec.sql | 12 | 0.981 | [0.952, 0.994] |
| L -> T | gating | p99_us | cy.bulk | 12 | 1.134 | [1.081, 1.191] |
| L -> T | gating | p99_us | cy.read1 | 12 | 0.934 | [0.864, 0.990] |
| L -> T | gating | p99_us | cy.read100 | 12 | 0.950 | [0.898, 1.033] |
| L -> T | gating | p99_us | ndjson.read5000 | 12 | 1.036 | [0.952, 1.147] |
| L -> T | gating | p99_us | ping | 12 | 4.234 | [3.673, 4.840] |
| L -> T | gating | p99_us | sql.bulk | 12 | 0.993 | [0.926, 1.087] |
| L -> T | gating | p99_us | sql.ins200 | 12 | 1.090 | [0.736, 1.157] |
| L -> T | gating | p99_us | sql.noop | 12 | 0.886 | [0.770, 1.005] |
| L -> T | gating | p99_us | sql.read1 | 12 | 0.948 | [0.897, 0.972] |
| L -> T | gating | p99_us | sql.read100 | 12 | 0.978 | [0.933, 1.080] |
| L -> T | gating | p99_us | sql.read5000 | 12 | 0.978 | [0.959, 1.038] |
| L -> T | gating | p99_us | sql.tx1 | 12 | 1.120 | [1.098, 1.306] |
| L -> T | gating | p99_us | sql.update1 | 12 | 1.004 | [0.954, 1.021] |
| L -> T | gating | p99_us | vec.sql | 12 | 0.948 | [0.929, 1.027] |
| L -> X | reference-0.4.0 | cpu_us | cy.bulk | 11 | 1.321 | [1.316, 1.330] |
| L -> X | reference-0.4.0 | cpu_us | cy.read1 | 11 | 3.067 | [3.025, 3.073] |
| L -> X | reference-0.4.0 | cpu_us | cy.read100 | 11 | 2.407 | [2.391, 2.468] |
| L -> X | reference-0.4.0 | cpu_us | ndjson.read5000 | 11 | 2.450 | [2.430, 2.454] |
| L -> X | reference-0.4.0 | cpu_us | ping | 11 | 3.882 | [3.849, 3.925] |
| L -> X | reference-0.4.0 | cpu_us | sql.bulk | 11 | 1.175 | [1.168, 1.197] |
| L -> X | reference-0.4.0 | cpu_us | sql.ins200 | 11 | 1.822 | [1.786, 1.898] |
| L -> X | reference-0.4.0 | cpu_us | sql.noop | 11 | 3.020 | [2.904, 3.111] |
| L -> X | reference-0.4.0 | cpu_us | sql.read1 | 11 | 2.928 | [2.845, 3.054] |
| L -> X | reference-0.4.0 | cpu_us | sql.read100 | 11 | 2.346 | [2.294, 2.395] |
| L -> X | reference-0.4.0 | cpu_us | sql.read5000 | 11 | 1.249 | [1.233, 1.260] |
| L -> X | reference-0.4.0 | cpu_us | sql.tx1 | 11 | 3.753 | [3.631, 3.780] |
| L -> X | reference-0.4.0 | cpu_us | sql.update1 | 11 | 2.642 | [2.613, 2.709] |
| L -> X | reference-0.4.0 | cpu_us | vec.sql | 11 | 2.144 | [2.118, 2.214] |
| L -> X | reference-0.4.0 | p50_us | cy.bulk | 11 | 1.091 | [1.056, 1.161] |
| L -> X | reference-0.4.0 | p50_us | cy.read1 | 11 | 2.117 | [2.083, 2.149] |
| L -> X | reference-0.4.0 | p50_us | cy.read100 | 11 | 1.459 | [1.434, 1.469] |
| L -> X | reference-0.4.0 | p50_us | ndjson.read5000 | 11 | 1.011 | [0.989, 1.041] |
| L -> X | reference-0.4.0 | p50_us | ping | 11 | 2.798 | [2.756, 2.849] |
| L -> X | reference-0.4.0 | p50_us | sql.bulk | 11 | 1.132 | [0.871, 1.298] |
| L -> X | reference-0.4.0 | p50_us | sql.ins200 | 11 | 1.158 | [1.140, 1.198] |
| L -> X | reference-0.4.0 | p50_us | sql.noop | 11 | 2.159 | [2.131, 2.188] |
| L -> X | reference-0.4.0 | p50_us | sql.read1 | 11 | 1.983 | [1.944, 2.008] |
| L -> X | reference-0.4.0 | p50_us | sql.read100 | 11 | 1.433 | [1.404, 1.451] |
| L -> X | reference-0.4.0 | p50_us | sql.read5000 | 11 | 1.017 | [0.977, 1.030] |
| L -> X | reference-0.4.0 | p50_us | sql.tx1 | 11 | 2.283 | [2.255, 2.301] |
| L -> X | reference-0.4.0 | p50_us | sql.update1 | 11 | 1.602 | [1.541, 1.621] |
| L -> X | reference-0.4.0 | p50_us | vec.sql | 11 | 1.268 | [1.263, 1.278] |
| L -> X | reference-0.4.0 | p95_us | cy.bulk | 11 | 1.121 | [0.892, 1.186] |
| L -> X | reference-0.4.0 | p95_us | cy.read1 | 11 | 2.063 | [2.004, 2.208] |
| L -> X | reference-0.4.0 | p95_us | cy.read100 | 11 | 1.393 | [1.346, 1.416] |
| L -> X | reference-0.4.0 | p95_us | ndjson.read5000 | 11 | 1.091 | [1.069, 1.108] |
| L -> X | reference-0.4.0 | p95_us | ping | 11 | 3.462 | [3.254, 3.779] |
| L -> X | reference-0.4.0 | p95_us | sql.bulk | 11 | 0.976 | [0.869, 1.054] |
| L -> X | reference-0.4.0 | p95_us | sql.ins200 | 11 | 1.216 | [1.112, 1.280] |
| L -> X | reference-0.4.0 | p95_us | sql.noop | 11 | 2.134 | [1.865, 2.329] |
| L -> X | reference-0.4.0 | p95_us | sql.read1 | 11 | 1.753 | [1.711, 1.820] |
| L -> X | reference-0.4.0 | p95_us | sql.read100 | 11 | 1.291 | [1.268, 1.378] |
| L -> X | reference-0.4.0 | p95_us | sql.read5000 | 11 | 1.066 | [1.015, 1.102] |
| L -> X | reference-0.4.0 | p95_us | sql.tx1 | 11 | 2.290 | [2.198, 2.371] |
| L -> X | reference-0.4.0 | p95_us | sql.update1 | 11 | 1.645 | [1.627, 1.683] |
| L -> X | reference-0.4.0 | p95_us | vec.sql | 11 | 1.238 | [1.218, 1.289] |
| L -> X | reference-0.4.0 | p99_us | cy.bulk | 11 | 1.121 | [0.892, 1.186] |
| L -> X | reference-0.4.0 | p99_us | cy.read1 | 11 | 2.409 | [2.325, 2.655] |
| L -> X | reference-0.4.0 | p99_us | cy.read100 | 11 | 1.719 | [1.462, 1.922] |
| L -> X | reference-0.4.0 | p99_us | ndjson.read5000 | 11 | 0.997 | [0.979, 1.148] |
| L -> X | reference-0.4.0 | p99_us | ping | 11 | 4.153 | [3.745, 4.859] |
| L -> X | reference-0.4.0 | p99_us | sql.bulk | 11 | 0.976 | [0.869, 1.054] |
| L -> X | reference-0.4.0 | p99_us | sql.ins200 | 11 | 1.100 | [1.013, 2.719] |
| L -> X | reference-0.4.0 | p99_us | sql.noop | 11 | 2.590 | [2.248, 2.869] |
| L -> X | reference-0.4.0 | p99_us | sql.read1 | 11 | 2.016 | [1.967, 2.103] |
| L -> X | reference-0.4.0 | p99_us | sql.read100 | 11 | 1.516 | [1.461, 1.701] |
| L -> X | reference-0.4.0 | p99_us | sql.read5000 | 11 | 1.009 | [0.994, 1.041] |
| L -> X | reference-0.4.0 | p99_us | sql.tx1 | 11 | 2.223 | [2.039, 2.352] |
| L -> X | reference-0.4.0 | p99_us | sql.update1 | 11 | 2.033 | [2.000, 2.055] |
| L -> X | reference-0.4.0 | p99_us | vec.sql | 11 | 1.390 | [1.346, 1.490] |
| T -> X | improvement | cpu_us | cy.bulk | 11 | 1.008 | [1.002, 1.011] |
| T -> X | improvement | cpu_us | cy.read1 | 11 | 3.392 | [3.363, 3.409] |
| T -> X | improvement | cpu_us | cy.read100 | 11 | 2.531 | [2.485, 2.577] |
| T -> X | improvement | cpu_us | ndjson.read5000 | 11 | 1.003 | [0.991, 1.007] |
| T -> X | improvement | cpu_us | ping | 11 | 1.000 | [0.993, 1.007] |
| T -> X | improvement | cpu_us | sql.bulk | 11 | 1.148 | [1.135, 1.155] |
| T -> X | improvement | cpu_us | sql.ins200 | 11 | 1.920 | [1.848, 1.965] |
| T -> X | improvement | cpu_us | sql.noop | 11 | 3.366 | [3.349, 3.413] |
| T -> X | improvement | cpu_us | sql.read1 | 11 | 3.371 | [3.264, 3.415] |
| T -> X | improvement | cpu_us | sql.read100 | 11 | 2.406 | [2.377, 2.525] |
| T -> X | improvement | cpu_us | sql.read5000 | 11 | 1.180 | [1.177, 1.208] |
| T -> X | improvement | cpu_us | sql.tx1 | 11 | 3.022 | [2.972, 3.051] |
| T -> X | improvement | cpu_us | sql.update1 | 11 | 2.953 | [2.918, 3.054] |
| T -> X | improvement | cpu_us | vec.sql | 11 | 2.368 | [2.326, 2.418] |
| T -> X | improvement | p50_us | cy.bulk | 11 | 1.002 | [0.945, 1.062] |
| T -> X | improvement | p50_us | cy.read1 | 11 | 2.244 | [2.230, 2.264] |
| T -> X | improvement | p50_us | cy.read100 | 11 | 1.503 | [1.458, 1.519] |
| T -> X | improvement | p50_us | ndjson.read5000 | 11 | 1.021 | [0.993, 1.040] |
| T -> X | improvement | p50_us | ping | 11 | 0.998 | [0.981, 1.000] |
| T -> X | improvement | p50_us | sql.bulk | 11 | 1.097 | [0.882, 1.292] |
| T -> X | improvement | p50_us | sql.ins200 | 11 | 1.193 | [1.158, 1.208] |
| T -> X | improvement | p50_us | sql.noop | 11 | 2.319 | [2.266, 2.337] |
| T -> X | improvement | p50_us | sql.read1 | 11 | 2.105 | [2.074, 2.149] |
| T -> X | improvement | p50_us | sql.read100 | 11 | 1.450 | [1.423, 1.492] |
| T -> X | improvement | p50_us | sql.read5000 | 11 | 1.013 | [1.002, 1.070] |
| T -> X | improvement | p50_us | sql.tx1 | 11 | 2.029 | [1.998, 2.052] |
| T -> X | improvement | p50_us | sql.update1 | 11 | 1.673 | [1.612, 1.710] |
| T -> X | improvement | p50_us | vec.sql | 11 | 1.298 | [1.279, 1.317] |
| T -> X | improvement | p95_us | cy.bulk | 11 | 0.997 | [0.937, 1.016] |
| T -> X | improvement | p95_us | cy.read1 | 11 | 2.321 | [2.200, 2.373] |
| T -> X | improvement | p95_us | cy.read100 | 11 | 1.411 | [1.386, 1.471] |
| T -> X | improvement | p95_us | ndjson.read5000 | 11 | 1.006 | [0.982, 1.050] |
| T -> X | improvement | p95_us | ping | 11 | 1.036 | [0.961, 1.065] |
| T -> X | improvement | p95_us | sql.bulk | 11 | 0.946 | [0.844, 1.134] |
| T -> X | improvement | p95_us | sql.ins200 | 11 | 1.229 | [1.196, 1.293] |
| T -> X | improvement | p95_us | sql.noop | 11 | 2.631 | [2.207, 2.776] |
| T -> X | improvement | p95_us | sql.read1 | 11 | 1.936 | [1.887, 2.004] |
| T -> X | improvement | p95_us | sql.read100 | 11 | 1.309 | [1.294, 1.443] |
| T -> X | improvement | p95_us | sql.read5000 | 11 | 1.050 | [1.000, 1.079] |
| T -> X | improvement | p95_us | sql.tx1 | 11 | 2.071 | [1.976, 2.140] |
| T -> X | improvement | p95_us | sql.update1 | 11 | 1.717 | [1.647, 1.739] |
| T -> X | improvement | p95_us | vec.sql | 11 | 1.283 | [1.231, 1.302] |
| T -> X | improvement | p99_us | cy.bulk | 11 | 0.997 | [0.937, 1.016] |
| T -> X | improvement | p99_us | cy.read1 | 11 | 2.721 | [2.566, 2.813] |
| T -> X | improvement | p99_us | cy.read100 | 11 | 1.767 | [1.444, 2.078] |
| T -> X | improvement | p99_us | ndjson.read5000 | 11 | 1.010 | [0.970, 1.034] |
| T -> X | improvement | p99_us | ping | 11 | 1.002 | [0.945, 1.065] |
| T -> X | improvement | p99_us | sql.bulk | 11 | 0.946 | [0.844, 1.134] |
| T -> X | improvement | p99_us | sql.ins200 | 11 | 1.112 | [0.999, 1.412] |
| T -> X | improvement | p99_us | sql.noop | 11 | 2.900 | [2.865, 3.425] |
| T -> X | improvement | p99_us | sql.read1 | 11 | 2.193 | [2.080, 2.357] |
| T -> X | improvement | p99_us | sql.read100 | 11 | 1.571 | [1.523, 1.651] |
| T -> X | improvement | p99_us | sql.read5000 | 11 | 1.042 | [0.984, 1.057] |
| T -> X | improvement | p99_us | sql.tx1 | 11 | 1.882 | [1.667, 2.104] |
| T -> X | improvement | p99_us | sql.update1 | 11 | 2.042 | [1.953, 2.108] |
| T -> X | improvement | p99_us | vec.sql | 11 | 1.451 | [1.374, 1.550] |
| X -> Z | control | p50_us | cy.bulk | 11 | 0.998 | [0.956, 1.020] |
| X -> Z | control | p50_us | cy.read1 | 11 | 1.000 | [0.995, 1.007] |
| X -> Z | control | p50_us | cy.read100 | 11 | 0.994 | [0.968, 1.009] |
| X -> Z | control | p50_us | ndjson.read5000 | 11 | 0.989 | [0.973, 1.020] |
| X -> Z | control | p50_us | ping | 11 | 0.999 | [0.988, 1.024] |
| X -> Z | control | p50_us | sql.bulk | 11 | 1.046 | [0.869, 1.147] |
| X -> Z | control | p50_us | sql.ins200 | 11 | 1.007 | [0.953, 1.028] |
| X -> Z | control | p50_us | sql.noop | 11 | 1.000 | [0.991, 1.009] |
| X -> Z | control | p50_us | sql.read1 | 11 | 0.998 | [0.991, 1.008] |
| X -> Z | control | p50_us | sql.read100 | 11 | 0.991 | [0.980, 1.006] |
| X -> Z | control | p50_us | sql.read5000 | 11 | 0.997 | [0.985, 1.008] |
| X -> Z | control | p50_us | sql.tx1 | 11 | 1.000 | [0.988, 1.000] |
| X -> Z | control | p50_us | sql.update1 | 11 | 1.013 | [0.998, 1.053] |
| X -> Z | control | p50_us | vec.sql | 11 | 0.992 | [0.989, 0.996] |

Gating figures at a glance, p50 (generated from the table above): op | T/L (gating) | X/L (reference) | X/T (improvement) | Z/X (control)
- sql.read1 | 0.937 [0.923, 0.947] | 1.983 [1.944, 2.008] | 2.105 [2.074, 2.149] | 0.998 [0.991, 1.008]
- cy.read1 | 0.949 [0.929, 0.960] | 2.117 [2.083, 2.149] | 2.244 [2.230, 2.264] | 1.000 [0.995, 1.007]
- sql.read100 | 0.982 [0.965, 0.996] | 1.433 [1.404, 1.451] | 1.450 [1.423, 1.492] | 0.991 [0.980, 1.006]
- sql.update1 | 0.955 [0.948, 0.961] | 1.602 [1.541, 1.621] | 1.673 [1.612, 1.710] | 1.013 [0.998, 1.053]
- sql.tx1 | 1.127 [1.108, 1.145] | 2.283 [2.255, 2.301] | 2.029 [1.998, 2.052] | 1.000 [0.988, 1.000]

Ops that failed (arm, op): none

Ops not offered by the arm's client (NA): none

Peak RSS of the timed phase (median over runs after round 0, MiB, VmHWM reset at the start; info figure, DECISIONS #240 point 11): {"L": 55.2, "T": 76.8, "X": 91.1, "Z": 91.1}
