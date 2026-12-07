# LSM_VECTOR recall at default settings (2026-10-24)

REMOVE WHEN: the default-beam issue is filed upstream (draft: `issue-draft.md`) and the finding is in the bindings docs.

Question: why does the default `LSM_VECTOR` index return the query's own stored vector as top-1 in only 56-61 percent of queries at 100k x 1024-d
(`../footprint-agent-memory-20261024`), and is it a defaults/docs problem or a bug? Untimed (seconds printed are information only).

## Findings (code and docs, before the runs)

- The footprint query had no filter: `SELECT key, out('REL').key FROM (SELECT expand(record) FROM (SELECT expand(vectorNeighbors('Entity[embedding]', ?, 10))))`.
  Top-1 was `keys[0]` of that result. The 1-hop projection is applied after the neighbours are chosen; the key-filtered hop was a separate statement. So filter and hop cannot explain it.
- Index metadata defaults (`engine/.../schema/LSMVectorIndexMetadata.java`): COSINE, quantization NONE, FLOAT32, maxConnections 32, beamWidth 100, efSearch 100 but
  `efSearchConfigured=false`, neighborOverflowFactor 1.2, alphaDiversityRelaxation 1.2, addHierarchy false (SQL `CREATE INDEX`).
- Search beam when `efSearch` is neither passed per query nor set in METADATA (`LSMVectorIndex.searchNeighbors`): `graphSize < 10_000 ? max(k, 100) : max(k*2, 20)`.
  For k = 10 and 100k vectors the beam is 20. Same on upstream `main` d9faba8ca3 (2026-10-23).
- Our bindings guide (`bindings/python/docs/guide/vectors.md`, "Tuning Knobs") already says so and measured 80 percent recall at 20k x 32-d against 99.7 percent at beam 100.
- Upstream: ArcadeData/arcadedb#6494 (filed by tae898, closed 2026-08-20) had two halves; PR #6506 fixed the `efSearch: 100` sentinel and left "the beam narrows as the graph grows" to the maintainers as policy. No later issue found (searched efSearch, adaptive beam, default recall, LSM_VECTOR recall, 100k, self hit). #3722 introduced the adaptive beam.
- jvector 4.0.1 has no search default: `GraphSearcher.search(ssp, topK, rerankK, threshold, rerankFloor, bits)` takes the beam from the caller; ArcadeDB chooses it.

## Run

```
NEED_GB=5 JOB_MEM_GB=6 setsid nohup bash ../../tools/quiet_build.sh bash $PWD/job.sh > run.out 2>&1 < /dev/null &
bash finish.sh   # (started detached) waits for ALLDONE, writes table.md and issue-draft.md, commits
```

`run.py` runs load then query in a fresh process for each cell and stops nonzero after 3 phases with no RESULT line; it never filters stderr. The JVM comes from the footprint study's uv project
(`arcadedb-embedded==26.10.2.post1`, locked hashes; `uv run --project ... --frozen`).

Files: `repro.py` (one phase), `run.py`, `job.sh`, `finish.sh`, `table.py` -> `table.md`, `make_draft.py` -> `issue-draft.md`, `results.jsonl`. `run.out` is not committed.

## SIFT rows (added 2026-10-24)

Random unit 1024-d vectors are a worst case for ANN recall, so `repro.py ... sift` repeats the pass structure on real data: the first N rows of
`~/bench-data/dense1m/sift_train.npy` (128-d float32) as base, EUCLIDEAN index, 300 `sift_test.npy` queries with exact L2 top-10 by numpy, plus 300 stored-vector probes.
`job-sift.sh` runs 10k and 100k (default 3 reps, `big` 1 rep); `finish-sift.sh` waits for `ALLDONE-SIFT` in `run-sift.out`, regenerates `table.md` and `issue-draft.md` and commits.
Rows without a `dataset` field in `results.jsonl` are the random 1024-d runs.
