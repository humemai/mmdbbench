# Preflight facts (read-only on the mini, 2026-11-13 about 13:05 KST)

Only `ls`, `cat`, `grep`, `head`, `tail`, `wc`, `sha256sum`, `git -C ... rev-parse|log` and `scp` from the mini were used. Nothing was written, killed or started there. Local copies of the stage bytes were used for `check` and `gen`; their sha256 equals the mini's (the script asserts it).

## Stage directory and sources

`~/stages-2611c/` holds `qC01.sh` to `qC80.sh`, `post2/`, `POST2.hold`, `launch.sh`, `seq_relaunch49.sh`. All nine sources have mtime 2026-10-26 04:47:04Z.

| Stage | Pass | sha256 (full in the script) | `BACKENDS` line | `run_cell` lines used | `git pull` | `W=` | `REPS=` | `REPSTATE=` |
|---|---|---|---|---|---|---|---|---|
| `qC01` | 1 | `56498c04...` | 245 | 365 (oltp, cap 3600), 366 (oltp strict, cap 3600) | 41 | 201 | 23 | 270 |
| `qC07` | 1 | `b040413a...` | 246 | 366 (sf1full olap, cap 7200) | 41 | 202 | 23 | 271 |
| `qC03` | 1 | `7571bb1a...` | 245 | 365 (sqlite/postgres oltp, cap 1800), 367 (olap, cap 7326) | 41 | 201 | 23 | 270 |
| `qC09`, `qC15`, `qC11` | 2 | `a0ddeec6...`, `71fcb62d...`, `4d187fc1...` | same text as pass 1 | same | | | | |
| `qC17`, `qC23`, `qC19` | 3 | `1601cc6f...`, `ca7cfad1...`, `7bdaaae0...` | same text as pass 1 | same | | | | |

Passes 2 and 3 differ from pass 1 only in header, `ID`, `PASS=`, the predecessor wait and the START line (diffed). The labels are built in loops (`"l2/sf1/$BE/oltp"` over `for BE in $BACKENDS`), so the script resolves each label per backend and asserts exactly one line and the cap: `l2/sf1/pgage_graph/oltp` 3600, `... oltp strict` 3600, `l2/sf1full/pgage_graph/olap` 7200, `l1tpc/tpch1/sqlite/oltp` 1800, `l1tpc/tpch1/postgres/olap` 7326. These equal the caps in PLAN section 1 (the tier caps, unchanged). `qC01`, `qC07` and `qC03` carry `export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc` and `export BENCH_INSTRUMENT=2026-11`; none of the nine exports `BENCH_CPU_DMA_LATENCY_US` (only `qC14` and `qC24` on do), and the kept rows show `cpu_dma_latency_us` 10, so the launching environment set it (STATUS line 72447, "New pass: BENCH_CPU_DMA_LATENCY_US=10"). The derived stages export it.

Repo path used by the stages: `REPO=$HOME/repos/humemai/arcadedb-embedded-python`. The pinned wheel `arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl` (sha256 `d42bf5c4...2225`) is the only file in that checkout's `bindings/python/dist/`.

## The comparators' harness commit

`git -C ~/repos/humemai/arcadedb-embedded-python rev-parse HEAD` is `4272386cfa1d2f2282da74eb82fcce6d242885fa` (branch `main`, committed 2026-11-06T18:31:58+09:00, no tracked changes; `ORIG_HEAD` 2026-11-06 21:42Z, the last pull). Other worktrees: `fourarm-catchup-wt` `defe8f18ac`, `fourarm-wt` `eb7c767d97`, `post2-wt` `00f9e7d723`. That is the guard's base, as asked.

Caveat for the decision: the three PG+AGE rows were produced at main of 2026-10-26 04:47Z (qC01 start; the TEMP GATE merge `71f2c99583` is 04:45Z) and 2026-10-30 (qC07), because every comparator stage pulls main. Between that main and `4272386cfa`, `git diff` of `l2_graph.py`, `graph_common.py`, `bench_common.py`, `l1_tpc.py` and `build_images.sh` is empty; `runner.py` differs by the #555 io fix (`io_stat_dedup` stamp, the stacked block device counted once, 24 lines). So the rerun rows carry that stamp and the kept rows do not. No timed phase changes.

## Rep-state and rows

`~/rep-state-2026-11-e85469273.tsv` (520 lines, last write 2026-11-07 01:42): `l2/sf1/pgage_graph/oltp 1 fail` (line 7), `l2/sf1/pgage_graph/oltp strict 1 fail` (line 8), `l2/sf1full/pgage_graph/olap 1 fail` (line 151). No rep 2 or 3 line exists for them (gated by rep 1). Control labels: `l1tpc/tpch1/postgres/olap` ok at reps 1, 2, 3 (lines 86, 234, 433); `l1tpc/tpch1/sqlite/oltp` ok at reps 1, 2, 3 (lines 96, 244, 443). Absent on the mini: `~/rep-state-2026-11-e85469273-comprerun.tsv`, `~/COMPRERUN.go`, `~/comprerun-wt`, `post2/comp/`, any `qRC*`.

Kept rows (`results/runs_page_e85469273_2611.jsonl`, 603 lines, 3 PG+AGE rows): `l2_pgage_graph_oltp_sf1_r1` rc -1 `timeout_after_3600s` (2026-10-26T07:40Z), `..._r1_dstrict` the same (08:45Z), `l2_pgage_graph_olap_sf1full_r1` rc -1 `timeout_after_7200s` (2026-10-30T00:23Z). Row fields: `cpu_dma_latency_us` 10, `cpuset` 0-11, host mini. Image digests differ across the three: `dbbench:pg-age` `sha256:01ca0dee...` (10-26) and `sha256:e98a3e3e...` (10-30), so the image was rebuilt during the pass. Control rows: `l1tpc_postgres_olap_tpch1_r1` and `l1tpc_sqlite_oltp_tpch1_r1`, rc 0, no error.

## Queue and hold

`post2/ORDER.txt` 52 lines, `done.list` 28 lines (about 13:08 KST), ends with a newline, tail is the eight `qHV`/`qHN` HTTP-reps items. `run_post2.sh` runs `bash "$HERE/$item.sh"` and requires `] ${item#*/} finished` in the last 200 STATUS lines. `POST2.hold` exists; the hold line gives expiry 2026-11-15T07:37:37+09:00 (172800 s after 2026-11-12T22:37:37Z); `check` printed a 98197 s margin after a 15 h estimate (at the time of the test, before the 24 queued post2 items are counted).

## What blocked, and what is unresolved

1. RESOLVED 2026-11-13 13:57 KST (README, "Status"): the default `RERUN_SHA` failed the scope guard: needs a branch cut from `4272386cfa` with the two PR commits cherry-picked. The generated stages bake the SHA, so `gen` must be rerun with the new one; `check` and `append` refuse stages baked with another SHA.
2. Not tested anywhere: a real stage run, `build_images.sh` from the worktree, the turbo gate, the post2 driver on the new items, PG+AGE behaviour of the fix. The first rep of `qRC11` is the canary.
3. My own incident: a stub smoke test I wrote at 13:21 (a `python3` shim calling `uv`, with `HOME` overridden) recursed and ended the laptop session by out-of-memory. It is removed; the replacement is the static checker, which only parses text.
4. Open for the owner: whether the rows' commit difference above (the io stamp in `runner.py`) matters for the page; whether `COMPRERUN_PHASE_TS=1` is wanted for the canary.
