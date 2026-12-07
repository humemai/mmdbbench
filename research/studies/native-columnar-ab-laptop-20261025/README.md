<!-- REMOVE WHEN: the study is finished and its ratios are posted on the columnar PR (humemai/arcadedb-embedded-python, branch native-columnar-strings). PREPARED 2026-10-25, NOT STARTED: no queue line has been added. -->
# Columnar bulk insert on the native wheel: dev1 against the prototype, ab.py on the laptop night queue (prepared 2026-10-25)

Question: how much faster is the 1M-document bulk insert of the native wheel when strings, nulls and float vectors cross by address (`arcadedb_n_insert_colp`, no JSON text, no parser) than with the published `26.10.2.dev1` wheel (JSON text through `arcadedb_n_insert_rows`)? The untimed study `../native-json-transport-20261025` measured JSON as 43-76% of the bulk-insert wall and its README holds the untimed prototype arms (Step 3); this is the ab.py check of the same two wheels.

## Rule (written 2026-10-25, before any timed run)
- Gating figures (both on the indexed 1M shape, the realistic one): `rows_mixed_i1_load_s` (`insert_many` of dict rows) and `frame_mixed_i1_load_s` (`insert_dataframe` of a pandas frame). Ratio B/A, < 1 means the prototype is faster.
- Reportable only if DONE rc=0, no `COLLISION:`, and `ab-score.md` ends "ok" (every gating figure has >= 10 clean pairs and a 95% CI width <= 0.10). Weak at the cap means rerun on mini or on a later night; never report it. Quote the interval, never a single percentage.
- The prototype goes into the next native preview only if the upper end of the 95% CI of BOTH gating ratios is below 0.80 (at least 20% faster) and the native parity run (the PR's test files) is green. Anything else: keep the PR as a record, do not ship.
- No figure here is a public speed claim until it is on the benchmark page's protocol (`bindings/python/docs/benchmarks/protocol.md`).

## Arms (hashes in `SHA256SUMS` and `env.sh`, checked at every start by `run_ab.sh` and `prep.sh`)
| arm | what |
|---|---|
| A | published `arcadedb-embedded-native==26.10.2.dev1` (`~/build-scratch/native-inline-ab/wheels/dev1/`, sha256 `b9a48695...`) |
| B | the prototype wheel `26.10.2.dev1+colstr` (`~/build-scratch/native-columnar-ab/wheels/colstr/`, built by `bindings/python/native-wheel/build_wheel.py` from the PR branch: library from `native-spike` at 8a7d4b9f6b, `-march=compatibility`, engine 26.10.2, the same GraalVM CE 25.4.4.1.1 and flags as the dev1 build) |

Both are unzipped by `prep.sh` into `~/build-scratch/native-columnar-ab/x/{A,B}` (both carry the version 26.10.2.dev1 and uv caches installs by name and version). Everything else is equal: `ARCADEDB_BACKEND=native`, isolate `-Xmx8g`, cores 6,7, nice 0, one fresh process per run, `uv run --offline` with numpy 2.5.4, pandas 3.1.0, pyarrow 26.0.0 (all in the uv cache).

## Workload
`bulk_load.py`: 1,000,000 documents of type `D` (`id`, `grp` INTEGER, `val` DOUBLE, `cat`, `txt` STRING, `vec` ARRAY_OF_FLOATS 32 x float32, seed 7), `CREATE INDEX ON D (id) UNIQUE` before the load. `rows`: the dict rows built in 100,000-row slices (`.tolist()`, `dict(zip(...))`: part of the timed cost, as in the untimed study) and handed to `insert_many`. `frame`: `insert_dataframe` of a pandas frame built before the clock. The count and a stored record (cat, txt, vec of id 7) are checked: `CHECK ok bulk` or the run is not valid.

## Protocol
Same as `../native-inline-ab-laptop-20261023`: ABBA per workload (even rounds A,B, odd rounds B,A), round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, cores 6,7, one round = rows A+B, frame A+B under `night_take` / `night_release`, `night_gate` before each process. Rounds 0..12, then +2 rounds until the stop rule above holds, cap round 30 (`MAXR`). Deadline-aware and resumable. Start: add the queue line `native-columnar-ab-laptop-20261025 OUT=ab` to the night queue (not added), after `prep.sh` printed "trees ok".

## Score
`ab/ab-score.md`, `ab/ab.txt`, `ab/weak.txt`, as in the inline study.

## Prepared, not run
`bash -n` on the scripts, `py_compile` on `score.py` and `bulk_load.py`, `prep.sh` (tree hashes), and one untimed `bulk_load.py` smoke run per arm at N=20000 on cores 14,15 (log in `smoke/`, no figure used). No timed round has run.

## Result (2026-10-25 21:49 KST, scored by `score.py ab`, numbers copied from `ab/ab-score.md`)
    | frame_mixed_i1_load_s | yes | 11 | 0.398 | [0.395, 0.399] | B better by 60 to 61 percent |
    | rows_mixed_i1_load_s | yes | 12 | 0.437 | [0.434, 0.440] | B better by 56 to 57 percent |

- Reportable: DONE rc=0 (21:48:43), no COLLISION, `ab-score.md` ends "ok" (11 and 12 clean pairs, CI widths <= 0.01).
- Speed criterion MET: upper CI ends 0.399 and 0.440, both below 0.80. The prototype is 56 to 61 percent faster on the indexed 1M load for both entry points.
- Ship criterion still OPEN: the native parity run on the PR's test files must be green. Native now ships from ArcadeData/arcadedb-python, so the parity run is on the port there, not on humemai#514 (a draft on native-preview, kept as the record).
- Not a public speed claim (protocol.md).
- Ship check (2026-10-25 22:04 KST): the parity condition is met on the arcadedb-python port ArcadeData/arcadedb-python#72 (6fd16246, stacked on #71): parity_wheel.py on its 17 insert-path files 452 passed / 0 failed (22 NOTYET, 24 NA-JVM, same as before). Java byte-identical to #514, every Python hunk taken (bridge.md has no counterpart). One stated deviation: only float32 vectors go columnar (the base's rule since 0e266d7); the A/B's vector column was float32, so the measured path is unchanged. Speed not re-measured on the port.
