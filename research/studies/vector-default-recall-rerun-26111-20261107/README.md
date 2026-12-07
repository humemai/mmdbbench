# LSM_VECTOR recall at default settings on 26.11.1 (R5), DESIGN STUB 2026-11-07

REMOVE WHEN: the study is designed and queued (this file becomes its README), or R5 is dropped from `../../VECTOR-PROGRAM.md`.

Status: DESIGN STUB. Written 2026-11-07 from the queue review `research/queue-review-20261107.md` (T4). Nothing here has run, there is no script, and there is NO queue line: it is queued only after the sections marked TO DESIGN are filled and the draft numbers below are fixed. Plan and requirement table: `../../VECTOR-PROGRAM.md` (R5, "table predates #10704 (default beam 20 to 100); stale"). Standard: DECISIONS #240 (every rule below is written before the first run; a change after a run is a new study).

## Question

At default settings (no explicit `efSearch`, no `beamWidth` override), what recall@10 does an `LSM_VECTOR` index return on the RELEASED 26.11.1 (engine a3a5d12457, the `arcadedb` native and `arcadedb-jvm` wheels), and does the default beam stay as it is? The earlier table (`../vector-default-recall-20261024/table.md`, wheel 26.10.2.post1) measured self-hit@1 only and predates #10704, so it cannot answer this on the release.

## Pre-registered rule (draft numbers, FIX BEFORE THE FIRST RUN)

- Cells: SIFT 128-d EUCLIDEAN at 10k and 100k; dbpedia-openai3 768-d and 1536-d COSINE at 10k and 100k; the random unit 1024-d COSINE cells of the old table (10k, 50k, 100k) for continuity. Settings per cell: default (nothing set), `efSearch` 100, `efSearch` 400 (as in the old study).
- Gating figure: recall@10 against EXACT ground truth (brute force over the same stored vectors), 1000 held-out queries per cell, at least 3 independent index builds per cell, interval by bootstrap over queries and builds. Info figures: self-hit@1 (old metric, for the comparison), `efSearch` curve, build seconds, query p50 (untimed, information only).
- Verdict per cell: KEEP if the lower interval end of default recall@10 is at least 0.95; PROPOSE (a suggestion to the maintainers with the measurements, they decide) if the upper end is below 0.90 on any cell; GRAY in between (report the curve, no claim). A beam default is proposed only if the same cell is also below 0.90 on the second package.
- Validity: INVALID if the engine build number in `SELECT version()` is not a3a5d12457 on either package, or if ground truth is not exact. Recall is a count, so no A/A timing control is needed, but the three builds of one cell must not share a seed.
- Packages: native first, JVM twin second (same engine, same jar build, so counts should agree; a disagreement is a bindings finding). Separate OUTs, never pooled.

## TO DESIGN (nothing below is decided)

1. Ground truth files per cell (reuse `~/build-scratch/vector-quant-screen/data/*` where the dataset exists; the random 1024-d cell is regenerated from its seed in `../vector-default-recall-20261024/repro.py`).
2. The default beam above 10,000 nodes (the lifecycle map `../../research/engine-vector-lifecycle-20261107.md` says `max(k,100)` below 10,000 nodes; read what applies above before fixing the cells).
3. Whether the harness is the old `run.py` on the release wheels or a new one; the old one is the starting point.
4. Resource profile per DECISIONS #240 point 11, and the PINS file.
